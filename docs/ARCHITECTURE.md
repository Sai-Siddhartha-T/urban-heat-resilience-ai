# Heatwise — Technical Architecture

**Detailed subsystem breakdown:** [system-architecture.md](file:///d:/Urban-Heat-Resilience-AI/docs/architecture/system-architecture.md)

## High-Level System Diagram

```mermaid
flowchart LR
    UI["Frontend (React + TypeScript + Vite)"] --> GW["API / Proxy (Vite dev proxy / server/index.js)"]
    GW --> API["FastAPI Backend (backend/app/main.py)"]
    API --> DB["SQLAlchemy (SQLite / PostgreSQL + PostGIS)"]
    API --> ST["JSON Stores (jobs.json / approvals.json)"]
    API --> GEO["Geospatial Data (Landsat GeoTIFF, WorldCover, Boundaries, WorldPop)"]
    API --> EXT["External APIs (Open-Meteo, OpenAQ v3, Earth Engine)"]
    API --> ML["ML / XAI / DL (sklearn, XGBoost, LightGBM, TreeSHAP, PyTorch)"]
    API --> OPT["OR-Tools CP-SAT Optimizer"]
    API --> AGT["LangGraph StateGraph + FastMCP (stdio)"]
```

## Core Stack (Implemented)
- **Frontend (`frontend/`):** React, TypeScript, Vite (`vite build`), TanStack Query, React-Leaflet, Recharts, Vitest.
- **Gateway (`server/index.js`):** Express.js server/proxy layer alongside Vite dev proxy (`/api` → `http://127.0.0.1:8000`).
- **Backend (`backend/app/`):** FastAPI with SQLAlchemy (`db.py`), Alembic-style migrations (`migrations.py`), Pydantic schemas (`schemas/`), and modular routers (`routes/`).
- **Data & Geospatial:** Cached USGS Landsat 8/9 Collection 2 Level-2 GeoTIFFs (`backend/data/landsat/`), ESA WorldCover 2021 (`backend/data/context/` for Ahmedabad, Delhi, Hyderabad), WorldPop 2020 risk grids & OSM facility files (`backend/data/risk/`), and municipal boundary snapshots (`backend/data/boundaries/municipal-sources.json`).
- **ML, XAI & DL:** Spatial/temporal CV (`ml.py`, `ml_train.py`), `ml_suite.py`, TreeSHAP (`xai.py`), and 8 PyTorch architecture definitions (`dl_suite.py` — forward-check verified, awaiting training data).
- **Agents & MCP:** LangGraph `StateGraph` (`agents/graph.py`, `services/assistant_graph.py`), optional Groq/NuGen/Gemini providers with deterministic fallbacks, and local stdio FastMCP server (`observed_mcp.py`).
- **Optimization:** Google OR-Tools CP-SAT (`services/optimization.py`, isolated via `solver_worker.py`) with literature-grounded intervention catalog (`services/planning.py`), zero financial cost variables.
- **HITL & Reporting:** Persistent approval checkpoints (`services/approvals.py`), idempotent job queue (`services/jobs.py`), and SHA-256 verified report exports (`routes/agents.py`, `analysis_records` table).
