"""LangGraph workflow orchestrating deterministic Heatwise services with LangChain tools & HITL approvals."""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Literal, TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph

from app.services import approvals as approval_service
from app.services.boundaries import ROOT as BOUNDARIES_ROOT


class WorkflowState(TypedDict, total=False):
    assessment: dict[str, Any]
    workflow_id: str
    city: str
    intent: Literal["thermal_map", "heat_analysis", "full_plan"]
    boundary_status: str
    ward_count: int | None
    approval_id: str | None
    approval_status: str | None
    steps_completed: list[str]
    summary: dict[str, Any]


@tool
def get_city_boundary_status(city: str) -> dict[str, Any]:
    """Look up official municipal ward boundary or outline status for an Indian city."""
    municipal = json.loads((BOUNDARIES_ROOT / "municipal-sources.json").read_text(encoding="utf-8"))
    outlines = json.loads((BOUNDARIES_ROOT / "outline-sources.json").read_text(encoding="utf-8"))
    if city in municipal:
        rec = municipal[city]
        return {"city": city, "status": "municipal_wards", "wards": rec.get("wards"), "authority": rec.get("authority")}
    if city in outlines:
        rec = outlines[city]
        return {"city": city, "status": "municipal_outline", "wards": None, "authority": rec.get("name")}
    return {"city": city, "status": "unavailable", "wards": None, "authority": None}


def supervisor_node(state: WorkflowState) -> WorkflowState:
    return {
        **state,
        "workflow_id": state.get("workflow_id") or str(uuid.uuid4()),
        "intent": state.get("intent") or "heat_analysis",
        "steps_completed": [*(state.get("steps_completed") or []), "supervisor"],
    }


def data_quality_node(state: WorkflowState) -> WorkflowState:
    info = get_city_boundary_status.invoke({"city": state["city"]})
    return {
        **state,
        "boundary_status": info["status"],
        "ward_count": info["wards"],
        "steps_completed": [*(state.get("steps_completed") or []), "data_quality"],
    }


def approval_gate_node(state: WorkflowState) -> WorkflowState:
    assessment = state.get("assessment")
    boundary_meta = (
        (assessment or {}).get("geography", {}).get("administrative_boundaries")
        if isinstance(assessment, dict) else None
    )
    rec = approval_service.create_approval(
        city=state["city"],
        workflow_id=state["workflow_id"],
        summary=f"Review preliminary cooling suggestions for {state['city']}. No ward allocation or verified intervention sites.",
        evidence={
            "assessment": assessment,
            "ward_count": state.get("ward_count"),
            "boundary_status": state.get("boundary_status"),
            "boundary_used_for_allocation": False,
            "boundary_verified": boundary_meta.get("verified") if isinstance(boundary_meta, dict) else None,
            "geographic_scope": (
                boundary_meta.get("geographic_scope")
                if isinstance(boundary_meta, dict)
                else "Sampled weather points only (not administrative wards)"
            ),
        },
    )
    return {
        **state,
        "approval_id": rec["id"],
        "approval_status": rec["status"],
        "steps_completed": [*(state.get("steps_completed") or []), "approval_gate"],
    }


def report_node(state: WorkflowState) -> WorkflowState:
    summary = {
        "workflow_id": state["workflow_id"],
        "city": state["city"],
        "intent": state["intent"],
        "boundary_status": state.get("boundary_status"),
        "ward_count": state.get("ward_count"),
        "approval_id": state.get("approval_id"),
        "approval_status": state.get("approval_status"),
        "provenance_note": "All boundary and status fields originate from verified backend registries; no LLM-invented values.",
    }
    return {
        **state,
        "summary": summary,
        "steps_completed": [*(state.get("steps_completed") or []), "report"],
    }


def _route_after_qa(state: WorkflowState) -> Literal["approval_gate", "report"]:
    return "approval_gate" if state.get("intent") == "full_plan" else "report"


def build_heatwise_graph():
    builder = StateGraph(WorkflowState)
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("data_quality", data_quality_node)
    builder.add_node("approval_gate", approval_gate_node)
    builder.add_node("report", report_node)

    builder.add_edge(START, "supervisor")
    builder.add_edge("supervisor", "data_quality")
    builder.add_conditional_edges("data_quality", _route_after_qa, {"approval_gate": "approval_gate", "report": "report"})
    builder.add_edge("approval_gate", "report")
    builder.add_edge("report", END)
    return builder.compile()


def run_heatwise_workflow(city: str, intent: Literal["thermal_map", "heat_analysis", "full_plan"] = "heat_analysis", assessment=None) -> WorkflowState:
    graph = build_heatwise_graph()
    return graph.invoke({"city": city, "intent": intent, "assessment": assessment})
