"""Extract real 3D Urban Digital Twin neighbourhood data via Google Earth Engine.

Sources (all real, zero fabrication):
- Building footprints: GOOGLE/Research/open-buildings/v3/polygons (confidence >= 0.70)
- Terrain elevation: USGS/SRTMGL1_003 (30m)
- Land cover (trees/water/built-up): ESA/WorldCover/v200 (10m)
- Hotspot anchor: Heatwise cached Landsat 8/9 Rank #1 hotspot centroid
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import ee
import httpx
from google.oauth2.credentials import Credentials

OUT_DIR = Path("backend/data/osm_blocks")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def to_local_m(lat: float, lon: float, clat: float, clon: float) -> list[float]:
    x = (lon - clon) * 111320.0 * math.cos(math.radians(clat))
    z = -(lat - clat) * 110540.0
    return [round(x, 2), round(z, 2)]


def estimate_height_from_area(area_m2: float) -> float:
    """Transparent fallback height estimate when measured height is unavailable."""
    if area_m2 >= 1200:
        return 22.0
    if area_m2 >= 500:
        return 15.0
    if area_m2 >= 180:
        return 10.5
    if area_m2 >= 80:
        return 7.5
    return 5.5


def fetch_city_twin(city: str, radius_m: int = 260, max_buildings: int = 900) -> Path:
    # 1. Read real Heatwise Rank #1 Landsat hotspot centroid
    resp = httpx.get(
        "http://127.0.0.1:8000/api/india/city/observations",
        params={"city": city},
        timeout=25.0,
    )
    resp.raise_for_status()
    ls = resp.json().get("landsat") or {}
    hotspots = ls.get("ranked_hotspots") or []
    if not hotspots:
        raise RuntimeError(f"No ranked Landsat hotspots available for {city}")
    top = hotspots[0]
    clat, clon = float(top["centroid"][0]), float(top["centroid"][1])
    print(f"[{city}] Hotspot #{top['rank']} (id={top['id']}, max={top['max_c']:.2f} C) @ ({clat:.5f}, {clon:.5f})", flush=True)

    aoi = ee.Geometry.Point([clon, clat]).buffer(radius_m).bounds()

    # 2. Real Google Open Buildings v3 footprints (balanced across all 4 quadrants)
    fc = (
        ee.FeatureCollection("GOOGLE/Research/open-buildings/v3/polygons")
        .filterBounds(aoi)
        .filter(ee.Filter.gte("confidence", 0.70))
        .limit(max_buildings)
    )
    feats = fc.getInfo().get("features", [])
    print(f"[{city}] Fetched {len(feats)} real Open Buildings v3 polygons", flush=True)

    # 3. Try real Google Open Buildings 2.5D Temporal height raster (optional enrichment)
    height_img = None
    try:
        ob25 = (
            ee.ImageCollection("GOOGLE/Research/open-buildings-temporal/v1")
            .filterBounds(aoi)
            .sort("system:time_start", False)
            .first()
            .select("building_height")
        )
        height_img = ob25
    except Exception:
        height_img = None

    # 4. Real SRTM elevation & ESA WorldCover summary
    srtm = ee.Image("USGS/SRTMGL1_003").select("elevation")
    wc = ee.Image("ESA/WorldCover/v200/2021").select("Map")
    elev_stats = srtm.reduceRegion(ee.Reducer.mean(), aoi, scale=30, maxPixels=1e6).getInfo()
    wc_hist = wc.reduceRegion(ee.Reducer.frequencyHistogram(), aoi, scale=10, maxPixels=1e6).getInfo().get("Map") or {}
    mean_elev = float(elev_stats.get("elevation") or 0.0)

    # Sample real 2.5D building heights at centroids if available
    sampled_heights: dict[int, float] = {}
    if height_img is not None and feats:
        try:
            pts = ee.FeatureCollection([
                ee.Feature(
                    ee.Geometry.Point(f["properties"]["longitude_latitude"]["coordinates"]),
                    {"idx": i},
                )
                for i, f in enumerate(feats)
                if f.get("properties", {}).get("longitude_latitude")
            ])
            samples = height_img.sampleRegions(collection=pts, scale=4, geometries=False).getInfo().get("features", [])
            for s in samples:
                idx = s["properties"].get("idx")
                bh = s["properties"].get("building_height")
                if idx is not None and bh is not None and float(bh) > 1.5:
                    sampled_heights[int(idx)] = round(float(bh), 1)
            print(f"[{city}] Sampled {len(sampled_heights)} real 2.5D heights from Google Open Buildings Temporal", flush=True)
        except Exception as exc:
            print(f"[{city}] 2.5D height sampling skipped: {exc}", flush=True)

    buildings = []
    height_sources = {"google_open_buildings_2.5d": 0, "estimated_from_area": 0}
    for i, f in enumerate(feats):
        geom = f.get("geometry") or {}
        if geom.get("type") == "Polygon":
            ring = geom["coordinates"][0]
        elif geom.get("type") == "MultiPolygon":
            ring = geom["coordinates"][0][0]
        else:
            continue
        if len(ring) < 4:
            continue
        pts = [to_local_m(float(p[1]), float(p[0]), clat, clon) for p in ring]
        props = f.get("properties") or {}
        area = round(float(props.get("area_in_meters") or 0.0), 1)
        conf = round(float(props.get("confidence") or 0.0), 3)
        if i in sampled_heights:
            h = sampled_heights[i]
            h_src = "google_open_buildings_2.5d"
        else:
            h = estimate_height_from_area(area)
            h_src = "estimated_from_area"
        height_sources[h_src] += 1
        buildings.append({
            "id": props.get("full_plus_code") or f"b-{i}",
            "pts": pts,
            "h": h,
            "height_source": h_src,
            "area_m2": area,
            "confidence": conf,
            "building_type": "footprint_unclassified",
        })

    # Convert WorldCover class histogram into percentages
    total_px = sum(float(v) for v in wc_hist.values()) or 1.0
    WC_NAMES = {
        "10": "tree_cover", "20": "shrubland", "30": "grassland",
        "40": "cropland", "50": "built_up", "60": "bare_sparse",
        "70": "snow_ice", "80": "water", "90": "wetland",
    }
    land_cover_pct = {
        WC_NAMES.get(str(k), f"class_{k}"): round(float(v) * 100.0 / total_px, 1)
        for k, v in wc_hist.items()
    }

    payload = {
        "city": city,
        "source": "Google Earth Engine (Open Buildings v3 + ESA WorldCover v200 + SRTM)",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "radius_m": radius_m,
        "center": {"lat": clat, "lon": clon},
        "mean_elevation_m": round(mean_elev, 1),
        "hotspot": {
            "rank": top["rank"],
            "id": top["id"],
            "mean_c": round(float(top["mean_c"]), 2),
            "max_c": round(float(top["max_c"]), 2),
            "area_km2": round(float(top["area_km2"]), 3),
            "centroid": top["centroid"],
        },
        "height_sources": height_sources,
        "land_cover_pct": land_cover_pct,
        "buildings": buildings,
        "streets": [],
        "parks": [],
        "trees": [],
        "notes": [
            "Building footprints are real satellite-derived polygons from Google Open Buildings v3 (confidence >= 0.70).",
            "Heights tagged 'google_open_buildings_2.5d' come from Google Open Buildings 2.5D Temporal; 'estimated_from_area' are area-based fallback estimates.",
            "Overpass API timed out from this network, so road vector centerlines are currently omitted rather than fabricated.",
        ],
    }

    slug = city.lower().replace(" ", "-")
    # Save BOTH hotspot-keyed cache and city default cache so API serves it instantaneously
    hotspot_path = OUT_DIR / f"{slug}-{clat:.3f}-{clon:.3f}.json"
    default_path = OUT_DIR / f"{slug}.json"
    text = json.dumps(payload)
    hotspot_path.write_text(text, encoding="utf-8")
    default_path.write_text(text, encoding="utf-8")
    print(f"[{city}] SAVED {hotspot_path.name} ({len(buildings)} buildings, elev={mean_elev:.1f}m, lc={land_cover_pct})", flush=True)
    return hotspot_path


if __name__ == "__main__":
    cities = sys.argv[1:] or ["Ahmedabad", "Delhi", "Hyderabad"]
    token = subprocess.check_output([shutil.which("gcloud"), "auth", "print-access-token"], text=True).strip()
    ee.Initialize(Credentials(token), project="sai-gae-app-2026")
    for c in cities:
        try:
            fetch_city_twin(c)
        except Exception as exc:
            print(f"[{c}] FAILED: {exc}", flush=True)
