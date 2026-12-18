"""Acquire optional Landsat layers for pinned government outlines, independent of ward products."""

import concurrent.futures
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

import ee
from google.oauth2.credentials import Credentials
from shapely import normalize
from shapely.geometry import shape

from app.services.boundaries import ROOT, validate_boundary
from app.services.india_regions import INDIA_REGIONS
from app.settings import env


def outline(data, record):
    features = data["features"]
    if len(features) != 1 or data.get("exceededTransferLimit"):
        raise ValueError("Expected one complete government outline")
    feature = features[0]
    props = feature["properties"]
    geometry = feature["geometry"]
    info = validate_boundary(geometry)
    digest = hashlib.sha256(normalize(shape(geometry)).wkb).hexdigest()
    if (
        props["status"] != "APPROVED"
        or props["ulbcode"] != record["code"]
        or props["ulbnm"] != record["name"]
        or props.get("updateddate") != record["updated"]
        or digest != record["sha256"]
    ):
        raise ValueError("Government outline changed")
    return dict(geometry=geometry, bounds=info["bounds"], outline=record)


def run(city):
    record = registry[city]
    data = json.loads(
        subprocess.check_output(
            ["curl.exe", "-fsSL", "--max-time", "90", "--retry", "2", record["url"]]
        )
    )
    boundary = outline(data, record)
    region = next(r for r in INDIA_REGIONS if r["city"] == city)
    return acquire(region, boundary)


if __name__ == "__main__":
    registry = json.loads((ROOT / "outline-sources.json").read_text())
    acquire = runpy.run_path(str(Path(__file__).with_name("cache-regions.py")))[
        "acquire"
    ]
    token = subprocess.check_output(
        [shutil.which("gcloud"), "auth", "print-access-token"], text=True
    ).strip()
    ee.Initialize(Credentials(token), project=env("EARTH_ENGINE_PROJECT"))
    failed = []
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        jobs = {pool.submit(run, c): c for c in (sys.argv[1:] or registry)}
        for job in concurrent.futures.as_completed(jobs):
            try:
                print(*job.result(), flush=True)
            except Exception as exc:
                failed.append(jobs[job])
                print(
                    jobs[job],
                    type(exc).__name__,
                    str(exc).split("http")[0][:120],
                    flush=True,
                )
    if failed:
        raise SystemExit(f"Failed cities {failed}")
