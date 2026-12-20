"""Background jobs API router (/api/jobs)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services import jobs as job_service

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class JobCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(..., min_length=1, max_length=64)
    inputs: dict[str, Any] = Field(default_factory=dict)


@router.get("")
def get_jobs(limit: int = 50, city: str | None = None):
    return {"jobs": job_service.list_jobs(limit=min(max(limit, 1), 200), city=city)}


@router.get("/{job_id}")
def get_job(job_id: str):
    rec = job_service.get_job(job_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Job not found")
    return rec


@router.post("", status_code=201)
def create_job(req: JobCreateRequest):
    return job_service.create_job(kind=req.kind, inputs=req.inputs)
