# Heatwise — Model Limitations

1. **No Cross-City Generalization with NDVI/NDBI Alone:** Under leave-one-city-out validation, models exhibited severe negative transfer on Ahmedabad (`LinearRegression R² -1.590`, `RMSE 4.585 °C`) and Hyderabad (`DummyRegressor` best, `R² -3.300`, `RMSE 5.268 °C`). Only Delhi showed positive transfer (`XGBoost R² 0.288`, `RMSE 2.776 °C`).
2. **Spatial Overfitting:** On Ahmedabad buffered spatial holdout (60% West train, 10% buffer dropped, 30% East test), `RandomForest` dropped from `train R² 0.841` to `spatial test R² 0.104`.
3. **Single-Composite Temporal Limitation:** Each city's default product index maps to one seasonal Landsat composite GeoTIFF; rigorous temporal holdout validation requires multi-date pixel time series.
4. **No Trained DL Weights:** All 8 PyTorch DL architectures are **architecture-verified only** (`0` `.pt`/`.pth`/`.onnx` weight files exist).
5. **Non-Causal Explanations:** TreeSHAP attributions (`xai.py`) describe observational associations inside a scene, **not** causal cooling effects of interventions.
6. **Random Split in `ml_suite.py`:** `backend/app/services/ml_suite.py` uses random `train_test_split` and full-dataset `StandardScaler`; authoritative spatial/temporal validation lives in `ml.py`, `ml_train.py`, and `scripts/validate_ml_spatial_temporal.py`.
7. **Experiment Tracking:** `mlflow` is not installed in `.venv`; deterministic JSON artifacts (`docs/validation/ml_validation_results.json`) serve as the reproducible record.
