# Heatwise Model Comparison Matrix

**Date:** December 21, 2026  
**Source of truth:** [ml_validation_results.json](file:///d:/Urban-Heat-Resilience-AI/docs/validation/ml_validation_results.json) (real cached Landsat 8/9 composites; zero synthetic metrics).

---

## 1. Classical ML Models

| Model | Task | Production / Validation Status | Appropriate Metrics | Key Finding |
| --- | --- | --- | --- | --- |
| `DummyRegressor (mean)` | Baseline regression | Evaluated (spatial + cross-city) | RMSE, MAE, R², Bias | Beats all learned models on cross-city Hyderabad holdout (`RMSE 5.268 °C`). |
| `LinearRegression` | Regression | Evaluated (spatial + cross-city) | RMSE, MAE, R², Bias | Best buffered spatial holdout on Ahmedabad (`RMSE 2.238 °C`, `R² 0.166`) and Hyderabad (`RMSE 2.794 °C`, `R² -0.496`). |
| `Ridge` | Regression | Evaluated (spatial + cross-city) | RMSE, MAE, R², Bias | Nearly identical to OLS on 2-feature NDVI/NDBI data. |
| `Lasso` | Regression | Present in `ml_suite.py` | RMSE, MAE, R², Bias | Evaluated via random split in `ml_suite.py`; needs spatial holdout in suite endpoint. |
| `RandomForestRegressor` | Regression | Evaluated (spatial + cross-city); `.joblib` artifacts exist | RMSE, MAE, R², Bias | Strongest overfitting gap in Ahmedabad (`train R² 0.841` → `spatial test R² 0.104`). |
| `XGBRegressor` | Regression | Evaluated (spatial + cross-city); `.joblib` artifacts exist | RMSE, MAE, R², Bias | Best spatial holdout on Delhi (`RMSE 3.506 °C`, `R² -0.224`) and cross-city Delhi (`RMSE 2.776 °C`, `R² 0.288`). |
| `LGBMRegressor` | Regression | Evaluated (spatial + cross-city); `.joblib` artifacts exist | RMSE, MAE, R², Bias | Tracks XGBoost closely across all three cities. |
| `RandomForestClassifier` | Classification | Present in `ml_suite.py` | Accuracy, Macro-F1, PR-AUC | Requires labelled risk categories (`>= 2` classes); not trained without ground-truth labels. |
| `KMeans` | Clustering | Present in `ml_suite.py` | Silhouette score, Davies-Bouldin | Unsupervised; regression metrics not applicable. |
| `DBSCAN` | Spatial clustering | Present in `ml_suite.py` | Cluster count, noise ratio, silhouette | Unsupervised spatial hotspot grouping; regression metrics not applicable. |
| `IsolationForest` | Anomaly detection | Present in `ml_suite.py` | Anomaly rate, stability | Unsupervised; no ground-truth anomaly labels exist for precision/recall. |

---

## 2. Deep Learning Architectures (`backend/app/services/dl_suite.py`)

PyTorch `2.16.0+cpu` is installed. Saved weight files (`.pt` / `.pth` / `.onnx`) in `backend/models/`: **0**.

| Architecture | Forward Check | Trained Weights | Classification | Data Requirement to Train |
| --- | --- | --- | --- | --- |
| `LSTMForecaster` (`lstm`) | `ready` | None | Architecture-verified; awaiting training data | Multi-date sequential weather/LST time series |
| `GRUForecaster` (`gru`) | `ready` | None | Architecture-verified; awaiting training data | Multi-date sequential weather/LST time series |
| `SpatialCNN` (`cnn`) | `ready` | None | Architecture-verified; awaiting training data | Multi-scene 2D patch stacks `(C, H, W)` with spatially split labels |
| `CNNLSTM` (`cnn_lstm`) | `ready` | None | Architecture-verified; awaiting training data | Spatio-temporal patch sequences `(T, C, H, W)` |
| `ConvLSTMForecaster` (`conv_lstm`) | `ready` | None | Architecture-verified; awaiting training data | Spatio-temporal raster sequences `(T, C, H, W)` |
| `ThermalAutoencoder` (`autoencoder`) | `ready` | None | Architecture-verified; awaiting training data | Unsupervised multi-feature thermal dataset + reconstruction threshold calibration |
| `MiniUNet` (`unet`) | `ready` | None | Architecture-verified; awaiting training data | Dense pixel-level target masks / paired multi-band rasters |
| `TemporalTransformer` (`transformer`) | `ready` | None | Architecture-verified; awaiting training data | Long multi-step sequential weather/LST time series |

---

## 3. Recommendations

1. Do **not** deploy any DL architecture for live forecasting until appropriate multi-date labelled datasets are ingested and validated under strict spatial and temporal holdouts.
2. Replace random `train_test_split` in `ml_suite.py` with optional spatial/temporal split support before using its metrics for planning claims.
3. Add city/climate background temperature, elevation, and multi-date Landsat composites before claiming cross-city LST generalization.
4. Install `mlflow` when centralized experiment tracking is needed; in the meantime `scripts/validate_ml_spatial_temporal.py` produces deterministic JSON experiment records.
