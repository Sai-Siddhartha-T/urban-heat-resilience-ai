# Heatwise ML & DL Spatial-Temporal Validation Report

**Date:** December 21, 2026  
**Reproducible script:** [validate_ml_spatial_temporal.py](file:///d:/Urban-Heat-Resilience-AI/scripts/validate_ml_spatial_temporal.py)  
**Machine-readable results:** [ml_validation_results.json](file:///d:/Urban-Heat-Resilience-AI/docs/validation/ml_validation_results.json)  
**Random seed:** `42`  
**Synthetic data used:** **None** (all metrics computed on real QA-masked Landsat 8/9 GeoTIFF composites in `backend/data/landsat/`).

---

## 1. Environment & Experiment Tracking Audit

| Package | Status / Version |
| --- | --- |
| `torch` | `2.16.0+cpu` |
| `lightgbm` | `4.6.0` |
| `xgboost` | `3.4.1` |
| `scikit-learn` | `1.7.2` |
| `shap` | `0.54.1` |
| `rasterio` | `1.5.2` |
| `scipy` | `1.18.1` |
| `mlflow` | **Not installed** (JSON artifact logging used as reproducible fallback) |

---

## 2. Existing Pipeline Audit

### Classical ML Pipelines
- **`backend/app/services/ml.py` & `ml_train.py`:** Genuine spatial/temporal CV infrastructure exists (6-block spatial separation with buffer block, KMeans clustering, chronological temporal split, train-only `SimpleImputer`, Moran's I spatial residual autocorrelation, TreeSHAP).
- **`backend/app/services/ml_suite.py`:** Uses **random** `train_test_split(test_size=0.25)` for both regressors and `RandomForestClassifier`, fits `StandardScaler` on the full matrix before clustering/anomaly detection, and omits MAE/bias/residual distribution metrics. Random splits leak neighbouring pixels between train and test.
- **Saved `.joblib` artifacts (`backend/models/`):** City artifacts (`ahmedabad.joblib`, `delhi.joblib`, `hyderabad.joblib`, `ahmedabad-demo.joblib`) exist alongside test-probe artifacts (`city60.joblib`, `probe59.joblib`, `testcity_*.joblib`, `testpathological_*.joblib`).

### Deep Learning Pipeline (`backend/app/services/dl_suite.py`)
- **Saved weights (`*.pt` / `*.pth` / `*.onnx`):** **0 files found.**
- All 8 PyTorch architectures pass deterministic `torch.zeros(...)` forward-shape checks (`status: "ready"`), confirming import/shape integrity only. **None are trained on Heatwise data or have production-ready weights.**

---

## 3. Within-City Spatial Holdout Validation (Buffered East–West Split)

For each city with a cached 3-band Landsat 8/9 composite (`ndvi`, `ndbi` → `lst_c`), up to 4,000 valid QA-masked pixels (`-20 < LST < 80 °C`, finite values) were sampled with seed `42`. To prevent neighbouring-pixel leakage:
- **Train:** Western 60% of pixel columns
- **Buffer (discarded):** Middle 10% of pixel columns (`388–396` pixels dropped per city)
- **Test:** Eastern 30% of pixel columns

### Summary of Test Performance

| City | Model | Train N | Test N | Buffer Dropped | RMSE (°C) | MAE (°C) | R² | Bias (°C) | P50 |e| (°C) | P90 |e| (°C) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ahmedabad | `baseline_mean` | 2403 | 1206 | 391 | 2.897 | 2.250 | -0.397 | -1.545 | 1.799 | 4.836 |
| Ahmedabad | **`linear_regression`** | 2403 | 1206 | 391 | **2.238** | **1.748** | **0.166** | -1.092 | **1.394** | **3.709** |
| Ahmedabad | `ridge` | 2403 | 1206 | 391 | 2.248 | 1.758 | 0.159 | -1.102 | 1.395 | 3.748 |
| Ahmedabad | `random_forest` | 2403 | 1206 | 391 | 2.320 | 1.844 | 0.104 | -1.068 | 1.529 | 3.868 |
| Ahmedabad | `xgboost` | 2403 | 1206 | 391 | 2.247 | 1.760 | 0.159 | -1.108 | 1.441 | 3.749 |
| Ahmedabad | `lightgbm` | 2403 | 1206 | 391 | 2.250 | 1.761 | 0.157 | -1.125 | 1.441 | 3.749 |
| Delhi | `baseline_mean` | 2410 | 1202 | 388 | 4.797 | 3.751 | -1.292 | +3.602 | — | — |
| Delhi | `linear_regression` | 2410 | 1202 | 388 | 4.077 | 2.595 | -0.655 | +1.909 | — | — |
| Delhi | `ridge` | 2410 | 1202 | 388 | 3.987 | 2.590 | -0.583 | +2.088 | — | — |
| Delhi | `random_forest` | 2410 | 1202 | 388 | 3.611 | 2.390 | -0.299 | +1.720 | — | — |
| Delhi | **`xgboost`** | 2410 | 1202 | 388 | **3.506** | **2.301** | **-0.224** | +1.704 | — | — |
| Delhi | `lightgbm` | 2410 | 1202 | 388 | 3.596 | 2.364 | -0.288 | +1.731 | — | — |
| Hyderabad | `baseline_mean` | 2403 | 1201 | 396 | 3.127 | 2.572 | -0.874 | -2.135 | — | — |
| Hyderabad | **`linear_regression`** | 2403 | 1201 | 396 | **2.794** | **2.298** | **-0.496** | -1.951 | — | — |
| Hyderabad | `ridge` | 2403 | 1201 | 396 | 2.803 | 2.303 | -0.505 | -1.964 | — | — |
| Hyderabad | `random_forest` | 2403 | 1201 | 396 | 2.880 | 2.355 | -0.589 | -1.990 | — | — |
| Hyderabad | `xgboost` | 2403 | 1201 | 396 | 2.816 | 2.315 | -0.519 | -2.020 | — | — |
| Hyderabad | `lightgbm` | 2403 | 1201 | 396 | 2.820 | 2.320 | -0.523 | -2.032 | — | — |

### Key Finding: Overfitting & Spatial Shift
On Ahmedabad, `random_forest` achieved **train R² = 0.841** (`RMSE = 1.167 °C`) vs **spatial test R² = 0.104** (`RMSE = 2.320 °C`) — a clear generalization gap under buffered spatial holdout. On Delhi and Hyderabad, all models yielded **negative spatial test R²** due to regional thermal bias (`+1.70 to +2.09 °C` in Delhi; `-1.95 to -2.03 °C` in Hyderabad).

---

## 4. Cross-City Generalization (Leave-One-City-Out)

| Holdout City | Best Model | RMSE (°C) | MAE (°C) | R² | Bias (°C) |
| --- | --- | ---: | ---: | ---: | ---: |
| Ahmedabad | `linear_regression` | 4.585 | 4.067 | -1.590 | -3.953 |
| Delhi | `xgboost` | 2.776 | 2.006 | 0.288 | -0.824 |
| Hyderabad | `baseline_mean` | 5.268 | 4.676 | -3.300 | +4.615 |

**Conclusion:** Models trained on NDVI and NDBI alone **do not generalize across cities** without city-specific calibration, climate/elevation context, or solar/background temperature features.

---

## 5. Temporal Holdout Status

- **Status:** `limited_single_composite_per_city`
- Each city's default entry in `backend/data/landsat/india_city_products.json` maps to a single seasonal composite GeoTIFF. A multi-date pixel time series is required before valid temporal holdout metrics can be claimed.

---

## 6. Intended Use & Limitations

- Current NDVI/NDBI-only regression models are suitable for **within-scene descriptive association analysis**, **not** uncalibrated cross-city forecasting or causal intervention cooling estimates.
- Adding solar radiation, elevation, air-temperature baseline, and multi-date Landsat stacks is required before claiming spatial or temporal generalization.
- All results above are directly reproducible via `.venv\Scripts\python.exe scripts/validate_ml_spatial_temporal.py`.
