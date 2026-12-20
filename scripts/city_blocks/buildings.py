import ee, subprocess, shutil, json, sys
from pathlib import Path
from google.oauth2.credentials import Credentials
from app.settings import env

token = subprocess.check_output(
    [shutil.which("gcloud"), "auth", "print-access-token"], text=True
).strip()
ee.Initialize(Credentials(token), project=env("EARTH_ENGINE_PROJECT"))
targets = json.loads(Path("work/block-centres.json").read_text())
import concurrent.futures

folder = Path("work/footprints")
folder.mkdir(exist_ok=True)
foot = ee.FeatureCollection("GOOGLE/Research/open-buildings/v3/polygons")
heights = (
    ee.ImageCollection("GOOGLE/Research/open-buildings-temporal/v1")
    .filterDate("2023-01-01", "2024-01-01")
    .select("building_height")
    .mosaic()
)


def collect(t):
    path = folder / (t["city"] + ".json")
    if path.exists():
        return
    try:
        p = ee.Geometry.Point([t["lon"], t["lat"]])
        fc = (
            foot.filterBounds(p.buffer(490))
            .filter(ee.Filter.gte("confidence", 0.7))
            .select(["confidence"])
        )
        rows = heights.reduceRegions(
            collection=fc, reducer=ee.Reducer.median(), scale=4, tileScale=2
        ).getInfo()["features"]
        path.write_text(json.dumps(rows))
        print(t["city"], len(rows), rows[0]["properties"] if rows else "", flush=True)
    except Exception as e:
        print(t["city"], str(e)[:220], flush=True)


with concurrent.futures.ThreadPoolExecutor(3) as pool:
    list(pool.map(collect, targets))
