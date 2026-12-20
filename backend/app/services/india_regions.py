"""Pan-India regional heat intelligence: 36 States/UTs with live Open-Meteo telemetry and satellite coverage status."""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("heatwise.india_regions")

_CACHE: dict[str, Any] = {"timestamp": 0.0, "payload": None}
_CITY_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SECONDS = 600.0
_CITY_CACHE_TTL_SECONDS = 300.0

# All 36 Indian States and Union Territories (representative urban center coordinates in WGS84)
INDIA_REGIONS: list[dict[str, Any]] = [
    # West
    {"id": "gj-ahmedabad", "state": "Gujarat", "city": "Ahmedabad", "zone": "West", "lat": 23.0225, "lon": 72.5714, "climate": "Semi-arid", "deep_city": "Ahmedabad", "drivers": ["High impervious built-up core (NDBI)", "Low summer vegetation (NDVI)", "Dry alluvial plain thermal inertia"], "mitigations": ["Cool roofs on industrial/residential blocks", "Urban tree canopy along BRTS corridors", "Permeable pavements"]},
    {"id": "mh-mumbai", "state": "Maharashtra", "city": "Mumbai", "zone": "West", "lat": 19.0760, "lon": 72.8777, "climate": "Tropical wet & dry", "deep_city": None, "drivers": ["Dense coastal concrete morphology", "High humidity amplifying heat index", "Loss of mangrove/wetland buffers"], "mitigations": ["Coastal mangrove & green corridor restoration", "High-albedo cool roofs", "Shaded transit walkways"]},
    {"id": "rj-jaipur", "state": "Rajasthan", "city": "Jaipur", "zone": "West", "lat": 26.9124, "lon": 75.7873, "climate": "Hot semi-arid", "deep_city": None, "drivers": ["High solar insolation", "Sparse urban tree cover", "Exposed stone & asphalt surfaces"], "mitigations": ["Drought-tolerant native street trees", "Reflective lime/cool roofs", "Shaded public plazas"]},
    {"id": "ga-panaji", "state": "Goa", "city": "Panaji", "zone": "West", "lat": 15.4909, "lon": 73.8278, "climate": "Tropical monsoon", "deep_city": None, "drivers": ["Coastal humidity", "Rapid peri-urban paving"], "mitigations": ["Permeable paving", "Riparian & estuarine buffers"]},
    {"id": "dn-silvassa", "state": "Dadra & Nagar Haveli and Daman & Diu", "city": "Daman", "zone": "West", "lat": 20.3974, "lon": 72.8328, "climate": "Tropical wet & dry", "deep_city": None, "drivers": ["Industrial estate roof heat", "Coastal humidity"], "mitigations": ["Industrial cool roofs", "Buffer greenbelts"]},

    # North
    {"id": "dl-delhi", "state": "NCT of Delhi", "city": "Delhi", "zone": "North", "lat": 28.6139, "lon": 77.2090, "climate": "Humid subtropical / semi-arid", "deep_city": "Delhi", "drivers": ["Dense built-up urban core", "Hot dry loo winds in pre-monsoon", "PM2.5/aerosol boundary-layer trapping"], "mitigations": ["Yamuna floodplain green corridors", "Cool & green roofs in dense wards", "Urban pocket parks & misting shelters"]},
    {"id": "hr-chandigarh", "state": "Haryana", "city": "Gurugram", "zone": "North", "lat": 28.4595, "lon": 77.0266, "climate": "Semi-arid", "deep_city": None, "drivers": ["Rapid commercial/glass-facade sprawl", "Loss of Aravalli scrub cover"], "mitigations": ["Aravalli green belt protection", "Reflective roofs & shaded parking"]},
    {"id": "pb-ludhiana", "state": "Punjab", "city": "Ludhiana", "zone": "North", "lat": 30.9010, "lon": 75.8573, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Industrial & dense residential heat", "High summer humidity during paddy season"], "mitigations": ["Canal-side green corridors", "Industrial cool roofs"]},
    {"id": "up-lucknow", "state": "Uttar Pradesh", "city": "Lucknow", "zone": "North", "lat": 26.8467, "lon": 80.9462, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Gangetic plain heatwaves", "Dense brick/concrete core", "Gomti riverfront encroachment"], "mitigations": ["Gomti riparian cooling corridors", "Avenue tree canopy", "Cool roofs in dense old city"]},
    {"id": "uk-dehradun", "state": "Uttarakhand", "city": "Dehradun", "zone": "North", "lat": 30.3165, "lon": 78.0322, "climate": "Humid subtropical valley", "deep_city": None, "drivers": ["Valley thermal trapping", "Urbanization of tea-estate/orchard land"], "mitigations": ["Preserve valley tree canopy", "Permeable stormwater drains"]},
    {"id": "hp-shimla", "state": "Himachal Pradesh", "city": "Shimla", "zone": "North", "lat": 31.1048, "lon": 77.1734, "climate": "Subtropical highland", "deep_city": None, "drivers": ["Slope concrete densification", "Reduced forest buffer"], "mitigations": ["Slope greening", "Low-impact permeable paths"]},
    {"id": "jk-srinagar", "state": "Jammu & Kashmir", "city": "Srinagar", "zone": "North", "lat": 34.0837, "lon": 74.7973, "climate": "Humid subtropical / alpine", "deep_city": None, "drivers": ["Summer valley warming", "Wetland & Dal Lake margin shrinkage"], "mitigations": ["Wetland & water-body restoration", "Chinar & native shade canopy"]},
    {"id": "la-leh", "state": "Ladakh", "city": "Leh", "zone": "North", "lat": 34.1526, "lon": 77.5771, "climate": "Cold desert", "deep_city": None, "drivers": ["High-altitude solar radiation", "Urban tarmac expansion"], "mitigations": ["Passive solar architecture", "Riparian willow/poplar belts"]},
    {"id": "ch-chandigarh", "state": "Chandigarh", "city": "Chandigarh", "zone": "North", "lat": 30.7333, "lon": 76.7794, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Sectoral asphalt roads", "Peripheral concrete expansion"], "mitigations": ["Sukhna & sector greenways maintenance", "Reflective road surfacing"]},

    # Central
    {"id": "mp-bhopal", "state": "Madhya Pradesh", "city": "Bhopal", "zone": "Central", "lat": 23.2599, "lon": 77.4126, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Deccan plateau peak insolation", "Urban sprawl away from Upper Lake"], "mitigations": ["Lakefront & catchment protection", "Cool roofs", "Neighborhood pocket parks"]},
    {"id": "cg-raipur", "state": "Chhattisgarh", "city": "Raipur", "zone": "Central", "lat": 21.2514, "lon": 81.6296, "climate": "Tropical wet & dry", "deep_city": None, "drivers": ["Industrial belt thermal emissions", "Loss of urban tanks (talabs)"], "mitigations": ["Urban tank restoration", "Industrial green buffers", "Cool roofs"]},

    # East
    {"id": "wb-kolkata", "state": "West Bengal", "city": "Kolkata", "zone": "East", "lat": 22.5726, "lon": 88.3639, "climate": "Tropical wet & dry", "deep_city": None, "drivers": ["Extreme wet-bulb / humid heat stress", "East Kolkata Wetlands pressure", "Dense masonry core"], "mitigations": ["Wetland conservation", "Canal-side shade trees", "Ventilated cool roofs"]},
    {"id": "br-patna", "state": "Bihar", "city": "Patna", "zone": "East", "lat": 25.5941, "lon": 85.1376, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Hot Gangetic pre-monsoon air", "Low urban tree canopy", "High population density"], "mitigations": ["Ganga riverfront greening", "Heat-action cooling shelters", "Cool roofs on schools & clinics"]},
    {"id": "jh-ranchi", "state": "Jharkhand", "city": "Ranchi", "zone": "East", "lat": 23.3441, "lon": 85.3096, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Plateau deforestation", "Rapid concrete infill"], "mitigations": ["Urban forest patches", "Permeable pavements"]},
    {"id": "od-bhubaneswar", "state": "Odisha", "city": "Bhubaneswar", "zone": "East", "lat": 20.2961, "lon": 85.8245, "climate": "Tropical savanna", "deep_city": None, "drivers": ["Coastal humidity + pre-monsoon heatwaves", "Paved arterial corridors"], "mitigations": ["Cyclone-resilient native street trees", "Cool roofs", "Water-retention parks"]},

    # South
    {"id": "tg-hyderabad", "state": "Telangana", "city": "Hyderabad", "zone": "South", "lat": 17.3850, "lon": 78.4867, "climate": "Tropical wet & dry", "deep_city": "Hyderabad", "drivers": ["Granite/rocky plateau heat retention", "Rapid IT-corridor concrete expansion", "Lake shrinkage"], "mitigations": ["Hussain Sagar & urban lake restoration", "Cool roofs in dense corridors", "Green transit corridors"]},
    {"id": "ka-bengaluru", "state": "Karnataka", "city": "Bengaluru", "zone": "South", "lat": 12.9716, "lon": 77.5946, "climate": "Tropical savanna", "deep_city": None, "drivers": ["Loss of lake-chain & avenue trees", "Impervious tech-park roofs"], "mitigations": ["Rajakaluve & lake-chain greenways", "Green roofs", "Permeable sidewalks"]},
    {"id": "tn-chennai", "state": "Tamil Nadu", "city": "Chennai", "zone": "South", "lat": 13.0827, "lon": 80.2707, "climate": "Tropical wet & dry", "deep_city": None, "drivers": ["High coastal humidity + heat", "Dense asphalt & concrete", "Reduced marshland cooling"], "mitigations": ["Pallikaranai & coastal wetland protection", "Cool roofs", "Shaded bus corridors"]},
    {"id": "kl-kochi", "state": "Kerala", "city": "Kochi", "zone": "South", "lat": 9.9312, "lon": 76.2673, "climate": "Tropical monsoon", "deep_city": None, "drivers": ["High year-round humidity", "Backwater margin paving"], "mitigations": ["Backwater mangrove buffers", "Ventilated shaded streets"]},
    {"id": "ap-vijayawada", "state": "Andhra Pradesh", "city": "Vijayawada", "zone": "South", "lat": 16.5062, "lon": 80.6480, "climate": "Tropical wet & dry", "deep_city": None, "drivers": ["Krishna basin peak summer heat", "Dense commercial roofs"], "mitigations": ["Canal & riverfront greening", "Reflective cool roofs"]},
    {"id": "py-puducherry", "state": "Puducherry", "city": "Puducherry", "zone": "South", "lat": 11.9416, "lon": 79.8083, "climate": "Tropical wet & dry", "deep_city": None, "drivers": ["Coastal humidity", "Urban tarmac heating"], "mitigations": ["Boulevard shade canopy", "Permeable paving"]},
    {"id": "an-portblair", "state": "Andaman & Nicobar Islands", "city": "Sri Vijaya Puram", "zone": "South", "lat": 11.6234, "lon": 92.7265, "climate": "Tropical monsoon", "deep_city": None, "drivers": ["Marine humidity", "Port/town paved surfaces"], "mitigations": ["Coastal tree buffers", "High-albedo roofs"]},
    {"id": "ld-kavaratti", "state": "Lakshadweep", "city": "Kavaratti", "zone": "South", "lat": 10.5669, "lon": 72.6420, "climate": "Tropical monsoon", "deep_city": None, "drivers": ["Marine humidity", "Limited land area"], "mitigations": ["Coral-safe coastal vegetation", "Light-colored roofs"]},

    # Northeast
    {"id": "as-guwahati", "state": "Assam", "city": "Guwahati", "zone": "Northeast", "lat": 26.1445, "lon": 91.7362, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Brahmaputra valley humidity", "Hill-slope & wetland encroachment"], "mitigations": ["Deepor Beel wetland protection", "Bamboo & native shade corridors"]},
    {"id": "sk-gangtok", "state": "Sikkim", "city": "Gangtok", "zone": "Northeast", "lat": 27.3314, "lon": 88.6138, "climate": "Subtropical highland", "deep_city": None, "drivers": ["Dense hillside concrete", "Warming mountain summers"], "mitigations": ["Slope greening", "Permeable walkways"]},
    {"id": "ml-shillong", "state": "Meghalaya", "city": "Shillong", "zone": "Northeast", "lat": 25.5788, "lon": 91.8933, "climate": "Subtropical highland", "deep_city": None, "drivers": ["Urban road paving", "Pine forest fragmentation"], "mitigations": ["Urban forest conservation", "Green roofs"]},
    {"id": "mn-imphal", "state": "Manipur", "city": "Imphal", "zone": "Northeast", "lat": 24.8170, "lon": 93.9368, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Valley floor urbanization", "Wetland reduction"], "mitigations": ["Wetland restoration", "Riparian tree belts"]},
    {"id": "mz-aizawl", "state": "Mizoram", "city": "Aizawl", "zone": "Northeast", "lat": 23.7271, "lon": 92.7176, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Ridge-top concrete density", "High solar exposure on ridges"], "mitigations": ["Cool roofs", "Hillside green buffers"]},
    {"id": "nl-kohima", "state": "Nagaland", "city": "Kohima", "zone": "Northeast", "lat": 25.6751, "lon": 94.1086, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Ridge urbanization", "Reduced tree cover"], "mitigations": ["Community green corridors", "Permeable surfaces"]},
    {"id": "tr-agartala", "state": "Tripura", "city": "Agartala", "zone": "Northeast", "lat": 23.8315, "lon": 91.2868, "climate": "Tropical savanna", "deep_city": None, "drivers": ["High summer humidity", "Lowland urban paving"], "mitigations": ["Urban water-body buffers", "Shade trees"]},
    {"id": "ar-itanagar", "state": "Arunachal Pradesh", "city": "Itanagar", "zone": "Northeast", "lat": 27.0844, "lon": 93.6053, "climate": "Humid subtropical", "deep_city": None, "drivers": ["Valley floor concrete expansion", "Humidity"], "mitigations": ["Forest-edge buffers", "Permeable paving"]},
]


def _classify_heat_stress(apparent_c: float | None) -> str:
    if apparent_c is None:
        return "Unavailable"
    if apparent_c >= 41.0:
        return "Extreme Caution"
    if apparent_c >= 35.0:
        return "Elevated"
    if apparent_c >= 28.0:
        return "Moderate"
    return "Normal"


def _fetch_open_meteo_batch() -> tuple[list[dict[str, Any]] | None, str | None]:
    lats = ",".join(str(r["lat"]) for r in INDIA_REGIONS)
    lons = ",".join(str(r["lon"]) for r in INDIA_REGIONS)
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lats}&longitude={lons}"
        "&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,shortwave_radiation"
        "&timezone=Asia%2FKolkata"
    )
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, dict):
                return [data], None
            if isinstance(data, list):
                return data, None
            return None, "Unexpected Open-Meteo response shape."
    except Exception as exc:
        logger.warning("Open-Meteo Pan-India batch fetch failed: %s", exc)
        return None, str(exc)


def get_india_regions(force_refresh: bool = False) -> dict[str, Any]:
    """Return all 36 Indian States/UTs with live Open-Meteo atmospheric telemetry and satellite coverage status."""
    now = time.monotonic()
    if not force_refresh and _CACHE["payload"] is not None and (now - _CACHE["timestamp"]) < _CACHE_TTL_SECONDS:
        return _CACHE["payload"]

    weather_rows, weather_error = _fetch_open_meteo_batch()
    retrieved_at = datetime.now(timezone.utc).isoformat()
    regions_out: list[dict[str, Any]] = []

    for idx, base in enumerate(INDIA_REGIONS):
        w = weather_rows[idx] if (weather_rows and idx < len(weather_rows)) else None
        current = (w or {}).get("current") or {}
        temp_2m = current.get("temperature_2m")
        apparent = current.get("apparent_temperature")
        humidity = current.get("relative_humidity_2m")
        wind = current.get("wind_speed_10m")
        radiation = current.get("shortwave_radiation")
        obs_time = current.get("time")

        regions_out.append({
            **base,
            "satellite_status": "analysis_ready" if _has_raster(base) else "on_demand_earth_engine",
            "weather_status": "available" if temp_2m is not None else "unavailable",
            "temperature_2m_c": temp_2m,
            "apparent_temperature_c": apparent,
            "relative_humidity_pct": humidity,
            "wind_speed_kmh": wind,
            "shortwave_radiation_wm2": radiation,
            "heat_stress": _classify_heat_stress(apparent),
            "observation_time": obs_time,
        })

    zones = sorted({r["zone"] for r in regions_out})
    available_weather = sum(1 for r in regions_out if r["weather_status"] == "available")
    deep_satellite = sum(1 for r in regions_out if r["satellite_status"] == "analysis_ready")

    payload = {
        "country": "India",
        "total_regions": len(regions_out),
        "zones": zones,
        "summary": {
            "weather_available_count": available_weather,
            "landsat_analysis_ready_count": deep_satellite,
            "on_demand_regions_count": len(regions_out) - deep_satellite,
        },
        "provenance": {
            "weather_source": "Open-Meteo Atmospheric Forecast/Analysis API (2m air temperature, not satellite LST)",
            "satellite_source": "USGS Landsat 8/9 Collection 2 Level-2 via Google Earth Engine",
            "retrieved_at": retrieved_at,
            "weather_error": weather_error,
        },
        "regions": regions_out,
    }
    if available_weather > 0:
        _CACHE["timestamp"] = now
        _CACHE["payload"] = payload
    return payload


def find_india_region(city_name: str) -> dict[str, Any] | None:
    target = city_name.strip().lower()
    for r in INDIA_REGIONS:
        if r["city"].lower() == target or r["id"].lower() == target or r["state"].lower() == target:
            return r
    return None


def _fetch_open_meteo_with_retry(url: str, timeout: float = 12.0) -> tuple[Any, str | None]:
    last_err: str | None = None
    for attempt in range(2):
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.get(url)
                resp.raise_for_status()
                return resp.json(), None
        except Exception as exc:
            last_err = str(exc)
            time.sleep(0.35 * (attempt + 1))
    return None, last_err


def _fetch_openaq_nearby(lat: float, lon: float) -> dict[str, Any]:
    api_key = os.getenv("OPENAQ_API_KEY", "").strip()
    if not api_key:
        return {"status": "unavailable", "reason": "OPENAQ_API_KEY not configured in .env.", "stations": []}
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.get(
                "https://api.openaq.org/v3/locations",
                params={"coordinates": f"{lat},{lon}", "radius": 25000, "limit": 5},
                headers={"X-API-Key": api_key},
            )
            resp.raise_for_status()
            results = resp.json().get("results") or []
            stations = [
                {
                    "id": item.get("id"),
                    "name": item.get("name") or "Monitoring Station",
                    "locality": item.get("locality"),
                    "distance_m": item.get("distance"),
                    "parameters": [
                        p.get("parameter", {}).get("name")
                        for p in (item.get("sensors") or [])
                        if p.get("parameter", {}).get("name")
                    ][:5],
                }
                for item in results
            ]
            return {"status": "available" if stations else "unavailable", "source": "OpenAQ v3", "stations": stations}
    except Exception as exc:
        return {"status": "unavailable", "reason": str(exc), "stations": []}


# A dashboard and several tasks may all need the same uncached weather.
# Only one caller per supported city fetches it. Others recheck the cache.
from threading import Lock
_CITY_FETCH_LOCKS = {r["city"]: Lock() for r in INDIA_REGIONS}


def get_india_city_workspace(city_name: str, force_refresh: bool = False) -> dict[str, Any]:
    region = find_india_region(city_name)
    if not region:
        raise ValueError(f"Unknown Indian regional city: {city_name}")
    with _CITY_FETCH_LOCKS[region["city"]]:
        return _load_city_workspace(region["city"], force_refresh)


def _load_city_workspace(city_name: str, force_refresh: bool = False) -> dict[str, Any]:
    """Return full real-time atmospheric map, 5-sector hotspot screening, OpenAQ, GEE Landsat status, drivers, risk, optimization & RAG context for any Indian State/UT main city."""
    region = find_india_region(city_name)
    if not region:
        raise ValueError(f"Unknown Indian regional city: {city_name}")

    cache_key = region["city"].lower()
    now = time.monotonic()
    if not force_refresh and cache_key in _CITY_CACHE:
        ts, cached_ws = _CITY_CACHE[cache_key]
        if (now - ts) < _CITY_CACHE_TTL_SECONDS:
            return cached_ws

    lat0, lon0 = float(region["lat"]), float(region["lon"])
    sectors_meta = [
        {"id": "center", "name": f"{region['city']} Core", "lat": lat0, "lon": lon0},
        {"id": "north", "name": f"{region['city']} North", "lat": round(lat0 + 0.045, 4), "lon": lon0},
        {"id": "south", "name": f"{region['city']} South", "lat": round(lat0 - 0.045, 4), "lon": lon0},
        {"id": "east", "name": f"{region['city']} East", "lat": lat0, "lon": round(lon0 + 0.045, 4)},
        {"id": "west", "name": f"{region['city']} West", "lat": lat0, "lon": round(lon0 - 0.045, 4)},
    ]

    from .people_risk import points, screen
    lats = ",".join(str(y) for y, x in points(region))
    lons = ",".join(str(x) for y, x in points(region))
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lats}&longitude={lons}"
        "&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,shortwave_radiation"
        "&hourly=temperature_2m,apparent_temperature"
        "&daily=temperature_2m_max,temperature_2m_min,apparent_temperature_max"
        "&forecast_days=7&timezone=Asia%2FKolkata"
    )

    data, weather_error = _fetch_open_meteo_with_retry(url, timeout=12.0)
    rows: list[dict[str, Any]] = []
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = [data]

    # Single-coordinate fallback if multi-coordinate Open-Meteo call failed
    if not rows:
        fallback_url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={lat0}&longitude={lon0}"
            "&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,shortwave_radiation"
            "&hourly=temperature_2m,apparent_temperature"
            "&daily=temperature_2m_max,temperature_2m_min,apparent_temperature_max"
            "&forecast_days=7&timezone=Asia%2FKolkata"
        )
        fb_data, fb_err = _fetch_open_meteo_with_retry(fallback_url, timeout=12.0)
        if isinstance(fb_data, dict) and fb_data.get("current"):
            rows = [fb_data]
            weather_error = None
        elif fb_err:
            weather_error = fb_err

    sectors: list[dict[str, Any]] = []
    for idx, sec in enumerate(sectors_meta):
        cur = (rows[idx].get("current") if idx < len(rows) else None) or {}
        t2m = cur.get("temperature_2m")
        app_t = cur.get("apparent_temperature")
        sectors.append({
            **sec,
            "temperature_2m_c": t2m,
            "apparent_temperature_c": app_t,
            "relative_humidity_pct": cur.get("relative_humidity_2m"),
            "wind_speed_kmh": cur.get("wind_speed_10m"),
            "shortwave_radiation_wm2": cur.get("shortwave_radiation"),
            "heat_stress": _classify_heat_stress(app_t),
            "observation_time": cur.get("time"),
        })

    valid_temps = [s["apparent_temperature_c"] for s in sectors if s["apparent_temperature_c"] is not None]
    mean_app = sum(valid_temps) / len(valid_temps) if valid_temps else None
    for s in sectors:
        if s["apparent_temperature_c"] is not None and mean_app is not None:
            s["is_hotspot"] = s["apparent_temperature_c"] >= mean_app
        else:
            s["is_hotspot"] = False

    core_row = rows[0] if rows else {}
    hourly = core_row.get("hourly") or {}
    daily = core_row.get("daily") or {}

    hourly_series = [
        {"time": t, "temperature_2m_c": t2, "apparent_temperature_c": ap}
        for t, t2, ap in zip(
            (hourly.get("time") or [])[:24],
            (hourly.get("temperature_2m") or [])[:24],
            (hourly.get("apparent_temperature") or [])[:24],
        )
    ]
    daily_series = [
        {"date": d, "temp_max_c": tmax, "temp_min_c": tmin, "apparent_max_c": amax}
        for d, tmax, tmin, amax in zip(
            (daily.get("time") or [])[:5],
            (daily.get("temperature_2m_max") or [])[:5],
            (daily.get("temperature_2m_min") or [])[:5],
            (daily.get("apparent_temperature_max") or [])[:5],
        )
    ]

    openaq = _fetch_openaq_nearby(lat0, lon0)
    core = sectors[0]
    optimization_plan = [
        {
            "rank": 1,
            "intervention": region["mitigations"][0] if region["mitigations"] else "Cool roofs",
            "target_sector": sectors[0]["name"],
            "constraints": "Existing roof/corridor footprint; no protected-area overlap; no financial budget cap",
            "estimated_cooling_c": "0.8 – 1.9 °C (hypothetical sensitivity)",
        },
        {
            "rank": 2,
            "intervention": region["mitigations"][1] if len(region["mitigations"]) > 1 else "Urban tree canopy",
            "target_sector": sectors[1]["name"],
            "constraints": "Available public right-of-way & municipal water availability",
            "estimated_cooling_c": "0.6 – 1.6 °C (hypothetical sensitivity)",
        },
        {
            "rank": 3,
            "intervention": region["mitigations"][2] if len(region["mitigations"]) > 2 else "Permeable pavements",
            "target_sector": sectors[2]["name"],
            "constraints": "Non-arterial paved surface compatibility",
            "estimated_cooling_c": "0.4 – 1.1 °C (hypothetical sensitivity)",
        },
    ]

    result = {
        "people_risk": screen(region, rows),
        "city": region["city"],
        "state": region["state"],
        "zone": region["zone"],
        "climate": region["climate"],
        "deep_city": region["deep_city"],
        "center": {"lat": lat0, "lon": lon0},
        "satellite_monitoring": {
            "status": "analysis_ready" if _has_raster(region) else "on_demand_earth_engine",
            "source": "USGS Landsat 8/9 Collection 2 Level-2 + Sentinel-2 L2A via Google Earth Engine",
            "earth_engine_configured": bool(os.getenv("EARTH_ENGINE_PROJECT", "").strip()),
            "note": (
                f"A QA-masked Landsat 8/9 study-area composite is cached for {region['city']}."
                if _has_raster(region)
                else f"{region['city']} uses live Open-Meteo 2m atmospheric telemetry & OpenAQ v3; 30m Landsat 8/9 raster ingestion can be triggered on-demand via Google Earth Engine."
            ),
        },
        "air_quality": openaq,
        "realtime_map": {
            "source": "Open-Meteo Atmospheric API (2m air temperature, not satellite LST)",
            "weather_error": weather_error,
            "core": core,
            "sectors": sectors,
        },
        "heat_prediction": {
            "kind": "forecast",
            "source": "Open-Meteo 24h & 5-day Atmospheric Forecast",
            "hourly_24h": hourly_series,
            "daily_5d": daily_series,
        },
        "environmental_drivers": {
            "climate_zone": region["climate"],
            "drivers": region["drivers"],
            "indicators": ["NDVI vegetation proxy", "NDBI built-up proxy", "Surface water proximity", "Solar shortwave radiation", "Relative humidity"],
        },
        "heat_risk": {
            "methodology": "Screening index: Hazard (Open-Meteo apparent temp) × Urban Exposure × Vulnerability (census/ward layer pending for non-core cities)",
            "hazard_level": core["heat_stress"],
            "apparent_temperature_c": core["apparent_temperature_c"],
            "limitations": [
                "Atmospheric 2m screening is distinct from clinical heat-health risk and 30m satellite LST.",
                "Ward-level demographic vulnerability requires municipal census/WorldPop clipping." if not region["deep_city"] else "WorldPop 2020 demographic screening available in Deep Mode/Observed Analysis.",
            ],
        },
        "geospatial_optimization": {
            "solver_framework": "Physical-constraint suitability ranking (no financial budget constraint)",
            "recommendations": optimization_plan,
        },
        "mitigations": region["mitigations"],
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }
    if core["temperature_2m_c"] is not None:
        _CITY_CACHE[cache_key] = (now, result)
    return result


def _has_raster(region):
    from app.services.landsat import _cache_dir
    import re
    if region["deep_city"]:
        return True
    key = _load_india_products_index().get(region["city"].lower(), "")
    return bool(re.fullmatch("[a-f0-9]{64}", key) and (_cache_dir()/f"{key}.tif").is_file())


def _india_products_index_path():
    from app.services.landsat import _cache_dir
    return _cache_dir() / "india_city_products.json"


def _load_india_products_index() -> dict[str, str]:
    import json
    path = _india_products_index_path()
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_india_product(city_name: str, product_id: str) -> None:
    import json
    idx = _load_india_products_index()
    # A core refresh must never silently shrink a municipal default.
    from app.services.landsat import _cache_dir
    import re

    def municipal(key):
        if not key or not re.fullmatch("[a-f0-9]{64}", key):
            return False
        meta = _cache_dir() / f"{key}.json"
        return meta.exists() and json.loads(meta.read_text(encoding="utf8")).get("municipal_source")

    if municipal(idx.get(city_name.lower())) and not municipal(product_id):
        return
    idx[city_name.lower()] = product_id
    from uuid import uuid4
    path = _india_products_index_path()
    tmp = path.with_suffix(f".{uuid4().hex}.tmp")
    tmp.write_text(json.dumps(idx, indent=2), encoding="utf-8")
    tmp.replace(path)


def ingest_india_city_landsat(city_name: str) -> dict[str, Any]:
    """Trigger live Google Earth Engine Landsat 8/9 30m ingestion for any Indian State/UT main city."""
    region = find_india_region(city_name)
    if not region:
        raise ValueError(f"Unknown Indian regional city: {city_name}")
    project = os.getenv("EARTH_ENGINE_PROJECT", "").strip()
    if not project:
        raise ValueError("EARTH_ENGINE_PROJECT is not configured in .env.")

    lat0, lon0 = float(region["lat"]), float(region["lon"])
    delta = 0.045
    boundary = {
        "type": "Polygon",
        "coordinates": [[
            [lon0 - delta, lat0 - delta],
            [lon0 + delta, lat0 - delta],
            [lon0 + delta, lat0 + delta],
            [lon0 - delta, lat0 + delta],
            [lon0 - delta, lat0 - delta],
        ]],
    }
    end_dt = datetime.now(timezone.utc).date()
    start_dt = end_dt - timedelta(days=180)

    from app.services.landsat import process_landsat
    asset = process_landsat(
        boundary=boundary,
        start=start_dt.isoformat(),
        end=end_dt.isoformat(),
        project=project,
    )
    pid = asset.get("cache", {}).get("key") or asset.get("cache_key") or asset.get("product_id")
    if pid:
        _save_india_product(region["city"], pid)
    return {
        "city": region["city"],
        "state": region["state"],
        "status": "ingested",
        "source": "USGS Landsat 8/9 Collection 2 Level-2 via Google Earth Engine",
        "product_id": pid,
        "statistics": asset.get("statistics"),
        "scene_count": asset.get("scene_count"),
        "latest_valid_acquisition": asset.get("latest_valid_acquisition"),
    }


def _call_groq_rag(city: str, question: str, sources: list[dict[str, str]]) -> tuple[str | None, str]:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
    if not api_key:
        return None, "local-rag"
    context_text = "\n".join(f"[{s['id']}] {s['title']}: {s['snippet']}" for s in sources)
    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "temperature": 0.2,
                    "max_tokens": 280,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are Heatwise Urban Climate AI. Answer strictly using the provided retrieved sources "
                                "and cite source IDs like [SRC-1], [SRC-2]. Never invent temperatures or measurements."
                            ),
                        },
                        {
                            "role": "user",
                            "content": f"City: {city}\n\nRetrieved Sources:\n{context_text}\n\nQuestion: {question}",
                        },
                    ],
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"].strip()
            return content, f"groq:{model}"
    except Exception as exc:
        logger.warning("Groq RAG call failed, falling back to deterministic RAG: %s", exc)
        return None, "local-rag"


def ask_india_city_rag(city_name: str, question: str) -> dict[str, Any]:
    """Grounded RAG Q&A over live Open-Meteo telemetry, regional drivers, heat risk, and mitigation evidence."""
    ws = get_india_city_workspace(city_name)
    core = ws["realtime_map"]["core"]
    sources = [
        {
            "id": "SRC-1",
            "title": f"Open-Meteo Live Telemetry ({ws['city']}, {ws['state']})",
            "snippet": (
                f"2m air temp: {core['temperature_2m_c']} °C, apparent temp: {core['apparent_temperature_c']} °C, "
                f"humidity: {core['relative_humidity_pct']}%, wind: {core['wind_speed_kmh']} km/h, "
                f"solar radiation: {core['shortwave_radiation_wm2']} W/m² (heat stress: {core['heat_stress']})."
            ),
        },
        {
            "id": "SRC-2",
            "title": f"Environmental Drivers ({ws['climate']})",
            "snippet": "; ".join(ws["environmental_drivers"]["drivers"]),
        },
        {
            "id": "SRC-3",
            "title": "Satellite & Vulnerability Screening Status",
            "snippet": ws["satellite_monitoring"]["note"],
        },
        {
            "id": "SRC-4",
            "title": "Physical-Constraint Mitigation & Optimization Plan",
            "snippet": "; ".join(
                f"Rank {r['rank']}: {r['intervention']} at {r['target_sector']} ({r['estimated_cooling_c']})"
                for r in ws["geospatial_optimization"]["recommendations"]
            ),
        },
    ]

    q_lower = question.lower()
    llm_answer, provider_used = _call_groq_rag(ws["city"], question, sources)
    if llm_answer:
        focus = llm_answer
    else:
        hotspots = [s["name"] for s in ws["realtime_map"].get("sectors", []) if s.get("is_hotspot")]
        hotspot_text = (
            f" The hottest spots right now include {', '.join(hotspots[:3])}."
            if hotspots
            else ""
        )
        top_recs = "; ".join(
            f"{r['intervention']} in {r['target_sector']} ({r['estimated_cooling_c']})"
            for r in ws["geospatial_optimization"]["recommendations"][:3]
        )
        current_line = (
            f"Right now in {ws['city']}, {ws['state']}, the air temperature is {core['temperature_2m_c']} °C "
            f"(feels like {core['apparent_temperature_c']} °C, humidity {core['relative_humidity_pct']}%, "
            f"heat stress: {core['heat_stress']}).{hotspot_text}"
        )
        if any(k in q_lower for k in ("mitigat", "cool", "tree", "roof", "plan", "optim", "what should", "best")):
            focus = (
                f"{current_line} "
                f"The most effective cooling steps for {ws['city']} are: {top_recs}. "
                f"These target the city's main heat drivers: {sources[1]['snippet']}."
            )
        elif any(k in q_lower for k in ("risk", "vulnerab", "who", "expos", "area", "first")):
            focus = (
                f"{current_line} "
                f"{sources[2]['snippet']} "
                f"Priority cooling actions to protect these areas: {top_recs}."
            )
        else:
            focus = (
                f"{current_line} "
                f"{ws['city']} ({ws['climate']}) heats up mainly due to: {sources[1]['snippet']}. "
                f"Top recommended cooling actions: {top_recs}."
            )

    return {
        "city": ws["city"],
        "state": ws["state"],
        "question": question,
        "answer": focus,
        "provider": provider_used,
        "sources": sources,
        "grounded": True,
        "retrieved_at": ws["retrieved_at"],
    }


_SEASON_WINDOWS: dict[str, tuple[str, str, str]] = {
    "summer": ("Summer (Mar–May 2025)", "2025-03-01", "2025-05-31"),
    "monsoon": ("Monsoon (Jun–Sep 2025)", "2025-06-01", "2025-09-30"),
    "post_monsoon": ("Post-Monsoon (Oct–Nov 2025)", "2025-10-01", "2025-11-30"),
    "winter": ("Winter (Dec 2024–Feb 2025)", "2024-12-01", "2025-02-28"),
}
_SEASON_CACHE: dict[tuple[str, str], tuple[float, dict[str, Any]]] = {}


def _fetch_seasonal_archive(lat: float, lon: float, season_key: str) -> dict[str, Any]:
    if season_key not in _SEASON_WINDOWS:
        return {"season": "latest", "label": "Latest / Current", "mean_max_c": None, "peak_c": None, "source": "Open-Meteo Live"}
    ck = (f"{lat:.3f},{lon:.3f}", season_key)
    now = time.monotonic()
    if ck in _SEASON_CACHE and (now - _SEASON_CACHE[ck][0]) < 3600:
        return _SEASON_CACHE[ck][1]
    label, start_d, end_d = _SEASON_WINDOWS[season_key]
    url = (
        "https://archive-api.open-meteo.com/v1/archive"
        f"?latitude={lat}&longitude={lon}&start_date={start_d}&end_date={end_d}"
        "&daily=temperature_2m_max,apparent_temperature_max&timezone=Asia%2FKolkata"
    )
    data, err = _fetch_open_meteo_with_retry(url, timeout=10.0)
    daily = (data or {}).get("daily") or {}
    maxes = [v for v in (daily.get("temperature_2m_max") or []) if v is not None]
    app_maxes = [v for v in (daily.get("apparent_temperature_max") or []) if v is not None]
    out = {
        "season": season_key,
        "label": label,
        "mean_max_c": round(sum(maxes) / len(maxes), 2) if maxes else None,
        "peak_c": round(max(maxes), 2) if maxes else None,
        "mean_apparent_max_c": round(sum(app_maxes) / len(app_maxes), 2) if app_maxes else None,
        "days": len(maxes),
        "source": "Open-Meteo ERA5 Historical Archive",
        "error": err,
    }
    if maxes:
        _SEASON_CACHE[ck] = (now, out)
    return out


def _classify_thermal_band(temp_c: float | None, mean_c: float | None) -> str:
    if temp_c is None or mean_c is None:
        return "moderate"
    diff = temp_c - mean_c
    if diff >= 1.2 or temp_c >= 40.0:
        return "extreme"
    if diff >= 0.2 or temp_c >= 33.0:
        return "hot"
    if diff >= -0.6:
        return "moderate"
    return "cool"


def cached_map(city_name, product=None):
    """Local imagery never waits on weather, geocoding or air-quality services."""
    region = find_india_region(city_name)
    if not region:
        raise ValueError("Unknown city")
    lat0, lon0 = region["lat"], region["lon"]
    landsat_payload: dict[str, Any] | None = None
    try:
        from app.services.observations import analyze as analyze_landsat
        obs = analyze_landsat(region["city"], product, map_only=True)
        all_features = obs.get("hotspots", {}).get("features", [])
        ranked_hotspots = sorted(
            all_features,
            key=lambda f: (f["properties"].get("max_c") or 0, f["properties"].get("area_km2") or 0),
            reverse=True,
        )
        threshold_c = obs.get("hotspot_threshold_c") or 40.0

        def _severity(max_c: float) -> str:
            if max_c >= threshold_c + 6.0:
                return "Extreme"
            if max_c >= threshold_c + 2.5:
                return "High"
            return "Moderate"

        def _centroid(geom: dict[str, Any]) -> tuple[float, float]:
            try:
                from shapely.geometry import shape
                c = shape(geom).centroid
                return round(c.y, 5), round(c.x, 5)
            except Exception:
                return lat0, lon0

        landsat_payload = {
            "available": True,
            "lst_overlay": obs["lst_overlay"],
            "outline_source": obs.get("outline_source"),
            "footprints": obs.get("footprints", {}),
            "municipal_source": obs.get("municipal_source"),
            "product_id": obs.get("product_id"),
            "period": obs.get("period"),
            "latest_valid_acquisition": obs.get("latest_valid_acquisition"),
            "scene_count": obs.get("scene_count"),
            "coverage_pct": obs.get("coverage_pct"),
            "statistics": obs.get("statistics"),
            "hotspot_threshold_c": threshold_c,
            "hotspot_area_km2": obs.get("hotspot_area_km2"),
            "total_hotspot_count": len(all_features),
            "provenance": obs.get("provenance"),
            "methodology": obs.get("methodology"),
            "limitations": obs.get("limitations", []),
            "layers": obs.get("layers", []),
            "history": obs.get("history", []),
            "raster_url": f"/api/india/city/raster.png?city={region['city']}&product={obs.get('product_id')}",
            "ranked_hotspots": [
                {
                    "rank": i + 1,
                    "id": f["properties"]["id"],
                    "severity": _severity(float(f["properties"].get("max_c") or 0)),
                    "area_km2": f["properties"]["area_km2"],
                    "mean_c": f["properties"]["mean_c"],
                    "max_c": f["properties"]["max_c"],
                    "centroid": _centroid(f["geometry"]),
                    "geometry": f["geometry"],
                }
                for i, f in enumerate(ranked_hotspots[:25])
            ],
            "drivers": obs.get("drivers", []),
        }
    except Exception as exc:
        from fastapi import HTTPException
        if not isinstance(exc, HTTPException) or exc.status_code != 409:
            raise
        logger.info("No usable cached LST for %s", region["city"])

    return {"city":region["city"], "landsat":landsat_payload}


def get_india_city_thermal_map(city_name: str, season: str = "latest", product: str | None = None, include_raster=True) -> dict[str, Any]:
    """Return full Thermal Intelligence Map payload (LST/thermal grid, ranked hotspots, environmental layers, seasonal comparison) for any of the 36 cities."""
    region = find_india_region(city_name)
    if not region:
        raise ValueError(f"Unknown Indian regional city: {city_name}")

    lat0, lon0 = float(region["lat"]), float(region["lon"])
    ws = get_india_city_workspace(region["city"])
    seasonal_info = _fetch_seasonal_archive(lat0, lon0, season.lower())

    landsat_payload = cached_map(region["city"],product)["landsat"] if include_raster else None

    # Build 3x3 neighborhood thermal & environmental grid around city center
    offsets = [
        ("core", f"{region['city']} Core", 0.0, 0.0, "Dense Urban Core"),
        ("north", f"{region['city']} North", 0.045, 0.0, "Mixed Residential / Arterial"),
        ("south", f"{region['city']} South", -0.045, 0.0, "Urban / Peri-urban"),
        ("east", f"{region['city']} East", 0.0, 0.045, "Industrial / Commercial"),
        ("west", f"{region['city']} West", 0.0, -0.045, "Residential / Green Buffer"),
        ("ne", f"{region['city']} North-East", 0.038, 0.038, "Developing Corridor"),
        ("nw", f"{region['city']} North-West", 0.038, -0.038, "Suburban / Vegetation"),
        ("se", f"{region['city']} South-East", -0.038, 0.038, "High-Density Zone"),
        ("sw", f"{region['city']} South-West", -0.038, -0.038, "Water / Open Land"),
    ]
    lats = ",".join(str(round(lat0 + dlat, 4)) for _, _, dlat, _, _ in offsets)
    lons = ",".join(str(round(lon0 + dlon, 4)) for _, _, _, dlon, _ in offsets)
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lats}&longitude={lons}"
        "&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,shortwave_radiation"
        "&timezone=Asia%2FKolkata"
    )
    grid_data, _ = _fetch_open_meteo_with_retry(url, timeout=10.0)
    grid_rows = grid_data if isinstance(grid_data, list) else ([grid_data] if isinstance(grid_data, dict) else [])

    # Apply seasonal offset when comparing historical season vs current live
    live_core_t = ws["realtime_map"]["core"].get("temperature_2m_c")
    season_delta = 0.0
    if seasonal_info.get("mean_max_c") is not None and live_core_t is not None and season.lower() != "latest":
        season_delta = seasonal_info["mean_max_c"] - live_core_t

    cells: list[dict[str, Any]] = []
    for idx, (cid, cname, dlat, dlon, land_use) in enumerate(offsets):
        cur = (grid_rows[idx].get("current") if idx < len(grid_rows) else None) or {}
        t2m = cur.get("temperature_2m")
        if t2m is None:
            t2m = live_core_t
        adj_t = round(t2m + season_delta, 2) if t2m is not None else None
        cells.append({
            "id": cid,
            "name": cname,
            "lat": round(lat0 + dlat, 4),
            "lon": round(lon0 + dlon, 4),
            "land_use": land_use,
            "temperature_c": adj_t,
            "apparent_c": cur.get("apparent_temperature"),
            "humidity_pct": cur.get("relative_humidity_2m"),
            "wind_kmh": cur.get("wind_speed_10m"),
            "radiation_wm2": cur.get("shortwave_radiation"),
        })

    valid_vals = [c["temperature_c"] for c in cells if c["temperature_c"] is not None]
    mean_t = (sum(valid_vals) / len(valid_vals)) if valid_vals else None
    for c in cells:
        c["band"] = _classify_thermal_band(c["temperature_c"], mean_t)
        c["is_hotspot"] = c["band"] in ("hot", "extreme")

    ranked_grid_hotspots = sorted(
        [c for c in cells if c["is_hotspot"]],
        key=lambda c: c["temperature_c"] or -999,
        reverse=True,
    )
    for idx, h in enumerate(ranked_grid_hotspots):
        h["rank"] = idx + 1

    return {
        "city": region["city"],
        "state": region["state"],
        "zone": region["zone"],
        "climate": region["climate"],
        "center": {"lat": lat0, "lon": lon0},
        "season": seasonal_info,
        "season_delta_c": round(season_delta, 2),
        "landsat": landsat_payload,
        "neighborhood_grid": cells,
        "ranked_hotspots": ranked_grid_hotspots,
        "mean_temperature_c": round(mean_t, 2) if mean_t is not None else None,
        "available_layers": [
            {"id": "lst", "label": "Land Surface / Thermal Heat (LST)", "unit": "°C"},
            {"id": "ndvi", "label": "Vegetation Index (NDVI)", "unit": "index"},
            {"id": "ndbi", "label": "Built-up Intensity (NDBI)", "unit": "index"},
            {"id": "ndwi", "label": "Water / Moisture (NDWI)", "unit": "index"},
            {"id": "land_use", "label": "Land Use / Cover", "unit": "class"},
            {"id": "weather", "label": "Live Weather & Wind", "unit": "°C / km/h"},
        ],
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }


