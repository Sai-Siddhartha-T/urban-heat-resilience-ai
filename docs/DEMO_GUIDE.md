# Heatwise — Public Demonstration Guide (Ahmedabad)

**Last Verified:** December 21, 2026 (Local Chrome E2E, `0` console errors, `168/168` HTTP 200/202/304)  
**Deployment:** Local demonstration only (not deployed to GCP).

---

## 1. Local Setup & Startup

From the repository root (`d:\Urban-Heat-Resilience-AI`):

```powershell
$env:PYTHONPATH='d:\Urban-Heat-Resilience-AI\backend'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Wait until Uvicorn prints `Application startup complete.`, then open Chrome at:

- **AI Operations Center:** `http://127.0.0.1:8000/#/assistant?city=Ahmedabad`
- **Optimizer Page (OR-Tools CP-SAT):** `http://127.0.0.1:8000/#/optimizer?city=Ahmedabad`
- **Thermal Intelligence Map:** `http://127.0.0.1:8000/#/map?city=Ahmedabad`

> **Tip:** To rebuild the frontend after any UI change: `cd frontend; npm run build`.

---

## 2. Complete 7-Step Ahmedabad Demonstration Workflow

### Step 1 — City Heat Analysis
- **Action:** In AI Operations Center, click **Analyse a city**.
- **Expected output:**
  - Status moves to `In progress`, then completes cleanly.
  - Displays all 5 Open-Meteo sampled points (`Core`, `North`, `South`, `East`, `West`) with exact `Decimal`-sorted apparent temperatures, retrieval timestamp, and observation timezone (`IST`).
  - Explicitly notes satellite LST is excluded from this weather-based assessment.

### Step 2 — Hotspot Investigation
- **Action:** Click **Investigate a hot neighbourhood**.
- **Expected output:**
  - Distinguishes the **rank-1 highest apparent temperature location(s)** (including ties) from **strictly above sample mean** locations.
  - Shares the exact same `Assessment ID` as all other actions and the `Ask Heatwise` chat box.

### Step 3 — Population Risk Assessment
- **Action:** Click **Identify areas at risk**.
- **Expected output:**
  - Displays 0.045° risk-screening grid cells (explicitly labeled **not wards**), Open-Meteo next-24-hour forecast period (`IST`), and `WorldPop/GP/100m/pop_age_sex_cons_unadj/IND_2020` (`reference year 2020`).

### Step 4 — Cooling Recommendations
- **Action:** Click **Find cooling solutions**.
- **Expected output:**
  - Targets the top-ranked sampled sectors (never unsorted fixed sectors).
  - Clearly displays method: **`Rule-based regional screening · no solver or LLM`**.
  - Discloses unverified site constraints (`land access, permissions, water availability, costs, maintenance`) and claims **no measured cooling benefits**.

### Step 5 — Intervention Optimization (Separate Solver)
- **Action:** Open `http://127.0.0.1:8000/#/optimizer?city=Ahmedabad` (or call `POST /api/optimization/run`).
- **Expected output:**
  - Clearly separates preliminary regional rules from the **OR-Tools CP-SAT** discrete solver.
  - Enforces physical surface capacities, protected-area ground exclusion, vegetation ceiling, and water limits with **zero financial budget/cost variables**.
  - Labels all cooling estimates as hypothetical literature-derived ranges.

### Step 6 — Human-in-the-Loop Approval
- **Action:** Return to AI Operations Center and click **Create a city cooling action plan**.
- **Expected output:**
  - Routes through LangGraph `approval_gate` and creates a pending card under **Your attention needed**.
  - Shows `Geographic scope: Sampled weather points only`, `Ward allocation used: No`, `Boundary available: Yes · Verified: Yes` (SBM GIS Production, ULB 802484, 48 wards, legal status unconfirmed), and the method disclaimer.
  - **Approve**, **Request changes**, and **Reject** buttons are enabled and persist decisions via `POST /api/approvals/{id}/decide`.

### Step 7 — Report Generation, Verification & Download
- **Action:** Click **Generate a report**, expand the completed `City heat report · Ahmedabad` disclosure under **Reports and history**, and click **Download saved report (.txt)**.
- **Expected output:**
  - Separate states shown: `Generation: Done · Persistence: Saved & verified in database · Download: Not requested`.
  - Displays `Report ID`, `Assessment ID`, `Created` timestamp, `Method`, `Data sources`, `Observation`, `Forecast/Risk period`, `Satellite acquired`, `Population year`, and `Geographic scope`.
  - On download: `GET /api/agents/city-report/{id}` returns `200`, UI verifies **SHA-256 + Report ID + Assessment ID match**, and displays `Verified against saved assessment (SHA-256 & ID match). Download started.`
  - Refreshing the browser preserves all completed tasks, the saved report, and the pending/decided review.

---

## 3. Data Sources & Key Limitations to Mention Live
- **Weather:** Open-Meteo 2m apparent temperature & 24h forecast (5 sample points / 0.045° grid, not full administrative wards).
- **Boundaries:** 20/36 cities have SHA-256 verified ward snapshots (Ahmedabad: 48 wards, checksum verified); current legal status unconfirmed; never used for weather risk allocation.
- **ML/DL:** Current NDVI/NDBI-only regression models are for within-scene analysis, not uncalibrated cross-city forecasting; all 8 PyTorch DL architectures are architecture-verified awaiting training data.
- **Demonstration Exports:** Legacy synthetic markdown reports are strictly excluded from the report count and labeled `Synthetic demonstration exports`.
