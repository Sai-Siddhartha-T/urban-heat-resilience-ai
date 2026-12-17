"""Refresh core studies with ADC or an explicitly requested local gcloud session."""
import argparse
import asyncio
import runpy
import shutil
import subprocess
from pathlib import Path
from app.services import landsat
from app.services.boundaries import boundary_registry
from app.services.data import CITIES
from app.services.evidence import live_assets, verify_landsat_raster_observations
from app.services.sources import weather
from app.db import init_db, persist_acquisition, acquisition_scope
from app.provenance import asset_provenance


def initialize_cli(project):
    import ee
    from google.oauth2.credentials import Credentials
    executable = shutil.which("gcloud")
    if not executable:
        raise RuntimeError("Google Cloud CLI is unavailable")
    token = subprocess.check_output([executable, "auth", "print-access-token"], text=True, timeout=60)
    ee.Initialize(Credentials(token.strip()), project=project)
    return ee


def refresh():
    init_db()
    for b in boundary_registry():
        city = b["city"]
        if b["id"] != city.lower()+"-core-test":
            continue
        with acquisition_scope():
            forecast = asyncio.run(weather(*CITIES[city]))
        metadata = asset_provenance(forecast, city=city, category="weather")
        metadata["analysis_ready"] = False
        persist_acquisition("weather", forecast, metadata)
        result = landsat.process_landsat(b["geometry"], "2025-01-01", "2026-11-10", cloud_cover_max=100)
        metadata = asset_provenance(result, city=city, category="satellite")
        if not verify_landsat_raster_observations(result, metadata):
            raise RuntimeError(f"Failed raster validation for {city}")
        metadata["analysis_ready"] = True
        if not any(a["analysis_ready"] and a["payload"].get("cache",{}).get("key")==result["cache"]["key"] for a in live_assets(city)):
            persist_acquisition("satellite", result, metadata)
        print(city, result["scene_count"])
    runpy.run_path(str(Path(__file__).with_name("acquire-context.py")), run_name="__main__")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--gcloud", action="store_true")
    args = parser.parse_args()
    if args.gcloud:
        landsat._initialize_earth_engine = initialize_cli
    refresh()
