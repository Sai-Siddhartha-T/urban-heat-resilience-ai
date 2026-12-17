import json
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8500/api"

def get_json(path):
    with urllib.request.urlopen(f"{BASE}{path}", timeout=20) as r:
        return r.status, json.loads(r.read().decode("utf-8"))

def post_json(path, payload):
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, json.loads(r.read().decode("utf-8"))

status, regions_data = get_json("/india/regions")
print(f"GET /api/india/regions -> {status}, total={regions_data['total_regions']}")

core_results = {}
for c in ["Ahmedabad", "Delhi", "Hyderabad"]:
    s_ws, ws = get_json(f"/workspace?city={urllib.parse.quote(c)}")
    s_obs, obs = get_json(f"/observations?city={urllib.parse.quote(c)}")
    core_results[c] = {
        "ws_status": s_ws,
        "obs_status": s_obs,
        "mean_lst_c": round(obs["statistics"]["mean"], 2),
        "hotspot_area_km2": round(obs["hotspot_area_km2"], 2),
        "coverage_pct": round(obs["coverage_pct"], 2),
    }

print("CORE_LANDSAT:", json.dumps(core_results))

city_rows = []
for r in regions_data["regions"]:
    city = r["city"]
    s_city, cws = get_json(f"/india/city?city={urllib.parse.quote(city)}")
    s_rag, rag = post_json("/india/city/ask", {"city": city, "question": "Why is it hot and what mitigation works?"})
    hotspots = [sec["name"] for sec in cws["realtime_map"]["sectors"] if sec["is_hotspot"]]
    city_rows.append({
        "state": cws["state"],
        "city": city,
        "zone": cws["zone"],
        "ws_http": s_city,
        "rag_http": s_rag,
        "temp_c": cws["realtime_map"]["core"]["temperature_2m_c"],
        "apparent_c": cws["realtime_map"]["core"]["apparent_temperature_c"],
        "stress": cws["heat_risk"]["hazard_level"],
        "hotspots_count": len(hotspots),
        "top_mitigation": cws["geospatial_optimization"]["recommendations"][0]["intervention"],
        "rag_sources": len(rag["sources"]),
    })

print(f"ALL_36_VERIFIED: {len(city_rows)}/36")
for row in city_rows:
    print(f"{row['state']} | {row['city']} | {row['zone']} | {row['temp_c']}C (app {row['apparent_c']}C) | {row['stress']} | hotspots={row['hotspots_count']}/5 | {row['top_mitigation']} | HTTP {row['ws_http']}/{row['rag_http']} | RAG={row['rag_sources']}")
