# Heatwise — ML & DL Model Documentation

**Source of verified metrics:** [ml_validation_results.json](file:///d:/Urban-Heat-Resilience-AI/docs/validation/ml_validation_results.json) (real QA-masked USGS Landsat 8/9 Collection 2 Level-2 GeoTIFFs; `random_state=42`; zero synthetic data).  
**Companion limitations doc:** [MODEL_LIMITATIONS.md](file:///d:/Urban-Heat-Resilience-AI/docs/MODEL_LIMITATIONS.md)

---

## 1. Classical ML Models

| Model | Purpose / Target | Inputs → Output | Status | Validation Result (Buffered Spatial Holdout) |
| --- | --- | --- | --- | --- |
| `DummyRegressor (mean)` | Baseline regressor (`lst_c`) | Mean of train `lst_c` → constant °C | Evaluated | Ahmedabad `RMSE 2.897`, Delhi `RMSE 4.797`, Hyderabad `RMSE 3.127` |
| `LinearRegression` | Interpretable baseline (`lst_c`) | `[ndvi, ndbi]` → `lst_c` | Evaluated | **Best** Ahmedabad (`RMSE 2.238`, `MAE 1.748`, `R² 0.166`) & Hyderabad (`RMSE 2.794`, `MAE 2.298`, `R² -0.496`) |
| `Ridge` | L2-regularized linear (`lst_c`) | `[ndvi, ndbi]` → `lst_c` | Evaluated | Ahmedabad `RMSE 2.248`, Delhi `RMSE 3.987`, Hyderabad `RMSE 2.803` |
| `Lasso` | L1-regularized linear (`lst_c`) | Feature matrix → `lst_c` | Implemented (`ml_suite.py`) | Needs spatial holdout in suite endpoint |
| `RandomForestRegressor` | Non-linear tree ensemble (`lst_c`) | `[ndvi, ndbi]` → `lst_c` | Trained (`.joblib` exists) | Ahmedabad `train R² 0.841` → `spatial test R² 0.104` (`RMSE 2.320`) |
| `XGBRegressor` | Gradient boosted trees (`lst_c`) | `[ndvi, ndbi]` → `lst_c` | Trained (`.joblib` exists) | **Best** Delhi spatial (`RMSE 3.506`, `MAE 2.301`, `R² -0.224`) & cross-city (`RMSE 2.776`, `R² 0.288`) |
| `LGBMRegressor` | Leaf-wise GBDT (`lst_c`) | `[ndvi, ndbi]` → `lst_c` | Trained (`.joblib` exists) | Ahmedabad `RMSE 2.250`, Delhi `RMSE 3.596`, Hyderabad `RMSE 2.820` |
| `RandomForestClassifier` | Risk category classification | Feature matrix + labels → class | Awaiting labelled risk classes | Only runs when `>= 2` ground-truth classes are supplied |
| `KMeans` | Unsupervised clustering | Scaled features → cluster ID | Implemented (`ml_suite.py`) | Unsupervised; regression metrics not applicable |
| `DBSCAN` | Spatial hotspot clustering | `[lat, lon]` / scaled features → cluster/noise | Implemented (`ml_suite.py`) | Unsupervised; evaluate via cluster count / noise ratio |
| `IsolationForest` | Anomaly detection | Scaled features → anomaly flag (`-1`/`1`) | Implemented (`ml_suite.py`) | Unsupervised; no ground-truth anomaly labels |

## 2. Why Each Model Family Is Used
- **Linear / Ridge:** Fast, interpretable benchmark that resists overfitting on small/2-feature spatial datasets.
- **Random Forest / XGBoost / LightGBM:** Capture non-linear surface-temperature interactions and enable exact additive **TreeSHAP** explanations (`backend/app/services/xai.py`).
- **Clustering & Anomaly Detection:** Support exploratory hotspot grouping (`DBSCAN`/`KMeans`) and outlier screening (`IsolationForest`) without requiring target labels.

## 3. Deep Learning Architectures (`backend/app/services/dl_suite.py`)

PyTorch `2.16.0+cpu` is installed. Saved `.pt`/`.pth`/`.onnx` weight files: **0**. All 8 architectures pass deterministic `torch.zeros(...)` forward-shape checks only and are classified as **architecture-verified; awaiting training data**.

| Architecture | Intended Task | Input Tensor Shape | Status |
| --- | --- | --- | --- |
| `LSTMForecaster` | Sequential temperature forecasting | `(B, T, F)` | Architecture-verified; awaiting training data |
| `GRUForecaster` | Lightweight sequential forecasting | `(B, T, F)` | Architecture-verified; awaiting training data |
| `SpatialCNN` | 2D spatial patch regression | `(B, C, H, W)` | Architecture-verified; awaiting training data |
| `CNNLSTM` | Spatio-temporal sequence regression | `(B, T, C, H, W)` | Architecture-verified; awaiting training data |
| `ConvLSTMForecaster` | Grid-to-grid spatio-temporal forecasting | `(B, T, C, H, W)` | Architecture-verified; awaiting training data |
| `ThermalAutoencoder` | Unsupervised thermal anomaly detection | `(B, F)` | Architecture-verified; awaiting training data |
| `MiniUNet` | Dense pixel-level thermal mapping | `(B, C, H, W)` | Architecture-verified; awaiting training data |
| `TemporalTransformer` | Multi-step attention forecasting | `(B, T, F)` | Architecture-verified; awaiting training data |

## 4. Reproducibility
Run `.venv\Scripts\python.exe scripts/validate_ml_spatial_temporal.py` to regenerate exact metrics against real cached Landsat GeoTIFFs.
