"""LangGraph + LangChain workflow API router (/api/agents)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.agents.graph import run_heatwise_workflow

router = APIRouter(prefix="/api/agents", tags=["agents"])


class AgentRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    city: str = Field(..., min_length=1, max_length=100)
    intent: Literal["thermal_map", "heat_analysis", "full_plan"] = "heat_analysis"


@router.post("/run")
def run_agent(req: AgentRunRequest):
    return run_heatwise_workflow(city=req.city, intent=req.intent)

# Reuse the city workspace and approval graph. The job holds the exact
# assessment shown at completion, independent of subsequent weather updates.
from fastapi import BackgroundTasks, HTTPException
from app.services import jobs
from app.services.india_regions import get_india_city_workspace, find_india_region
from app.db import records, save, Session, engine, Record
from datetime import datetime, timezone
import hashlib


class CityTask(BaseModel):
    request_id: str | None = Field(None,max_length=100)
    city: str = Field(min_length=2, max_length=80)
    action: Literal["analyse", "hot", "risk", "cool", "plan", "report"]


def assess_city(job_id: str, city: str, action: str):
    try:
        jobs.update_job(job_id, status="running")
        w = get_india_city_workspace(city)
        jobs.update_job(job_id, progress=50)
        evidence = w["assessment"]
        weather = w["realtime_map"]
        cells = w["people_risk"]["cells"]
        sectors = [s for s in weather["sectors"] if s["rank"]]
        if not sectors:
            raise ValueError("Missing weather")
        temperatures = [f"{s['name']} feels like {s['apparent_temperature_c']} °C" for s in sectors]
        risk = [f"{c['name']} — {c['level']} heat hazard" + (f", risk {c['score']}/100" if c["score"] is not None else ", risk assessment incomplete") for c in cells if c["peak"] is not None]
        cooling = [f"{r['target_sector']} — consider {r['intervention']}" for r in w["geospatial_optimization"]["recommendations"]]
        sections = {
            "analyse": temperatures,
            "hot": [f"{s['name']} feels like {s['apparent_temperature_c']} °C" for s in sectors if s["is_hotspot"]],
            "risk": risk or ["Risk assessment incomplete. No local forecast available."],
            "cool": cooling,
            "plan": cooling,
            "report": temperatures + (risk or ["Risk assessment incomplete."]) + cooling,
        }
        lines = [evidence["headline"], *sections[action], *evidence["evidence"]]
        result = {"lines": lines, "asof": w["retrieved_at"], "assessment_id": evidence["id"],
                  "headline": evidence["headline"], "created": datetime.now(timezone.utc).isoformat()}
        if action in ("plan", "cool", "report"):
            result["lines"] = result["lines"] + ["Check land access, maintenance and suitability before choosing locations."]
        if action == "plan":
            if not cooling:
                raise ValueError("No proposals available")
            result["approval"] = run_heatwise_workflow(city=city, intent="full_plan", assessment=evidence)["approval_id"]
        if action == "report":
            jobs.update_job(job_id, progress=85, phase="saving")
            text = "\n".join([f"City heat report · {city}", f"Report {job_id}", f"Assessment {evidence['id']}", result["created"], *result["lines"]])
            result.update(report_id=job_id, digest=hashlib.sha256(text.encode()).hexdigest())
            save("city_assessment_report", {"city":city, "text":text, "assessment":evidence, "samples":sectors, "cells":cells}, job_id)
            if saved_export(job_id)["text"] != text:
                raise ValueError("Report read-back failed")
        jobs.update_job(job_id, status="completed", phase="saved" if action=="report" else "done", progress=100, outputs=result)
    except Exception:
        jobs.update_job(job_id, status="failed", error="City assessment unavailable")


@router.post("/city-task", status_code=202)
def start_city_task(req: CityTask, background: BackgroundTasks):
    region = find_india_region(req.city)
    if not region:
        raise HTTPException(404, "Unknown city")
    city = region["city"]
    inputs = {"city": city}
    if req.action=="report" and req.request_id:
        inputs["request_id"]=req.request_id
    job = jobs.create_job("city_" + req.action, inputs)
    if job.get("reused"):
        return job
    background.add_task(assess_city, job["id"], city, req.action)
    return job


@router.get("/previous-reports")
def previous_reports():
    return [{"id": r["id"], "city": r["title"].split(" · ")[0], "date": r["created_at"]}
            for r in records("report", 1000) if r.get("title")]

@router.get("/city-report/{identifier}")
def saved_export(identifier: str):
    with Session(engine) as session:
        row = session.get(Record, identifier)
        if not row or row.kind != "city_assessment_report":
            raise HTTPException(404, "Saved report unavailable")
        return {"text":row.payload["text"]}
