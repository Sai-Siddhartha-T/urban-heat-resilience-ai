# Heatwise Independent 36-City Geospatial Data Quality Audit

**Date:** December 21, 2026  
**Reproducible script:** [audit_36_cities_independent.py](file:///d:/Urban-Heat-Resilience-AI/scripts/audit_36_cities_independent.py)  
**Per-city evidence CSV:** [city-data-coverage.csv](file:///d:/Urban-Heat-Resilience-AI/docs/validation/city-data-coverage.csv)

---

## 1. Aggregate Findings (Verified on Disk)

| Metric | Count (of 36 cities) |
| --- | ---: |
| Total supported cities | **36** |
| Cached Landsat 8/9 GeoTIFFs readable via `rasterio` | **36 / 36** |
| SHA-256 verified municipal ward boundaries (`municipal-sources.json`) | **20 / 36** |
| WorldPop 2020 demographic risk grid files (`backend/data/risk/*.json`) | **36 / 36** |
| OpenStreetMap critical-facility files (`backend/data/risk/*.osm.json`) | **25 / 36** |
| ESA WorldCover 2021 land-cover GeoTIFFs (`backend/data/context/*-cover.tif`) | **3 / 36** (`Ahmedabad`, `Delhi`, `Hyderabad`) |

## 2. Readiness Classification

| Status | Count | Basis |
| --- | ---: | --- |
| **Ready for analysis** | **20** | Valid Landsat GeoTIFF + SHA-256 verified municipal ward reference + WorldPop 2020 risk grid |
| **Boundary unverified** | **16** | Valid Landsat GeoTIFF + WorldPop 2020 risk grid, but no SHA-256 verified ward file in `municipal-sources.json` |
| **Partially available** | **0** | — |
| **Insufficient data** | **0** | — |

## 3. Limitations & Notes
- Per-city CRS, band count, LST valid-pixel percentage, ward count, and readiness status are recorded in [city-data-coverage.csv](file:///d:/Urban-Heat-Resilience-AI/docs/validation/city-data-coverage.csv).
- Sentinel-2 imagery is never used as direct thermal LST.
- Current legal status of all 20 registered municipal ward snapshots remains unconfirmed (`legal_status: "unconfirmed"`).
- OSM critical-facility coverage is absent for 11 cities; ESA WorldCover 2021 GeoTIFFs exist only for the 3 deep-mode cities (`Ahmedabad`, `Delhi`, `Hyderabad`).
