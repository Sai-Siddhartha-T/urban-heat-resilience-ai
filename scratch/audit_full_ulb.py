import json
import urllib.parse
import urllib.request
import ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

LAYERS = {
    "prod": "https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3/query",
    "alt": "https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/Map/MapServer/4/query",
}

ULBS = {
    "Ahmedabad": "802484",
    "Aizawl": "801506",
    "Bengaluru": "803162",
    "Delhi": "800441",
    "Gangtok": "801421",
    "Guwahati": "801627",
    "Hyderabad": "802918",
    "Imphal": "801487",
    "Jaipur_Greater": "900600",
    "Jaipur_Heritage": "800522",
    "Kolkata": "801712",
    "Leh": "800047",
    "Lucknow": "800951",
    "Ludhiana": "800196",
    "Mumbai": "802794",
    "Raipur": "802034",
    "Sri Vijaya Puram": "804041",
    "Vijayawada": "802969",
}

def query_ulb(url, ulb):
    params = urllib.parse.urlencode({
        "where": f"ulbcode='{ulb}'",
        "outFields": "ulbcode,wardname,wardcode,status,updateddate",
        "returnGeometry": "false",
        "f": "json",
    })
    req = urllib.request.Request(f"{url}?{params}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25, context=ctx) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("features", [])

out = {}
for name, ulb in ULBS.items():
    out[name] = {"ulb": ulb}
    for lname, url in LAYERS.items():
        try:
            feats = query_ulb(url, ulb)
            statuses = {}
            codes = set()
            approved_codes = set()
            for f in feats:
                a = f["attributes"]
                st = str(a.get("status", ""))
                statuses[st] = statuses.get(st, 0) + 1
                wc = str(a.get("wardcode", ""))
                codes.add(wc)
                if st.upper() == "APPROVED":
                    approved_codes.add(wc)
            out[name][lname] = {
                "total": len(feats),
                "unique_codes": len(codes),
                "approved_unique": len(approved_codes),
                "statuses": statuses,
            }
        except Exception as e:
            out[name][lname] = {"error": str(e)}
    print(f"{name} ({ulb}): prod={out[name]['prod']} | alt={out[name]['alt']}", flush=True)

with open("scratch/sbm_full_ulb.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=2)
print("SAVED scratch/sbm_full_ulb.json")
