"""Reproducible spatial and cross-city ML/DL validation against real cached Landsat 8/9 rasters.

Zero synthetic data is used. Saves structured metrics to docs/validation/ml_validation_results.json
and optionally logs to MLflow when installed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from lightgbm import LGBMRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from xgboost import XGBRegressor

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))

from app.services.dl_suite import AVAILABLE_MODELS, get_dl_suite_status, run_dl_forward_check  # noqa: E402

LANDSAT_DIR = REPO / "backend" / "data" / "landsat"
INDEX_PATH = LANDSAT_DIR / "india_city_products.json"
OUT_PATH = REPO / "docs" / "validation" / "ml_validation_results.json"
MAX_SAMPLES_PER_CITY = 4000
RANDOM_STATE = 42


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    res = y_pred - y_true
    abs_res = np.abs(res)
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse": round(float(root_mean_squared_error(y_true, y_pred)), 4),
        "r2": round(float(r2_score(y_true, y_pred)), 4) if len(y_true) > 1 else 0.0,
        "bias": round(float(np.mean(res)), 4),
        "residual_std": round(float(np.std(res, ddof=1)) if len(res) > 1 else 0.0, 4),
        "p50_abs_err": round(float(np.percentile(abs_res, 50)), 4),
        "p90_abs_err": round(float(np.percentile(abs_res, 90)), 4),
    }


def _load_city_samples(city: str, product_id: str) -> dict[str, Any] | None:
    tif_path = LANDSAT_DIR / f"{product_id}.tif"
    meta_path = LANDSAT_DIR / f"{product_id}.json"
    if not tif_path.is_file() or not meta_path.is_file():
        return None
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    with rasterio.open(tif_path) as src:
        if src.count < 3:
            return None
        bands = src.read([1, 2, 3]).astype(np.float64)
        lst, ndvi, ndbi = bands[0], bands[1], bands[2]
        valid = np.isfinite(lst) & np.isfinite(ndvi) & np.isfinite(ndbi) & (lst > -20) & (lst < 80)
        rows, cols = np.where(valid)
        if len(rows) < 100:
            return None
        rng = np.random.default_rng(RANDOM_STATE)
        if len(rows) > MAX_SAMPLES_PER_CITY:
            idx = rng.choice(len(rows), size=MAX_SAMPLES_PER_CITY, replace=False)
            rows, cols = rows[idx], cols[idx]
        X = np.column_stack([ndvi[rows, cols], ndbi[rows, cols]])
        y = lst[rows, cols]
    return {
        "city": city,
        "product_id": product_id,
        "period": meta.get("period"),
        "latest_valid_acquisition": meta.get("latest_valid_acquisition"),
        "rows": rows,
        "cols": cols,
        "X": X,
        "y": y,
        "total_valid_pixels": int(valid.sum()),
        "sampled_pixels": int(len(y)),
    }


def _make_models() -> dict[str, Any]:
    return {
        "baseline_mean": DummyRegressor(strategy="mean"),
        "linear_regression": LinearRegression(),
        "ridge": Ridge(alpha=1.0),
        "random_forest": RandomForestRegressor(n_estimators=100, min_samples_leaf=2, random_state=RANDOM_STATE, n_jobs=2),
        "xgboost": XGBRegressor(n_estimators=100, max_depth=4, learning_rate=0.05, random_state=RANDOM_STATE, verbosity=0, n_jobs=2),
        "lightgbm": LGBMRegressor(n_estimators=100, max_depth=4, num_leaves=15, learning_rate=0.05, random_state=RANDOM_STATE, verbose=-1, n_jobs=2),
    }


def _spatial_buffered_split(cols: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Western 60% train, 10% buffer discarded, Eastern 30% test along pixel column axis."""
    q60, q70 = np.quantile(cols, [0.60, 0.70])
    train_mask = cols <= q60
    test_mask = cols >= q70
    return train_mask, test_mask


