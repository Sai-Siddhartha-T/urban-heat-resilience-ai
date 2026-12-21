"""Tests for /api/jobs and /api/approvals routers."""
from fastapi.testclient import TestClient

from app.main import app

import pytest
from app.services import approvals, jobs

@pytest.fixture(autouse=True)
def isolated_records(tmp_path, monkeypatch):
    monkeypatch.setattr(approvals, "_STORE_PATH", tmp_path / "approvals.json")
    monkeypatch.setattr(jobs, "_STORE_PATH", tmp_path / "jobs.json")

client = TestClient(app)


def test_jobs_create_get_list():
    res = client.post("/api/jobs", json={"kind": "landsat_refresh", "inputs": {"city": "Jaipur"}})
    assert res.status_code == 201, res.text
    job = res.json()
    assert job["kind"] == "landsat_refresh"
    assert job["status"] == "queued"

    fetched = client.get(f"/api/jobs/{job['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == job["id"]

    listing = client.get("/api/jobs")
    assert listing.status_code == 200
    assert any(j["id"] == job["id"] for j in listing.json()["jobs"])

    missing = client.get("/api/jobs/nonexistent-id")
    assert missing.status_code == 404


def test_approvals_create_list_decide():
    res = client.post(
        "/api/approvals",
        json={
            "city": "Lucknow",
            "workflow_id": "wf-test-001",
            "summary": "Review cool-roof allocation across top 3 hotspots.",
            "evidence": {"hotspots": 3},
        },
    )
    assert res.status_code == 201, res.text
    rec = res.json()
    assert rec["status"] == "pending"

    listing = client.get("/api/approvals?status=pending")
    assert listing.status_code == 200
    assert any(a["id"] == rec["id"] for a in listing.json()["approvals"])

    decided = client.post(
        f"/api/approvals/{rec['id']}/decide",
        json={"decision": "approved", "reviewer": "city-analyst", "decision_note": "Verified against Landsat composite."},
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "approved"
    assert decided.json()["reviewer"] == "city-analyst"
    assert decided.json()["decided_at"] is not None


def test_city_filters_before_limit():
    first = jobs.create_job("city_report", {"city": "Agartala"})
    review = approvals.create_approval("Agartala", "one", "Review plan")
    jobs.create_job("city_report", {"city": "Delhi"})
    approvals.create_approval("Delhi", "two", "Review plan")
    assert client.get("/api/jobs?city=agartala&limit=1").json()["jobs"] == [first]
    assert client.get("/api/approvals?city=Agartala&limit=1").json()["approvals"] == [review]
    assert client.get("/api/approvals?city=Agartala&status=approved").json()["approvals"] == []



def test_review_retries_preserve_first_decision():
    record = approvals.create_approval("Delhi", "plan", "Review")
    url = f"/api/approvals/{record['id']}/decide"
    first = client.post(url, json={"decision": "approved", "reviewer": "A"})
    assert first.status_code == 200
    assert client.post(url, json={"decision": "approved", "reviewer": "B"}).json() == first.json()
    assert client.post(url, json={"decision": "rejected", "reviewer": "B"}).status_code == 409
    assert approvals.list_approvals() == [first.json()]


@pytest.mark.parametrize("invalid", ["{", "[]", '{"item": {}}'])
def test_unreadable_reviews_cannot_be_overwritten(invalid):
    approvals._STORE_PATH.write_text(invalid)
    with pytest.raises(RuntimeError):
        approvals.create_approval("Delhi", "plan", "Review")
    assert approvals._STORE_PATH.read_text() == invalid
