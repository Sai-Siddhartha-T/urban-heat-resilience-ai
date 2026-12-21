# AI Operations Center E2E Validation — December 21, 2026

## Test Environment
- URL: `http://127.0.0.1:8000/#/assistant?city=Ahmedabad`
- Backend: FastAPI / Uvicorn serving built `frontend/dist` and `/api/*`
- Automated suites run prior to E2E:
  - Backend: `.venv\Scripts\python.exe -m pytest backend/tests/test_operations_evidence.py backend/tests/test_agents_graph.py backend/tests/test_jobs_and_approvals.py -v` → **16 passed** (after fixing `people_risk` 5-of-9 rows bug caught on first run)
  - Frontend typecheck & build: `npx tsc --noEmit` & `npm run build` (`tsc -b && vite build`) → **Exit 0**, built in 23.03s (`2149` modules transformed)
  - Frontend unit tests: `npm test -- --run` (Vitest v3.2.7) → **13 test files passed, 98/98 tests passed** in 6.12s

## Chrome E2E Results

### 1. Initial Load (Ahmedabad)
- Status: `All systems working`
- Stats: `1 Completed`, `0 In progress`, `0 Awaiting your review`, `0 Reports`
- All 6 action buttons present and enabled.
- Demonstration exports clearly separated under `Synthetic demonstration exports · excluded from report count`.

### 2. All Six Operations Center Actions
All 6 actions returned `POST /api/agents/city-task [202]` and completed cleanly:
1. **Analyse a city** → Completed (`2`)
2. **Investigate a hot neighbourhood** → Completed (`3`)
3. **Identify areas at risk** → Completed (`4`)
4. **Find cooling solutions** → Completed (`5`)
5. **Create a city cooling action plan** → Completed (`6`), `Awaiting your review: 1`, status `Action needed`
6. **Generate a report** → Completed (`7`), `Awaiting your review: 1`, `Reports: 1`

All 6 actions shared Assessment ID **`b9037212cd67f5e37f2f`** with headline:
`Highest apparent temperature · Ahmedabad West (17.7 °C). Strictly above sample mean · Ahmedabad West, Ahmedabad Core, Ahmedabad East.`

### 3. Saved Report Verification & Download
- Report ID: `88d67ab3-c996-4d99-b766-6b5748b006d6`
- Assessment ID: `b9037212cd67f5e37f2f`
- Created: `Dec 21, 2026, 03:08 AM`
- Separate states before download: `Generation: Done · Persistence: Saved & verified in database · Download: Not requested`
- Method: `Rule-based regional screening · no solver or LLM`
- Data sources: `Open-Meteo Atmospheric Forecast/Analysis API · WorldPop/GP/100m/pop_age_sex_cons_unadj/IND_2020 · SBM GIS Production (ULB 802484, 48 approved wards)`
- Observation: `2026-12-21T03:00 IST (Asia/Kolkata)`
- Forecast/Risk period: `2026-12-21 04:00:00 through 2026-12-22 03:00:00`
- Satellite acquired: `Not used in this weather assessment`
- Population year: `2020` · Freshness: `retrieved_now`
- Geographic scope: `Sampled weather points only (ward reference checked for containment, not used for allocation) · Boundary available: Yes · Verified: Yes · Used for allocation: No`
- Clicked `Download saved report (.txt)`:
  - `GET /api/agents/city-report/88d67ab3-c996-4d99-b766-6b5748b006d6` → **HTTP 200**
  - Status message: `Verified against saved assessment (SHA-256 & ID match). Download started.`

### 4. Pending Review Card (`Your attention needed`)
- Header: `Ahmedabad · Awaiting your review`
- Summary: `Review preliminary cooling suggestions for Ahmedabad. No ward allocation or verified intervention sites.`
- Geographic scope: `Sampled weather points only (ward reference checked for containment, not used for allocation) · Ward allocation used: No · Boundary available: Yes · Verified: Yes`
- Method disclosure: `Preliminary regional rules (no solver or LLM). Not verified implementation sites. Unverified: land access, permissions, water availability, costs, maintenance.`
- Buttons `Approve`, `Request changes`, and `Reject` all visible and enabled.

### 5. Ask Heatwise Consistency
- Question: `"Which hotspots need cooling?"`
- `POST /api/india/city/ask` → **HTTP 200**
- Answer matched exact Assessment ID `b9037212cd67f5e37f2f`, highest location `Ahmedabad West (17.7 °C)`, above-mean locations `Ahmedabad West, Ahmedabad Core, Ahmedabad East`, and ranked cooling suggestions (`West → Cool roofs`, `Core → Urban tree canopy`, `East → Permeable pavements`).
- Expanded `Sources & provenance` confirmed generation time, retrieval time, observation timestamp, forecast/risk period, satellite status, population year `2020`, and boundary checksum verification.

### 6. Reload Persistence & Diagnostics
- After reloading `http://127.0.0.1:8000/#/assistant?city=Ahmedabad`:
  - Status remained `Action needed`
  - Stats remained `7 Completed`, `0 In progress`, `1 Awaiting your review`, `1 Reports`
  - Latest saved report banner, pending review card, and all 7 completed task disclosures persisted.
- Console errors/warnings: **0**
- Failed network requests (HTTP ≥ 400): **0** (`168/168` requests returned `200`, `202`, or `304`)
- No unexpected UI overlaps observed.

## Note on Earlier Persisted Task
The pre-existing `12:41 AM` task (`33c3a73fbcaa7d35899b`) reflects an earlier Open-Meteo snapshot (`Ahmedabad Core, Ahmedabad East (20.4 °C)`). All 6 tasks executed in this walkthrough and the Ask Heatwise query reflect the live `03:07–03:08 AM` assessment (`b9037212cd67f5e37f2f`).

## December 22 local follow-up

The isolated Chrome walkthrough completed all six Ahmedabad tasks with assessment 58c926fcd1e197caa5c5. Chat and the report agreed on the Core and East tie. The map and review had the same assessment ID. Request changes persisted. History reopened after refresh. The downloaded file matched the stored SHA-256 digest. An intentionally blocked download produced an error and retry downloaded the report. At 390 pixels the page had no horizontal overflow.

The evidence, graph and jobs/approvals suites passed 20 tests. Vitest passed 98 tests. TypeScript and the production build succeeded with a Vite bundle size warning. This follow-up did not repeat browser checks in the other 35 cities or validate a public deployment.
