"""Common point-in-time evidence for city tasks and weather views."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from math import isfinite
import hashlib, json, re
from functools import lru_cache
from app.services.boundaries import ROOT


def rank(samples):
    valid = []
    for s in samples:
        v = s.get("apparent_temperature_c")
        s.update(rank=None, is_hotspot=False, above_mean=False)
        if type(v) in (float, int) and isfinite(v):
            valid.append(s)
        else:
            s["apparent_temperature_c"] = None
    valid.sort(key=lambda s: -s["apparent_temperature_c"])
    total = sum(Decimal(str(s["apparent_temperature_c"])) for s in valid)
    for i, s in enumerate(valid):
        v = s["apparent_temperature_c"]
        if not i or v != valid[i-1]["apparent_temperature_c"]:
            position = i+1
        s.update(rank=position, is_hotspot=position == 1,
                 above_mean=Decimal(str(v))*len(valid)>total)
    return valid + [s for s in samples if s["rank"] is None]


@lru_cache(maxsize=64)
def boundary(city, coords):
    from shapely.geometry import shape, Point
    record = json.loads((ROOT/"municipal-sources.json").read_bytes()).get(city)
    if not record:
        return "No verified ward layer in the municipal register. No ward allocation used."
    source = record.get("authority") or record.get("url")
    try:
        raw = (ROOT/record["file"]).read_bytes()
        features = json.loads(raw)["features"]
        if hashlib.sha256(raw).hexdigest()!=record["sha256"] or len(features)!=record["wards"]:
            raise ValueError()
        shapes = [shape(f["geometry"]) for f in features]
        covered = sum(any(g.covers(Point(x,y)) for g in shapes) for x,y in coords)
        return f"Ward reference available · {source}. File checksum and count verified. {covered}/{len(coords)} weather points inside. No ward allocation used. Current legal status unconfirmed."
    except (OSError, KeyError, ValueError, TypeError):
        return f"Ward reference registered ({source}), file verification unavailable. No ward allocation used."


def attach(w, rows, region):
    from .people_risk import read
    points = w["realtime_map"]["sectors"]
    valid = [p for p in points if p["rank"]]
    def names(key):
        return ", ".join(p["name"] for p in valid if p[key]) or ("None" if valid else "Unavailable")
    headline = f"Highest apparent temperature · {names('is_hotspot')}"
    if valid:
        headline += f" ({valid[0]['apparent_temperature_c']} °C)"
    if len(valid)<2:
        headline = "Insufficient weather samples for a comparison. " + (headline if valid else "No readings")
    headline += f". Strictly above sample mean · {names('above_mean')}."
    pop = read(region, ".json")
    asset = pop.get("asset","") if any(c["pop"] for c in w["people_risk"]["cells"]) else ""
    year = re.search(r"(?:19|20)\d{2}",asset)
    periods = set()
    for cell,row in zip(w["people_risk"]["cells"],rows):
        if cell["peak"] is not None:
            base = datetime.fromisoformat(row["current"]["time"]).replace(minute=0,second=0)
            cell["period"] = [str(base+timedelta(hours=n)) for n in (1,24)]
            periods.add(" through ".join(cell["period"]))
    times = sorted({p["observation_time"] for p in valid if p.get("observation_time")})
    scope = boundary(w["city"],tuple((s["lon"],s["lat"]) for s in points))
    method = "Preliminary regional rules, no solver or language model. Sample areas only. Site access, permissions, water, costs and maintenance unverified. No measured cooling benefit."
    for r in w["geospatial_optimization"]["recommendations"]:
        r.update(method=method, constraints=method)
    generated = datetime.now(timezone.utc).isoformat()
    evidence = [
        f"Assessment generated {generated}. Open-Meteo retrieved {w['retrieved_at'] or 'unavailable'}.",
        f"Current apparent temperature · {len(valid)}/{len(points)} weather samples · IST {', '.join(times) or 'unavailable'}. No satellite surface temperature or historical imagery used.",
        "Risk screening · 0.045° grid, not wards. Open-Meteo next 24 hourly forecasts, IST · "+("; ".join(sorted(periods)) or "unavailable"),
        "Population and ages · "+(asset or "unavailable")+" · reference year "+(year[0] if year else "unknown"),
        scope, method]
    key = hashlib.sha256(json.dumps([w["city"],points,w["people_risk"],evidence],sort_keys=True).encode()).hexdigest()[:20]
    w["assessment"] = dict(id=key, generated=generated, headline=headline, evidence=evidence, method=method)
