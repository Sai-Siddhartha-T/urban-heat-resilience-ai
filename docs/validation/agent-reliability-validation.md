# Heatwise Agentic AI Reliability Validation

**Date:** December 21, 2026  
**Scope:** LangGraph `StateGraph` workflows, LangChain tools, FastMCP stdio integration, LLM provider routing (`groq`, `gemini`, `nugen`, deterministic fallback), and Operations Center orchestration.

---

## 1. Audited Architecture

| Component | File | Responsibilities | Tools / Nodes |
| --- | --- | --- | --- |
| Operations workflow graph | `backend/app/agents/graph.py` | Orchestrates city boundary QA, conditional HITL approval gate, and report summary | `supervisor` → `data_quality` → (`approval_gate` if `intent == "full_plan"` else `report`) → `report`; tool: `get_city_boundary_status` |
| Observed assistant graph | `backend/app/services/assistant_graph.py` | Read-only topic routing and evidence-bound specialist answers | `route` → (`geography` if `topic == "wards"` else `specialist`); tools: `ward_screen`, `evidence_answer` |
| Local MCP server | `backend/app/observed_mcp.py` | FastMCP stdio server exposing read-only & preview tools | `observed_report`, `reference_wards`, `ask_study`, `official_roster`, `survey_preview` |
| City task runner | `backend/app/routes/agents.py` | Executes all 6 Operations Center actions (`analyse`, `hot`, `risk`, `cool`, `plan`, `report`) | `POST /api/agents/city-task`, `GET /api/agents/city-report/{id}`, `GET /api/agents/previous-reports` |
| Jobs store | `backend/app/services/jobs.py` | Thread-safe JSON-backed job registry with `city_report` idempotency by `request_id` | `create_job`, `update_job`, `get_job`, `list_jobs` |
| Approvals store | `backend/app/services/approvals.py` | Thread-safe JSON-backed HITL checkpoint store | `create_approval`, `decide_approval`, `list_approvals` |

## 2. LLM Provider Handling & Grounding
- **NuGen (`assistant_graph.py`):** Used only for topic classification when keyword matching returns `unknown` and `provider == "nugen"`. Never generates numerical temperature claims; falls back to `used: "local"` on `httpx.HTTPError`, `ValueError`, or `RuntimeError`.
- **Groq (`india_regions.py`):** Used only for non-hotspot/non-cooling/non-risk general questions via `_call_groq_rag()`. Output is rejected if it mentions ungrounded sectors, temperatures, wards, or recommendations; deterministic `city-assessment` text is returned otherwise.
- **Provenance separation:** Every Operations Center response exposes `provider` and `assessment.id`, clearly distinguishing deterministic evidence answers from LLM output.

## 3. Observability
- Jobs track `id`, `kind`, `status`, `phase`, `progress`, `inputs`, `outputs` (including `assessment_id`, `report_id`, `digest`, `sources`, `generation_method`), `error`, `retries`, `created_at`, `updated_at`.
- Internal stack traces and raw JSON payloads are hidden inside the collapsed `Advanced System Details` disclosure in the UI.
