"""Independent 36-city geospatial data quality audit (reads actual files on disk)."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import rasterio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app.services.india_regions import INDIA_REGIONS  # noqa: E402

LANDSAT = REPO / "backend" / "data" / "landsat"
BOUND = REPO / "backend" / "data" / "boundaries"
RISK = REPO / "backend" / "data" / "risk"
CTX = REPO / "backend" / "data" / "context"


def main() -> None:
    idx_path = LANDSAT / "india_city_products.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8")) if idx_path.is_file() else {}
    mun_path = BOUND / "municipal-sources.json"
    mun = json.loads(mun_path.read_text(encoding="utf-8")) if mun_path.is_file() else {}

    rows = []
    for r in INDIA_REGIONS:
        city = r["city"]
        cid = r["id"]
        pid = idx.get(city.lower(), "")
        tif = LANDSAT / f"{pid}.tif" if pid else None
        has_tif = bool(tif and tif.is_file())
        crs, bands, valid_pct = "", 0, ""
        if has_tif:
            try:
                with rasterio.open(tif) as src:
                    crs = str(src.crs)
                    bands = src.count
                    arr = src.read(1).astype(np.float64)
                    valid_pct = round(100.0 * float(np.isfinite(arr).sum() / arr.size), 2) if arr.size else 0.0
            except Exception:
                crs = "corrupt"
        b = mun.get(city)
        b_avail = b is not None
        b_ver = False
        b_wards = ""
        if b:
            b_wards = b.get("wards", "")
            fp = BOUND / b["file"]
            if fp.is_file():
                b_ver = hashlib.sha256(fp.read_bytes()).hexdigest() == b["sha256"]
        pop_ok = (RISK / f"{cid}.json").is_file()
        osm_ok = (RISK / f"{cid}.osm.json").is_file()
        deep = r.get("deep_city")
        cover_ok = bool(deep and (CTX / f"{deep}-cover.tif").is_file())
        if has_tif and crs != "corrupt" and b_ver and pop_ok:
            status = "Ready for analysis"
        elif has_tif and crs != "corrupt" and not b_ver:
            status = "Boundary unverified"
        elif has_tif or b_ver or pop_ok:
            status = "Partially available"
        else:
            status = "Insufficient data"
        rows.append([
            city, r["state"], cid, pid[:12] if pid else "", has_tif, crs, bands, valid_pct,
            b_avail, b_ver, b_wards, pop_ok, osm_ok, cover_ok, status,
        ])

    out = REPO / "docs" / "validation" / "city-data-coverage.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "city", "state", "id", "product_id_prefix", "has_landsat_tif", "crs", "bands",
            "lst_valid_pct", "boundary_registered", "boundary_sha256_verified", "wards",
            "has_worldpop_risk", "has_osm_sites", "has_worldcover_tif", "readiness_status",
        ])
        w.writerows(rows)

    print("TOTAL CITIES:", len(rows))
    print("STATUS COUNTS:", dict(Counter(row[-1] for row in rows)))
    print("LANDSAT TIFS:", sum(1 for row in rows if row[4]))
    print("VERIFIED BOUNDARIES:", sum(1 for row in rows if row[9]))
    print("WORLDPOP RISK:", sum(1 for row in rows if row[11]))
    print("OSM SITES:", sum(1 for row in rows if row[12]))
    print("WORLDCOVER TIFS:", sum(1 for row in rows if row[13]))


if __name__ == "__main__":
    main()
