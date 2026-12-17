"""Normal-mode workspace endpoints independent of the analytical demo state."""

from fastapi import APIRouter, Query, Response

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
    study = data.get("study")
    if study:
        topics["risk"] = f"WorldPop 2020 estimates {study['exposed']:,} residents including {study['older']:,} aged 65+ in hot grid cells. This measures exposure only."
        model = study["model"]
        if model:
            topics["prediction"] = f"Seasonal 2026 holdout MAE {model['mae']:.2f} °C. " + (f"Experimental {model['window']} 2027 mean surface temperature {model['forecast']:.2f} °C." if model['forecast'] is not None else "Forecast withheld because persistence performed as well or better.")
    labels = {"risk": ["risk", "health", "residents", "population", "exposure"], "prediction": ["predict", "forecast", "tomorrow"],
              "simulator": ["cooling", "mitigat"], "optimizer": ["optimiz", "budget"],
              "coverage": ["coverage", "valid"], "drivers": ["driver", "vegetation", "ndvi", "ndbi", "correlat"],
              "hotspots": ["hotspot", "hot spot"], "temperature": ["temperature", "lst", "mean"]}
    from app.services.assistant_graph import assistant
    result = await assistant.ainvoke({**req.model_dump(), "topics":topics, "labels":labels})
    return {"answer":result["answer"], "topic":result["topic"], "provider":result["used"],
            "agent":result["agent"], "product":data["product_id"], "asset":data["asset_id"], "period":data["period"]}


@router.get("/observations/report")
def observed_report(city: CityName, product: str | None = Query(None, pattern=r"^[a-f0-9]{64}$")):
    from app.services.observed_workflow import run_report
    return run_report(city, product)


@router.get("/observations/wards")
def ward_reference(city: CityName, product: str | None = Query(None, pattern=r"^[a-f0-9]{64}$")):
    from app.services.ward_reference import intersect
    return intersect(city, product)


from app.services import survey


@router.post("/reviews")
def submit_survey(plan: survey.Plan):
    return survey.create(plan)


@router.get("/reviews/latest")
def latest_survey(city: CityName, product: str = Query(pattern=r"^[a-f0-9]{64}$")):
    return survey.latest(city,product)


@router.post("/reviews/{identifier}")
def review_survey(identifier: str, decision: survey.Decision):
    return survey.decide(identifier,decision)


@router.get("/observations/lst.png", responses={200: {"content": {"image/png": {}}}}, response_class=Response)
def lst_png(city: CityName, product: str = Query(pattern=r"^[a-f0-9]{64}$")):
    from app.services.lst_overlay import render
    return Response(render(city, product), media_type="image/png", headers={"Cache-Control": "private, no-cache"})
