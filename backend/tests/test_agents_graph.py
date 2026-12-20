"""Tests for LangGraph + LangChain workflow (/api/agents/run)."""
from fastapi.testclient import TestClient

from app.main import app

import pytest
from app.services import approvals, jobs

@pytest.fixture(autouse=True)
def isolated_records(tmp_path, monkeypatch):
    monkeypatch.setattr(approvals, "_STORE_PATH", tmp_path / "approvals.json")
    monkeypatch.setattr(jobs, "_STORE_PATH", tmp_path / "jobs.json")

client = TestClient(app)


def test_agent_thermal_map_skips_approval_gate():
    res = client.post("/api/agents/run", json={"city": "Jaipur", "intent": "thermal_map"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["boundary_status"] == "unavailable"
    assert data["ward_count"] is None
    assert data["steps_completed"] == ["supervisor", "data_quality", "report"]
    assert data.get("approval_id") is None


def test_agent_full_plan_creates_hitl_approval():
    res = client.post("/api/agents/run", json={"city": "Delhi", "intent": "full_plan"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["boundary_status"] == "municipal_outline"
    assert data["ward_count"] is None
    assert data["steps_completed"] == ["supervisor", "data_quality", "approval_gate", "report"]
    assert data["approval_status"] == "pending"
    assert data["approval_id"]

def test_registered_ward_source():
    data = client.post("/api/agents/run", json={"city":"Ahmedabad","intent":"heat_analysis"}).json()
    assert data["boundary_status"] == "municipal_wards"
    assert data["ward_count"] > 0

def test_city_task_rejects_unknown_city():
    assert client.post("/api/agents/city-task", json={"city":"No such city","action":"report"}).status_code==404


def test_concurrent_city_fetches_share_cache(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    import time
    from app.services import india_regions as regions

    calls = []
    cache = {}
    barrier = Barrier(6)

    def lookup(city, refresh):
        if city not in cache:
            calls.append(city)
            time.sleep(0.04)
            cache[city] = {"city": city}
        return cache[city]

    monkeypatch.setattr(regions, "_load_city_workspace", lookup)

    def request_city(i):
        barrier.wait(timeout=5)
        return regions.get_india_city_workspace("Delhi" if i % 2 else "delhi")

    with ThreadPoolExecutor(6) as pool:
        assert list(pool.map(request_city, range(6))) == [{"city": "Delhi"}] * 6
    assert calls == ["Delhi"]
