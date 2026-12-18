"""Download official SBM government GIS ward boundaries, validate, and publish real Landsat products."""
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
ALT_URL = "https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/Map/MapServer/4/query"

SPECS = {
    "Lucknow": {
        "queries": [(PROD_URL, "ulbcode='800951' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 800951, 110 approved wards, early 2022 snapshot)",
        "slug": "lucknow",
    },
    "Jaipur": {
        "queries": [
            (ALT_URL, "ulbcode='900600' AND status='APPROVED'"),
            (ALT_URL, "ulbcode='800522' AND status='APPROVED'"),
        ],
        "authority": "SBM GIS Alternate (Jaipur Greater 900600: 150 + Jaipur Heritage 800522: 100 approved wards)",
        "slug": "jaipur",
    },
    "Ahmedabad": {
        "queries": [(PROD_URL, "ulbcode='802484' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 802484, 48 approved wards)",
        "slug": "ahmedabad",
    },
    "Bengaluru": {
        "queries": [(PROD_URL, "ulbcode='803162' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 803162, 198 approved legacy BBMP wards)",
        "slug": "bengaluru",
    },
    "Hyderabad": {
        "queries": [(PROD_URL, "ulbcode='802918' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 802918, 145 approved GHMC wards)",
        "slug": "hyderabad",
    },
    "Guwahati": {
        "queries": [(PROD_URL, "ulbcode='801627' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 801627, 60 approved GMC wards)",
        "slug": "guwahati",
    },
    "Raipur": {
        "queries": [(PROD_URL, "ulbcode='802034' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 802034, 70 approved RMC wards)",
        "slug": "raipur",
    },
    "Vijayawada": {
        "queries": [(ALT_URL, "ulbcode='802969'")],
        "authority": "SBM GIS Alternate (ULB 802969, all 64 VMC ward codes; OPEN status in alt, 61 approved in prod)",
        "slug": "vijayawada",
    },
    "Ludhiana": {
        "queries": [(PROD_URL, "ulbcode='800196'")],
        "authority": "SBM GIS Production (ULB 800196, all 95 LMC ward codes; OPEN status in prod, 94 approved in alt)",
        "slug": "ludhiana",
    },
    "Mumbai": {
        "queries": [(PROD_URL, "ulbcode='802794' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 802794, 24 approved BMC administrative ward records)",
        "slug": "mumbai",
    },
    "Delhi": {
        "queries": [(PROD_URL, "ulbcode='800441' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 800441, 235 approved MCD wards)",
        "slug": "delhi",
    },
    "Gangtok": {
        "queries": [(PROD_URL, "ulbcode='801421' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 801421, 19 approved GMC wards)",
        "slug": "gangtok",
    },
    "Aizawl": {
        "queries": [(PROD_URL, "ulbcode='801506' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 801506, 25 approved features / 18 unique ward codes)",
        "slug": "aizawl",
    },
    "Imphal": {
        "queries": [(PROD_URL, "ulbcode='801487'")],
        "authority": "SBM GIS Production (ULB 801487, 28 IMC ward features; status unset in SBM)",
        "slug": "imphal",
    },
    "Sri Vijaya Puram": {
        "queries": [(ALT_URL, "ulbcode='804041'")],
        "authority": "SBM GIS Alternate (ULB 804041, 24 unique ward codes / 25 features; OPEN status in alt)",
        "slug": "sri-vijaya-puram",
    },
    "Kolkata": {
        "queries": [(PROD_URL, "ulbcode='801712' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 801712, 34 approved KMC wards available in SBM)",
        "slug": "kolkata",
    },
    "Leh": {
        "queries": [(PROD_URL, "ulbcode='800047' AND status='APPROVED'")],
        "authority": "SBM GIS Production (ULB 800047, 2 approved MC Leh wards available in SBM)",
        "slug": "leh",
    },
}

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


def fetch_geojson(base_url, where):
    params = urllib.parse.urlencode({
        "where": where,
        "outFields": "ulbcode,wardname,wardcode,status,updateddate",
        "outSR": "4326",
        "f": "geojson",
    })
    url = f"{base_url}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=90, context=ctx) as resp:
        raw = resp.read()
    return url, json.loads(raw.decode("utf-8"))


def repair_geom(geom):
    if geom.is_valid:
        return geom
    repaired = make_valid(geom)
    if repaired.geom_type in ("Polygon", "MultiPolygon"):
        return repaired
    polys = [g for g in getattr(repaired, "geoms", []) if g.geom_type in ("Polygon", "MultiPolygon")]
    if polys:
        return unary_union(polys)
    return repaired


def process_city(city, acquire_fn, regions_by_city, sources_path, sources):
    spec = SPECS[city]
    region = regions_by_city[city]
    all_features = []
    urls = []
    for base_url, where in spec["queries"]:
        url, data = fetch_geojson(base_url, where)
        urls.append(url)
        feats = data.get("features", [])
        if not feats:
            raise RuntimeError(f"{city}: 0 features returned for {where}")
        all_features.extend(feats)

    # Repair minor invalid geometries while keeping all polygonal features
    cleaned = []
    geoms = []
    repaired_count = 0
    for f in all_features:
        g = shape(f["geometry"])
        if not g.is_valid:
            g = repair_geom(g)
            repaired_count += 1
        if g.is_empty:
            continue
        f_copy = dict(f)
        f_copy["geometry"] = mapping(g)
        cleaned.append(f_copy)
        geoms.append(g)

    union = repair_geom(unary_union(geoms))
    details = validate_boundary(mapping(union))
    raw_bytes = json.dumps(
        {"type": "FeatureCollection", "features": cleaned}, sort_keys=True
    ).encode("utf-8")
    digest = hashlib.sha256(raw_bytes).hexdigest()

    filename = f"{spec['slug']}-wards.geojson"
    record = {
        "url": urls[0],
        "urls": urls if len(urls) > 1 else None,
        "sha256": digest,
        "wards": len(cleaned),
        "authority": spec["authority"],
        "field": "wardcode",
        "file": filename,
        "area_km2": details["area_km2"],
        "repaired_geometries": repaired_count,
    }
    if record["urls"] is None:
        del record["urls"]

    anchor = Point(region["lon"], region["lat"])
    record["centre_inside_union"] = bool(union.covers(anchor))

    boundary = {
        "geometry": mapping(union),
        "bounds": details["bounds"],
        "source": record,
    }

    print(f"[{city}] features={len(cleaned)}, area_km2={details['area_km2']}, repaired={repaired_count}, centre_in={record['centre_inside_union']}", flush=True)
    _, key = acquire_fn(region, boundary)
    (ROOT / filename).write_bytes(raw_bytes)
    _save_india_product(city, key)

    sources[city] = record
    sources_path.write_text(json.dumps(sources, indent=2), encoding="utf-8")

    audit_path = Path("docs/evidence") / f"{spec['slug']}-coverage.json"
    audit_path.write_text(json.dumps({
        "city": city,
        "features": len(cleaned),
        "area_km2": details["area_km2"],
        "repaired_geometries": repaired_count,
        "centre_inside_union": record["centre_inside_union"],
        "landsat_key": key,
        "source": record,
    }, indent=2), encoding="utf-8")
    print(f"[{city}] PUBLISHED key={key}", flush=True)


if __name__ == "__main__":
    cities = sys.argv[1:]
    if not cities:
        print("Usage: publish_batch.py City1 [City2 ...]")
        sys.exit(1)

    token = subprocess.check_output(
        [shutil.which("gcloud"), "auth", "print-access-token"], text=True
    ).strip()
    ee.Initialize(Credentials(token), project=env("EARTH_ENGINE_PROJECT"))
    acquire_fn = runpy.run_path("scripts/cache-regions.py")["acquire"]
    regions_by_city = {r["city"]: r for r in INDIA_REGIONS}
    sources_path = ROOT / "municipal-sources.json"
    sources = json.loads(sources_path.read_text(encoding="utf-8"))

    for c in cities:
        try:
            process_city(c, acquire_fn, regions_by_city, sources_path, sources)
        except Exception as exc:
            print(f"[{c}] FAILED: {exc}", flush=True)
