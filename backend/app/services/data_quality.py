"""Central 36-city data-quality, provenance & freshness service."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.services.boundaries import ROOT as BOUNDARIES_ROOT
from app.services.india_regions import INDIA_REGIONS

OSM_BLOCKS_DIR = Path(__file__).resolve().parents[2] / "data" / "osm_blocks"
CITY_BLOCKS_DIR = Path(__file__).resolve().parents[2] / "data" / "city_blocks"


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def get_city_data_quality(city: str) -> dict[str, Any]:
    """Return honest data-quality, boundary provenance & asset coverage status for one city."""
    municipal = _load_json(BOUNDARIES_ROOT / "municipal-sources.json")
    outlines = _load_json(BOUNDARIES_ROOT / "outline-sources.json")
    slug = city.lower().replace(" ", "-")

    if city in municipal:
        boundary_status = "municipal_wards"
        boundary_source = municipal[city].get("authority")
        ward_count = municipal[city].get("wards")
    elif city in outlines:
        boundary_status = "municipal_outline"
        boundary_source = outlines[city].get("name")
        ward_count = None
    else:
        boundary_status = "study_window_only"
        boundary_source = None
        ward_count = None

    twin_path = OSM_BLOCKS_DIR / f"{slug}.json"
    city_block_json = CITY_BLOCKS_DIR / f"{city}.json"
    has_twin = twin_path.exists()
    twin_buildings = 0
    if has_twin:
        twin_buildings = len(_load_json(twin_path).get("buildings") or [])

    return {
        "city": city,
        "boundary_status": boundary_status,
        "boundary_source": boundary_source,
        "ward_count": ward_count,
        "digital_twin_cached": has_twin,
        "digital_twin_buildings": twin_buildings,
        "city_block_asset": city_block_json.exists(),
    }


def get_all_cities_data_quality() -> dict[str, Any]:
    """Aggregate data-quality inventory across all 36 supported cities."""
    rows = [get_city_data_quality(r["city"]) for r in INDIA_REGIONS]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_cities": len(rows),
        "municipal_wards_count": sum(1 for r in rows if r["boundary_status"] == "municipal_wards"),
        "municipal_outline_count": sum(1 for r in rows if r["boundary_status"] == "municipal_outline"),
        "study_window_only_count": sum(1 for r in rows if r["boundary_status"] == "study_window_only"),
        "digital_twin_cached_count": sum(1 for r in rows if r["digital_twin_cached"]),
        "city_block_asset_count": sum(1 for r in rows if r["city_block_asset"]),
        "cities": rows,
    }
