"""Tests for LangGraph + LangChain workflow (/api/agents/run)."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_agent_thermal_map_skips_approval_gate():
    res = client.post("/api/agents/run", json={"city": "Jaipur", "intent": "thermal_map"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["boundary_status"] == "municipal_wards"
    assert data["ward_count"] == 250
    assert data["steps_completed"] == ["supervisor", "data_quality", "report"]
    assert data.get("approval_id") is None


def test_agent_full_plan_creates_hitl_approval():
    res = client.post("/api/agents/run", json={"city": "Delhi", "intent": "full_plan"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["boundary_status"] == "municipal_wards"
    assert data["ward_count"] == 235
    assert data["steps_completed"] == ["supervisor", "data_quality", "approval_gate", "report"]
    assert data["approval_status"] == "pending"
    assert data["approval_id"]
