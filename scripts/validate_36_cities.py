"""Generate docs/validation/36-city-data-quality.md from live Heatwise APIs."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, "backend")
from app.services.data_quality import get_all_cities_data_quality

OUT = Path("docs/validation/36-city-data-quality.md")
OUT.parent.mkdir(parents=True, exist_ok=True)

dq = get_all_cities_data_quality()
lines = [
    "# 36-City Data Quality Validation Report",
    "",
    f"Generated: `{datetime.now(timezone.utc).isoformat()}`",
    "",
    f"- **Total Cities**: {dq['total_cities']}",
    f"- **Municipal Wards Verified in Registry**: {dq['municipal_wards_count']}",
    f"- **Municipal Outline Only**: {dq['municipal_outline_count']}",
    f"- **Study Window Only**: {dq['study_window_only_count']}",
    f"- **Real 3D Digital Twin Cached (Open Buildings v3)**: {dq['digital_twin_cached_count']}",
    f"- **City Block Assets (`backend/data/city_blocks/`)**: {dq['city_block_asset_count']}",
    "",
    "| City | Boundary Status | Wards | Landsat | Valid % | Scenes | Latest Acq | Digital Twin | City Block |",
    "|---|---|---:|---|---:|---:|---|---:|---|",
]

landsat_ok = 0
for row in dq["cities"]:
    city = row["city"]
    ls_avail = "FAIL"
    cov = "-"
    scenes = "-"
    latest = "-"
    try:
        r = httpx.get("http://127.0.0.1:8000/api/india/city/observations", params={"city": city}, timeout=20.0)
        if r.status_code == 200:
            ls = r.json().get("landsat") or {}
            if ls.get("available"):
                ls_avail = "OK"
                landsat_ok += 1
                cov = f"{ls.get('coverage_pct', 0):.1f}%"
                scenes = str(ls.get("scene_count", "-"))
                latest = (ls.get("latest_valid_acquisition") or "-")[:10]
    except Exception:
        ls_avail = "ERR"
    lines.append(
        f"| {city} | `{row['boundary_status']}` | {row['ward_count'] or '-'} | {ls_avail} | {cov} | {scenes} | {latest} | {row['digital_twin_buildings'] or '-'} | {'OK' if row['city_block_asset'] else '-'} |"
    )

lines.insert(8, f"- **Live Landsat Available (`200 OK`)**: {landsat_ok}/{dq['total_cities']}")
OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"WROTE {OUT} (Landsat OK: {landsat_ok}/{dq['total_cities']})")
