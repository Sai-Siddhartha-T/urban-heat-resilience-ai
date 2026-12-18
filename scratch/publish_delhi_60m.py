"""Publish Delhi's 235 approved MCD wards with real Landsat coverage at 60m scale (under EE 50MB limit)."""
import hashlib
import json
import runpy
import shutil
import ssl
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, "backend")

import ee
from google.oauth2.credentials import Credentials
from shapely import make_valid
from shapely.geometry import Point, mapping, shape
from shapely.ops import unary_union

from app.services.boundaries import ROOT, validate_boundary
from app.services.india_regions import INDIA_REGIONS, _save_india_product
from app.settings import env

PROD_URL = "https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3/query"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def repair_geom(geom):
    if geom.is_valid:
        return geom
    repaired = make_valid(geom)
    if repaired.geom_type in ("Polygon", "MultiPolygon"):
        return repaired
    polys = [g for g in getattr(repaired, "geoms", []) if g.geom_type in ("Polygon", "MultiPolygon")]
    return unary_union(polys) if polys else repaired

params = urllib.parse.urlencode({
    "where": "ulbcode='800441' AND status='APPROVED'",
    "outFields": "ulbcode,wardname,wardcode,status,updateddate",
    "outSR": "4326",
    "f": "geojson",
})
url = f"{PROD_URL}?{params}"
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=90, context=ctx) as resp:
    data = json.loads(resp.read().decode("utf-8"))

cleaned, geoms = [], []
repaired_count = 0
for f in data["features"]:
    g = shape(f["geometry"])
    if not g.is_valid:
        g = repair_geom(g)
        repaired_count += 1
    if g.is_empty:
        continue
    fc = dict(f)
    fc["geometry"] = mapping(g)
    cleaned.append(fc)
    geoms.append(g)

union = repair_geom(unary_union(geoms))
details = validate_boundary(mapping(union))
raw_bytes = json.dumps({"type": "FeatureCollection", "features": cleaned}, sort_keys=True).encode("utf-8")
digest = hashlib.sha256(raw_bytes).hexdigest()

region = next(r for r in INDIA_REGIONS if r["city"] == "Delhi")
record = {
    "url": url,
    "sha256": digest,
    "wards": len(cleaned),
    "authority": "SBM GIS Production (ULB 800441, 235 approved MCD wards; 60m Landsat grid)",
    "field": "wardcode",
    "file": "delhi-wards.geojson",
    "area_km2": details["area_km2"],
    "repaired_geometries": repaired_count,
    "centre_inside_union": bool(union.covers(Point(region["lon"], region["lat"]))),
    "scale": 60,
}

boundary = {"geometry": mapping(union), "bounds": details["bounds"], "source": record}
print(f"[Delhi] features={len(cleaned)}, area_km2={details['area_km2']}, repaired={repaired_count}, scale=60", flush=True)

token = subprocess.check_output([shutil.which("gcloud"), "auth", "print-access-token"], text=True).strip()
ee.Initialize(Credentials(token), project=env("EARTH_ENGINE_PROJECT"))
acquire_fn = runpy.run_path("scripts/cache-regions.py")["acquire"]
_, key = acquire_fn(region, boundary)

(ROOT / "delhi-wards.geojson").write_bytes(raw_bytes)
_save_india_product("Delhi", key)

sources_path = ROOT / "municipal-sources.json"
sources = json.loads(sources_path.read_text(encoding="utf-8"))
sources["Delhi"] = record
sources_path.write_text(json.dumps(sources, indent=2), encoding="utf-8")

# Keep outline-sources.json disjoint from municipal-sources.json
outlines_path = ROOT / "outline-sources.json"
outlines = json.loads(outlines_path.read_text(encoding="utf-8"))
if "Delhi" in outlines:
    del outlines["Delhi"]
    outlines_path.write_text(json.dumps(outlines, indent=2), encoding="utf-8")

Path("docs/evidence/delhi-coverage.json").write_text(json.dumps({
    "city": "Delhi",
    "features": len(cleaned),
    "area_km2": details["area_km2"],
    "repaired_geometries": repaired_count,
    "centre_inside_union": record["centre_inside_union"],
    "scale": 60,
    "landsat_key": key,
    "source": record,
}, indent=2), encoding="utf-8")
print(f"[Delhi] PUBLISHED key={key}", flush=True)
