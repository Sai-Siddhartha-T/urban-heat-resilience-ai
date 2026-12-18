"""Explainability & Spatial Statistics API router (/api/explanations/suite)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services.xai_suite import run_xai_and_spatial_suite

router = APIRouter(prefix="/api/explanations/suite", tags=["explanations"])


class XAISuiteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    X: list[list[float]] = Field(..., min_length=10)
    y: list[float] = Field(..., min_length=10)
    feature_names: list[str] | None = None
    coords: list[list[float]] | None = None
    instance_index: int = Field(default=0, ge=0)
    k_neighbors: int = Field(default=4, ge=1, le=20)


@router.post("")
def execute_xai_suite(req: XAISuiteRequest):
    try:
        return run_xai_and_spatial_suite(
            X=req.X,
            y=req.y,
            feature_names=req.feature_names,
            coords=req.coords,
            instance_index=req.instance_index,
            k_neighbors=req.k_neighbors,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
