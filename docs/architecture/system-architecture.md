# Heatwise — Detailed System Architecture

## 1. Frontend (`frontend/src/`)
- **Entry & Routing:** Hash-based routing (`useHashRouter.ts`) serving city workspaces (`StateCityWorkspacePage.tsx`), `ThermalIntelligenceMap.tsx`, `PeopleRisk.tsx`, `ExplainEvidence.tsx`, `MitigationSimulator3D.tsx`, and `AiOperationsCenter.tsx`.
- **State & API:** TanStack Query calling `/api/*` via `services/apiClient.ts`.
- **Data Consistency:** Displays shared `assessment` objects (`id`, `ranking`, `geography`, `provenance`, `method`) identically across Operations Center actions, chat, review cards, and saved reports.

## 2. Backend Routers (`backend/app/routes/`)
| Router | Prefix | Responsibility |
| --- | --- | --- |
| `india.py` | `/api/india` | 36-city registry, live city workspace, RAG Q&A (`/city/ask`), observations, thermal map, pixel inspection, ward snapshots |
| `agents.py` | `/api/agents` | LangGraph workflow runner (`/run`), async city tasks (`/city-task`), SHA-256 verified saved reports (`/city-report/{id}`), legacy demo exports (`/previous-reports`) |
| `jobs.py` | `/api/jobs` | Job listing, status lookup, and creation (with `city_report` idempotency by `request_id`) |
| `approvals.py` | `/api/approvals` | HITL pending review listing, creation, and `approved` / `changes_requested` / `rejected` decisions |
| `optimization.py` | `/api/optimization` | OR-Tools CP-SAT execution (`/run`) with half-water sensitivity alternative and run history (`/results`) |
| `reports.py` | `/api/reports` | Legacy synthetic demonstration report exports (JSON, CSV, Markdown) |
| `workspace.py` | `/api` | Normal-mode observed workspace, point inspection, and evidence-bound Q&A |

## 3. Shared Assessment Pipeline (`backend/app/services/city_evidence.py`)
- `rank()` & `rank_by_field()`: Exact `Decimal` unrounded descending sort with deterministic tie-breaking and competition ranks.
- `boundary_info()`: SHA-256 and feature-count verification against `municipal-sources.json` with `used_for_allocation: False`.
- `attach()`: Produces a single authoritative `assessment` dictionary with `id`, `headline`, `evidence`, `method`, `ranking`, `geography`, and `provenance`.

## 4. LangGraph Workflows & FastMCP
```mermaid
flowchart TD
    S["START"] --> SUP["supervisor"]
    SUP --> DQ["data_quality (get_city_boundary_status)"]
    DQ -->|"intent == full_plan"| AP["approval_gate (create pending HITL approval)"]
    DQ -->|"other intents"| R["report"]
    AP --> R
    R --> E["END"]
```
- `observed_mcp.py` exposes 5 local stdio FastMCP tools: `observed_report`, `reference_wards`, `ask_study`, `official_roster`, `survey_preview`.

## 5. Persistence Layer (`backend/app/db.py`)
- **SQLAlchemy (`heatwise.db` on SQLite or PostGIS on PostgreSQL):** `analysis_records` (including `city_assessment_report`), `zones`, `data_assets`, `schema_migrations`, `survey_reviews`.
- **JSON Stores:** `backend/data/jobs.json` (atomic temp-file replace) and `backend/data/approvals.json` guarded by in-process `threading.Lock`.

## 6. ML, XAI, DL & Optimization
- **ML (`ml.py`, `ml_train.py`, `ml_suite.py`):** RandomForest, XGBoost, LightGBM, Linear/Ridge/Lasso, IsolationForest, KMeans, DBSCAN.
- **XAI (`xai.py`):** Additive TreeSHAP attributions with explicit non-causal disclaimers.
- **DL (`dl_suite.py`):** `LSTMForecaster`, `GRUForecaster`, `SpatialCNN`, `CNNLSTM`, `ConvLSTMForecaster`, `ThermalAutoencoder`, `MiniUNet`, `TemporalTransformer` (architecture-verified; 0 trained weight files stored).
- **Optimization (`optimization.py`, `planning.py`):** Discrete 5%-step OR-Tools CP-SAT solver over 8 literature-grounded interventions; zero financial/budget variables.
