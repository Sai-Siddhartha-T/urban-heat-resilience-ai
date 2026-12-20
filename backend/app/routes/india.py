"""Pan-India regional coverage endpoints."""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from app.services.india_regions import (
    ask_india_city_rag, cached_map,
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


@router.get("/city/observations")
def city_observations(city: str = Query(min_length=2,max_length=80),product: str | None = Query(None,pattern=r"^[a-f0-9]{64}$")):
    try:
        return cached_map(city,product)
    except ValueError as exc:
        raise HTTPException(404,str(exc)) from exc


@router.get("/city/thermal-map")
def india_city_thermal_map(
    city: str = Query(..., min_length=2, max_length=80),
    season: str = Query("latest"),
    include_raster: bool = True,
    product: str | None = Query(None),
):
    """Return Thermal Intelligence Map payload (LST, ranked hotspots, environmental layers, seasonal comparison) for any of the 36 cities."""
    try:
        return get_india_city_thermal_map(city, season=season, product=product, include_raster=include_raster)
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
    """Serve georeferenced RGBA PNG (LST in EPSG:3857) from cached Landsat GeoTIFF."""
    try:
        png = render_landsat_geotiff_png(city, band=band, product=product)
        return Response(content=png, media_type="image/png", headers={"Cache-Control": "private, no-cache"})
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/wards/{digest}")
def municipal_wards(digest: str):
    """Only serve the exact municipal snapshot bound to the cached composite."""
    import hashlib
    from app.services.boundaries import ROOT
    import json
    registry = json.loads((ROOT / "municipal-sources.json").read_text(encoding="utf8"))
    for record in registry.values():
        if record["sha256"] != digest:
            continue
        path = ROOT / record["file"]
        if path.is_file():
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() == digest:
                return Response(raw, media_type="application/geo+json")
    raise HTTPException(404, "Municipal snapshot unavailable")

class EvidenceArea(BaseModel):
    name: str = Field(default="",max_length=80)
    coords: tuple[float,float] | None = None

class EvidenceQuestion(BaseModel):
    city: str = Field(min_length=2,max_length=80)
    product: str = Field(pattern=r"^[a-f0-9]{64}$")
    first: EvidenceArea
    second: EvidenceArea
    question: str = Field(default="",max_length=500)

@router.get("/explain")
def explanation_data(city: str, product: str | None = Query(None,pattern=r"^[a-f0-9]{64}$")):
    from app.services.explain_city import summary
    return summary(city,product)

@router.get("/explain/model")
def explanation_model(city: str, product: str = Query(pattern=r"^[a-f0-9]{64}$")):
    from app.services.explain_city import model_for
    return {"model":model_for(city,product)}

@router.post("/explain")
def explanation_answer(payload: EvidenceQuestion):
    from app.services.explain_city import explain
    return explain(payload.city,payload.product,payload.first,payload.second,payload.question.strip())
