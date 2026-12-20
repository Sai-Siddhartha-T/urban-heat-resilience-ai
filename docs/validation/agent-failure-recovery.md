# Heatwise Agent Failure & Recovery Validation

**Date:** December 21, 2026

## Failure Modes & Observed Recovery Behavior

| Failure Scenario | Mechanism in Code | Expected Behavior | Status |
| --- | --- | --- | --- |
| Unknown city in `POST /api/agents/city-task` | `find_india_region()` check (`routes/agents.py`) | HTTP `404` (`Unknown city`), no job created | Verified (`test_city_task_rejects_unknown_city`) |
| LLM provider timeout / error | `except (httpx.HTTPError, ValueError, RuntimeError)` in `assistant_graph.py`; `try/except` in `_call_groq_rag()` | Graceful fallback to deterministic `local` / `city-assessment` without fabricating measurements | Audited |
| Unusable / missing weather data | `if not sectors: raise ValueError("Missing weather")` (`routes/agents.py`) | Job marked `failed`, `phase="failed"`, clear error message | Verified (`test_operations_evidence.py`) |
| Report persistence or read-back failure | `save()` + `saved_export()` SHA-256 verification (`routes/agents.py`) | Job marked `failed`, `phase="save_failed"`, HTTP `404` on `/city-report/{id}`, retry allowed with new job ID | Verified (`test_failure`) |
| Duplicate `city_report` request with same `request_id` | `jobs.create_job()` deduplicates non-failed `city_report` jobs by `(kind, inputs)` | Returns existing job with `reused: true`; no duplicate report saved | Verified (`test_report_payload_metadata_and_idempotency`) |
| Concurrent uncached city fetches | Per-city `threading.Lock` (`_CITY_FETCH_LOCKS` in `india_regions.py`) | Only one caller fetches; remaining callers reuse cache | Verified (`test_concurrent_city_fetches_share_cache`) |
| Missing `city_assessment_report` record | `saved_export()` checks `row.kind == "city_assessment_report"` | HTTP `404` (`Saved report unavailable`) | Verified (`test_failure`) |
| Atomic job store writes | `temp.write_text(...)` + `temp.replace(_STORE_PATH)` in `jobs.py` | Prevents partial JSON corruption on write interruption | Audited |
