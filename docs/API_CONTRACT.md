# Heatwise evidence API, version 1

These additive endpoints support normal operation without synthetic zones or a trained model. Existing analytical routes remain available separately. The source of truth is `backend/app/schemas/evidence.py`.

## Routes

* `GET /api/workspace?city=Ahmedabad`: a normal-mode workspace; never triggers training, demo creation or external retrieval.
* `GET /api/data/assets?city=Ahmedabad&category=weather`: summary list, latest first. `category` is optional. Demo and unscoped legacy records are excluded.
* `GET /api/data/assets/{id}?city=Ahmedabad`: one summary plus `payload`; SUHII values in legacy payloads are suppressed and disclosed in `disabled_content`. Another city's ID returns 404. A city is required.
* `GET /api/data/assets/{id}/rasters/{lst|ndvi|ndbi|suhii}?city=Ahmedabad`: download an available native-grid Landsat GeoTIFF band; `suhii` returns 409 until its reference geometry and methodology are approved.
* `GET /api/data/layers?city=Ahmedabad`: `{city,layers}`; every supported layer is listed, including unavailable layers.
* Existing `POST /api/data/ingest`: retrieves and persists evidence, then invalidates the client's workspace/assets/layers queries. Normal evidence never activates a model automatically.

For Landsat, POST `/api/data/ingest` with `source:"earth_engine"`, `satellite_product:"landsat"`, a GeoJSON `boundary`, and `start_date`/`end_date` (up to five years). Optional `cloud_cover_max_pct` defaults to 30 and `st_qa_max_k` defaults to 2 K. Live SUHII is disabled; a supplied `rural_boundary` is rejected before retrieval or cache access. Legacy SUHII fields are suppressed from asset details and raw records, not promoted as a map layer, and its GeoTIFF route returns 409. The response and evidence asset record each selected scene's ID, platform, acquisition time, processing level, scene cloud metadata, valid coverage and processing status, plus masked raster and composite coverage metadata. Cache identity includes project, geometry, date range and quality parameters. `GET /api/data/layers` exposes observed LST/NDVI/NDBI; SUHII is listed as unavailable with the approval requirement.

Supported city values are exactly `Ahmedabad`, `Delhi`, and `Hyderabad`. Coordinates in GeoJSON are longitude, latitude in WGS84. `center` is latitude, longitude for Leaflet. Dates are source dates or ISO 8601 timestamps; source timestamps are never replaced by retrieval time.

## Workspace

```json
{
  "schema_version": "1",
  "city": "Ahmedabad",
  "center": [23.0225, 72.5714],
  "mode": "normal",
  "analysis": {"status":"unavailable","reason":"No verified surface-temperature observations are available.","synthetic":false,"dataset_id":null},
  "assets": [],
  "layers": [],
  "capabilities": {},
  "limitations": []
}
```

`analysis.available` means an observed LST asset has explicitly been marked analysis-ready. A retrieved Landsat asset is evidence-only until separately validated for analysis and does **not** imply a trained or validated ML model. Consult `capabilities.prediction` and `capabilities.explainability` separately. Capability values are `{status:'available'|'partial'|'unavailable',reason:string|null,asset_ids:string[]}`. A weather-only workspace is useful and returns HTTP 200.

## Evidence asset

Every summary has `id`, `city`, `category`, `source`, `mode` (`live` or `demo`), `analysis_ready`, `provenance`, `created_at`. The detail adds `payload`, the adapter's actual returned data. Canonical categories: `weather`, `air_quality`, `groundwater`, `satellite`, `population`, `land_cover`, `elevation`, `infrastructure`. Catalog discovery is evidence of catalog availability, not of measured population or processed surface heat.

Provenance fields:

```text
source: string
category: string
mode: live | demo
kind: observed | modelled | forecast | predicted | hypothetical
status: string (e.g. latest_available, historical, forecast, unavailable)
retrieved_at: ISO timestamp
observation_time: source timestamp/date | array of source timestamps/dates | null
city: string | null
coverage: string | null
resolution: string | null
units: record(variable -> unit)
processing: string | null
quality: string | null
freshness: current | latest_available | historical | stale | unknown
analysis_ready: boolean
limitations: string[]
```

