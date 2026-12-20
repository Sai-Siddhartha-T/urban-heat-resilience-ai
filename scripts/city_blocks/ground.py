import ee, subprocess, shutil, json, sys
from pathlib import Path
from google.oauth2.credentials import Credentials
from app.settings import env

token = subprocess.check_output(
    [shutil.which("gcloud"), "auth", "print-access-token"], text=True
).strip()
ee.Initialize(Credentials(token), project=env("EARTH_ENGINE_PROJECT"))
targets = json.loads((Path("work") / (sys.argv[1] if len(sys.argv)>1 else "block-centres.json")).read_text())
import concurrent.futures
import math, httpx
from PIL import Image
from io import BytesIO

folder = Path("work/city_blocks")
folder.mkdir(exist_ok=True)


def collect(t):
    try:
        x, y = t["lon"], t["lat"]
        dx = 320 / (111320 * math.cos(math.radians(y)))
        dy = 320 / 110540
        roi = ee.Geometry.Rectangle([x - dx, y - dy, x + dx, y + dy], geodesic=False)
        path = folder / (t["city"] + ".png")
        if path.exists():
            return

        def mask(im):
            scl = im.select("SCL")
            return im.updateMask(scl.gte(4).And(scl.lte(7))).select(["B4", "B3", "B2"])

        image = (
            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(roi)
            .filterDate("2024-01-01", "2026-01-01")
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 40))
            .sort("CLOUDY_PIXEL_PERCENTAGE")
            .limit(24)
            .map(mask)
            .median()
        )
        url = image.getThumbURL(
            dict(
                region=roi,
                dimensions="128x128",
                format="png",
                min=0,
                max=3000,
                gamma=1.25,
                crs="EPSG:4326",
            )
        )
        a = httpx.get(url, timeout=100, follow_redirects=True)
        a.raise_for_status()
        im = Image.open(BytesIO(a.content)).convert("RGBA")
        if not im.getbbox():
            raise ValueError("empty")
        im.save(path)
        print(t["city"], im.size, flush=True)
    except Exception as e:
        print(t["city"], type(e).__name__, flush=True)


with concurrent.futures.ThreadPoolExecutor(3) as pool:
    list(pool.map(collect, targets))

