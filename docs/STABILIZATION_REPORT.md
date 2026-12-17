# Heatwise stabilization report

Status: the engineering acceptance criteria are met. Ward authority/vintage and rural-reference approval remain external scientific gates; candidate geometry stays blocked from authoritative analytics. Existing real Landsat products, provenance, source geometry and frontend work are preserved.

## Acceptance status

| Requirement | Result |
|---|---|
| Topology issues documented and classified | Complete; all 60 overlaps and 100 dissolved interior rings have measurements and unresolved classifications. |
| Unverified ward geometry excluded from authoritative analysis | Complete; normal-mode API rejects unapproved boundary versions. |
| Original 38 backend failures/errors | Complete; individually recorded and mapped to passing final test identities in `FAILURE_LEDGER.md` and `evidence/failure-ledger.json`. |
| Full Linux backend suite | Pass: 462 passed, 0 failed, 81 warnings. |
| Frontend tests | Pass: 91 tests in 11 files. |
| Production frontend build | Pass; Vite reports a 1,027.66 kB JavaScript chunk warning. |
| Landsat functionality and seasonal missingness | Preserved and regression-tested; unsupported seasons remain unavailable. |
| SUHII | Disabled for new requests and legacy cached outputs pending reference/methodology approval. |

## Geospatial topology

The candidate source contains 48 individually valid polygons in declared EPSG:4326; coordinate ranges are plausible but do not independently prove correct georeferencing. Per-ward effective dates are absent. No official dated comparator was obtained, so administrative-vintage consistency, municipal completeness and the meaning of enclosed areas remain unverified.

`TOPOLOGY_AUDIT.md` lists every affected ward pair with geodesic overlap area, percentage of both wards, and sliver screening. There are 60 positive-area pairs, totaling 1.267296 km² of pairwise overlap (not unique coverage), including 17 below the 0.001 km² review threshold. No exact or near-duplicate pair was found at intersection-over-union >= 0.99.

The source polygons have no individual interior rings. The dissolved union has 100 interior rings totaling 8.930360 km²; 60 are below 0.001 km². They are classified individually as enclosed inter-ward gaps with unresolved semantics, not automatically treated as water, legitimate exclusions or errors. Exterior gaps cannot be assessed without an authoritative extent. All geometries remain unmodified. `evidence/detailed-topology.json` records per-geometry checks, pair/ring geometry, adjacency, source identifiers and correction recommendations; the audit binds to the source SHA-256.

Recommended action is to obtain a dated, authoritative AMC ward dataset, reconcile identifiers and effective dates, and have a reviewer compare shared edges and exclusions before producing a separately versioned boundary. No official boundary is inferred or approved. Candidate status remains.

## Backend failure investigation and fixes

The original Linux baseline had 414 passed, 32 failed and 6 errors. The evidence ledger retains every original test identity, assertion/exception and traceback and maps all 38 to a passing final result. Thirty-four failures shared an XGBoost/SHAP compatibility defect: SHAP attempted to parse XGBoost's vector-form `base_score` as a scalar. The application now uses XGBoost's native exact TreeSHAP contributions for that model, retaining its trained booster and best-iteration range. Regression coverage checks contribution additivity across persisted/reloaded models. API 422s, concurrent-state failures and missing derived response fields were downstream manifestations of the same model failure. One additional temporal-validation case had a missing split-strategy metadata field and a malformed timestamp fixture; both are corrected. Three more were stale API/mode test contracts, not runtime-environment failures.

Three stale test contracts were corrected without weakening rejection behavior: implicit demo activation from `TESTING` is no longer expected; the date limit is five years rather than one; and a renamed five-year rejection test is paired with an accepted multi-year interval. The full run also exposed an outdated exact spatial split-metadata expectation; the existing `strategy` field is now asserted explicitly. No tests were removed or skipped.

Normal-mode analytical readiness requires measured data and a reviewed, versioned boundary approval bound to a source checksum. The shared state path protects heat ranking, population exposure, risk and citywide aggregation; optimization selects zones only through that guarded state. The API registry and frontend workspace expose candidate/unverified status and explain blocked uses. Synthetic analysis remains an explicit, separately labelled demo.

SUHII is disabled before Landsat retrieval/cache access when a rural reference is requested. Legacy evidence-layer payloads cannot re-enable it; asset details and raw records suppress SUHII fields with an explicit `disabled_content` notice, the map layer reports unavailable, and raster download returns HTTP 409 before asset/cache lookup. Tests cover each path.

