import json
from pathlib import Path
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

for f in Path("work/city_blocks").glob("*.json"):
    d = json.loads(f.read_bytes())
    changed = 0
    for b in d["buildings"]:
        if all(abs(v) <= 320 for pt in b["pts"] for v in pt):
            continue
        g = Polygon(b["pts"]).buffer(0).intersection(box(-320, -320, 320, 320))
        if g.geom_type != "Polygon":
            g = max(g.geoms, key=lambda p: p.area)
        b["pts"] = [[round(x, 2), round(y, 2)] for x, y in g.exterior.coords[:-1]]
        changed += 1
    if changed:
        f.write_text(json.dumps(d, separators=(",", ":")))
