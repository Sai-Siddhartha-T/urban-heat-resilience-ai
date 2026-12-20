# Heatwise — AI Engineering Interview Preparation

All answers reflect the actual implemented codebase in `d:\Urban-Heat-Resilience-AI` and verified validation reports in `docs/validation/` as of December 21, 2026.

---

## Two-Minute Project Explanation

Heatwise is a full-stack Urban Heat Resilience AI platform covering 36 Indian cities. It combines a React/TypeScript/Vite frontend (`frontend/`), an Express.js gateway (`server/index.js`), and a FastAPI backend (`backend/app/`) backed by SQLAlchemy (SQLite locally, PostGIS-ready on PostgreSQL) and atomic JSON job/approval stores.

On the data side, Heatwise integrates cached USGS Landsat 8/9 Collection 2 Level-2 GeoTIFFs (36/36 cities), Open-Meteo real-time 2m apparent temperature and 24-hour forecasts, OpenAQ v3 air quality, WorldPop 2020 demographic risk grids (36/36), OpenStreetMap critical facilities (25/36), and ESA WorldCover 2021 (3/36 deep-mode cities). Municipal ward snapshots are registered for 20/36 cities and verified via SHA-256 checksums, while explicitly keeping `used_for_allocation: False` because sampled weather points never represent entire wards.

For AI and analytics, a single authoritative `assessment` record (`backend/app/services/city_evidence.py`) powers chat, maps, review cards, and SHA-256 verified saved reports using exact `Decimal` tie-aware ranking. Classical ML (`RandomForest`, `XGBoost`, `LightGBM`, `Linear`/`Ridge`/`Lasso`) uses spatial/temporal CV in `ml.py`/`ml_train.py` with TreeSHAP explanations (`xai.py`), while 8 PyTorch DL architectures (`dl_suite.py`) are forward-shape verified awaiting multi-date training data. Agentic workflows run through LangGraph `StateGraph` (`agents/graph.py`, `assistant_graph.py`) and local stdio FastMCP (`observed_mcp.py`), with deterministic fallbacks on LLM outages. Consequential action plans route through a mandatory HITL `approval_gate`, separate from the Google OR-Tools CP-SAT discrete optimizer (`optimization.py`, zero financial cost variables).

---

## 10 Core Architecture Topics (Quick Reference)

1. **End-to-end flow:** React UI → `/api/*` (Vite proxy / Express) → FastAPI → `city_evidence.attach()` → SQLite/JSON persistence → SHA-256 verified download.
2. **Landsat & geospatial:** QA-masked Collection 2 Level-2 GeoTIFFs in `backend/data/landsat/`; Sentinel-2 is never treated as thermal LST; `boundary_info()` checks SHA-256 and feature count.
3. **ML & spatial/temporal CV:** Buffered East–West holdout (60% train, 10% buffer dropped, 30% test) and leave-one-city-out CV in `scripts/validate_ml_spatial_temporal.py`.
4. **SHAP / XAI:** Additive TreeSHAP (`xai.py`) with non-causal disclaimers.
5. **LangGraph, MCP & failover:** `agents/graph.py`, `assistant_graph.py`, `observed_mcp.py` (5 stdio tools), Groq→Gemini/deterministic fallback.
6. **HITL approvals:** Mandatory `approval_gate` for `intent="full_plan"`, persisting `approved` / `changes_requested` / `rejected`.
7. **OR-Tools CP-SAT:** Discrete 5%-step integer decision variables over 8 literature-grounded interventions; zero financial cost terms.
8. **API, DB & jobs:** Modular FastAPI routers, SQLAlchemy `analysis_records` + `zones` + `data_assets`, atomic JSON `jobs.json` and `approvals.json`.
9. **Testing & recovery:** `test_operations_evidence.py`, `test_optimization.py` (32/32), `test_agents_graph.py`, `test_jobs_and_approvals.py`, `test_ai_agent_m5.py`, Vitest (98/98), Chrome E2E (0 console errors).
10. **Limitations:** Negative cross-city `R²` on Ahmedabad/Hyderabad with NDVI/NDBI only; 0 trained DL weights; 16/36 cities without registered ward boundaries; local-only (no GCP deployment).

---

## 40 Technical Interview Questions & Grounded Answers

### Architecture & Data Flow (Q1–Q5)
1. **Why does Heatwise compute a single `assessment` object in `city_evidence.py`?** To prevent drift across chat, maps, review cards, and reports. Every surface reads the same `id`, `ranking`, `geography`, `provenance`, and `method`.
2. **How is the frontend connected to FastAPI?** React/Vite calls `/api/*` via `services/apiClient.ts`, proxied to `http://127.0.0.1:8000` (Vite dev proxy) or `server/index.js` (Express).
3. **Why use both SQLAlchemy and JSON files?** `analysis_records`, `zones`, and `data_assets` live in SQLAlchemy (SQLite locally, PostGIS-ready on PostgreSQL), while lightweight job/approval stores use atomic JSON writes (`jobs.json`, `approvals.json`).
4. **How do you prevent duplicate uncached weather fetches under concurrency?** Per-city `threading.Lock` (`_CITY_FETCH_LOCKS` in `india_regions.py`) ensures only one caller hits Open-Meteo while others reuse the cache.
5. **How are demonstration exports separated from real reports?** `GET /api/agents/previous-reports` tags legacy records with `is_demonstration: true` and the UI excludes them from the report counter.

