"""Real OpenStreetMap Overpass 3D city block fetcher (/api/india/city/osm-block)."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException

from app.services.india_regions import INDIA_REGIONS

router = APIRouter(prefix="/api/india/city/osm-block", tags=["india"])

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "osm_blocks"
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
_REGION_BY_CITY = {r["city"]: r for r in INDIA_REGIONS}


def _to_local_m(lat: float, lon: float, clat: float, clon: float) -> list[float]:
    x = (lon - clon) * 111320.0 * math.cos(math.radians(clat))
    z = -(lat - clat) * 110540.0
    return [round(x, 2), round(z, 2)]


def _parse_height(tags: dict[str, Any]) -> float:
    h = tags.get("height")
    if isinstance(h, str):
        num = "".join(ch for ch in h if ch.isdigit() or ch == ".")
        if num:
            try:
                return max(4.0, min(180.0, float(num)))
            except ValueError:
                pass
    lvl = tags.get("building:levels")
    if isinstance(lvl, str):
        try:
            return max(4.0, min(180.0, float(lvl) * 3.4))
        except ValueError:
            pass
    return 12.0


def _fetch_overpass(clat: float, clon: float, radius_m: int = 320) -> dict[str, Any]:
    s = clat - radius_m / 110540.0
    n = clat + radius_m / 110540.0
    d_lon = radius_m / (111320.0 * max(math.cos(math.radians(clat)), 0.1))
    w = clon - d_lon
    e = clon + d_lon
    bbox = f"{s:.5f},{w:.5f},{n:.5f},{e:.5f}"
    query = f"""[out:json][timeout:18];
(
  way["building"]({bbox});
  way["highway"~"primary|secondary|tertiary|residential"]({bbox});
  way["leisure"="park"]({bbox});
  node["natural"="tree"]({bbox});
);
out geom;"""
    last_err: Exception | None = None
    for url in OVERPASS_URLS:
        try:
            resp = httpx.post(url, data={"data": query}, timeout=20.0)
            if resp.status_code == 200:
                return resp.json()
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Overpass API unavailable: {last_err or 'no mirror responded'}")


@router.get("")
def get_osm_block(city: str, lat: float | None = None, lon: float | None = None):
    region = _REGION_BY_CITY.get(city)
    if not region:
        raise HTTPException(status_code=404, detail=f"Unknown city: {city}")

    clat = float(lat) if lat is not None else float(region["lat"])
    clon = float(lon) if lon is not None else float(region["lon"])
    is_hotspot = lat is not None and lon is not None

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    slug = city.lower().replace(" ", "-")
    suffix = f"-{clat:.3f}-{clon:.3f}" if is_hotspot else ""
    cache_file = CACHE_DIR / f"{slug}{suffix}.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    try:
        raw = _fetch_overpass(clat, clon)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    buildings: list[dict[str, Any]] = []
    streets: list[list[list[float]]] = []
    parks: list[list[list[float]]] = []
    trees: list[list[float]] = []

    for el in raw.get("elements", []):
        tags = el.get("tags") or {}
        if el.get("type") == "node" and tags.get("natural") == "tree":
            trees.append(_to_local_m(el["lat"], el["lon"], clat, clon))
            continue
        geom = el.get("geometry")
        if not geom or len(geom) < 2:
            continue
        pts = [_to_local_m(p["lat"], p["lon"], clat, clon) for p in geom]
        if "building" in tags and len(pts) >= 4:
            buildings.append({"pts": pts, "h": _parse_height(tags)})
        elif "highway" in tags:
            streets.append(pts)
        elif tags.get("leisure") == "park" and len(pts) >= 4:
            parks.append(pts)

    payload = {
        "city": city,
        "source": "OpenStreetMap Overpass API",
        "center": {"lat": clat, "lon": clon},
        "buildings": buildings[:450],
        "streets": streets[:180],
        "parks": parks[:60],
        "trees": trees[:250],
    }
    cache_file.write_text(json.dumps(payload), encoding="utf-8")
    return payload
