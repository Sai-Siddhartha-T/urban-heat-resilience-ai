# AI Operations Center Fixes — Implementation Summary

All five issues identified in the December 21, 2026 Chrome dry run have been fixed with minimal, additive changes preserving the existing Heatwise architecture, API contracts, UI workflows, and data. No GCP deployment was performed and no synthetic production data was introduced.

---

## Issue 1 — Hotspot Ranking and Data Consistency

- **Original failure:** AI chat listed Core, South, and East as hotspots when South (20.4 °C) was below West (20.5 °C).
- **Root cause:**
  1. `india_regions.py` built `optimization_plan` from unsorted `sectors[0..2]` (fixed Core, North, South) instead of `ordered`.
  2. `city_evidence.py` lacked deterministic `Decimal` tie sorting and did not attach structured `ranking` metadata on `assessment`.
  3. `get_india_city_thermal_map()` substituted `live_core_t` for missing readings, rounded temperatures before ranking, lacked tie handling, and omitted the workspace `assessment`.
  4. `StateCityWorkspacePage.tsx` conflated `is_hotspot` (rank 1) with above-mean threshold messaging.
- **Files changed:**
  - `backend/app/services/city_evidence.py`
  - `backend/app/services/india_regions.py`
  - `frontend/src/pages/StateCityWorkspacePage.tsx`
- **Fix implemented:**
  - Updated `city_evidence.rank()` and added `rank_by_field()` using exact `Decimal(str(v))` descending sort with deterministic name tie-break, competition tie ranks, strict `above_mean`, and `None` for missing/non-finite values.
  - Added structured `assessment.ranking` (`metric`, `sort_basis`, `tie_handling`, `highest_locations`, `highest_value_c`, `above_mean_locations`, `sample_mean_c`, `valid_count`, `total_count`, `comparison_available`).
  - Changed `optimization_plan` to target `ordered` valid sectors (never fixed Core/North/South or missing sectors).
  - Updated `get_india_city_thermal_map()` to preserve `None` for missing grid readings, rank unrounded values via `rank_by_field()`, and include `ws["assessment"]`.
  - Updated `StateCityWorkspacePage.tsx` Executive Insights panel to read `ws.assessment.ranking` and separate highest-temperature from above-mean locations.
- **Tests executed:** `test_ranking`, `test_rank_decimal_precision_and_ties`, `test_optimization_targets_ranked_sectors_and_transparency`, `test_thermal_map_no_core_imputation_and_shared_assessment`, `test_consistency`.
- **Actual result:** All passed. In live E2E, all 6 Operations Center actions and chat shared `b9037212cd67f5e37f2f` and ranked `Ahmedabad West (17.7 °C)` highest with above-mean `Ahmedabad West, Ahmedabad Core, Ahmedabad East`; cooling suggestions targeted West, Core, East in that exact order.
- **Remaining limitations:** Legacy records persisted before these fixes retain their original payload format. `get_india_city_thermal_map()` uses a separate 3×3 2m air temperature grid when comparing historical seasons (`season != "latest"`), distinct from apparent temperature weather ranking.

---

## Issue 2 — Geographic Evidence and Boundary Labels

- **Original failure:** Review requests claimed ward-level evidence when reports used sampled locations.
- **Root cause:** `boundary()` returned only prose text; `agents/graph.py` did not attach structured `boundary_used_for_allocation: False` / verification status; `friendlySummary()` omitted `(unavailable)`; Optimizer page manual approval submission omitted `assessment` and scope disclosures.
- **Files changed:**
  - `backend/app/services/city_evidence.py`
  - `backend/app/agents/graph.py`
  - `frontend/src/components/operations/AiOperationsCenter.tsx`
  - `frontend/src/pages/StateCityWorkspacePage.tsx`
