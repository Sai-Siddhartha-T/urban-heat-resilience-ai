import hashlib
from datetime import datetime
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services import india_regions as ir, jobs, approvals
from app.services.city_evidence import rank, boundary
from app.routes import agents

def test_ranking():
    def run(values):
        return rank([dict(apparent_temperature_c=x) for x in values])
    d=run([20.7,19.7,20.4,20.70,20.5,None,float('nan')])
    assert [v["rank"] for v in d]==[1,1,3,4,5,None,None]
    assert [v["above_mean"] for v in d]==[True,True,True,False,False,False,False]
    assert [v["rank"] for v in run([20.701,20.704])]==[1,2]
    assert not run([None])[0]["is_hotspot"]
    assert not run([3,3])[0]["above_mean"]

@pytest.fixture
def api(tmp_path,monkeypatch):
    for m,n in [(jobs,"jobs"),(approvals,"approvals")]:
        monkeypatch.setattr(m,"_STORE_PATH",tmp_path/(n+".json"))
    monkeypatch.setattr(ir,"_CITY_CACHE",{})
    monkeypatch.setattr(ir,"_fetch_openaq_nearby",lambda *a:{})
    monkeypatch.setattr(ir,"_fetch_open_meteo_with_retry",lambda *a,**kw:([{"current":{"apparent_temperature":v,"temperature_2m":22,"time":"2020-01-01T00:00"}} for v in [20.7,19.7,20.4,20.7,20.5]],None))
    with TestClient(app) as client:
        yield client

def test_consistency(api):
    w=api.get("/api/india/city?city=Ahmedabad").json()
    a=w["assessment"]
    assert "Core, Ahmedabad East" in a["headline"]
    assert "West" in a["headline"] and "South" not in a["headline"]
    assert "unavailable" in a["evidence"][2]
    assert "2020" in a["evidence"][3]
    assert "No ward allocation" in a["evidence"][4]
    assert "no solver" in a["method"]
    chat=api.post("/api/india/city/ask",json={"city":"Ahmedabad","question":"Which hotspots need cooling?"}).json()
    assert chat["assessment"]==a
    for action in ["hot","plan","report"]:
        body=dict(city="Ahmedabad",action=action,request_id="test")
        j=api.post("/api/agents/city-task",json=body).json()
        result=api.get("/api/jobs/"+j["id"]).json()["outputs"]
        assert result["assessment_id"]==a["id"]
        if action=="plan":
            review=api.get("/api/approvals").json()["approvals"][0]
            assert review["evidence"]["assessment"]==a and "No ward" in review["summary"]
    assert api.post("/api/agents/city-task",json=body).json()["id"]==j["id"]
    text=api.get("/api/agents/city-report/"+j["id"]).json()["text"]
    assert hashlib.sha256(text.encode()).hexdigest()==result["digest"]
    assert a["headline"] in text

def test_failure(api,monkeypatch):
    monkeypatch.setattr(agents,"save",lambda *args:None)
    body=dict(city="Ahmedabad",action="report",request_id="failed")
    j=api.post("/api/agents/city-task",json=body).json()
    job=jobs.get_job(j["id"])
    assert job["status"]=="failed"
    assert job["phase"]=="save_failed"
    assert api.get("/api/agents/city-report/"+j["id"]).status_code==404
    assert api.post("/api/agents/city-task",json=body).json()["id"]!=j["id"]


def test_optimization_targets_ranked_sectors_and_transparency(api):
    # [Core=20.7, North=19.7, South=20.4, East=20.7, West=20.5]
    # Top 3 ranked MUST be Core (20.7), East (20.7), West (20.5) — NOT North (19.7) or South (20.4)!
    w = api.get("/api/india/city?city=Ahmedabad").json()
    opt = w["geospatial_optimization"]
    assert opt["generation_method"] == "regional_rules"
    assert opt["solver_used"] is False
    assert opt["llm_used"] is False
    assert opt["is_preliminary"] is True
    targets = [r["target_sector"] for r in opt["recommendations"]]
    assert targets == ["Ahmedabad Core", "Ahmedabad East", "Ahmedabad West"]
    for rec in opt["recommendations"]:
        assert rec["generation_method"] == "regional_rules"
        assert rec["solver_used"] is False
        assert rec["llm_used"] is False
        assert rec["is_preliminary"] is True
        assert rec["verified_site"] is False
        assert rec["measured_cooling_benefit"] is False
        assert "0.8" not in rec["estimated_cooling_c"]
        assert set(["land_access", "permissions", "water_availability", "costs", "maintenance"]).issubset(rec["unverified_factors"])


