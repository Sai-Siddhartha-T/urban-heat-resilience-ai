"""Reference polygons only. No municipal approvals or full-ward extrapolations."""
import hashlib
import json
from functools import lru_cache

import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.warp import transform_geom
from shapely.geometry import mapping, shape

from app.services.boundaries import ROOT
from app.services.observations import _select, _read
from app.services.landsat import _cache_dir


@lru_cache(maxsize=3)
def reference(city):
    prefix = city.lower()
    wards = (ROOT / f"{prefix}-wards.geojson").read_bytes()
    area = (ROOT / (prefix + ("-municipal-candidate.geojson" if city == "Ahmedabad" else "-area.geojson"))).read_bytes()
    outline = json.loads(area)
    polygons = json.loads(wards)["features"]
    return polygons, outline, [hashlib.sha256(blob).hexdigest() for blob in (wards, area)]


def roster(city):
    return json.loads((ROOT/"official-rosters.json").read_text(encoding="utf8"))[city]


def intersect(city, product=None):
    _, key, (payload, _, _) = _select(city, product)
    aoi = shape(payload["aoi"])
    features, outline, hashes = reference(city)
    rows = []
    with rasterio.open(_cache_dir()/f"{key}.tif") as src:
        grid = _read(src, payload)[0]["lst"]
        for f in features:
            geom = shape(f["geometry"])
            if not geom.is_valid or not geom.intersects(aoi):
                continue
            part = geom.intersection(aoi)
            if part.area <= 0:
                continue
            mask = geometry_mask([transform_geom("EPSG:4326", src.crs, mapping(part))], src.shape, src.transform, invert=True)
            valid = grid[mask & np.isfinite(grid)]
            if not valid.size:
                continue
            p = f["properties"]
            name = p.get("Name") or p.get("name") or f"{p.get('Ward_No')} {p.get('Ward_Name')}"
            rows.append(dict(name=name, pixels=int(valid.size), mean=round(float(valid.mean()),2),
                             geometry=mapping(part.simplify(.00004))))
    return dict(city=city, product=key, count=len(features), rows=sorted(rows,key=lambda r:r["name"]),
                roster=roster(city), approved=False, scope="Reference intersections only. Ward versions are unverified. No full-ward or municipal estimates.",
                source=f"https://github.com/datameet/Municipal_Spatial_Data/tree/master/{city}",
                hashes=hashes, outline=outline)
