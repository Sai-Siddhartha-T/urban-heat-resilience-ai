"""Real-time ML Suite API router (/api/models/suite)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services.ml_suite import run_ml_suite

router = APIRouter(prefix="/api/models/suite", tags=["models"])


class MLSuiteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    X: list[list[float]] = Field(..., min_length=10)
    y: list[float] = Field(..., min_length=10)
    coords: list[list[float]] | None = None
    labels: list[str] | None = None
    n_clusters: int = Field(default=3, ge=2, le=12)
    contamination: float = Field(default=0.1, gt=0.0, lt=0.5)
    eps: float = Field(default=0.5, gt=0.0)
    min_samples: int = Field(default=3, ge=1)


@router.post("")
def execute_ml_suite(req: MLSuiteRequest):
    try:
        return run_ml_suite(
            X=req.X,
            y=req.y,
            coords=req.coords,
            labels=req.labels,
            n_clusters=req.n_clusters,
            contamination=req.contamination,
            eps=req.eps,
            min_samples=req.min_samples,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
