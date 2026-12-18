"""Tests for the unified 8-model ML Suite (/api/models/suite)."""
import numpy as np
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ml_suite_runs_all_8_models():
    rng = np.random.default_rng(7)
    X = rng.normal(size=(40, 3))
    y = (35.0 + 2.5 * X[:, 0] - 1.8 * X[:, 1] + rng.normal(scale=0.3, size=40)).tolist()
    coords = rng.uniform(low=0.0, high=1.0, size=(40, 2)).tolist()
    labels = ["high" if v >= 35.0 else "low" for v in y]

    res = client.post(
        "/api/models/suite",
        json={
            "X": X.tolist(),
            "y": y,
            "coords": coords,
            "labels": labels,
            "n_clusters": 3,
            "contamination": 0.1,
            "eps": 0.35,
            "min_samples": 2,
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    for key in (
        "linear_regression",
        "ridge",
        "lasso",
        "random_forest_regressor",
        "xgboost",
        "lightgbm",
    ):
        assert key in data["regressors"]
        assert "rmse" in data["regressors"][key]
    assert data["best_regressor"] in data["regressors"]
    assert data["isolation_forest"]["anomaly_count"] >= 1
    assert data["kmeans"]["n_clusters"] == 3
    assert len(data["kmeans"]["labels"]) == 40
    assert len(data["dbscan"]["labels"]) == 40
    assert data["random_forest_classifier"]["status"] == "trained"
    assert 0.0 <= data["random_forest_classifier"]["accuracy"] <= 1.0