Adapters should return explicit `source`, `synthetic:false`, source observation dates and units. They may include a `provenance` object with the fields above. Unknown metadata stays null/unknown. Adapters may return `layers` as described below. Future adapters should acquire data without independently persisting it; the route owns the acquisition transaction.

Existing weather payload is `{source,synthetic:false,latitude,longitude,resolution,data:<Open-Meteo response>}`. Its `data.current`, `data.current_units`, `data.hourly`, `data.hourly_units`, `data.daily`, and `data.daily_units` retain provider field names and timestamps. Current Open-Meteo weather is modelled; hourly/daily future values are forecasts. New station adapters should return `stations` with actual `id`, `name`, `latitude`, `longitude`, `measurements` (variable/value/unit/observation_time), `distance_m` when computed, and source/quality/limitations. Groundwater values require observation dates and `depth_below_ground_m`; no soil-moisture conversion.

## Map layers

Fixed IDs: `lst`, `predicted_lst`, `suhii`, `ndvi`, `building_density`, `land_cover`, `air_quality`, `weather`, `groundwater`, `heat_risk`, `population`, `interventions`. Additional evidence variables such as `ndwi`, `ndbi`, or `elevation` may be included.

```text
id, name, variable: string
status: available | unavailable
kind: observed | modelled | forecast | predicted | hypothetical
source, retrieved_at, resolution, unit, asset_id, reason: string | null
observation_time: string | string[] | null
geojson: GeoJSON FeatureCollection | null
raster: RasterGrid | null
limitations: string[]
```

An available layer must contain genuine georeferenced observations/estimates. Missing layers have null geometry and an actionable `reason`. `geojson.features[].properties.value` is the selected numeric value (null for missing); retain original station/zone properties for selection. Feature dates and units override layer-wide metadata when observations differ. Do not manufacture polygons for station coverage or empty maps.

`RasterGrid` is `{crs:string,transform:[a,b,c,d,e,f],shape:[height,width],values:(number|null)[][],bounds:[west,south,east,north]|null}`. Affine order follows Rasterio: `x=a*col+b*row+c`, `y=d*col+e*row+f`. Values and the affine refer to a georeferenced display grid derived from the cached native GeoTIFF. Bounds, when supplied, are WGS84. Pixel nulls are no-data, not zero. Native resolution and processing limitations must remain in metadata when a display grid is aggregated. Landsat LST is delivered on a 30 m grid but has 100 m native thermal sampling.

## Failure and demo behavior

Unavailability of one source does not turn the workspace into a 409 or create invented data. Invalid cities/requests return 422; unavailable asset IDs return 404. Source request failures return a useful upstream error and leave existing evidence intact. Source credentials configured, authentication successful, latest retrieval successful and last success time are distinct statuses.

Normal workspace/assets/layers always exclude demo evidence, even if a demo is activated elsewhere. Legacy analysis accepts explicit `mode=demo` for GET or `mode:'demo'` in request JSON; a development `HEATWISE_DEMO_MODE=1` flag remains supported for existing demo tests. Cache entries for normal and demo analysis are separate. No demographic values, heat values, metrics, SHAP, or intervention cooling are filled to satisfy these contracts.

## Verified observations and local tools

Use the project virtual environment from the repository root on Windows.

```powershell
.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8500
```

Normal mode requires a registered Landsat product and its matching local GeoTIFF. A new Docker image contains boundaries only. Back up both the database and raster cache before migrating observations.

- GET /api/observations?city=Ahmedabad returns the selected study area, observed statistics, previous composites, hotspot geometry and map previews.
- GET /api/observations/point accepts city, product, latitude and longitude for native pixel inspection.
- GET /api/observations/report accepts city and an optional product digest. It returns the selection, typed evidence and a Markdown report.
- POST /api/observations/ask accepts city, product digest, question and optional provider. The default local topic matcher uses the selected raster. Choosing nugen permits sending an unmatched question for topic classification. No remote numerical output enters the answer.

