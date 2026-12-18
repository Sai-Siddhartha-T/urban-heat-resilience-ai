"""Import reviewed government GIS snapshots and publish matching Landsat products."""

import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

import ee

from google.oauth2.credentials import Credentials
from shapely.geometry import shape, mapping, Point, Polygon
from shapely.ops import unary_union

from app.services.boundaries import ROOT, validate_boundary
from app.services.india_regions import INDIA_REGIONS, _save_india_product
from app.settings import env


import xml.etree.ElementTree as ET
import re
from urllib.parse import quote, unquote
from shapely import make_valid


def smc(read):
    def ring(node):
        return [
            tuple(map(float, p.split(",")[:2]))
            for p in node.find(".//{*}coordinates").text.split()
        ]

    features = []
    for number in range(1, 75):
        doc = ET.fromstring(read(number))
        polygons = [
            Polygon(
                ring(p.find("{*}outerBoundaryIs")),
                [ring(r) for r in p.findall("{*}innerBoundaryIs")],
            )
            for p in doc.findall(".//{*}Polygon")
        ]
        if not polygons:
            raise ValueError(number)
        # Ward 73 has a zero-area retraced line. Keep all polygonal area.
        if number == 73 and not polygons[0].is_valid:
            repaired = make_valid(polygons[0])
            parts = [g for g in repaired.geoms if g.geom_type == "Polygon"]
            if abs(sum(g.area for g in parts) - polygons[0].area) > 1e-14:
                raise ValueError("Unexpected change to ward 73")
            polygons = parts + polygons[1:]
        features.append(
            dict(
                type="Feature",
                properties=dict(ward=number),
                geometry=mapping(unary_union(polygons)),
            )
        )
    return json.dumps(
        dict(type="FeatureCollection", features=features), sort_keys=True
    ).encode()


def normalize(city, raw):
    if city == "Puducherry":
        layer = json.loads(raw)
        unique = {}
        for feature in layer["features"]:
            code = feature["properties"]["wardcode"]
            if code in unique:
                other = unique[code]
                if (
                    code != "2"
                    or not shape(other["geometry"]).equals(shape(feature["geometry"]))
                    or any(
                        other["properties"][k] != feature["properties"][k]
                        for k in ("wardname", "status", "ulbcode")
                    )
                ):
                    raise ValueError("Conflicting Puducherry ward")
                continue
            unique[code] = feature
        layer["features"] = list(unique.values())
        return json.dumps(layer, sort_keys=True).encode()
    if city != "Patna":
        return raw
    # PMC embeds all features in the ward 050 entry. Match the inner official ID.
    features = []
    for ward in json.loads(raw)["wards"]:
        matches = [
            f
            for f in ward["geojson"]["features"]
            if f["properties"]["WRD_ID"][1:].lstrip("0") == ward["ward_no"].lstrip("0")
        ]
        if len(matches) != 1:
            raise ValueError("Ambiguous PMC ward")
        matches[0]["properties"]["ward_no"] = ward["ward_no"]
        features.extend(matches)
    features.sort(key=lambda f: f["properties"]["WRD_NO"])
    return json.dumps(
        dict(type="FeatureCollection", features=features), sort_keys=True
    ).encode()


def prepare(region, record, raw):
    digest = hashlib.sha256(raw).hexdigest()
    if digest != record["sha256"]:
        raise ValueError("Government snapshot changed. Review before publishing.")
    features = json.loads(raw)["features"]
    numbers = sorted(str(f["properties"][record["field"]]) for f in features)
    expected = record.get("ids", [str(i) for i in range(1, record["wards"] + 1)])
    if numbers != sorted(expected) or len(set(numbers)) != record["wards"]:
        raise ValueError("Incomplete or duplicate ward IDs")
    wards = [shape(f["geometry"]) for f in features]
    for ward in wards:
        validate_boundary(mapping(ward))
    if record["url"].startswith("https://prodgis.sbmurban.org/"):
        from app.services.boundaries import validate_sbm_wards

        validate_sbm_wards(features, record)
    union = unary_union(wards)
    # The regional weather point is outside Puducherry Municipality.
    anchor = record.get("interior_point", [region["lon"], region["lat"]])
    if not union.covers(Point(*anchor)):
        raise ValueError("City centre outside published wards")
    details = validate_boundary(mapping(union))
    return dict(
        geometry=mapping(union),
        bounds=details["bounds"],
        source=dict(record, area_km2=details["area_km2"]),
    )


if __name__ == "__main__":
    city = sys.argv[1]
    record = json.loads((ROOT / "municipal-sources.json").read_text())[city]

    def download(url):
        return subprocess.check_output(
            ["curl.exe", "-fsSL", "--retry", "2", "--max-time", "90", url]
        )

    if city == "Kochi":
        from kochi_wards import collect

        raw = collect(download(record["roster"]).decode("utf8"))
    else:
        raw = download(record["url"])
    if city == "Srinagar":
        files = re.findall(r'/Map/Display\?file=(\d+[^"]+\.kml)', raw.decode())
        urls = {
            int(
                re.match(r"\d+", name)[0]
            ): "https://smcsrinagar.jk.gov.in/Map/GetKml?file="
            + quote(unquote(name))
            for name in files
        }
        if sorted(urls) != list(range(1, 75)):
            raise ValueError("SMC ward list changed")
        raw = smc(lambda n: download(urls[n]))
    raw = normalize(city, raw)
    region = next(r for r in INDIA_REGIONS if r["city"] == city)
    boundary = prepare(region, record, raw)
    print(boundary["source"], flush=True)
    token = subprocess.check_output(
        [shutil.which("gcloud"), "auth", "print-access-token"], text=True
    ).strip()
    ee.Initialize(Credentials(token), project=env("EARTH_ENGINE_PROJECT"))
    acquire = runpy.run_path(str(Path(__file__).with_name("cache-regions.py")))[
        "acquire"
    ]
    city, key = acquire(region, boundary)
    (ROOT / record["file"]).write_bytes(raw)
    _save_india_product(city, key)
    print(key, flush=True)
