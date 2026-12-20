# Heatwise — Master System Validation Report

Generated: `2026-12-20`

## Executive Verdict
- **Local Production-Ready Core**: Express gateway, FastAPI backend, SQLite fallback DB, all **7 frontend modules**, **36/36 cities** live Landsat observations, **9/9** module-to-model registry ready, **8/8** ML suite, **8/8** PyTorch DL architectures, **OR-Tools CP-SAT**, **LangGraph + LangChain + MCP + HITL `/api/approvals`**, and **`/api/jobs`** are implemented and verified.
- **Not Yet Cloud-Deployed (Deferred)**: GCP Cloud Run, Cloud SQL/PostGIS, Memorystore Redis, Cloud Tasks/Pub/Sub, Cloud Storage, Secret Manager.

## Test Results Executed
- `pytest backend/tests/test_optimization.py backend/tests/test_jobs_and_approvals.py -q` → **`34 passed in 44.04s`**
- `pytest backend/tests/test_api.py backend/tests/test_jobs_and_approvals.py backend/tests/test_ml_suite.py backend/tests/test_outline_products.py backend/tests/test_boundaries.py backend/tests/test_landsat_pipeline.py -q` → **`22 passed in 35.30s`**
- `npm --prefix frontend run build` (`tsc -b && vite build`) → **`passed cleanly in 13.81s`**
- Live Chrome walkthrough (`/#/map`, `/#/prediction`, `/#/environmental`, `/#/risk`, `/#/explain`, `/#/simulator`, `/#/optimizer`) → **`7/7 PASS`, `0` console errors, `0` HTTP 404/500s**.

## Validation Reports Produced
- [36-city-data-quality.md](36-city-data-quality.md) — live Landsat `36/36 OK`, boundary status, ward counts, digital twin buildings, city-block assets.
- [ml-dl-validation.md](ml-dl-validation.md) — reproducible ML suite metrics (`8/8 trained`) & PyTorch DL forward-pass checks (`8/8 ready`).
- [agent-workflow-validation.md](agent-workflow-validation.md) — `.env` provider presence (names only), LangGraph conditional routing, and live HITL `approved` decision.

## Remaining Unresolved Gaps (Honest Assessment)
1. **MLflow**: Not installed in `.venv` (optional experiment tracking).
2. **Real-World DL Training Weights**: All 8 PyTorch architectures are forward-pass verified; production forecasting weights require multi-year paired real city raster sequences.
3. **Live Overpass Road Vectors**: Public Overpass mirrors time out (`ConnectTimeout` / `504`) from this network; Earth Engine Open Buildings v3 + 2.5D Temporal + SRTM + WorldCover serve real footprints and heights instead.
4. **Optional Heavy ML Packages**: `albumentations` and `dvc` not installed in `.venv`.
5. **Cloud Infrastructure**: PostGIS, Redis, Celery/Cloud Tasks, GCS, and Secret Manager remain pending GCP deployment.
6. **`test_agents_graph.py`**: Expects `Jaipur` & `Delhi` inside `municipal-sources.json` (reverted earlier to unverified outline status by Codex).
