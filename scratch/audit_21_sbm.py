import json
import sys
import urllib.parse
import urllib.request
import ssl

sys.path.insert(0, "backend")
from app.services.india_regions import INDIA_REGIONS

REMAINING = [
    "Ahmedabad", "Aizawl", "Bengaluru", "Delhi", "Gangtok", "Guwahati",
    "Hyderabad", "Imphal", "Itanagar", "Jaipur", "Kavaratti", "Kohima",
    "Kolkata", "Leh", "Lucknow", "Ludhiana", "Mumbai", "Raipur",
    "Shillong", "Sri Vijaya Puram", "Vijayawada",
]

LAYERS = {
    "prod": "https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3/query",
    "alt": "https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/Map/MapServer/4/query",
}

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def query_bbox(url, lon, lat, pad=0.08):
    geom = f"{lon-pad},{lat-pad},{lon+pad},{lat+pad}"
    params = urllib.parse.urlencode({
        "geometry": geom,
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "ulbcode,wardname,wardcode,status,updateddate",
        "returnGeometry": "false",
        "f": "json",
    })
    req = urllib.request.Request(f"{url}?{params}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("features", [])

regions_by_city = {r["city"]: r for r in INDIA_REGIONS}

results = {}
for city in REMAINING:
    r = regions_by_city[city]
    city_res = {}
    for layer_name, url in LAYERS.items():
        try:
            feats = query_bbox(url, r["lon"], r["lat"])
            by_ulb = {}
            for f in feats:
                a = f.get("attributes", {})
                u = str(a.get("ulbcode", ""))
                st = str(a.get("status", ""))
                by_ulb.setdefault(u, {"total": 0, "approved": 0, "codes": set(), "approved_codes": set()})
                by_ulb[u]["total"] += 1
                by_ulb[u]["codes"].add(str(a.get("wardcode", "")))
                if st.upper() == "APPROVED":
                    by_ulb[u]["approved"] += 1
                    by_ulb[u]["approved_codes"].add(str(a.get("wardcode", "")))
            summary = {
                u: {
                    "total": v["total"],
                    "approved": v["approved"],
                    "unique_codes": len(v["codes"]),
                    "unique_approved_codes": len(v["approved_codes"]),
                }
                for u, v in sorted(by_ulb.items(), key=lambda kv: -kv[1]["total"])[:5]
            }
            city_res[layer_name] = summary
        except Exception as exc:
            city_res[layer_name] = {"error": str(exc)}
    results[city] = city_res
    print(f"{city}: prod={list(city_res['prod'].items())[:2]} | alt={list(city_res['alt'].items())[:2]}", flush=True)

with open("scratch/sbm_audit_21.json", "w", encoding="utf-8") as fh:
    json.dump(results, fh, indent=2)
print("SAVED scratch/sbm_audit_21.json")