### Geospatial & Landsat (Q6–Q10)
6. **How do you distinguish apparent temperature from satellite LST?** Open-Meteo apparent temperature is feels-like 2m air temperature (used in Operations Center rankings); Landsat LST is ground/roof skin temperature (kept separate).
7. **Is Sentinel-2 ever used as LST?** No. Sentinel-2 lacks a thermal infrared band for direct LST.
8. **How are municipal ward boundaries verified?** `boundary_info()` verifies the file's SHA-256 digest and exact feature count against `municipal-sources.json` and checks point-in-polygon containment.
9. **How many cities have verified ward boundaries?** 20/36 have SHA-256 verified snapshots (legal status unconfirmed); 16/36 have no registered ward file.
10. **What WorldCover coverage exists?** ESA WorldCover 2021 GeoTIFFs exist for the 3 deep-mode cities (`Ahmedabad`, `Delhi`, `Hyderabad`).

### ML, Validation & DL (Q11–Q18)
11. **Why use `Decimal` for hotspot ranking?** To avoid floating-point rounding anomalies and sort unrounded values with deterministic name tie-breaking and competition ranks.
12. **How do you separate highest-temperature from above-mean locations?** `is_hotspot` is true only for `rank == 1` (including ties), while `above_mean` checks `Decimal(v) * n > sum`.
13. **What happened in Ahmedabad buffered spatial holdout?** `LinearRegression` (`RMSE 2.238`, `R² 0.166`) beat `RandomForest` (`RMSE 2.320`, `train R² 0.841` → `test R² 0.104`).
14. **Do NDVI/NDBI models generalize across cities?** No. Leave-one-city-out gave `R² -1.590` on Ahmedabad and `-3.300` on Hyderabad (`DummyRegressor` beat learned models).
15. **Why is temporal holdout currently limited?** Each city's default product index maps to one seasonal Landsat composite GeoTIFF.
16. **Which DL models are trained?** None. All 8 PyTorch models in `dl_suite.py` (`LSTM`, `GRU`, `CNN`, `CNN-LSTM`, `ConvLSTM`, `Autoencoder`, `U-Net`, `Transformer`) pass forward-shape checks only (`0` saved `.pt`/`.pth` files).
17. **What gap exists in `ml_suite.py`?** It still uses random `train_test_split` and full-dataset `StandardScaler`; spatial/temporal CV lives in `ml.py`/`ml_train.py`.
18. **How are experiments tracked without MLflow?** `scripts/validate_ml_spatial_temporal.py` writes deterministic JSON artifacts (`docs/validation/ml_validation_results.json`) with `random_state=42`.

### XAI (Q19–Q21)
19. **How does Heatwise explain tree models?** Additive TreeSHAP (`xai.py`) verifying `shap_base + sum(shap) == prediction`.
20. **Are SHAP values causal cooling estimates?** No. Every XAI output carries a non-causal disclaimer stating attributions are observational associations.
21. **Why keep non-causal language in the UI?** To prevent planners from treating correlation with NDVI/NDBI as guaranteed °C reduction from planting trees.

### Agents, LangGraph, MCP & Failover (Q22–Q29)
22. **Describe `backend/app/agents/graph.py`.** `supervisor` → `data_quality` (`get_city_boundary_status`) → conditional `approval_gate` (only for `intent="full_plan"`) → `report` → `END`.
23. **Describe `backend/app/services/assistant_graph.py`.** Read-only `route` → `geography` (`ward_screen`) or `specialist` (`evidence_answer`).
24. **What tools does FastMCP expose in `observed_mcp.py`?** `observed_report`, `reference_wards`, `ask_study`, `official_roster`, and `survey_preview` over local stdio.
25. **How is LLM hallucination prevented in city Q&A?** `_call_groq_rag()` output is rejected if it mentions ungrounded sectors, temperatures, wards, or recommendations; deterministic `city-assessment` text is returned instead.
26. **How is NuGen constrained in `assistant_graph.py`?** It can only output a single topic label when keyword matching returns `unknown`, never numerical measurements.
27. **What happens on LLM provider timeout or error?** Graceful fallback to deterministic local summary with `used: "local"` or `provider: "city-assessment"`.
28. **How are multi-provider failovers tested?** `test_ai_agent_m5.py` covers provider downtime, Groq→Gemini failover, offline analytical summary, and chat endpoint contract compliance.
29. **How are internal logs kept out of the ordinary UI?** Raw JSON (`health`, `registry`, `jobs`) is hidden inside the collapsed `Advanced System Details` disclosure.

