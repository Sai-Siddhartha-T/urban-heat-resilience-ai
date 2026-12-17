import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.spatial_stats import (
    DBSCAN_CAVEAT,
    analyze_spatial_statistics,
    compute_dbscan_clusters,
    compute_getis_ord_gi_star,
    compute_isolation_forest_anomalies,
    compute_local_morans_i,
)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_getis_ord_gi_star_identifies_clustered_hotspot_and_coldspot():
    # 4x4 grid: top-right cluster hot (8.0), bottom-left cluster cold (1.0), middle moderate (3.5)
    coords = []
    values = []
    for r in range(4):
        for c in range(4):
            coords.append([72.50 + c * 0.02, 23.00 + r * 0.02])
            if r >= 2 and c >= 2:
                values.append(8.0)
            elif r <= 1 and c <= 1:
                values.append(1.0)
            else:
                values.append(3.5)

    res = compute_getis_ord_gi_star(coords, values)
    assert len(res) == 16
    # Hot corner (r=3, c=3 -> index 15) should have positive z-score and hotspot classification
    assert res[15]["gi_z"] > 1.96
    assert res[15]["gi_classification"].startswith("hotspot_")
    # Cold corner (r=0, c=0 -> index 0) should have negative z-score and coldspot classification
    assert res[0]["gi_z"] < -1.96
    assert res[0]["gi_classification"].startswith("coldspot_")


def test_getis_ord_and_lisa_handle_small_sample_gracefully():
    coords = [[72.5, 23.0], [72.52, 23.02]]
    values = [4.0, 5.0]
    gi = compute_getis_ord_gi_star(coords, values)
    lisa = compute_local_morans_i(coords, values)
    assert all(r["gi_classification"] == "not_significant" for r in gi)
    assert all(r["lisa_cluster"] == "not_significant" for r in lisa)


def test_local_morans_i_detects_hh_and_ll_clusters():
    coords = []
    values = []
    for r in range(4):
        for c in range(4):
            coords.append([72.50 + c * 0.02, 23.00 + r * 0.02])
            values.append(8.5 if (r >= 2 and c >= 2) else 1.5 if (r <= 1 and c <= 1) else 4.0)

    res = compute_local_morans_i(coords, values, alpha=0.10)
    clusters = {r["lisa_cluster"] for r in res}
    assert "HH" in clusters or "LL" in clusters


def test_dbscan_and_isolation_forest():
    coords = [[72.50 + i * 0.01, 23.00 + (i % 3) * 0.01] for i in range(12)]
    values = [2.0, 2.2, 2.5, 2.1, 6.2, 6.5, 6.8, 6.4, 2.3, 2.4, 6.6, 2.0]
    db = compute_dbscan_clusters(coords, values, min_samples=3, temp_quantile=0.65)
    assert db["caveat"] == DBSCAN_CAVEAT
    assert len(db["labels"]) == 12
    assert db["cluster_count"] >= 1

    features = [
        {
            "properties": {
                "id": f"z-{i}",
                "predicted_suhii": values[i],
                "ndvi": 0.05 if i == 6 else 0.30,
                "ndbi": 0.45 if i == 6 else 0.10,
                "ndwi": -0.25 if i == 6 else 0.0,
                "building_density": 0.9 if i == 6 else 0.35,
            }
        }
        for i in range(12)
    ]
    iso = compute_isolation_forest_anomalies(features, contamination=0.1)
    assert len(iso) == 12
    assert any(r["is_anomaly"] for r in iso)


def test_spatial_stats_and_xai_drivers_endpoints(client):
    resp = client.get("/api/heat/spatial-stats", params={"city": "Ahmedabad", "mode": "demo"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["city"] == "Ahmedabad"
    assert body["zone_count"] > 0
    assert "gi_hotspots_95" in body["summary"]
    assert "lisa_hh" in body["summary"]
    assert "dbscan_clusters" in body["summary"]
    assert "thermal_anomalies" in body["summary"]
    assert body["dbscan_caveat"] == DBSCAN_CAVEAT
    assert len(body["zones"]) == body["zone_count"]

    drv = client.get("/api/xai/drivers", params={"city": "Ahmedabad", "feature": "ndvi", "mode": "demo"})
    assert drv.status_code == 200
    drv_body = drv.json()
    assert drv_body["feature"] == "ndvi"
    assert len(drv_body["pdp"]) > 1
    assert len(drv_body["ice_samples"]) >= 1
    assert len(drv_body["permutation_importance"]) >= 1
    assert "statistical associations" in drv_body["note"]


def test_spatial_stats_preserves_zero_suhii_and_handles_nan_and_empty():
    empty_res = analyze_spatial_statistics([])
    assert empty_res["zone_count"] == 0
    assert empty_res["zones"] == []

    # Zone 0 has predicted_suhii == 0.0 and lst == 42.0; must NOT fall back to lst=42.0!
    # Zone 1 has NaN values in environmental features; must not crash IsolationForest.
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [72.50 + i * 0.01, 23.00 + (i % 3) * 0.01]},
            "properties": {
                "id": f"z-{i}",
                "name": f"Zone {i}",
                "predicted_suhii": 0.0 if i == 0 else float("nan") if i == 1 else 2.5 + (i % 3),
                "lst": 42.0 if i == 0 else 36.0,
                "ndvi": float("nan") if i == 1 else 0.25,
                "ndbi": 0.15,
                "ndwi": -0.1,
                "building_density": float("nan") if i == 1 else 0.4,
            },
        }
        for i in range(8)
    ]

    res = analyze_spatial_statistics(features)
    assert res["zone_count"] == 8
    assert res["zones"][0]["predicted_suhii"] == 0.0
    for z in res["zones"]:
        assert np.isfinite(z["gi_z"])
        assert np.isfinite(z["lisa_z"])
        assert np.isfinite(z["anomaly_score"])
