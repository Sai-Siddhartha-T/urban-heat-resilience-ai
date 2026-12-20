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
    valid.sort(key=lambda s: (-Decimal(str(s["apparent_temperature_c"])), str(s.get("name", ""))))
    total = sum(Decimal(str(s["apparent_temperature_c"])) for s in valid)
    for i, s in enumerate(valid):
        v = s["apparent_temperature_c"]
        if not i or Decimal(str(v)) != Decimal(str(valid[i - 1]["apparent_temperature_c"])):
            position = i + 1
        s.update(rank=position, is_hotspot=position == 1,
                 above_mean=Decimal(str(v)) * len(valid) > total)
    return valid + [s for s in samples if s["rank"] is None]


def rank_by_field(samples, field):
    """Tie-aware unrounded ranking for any numeric temperature field without filling missing values."""
    valid = []
    for s in samples:
        v = s.get(field)
        s.update(rank=None, is_hotspot=False, above_mean=False)
        if type(v) in (float, int) and isfinite(v):
            valid.append(s)
        else:
            s[field] = None
    valid.sort(key=lambda s: (-Decimal(str(s[field])), str(s.get("name", ""))))
    total = sum(Decimal(str(s[field])) for s in valid)
    for i, s in enumerate(valid):
        v = s[field]
        if not i or Decimal(str(v)) != Decimal(str(valid[i - 1][field])):
            position = i + 1
        s.update(rank=position, is_hotspot=position == 1,
                 above_mean=Decimal(str(v)) * len(valid) > total)
    return valid + [s for s in samples if s["rank"] is None]


@lru_cache(maxsize=64)
def boundary_info(city, coords):
    """Return structured boundary availability, verification, spatial coverage, and allocation status."""
    from shapely.geometry import shape, Point
    record = json.loads((ROOT / "municipal-sources.json").read_bytes()).get(city)
    total = len(coords)
    if not record:
        return {
            "available": False,
            "verified": False,
            "used_for_allocation": False,
            "source": None,
            "ward_count": None,
            "points_inside": None,
            "points_total": total,
            "legal_status": "unavailable",
            "geographic_scope": "Sampled weather points only (not administrative wards)",
            "spatial_coverage": f"{total} point sample(s); no ward layer in municipal register",
            "summary": "No verified ward layer in the municipal register. No ward allocation used.",
            "limitations": [
                "Sampled weather coordinates do not represent entire administrative wards.",
                "No ward boundary file is registered for this city.",
            ],
        }
    source = record.get("authority") or record.get("url")
    try:
        raw = (ROOT / record["file"]).read_bytes()
        features = json.loads(raw)["features"]
        if hashlib.sha256(raw).hexdigest() != record["sha256"] or len(features) != record["wards"]:
            raise ValueError()
        shapes = [shape(f["geometry"]) for f in features]
        covered = sum(any(g.covers(Point(x, y)) for g in shapes) for x, y in coords)
        return {
            "available": True,
            "verified": True,
            "used_for_allocation": False,
            "source": source,
            "ward_count": record["wards"],
            "points_inside": covered,
            "points_total": total,
            "legal_status": "unconfirmed",
            "geographic_scope": "Sampled weather points only (ward reference checked for containment, not used for allocation)",
            "spatial_coverage": f"{covered}/{total} weather sample points fall inside {record['wards']} reference wards",
            "summary": f"Ward reference available · {source}. File checksum and count verified. {covered}/{total} weather points inside. No ward allocation used. Current legal status unconfirmed.",
            "limitations": [
                "Sampled weather coordinates do not represent entire administrative wards.",
                "Current legal status of the reference boundary is unconfirmed.",
                "Ward boundaries were not used to allocate risk scores or cooling recommendations.",
            ],
        }
    except (OSError, KeyError, ValueError, TypeError):
        return {
            "available": True,
            "verified": False,
            "used_for_allocation": False,
            "source": source,
            "ward_count": record.get("wards"),
            "points_inside": None,
            "points_total": total,
            "legal_status": "unverified",
            "geographic_scope": "Sampled weather points only (ward reference file could not be verified)",
            "spatial_coverage": f"{total} point sample(s); boundary file verification unavailable",
            "summary": f"Ward reference registered ({source}), file verification unavailable. No ward allocation used.",
            "limitations": [
                "Sampled weather coordinates do not represent entire administrative wards.",
                "Registered ward boundary file checksum/count could not be verified.",
            ],
        }


