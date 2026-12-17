"""Spatial hotspot statistics, LISA clustering, density clustering, and thermal anomaly detection.

Implements:
- Getis-Ord Gi*: Statistically significant hot spots and cold spots (z-score, p-value, confidence tier).
- Local Moran's I (LISA): Statistically significant spatial clusters (HH, LL) and spatial outliers (HL, LH).
- DBSCAN: Density-based spatial clustering of elevated-temperature zones (explicitly non-inferential).
- Isolation Forest: Multivariate thermal & environmental anomaly detection.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import scipy.stats
from sklearn.cluster import DBSCAN
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from app.services.features import extract_coordinates


DBSCAN_CAVEAT = (
    "DBSCAN identifies density-based spatial clusters of elevated-temperature zones; "
    "it does NOT establish statistical significance. Use Getis-Ord Gi* and Local Moran's I "
    "for statistically significant hotspot and cluster inference."
)


def _safe_float(val: Any, default: float = 0.0) -> float:
    """Convert value to finite float, returning default for None/NaN/inf."""
    if val is None:
        return default
    try:
        f = float(val)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def _first_valid_float(props: Dict[str, Any], keys: Sequence[str], default: float = 0.0) -> float:
    """Return the first finite numeric value among keys (preserving 0.0)."""
    for k in keys:
        if k in props and props[k] is not None:
            try:
                f = float(props[k])
                if math.isfinite(f):
                    return f
            except (TypeError, ValueError):
                continue
    return default


def _pairwise_distances_km(coords: np.ndarray) -> np.ndarray:
    """Approximate pairwise Euclidean distance in km from [lon, lat] degrees."""
    n = len(coords)
    if n == 0:
        return np.zeros((0, 0), dtype=float)
    mean_lat_rad = math.radians(float(np.mean(coords[:, 1])))
    km_per_deg_lat = 111.32
    km_per_deg_lon = 111.32 * max(0.1, math.cos(mean_lat_rad))
    scaled = np.column_stack([coords[:, 0] * km_per_deg_lon, coords[:, 1] * km_per_deg_lat])
    diff = scaled[:, np.newaxis, :] - scaled[np.newaxis, :, :]
    return np.sqrt(np.sum(diff ** 2, axis=-1))


def compute_getis_ord_gi_star(
    coords: Sequence[Sequence[float]] | np.ndarray,
    values: Sequence[float] | np.ndarray,
) -> List[Dict[str, Any]]:
    """Compute Getis-Ord Gi* z-scores, p-values, and hotspot/coldspot classifications."""
    coords_arr = np.asarray(coords, dtype=float)
    x = np.nan_to_num(np.asarray(values, dtype=float), nan=0.0, posinf=0.0, neginf=0.0)
    n = len(x)

    if n == 0:
        return []
    if n < 4 or float(np.std(x)) == 0.0:
        return [
            {
                "gi_z": 0.0,
                "gi_p": 1.0,
                "gi_classification": "not_significant",
            }
            for _ in range(n)
        ]

    dists = _pairwise_distances_km(coords_arr)
    non_zero = dists[dists > 0]
    min_d = float(np.min(non_zero)) if len(non_zero) > 0 else 1.0
    # Include self-weight w_ii > 0 as required by Gi*
    safe_dists = np.where(dists == 0.0, max(min_d, 0.25), dists)
    W = 1.0 / safe_dists

    x_bar = float(np.mean(x))
    s = float(np.sqrt(np.mean(x ** 2) - x_bar ** 2))
    if s <= 1e-12:
        return [
            {"gi_z": 0.0, "gi_p": 1.0, "gi_classification": "not_significant"}
            for _ in range(n)
        ]

    results: List[Dict[str, Any]] = []
    for i in range(n):
        w_i = W[i]
        sum_w = float(np.sum(w_i))
        sum_w2 = float(np.sum(w_i ** 2))
        num = float(np.sum(w_i * x)) - x_bar * sum_w
        denom_inner = (n * sum_w2 - sum_w ** 2) / max(1, n - 1)
        denom = s * math.sqrt(max(1e-12, denom_inner))
        z = num / denom if denom > 1e-12 else 0.0
        p = float(2.0 * scipy.stats.norm.sf(abs(z)))

        if p <= 0.01:
            cls = "hotspot_99" if z > 0 else "coldspot_99"
        elif p <= 0.05:
            cls = "hotspot_95" if z > 0 else "coldspot_95"
        elif p <= 0.10:
            cls = "hotspot_90" if z > 0 else "coldspot_90"
        else:
            cls = "not_significant"

        results.append({
            "gi_z": round(float(z), 4),
            "gi_p": round(float(p), 6),
            "gi_classification": cls,
        })
    return results


def compute_local_morans_i(
    coords: Sequence[Sequence[float]] | np.ndarray,
    values: Sequence[float] | np.ndarray,
    alpha: float = 0.05,
) -> List[Dict[str, Any]]:
    """Compute Local Moran's I (LISA) cluster and outlier classifications (HH, LL, HL, LH)."""
    coords_arr = np.asarray(coords, dtype=float)
    x = np.nan_to_num(np.asarray(values, dtype=float), nan=0.0, posinf=0.0, neginf=0.0)
    n = len(x)

    if n == 0:
        return []
    if n < 5 or float(np.std(x)) == 0.0:
        return [
            {
                "lisa_i": 0.0,
                "lisa_z": 0.0,
                "lisa_p": 1.0,
                "lisa_cluster": "not_significant",
            }
            for _ in range(n)
        ]

    dists = _pairwise_distances_km(coords_arr)
    np.fill_diagonal(dists, np.inf)
    dists = np.where(dists == 0.0, 1e-4, dists)
    W = 1.0 / dists
    np.fill_diagonal(W, 0.0)
    row_sums = W.sum(axis=1, keepdims=True)
    row_sums = np.where(row_sums == 0.0, 1.0, row_sums)
    W = W / row_sums

    z = x - float(np.mean(x))
    m2 = float(np.sum(z ** 2)) / n
    m4 = float(np.sum(z ** 4)) / n
    b2 = (m4 / (m2 ** 2)) if m2 > 1e-12 else 3.0

    results: List[Dict[str, Any]] = []
    for i in range(n):
        w_i = W[i]
        lag_i = float(np.sum(w_i * z))
        local_i = (float(z[i]) / m2) * lag_i if m2 > 1e-12 else 0.0

        wi_sum = float(np.sum(w_i))
        wi2_sum = float(np.sum(w_i ** 2))
        e_i = -wi_sum / max(1, n - 1)
        var_i = (
            (wi2_sum * (n - b2) / max(1, n - 1))
            + ((wi_sum ** 2 - wi2_sum) * (2.0 * b2 - n) / max(1, (n - 1) * (n - 2)))
            - (e_i ** 2)
        )
        sd_i = math.sqrt(max(1e-12, var_i))
        z_score = (local_i - e_i) / sd_i
        p_val = float(2.0 * scipy.stats.norm.sf(abs(z_score)))

        if p_val <= alpha:
            if z[i] >= 0 and lag_i >= 0:
                cluster = "HH"
            elif z[i] < 0 and lag_i < 0:
                cluster = "LL"
            elif z[i] >= 0 and lag_i < 0:
                cluster = "HL"
            else:
                cluster = "LH"
        else:
            cluster = "not_significant"

        results.append({
            "lisa_i": round(float(local_i), 4),
            "lisa_z": round(float(z_score), 4),
            "lisa_p": round(float(p_val), 6),
            "lisa_cluster": cluster,
        })
    return results


