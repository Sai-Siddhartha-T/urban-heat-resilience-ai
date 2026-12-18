"""Reassemble Kochi ward polygons on the integer K-SMART tile grid.

Install mapbox-vector-tile==2.3.0 for this optional acquisition step.
Only ward IDs and public ward names are retained.
"""

from pathlib import Path
import subprocess, math, json, re, concurrent.futures
from collections import defaultdict
import mapbox_vector_tile
import shapely as s
from shapely.geometry import shape, box, mapping
from shapely.affinity import translate

z = 14


def tile(coords):
    x, y = coords
    data = subprocess.check_output(
        [
            "curl.exe",
            "-fsSL",
            "--retry",
            "2",
            "--max-time",
            "30",
            "--compressed",
            "-e",
            "https://wardmap.ksmart.live/",
            "-H",
            "Origin: https://wardmap.ksmart.live",
            f"https://kmapdev.ksmart.live/tiles/wb_kerala/{z}/{x}/{y}",
        ]
    )
    return mapbox_vector_tile.decode(data, default_options={"y_coord_down": True}).get(
        "wb_kerala", {}
    )


def polygons(g):
    if g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [p for sub in getattr(g, "geoms", []) for p in polygons(sub)]


def collect(roster_html):
    # One extra tile of clearance around the published municipal footprint.
    coords = [(x, y) for x in range(11657, 11670) for y in range(7729, 7743)]
    parts = defaultdict(list)
    names = {}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for (x, y), layer in zip(coords, pool.map(tile, coords)):
            for f in layer.get("features", []):
                p = f["properties"]
                if p.get("lb_code") != "C070100" or p["name"] != "Kochi":
                    continue
                n = p["ward_no_1"]
                if n in names and names[n] != p["Ward Eng"]:
                    raise ValueError("Inconsistent ward name across tiles")
                names[n] = p["Ward Eng"]
                a = layer["extent"]
                if a != 4096 or x in (11657, 11669) or y in (7729, 7742):
                    raise ValueError(
                        "Tile grid changed or Kochi touches the download edge"
                    )
                clipped = s.make_valid(shape(f["geometry"])).intersection(
                    box(0, 0, a, a)
                )
                parts[n].extend(translate(i, x * a, y * a) for i in polygons(clipped))
    roster = {
        int(i): n.strip()
        for i, n in re.findall(r"C07003(\d+)</td>\s*<td>([^<]+)", roster_html)
    }
    if set(roster) != set(range(1, 77)) or set(names) != set(roster):
        raise ValueError("Kochi roster and tile IDs differ")
    expected = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "backend/data/boundaries/kochi-roster.json"
        ).read_text(encoding="utf8")
    )
    if {str(i): n for i, n in roster.items()} != expected:
        raise ValueError("Election commission roster changed")
    print(
        [
            (i, n, roster.get(i))
            for i, n in sorted(names.items())
            if n.upper().replace(" ", "") != roster.get(i, "").replace(" ", "")
        ]
    )

    def lonlat(x, y):
        return (
            x / a / 2**z * 360 - 180,
            math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / a / 2**z)))),
        )

    from shapely.ops import transform

    fs = []
    for n, group in sorted(parts.items()):
        g = s.union_all(group, grid_size=1)
        if g.is_empty:
            continue
        fs.append(
            dict(
                type="Feature",
                properties=dict(ward=n, name=names[n]),
                geometry=mapping(transform(lonlat, g)),
            )
        )
    gs = [shape(f["geometry"]) for f in fs]
    if (
        len(gs) != 76
        or not all(s.is_valid(gs))
        or abs(sum(s.area(gs)) - s.union_all(gs).area) > 1e-12
    ):
        raise ValueError("Incomplete, invalid or overlapping Kochi wards")
    return json.dumps(
        dict(type="FeatureCollection", features=fs), sort_keys=True
    ).encode()
