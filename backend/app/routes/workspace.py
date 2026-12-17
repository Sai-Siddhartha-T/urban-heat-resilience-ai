"""Normal-mode workspace endpoints independent of the analytical demo state."""

from fastapi import APIRouter, Query

from app.schemas.evidence import CityName, WorkspaceResponse
from app.services.evidence import workspace

router = APIRouter(prefix="/api", tags=["workspace"])


@router.get("/workspace", response_model=WorkspaceResponse)
def get_workspace(city: CityName = "Ahmedabad"):
    return workspace(city)


@router.get("/observations")
def observed_analysis(city: CityName = "Ahmedabad", product: str | None = None):
    from app.services.observations import analyze
    return analyze(city, product)


@router.get("/observations/point")
def observed_point(city: CityName = "Ahmedabad", product: str | None = None,
                   latitude: float = Query(..., ge=-90, le=90), longitude: float = Query(..., ge=-180, le=180)):
    from app.services.observations import inspect
    return inspect(city, product, latitude, longitude)

from typing import Literal
from pydantic import BaseModel, Field
from app.services.observations import analyze


class ObservationQuestion(BaseModel):
    city: CityName
    product: str = Field(pattern=r"^[a-f0-9]{64}$")
    question: str = Field(min_length=1, max_length=500)
    provider: Literal["local", "nugen"] = "local"


@router.post("/observations/ask")
async def answer_observation(req: ObservationQuestion):
    """Only allow the language model to select a topic, never generate measurements."""
    import asyncio
    import httpx
    from app.services.llm.nugen import nugen_provider

    data = await asyncio.to_thread(analyze, req.city, req.product)
    stats = data["statistics"]
    topics = {
        "temperature": f"Mean surface temperature was {stats['mean']:.2f} °C, ranging from {stats['min']:.2f} to {stats['max']:.2f} °C.",
        "coverage": f"{data['coverage_pct']:.1f}% of the recorded area had valid observations.",
        "hotspots": f"{len(data['hotspots']['features'])} regions covered {data['hotspot_area_km2']:.2f} km² at or above {data['hotspot_threshold_c']:.2f} °C.",
        "drivers": "Surface temperature correlations (descriptive only): " + ", ".join(
            f"{d['indicator']} {d['pearson_r']:.3f}" for d in data["drivers"] if d["pearson_r"] is not None
        ),
        "unknown": "Ask about historical surface temperature, coverage, hotspots or environmental correlations.",
        **data["blockers"],
    }
    q = req.question.lower()
    labels = {"risk": ["risk", "health"], "prediction": ["predict", "forecast", "tomorrow"],
              "simulator": ["cooling", "mitigat"], "optimizer": ["optimiz", "budget"],
              "coverage": ["coverage", "valid"], "drivers": ["driver", "vegetation", "ndvi", "ndbi", "correlat"],
              "hotspots": ["hotspot", "hot spot"], "temperature": ["temperature", "lst", "mean"]}
    topic = next((k for k, words in labels.items() if any(w in q for w in words)), "unknown")
    provider = "local"
    if req.provider == "nugen" and topic == "unknown":
        try:
            result = await nugen_provider.complete([
                {"role": "system", "content": "Classify the question. Return exactly one label from " + ", ".join(topics)},
                {"role": "user", "content": req.question}])
            label = (result.get("content") or "").strip().lower()
            if label in topics:
                topic, provider = label, "nugen"
        except (httpx.HTTPError, ValueError, RuntimeError):
            pass
    return {"answer": topics[topic], "provider": provider, "topic": topic,
            "product": data["product_id"], "asset": data["asset_id"], "period": data["period"]}


@router.get("/observations/report")
def observed_report(city: CityName, product: str | None = Query(None, pattern=r"^[a-f0-9]{64}$")):
    from app.services.observed_workflow import run_report
    return run_report(city, product)