For a local MCP client, set its working directory to backend and use the absolute path to the virtual environment Python executable with arguments `-m app.observed_mcp`. The stdio server exposes observed_report(city, product). It reads local evidence directly and requires a trusted local client.

Coverage refers to the recorded study area. The historical composite cannot establish citywide risk, forecast performance, intervention effects or feasibility. See [the Ahmedabad example](evidence/ahmedabad-observed-report.md).

## Three-city core studies

Run from the repository root with an Earth Engine enabled project. Use the local signed-in Google Cloud CLI account only when explicitly selected. Omit the flag for Application Default Credentials.

```powershell
$env:PYTHONPATH="$PWD/backend"
.venv/Scripts/python.exe scripts/refresh-studies.py --gcloud
```

The command saves a fresh Open-Meteo forecast per city and reuses matching Landsat products and existing context rasters. Preserve backend/data/context alongside the database and Landsat cache. The three 0.10° study windows are not municipal boundaries.

WorldPop 2020 India age/sex counts are summed once per native population cell with valid overlapping LST. Exposure uses average cell LST at or above the native study median plus 2 °C. Site screening further requires at least 50% built cover in ESA WorldCover 2021. Equal-cost visits maximize estimated older residents across distinct blocks. The shortlist is a local review aid and authorizes no construction.

The separate seasonal random forest uses QA-masked Landsat L2SP seasonal medians of LST, NDVI and NDBI sampled at 90 m with two or more clear observations. Ahmedabad and Delhi use March–May with a 2 K ST_QA ceiling. Hyderabad uses January–May with a 3 K ceiling due to sparse observations. Avoid direct comparisons across these windows. Next-season training targets span 2022–2025 in western cells. The eastern 30% in 2026 provides one spatial and temporal validation split. Model selection on this split limits independent evidence. SHAP summarizes associations only.

## Reference geography and specialist routing

GET /api/observations/wards accepts city and the selected product digest. The response includes source links, SHA-256 digests in ward and outline order, reference geometry and clipped native-pixel statistics. No ward aggregates are additive. Overlapping features can include the same pixels. The Delhi outline includes areas beyond municipal jurisdiction. Ahmedabad uses a dissolved candidate boundary. Hyderabad has incomplete historical coverage. Never treat these as election or statutory boundaries.

The DataMeet source records are in backend/data/boundaries. Delhi and Ahmedabad are CC BY-SA 2.5 India. Hyderabad includes OpenStreetMap contributors under ODbL. Check the upstream records before redistribution.

The local MCP server now exposes observed_report, reference_wards and ask_study. The assistant uses a LangGraph routing node followed by a LangChain ward tool or a deterministic topic-specific answer. Only opt-in unmatched HTTP questions can reach Nugen. A provider cannot supply measurements. MCP queries use local routing.

## Persistent survey decisions and published directories

Migration 0003 adds survey_reviews without replacing existing assets. GET /api/reviews/latest requires city and product. POST /api/reviews takes city, product, slots, cooling and excluded block IDs. The planning graph re-reads the evidence and ranks blocks by estimated residents aged 65+ under equal visit costs. POST /api/reviews/{identifier} takes decision (approve, reject, modify), expected_revision, optional comment and a full replacement changes object for modify. Each successful change increments the revision. Final decisions are immutable. A stale revision returns 409. Reviews are shared across the workspace. Authentication is application-wide and does not distinguish reviewers. Do not treat these records as signed municipal authorizations.

MCP official_roster reads the published directory by city. survey_preview takes city, product, slots and cooling and never persists decisions. The ward API includes roster.title, url, sha256 and records. Ahmedabad numbers are directory positions. Delhi population is from the delimitation summary and is separate from WorldPop. Hyderabad's older roster predates the December 2025 gazette and subsequent reorganization. No roster is used to relabel legacy geometries.