def boundary(city, coords):
    return boundary_info(city, coords)["summary"]


def _satellite_acquisition_date(region):
    """Return latest valid Landsat acquisition date if a cached raster metadata file exists; never invent dates."""
    try:
        from app.services.landsat import _cache_dir
        from app.services.india_regions import _load_india_products_index
        key = _load_india_products_index().get(region["city"].lower(), "")
        if key and re.fullmatch(r"[a-f0-9]{64}", key):
            meta_path = _cache_dir() / f"{key}.json"
            if meta_path.is_file():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                latest = meta.get("latest_valid_acquisition")
                if isinstance(latest, dict):
                    return latest.get("acquisition_date")
                return latest
    except (OSError, ValueError, TypeError):
        pass
    return None


def attach(w, rows, region):
    from .people_risk import read
    points = w["realtime_map"]["sectors"]
    valid = [p for p in points if p["rank"]]
    def names(key):
        return ", ".join(p["name"] for p in valid if p[key]) or ("None" if valid else "Unavailable")
    headline = f"Highest apparent temperature · {names('is_hotspot')}"
    if valid:
        headline += f" ({valid[0]['apparent_temperature_c']} °C)"
    if len(valid) < 2:
        headline = "Insufficient weather samples for a comparison. " + (headline if valid else "No readings")
    headline += f". Strictly above sample mean · {names('above_mean')}."
    sample_mean = (
        round(float(sum(Decimal(str(p["apparent_temperature_c"])) for p in valid) / len(valid)), 4)
        if valid else None
    )
    pop = read(region, ".json")
    asset = pop.get("asset", "") if any(c["pop"] for c in w["people_risk"]["cells"]) else ""
    year = re.search(r"(?:19|20)\d{2}", asset)
    periods = set()
    for idx, cell in enumerate(w["people_risk"]["cells"]):
        row = rows[idx] if idx < len(rows) else {}
        if cell["peak"] is not None and row.get("current", {}).get("time"):
            base = datetime.fromisoformat(row["current"]["time"]).replace(minute=0, second=0)
            cell["period"] = [str(base + timedelta(hours=n)) for n in (1, 24)]
            periods.add(" through ".join(cell["period"]))
        else:
            cell["period"] = None
    forecast_period_str = "; ".join(sorted(periods)) or None
    times = sorted({p["observation_time"] for p in valid if p.get("observation_time")})
    obs_period_str = ", ".join(times) or None
    binfo = boundary_info(w["city"], tuple((s["lon"], s["lat"]) for s in points))
    scope = binfo["summary"]
    sat_acq = _satellite_acquisition_date(region)
    method = "Preliminary regional rules, no solver or language model. Sample areas only. Site access, permissions, water, costs and maintenance unverified. No measured cooling benefit."
    unverified_factors = ["land_access", "permissions", "water_availability", "costs", "maintenance"]
    for r in w["geospatial_optimization"]["recommendations"]:
        r.update(
            method=method,
            constraints=method,
            generation_method="regional_rules",
            solver_used=False,
            llm_used=False,
            is_preliminary=True,
            verified_site=False,
            measured_cooling_benefit=False,
            unverified_factors=unverified_factors,
        )
    generated = datetime.now(timezone.utc).isoformat()
    freshness = "retrieved_now" if w.get("retrieved_at") else "unavailable"
    provenance = {
        "assessment_generated_at": generated,
        "weather_retrieved_at": w["retrieved_at"],
        "observation_period": obs_period_str,
        "observation_timezone": "IST (Asia/Kolkata)" if obs_period_str else None,
        "forecast_period": forecast_period_str,
        "forecast_timezone": "IST (Asia/Kolkata)" if forecast_period_str else None,
        "satellite_acquisition_date": sat_acq,
        "satellite_used_in_assessment": False,
        "population_dataset": asset or None,
        "population_reference_year": int(year[0]) if year else None,
        "risk_assessment_period": forecast_period_str,
        "freshness": freshness,
        "sources": [
            {
                "name": "Open-Meteo Atmospheric Forecast/Analysis API",
                "kind": "current_and_forecast_weather",
                "retrieved_at": w["retrieved_at"],
                "period": obs_period_str or "unavailable",
                "metric_type": "apparent_temperature_and_2m_air",
                "freshness": freshness,
            },
            {
                "name": asset or "WorldPop (unavailable for this city)",
                "kind": "population_demographics",
                "reference_year": int(year[0]) if year else None,
                "metric_type": "gridded_population_estimate",
                "freshness": "static_reference" if asset else "unavailable",
            },
            {
                "name": binfo["source"] or "Municipal boundary register",
                "kind": "administrative_boundary_reference",
                "verified": binfo["verified"],
                "used_for_allocation": False,
                "freshness": "snapshot_unconfirmed_legal_status" if binfo["available"] else "unavailable",
            },
        ],
        "metric_distinctions": {
            "apparent_temperature": "Feels-like 2m air temperature (humidity/wind adjusted) from Open-Meteo — used for this ranking.",
            "satellite_lst": "30m land surface temperature (ground skin heat) from Landsat 8/9 — NOT used in this weather-based assessment.",
            "historical_observations": "Past archived records (e.g., ERA5 or cached satellite composites) — NOT mixed into current weather ranking.",
            "forecast": "Open-Meteo next 24 hourly apparent temperature predictions — used for risk screening only.",
        },
    }
    geography = {
        "weather_sampling_points": f"{len(valid)}/{len(points)} discrete Open-Meteo sample coordinates",
        "administrative_boundaries": binfo,
        "risk_screening_areas": "0.045° grid cells (approx. 5 km spacing), not administrative wards",
        "intervention_sites": "No verified parcel-level intervention sites; suggestions reference sample areas only",
    }
    ranking = {
        "metric": "apparent_temperature_c",
        "sort_basis": "unrounded_decimal_descending",
        "tie_handling": "competition_ranking_equal_values_share_rank",
        "highest_locations": [p["name"] for p in valid if p["is_hotspot"]],
        "highest_value_c": valid[0]["apparent_temperature_c"] if valid else None,
        "above_mean_locations": [p["name"] for p in valid if p["above_mean"]],
        "sample_mean_c": sample_mean,
        "valid_count": len(valid),
        "total_count": len(points),
        "comparison_available": len(valid) >= 2,
    }
    evidence = [
        f"Assessment generated {generated}. Open-Meteo retrieved {w['retrieved_at'] or 'unavailable'}.",
        f"Current apparent temperature · {len(valid)}/{len(points)} weather samples · IST {obs_period_str or 'unavailable'}. No satellite surface temperature or historical imagery used.",
        "Risk screening · 0.045° grid, not wards. Open-Meteo next 24 hourly forecasts, IST · " + (forecast_period_str or "unavailable"),
        "Population and ages · " + (asset or "unavailable") + " · reference year " + (year[0] if year else "unknown"),
        scope, method]
    key = hashlib.sha256(json.dumps([w["city"], points, w["people_risk"], evidence], sort_keys=True).encode()).hexdigest()[:20]
    w["assessment"] = dict(
        id=key,
        generated=generated,
        headline=headline,
        evidence=evidence,
        method=method,
        ranking=ranking,
        geography=geography,
        provenance=provenance,
    )
