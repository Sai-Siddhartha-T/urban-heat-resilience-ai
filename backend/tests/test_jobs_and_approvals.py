"""Tests for /api/jobs and /api/approvals routers."""
from fastapi.testclient import TestClient

from app.main import app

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
