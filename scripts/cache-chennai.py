"""Download a QA-filtered Landsat composite and mask locally to GCC ward geometry."""
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

import ee
import httpx
from google.oauth2.credentials import Credentials
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

from app.services.boundaries import ROOT, validate_boundary
from app.services.india_regions import INDIA_REGIONS, _save_india_product
from app.settings import env

URL = "https://gisgcc.chennaicorporation.gov.in/server/rest/services/GCCDepts/GCC_COLLABORATION_LAYER/MapServer/6/query?where=1%3D1&outFields=*&outSR=4326&f=geojson"


def gcc_boundary(raw):
    features = json.loads(raw)["features"]
    if sorted(f["properties"]["pro_ward_n"] for f in features) != list(range(1, 201)):
        raise ValueError("Incomplete or duplicate GCC ward roster")
    wards = [shape(f["geometry"]) for f in features]
    for ward in wards:
        validate_boundary(mapping(ward))
    geometry = mapping(unary_union(wards))
    details = validate_boundary(geometry)
    return dict(geometry=geometry, bounds=details["bounds"],
                source=dict(url=URL, sha256=hashlib.sha256(raw).hexdigest(),
                            wards=200, area_km2=details["area_km2"],
                            authority="Greater Chennai Corporation GIS"))


if __name__ == "__main__":
    raw = httpx.get(URL, timeout=90).raise_for_status().content
    boundary = gcc_boundary(raw)
    print(boundary["source"], flush=True)
    token = subprocess.check_output([shutil.which("gcloud"), "auth", "print-access-token"], text=True).strip()
    ee.Initialize(Credentials(token), project=env("EARTH_ENGINE_PROJECT"))
    acquire = runpy.run_path(str(Path(__file__).with_name("cache-regions.py")))["acquire"]
    region = next(r for r in INDIA_REGIONS if r["city"] == "Chennai")
    city, key = acquire(region, boundary)
    (ROOT / "chennai-wards.geojson").write_bytes(raw)
    _save_india_product(city, key)
    print(key, flush=True)