def compute_dbscan_clusters(
    coords: Sequence[Sequence[float]] | np.ndarray,
    values: Sequence[float] | np.ndarray,
    eps_km: Optional[float] = None,
    min_samples: int = 3,
    temp_quantile: float = 0.70,
) -> Dict[str, Any]:
    """Run DBSCAN density-based clustering on elevated-temperature zones."""
    coords_arr = np.asarray(coords, dtype=float)
    x = np.nan_to_num(np.asarray(values, dtype=float), nan=0.0, posinf=0.0, neginf=0.0)
    n = len(x)

    if n < min_samples:
        return {
            "labels": [-1] * n,
            "cluster_count": 0,
            "clustered_zone_count": 0,
            "eps_km": 0.0,
            "caveat": DBSCAN_CAVEAT,
        }

    threshold = float(np.quantile(x, temp_quantile))
    hot_mask = x >= threshold
    hot_indices = np.where(hot_mask)[0]

    labels = [-1] * n
    if len(hot_indices) < min_samples:
        return {
            "labels": labels,
            "cluster_count": 0,
            "clustered_zone_count": 0,
            "eps_km": 0.0,
            "caveat": DBSCAN_CAVEAT,
        }

    dists = _pairwise_distances_km(coords_arr)
    if eps_km is None:
        # Adaptive eps: 1.8x median nearest-neighbor distance across all zones
        np.fill_diagonal(dists, np.inf)
        nn_dists = np.min(dists, axis=1)
        eps_km = max(0.8, float(np.median(nn_dists)) * 1.8)
        np.fill_diagonal(dists, 0.0)

    hot_dists = dists[np.ix_(hot_indices, hot_indices)]
    db = DBSCAN(eps=eps_km, min_samples=min_samples, metric="precomputed")
    hot_labels = db.fit_predict(hot_dists)

    for idx, lbl in zip(hot_indices, hot_labels):
        labels[int(idx)] = int(lbl)

    unique_clusters = {int(l) for l in hot_labels if l >= 0}
    clustered_count = sum(1 for l in hot_labels if l >= 0)
    return {
        "labels": labels,
        "cluster_count": len(unique_clusters),
        "clustered_zone_count": clustered_count,
        "eps_km": round(float(eps_km), 3),
        "threshold_value": round(threshold, 3),
        "caveat": DBSCAN_CAVEAT,
    }


