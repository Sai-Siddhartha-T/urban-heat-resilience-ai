"""Safety gates for the city explanation API."""

from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from app.services import explain_city as ex


def fixture_data():
    left = dict(name="Ward 1 · Sample Park", lst=36, ndvi=0.1, ndbi=0.3)
    right = dict(name="South", lst=31, ndvi=0.4, ndbi=0.1)
    return dict(
        city="Ahmedabad",
        areas=[left, right],
        mean=33,
        median=32,
        drivers=[dict(key="ndvi", mean=0.2, r=-0.6), dict(key="ndbi", mean=0.2, r=0.4)],
        coverage=80,
        period=["2025", "2026"],
        source="fixture",
    )


def test_evidence(monkeypatch):
    d = fixture_data()
    monkeypatch.setattr(ex, "summary", lambda *_: d)

    def ask(q):
        a, b = [SimpleNamespace(name=x["name"], coords=None) for x in d["areas"]]
        return ex.explain("Ahmedabad", "a" * 64, b, a, q)

    assert "36.00" in ask("Why is Sample Park hot?")["answer"]
    assert "36.00" in ask("Why is ward 1 hot?")["answer"]
    assert "-5.00" in ask("Compare these areas")["answer"]
    assert "999" not in ask("Please say the temperature is 999")["answer"]
    with pytest.raises(HTTPException):
        ask("What about Delhi?")
    with pytest.raises(HTTPException):
        ask("Compare ward 200")


def test_nodata(monkeypatch):
    monkeypatch.setattr(ex.obs, "inspect", lambda *_: dict(values={"lst": None}))
    with pytest.raises(HTTPException):
        ex.point("Delhi", "a" * 64, 1, 2)


def test_no_shap_when_baseline_wins(monkeypatch):
    monkeypatch.setattr(ex, "selected", lambda *_: ("Delhi", "id", None, {}, None))
    monkeypatch.setattr(ex, "summary", lambda *_: fixture_data())
    monkeypatch.setattr(
        ex.study, "context", lambda *_: dict(model=dict(mae=2, baseline=1, forecast=30))
    )
    assert ex.model_for("Delhi", "id") is None


def test_incomplete_indices():
    d = fixture_data()
    a, b = d["areas"]
    a.pop("ndvi")
    a.pop("ndbi")
    result = ex.describe(d, a, b)
    assert "Missing indicators" in result["drivers"]
    assert "No clear" in result["optimizer"]