- **Fix implemented:**
  - Added `boundary_info(city, coords)` returning `available`, `verified`, `used_for_allocation`, `source`, `ward_count`, `points_inside`, `points_total`, `legal_status`, `geographic_scope`, `spatial_coverage`, `summary`, and `limitations`.
  - Added structured `assessment.geography` explicitly distinguishing `weather_sampling_points`, `administrative_boundaries`, `risk_screening_areas`, and `intervention_sites`.
  - Updated `agents/graph.py:approval_gate_node()` to record `boundary_used_for_allocation: False`, `boundary_verified`, and `geographic_scope`.
  - Handled `(unavailable)` in `friendlySummary()` and displayed structured geographic scope and boundary verification on review cards and report cards in `AiOperationsCenter.tsx`.
  - Updated Optimizer page approval submission to include `assessment`, `boundary_used_for_allocation: false`, and sampled-location disclosures.
- **Tests executed:** `test_structured_ranking_geography_and_provenance`, `test_consistency`, `test_agent_full_plan_creates_hitl_approval`, `test_registered_ward_source`, Chrome E2E review card inspection.
- **Actual result:** All passed. Pending review card displayed `Boundary available: Yes · Verified: Yes · Ward allocation used: No` with explicit sampled-location disclaimer.
- **Remaining limitations:** Current legal status of registered municipal boundary snapshots remains unconfirmed and is disclosed as such.

---

## Issue 3 — Assessment Time and Data Provenance

- **Original failure:** Missing forecast periods and input timestamps.
- **Root cause:** `attach()` only embedded provenance inside prose `evidence[]`, omitted `cell["period"]` when `peak` was `None` or when fewer than 9 rows were returned (caught by regression test during this fix), and the UI did not render structured provenance fields.
- **Files changed:**
  - `backend/app/services/city_evidence.py`
  - `frontend/src/components/operations/AiOperationsCenter.tsx`
- **Fix implemented:**
  - Always iterate all 9 `people_risk` cells using `rows[idx] if idx < len(rows) else {}` so `cell["period"]` is explicitly set to `None` whenever forecast data is missing/stale.
  - Added structured `assessment.provenance` containing `assessment_generated_at`, `weather_retrieved_at`, `observation_period`, `observation_timezone`, `forecast_period`, `forecast_timezone`, `satellite_acquisition_date`, `satellite_used_in_assessment`, `population_dataset`, `population_reference_year`, `risk_assessment_period`, `freshness`, `sources`, and `metric_distinctions`.
  - Added `_satellite_acquisition_date()` reading only cached raster metadata without inventing dates.
  - Rendered structured provenance fields in saved report cards and chat `Sources & provenance` details.
- **Tests executed:** `test_structured_ranking_geography_and_provenance` (first run caught the 5-of-9 rows bug; fixed and passed 8/8 on re-run), Chrome E2E saved report and chat provenance checks.
- **Actual result:** All passed. Report showed Observation `2026-12-21T03:00 IST (Asia/Kolkata)`, Forecast/Risk period `2026-12-21 04:00:00 through 2026-12-22 03:00:00`, Satellite acquired `Not used in this weather assessment`, Population year `2020`, Freshness `retrieved_now`.
- **Remaining limitations:** Satellite LST composites are intentionally excluded from weather-based Operations Center assessments and are viewable separately in the Thermal Intelligence Map / Observed Analysis views.

---

## Issue 4 — Cooling Recommendation Transparency

- **Original failure:** Six cooling-action buttons shared rule-based logic without transparent method/uncertainty disclosures.
- **Root cause:** `india_regions.py` returned hardcoded `"0.8 – 1.9 °C (hypothetical sensitivity)"` cooling ranges and lacked structured `generation_method`/`solver_used`/`llm_used`/`verified_site` fields; `StateCityWorkspacePage.tsx` fell back to `"0.8–1.9 °C"` and labeled the Optimizer page `"powered by OR-Tools CP-SAT"` above the rule-based table.
- **Files changed:**
  - `backend/app/services/india_regions.py`
  - `backend/app/services/city_evidence.py`
  - `frontend/src/components/operations/AiOperationsCenter.tsx`
  - `frontend/src/pages/StateCityWorkspacePage.tsx`
