# AI Operations Center Audit — December 21, 2026 Dry Run

## Scope
Audit of the Heatwise AI Operations Center and shared backend/frontend services for the five issues identified in the December 21, 2026 Chrome dry run. No architecture redesign, no GCP deployment, and no synthetic production data are introduced.

Baseline checks executed before edits:
- `.venv\Scripts\python.exe -m pytest backend/tests/test_operations_evidence.py -v` → **3 passed** (51.01s).
- `cd frontend && npx tsc --noEmit` → **Exit 0**.
- Direct reproduction script against `app.services.india_regions.get_india_city_workspace("Ahmedabad")` with mocked Open-Meteo apparent temperatures `[20.7, 19.7, 20.4, 20.7, 20.5]`.

## Baseline Reproduction Output
```text
RANKED SECTORS: [('Ahmedabad Core', 20.7, 1, True, True), ('Ahmedabad East', 20.7, 1, True, True), ('Ahmedabad West', 20.5, 3, False, True), ('Ahmedabad South', 20.4, 4, False, False), ('Ahmedabad North', 19.7, 5, False, False)]
OPT TARGETS: [(1, 'Ahmedabad Core', '0.8 – 1.9 °C (hypothetical sensitivity)'), (2, 'Ahmedabad North', '0.6 – 1.6 °C (hypothetical sensitivity)'), (3, 'Ahmedabad South', '0.4 – 1.1 °C (hypothetical sensitivity)')]
ASSESSMENT KEYS: ['id', 'generated', 'headline', 'evidence', 'method']
PEOPLE RISK KEYS: ['name', 'lat', 'lon', 'peak', 'at', 'level', 'pop', 'older', 'children', 'score', 'rank', 'sites']
```

---

## Issue 1 — Hotspot Ranking and Data Consistency

### Original Failure
During the Chrome dry run, AI chat listed Core, South, and East as hotspots when South (20.4 °C) was below West (20.5 °C).

