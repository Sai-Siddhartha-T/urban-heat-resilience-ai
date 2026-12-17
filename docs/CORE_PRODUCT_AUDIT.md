# Core product audit and execution plan — 12 November 2026

Scope: complete the first observed-heat vertical slice without promoting demo models or unverified boundaries. Existing uncommitted work is preserved.

| Area | Existing implementation and current eligibility |
|---|---|
| Landsat | `landsat.py` retrieves QA-masked L2SP, scales thermal/reflectance bands, caches GeoTIFF and metadata. One city-scoped Ahmedabad asset and six cached composite metadata files exist. Cache default incorrectly used repository `data` instead of `backend/data`. |
| Raster processing | Rasterio reprojection/display grids, NDVI/NDBI, observation counts, statistics and downloads exist. Evidence verification independently resolved the wrong directory; summaries trusted persisted flags. |
| Temporal | `temporal.py` has monthly/seasonal orchestration and aligned-grid anomalies/persistence. Cached core-AOI composites exist, but have no normal frontend integration. Overlapping seasonal/monthly periods must not count as independent persistence observations. |
| ML | `ml.py`, `features.py` and training CLI contain training, spatial/temporal partitions, metrics and intervals. No validated normal-mode model is established for these acquired composites. Do not trigger implicit training. |
| XAI | `xai.py` contains TreeSHAP and local/global explanation machinery. Requires a validated model. Observed co-located index associations can be shown separately, with no causal claims. |
| Demographics/risk | Raster sampling and hazard/exposure/vulnerability functions exist. No validated co-located population and vulnerability asset for the core AOI was found. No authoritative ward ranking is eligible. |
| Simulation | `planning.py` contains eight intervention definitions and scenario calculations, including literature labels and uncertainty ranges. Numerical coefficients are not locally calibrated; existing baseline depends on SUHII. Not eligible for observed-LST cooling claims without parameter review. |
| Optimization | Existing OR-Tools CP-SAT supports surface capacity, water, protection and cooling constraints without finance. Verified parcel suitability/capacities and water inputs are missing. Preserve solver; do not populate inputs with defaults. |
| Assistant/reports | Provider orchestration and report exports exist but routes require model/zone state. A deterministic observed-analysis export can operate without a model; generative assistant integration is later work. |
| Frontend | Normal-mode evidence and demo analytical pages exist. Every normal route falls back to the same evidence page, or enters model-dependent endpoints when a raster becomes ready. Maps are schematic previews. This is the central integration gap. |
| Ingestion failure | Logged `ConnectError` / `getaddrinfo failed` is upstream DNS/connectivity failure. Logs omit the hostname, so exact provider cannot be inferred. Cached analysis should remain usable offline; no synthetic fallback or credential reset is justified. |

Execution order:

1. Unify cache resolution and current evidence eligibility. Add regression coverage for missing raster, stale flags and configurable paths.
2. Expose read-only native-raster analysis: AOI coverage, temperatures, observed threshold hotspots, co-located index associations, cache-backed period selection, native point inspection. Never call ML/state or a remote provider.
3. Connect normal navigation to observed analysis with a geographic thermal map and secondary provenance. Keep unsupported capabilities explicit. Export the actual analysis and methodology.
4. Verify API against existing Ahmedabad rasters, focused backend tests, frontend tests/build and browser interactions. Record evidence and remaining blockers.
5. Subsequent stages: calibrated scenario parameter review; verified spatial suitability and water data; real risk inputs; model validation and SHAP; grounded provider/report integration. These are not unlocked merely by having an LST raster.

Scientific scope: core experiment AOI only, historical surface temperature, native thermal sampling approximately 100 m on a 30 m delivered grid. Hotspots use AOI median + 2°C with four-neighbour connected regions; not health thresholds, SUHII, causal attribution or predicted hotspots. Missing observations remain null.
