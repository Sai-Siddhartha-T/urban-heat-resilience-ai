"""Relative age-based screening for adjacent 0.045 degree forecast sample areas."""

from datetime import datetime, timedelta, timezone
import json, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "data/risk"
IST = timezone(timedelta(hours=5, minutes=30))
OFFSETS = [
    (0, 0, "Core"),
    (0, 1, "North"),
    (0, -1, "South"),
    (1, 0, "East"),
    (-1, 0, "West"),
    (-1, 1, "Northwest"),
    (1, 1, "Northeast"),
    (-1, -1, "Southwest"),
    (1, -1, "Southeast"),
]


def points(region):
    return [
        (round(region["lat"] + 0.045 * j, 6), round(region["lon"] + 0.045 * i, 6))
        for i, j, _ in OFFSETS
    ]


def read(region, suffix):
    try:
        data = json.loads((ROOT / (region["id"] + suffix)).read_text())
        if data.get("center") == [region["lon"], region["lat"]]:
            return data
    except (OSError, ValueError, AttributeError):
        pass
    return {}


def valid(v):
    return type(v) in (float, int) and math.isfinite(v)


def forecast(row, now):
    try:
        start = datetime.fromisoformat(row["current"]["time"])
        if (
            abs((now - start).total_seconds()) > 3600
            or row["hourly_units"]["apparent_temperature"] != "°C"
        ):
            return None, None
        hourly = row["hourly"]
        series = dict(zip(hourly["time"], hourly["apparent_temperature"], strict=True))
        times = [
            (start.replace(minute=0, second=0) + timedelta(hours=i)).isoformat(
                timespec="minutes"
            )
            for i in range(1, 25)
        ]
        if all(valid(series.get(t)) for t in times):
            t = max(times, key=series.get)
            return series[t], t
    except (KeyError, ValueError, TypeError):
        pass
    return None, None


def screen(region, rows, now=None):
    now = now or datetime.now(IST).replace(tzinfo=None)
    pop = read(region, ".json")
    sites = read(region, ".osm.json")
    cells = []
    for idx, ((i, j, name), (lat, lon)) in enumerate(zip(OFFSETS, points(region))):
        row = rows[idx] if idx < len(rows) else {}
        peak, at = forecast(row, now)
        level = (
            None
            if peak is None
            else (
                "Low"
                if peak < 26
                else "Moderate" if peak < 32 else "High" if peak < 41 else "Extreme"
            )
        )
        vals = (
            pop.get("cells", {}).get(f"{i},{j}")
            if pop.get("step") == 0.045
            and pop.get("fields") == ["population", "age65plus", "under15"]
            else None
        )
        n, a, b = (
            vals if isinstance(vals, list) and len(vals) == 3 else (None, None, None)
        )
        if not valid(n) or n <= 0:
            n = None
        if not n or not all(valid(v) and v >= 0 for v in (a, b)) or a + b > n:
            a = b = None
        cells.append(
            dict(
                name=name,
                lat=lat,
                lon=lon,
                peak=peak,
                at=at,
                level=level,
                pop=n,
                older=a,
                children=b,
                score=None,
                rank=None,
                sites=[],
            )
        )
    for site in sites.get("sites", []):
        y, x, *info = site
        i = math.floor((x - region["lon"]) / 0.045 + 0.5)
        j = math.floor((y - region["lat"]) / 0.045 + 0.5)
        for c, (dx, dy, _) in zip(cells, OFFSETS):
            if (i, j) == (dx, dy):
                c["sites"].append(info)
    largest = max(c["pop"] or 0 for c in cells)
    for c in cells:
        if c["peak"] is None or c["older"] is None:
            continue
        hazard = min(1, max(0, (c["peak"] - 20) / 25))
        exposure = c["pop"] / largest
        vulnerability = (c["older"] + c["children"]) / c["pop"]
        c["score"] = round(100 * hazard * math.sqrt(exposure * vulnerability), 1)
    scores = [c["score"] for c in cells if c["score"] is not None]
    for c in cells:
        if c["score"] is not None:
            c["rank"] = 1 + sum(v > c["score"] for v in scores)
    return dict(
        cells=cells, asof=sites.get("asof"), time=now.isoformat(timespec="minutes")
    )
