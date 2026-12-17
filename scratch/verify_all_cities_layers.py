import json
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8500/api"

def get_json(path):
    with urllib.request.urlopen(f"{BASE}{path}", timeout=20) as r:
        return r.status, json.loads(r.read().decode("utf-8"))

def get_bytes(path):
    with urllib.request.urlopen(f"{BASE}{path}", timeout=20) as r:
        return r.status, r.headers.get("Content-Type"), len(r.read())

# 1. Verify all 5 GeoTIFF PNG layers + pixel inspection on Ahmedabad, Delhi, Hyderabad
core_summary = {}
for city in ["Ahmedabad", "Delhi", "Hyderabad"]:
    layer_stats = {}
    for band in ["lst", "ndvi", "ndbi", "ndwi", "land_cover"]:
        st, ctype, size = get_bytes(f"/india/city/raster.png?city={urllib.parse.quote(city)}&band={band}")
        layer_stats[band] = {"http": st, "type": ctype, "bytes": size}
    st_tm, tm = get_json(f"/india/city/thermal-map?city={urllib.parse.quote(city)}&season=summer")
    c_lat, c_lon = tm["center"]["lat"], tm["center"]["lon"]
    st_px, px = get_json(f"/india/city/pixel?city={urllib.parse.quote(city)}&lat={c_lat}&lon={c_lon}")
    core_summary[city] = {
        "layers": layer_stats,
        "hotspots": tm["landsat"]["total_hotspot_count"],
        "summer_mean_max_c": tm["season"]["mean_max_c"],
        "pixel_values": px["landsat_pixel"]["values"] if px.get("landsat_pixel") else None,
    }

print("CORE_5_LAYERS:", json.dumps(core_summary))

# 2. Verify all 36 Indian State/UT main cities
st_reg, reg = get_json("/india/regions")
ok_count = 0
for r in reg["regions"]:
    city = r["city"]
    st_tm, tm = get_json(f"/india/city/thermal-map?city={urllib.parse.quote(city)}&season=latest")
    st_px, px = get_json(f"/india/city/pixel?city={urllib.parse.quote(city)}&lat={tm['center']['lat']}&lon={tm['center']['lon']}")
    if st_tm == 200 and st_px == 200:
        ok_count += 1
    print(
        f"{r['state']} | {city} | tm={st_tm} | px={st_px} | mean_t={tm['mean_temperature_c']}C | "
        f"landsat={bool(tm['landsat'])} | hotspots={tm['landsat']['total_hotspot_count'] if tm['landsat'] else len(tm['ranked_hotspots'])}"
    )

print(f"ALL_36_THERMAL_MAP_OK: {ok_count}/{len(reg['regions'])}")
