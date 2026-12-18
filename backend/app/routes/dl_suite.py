"""Deep Learning Suite API router (/api/models/dl-suite)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services.dl_suite import get_dl_suite_status, run_dl_forward_check

router = APIRouter(prefix="/api/models/dl-suite", tags=["models"])


class DLRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = Field(..., min_length=2, max_length=32)
    input_dim: int = Field(default=3, ge=1, le=32)
    seq_len: int = Field(default=6, ge=2, le=64)
    grid_size: int = Field(default=8, ge=4, le=64)


@router.get("")
def dl_status():
    return get_dl_suite_status()


@router.post("/check")
def dl_check(req: DLRunRequest):
    try:
        return run_dl_forward_check(
            model_name=req.model,
            input_dim=req.input_dim,
            seq_len=req.seq_len,
            grid_size=req.grid_size,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
