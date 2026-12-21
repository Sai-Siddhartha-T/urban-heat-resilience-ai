"""Human-in-the-Loop (HITL) approvals API router (/api/approvals)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services import approvals as approval_service

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


class ApprovalCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    city: str = Field(..., min_length=1, max_length=100)
    workflow_id: str = Field(..., min_length=1, max_length=120)
    summary: str = Field(..., min_length=1, max_length=1000)
    evidence: dict[str, Any] = Field(default_factory=dict)


class ApprovalDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: str = Field(..., pattern="^(approved|changes_requested|rejected)$")
    reviewer: str = Field(..., min_length=1, max_length=120)
    decision_note: str | None = Field(default=None, max_length=1000)


@router.get("")
def get_approvals(status: str | None = None, limit: int = 50, city: str | None = None):
    return {"approvals": approval_service.list_approvals(status=status, limit=min(max(limit, 1), 200), city=city)}


@router.post("", status_code=201)
def create_approval(req: ApprovalCreateRequest):
    return approval_service.create_approval(
        city=req.city,
        workflow_id=req.workflow_id,
        summary=req.summary,
        evidence=req.evidence,
    )


@router.post("/{approval_id}/decide")
def decide_approval(approval_id: str, req: ApprovalDecisionRequest):
    try:
        rec = approval_service.decide_approval(
            approval_id=approval_id,
            decision=req.decision,
            reviewer=req.reviewer,
            decision_note=req.decision_note,
        )
    except approval_service.DecisionConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not rec:
        raise HTTPException(status_code=404, detail="Approval record not found")
    return rec
