"""Central data-quality & provenance API router (/api/data-quality)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.services.data_quality import get_all_cities_data_quality, get_city_data_quality
from app.services.india_regions import INDIA_REGIONS

router = APIRouter(prefix="/api/data-quality", tags=["data-quality"])

_KNOWN_CITIES = {r["city"] for r in INDIA_REGIONS}


@router.get("")
def list_data_quality():
    return get_all_cities_data_quality()


@router.get("/{city}")
def city_data_quality(city: str):
    if city not in _KNOWN_CITIES:
        raise HTTPException(status_code=404, detail=f"Unknown city: {city}")
    return get_city_data_quality(city)