def compute_isolation_forest_anomalies(
    features: List[Dict[str, Any]],
    contamination: float = 0.10,
) -> List[Dict[str, Any]]:
    """Detect multivariate thermal & environmental anomalies using Isolation Forest."""
    n = len(features)
    if n < 6:
        return [{"is_anomaly": False, "anomaly_score": 0.0} for _ in range(n)]

    cols = ["predicted_suhii", "ndvi", "ndbi", "ndwi", "building_density"]
    rows = []
    for f in features:
        p = f.get("properties", f)
        rows.append([_safe_float(p.get(c), 0.0) for c in cols])

    X = StandardScaler().fit_transform(np.asarray(rows, dtype=float))
    iso = IsolationForest(
        contamination=min(0.25, max(0.05, contamination)),
        random_state=42,
        n_estimators=100,
    )
    preds = iso.fit_predict(X)
    scores = -iso.decision_function(X)  # higher = more anomalous

    return [
        {
            "is_anomaly": bool(pred == -1),
            "anomaly_score": round(float(score), 4),
        }
        for pred, score in zip(preds, scores)
    ]


def analyze_spatial_statistics(features: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Run Getis-Ord Gi*, Local Moran's I, DBSCAN, and Isolation Forest across city zones."""
    if not features:
        return {
            "zone_count": 0,
            "summary": {
                "gi_hotspots_95": 0,
                "gi_coldspots_95": 0,
                "lisa_hh": 0,
                "lisa_ll": 0,
                "lisa_outliers": 0,
                "dbscan_clusters": 0,
                "thermal_anomalies": 0,
            },
            "dbscan_caveat": DBSCAN_CAVEAT,
            "zones": [],
        }

    coords = extract_coordinates(features)
    values = np.array(
        [
            _first_valid_float(
                f.get("properties", {}),
                ("predicted_suhii", "observed_suhii", "lst"),
                default=0.0,
            )
            for f in features
        ],
        dtype=float,
    )

    gi_res = compute_getis_ord_gi_star(coords, values)
    lisa_res = compute_local_morans_i(coords, values)
    dbscan_res = compute_dbscan_clusters(coords, values)
    iso_res = compute_isolation_forest_anomalies(features)

    zones_out = []
    for i, f in enumerate(features):
        p = f.get("properties", {})
        zones_out.append({
            "zone_id": p.get("id", f"zone-{i}"),
            "name": p.get("name", p.get("id", f"zone-{i}")),
            "predicted_suhii": round(float(values[i]), 3),
            **gi_res[i],
            **lisa_res[i],
            "dbscan_cluster": dbscan_res["labels"][i],
            **iso_res[i],
        })

    summary = {
        "gi_hotspots_95": sum(1 for r in gi_res if r["gi_classification"] in ("hotspot_99", "hotspot_95")),
        "gi_coldspots_95": sum(1 for r in gi_res if r["gi_classification"] in ("coldspot_99", "coldspot_95")),
        "lisa_hh": sum(1 for r in lisa_res if r["lisa_cluster"] == "HH"),
        "lisa_ll": sum(1 for r in lisa_res if r["lisa_cluster"] == "LL"),
        "lisa_outliers": sum(1 for r in lisa_res if r["lisa_cluster"] in ("HL", "LH")),
        "dbscan_clusters": dbscan_res["cluster_count"],
        "dbscan_clustered_zones": dbscan_res["clustered_zone_count"],
        "dbscan_eps_km": dbscan_res["eps_km"],
        "thermal_anomalies": sum(1 for r in iso_res if r["is_anomaly"]),
    }

    return {
        "zone_count": len(features),
        "summary": summary,
        "dbscan_caveat": DBSCAN_CAVEAT,
        "zones": zones_out,
    }