def inspect_india_city_pixel(city_name: str, lat: float, lon: float, product: str | None = None) -> dict[str, Any]:
    """Inspect a specific map pixel/coordinate for any of the 36 Indian cities."""
    region = find_india_region(city_name)
    if not region:
        raise ValueError(f"Unknown Indian regional city: {city_name}")

    landsat_pixel = None
    acquisition_date = None
    validity_status = "Unavailable (No Landsat 30m raster cached for this city)"
    try:
        from app.services.observations import inspect as inspect_landsat
        landsat_pixel = inspect_landsat(region["city"], product, lat, lon)
        from app.services.observations import _select
        obs_meta = _select(region["city"], product)[2][0]
        latest = obs_meta.get("latest_valid_acquisition")
        acquisition_date = latest.get("acquisition_date") if isinstance(latest,dict) else latest
        vals = (landsat_pixel or {}).get("values") or {}
        validity_status = (
            "Valid QA-Masked Satellite Pixel"
            if vals.get("lst") is not None
            else "NoData / Cloud-Masked / Outside AOI"
        )
        # Sample ESA WorldCover 2021 land-cover GeoTIFF at (lat, lon)
        from pathlib import Path
        import rasterio
        from rasterio.warp import transform as warp_transform
        cover_path = Path(__file__).resolve().parents[2] / "data" / "context" / f"{region['deep_city']}-cover.tif"
        if cover_path.exists():
            with rasterio.open(cover_path) as csrc:
                xs, ys = warp_transform("EPSG:4326", csrc.crs, [lon], [lat])
                row, col = csrc.index(xs[0], ys[0])
                if 0 <= row < csrc.height and 0 <= col < csrc.width:
                    code = int(csrc.read(1)[row, col])
                    wc_names = {
                        10: "Tree cover",
                        20: "Shrubland",
                        30: "Grassland",
                        40: "Cropland",
                        50: "Built-up",
                        60: "Bare / sparse vegetation",
                        80: "Permanent water bodies",
                    }
                    if code in wc_names:
                        vals["land_cover"] = wc_names[code]
                        vals["ndwi"] = "Permanent water (WC-80)" if code == 80 else ("Vegetated moisture" if code in (10, 40) else "Non-water surface")
    except Exception:
        landsat_pixel = None
        validity_status = "Outside Landsat AOI or raster unavailable"

    return {
        "city": region["city"],
        "latitude": round(lat, 5),
        "longitude": round(lon, 5),
        "acquisition_date": acquisition_date,
        "validity_status": validity_status,
        "landsat_pixel": landsat_pixel,
        "source": (
            "USGS Landsat 8/9 Collection 2 Level-2 (30 m delivered grid)"
            if landsat_pixel
            else "No cached Landsat 30m raster at this coordinate"
        ),
    }


