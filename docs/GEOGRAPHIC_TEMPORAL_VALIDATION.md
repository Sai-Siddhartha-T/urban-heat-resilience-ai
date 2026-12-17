# Geographic and temporal validation — 10 November 2026

## Boundary decision

Candidate mode remains mandatory. No independently authenticated current AMC vector boundary has been obtained. Public discovery found AMC GIS procurement documentation, not an openly licensed current boundary download. An ArcGIS layer named Ahmedabad is insufficient evidence of municipal authority or epoch.

Official discovery source: https://ahmedabadcity.gov.in/Uploads/Tender/RFP_GIS%20Cell_Consultancy%20Work%20for%20Egov%20dept%20of%20AMC%20v3_786887c3-ad68-47a1-a306-7bc6fb95440d.pdf

The retained DataMeet source has 48 individually valid wards. The dissolved WGS84 geodesic area is 439.469778 km². `docs/evidence/boundary-audit.json` records pairwise overlaps and interior rings. Individual validity does not establish topology correctness. Internal rings cannot be classified as erroneous gaps without an official comparator. Coverage differences and authoritative area agreement remain unverified. The registry records a source-hash version and explicit candidate decision. Source files and prior Landsat caches remain preserved.

## Temporal processing

`scripts/temporal-products.py` orchestrates existing real Landsat retrieval. Monthly windows use calendar months. Seasons are winter December–February (labelled by ending year), summer March–May, monsoon June–September and post-monsoon October–November. Requested dates clip windows explicitly. These are documented analysis bins, not inferred meteorological onset dates.

Each product uses existing Collection 2 scaling, QA_PIXEL, QA_RADSAT and ST_QA masks and a per-pixel median. Scene provenance, exact requested dates, valid area and observation counts accompany each product. Counts represent valid scene observations, not independent days. Overlapping paths can contribute more than once per date. Zero count denotes no valid observations within the AOI; outside AOI is NoData. Cached pipeline versions remain separate.

Spatial anomalies subtract each period's spatial median over pixels with at least two observations. Hotspots exceed that reference by 2 °C; persistence is the fraction of eligible periods exceeding the threshold, with at least two eligible periods required. This exploratory threshold requires sensitivity analysis. Missing periods are excluded from the denominator and must be reported alongside results. Grids must have identical CRS, transform and shape. These maps are not climate-normal anomalies or SUHII.

The output grid is 30 m; Landsat thermal native sampling is 100 m. Neither resampling nor compositing creates 30 m thermal detail. Clear-sky bias and uneven temporal sampling limit seasonal comparisons. These historical composites are never current or continuously monitored temperatures.

SUHII requests now fail before retrieval or cache access pending review. See `RURAL_REFERENCE_REVIEW.md` for the proposed paired-acquisition methodology and approval requirements.

## Windows crash

Reproduced in `backend/tests/test_api.py::test_integrated_workflow`, then in a single Boolean-variable CP-SAT model without Heatwise. Python 3.12.4 (Anaconda distribution), OR-Tools 9.15.6755, NumPy 2.5.4, protobuf 6.33.6. `pip check` reports no broken requirements. An isolated OR-Tools 9.14.6206 wheel also crashes in the minimal model. This is not evidence of a Python 3.14-specific issue or a confirmed 9.15 regression.

Saved traces: `docs/evidence/windows-optimization-repro.txt`, `windows-minimal-solver.txt`, `windows-minimal-solver-9.14.txt`. Native access violations cannot be caught by Python try/except; the misleading claim in `safe_solve` was corrected. The native defect remains unresolved; a clean Windows Python/runtime comparison is still needed. No blanket skips were introduced.

Linux validation uses a fresh WSL Ubuntu 22.04 Python 3.10 virtual environment. The resolved dependency inventory and complete pytest output are saved under `docs/evidence/linux-*`. GitHub Actions adds Ubuntu Python 3.12 validation and frontend tests/builds; this configuration is prepared locally, not claimed to have run remotely.

## Actual execution results

- Original full Linux baseline: **414 passed, 32 failed, 6 errors**, 219 warnings, 155.37 seconds. The baseline outputs remain preserved in `evidence/linux-tests.txt` and `evidence/linux-tests.xml`.
- Final full Linux suite on WSL, Python 3.10.12: **462 passed, 0 failed, 81 warnings in 88.78 seconds**. `pip check` reported no broken requirements. No native OR-Tools process crash occurred. Final outputs are `evidence/phase-linux-full.txt` and `evidence/phase-linux-full.xml`.
- Failure reconciliation: **all 38 original unsuccessful tests map to passing final results**. Their original assertions/traces and root-cause classifications are retained in `FAILURE_LEDGER.md` and `evidence/failure-ledger.json`.
- Focused boundary, temporal, Landsat, evidence and model regressions: **60 passed, 15 warnings**.
- Frontend: **91 tests passed** across 11 files. TypeScript and production Vite build passed; Vite reports a 1,027.66 kB JavaScript chunk advisory.
- Real core-area monthly retrieval: March 2025 99.320% coverage; April 99.262%; May 99.038%. Maximum per-pixel observation counts: 7, 7, 1 respectively. May cannot support the two-observation persistence eligibility threshold.
- Real seasonal retrieval: summer 2025 99.320% coverage (23 selected scenes); post-monsoon 95.594% (13 selected scenes). Scene selection counts are not counts of valid acquisitions at each pixel.
- January 2025, winter December 2024–February 2025, and monsoon 2025: no valid composite pixels under the existing masks; explicitly missing. No substitutions or relaxed QA thresholds were used.
- Spatial anomaly/persistence output generated at `backend/data/landsat/monthly-spatial-products.tif`; input rasters and exact provenance are referenced by the monthly JSON evidence report. Summer/post-monsoon evidence was generated before the subsequent zero-count encoding refinement; those cache keys remain preserved.
- Boundary audit: 60 positive-area ward overlap pairs, summed pairwise area 1.267296 km² (not unique total overlap area); 100 interior rings. These findings preclude treating individual polygon validity as an approval decision.

## Remaining blockers

Authoritative boundary source/vintage comparison and the semantics of holes remain blocked; candidate mode is explicit and ward-level/citywide normal analysis remains unavailable. Winter/monsoon products correctly report missing observations rather than unsupported surfaces. Rural-reference methodology is proposed and unapproved, so SUHII stays disabled, including cached outputs. The native Windows solver defect is reproduced but its DLL/runtime cause is unresolved; this is separate from the passing Linux suite. Saved quality metadata cannot attribute missing pixels separately to cloud, shadow and thermal-uncertainty masks. The temporal workflow remains CLI/service based, with the data-coverage visualization in `evidence/temporal-coverage.svg`.
