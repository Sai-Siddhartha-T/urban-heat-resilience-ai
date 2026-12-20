"""Prepare clean staging inputs from the local Heatwise API and the cited well archive."""

import json
from pathlib import Path
import httpx
import sys
from urllib.parse import urljoin

work = Path("work")
work.mkdir(exist_ok=True)
if any(
    (work / path).exists()
    for path in ("blocks", "tilecache", "footprints", "targets.json")
):
    raise SystemExit(
        "Use a clean staging directory. Existing acquisitions left intact."
    )
url = sys.argv[1].rstrip("/") + "/api/india/"
records = []
for file in sorted(Path("backend/data/city_blocks").glob("*.json")):
    city = file.stem
    result = httpx.get(url + "explain", params={"city": city}, timeout=120)
    result.raise_for_status()
    d = result.json()
    site = next((item for item in d["areas"] if item["name"] == "Hotspot 1"), None)
    if city == "Kavaratti" and site is None:
        site = max(d["areas"], key=lambda a: a["maximum"])
    elif city == "Kavaratti" or site is None:
        raise ValueError("Review hotspot selection before replacing " + city)
    records.append(dict(city=city, product=d["product"], **site))
assert len(records) == 36
(work / "targets.json").write_text(json.dumps(records))
for row in records:
    if row["city"] == "Kavaratti":
        row.update(lat=10.5669, lon=72.642)
(work / "block-centres.json").write_text(json.dumps(records))
res = httpx.get(
    "https://huggingface.co/datasets/therajasekhar/india-public-groundwater-levels/resolve/8301aa1fd9911dcf7083914d19ae98bf7ecb0c47/data/groundwater_levels.parquet",
    follow_redirects=True,
    timeout=180,
)
res.raise_for_status()
(work / "wells.parquet").write_bytes(res.content)
