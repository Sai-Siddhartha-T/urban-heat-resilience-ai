# End-to-end execution matrix

This matrix tracks acceptance, not the existence of files. Existing working observations, demos, scientific services and acquired data must remain intact.

| Capability | Existing implementation | Missing work | Validation required |
|---|---|---|---|
| Observed heat | Cached QA-masked Landsat; six Ahmedabad composites; maps, points, hotspots | Disjoint-period persistence, hotspot selection, native exports | Real raster API and browser |
| Environmental | Co-located NDVI/NDBI associations; source adapters | Selected-region summaries and workflow output | Native-pixel arithmetic and UI |
| Prediction / SHAP | Spatial and temporal ML pipeline, TreeSHAP | Eligible time-series dataset and validated model registry connection | Holdout acceptance; refuse inadequate inputs |
| Risk | Hazard/exposure/vulnerability functions, population raster samplers | Verified co-located population/vulnerability integration | Missing-data safety and spatial scoring |
| Mitigation | Intervention catalogue and scenario calculations | Parameter evidence review, actual candidate inputs, observed baseline adapter | Physical constraints and labelled scenario effects |
| Optimization | CP-SAT constraints without finance | Verified candidate input contract, isolation from native crash | Feasible/infeasible and rejected-location tests |
| Providers | Groq/Gemini abstraction, configured Nugen env | Central settings; documented Nugen interface and live check | Secret-safe mocks and separate live probes |
| LangChain / MCP | Absent | Typed tools sharing scientific services; official SDK transport | Tool schema and protocol execution |
| LangGraph / approvals | Absent | Specialized graphs, durable checkpoints, authorization, interrupt/resume | Restart, approve/reject/modify, replay and ownership checks |
| Assistant / reports | Legacy demo-state routes and observed JSON | Real tool-grounded requests, workflow traces, PDF, publication approval | Actual evidence through UI |
| Persistence / jobs | SQLAlchemy, migration ledger, SQLite/PostGIS | Workflow/job/approval persistence, bounded background execution | Migration and recovery tests |
| Regression | Prior Linux failure ledger and native Windows repro | Rerun Linux suite; isolate/reproduce OR-Tools separately | Captured results, no weakened assertions |

Order: central settings/provider contract; observed/environmental tools; physical and population input eligibility; durable graphs and approvals; tool-using assistant; frontend/reporting; full regression and security review. No capability is accepted until its relevant service tests and UI exercise pass.
