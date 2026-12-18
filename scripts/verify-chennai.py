"""Measure native QA coverage separately in every registered ward including empty ones."""

import hashlib
import sys
import json
from pathlib import Path

import rasterio
from rasterio.mask import raster_geometry_mask
from rasterio.warp import transform_geom

from app.services.boundaries import ROOT
from app.services.india_regions import _load_india_products_index
from app.services.landsat import _cache_dir


def measure(city="Chennai"):
    record = json.loads((ROOT / "municipal-sources.json").read_text())[city]
    key = _load_india_products_index()[city.lower()]
    path = _cache_dir() / f"{key}.tif"
    source = json.loads(path.with_suffix(".json").read_text(encoding="utf8"))[
        "municipal_source"
    ]
    raw = (ROOT / record["file"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError("Snapshot mismatch")
    rows = []
    with rasterio.open(path) as src:
        for feature in json.loads(raw)["features"]:
            poly = transform_geom("EPSG:4326", src.crs, feature["geometry"])

            outside, _, window = raster_geometry_mask(src, [poly], crop=True)
            data = src.read(
                src.descriptions.index("lst") + 1, masked=True, window=window
            )
            count = int((~outside).sum())
            valid = int(data[~outside].count())
            rows.append(
                dict(
                    ward=feature["properties"][record["field"]],
                    cells=count,
                    valid=valid,
                    valid_pct=round(100 * valid / count, 2) if count else None,
                )
            )
    return dict(
        product=key,
        source=source,
        wards=sorted(
            rows,
            key=lambda r: (
                int(r["ward"])
                if str(r["ward"]).isdigit() and city != "Patna"
                else str(r["ward"])
            ),
        ),
    )


if __name__ == "__main__":
    city = sys.argv[1] if len(sys.argv) > 1 else "Chennai"
    result = measure(city)
    Path(f"docs/evidence/{city.lower()}-coverage.json").write_text(
        json.dumps(result, indent=2)
    )
    print(sum(r["valid"] > 0 for r in result["wards"]), "wards with observations")