def test_structured_ranking_geography_and_provenance(api):
    w = api.get("/api/india/city?city=Ahmedabad").json()
    a = w["assessment"]

    # Issue 1: structured ranking
    r = a["ranking"]
    assert r["metric"] == "apparent_temperature_c"
    assert r["highest_locations"] == ["Ahmedabad Core", "Ahmedabad East"]
    assert r["highest_value_c"] == 20.7
    assert r["above_mean_locations"] == ["Ahmedabad Core", "Ahmedabad East", "Ahmedabad West"]
    assert r["valid_count"] == 5 and r["total_count"] == 5
    assert r["comparison_available"] is True

    # Issue 2: structured geography & boundary verification
    g = a["geography"]
    b = g["administrative_boundaries"]
    assert b["available"] is True
    assert b["verified"] is True
    assert b["used_for_allocation"] is False
    assert b["points_total"] == 5
    assert isinstance(b["points_inside"], int)
    assert len(b["limitations"]) >= 2

    # Issue 3: structured provenance & explicit null period on missing forecast
    p = a["provenance"]
    for key in [
        "assessment_generated_at",
        "weather_retrieved_at",
        "observation_period",
        "forecast_period",
        "satellite_acquisition_date",
        "population_reference_year",
        "risk_assessment_period",
        "freshness",
        "sources",
        "metric_distinctions",
    ]:
        assert key in p
    assert p["population_reference_year"] == 2020
    assert p["forecast_period"] is None
    assert p["risk_assessment_period"] is None
    assert p["satellite_used_in_assessment"] is False
    assert all("period" in c and c["period"] is None for c in w["people_risk"]["cells"])
    assert set(["apparent_temperature", "satellite_lst", "historical_observations", "forecast"]).issubset(p["metric_distinctions"])


def test_thermal_map_no_core_imputation_and_shared_assessment(api, monkeypatch):
    # Return one missing temperature in the 3x3 grid; ensure it stays None instead of copying Core.
    temps = [22.0, None, 21.5, 22.0, 20.0, 21.0, 19.5, 20.5, 20.0]
    monkeypatch.setattr(
        ir,
        "_fetch_open_meteo_with_retry",
        lambda *a, **kw: (
            [{"current": {"apparent_temperature": v, "temperature_2m": v, "time": "2026-12-21T00:30"}} for v in temps],
            None,
        ),
    )
    ir._CITY_CACHE.clear()
    tmap = ir.get_india_city_thermal_map("Ahmedabad", season="latest", include_raster=False)
    assert tmap["assessment"]["id"]
    north = next(c for c in tmap["neighborhood_grid"] if c["id"] == "north")
    assert north["temperature_c"] is None
    assert north["rank"] is None
    assert north["is_hotspot"] is False
    # Core and East tied at 22.0 must share rank 1
    assert [h["id"] for h in tmap["ranked_hotspots"]] == ["core", "east"]
    assert all(h["rank"] == 1 for h in tmap["ranked_hotspots"])


def test_report_payload_metadata_and_idempotency(api):
    body = dict(city="Ahmedabad", action="report", request_id="idem-1")
    first = api.post("/api/agents/city-task", json=body).json()
    second = api.post("/api/agents/city-task", json=body).json()
    assert second["id"] == first["id"]
    assert second["reused"] is True
    job = api.get("/api/jobs/" + first["id"]).json()
    assert job["status"] == "completed" and job["phase"] == "saved"
    rep = api.get("/api/agents/city-report/" + first["id"]).json()
    assert rep["report_id"] == first["id"]
    assert rep["assessment_id"] == job["outputs"]["assessment_id"]
    assert rep["digest"] == job["outputs"]["digest"]
    assert hashlib.sha256(rep["text"].encode()).hexdigest() == rep["digest"]
    assert rep["is_demonstration"] is False
    assert isinstance(rep["sources"], list) and len(rep["sources"]) >= 1

    prev = api.get("/api/agents/previous-reports").json()
    assert all(item["is_demonstration"] is True for item in prev)


def test_rank_decimal_precision_and_ties():
    from app.services.city_evidence import rank
    samples = [
        {"name": "B", "apparent_temperature_c": 20.70},
        {"name": "A", "apparent_temperature_c": 20.7},
        {"name": "C", "apparent_temperature_c": 20.704},
        {"name": "D", "apparent_temperature_c": 20.701},
        {"name": "E", "apparent_temperature_c": None},
        {"name": "F", "apparent_temperature_c": float("inf")},
    ]
    out = rank(samples)
    assert [(s["name"], s["rank"], s["is_hotspot"]) for s in out] == [
        ("C", 1, True),
        ("D", 2, False),
        ("A", 3, False),
        ("B", 3, False),
        ("E", None, False),
        ("F", None, False),
    ]