### Current State & Remaining Root Causes
While `backend/app/services/city_evidence.py:rank()` already computes tie-aware, unrounded ranks for `realtime_map.sectors`, multiple downstream consumers still diverge or omit structured ranking data:
1. **`backend/app/services/india_regions.py` (`_load_city_workspace`, lines 340–363):** `optimization_plan` indexes the unsorted `sectors[0]`, `sectors[1]`, `sectors[2]` (fixed order: Core, North, South) instead of `ordered`. In the reproduction above, recommendations targeted North (19.7 °C, rank #5) and South (20.4 °C, rank #4) while skipping East (20.7 °C, tied #1) and West (20.5 °C, rank #3, above mean).
2. **`backend/app/services/city_evidence.py` (`rank` & `attach`):**
   - `rank()` sorts by Python float negation rather than `Decimal(str(v))` with a deterministic tie-break by name.
   - `attach()` exposes only a prose `headline` string on `w["assessment"]`, with no structured `ranking` object (`highest_locations`, `above_mean_locations`, `sample_mean_c`, `valid_count`, `total_count`, `comparison_available`, `ordered_sectors`).
3. **`backend/app/services/india_regions.py` (`get_india_city_thermal_map`, lines 786–824):** Independently re-fetches a 3×3 grid, substitutes `live_core_t` for missing readings, rounds `adj_t` to 2 decimals before classifying/ranking, assigns sequential `rank = idx + 1` with no tie handling, and marks `is_hotspot = band in ("hot", "extreme")` without exposing the workspace's authoritative `assessment`.
4. **`frontend/src/pages/StateCityWorkspacePage.tsx`:**
   - Line 373 states `"No sector currently exceeds the city mean threshold."` when `hotspotSectors` (`is_hotspot`, i.e., rank 1 only) is empty, conflating highest-temperature with above-mean locations.
   - Line 372 computes `Math.max(...)` locally instead of reading the authoritative `assessment`.

### Affected Files
- `backend/app/services/city_evidence.py`
- `backend/app/services/india_regions.py`
- `frontend/src/pages/StateCityWorkspacePage.tsx`
- `frontend/src/components/operations/AiOperationsCenter.tsx`

### Proposed Minimal Fix
- Sort with `Decimal(str(v))` and deterministic name tie-break in `city_evidence.rank()`.
- Attach a structured `ranking` dictionary to `w["assessment"]` containing exact highest-temperature locations, strictly above-mean locations, exact sample mean, valid/total counts, and comparison flag.
- Build `optimization_plan` targets from `ordered` (ranked valid sectors, never fixed `sectors[0..2]` and never missing sectors).
- Attach `ws["assessment"]` to `get_india_city_thermal_map()`, avoid substituting `live_core_t` for missing grid readings, and rank grid cells using unrounded values with `city_evidence.rank()` tie semantics (while clearly separating 2m air grid from LST hotspots).
- Update `StateCityWorkspacePage.tsx` and `AiOperationsCenter.tsx` to read `assessment.ranking` directly and distinguish highest-temperature from above-mean locations.

---

## Issue 2 — Geographic Evidence and Boundary Labels

### Original Failure
Review requests claimed ward-level evidence when reports used sampled locations.

### Current State & Remaining Root Causes
1. **`backend/app/services/city_evidence.py` (`boundary`):** Returns only a single text string instead of structured boundary provenance (`available`, `verified`, `used_for_allocation`, `source`, `ward_count`, `points_inside`, `points_total`, `legal_status`, `geographic_scope`, `spatial_coverage`, `limitations`).
2. **`backend/app/agents/graph.py` (`data_quality_node`, `approval_gate_node`):** Reads `municipal-sources.json` via `get_city_boundary_status()` without checksum verification or recording `used_for_allocation: False`, `points_inside`, and structured `geographic_scope` in approval `evidence`.
3. **`frontend/src/components/operations/AiOperationsCenter.tsx`:**
   - `friendlySummary()` handles `(municipal_outline)` and `(municipal_wards)` for legacy records, but does not handle `(unavailable)`.
   - Pending review cards do not render structured geographic-scope/boundary-verification fields distinguishing weather sampling points, administrative boundaries, risk-screening grids, and actual intervention sites.
4. **`frontend/src/pages/StateCityWorkspacePage.tsx` (lines 577–588):** The Optimizer page's `"Submit Plan for Approval"` button posts directly to `/approvals` without attaching `assessment`, `boundary_status`, or the sampled-location/no-ward-allocation disclosure.

### Affected Files
- `backend/app/services/city_evidence.py`
- `backend/app/agents/graph.py`
- `frontend/src/components/operations/AiOperationsCenter.tsx`
- `frontend/src/pages/StateCityWorkspacePage.tsx`

### Proposed Minimal Fix
- Add `boundary_info(city, coords)` returning structured provenance and verification status while keeping `boundary(city, coords)` returning the human-readable summary string.
- Include `geography` in `w["assessment"]` with explicit labels for `weather_sampling_points`, `administrative_boundaries`, `risk_screening_areas`, and `intervention_sites`.
- Enrich `agents/graph.py` `approval_gate_node()` evidence with `boundary_info` and explicit `used_for_allocation: False`.
- Handle `(unavailable)` in `friendlySummary()` and display structured geographic scope & boundary verification on review cards in `AiOperationsCenter.tsx`.
- Update `StateCityWorkspacePage.tsx` approval submission to include `assessment` and sampled-location disclosures.

---

## Issue 3 — Assessment Time and Data Provenance

### Original Failure
Missing forecast periods and input timestamps in assessment outputs.

### Current State & Remaining Root Causes
1. **`backend/app/services/city_evidence.py` (`attach`):** Embeds timestamps only in prose strings (`evidence[]`). It lacks a structured `provenance` object exposing:
   - `assessment_generated_at`
   - `weather_retrieved_at`
   - `observation_period`
   - `forecast_period`
   - `satellite_acquisition_date`
   - `population_reference_year`
   - `risk_assessment_period`
   - `sources` (with freshness)
   - `metric_distinctions` (apparent temperature vs satellite LST vs historical observations vs forecasts)
2. **`backend/app/services/city_evidence.py` (lines 65–69):** `cell["period"]` is omitted entirely when `cell["peak"] is None` (verified in reproduction script).
3. **`frontend/src/components/operations/AiOperationsCenter.tsx`:** Result detail views show only retrieval time and prose lines without structured provenance labels or freshness indicators.

### Affected Files
- `backend/app/services/city_evidence.py`
- `backend/app/services/india_regions.py`
- `frontend/src/components/operations/AiOperationsCenter.tsx`

### Proposed Minimal Fix
- Always set `cell["period"] = None` when forecast data is unavailable.
- Add structured `provenance` dictionary to `w["assessment"]` using only actual retrieved timestamps/dates/years (never invented values).
- Include satellite acquisition date only when a real cached raster exists; otherwise report `null` and `"Not used in this weather-based assessment"`.
- Render structured provenance fields and metric distinctions in `AiOperationsCenter.tsx` and keep them in saved reports.

---

## Issue 4 — Cooling Recommendation Transparency

### Original Failure
The six cooling-action buttons shared rule-based logic without transparent disclosure of generation method, preliminary status, or unverified site constraints.

### Current State & Remaining Root Causes
1. **`backend/app/services/india_regions.py` (lines 341–363, 410–413):**
   - `optimization_plan` returns hardcoded `"estimated_cooling_c": "0.8 – 1.9 °C (hypothetical sensitivity)"` (and similar ranges) with no supporting evidence or measured cooling claim.
   - Missing structured metadata: `generation_method`, `solver_used`, `llm_used`, `is_preliminary`, `verified_site`, `measured_cooling_benefit`, `unverified_factors`.
   - `geospatial_optimization` does not expose `generation_method`, `solver_used`, or `llm_used`.
2. **`frontend/src/pages/StateCityWorkspacePage.tsx`:**
   - Line 408 falls back to `"0.8–1.9 °C"` without even the hypothetical qualifier.
   - Lines 572, 622, 675, 694 describe the Optimizer page as `"powered by OR-Tools CP-SAT"` directly above the rule-based preliminary recommendations table.
3. **`frontend/src/components/operations/AiOperationsCenter.tsx`:** Does not show the generation method badge (`Rule-based regional screening · no solver or LLM`) or clearly distinguish preliminary suggestions from verified implementation sites on action results and review cards.

### Affected Files
- `backend/app/services/india_regions.py`
- `backend/app/services/city_evidence.py`
- `backend/app/routes/agents.py`
- `frontend/src/components/operations/AiOperationsCenter.tsx`
- `frontend/src/pages/StateCityWorkspacePage.tsx`

### Proposed Minimal Fix
- Replace hardcoded `estimated_cooling_c` values in `india_regions.py` regional-rules recommendations with `"Not measured (preliminary rule-based suggestion)"` and attach structured transparency fields (`generation_method: "regional_rules"`, `solver_used: False`, `llm_used: False`, `is_preliminary: True`, `verified_site: False`, `measured_cooling_benefit: False`, `unverified_factors`).
- Ensure chat explanations in `ask_india_city_rag()` cite the generation method and never exaggerate certainty or claim measured cooling benefits.
- Clearly distinguish preliminary regional rules from the separate `POST /api/optimization/run` OR-Tools CP-SAT solver in `StateCityWorkspacePage.tsx` and remove the ungrounded `"0.8–1.9 °C"` fallback.
- Display method and unverified-factors disclosures clearly in `AiOperationsCenter.tsx` while preserving the existing approval workflow.

---

## Issue 5 — Report Generation and Download Reliability

### Original Failure
First report interaction failed and a subsequent retry succeeded.

### Current State & Remaining Root Causes
1. **`backend/app/routes/agents.py` (`assess_city`, `saved_export`, `previous_reports`):**
   - `saved_export()` returns only `{"text": ...}` without returning structured `report_id`, `assessment_id`, `created_at`, `digest`, `sources`, and `is_demonstration: false` for verification alongside content.
   - `previous_reports()` does not include `is_demonstration: true` or a clear label separating demonstration exports from genuine assessment reports.
   - Failures during persistence/read-back emit a generic `"City assessment unavailable"` error and do not set a distinct `phase` (`"save_failed"` vs `"failed"`).
2. **`backend/app/services/jobs.py`:** `create_job()` correctly deduplicates non-failed `city_report` jobs by `(kind, inputs)` when `request_id` is supplied, returning `reused: True`.
3. **`frontend/src/components/operations/AiOperationsCenter.tsx`:**
   - Download tracking uses only an unstructured string (`downloads[j.id]`), with no separate typed state (`idle` / `verifying` / `downloaded` / `failed`) and no disabled guard while verifying.
   - Generation, saving, and download states are not shown separately on report cards.
   - `run.onSuccess` does not distinguish a reused report (`data.reused`) from a newly queued report.
   - Non-report summary downloads (`data:` URI) share the exact same button label (`"Download assessment"`) as SHA-256 verified saved reports.
   - Retry keeps the failed `request_id` in `sessionStorage` so a failed job and a later successful job can share the same `request_id` in history with limited explanation.

### Affected Files
- `backend/app/routes/agents.py`
- `frontend/src/components/operations/AiOperationsCenter.tsx`

### Proposed Minimal Fix
- Persist and return `report_id`, `assessment_id`, `created_at`, `digest`, `sources`, and `is_demonstration: False` in `city_assessment_report` and `GET /api/agents/city-report/{identifier}`.
- Track `phase="save_failed"` with a clear error message if saving or read-back verification fails.
- Mark `GET /api/agents/previous-reports` entries with `is_demonstration: True` and `label: "Synthetic demonstration export"`.
- In `AiOperationsCenter.tsx`:
  - Show separate `Generation`, `Persistence`, and `Download` states for reports.
  - Track download state structurally and disable duplicate clicks during verification.
  - Verify both SHA-256 digest and returned `report_id`/`assessment_id` metadata before triggering download.
  - Distinguish reused reports in feedback.
  - Label verified saved reports as `"Download saved report (.txt)"` and non-report summaries as `"Download summary (.txt)"`.
  - Keep demonstration exports clearly separated with an explicit warning badge.

## Follow-up review safety and everyday use

Inspection found that unreadable review history was treated as empty and a second decision could overwrite the original. The review store and decision route needed to preserve history on read failure and reject conflicting updates. The Operations Center also buried results in history, repeated technical details and described reused requests as saved before checking their phase. These findings came from code inspection. The original December download failure was not independently reproduced.
