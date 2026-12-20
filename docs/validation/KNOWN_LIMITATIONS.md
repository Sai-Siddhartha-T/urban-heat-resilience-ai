# Heatwise — Known Limitations

1. **ML Cross-City Generalization:** Models trained on NDVI and NDBI alone show negative cross-city `R²` on Ahmedabad (`-1.590`) and Hyderabad (`-3.300`). Regional/climate calibration features are required.
2. **Temporal Holdout:** Each city index currently maps to a single seasonal Landsat composite GeoTIFF; multi-date pixel time series are required for temporal ML validation.
3. **Deep Learning Weights:** All 8 PyTorch architectures pass forward-shape checks (`ready`), but **0** trained `.pt`/`.pth`/`.onnx` weight files exist.
4. **Municipal Boundaries:** `20/36` cities have SHA-256 verified ward snapshots (current legal status unconfirmed); `16/36` cities lack registered ward layers. None are used to allocate weather risk or recommendations.
5. **Data Coverage Gaps:** `11/36` cities lack OpenStreetMap critical-facility files; ESA WorldCover 2021 GeoTIFFs exist only for `Ahmedabad`, `Delhi`, and `Hyderabad`.
6. **Site Verification:** Operations Center cooling suggestions are rule-based preliminary screening, and CP-SAT optimization results remain mathematically hypothetical until local parcel ownership, roof loads, permissions, and water supply are verified.
7. **Experiment Tracking & Persistence:** `mlflow` is not installed in `.venv` (deterministic JSON artifacts used instead). Local jobs/approvals use JSON stores guarded by in-process locks (single-worker local deployment).
