"""Unified Heatwise Explainability & Spatial Statistics Suite."""
from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import partial_dependence, permutation_importance


def _distance_weights(coords: np.ndarray, k: int = 4) -> np.ndarray:
    n = len(coords)
    k = max(1, min(k, n - 1))
    dists = np.linalg.norm(coords[:, None, :] - coords[None, :, :], axis=2)
    W = np.zeros((n, n), dtype=float)
    for i in range(n):
        order = np.argsort(dists[i])
        neighbors = [j for j in order if j != i][:k]
        for j in neighbors:
            W[i, j] = 1.0
    row_sums = W.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1.0
    return W / row_sums


def compute_local_morans_i(values: np.ndarray, coords: np.ndarray, k: int = 4) -> dict[str, Any]:
    W = _distance_weights(coords, k=k)
    z = values - np.mean(values)
    denom = float(np.mean(z ** 2)) or 1.0
    lag = W @ z
    local_i = (z / denom) * lag
    global_i = float(np.mean(local_i))
    return {
        "method": "Local Moran's I (k-nearest row-standardized weights)",
        "global_morans_i": global_i,
        "local_i": [float(v) for v in local_i],
        "high_high_indices": [int(i) for i in range(len(values)) if z[i] > 0 and lag[i] > 0 and local_i[i] > 0],
    }


def compute_getis_ord_gi_star(values: np.ndarray, coords: np.ndarray, k: int = 4) -> dict[str, Any]:
    n = len(values)
    W = _distance_weights(coords, k=k)
    np.fill_diagonal(W, 1.0)
    mean_x = float(np.mean(values))
    std_x = float(np.std(values)) or 1.0
    sum_w = W.sum(axis=1)
    sum_w2 = (W ** 2).sum(axis=1)
    denom = std_x * np.sqrt(np.maximum((n * sum_w2 - sum_w ** 2) / max(n - 1, 1), 1e-12))
    z_scores = (W @ values - mean_x * sum_w) / denom
    return {
        "method": "Getis-Ord Gi* (self-inclusive k-nearest weights)",
        "z_scores": [float(v) for v in z_scores],
        "hotspot_95_indices": [int(i) for i, z in enumerate(z_scores) if z >= 1.96],
        "coldspot_95_indices": [int(i) for i, z in enumerate(z_scores) if z <= -1.96],
    }


def run_xai_and_spatial_suite(
    X: list[list[float]],
    y: list[float],
    feature_names: list[str] | None = None,
    coords: list[list[float]] | None = None,
    instance_index: int = 0,
    k_neighbors: int = 4,
    random_state: int = 42,
) -> dict[str, Any]:
    X_arr = np.asarray(X, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    if X_arr.ndim != 2 or len(X_arr) < 10:
        raise ValueError("At least 10 rows of 2D feature data are required.")
    if len(y_arr) != len(X_arr):
        raise ValueError("X and y must have the same number of rows.")

    n_features = X_arr.shape[1]
    names = feature_names if feature_names and len(feature_names) == n_features else [f"f{i}" for i in range(n_features)]
    idx = max(0, min(instance_index, len(X_arr) - 1))

    model = RandomForestRegressor(n_estimators=50, random_state=random_state)
    model.fit(X_arr, y_arr)

    # Permutation Importance
    perm = permutation_importance(model, X_arr, y_arr, n_repeats=5, random_state=random_state)
    perm_imp = {
        names[i]: float(perm.importances_mean[i]) for i in range(n_features)
    }

    # Partial Dependence (feature 0)
    pdp = partial_dependence(model, X_arr, features=[0], grid_resolution=8)
    pdp_result = {
        "feature": names[0],
        "grid_values": [float(v) for v in pdp["grid_values"][0]],
        "average_prediction": [float(v) for v in pdp["average"][0]],
    }

    # SHAP / TreeSHAP (optional dependency check)
    treeshap_result: dict[str, Any]
    try:
        import shap

        explainer = shap.TreeExplainer(model)
        vals = explainer.shap_values(X_arr[idx : idx + 1])
        row = np.asarray(vals)[0]
        treeshap_result = {
            "status": "computed",
            "method": "TreeSHAP",
            "base_value": float(np.asarray(explainer.expected_value).reshape(-1)[0]),
            "contributions": {names[i]: float(row[i]) for i in range(n_features)},
            "non_causal_note": "SHAP values describe model associations, not causal cooling effects.",
        }
    except Exception as exc:
        treeshap_result = {"status": "unavailable", "reason": str(exc)}

    # LIME (optional dependency check)
    try:
        import lime.lime_tabular  # type: ignore[import-not-found]

        lime_status: dict[str, Any] = {"status": "available", "library": "lime"}
    except ImportError:
        lime_status = {
            "status": "unavailable",
            "reason": "Optional package 'lime' is not installed in this environment.",
        }

    # Spatial statistics (Local Moran's I + Getis-Ord Gi*)
    if coords is not None and len(coords) == len(X_arr):
        coords_arr = np.asarray(coords, dtype=float)
        moran = compute_local_morans_i(y_arr, coords_arr, k=k_neighbors)
        gi_star = compute_getis_ord_gi_star(y_arr, coords_arr, k=k_neighbors)
    else:
        moran = {"status": "unavailable", "reason": "Coordinates (coords) are required for Local Moran's I."}
        gi_star = {"status": "unavailable", "reason": "Coordinates (coords) are required for Getis-Ord Gi*."}

    return {
        "rows": len(X_arr),
        "features": names,
        "instance_index": idx,
        "permutation_importance": perm_imp,
        "partial_dependence": pdp_result,
        "shap_treeshap": treeshap_result,
        "lime": lime_status,
        "local_morans_i": moran,
        "getis_ord_gi_star": gi_star,
    }
