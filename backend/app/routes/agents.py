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
