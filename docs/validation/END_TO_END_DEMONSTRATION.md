# Heatwise — End-to-End Demonstration Guide (Ahmedabad)

## Starting Locally
```powershell
$env:PYTHONPATH='d:\Urban-Heat-Resilience-AI\backend'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open: `http://127.0.0.1:8000/#/assistant?city=Ahmedabad`

## Reproducible 9-Step Demonstration Flow
1. **Analyse a city** → Computes live Open-Meteo 5-point sample ranking with exact `Decimal` tie handling.
2. **Investigate a hot neighbourhood** → Displays only rank-1 tied highest-temperature locations, separate from above-mean locations.
3. **Identify areas at risk** → Displays 0.045° grid risk screening with WorldPop 2020 reference year and forecast period.
4. **Find cooling solutions** → Lists preliminary rule-based suggestions targeting top-ranked sampled sectors (explicitly no solver or LLM).
5. **Create a city cooling action plan** → Routes through LangGraph `approval_gate` creating a persistent pending HITL review.
6. **Inspect review card** → Verifies sampled-point scope, `Ward allocation used: No`, boundary checksum status, and unverified constraints.
7. **Approve / Request changes / Reject** → Persists decision via `POST /api/approvals/{id}/decide`.
8. **Generate & download report** → Shows separate `Generation`, `Persistence`, and `Download` states; verifies SHA-256 + `report_id` + `assessment_id` on download.
9. **Refresh page** → Confirms tasks, saved report, and review state persist from SQLite + JSON stores.
