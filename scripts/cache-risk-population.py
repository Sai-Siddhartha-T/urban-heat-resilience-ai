"""Cache WorldPop native cell totals for the nine Heatwise weather sampling areas."""

import concurrent.futures
import json
from pathlib import Path
import shutil
import subprocess
import sys
import ee
import httpx
import numpy as np
from google.oauth2.credentials import Credentials
from rasterio.io import MemoryFile
from app.settings import env
from app.services.india_regions import INDIA_REGIONS

root = Path(__file__).resolve().parents[1] / "backend/data/risk"
root.mkdir(exist_ok=True)
asset = "WorldPop/GP/100m/pop_age_sex_cons_unadj/IND_2020"


def collect(region):
    city = region["city"]
    path = root / (region["id"] + ".json")

    x, y = region["lon"], region["lat"]
    area = ee.Geometry.Rectangle(
        [x - 0.07, y - 0.07, x + 0.07, y + 0.07], geodesic=False
    )
    url = image.getDownloadURL(
        dict(
            region=area,
            format="GEO_TIFF",
            crs=proj["crs"],
            crs_transform=proj["transform"],
        )
    )
    res = httpx.get(url, timeout=100, follow_redirects=True)
    res.raise_for_status()
    cells = {}
    with MemoryFile(res.content) as mem, mem.open() as src:
        assert src.crs.to_epsg() == 4326 and src.count == 3
        data = src.read(masked=True).astype(float).filled(np.nan)
        rows, cols = np.indices(src.shape)
        lon, lat = src.transform * (cols + 0.5, rows + 0.5)
        for j in (-1, 0, 1):
            for i in (-1, 0, 1):
                mask = (np.floor((lon - x) / 0.045 + 0.5) == i) & (
                    np.floor((lat - y) / 0.045 + 0.5) == j
                )
                values = data[:, mask]
                values = values[:, np.isfinite(values[0]) & (values[0] >= 0)]
                cells[f"{i},{j}"] = [
                    (
                        round(float(v.sum()), 3)
                        if v.size and np.all(np.isfinite(v) & (v >= 0))
                        else None
                    )
                    for v in values
                ]
    path.write_text(
        json.dumps(
            dict(
                city=city,
                asset=asset,
                center=[x, y],
                step=0.045,
                fields=["population", "age65plus", "under15"],
                cells=cells,
            ),
            indent=2,
        )
    )
    print(city, sum(v[0] or 0 for v in cells.values()), flush=True)


if __name__ == "__main__":
    token = subprocess.check_output(
        [shutil.which("gcloud"), "auth", "print-access-token"], text=True
    ).strip()
    ee.Initialize(Credentials(token), project=env("EARTH_ENGINE_PROJECT"))
    pop = ee.Image(asset)

    def ages(nums):
        return pop.select([f"{s}_{n}" for s in "MF" for n in nums]).reduce(
            ee.Reducer.sum()
        )

    image = (
        pop.select("population")
        .addBands(ages([65, 70, 75, 80]).rename("older"))
        .addBands(ages([0, 1, 5, 10]).rename("children"))
        .float()
        .unmask(-9999, False)
    )
    proj = pop.select("population").projection().getInfo()
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(collect, r) for r in INDIA_REGIONS]
        for job in jobs:
            job.result()
