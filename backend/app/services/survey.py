"""Evidence-bound planning with durable, revision-checked human decisions."""
from datetime import datetime, timezone
from typing import Literal, TypedDict
from uuid import uuid4

from fastapi import HTTPException
from langchain_core.tools import tool
from langgraph.graph import StateGraph, START, END
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db import engine, SurveyReview
from app.schemas.evidence import CityName
from app.services.observed_workflow import observed_heat


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    city: CityName
    product: str = Field(pattern=r"^[a-f0-9]{64}$")
    slots: int = Field(ge=1, le=100)
    cooling: float = Field(gt=0, le=10)
    excluded: list[str] = Field(default_factory=list, max_length=150)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve","reject","modify"]
    expected_revision: int = Field(ge=0)
    comment: str = Field(default="", max_length=750)
    changes: Plan | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        if (self.decision=="modify") != (self.changes is not None):
            raise ValueError("Only modifications require a replacement plan.")
        return self


@tool
def choose_blocks(sites: list[dict], slots: int, excluded: list[str]) -> list[dict]:
    """Maximize older residents covered under equal survey cost and fixed capacity."""
    if set(excluded) - {s["id"] for s in sites}:
        raise HTTPException(422, "An excluded block is outside this study.")
    return sorted((s for s in sites if s["id"] not in excluded),key=lambda s:-s["older"])[:slots]


class State(TypedDict,total=False):
    inputs: dict
    evidence: dict
    selected: list
    proposal: dict


def collect(state):
    request=state["inputs"]
    evidence=observed_heat.invoke({"city":request["city"],"product":request["product"]})
    if not evidence["data"].get("study"):
        raise HTTPException(409,"No matching population and cover study.")
    return {"evidence":evidence}


def optimize(state):
    p=state["inputs"]
    selected=choose_blocks.invoke(dict(sites=state["evidence"]["data"]["study"]["sites"],
                                       slots=p["slots"],excluded=p["excluded"]))
    if not selected:
        raise HTTPException(422,"No eligible blocks remain.")
    return {"selected":selected}


def simulate(state):
    p=state["inputs"]
    rows=[dict(s, hypothetical_c=round(s["mean"]-p["cooling"],2)) for s in state["selected"]]
    return {"proposal":dict(inputs=p,selected=rows,scope="Field survey only. No construction authorization.",
        assumption="Uniform hypothetical cooling, not a calibrated effect.",
        older=sum(s["older"] for s in rows),asset=state["evidence"]["provenance"][0]["asset"])}


builder=StateGraph(State)
builder.add_sequence([collect,optimize,simulate])
builder.add_edge(START,"collect")
builder.add_edge("simulate",END)
planner=builder.compile()


def propose(plan: Plan):
    return planner.invoke({"inputs":plan.model_dump()})["proposal"]


def serialize(row):
    return dict(id=row.id,revision=row.revision,status=row.status,history=row.history,
                proposal=next(e["proposal"] for e in reversed(row.history) if "proposal" in e))


def create(plan):
    proposal=propose(plan)
    now=datetime.now(timezone.utc)
    row=SurveyReview(id=str(uuid4()),city=plan.city,product=plan.product,revision=0,status="pending",
        updated=now,history=[dict(action="submit",at=now.isoformat(),proposal=proposal)])
    with Session(engine,expire_on_commit=False) as db:
        db.add(row)
        db.commit()
        return serialize(row)


def latest(city,product):
    with Session(engine) as db:
        row=db.scalar(select(SurveyReview).filter_by(city=city,product=product).order_by(SurveyReview.updated.desc()).limit(1))
        return serialize(row) if row else None


def decide(identifier,decision):
    with Session(engine) as db:
        row=db.get(SurveyReview,identifier)
        if not row:
            raise HTTPException(404,"Review not found.")
        if row.status!="pending" or row.revision!=decision.expected_revision:
            raise HTTPException(409,"Decision already recorded or revision changed. Reload the review.")
        now=datetime.now(timezone.utc)
        event=dict(action=decision.decision,comment=decision.comment,at=now.isoformat())
        if decision.changes:
            if (decision.changes.city,decision.changes.product)!=(row.city,row.product):
                raise HTTPException(422,"A revision must retain the selected city and product.")
            event["proposal"]=propose(decision.changes)
        status={"approve":"approved","reject":"rejected","modify":"pending"}[decision.decision]
        changed=db.execute(update(SurveyReview).where(SurveyReview.id==identifier,
            SurveyReview.revision==decision.expected_revision,SurveyReview.status=="pending").values(
                revision=decision.expected_revision+1,status=status,history=row.history+[event],updated=now))
        if changed.rowcount!=1:
            raise HTTPException(409,"Concurrent revision. Reload the review.")
        db.commit()
        return serialize(row)