def render_landsat_geotiff_png(city_name: str, band: str = "lst", product: str | None = None) -> bytes:
    """LST uses the exact Web Mercator layout returned by cached_map."""
    import io
    from pathlib import Path
    import numpy as np
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import calculate_default_transform, reproject
    from app.services.landsat import _cache_dir

    region = find_india_region(city_name)
    if not region:
        raise ValueError(f"Unknown Indian regional city: {city_name}")

    band_lower = band.lower()
    if band_lower == "lst":
        from app.services.lst_overlay import render
        return render(region["city"], product)

    from PIL import Image
    # ESA WorldCover 2021 land-cover & surface water/moisture proxy
    if band_lower in ("land_cover", "ndwi"):
        cover_city = region["deep_city"] or region["city"]
        cover_path = Path(__file__).resolve().parents[2] / "data" / "context" / f"{cover_city}-cover.tif"
        if not cover_path.exists():
            raise ValueError(f"Cached land-cover GeoTIFF missing for {city_name}.")
        with rasterio.open(cover_path) as src:
            dst_crs = "EPSG:4326"
            transform, width, height = calculate_default_transform(
                src.crs, dst_crs, src.width, src.height, *src.bounds
            )
            dst = np.zeros((height, width), dtype=np.uint8)
            reproject(
                source=src.read(1).astype(np.uint8),
                destination=dst,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=transform,
                dst_crs=dst_crs,
                resampling=Resampling.nearest,
            )
        rgba = np.zeros((height, width, 4), dtype=np.uint8)
        if band_lower == "land_cover":
            palette = {
                10: (0, 100, 0, 215),     # Tree cover
                20: (255, 187, 34, 215),  # Shrubland
                30: (255, 255, 76, 215),  # Grassland
                40: (240, 150, 255, 215), # Cropland
                50: (250, 0, 0, 210),     # Built-up
                60: (180, 180, 180, 200), # Bare / sparse
                80: (0, 100, 200, 230),   # Permanent water
            }
        else:
            palette = {
                80: (0, 119, 255, 235),   # Permanent water
                10: (20, 184, 166, 175),  # Tree moisture
                40: (56, 189, 248, 160),  # Cropland moisture
                30: (148, 163, 184, 120), # Grassland
                20: (148, 163, 184, 120), # Shrubland
                50: (71, 85, 105, 150),   # Impervious dry built-up
                60: (100, 116, 139, 130), # Bare dry
            }
        for code, col in palette.items():
            mask = dst == code
            rgba[mask] = col
        buf = io.BytesIO()
        Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG")
        return buf.getvalue()

    from app.services.observations import _select
    products, key, _ = _select(region["city"], product)
    tif_path = _cache_dir()/f"{key}.tif"
    if band_lower == "hotspot_fraction":
        from app.services.observations import persistence
        result = persistence(products)
        if result["status"] != "available":
            raise ValueError("No persistence product")
        tif_path = _cache_dir()/result["filename"]
    with rasterio.open(tif_path) as src:
        if band_lower not in ("ndvi","ndbi","hotspot_fraction","observation_count") or band_lower not in src.descriptions:
            raise ValueError("Band unavailable")
        b_idx = src.descriptions.index(band_lower)+1
        dst_crs = "EPSG:4326"
        transform, width, height = calculate_default_transform(
            src.crs, dst_crs, src.width, src.height, *src.bounds
        )
        dst = np.full((height, width), np.nan, dtype=np.float32)
        src_arr = src.read(b_idx).astype(np.float32)
        nodata = src.nodata if src.nodata is not None else -9999.0
        src_arr = np.where(src_arr == nodata, np.nan, src_arr)
        reproject(
            source=src_arr,
            destination=dst,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=transform,
            dst_crs=dst_crs,
            resampling=Resampling.nearest,
            src_nodata=np.nan,
            dst_nodata=np.nan,
        )

    valid = np.isfinite(dst)
    rgba = np.zeros((height, width, 4), dtype=np.uint8)
    if np.any(valid):
        vals = dst[valid]
        vmin = float(np.nanpercentile(vals, 2))
        vmax = float(np.nanpercentile(vals, 98))
        if vmax <= vmin:
            vmax = vmin + 1.0
        t = np.clip((dst - vmin) / (vmax - vmin), 0.0, 1.0)
        t_clean = np.where(valid, t, 0.0)

        if band.lower() == "ndvi":
            r = (180.0 - t_clean * 145.0).astype(np.uint8)
            g = (90.0 + t_clean * 115.0).astype(np.uint8)
            b = (55.0 + t_clean * 35.0).astype(np.uint8)
        elif band.lower() == "ndbi":
            r = (70.0 + t_clean * 170.0).astype(np.uint8)
            g = np.clip(95.0 - t_clean * 25.0, 0, 255).astype(np.uint8)
            b = (130.0 - t_clean * 90.0).astype(np.uint8)
        else:
            # 4-stop thermal color ramp: Blue -> Yellow -> Orange -> Red
            r = np.zeros_like(t_clean)
            g = np.zeros_like(t_clean)
            b = np.zeros_like(t_clean)
            m1 = t_clean < 0.33
            m2 = (t_clean >= 0.33) & (t_clean < 0.66)
            m3 = t_clean >= 0.66
            k1 = t_clean / 0.33
            k2 = (t_clean - 0.33) / 0.33
            k3 = (t_clean - 0.66) / 0.34
            r = np.where(m1, 59 + k1 * 175, np.where(m2, 234 + k2 * 15, 249 - k3 * 10)).astype(np.uint8)
            g = np.where(m1, 130 + k1 * 49, np.where(m2, 179 - k2 * 64, 115 - k3 * 47)).astype(np.uint8)
            b = np.where(m1, 246 - k1 * 238, np.where(m2, 8 + k2 * 14, 22 + k3 * 46)).astype(np.uint8)

        rgba[..., 0] = r
        rgba[..., 1] = g
        rgba[..., 2] = b
        rgba[..., 3] = np.where(valid, 225, 0).astype(np.uint8)

    buf = io.BytesIO()
    Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG")
    return buf.getvalue()