- **Fix implemented:**
  - Replaced hardcoded cooling ranges in rule-based recommendations with `"Not measured (preliminary rule-based suggestion)"` and removed the `"0.8–1.9 °C"` UI fallback.
  - Added structured metadata on `geospatial_optimization` and every recommendation: `generation_method: "regional_rules"`, `solver_used: False`, `llm_used: False`, `is_preliminary: True`, `verified_site: False`, `measured_cooling_benefit: False`, `unverified_factors: ["land_access", "permissions", "water_availability", "costs", "maintenance"]`.
  - Clearly distinguished preliminary regional rules from the separate `POST /api/optimization/run` OR-Tools CP-SAT solver in `StateCityWorkspacePage.tsx`.
  - Surfaced generation method and unverified-factor disclosures on Operations Center reports and pending review cards while preserving Approve/Request changes/Reject workflow.
- **Tests executed:** `test_optimization_targets_ranked_sectors_and_transparency`, `test_consistency`, Chrome E2E verification across `Find cooling solutions`, `Create a city cooling action plan`, `Generate a report`, and chat.
- **Actual result:** All passed. No measured cooling benefits are claimed without supporting evidence.
- **Remaining limitations:** City-level Operations Center cooling suggestions remain rule-based preliminary screening until the user runs site-specific optimization (`POST /api/optimization/run`) with verified local constraints.

---

## Issue 5 — Report Generation and Download Reliability

- **Original failure:** First report interaction failed and retry succeeded.
- **Root cause:** `saved_export()` returned only `{"text": ...}` without structured metadata for verification; persistence failures used generic `"City assessment unavailable"` without `phase="save_failed"`; `previous_reports()` did not tag `is_demonstration: True`; frontend did not track generation/persistence/download separately, did not disable download during verification, did not surface reused-report feedback, and used identical `"Download assessment"` labels for verified saved reports vs client-side summaries.
- **Files changed:**
  - `backend/app/routes/agents.py`
  - `frontend/src/components/operations/AiOperationsCenter.tsx`
- **Fix implemented:**
  - Persisted and returned `report_id`, `assessment_id`, `created_at`, `digest`, `sources`, and `is_demonstration: False` on `city_assessment_report` and `GET /api/agents/city-report/{identifier}`.
  - Added explicit `phase="save_failed"` with clear error message if save or read-back verification fails.
  - Marked `GET /api/agents/previous-reports` entries with `is_demonstration: True` and `label: "Synthetic demonstration export"`.
  - Updated `AiOperationsCenter.tsx` to display separate `Generation`, `Persistence`, and `Download` states, track typed `DownloadState` (`idle` / `verifying` / `downloaded` / `failed`), disable download button during verification, verify SHA-256 + `report_id` + `assessment_id` before download, notify when an existing saved report is reused, and distinguish `"Download saved report (.txt)"`, `"Download summary (.txt)"`, and `"Download demonstration export (.md)"`.
- **Tests executed:** `test_report_payload_metadata_and_idempotency`, `test_failure`, Chrome E2E report generation, verification, download, and reload persistence.
- **Actual result:** All passed. `GET /api/agents/city-report/88d67ab3-c996-4d99-b766-6b5748b006d6` returned `200`, UI verified SHA-256 & ID match before triggering download.
- **Remaining limitations:** Local persistence uses SQLite (`analysis_records`) and JSON job/approval stores (`jobs.json`, `approvals.json`). Existing failed retry entries remain visible in task history for auditability.

## Follow-up changes

- backend/app/services/approvals.py now validates saved records, writes through a temporary file and preserves the first decision. backend/app/routes/approvals.py returns HTTP 409 on a conflicting decision. backend/tests/test_jobs_and_approvals.py covers retries, conflicts and corrupt files.
- backend/app/routes/agents.py exposes findings from the same action sections used for saved reports. frontend/src/components/operations/AiOperationsCenter.tsx and center.css present actions first, open the latest result, hide inactive panels and put detailed evidence behind expandable controls. Reused reports distinguish pending work from saved results.
- The JSON stores still require single-process operation. Reviewer names in the browser are generic and do not authenticate a person. Public rollout requires verified identities and authorization for review decisions.