def run() -> dict[str, Any]:
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8")) if INDEX_PATH.is_file() else {}
    target_cities = ["ahmedabad", "delhi", "hyderabad"]
    datasets: dict[str, dict[str, Any]] = {}
    for c in target_cities:
        pid = index.get(c)
        if pid:
            ds = _load_city_samples(c.title(), pid)
            if ds:
                datasets[c.title()] = ds

    spatial_results: dict[str, Any] = {}
    for city, ds in datasets.items():
        tr_m, te_m = _spatial_buffered_split(ds["cols"])
        X_tr, y_tr = ds["X"][tr_m], ds["y"][tr_m]
        X_te, y_te = ds["X"][te_m], ds["y"][te_m]
        city_out: dict[str, Any] = {
            "product_id": ds["product_id"],
            "period": ds["period"],
            "latest_valid_acquisition": ds["latest_valid_acquisition"],
            "total_valid_pixels": ds["total_valid_pixels"],
            "train_n": int(len(y_tr)),
            "test_n": int(len(y_te)),
            "buffer_dropped_n": int(len(ds["y"]) - len(y_tr) - len(y_te)),
            "models": {},
        }
        for name, model in _make_models().items():
            model.fit(X_tr, y_tr)
            city_out["models"][name] = {
                "train": _metrics(y_tr, model.predict(X_tr)),
                "spatial_test": _metrics(y_te, model.predict(X_te)),
            }
        spatial_results[city] = city_out

    cross_city: dict[str, Any] = {}
    city_names = list(datasets.keys())
    if len(city_names) >= 2:
        for test_city in city_names:
            train_cities = [c for c in city_names if c != test_city]
            X_tr = np.vstack([datasets[c]["X"] for c in train_cities])
            y_tr = np.concatenate([datasets[c]["y"] for c in train_cities])
            X_te, y_te = datasets[test_city]["X"], datasets[test_city]["y"]
            out: dict[str, Any] = {
                "train_cities": train_cities,
                "test_city": test_city,
                "train_n": int(len(y_tr)),
                "test_n": int(len(y_te)),
                "models": {},
            }
            for name, model in _make_models().items():
                model.fit(X_tr, y_tr)
                out["models"][name] = {
                    "train": _metrics(y_tr, model.predict(X_tr)),
                    "cross_city_test": _metrics(y_te, model.predict(X_te)),
                }
            cross_city[f"holdout_{test_city.lower()}"] = out

    dl_status = get_dl_suite_status()
    dl_checks = {m: run_dl_forward_check(m) for m in AVAILABLE_MODELS}
    weight_files = sorted(str(p.name) for p in (REPO / "backend" / "models").glob("*.pt")) + sorted(
        str(p.name) for p in (REPO / "backend" / "models").glob("*.pth")
    )

    payload = {
        "random_state": RANDOM_STATE,
        "features": ["ndvi", "ndbi"],
        "target": "lst_c",
        "spatial_holdout": spatial_results,
        "cross_city_holdout": cross_city,
        "temporal_holdout": {
            "status": "limited_single_composite_per_city",
            "note": "Each cached city index entry maps to a single seasonal composite GeoTIFF; multi-date pixel time series are required for rigorous temporal holdout validation.",
        },
        "dl_audit": {
            "status": dl_status,
            "forward_checks": dl_checks,
            "saved_weight_files": weight_files,
        },
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH}")
    print(f"Cities validated: {list(datasets.keys())}")
    for city, res in spatial_results.items():
        print(f"\n[{city}] train={res['train_n']} test={res['test_n']} buffer={res['buffer_dropped_n']}")
        for m, vals in res["models"].items():
            st = vals["spatial_test"]
            print(f"  {m:18s} spatial_test RMSE={st['rmse']:.3f} MAE={st['mae']:.3f} R2={st['r2']:.3f} bias={st['bias']:+.3f}")
    return payload


if __name__ == "__main__":
    run()
