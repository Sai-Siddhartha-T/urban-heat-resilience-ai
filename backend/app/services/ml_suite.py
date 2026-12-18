"""Unified Heatwise ML Model Suite covering all 8 requested models with real-time execution."""
from __future__ import annotations

from typing import Any

import numpy as np
from lightgbm import LGBMRegressor
from sklearn.cluster import DBSCAN, KMeans
from sklearn.ensemble import IsolationForest, RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import Lasso, LinearRegression, Ridge
from sklearn.metrics import accuracy_score, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor


def run_ml_suite(
    X: list[list[float]],
    y: list[float],
    coords: list[list[float]] | None = None,
    labels: list[str] | None = None,
    n_clusters: int = 3,
    contamination: float = 0.1,
    eps: float = 0.5,
    min_samples: int = 3,
    random_state: int = 42,
) -> dict[str, Any]:
    """Train and evaluate all 8 requested ML models on the supplied feature matrix."""
    X_arr = np.asarray(X, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    if X_arr.ndim != 2 or len(X_arr) < 10:
        raise ValueError("At least 10 rows of 2D feature data are required.")
    if len(y_arr) != len(X_arr):
        raise ValueError("X and y must have the same number of rows.")

    X_train, X_test, y_train, y_test = train_test_split(
        X_arr, y_arr, test_size=0.25, random_state=random_state
    )

    regressors = {
        "linear_regression": LinearRegression(),
        "ridge": Ridge(alpha=1.0),
        "lasso": Lasso(alpha=0.1, max_iter=5000),
        "random_forest_regressor": RandomForestRegressor(n_estimators=50, random_state=random_state),
        "xgboost": XGBRegressor(n_estimators=50, max_depth=4, learning_rate=0.1, random_state=random_state, verbosity=0),
        "lightgbm": LGBMRegressor(n_estimators=50, learning_rate=0.1, random_state=random_state, verbose=-1),
    }

    regression_results: dict[str, dict[str, float]] = {}
    for name, model in regressors.items():
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        regression_results[name] = {
            "rmse": float(root_mean_squared_error(y_test, preds)),
            "r2": float(r2_score(y_test, preds)) if len(y_test) > 1 else 0.0,
        }

    best_model = min(regression_results.items(), key=lambda kv: kv[1]["rmse"])[0]

    # Isolation Forest anomaly detection
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_arr)
    iso = IsolationForest(contamination=min(max(contamination, 0.01), 0.49), random_state=random_state)
    iso_labels = iso.fit_predict(X_scaled)
    anomaly_indices = [int(i) for i, lbl in enumerate(iso_labels) if lbl == -1]

    # K-Means clustering
    k = max(2, min(n_clusters, len(X_arr) - 1))
    kmeans = KMeans(n_clusters=k, n_init="auto", random_state=random_state)
    km_labels = [int(c) for c in kmeans.fit_predict(X_scaled)]

    # DBSCAN spatial hotspot clustering
    db_input = np.asarray(coords, dtype=float) if coords is not None and len(coords) == len(X_arr) else X_scaled
    db = DBSCAN(eps=eps, min_samples=max(1, min_samples))
    db_labels = [int(c) for c in db.fit_predict(db_input)]
    db_cluster_count = len({c for c in db_labels if c != -1})

    # Random Forest Classifier (only when labelled data is provided)
    classifier_result: dict[str, Any]
    if labels is not None and len(labels) == len(X_arr) and len(set(labels)) >= 2:
        y_cls = np.asarray(labels)
        Xc_train, Xc_test, yc_train, yc_test = train_test_split(
            X_arr, y_cls, test_size=0.25, random_state=random_state
        )
        clf = RandomForestClassifier(n_estimators=50, random_state=random_state)
        clf.fit(Xc_train, yc_train)
        yc_pred = clf.predict(Xc_test)
        classifier_result = {
            "status": "trained",
            "accuracy": float(accuracy_score(yc_test, yc_pred)),
            "classes": sorted({str(c) for c in y_cls}),
        }
    else:
        classifier_result = {
            "status": "unavailable",
            "reason": "Labelled risk categories (>= 2 distinct classes) are required to train Random Forest Classifier.",
        }

    return {
        "rows": len(X_arr),
        "features": X_arr.shape[1],
        "best_regressor": best_model,
        "regressors": regression_results,
        "isolation_forest": {
            "anomaly_count": len(anomaly_indices),
            "anomaly_indices": anomaly_indices,
        },
        "kmeans": {
            "n_clusters": k,
            "labels": km_labels,
        },
        "dbscan": {
            "cluster_count": db_cluster_count,
            "noise_count": sum(1 for c in db_labels if c == -1),
            "labels": db_labels,
        },
        "random_forest_classifier": classifier_result,
    }
