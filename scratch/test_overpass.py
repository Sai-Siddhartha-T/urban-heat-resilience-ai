import httpx

mirrors = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
q = '[out:json][timeout:15];(way["building"](22.981,72.572,22.987,72.578););out geom;'
for m in mirrors:
    try:
        r = httpx.post(m, data={"data": q}, headers={"User-Agent": "HeatwiseDigitalTwin/1.0"}, timeout=18.0)
        if r.status_code == 200:
            print(m, "=> 200 OK, elements =", len(r.json().get("elements", [])))
        else:
            print(m, "=> HTTP", r.status_code, r.text[:100])
    except Exception as e:
        print(m, "=> ERR:", type(e).__name__, str(e)[:100])