## Satellite temporal quality

`evidence/temporal-quality-audit.json` checks saved scene timestamps against requested windows, per-pixel integer observation counts and scene-count bounds, QA metadata, CRS, affine transform, shape and resolution. Available products align on the same grid. The retained per-pixel median uses Landsat Collection 2 scaling and QA_PIXEL cloud/shadow/snow, QA_RADSAT selected-band saturation and ST_QA uncertainty masks. The 30 m output grid does not add detail beyond 100 m native thermal sampling.

March and April 2025 coverage is 99.320% and 99.262%, with up to 7 valid scene samples per pixel. May is 99.038% covered but has at most one sample per pixel, so it does not meet the two-observation persistence threshold. Summer 2025 coverage is 99.320% and post-monsoon is 95.594%; uneven clear-sky sampling and scene counts (not independent dates) limit seasonal comparability.

January 2025, winter 2024-12 through 2025-02 and monsoon 2025 have no valid composite pixels under the retained masks. They remain explicitly missing; no scene substitution or relaxed QA threshold was used. Saved evidence cannot attribute missingness separately to cloud, shadow or thermal uncertainty. The coverage visualization at `evidence/temporal-coverage.svg` explains this and validates as UTF-8 XML. Historical composites are never described as current/live temperature. Earlier seasonal caches encode zero-count pixels as NoData; that is documented, not silently rewritten.

## Files changed in the phase

- Backend: `backend/app/routes/data.py`; `backend/app/schemas.py`; `backend/app/schemas/evidence.py`; services `boundaries.py`, `evidence.py`, `features.py`, `geospatial.py`, `landsat.py`, `ml.py`, `optimization.py`, `sources.py`, `state.py`, `temporal.py`, `xai.py`; `backend/requirements.txt`; and boundary/Landsat product data under `backend/data/`.
- Regression tests: `test_backend_m6_architecture.py`, `test_boundaries.py`, `test_challenger_m2_api_budget.py`, `test_e2e_tiers.py`, `test_evidence_api.py`, `test_landsat_pipeline.py`, `test_ml_pipeline.py`, `test_ml_xai.py`, `test_pipeline.py`, `test_satellite.py`, `test_stabilization.py`, `test_temporal.py`.
- Frontend: `EvidenceLayerPreview.tsx`, `DataDialog.tsx`, `EvidenceWorkspacePage.tsx`, `evidenceWorkspace.test.tsx`, `types/data.ts`, `types/evidence.ts`.
- Documentation: `API_CONTRACT.md`, `METHODOLOGY.md`, `ENVIRONMENTAL_IMPLEMENTATION_STATUS.md`, `GEOGRAPHIC_TEMPORAL_VALIDATION.md`, `RURAL_REFERENCE_REVIEW.md`, this report, `TOPOLOGY_AUDIT.md` and `FAILURE_LEDGER.md`.
- Reproducible audit/processing scripts: `boundary-audit.py`, `detailed-topology.py`, `failure-ledger.py`, `linux-tests.sh`, `temporal-products.py`, `temporal-quality-audit.py`; CI validation workflow: `.github/workflows/validation.yml`.
- Evidence: boundary/topology audit JSON, original and final Linux test logs/XML/dependency inventories, frontend test/build logs, Landsat temporal reports and the coverage SVG under `docs/evidence/`.

## Validation and outstanding blockers

- Linux / WSL, Python 3.10.12: `pip check` reported no broken requirements; full `pytest -v --junitxml=...`: **462 passed, 0 failed, 81 warnings in 88.78s**. Results: `evidence/phase-linux-full.txt` and `phase-linux-full.xml`.
- Original failure reconciliation: **38 of 38 final results passed**; exact identities and saved baseline traces: `FAILURE_LEDGER.md` and `evidence/failure-ledger.json`.
- Focused boundary, temporal, Landsat, evidence and model regression tests: **60 passed, 15 warnings in 16.40s**.
- Frontend `npm run test`: **91 passed across 11 files**. `npm run build`: TypeScript and Vite succeeded; the generated JS chunk is 1,027.66 kB and triggers Vite's size advisory.

Authoritative boundary source/vintage, hole semantics and rural-reference methodology still require external review; therefore real ward-level/citywide analysis and SUHII remain unavailable. The separately reproduced Windows OR-Tools native solver crash is not a Linux test failure and remains a Windows runtime investigation. Saved seasonal products do not isolate each QA mask's contribution to missing pixels.
