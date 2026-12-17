"""Regression checks for local evidence workflows. No network or production DB access."""
import pytest
from fastapi import HTTPException
from app.services import observed_workflow


def test_report_rejects_invalid_product():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        observed_workflow.run_report("Ahmedabad", "../bad")


def test_report_propagates_unavailable(monkeypatch):
    def unavailable(*args):
        raise HTTPException(409, "No verified observations")
    monkeypatch.setattr(observed_workflow, "analyze", unavailable)
    with pytest.raises(HTTPException) as error:
        observed_workflow.run_report("Delhi")
    assert error.value.status_code == 409


@pytest.mark.asyncio
async def test_question_and_report_share_source(monkeypatch):
    from app.routes.workspace import ObservationQuestion, answer_observation
    import importlib
    route = importlib.import_module("app.routes.workspace")
    from app.services.observations import BLOCKERS
    def fixture(city, product):
        return dict(city=city, product_id=product, asset_id="test", period=["start","end"],
                    statistics=dict(mean=30, min=20, max=40, count=2, median=30), scope="fixture",
                    drivers=[], scene_count=1, coverage_pct=50, hotspots={"features":[]},
                    hotspot_threshold_c=32, hotspot_area_km2=0, methodology={}, persistence={},
                    limitations=["fixture only"], provenance={}, blockers=BLOCKERS)
    monkeypatch.setattr(route, "analyze", fixture)
    monkeypatch.setattr(observed_workflow, "analyze", fixture)
    product = "a"*64
    output = observed_workflow.run_report("Ahmedabad", product)
    assert "fixture only" in output["report"]
    question = ObservationQuestion(city="Ahmedabad", product=product, question="mean temperature")
    response = await answer_observation(question)
    assert "30.00" in response["answer"]
    assert output["evidence"]["provenance"][0]["product"] == response["product"]
    question.question = "predict temperature"
    assert (await answer_observation(question))["answer"] == BLOCKERS["prediction"]
