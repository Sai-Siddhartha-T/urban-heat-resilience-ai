# Heatwise — Release Readiness Checklist

- [x] Operations Center 5 issues audited, fixed, and verified in Chrome E2E (`0` console errors, `168/168` HTTP 200/202/304)
- [x] Shared authoritative `assessment` record across chat, map, reports, and review cards
- [x] Exact `Decimal` tie-aware unrounded ranking; highest-temperature separated from above-mean
- [x] Boundary provenance & sampled-location disclaimers disclosed everywhere; `used_for_allocation: false`
- [x] Structured provenance timestamps & metric distinctions exposed; no invented dates/periods
- [x] Cooling recommendation method (`regional_rules`, `solver_used: false`, `llm_used: false`) and unverified site factors disclosed
- [x] Idempotent report generation, `save_failed` phase, SHA-256 + ID verified downloads, demonstration exports excluded
- [x] Backend tests passing (`16/16` ops/agents/jobs + `32/32` optimization + `13/13` agent/failover/HITL)
- [x] Frontend `tsc --noEmit`, `vite build`, and Vitest (`98/98`) passing
- [x] Independent 36-city geospatial audit and ML/DL spatial validation documented with zero fabricated metrics
- [x] No GCP deployment performed; no synthetic production data introduced
- [ ] **Future work (non-blocking for technical demo):** Ingest multi-date Landsat stacks for temporal ML/DL training, add remaining 16 municipal ward boundaries, and install `mlflow` / PostgreSQL-backed job locks for multi-worker production hosting.
