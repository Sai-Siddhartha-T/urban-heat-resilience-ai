import sys, json, math, shutil
from pathlib import Path

sys.path.insert(0, "work/vectorlibs")
import duckdb
from shapely.geometry import shape, box
from shapely.affinity import affine_transform
from shapely.ops import unary_union

root = Path("work/city_blocks")
wells = duckdb.sql(
    """select latitude,longitude,measurement_date,median(well_depth_m) from 'work/wells.parquet' where year>=2020 and well_depth_m between 0 and 200 group by latitude,longitude,measurement_date qualify row_number() over(partition by latitude,longitude order by measurement_date desc)=1"""
).fetchall()
soil = json.load(open("work/soil.json"))

for t in json.load(open("work/targets.json")):
    city = t["city"]
    island = city == "Kavaratti"

    lat, lon = (10.5669, 72.642) if island else (t["lat"], t["lon"])
    dx = 111320 * math.cos(math.radians(lat))
    nearest = min(
        wells, key=lambda w: math.hypot((w[0] - lat) * 110540, (w[1] - lon) * dx)
    )
    y, x, date, depth = nearest
    dist = math.hypot((y - lat) * 110540, (x - lon) * dx) / 1000
    well = (
        dict(
            lat=y,
            lon=x,
            date=str(date.date()),
            depth=round(depth, 2),
            km=round(dist, 2),
        )
        if dist <= 25
        else None
    )
    data = json.load(open(Path("work/blocks") / (city + ".json")))
    shapes = json.load(open(Path("work/footprints") / (city + ".json")))
    buildings = []
    for row in shapes:
        g = affine_transform(
            shape(row["geometry"]), [dx, 0, 0, -110540, -lon * dx, lat * 110540]
        )
        if not g.is_valid:
            g = g.buffer(0)
        p = row["properties"]
        h = p.get("median") or 0
        for poly in getattr(g, "geoms", [g]):
            if poly.geom_type != "Polygon" or not box(-320, -320, 320, 320).covers(
                poly.centroid
            ):
                continue
            buildings.append(
                dict(
                    pts=[
                        [round(a, 2), round(b, 2)] for a, b in poly.exterior.coords[:-1]
                    ],
                    h=round(h, 1) if 2 <= h <= 100 else None,
                )
            )
    osm = data.pop("buildings")
    if not buildings:
        buildings = [dict(pts=b["pts"][:-1], h=None) for b in osm]
    data.update(
        city=city,
        lat=lat,
        lon=lon,
        reference=t,
        soil=[soil[city].get("b" + str(i)) for i in (0, 10, 30, 60, 100, 200)],
        well=well,
        buildings=buildings,
        island=island,
    )
    (root / (city + ".json")).write_text(json.dumps(data, separators=(",", ":")))
    print(
        city,
        len(buildings),
        len(data["streets"]),
        round(dist, 1),
        data["soil"][0],
        flush=True,
    )
