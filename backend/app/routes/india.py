"""Pan-India regional coverage endpoints."""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from app.services.india_regions import (
    ask_india_city_rag,
    get_india_city_thermal_map,
    get_india_city_workspace,
    get_india_regions,
    ingest_india_city_landsat,
    inspect_india_city_pixel,
    render_landsat_geotiff_png,
)

router = APIRouter(prefix="/api/india", tags=["india"])


class IndiaAskRequest(BaseModel):
    city: str = Field(min_length=2, max_length=80)
    question: str = Field(min_length=2, max_length=500)


@router.get("/regions")
def india_regions(refresh: bool = Query(False)):
    """Return all 36 Indian States/UTs with live Open-Meteo atmospheric telemetry and satellite coverage status."""
    return get_india_regions(force_refresh=refresh)


@router.get("/city")
def india_city_workspace(city: str = Query(..., min_length=2, max_length=80)):
    """Return real-time map sectors, forecast, drivers, risk, optimization, and RAG context for any Indian State/UT main city."""
    try:
        return get_india_city_workspace(city)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/city/ask")
def india_city_ask(payload: IndiaAskRequest):
    """Grounded RAG decision-support assistant for any Indian State/UT main city."""
    try:
        return ask_india_city_rag(payload.city, payload.question)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/city/ingest")
def india_city_ingest(city: str = Query(..., min_length=2, max_length=80)):
    """Trigger live Google Earth Engine Landsat 8/9 30m ingestion for any Indian State/UT main city."""
    try:
        return ingest_india_city_landsat(city)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        msg = str(exc)
        if "invalid_grant" in msg or "RefreshError" in type(exc).__name__ or "credentials" in msg.lower():
            raise HTTPException(
                503,
                "Google Earth Engine credentials expired or unavailable. Run 'earthengine authenticate' or 'gcloud auth application-default login' to ingest new Landsat 8/9 rasters.",
            ) from exc
        raise HTTPException(502, f"Earth Engine ingestion failed: {msg}") from exc


@router.get("/city/thermal-map")
def india_city_thermal_map(
    city: str = Query(..., min_length=2, max_length=80),
    season: str = Query("latest"),
    product: str | None = Query(None),
):
    """Return Thermal Intelligence Map payload (LST, ranked hotspots, environmental layers, seasonal comparison) for any of the 36 cities."""
    try:
        return get_india_city_thermal_map(city, season=season, product=product)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/city/pixel")
def india_city_pixel(
    city: str = Query(..., min_length=2, max_length=80),
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    product: str | None = Query(None),
):
    """Inspect a specific map pixel/coordinate for any of the 36 Indian cities."""
    try:
        return inspect_india_city_pixel(city, lat=lat, lon=lon, product=product)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/city/raster.png")
def india_city_raster_png(
    city: str = Query(..., min_length=2, max_length=80),
    band: str = Query("lst"),
    product: str | None = Query(None),
):
    """Serve full-resolution reprojected EPSG:4326 RGBA PNG from cached Landsat GeoTIFF."""
    try:
        png = render_landsat_geotiff_png(city, band=band, product=product)
        return Response(content=png, media_type="image/png", headers={"Cache-Control": "public, max-age=300"})
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
