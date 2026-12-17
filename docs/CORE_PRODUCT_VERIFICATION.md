# Observed-heat vertical slice — 12 November 2026

This completes the first observed-analysis slice, not all nine product phases. See `CORE_PRODUCT_AUDIT.md` for the implementation inventory and remaining execution plan.

## Working with acquired Ahmedabad data

- Shared cache resolver defaults to `backend/data/landsat`, supports `LANDSAT_CACHE_DIR` and `HEATWISE_DATA_DIR`, and is used by ingestion, verification, downloads and analysis.
- Asset summary, detail, workspace and status use current raster verification. Cached previews with missing/unusable source rasters are not promoted. No DB flags or acquired assets were rewritten.
- Normal UI no longer requests the legacy model-dependent overview/heat-map APIs when only observations are ready. Provider-status discovery is deferred until needed rather than required for normal overview startup.
- `GET /api/observations?city=Ahmedabad[&product=<cache-key>]` computes native-grid LST statistics, valid AOI pixel coverage, histogram, median+2°C connected hotspots, geodesic patch areas and co-located NDVI/NDBI associations. GeoJSON hotspots, geographic previews, provenance and explicit capability blockers are returned.
- Temporal cache discovery requires a city-scoped verified anchor, matching AOI geometry, L2SP metadata, filename/cache identity and valid raster observations. Polygon ring ordering does not affect the AOI match. Six existing composites are selectable; no new satellite acquisitions were made.
- `GET /api/observations/point?city=Ahmedabad&product=<key>&latitude=...&longitude=...` returns native LST/NDVI/NDBI/observation count. Masked values remain null. Outside-AOI requests fail explicitly.
- Geographic map supports pan/zoom, LST/NDVI/NDBI selection, hotspot toggling and point inspection without requiring external basemap requests. Statistics and hotspot polygons use the native raster; the labelled preview uses the existing averaged display raster.
- Provenance is secondary and expandable. JSON export contains analysis, spatial geometries, display grids, sources and methods. It is an observed-analysis export, not a completed mitigation action plan.
- Navigation exposes specific unavailable states for prediction, SHAP, risk, scenarios, optimization and generative assistant. Existing demo functionality is preserved separately.
- Upstream connection errors identify the hostname without query strings/tokens and explain that cached observations remain available. This improves diagnosis; it does not fix external DNS or claim acquisition succeeded.

## Real-data results

Registered composite: 2025-01-01 through 2026-11-10; latest valid scene date 2026-10-13. Recorded core experiment AOI only.

| Measure | Result |
|---|---:|
| Valid native-grid pixels inside AOI | 125,545 |
| Valid AOI pixel coverage | 99.4621% |
| Mean composite LST | 44.5729°C |
| Median composite LST | 44.4883°C |
| Range | 25.0261–55.5883°C |
| Hotspot threshold | 46.4883°C |
| Four-neighbour hotspot patches | 187 |
| Total hotspot patch area | 22.9174 km² |
| NDVI/LST Pearson r | -0.0817 |
| NDBI/LST Pearson r | 0.6717 |

These are descriptive raster results, not independent sample significance, causal effects, air temperatures, citywide statistics or health-risk classes. Monthly and seasonal products overlap; persistence is not inferred by counting them as independent repeat observations.

## Verification

- Focused backend suite: 29 tests pass, covering observation statistics/NoData, region connectivity, point sampling, city isolation, path rejection, stale eligibility, cache paths, geometry equivalence, ingestion errors, existing evidence API, Landsat processing, temporal processing and boundary safeguards.
- Frontend: 93 tests pass across 12 files. Production TypeScript/Vite build passes. Vite still reports its existing large-chunk warning; backend test configuration/dependency deprecation warnings remain.
- Browser verified against the updated Uvicorn app on temporary local port 8501: actual dashboard load; April mean 45.84°C; period switching; NDVI layer; hotspot toggle; zoom; native point LST 47.03°C with associated indices/count; Optimization blocker; Hyderabad missing-observations state; JSON report download parsed successfully with six periods and 187 hotspots.
- Browser caught and prompted fixes for scene-object/date-string mismatch and mobile horizontal overflow. Final 390px viewport has no horizontal page overflow. Screenshots: `evidence/core-product/mobile.jpg`, `evidence/core-product/thermal-map.jpg`.
- Playwright CLI retrieval was unavailable due sandbox DNS. Browser verification used the available in-app browser instead. Local test server required execution outside the socket-restricted sandbox. The user's existing port-8500 process was not stopped.

## Remaining product blockers

No validated model/uncertainty or model-backed SHAP exists for the real AOI. Population/vulnerability and verified suitability/water/protection data remain missing. Existing simulator coefficients require scientific review before applying them to observed LST. Consequently this change does not enable numerical cooling scenarios, feasible optimization, complete risk classification or a city action plan. Generative assistant grounding and richer report formats are subsequent integrations. SUHII and authoritative ward/citywide rankings remain disabled.

Restart the existing Uvicorn process to load backend changes, then reload the app to use the rebuilt frontend. No new ingestion is required for the cached Ahmedabad workflow.
