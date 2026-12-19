"""Refresh OSM facility positions for Heatwise. ODbL, © OpenStreetMap contributors."""

import httpx, json, time
from pathlib import Path
from app.services.india_regions import INDIA_REGIONS

root = Path(__file__).resolve().parents[1] / "backend/data/risk"
root.mkdir(exist_ok=True)
for r in INDIA_REGIONS:
    path = root / (r["id"] + ".osm.json")
    if path.exists():
        continue
    x, y = r["lon"], r["lat"]
    box = f"({y-.0675},{x-.0675},{y+.0675},{x+.0675})"
    query = f'[out:json][timeout:8][maxsize:67108864];(nwr["amenity"~"^(school|hospital|clinic|bus_station|fire_station)$"]{box};nwr["railway"="station"]{box};);out center;'
    try:
        res = httpx.get(
            "https://overpass-api.de/api/interpreter",
            params={"data": query},
            headers={
                "User-Agent": "HeatwiseUrbanResilience/1.0",
                "Accept": "application/json",
            },
            timeout=35,
        )
        if res.status_code != 200:
            print(res.status_code, res.text[:130], flush=True)
        res.raise_for_status()
        d = res.json()
        if d.get("remark"):
            raise ValueError(d["remark"])
        sites = []
        for e in d["elements"]:
            t = e["tags"]
            p = e.get("center", e)
            sites.append(
                [
                    p["lat"],
                    p["lon"],
                    "station" if t.get("railway") == "station" else t["amenity"],
                    t.get("name:en") or t.get("name"),
                    f"{e['type']}/{e['id']}",
                ]
            )
        print(r["city"], len(sites), flush=True)
        path.write_text(
            json.dumps(
                dict(
                    center=[x, y],
                    asof=d["osm3s"]["timestamp_osm_base"],
                    sites=sites,
                    license="© OpenStreetMap contributors ODbL https://www.openstreetmap.org/copyright",
                )
            )
        )
    except Exception as exc:
        print(str(exc)[:70], flush=True)
    time.sleep(10)


