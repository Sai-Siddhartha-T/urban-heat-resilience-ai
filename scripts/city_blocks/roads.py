import sys

sys.path.insert(0, "work/vectorlibs")
import mapbox_vector_tile as m, math, json, httpx, duckdb
from pathlib import Path
import concurrent.futures, time
from shapely.geometry import shape, box
from shapely import affinity
from shapely.ops import unary_union

root = Path("work")
tile = httpx.get("https://tiles.openfreemap.org/planet", timeout=30).json()["tiles"][0]
targets = json.load(open("work/block-centres.json"))
folder = root / "blocks"
folder.mkdir(exist_ok=True)
cache = root / "tilecache"
cache.mkdir(exist_ok=True)


def one(r):
    path = folder / (r["city"] + ".json")
    if path.exists():
        return
    lat, lon = r["lat"], r["lon"]
    x, y = (lon + 180) / 360 * 16384, (
        1 - math.asinh(math.tan(math.radians(lat))) / math.pi
    ) * 8192
    scale = 40075016.686 * math.cos(math.radians(lat)) / 16384
    limit = 320 / scale
    out = {"streets": [], "parks": [], "water": [], "buildings": []}
    bbox = box(-320, -320, 320, 320)

    def pts(line):
        return [[round(a, 2), round(b, 2)] for a, b in line.coords]

    for i in range(int(x - limit), int(x + limit) + 1):
        for j in range(int(y - limit), int(y + limit) + 1):
            p = cache / f"{i}-{j}.pbf"
            if not p.exists():
                a = httpx.get(tile.format(z=14, x=i, y=j), timeout=35)
                a.raise_for_status()
                p.write_bytes(a.content)
            d = m.decode(p.read_bytes(), default_options={"y_coord_down": True})
            part = bbox.intersection(
                box(
                    (i - x) * scale,
                    (j - y) * scale,
                    (i + 1 - x) * scale,
                    (j + 1 - y) * scale,
                )
            )
            for k in ("transportation", "water", "park", "landcover", "building"):
                if k not in d:
                    continue
                u = scale / d[k]["extent"]
                for f in d[k]["features"]:
                    props = f["properties"]
                    c = props.get("class")
                    if k == "landcover" and c not in ("grass", "wood"):
                        continue
                    g = affinity.affine_transform(
                        shape(f["geometry"]),
                        [u, 0, 0, u, (i - x) * scale, (j - y) * scale],
                    )
                    if not g.is_valid:
                        g = g.buffer(0)
                    if not g.intersects(part):
                        continue
                    clip = g.intersection(part)
                    for geom in getattr(clip, "geoms", [clip]):
                        if geom.is_empty:
                            continue
                        if (
                            k == "transportation"
                            and geom.geom_type == "LineString"
                            and c
                            not in ("rail", "transit", "ferry", "aerialway", "pier")
                            and props.get("brunnel") != "tunnel"
                        ):
                            out["streets"].append([pts(geom), c])
                        elif geom.geom_type == "Polygon" and geom.area > 4:
                            if k == "building":
                                out["buildings"].append(
                                    dict(
                                        pts=pts(geom.exterior),
                                        h=props.get("render_height", 4),
                                    )
                                )
                            else:
                                out["water" if k == "water" else "parks"].append(
                                    pts(geom.exterior)
                                )
    path.write_text(json.dumps(out))
    print(r["city"], len(out["streets"]), len(out["buildings"]), flush=True)


def run(r):
    for a in range(3):
        try:
            one(r)
            return
        except Exception as e:
            print(r["city"], str(e)[:100], flush=True)
            time.sleep(3)


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(run, targets))