### HITL, Optimization & Reliability (Q30–Q40)
30. **Can `full_plan` bypass human approval?** No. Conditional routing in `graph.py` always routes `intent="full_plan"` through `approval_gate`.
31. **What approval states exist?** `pending`, `approved`, `changes_requested`, `rejected`. Invalid values return HTTP `400`.
32. **What evidence is attached to approvals?** `assessment`, `ward_count`, `boundary_status`, `boundary_used_for_allocation: False`, `boundary_verified`, and `geographic_scope`.
33. **How does the OR-Tools optimizer model decisions?** Discrete 5%-step integer variables per `(zone_id, intervention_key)` in `optimization.py`.
34. **Does the optimizer use financial budgets?** No. Zero cost or budget terms exist.
35. **How are protected areas enforced?** Ground interventions receive `cap = 0.0` when `zone["protected"]` is `True`.
36. **How are infeasible runs handled?** Returns `status: "INFEASIBLE"`, `feasible: False`, and human-readable diagnostic violations (e.g., negative water or impossible `min_cooling`).
37. **How is report generation made idempotent?** `jobs.create_job()` deduplicates non-failed `city_report` jobs by `(kind, inputs)` when `request_id` is supplied, returning `reused: True`.
38. **How are report downloads verified?** Client computes SHA-256 over returned `text` and checks `digest`, `report_id`, and `assessment_id` before triggering download.
39. **How are save failures surfaced?** `agents.py` sets `phase="save_failed"` and returns `404` on `/city-report/{id}`, allowing clean retry with a new job ID.
40. **How are generation, persistence, and download tracked separately?** The report card explicitly shows `Generation`, `Persistence`, and `Download` states independently.

---

## 10 Architecture & Debugging Scenarios

1. **Chat lists South (20.4 °C) ahead of West (20.5 °C):** Check whether a component sorted a rounded/unsorted array instead of reading `assessment.ranking`.
2. **Cooling suggestions target North/South instead of hottest sectors:** Ensure `optimization_plan` slices `ordered` valid ranked sectors, not `sectors[0..2]`.
3. **Forecast `period` key missing from some risk cells:** Loop over all 9 `people_risk` cells with `rows[idx] if idx < len(rows) else {}` and set `cell["period"] = None`.
4. **Report download fails SHA-256 check:** Verify `saved_export()` read-back matches `hashlib.sha256(text.encode()).hexdigest()` and no newline normalization altered the payload.
5. **Duplicate report created on double-click:** Ensure `request_id` is stored in `sessionStorage` and passed to `POST /api/agents/city-task` until `status == "completed"`.
6. **Review card implies ward-level evidence:** Inspect `approval_gate_node()` evidence for `boundary_used_for_allocation: False` and check `friendlySummary()` handling of `(unavailable)`.
7. **CP-SAT returns `INFEASIBLE` unexpectedly:** Inspect `water_limit`, `max_vegetation_pct`, `land_limit_pct`, and `min_cooling` against `calculate_max_possible_cooling()`.
8. **Cross-city ML R² turns deeply negative:** Check for regional background LST offset bias (`+1.7 °C` Delhi vs `-2.0 °C` Hyderabad in NDVI/NDBI-only runs).
9. **LLM outage breaks `/api/india/city/ask`:** Verify `except` path returns deterministic `city-assessment` text without inventing values.
10. **Multi-worker race on `jobs.json`:** In-process `threading.Lock` protects single-worker local runs; migrate to PostgreSQL row locks before scaling workers.

---

## 10 Difficult Design-Decision & Limitation Questions

1. **Why not claim the 8 PyTorch DL models are "deployed"?** Zero trained weight files exist; honestly labeling them architecture-verified prevents misleading stakeholders.
2. **Why exclude financial optimization?** Reliable parcel-level cost data does not exist across 36 Indian cities; fabricating budgets would compromise defensibility.
3. **Why keep `used_for_allocation: False` even for verified ward snapshots?** Because 5 weather point samples do not represent entire administrative wards, and current legal boundary status is unconfirmed.
4. **Why separate Operations Center regional rules from OR-Tools CP-SAT?** Users need instant transparent screening without implying a mathematical solver ran on unverified site data.
5. **Why drop a 10% spatial buffer during ML validation?** To prevent spatial autocorrelation between adjacent 30m Landsat pixels from inflating test `R²`.
6. **Why reject Groq outputs that mention specific temperatures or wards?** To enforce zero hallucination over numeric/geographic facts that must come from deterministic backend tools.
7. **Why accept `LinearRegression` beating `RandomForest` in Ahmedabad?** Because simpler regularized models resist overfitting under buffered spatial shift on 2 features.
8. **Why keep failed job rows visible after retry?** For auditability of persistence/network failures rather than silently hiding errors.
9. **Why not install heavy MLOps infra before validating data?** Data quality (multi-date Landsat stacks, remaining 16 ward boundaries) is the binding constraint, not MLflow UI.
10. **What are the top 3 production-readiness upgrades?** (1) Multi-date Landsat time series for temporal ML/DL training, (2) remaining 16 municipal ward boundaries + WorldCover layers, (3) PostgreSQL-backed job/approval locking and centralized MLflow tracking.
