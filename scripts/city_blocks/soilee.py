import ee, subprocess, shutil, json, sys
from pathlib import Path
from google.oauth2.credentials import Credentials
from app.settings import env

token = subprocess.check_output(
    [shutil.which("gcloud"), "auth", "print-access-token"], text=True
).strip()
ee.Initialize(Credentials(token), project=env("EARTH_ENGINE_PROJECT"))
targets = json.loads(Path("work/block-centres.json").read_text())
soil = ee.Image("OpenLandMap/SOL/SOL_TEXTURE-CLASS_USDA-TT_M/v02")
pts = ee.FeatureCollection(
    [
        ee.Feature(ee.Geometry.Point([t["lon"], t["lat"]]), {"city": t["city"]})
        for t in targets
    ]
)
data = soil.reduceRegions(
    collection=pts, reducer=ee.Reducer.first(), scale=250
).getInfo()
Path("work/soil.json").write_text(
    json.dumps({f["properties"]["city"]: f["properties"] for f in data["features"]})
)
print(data["features"][0], flush=True)
