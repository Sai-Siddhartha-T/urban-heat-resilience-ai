# ML & DL Validation Report

Generated: `2026-12-20T14:07:11.291315+00:00`

> **Honesty Note**: ML suite metrics below are executed on a deterministic seeded benchmark matrix (80 rows, 3 features) to verify reproducible pipeline correctness, not real-world generalization. Real-world Landsat validation lives inside `backend/tests/test_ml_xai.py` and city Observed Analysis reports.

## 1. Machine Learning Suite (8 Models)

- **Best Regressor (benchmark)**: `linear_regression`

| Model | RMSE | R² | Status Tier |
|---|---:|---:|---|
| `linear_regression` | 0.3599 | 0.9850 | `trained` |
| `ridge` | 0.3628 | 0.9847 | `trained` |
| `lasso` | 0.4319 | 0.9784 | `trained` |
| `random_forest_regressor` | 1.0146 | 0.8806 | `trained` |
| `xgboost` | 1.0401 | 0.8745 | `trained` |
| `lightgbm` | 1.3096 | 0.8011 | `trained` |
| `isolation_forest` | - | - | `trained` (8 anomalies) |
| `kmeans` | - | - | `trained` (k=3) |
| `dbscan` | - | - | `trained` (1 clusters, 0 noise) |
| `random_forest_classifier` | - | acc=0.8500 | `trained` |

## 2. Deep Learning Suite (8 PyTorch Architectures)

- **PyTorch Available**: `True` (`2.16.0+cpu`, CUDA: `False`)

| Architecture | Status | Output Shape | Status Tier |
|---|---|---|---|
| `lstm` | `ready` | `[2, 1]` | `available (forward-pass verified)` |
| `gru` | `ready` | `[2, 1]` | `available (forward-pass verified)` |
| `cnn` | `ready` | `[2, 1]` | `available (forward-pass verified)` |
| `cnn_lstm` | `ready` | `[2, 1]` | `available (forward-pass verified)` |
| `conv_lstm` | `ready` | `[2, 1, 8, 8]` | `available (forward-pass verified)` |
| `autoencoder` | `ready` | `[2, 3]` | `available (forward-pass verified)` |
| `unet` | `ready` | `[2, 1, 8, 8]` | `available (forward-pass verified)` |
| `transformer` | `ready` | `[2, 1]` | `available (forward-pass verified)` |

## 3. Remaining Gaps
- **MLflow**: Not installed in `.venv` (optional experiment tracker).
- **DL Production Training**: All 8 PyTorch architectures are forward-pass verified; production weights require multi-year paired real city raster sequences.
