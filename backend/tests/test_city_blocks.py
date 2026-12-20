"""Check bundled city miniatures without contacting external providers."""

from pathlib import Path
import json
import math
from app.services.india_regions import INDIA_REGIONS
from app.routes.osm_block import miniature


def test_city_miniatures():
    ids = set()
    for region in INDIA_REGIONS:
        city = region["city"]
        d = json.loads(Path(miniature(city, False).path).read_bytes())
        assert city == d["city"]
        assert (d["lat"], d["lon"]) not in ids
        ids.add((d["lat"], d["lon"]))
        assert Path(miniature(city, True).path).read_bytes().startswith(b"\x89PNG")
        assert d["island"] == (city == "Kavaratti")
        if not d["island"]:
            assert d["reference"]["name"] == "Hotspot 1"
            assert (d["lat"], d["lon"]) == (
                d["reference"]["lat"],
                d["reference"]["lon"],
            )
        assert len(d["soil"]) == 6
        assert all(x is None or 1 <= x <= 12 for x in d["soil"])
        assert d["well"] is None or 0 <= d["well"]["km"] <= 25
        assert d["buildings"] and d["streets"]
        for b in d["buildings"]:
            assert b["h"] is None or 2 <= b["h"] <= 100
            assert len(b["pts"]) >= 3
            assert all(math.isfinite(v) for pt in b["pts"] for v in pt)
    assert len(ids) == 36

def test_built_up_alternatives():
    import base64
    expected = {"Aizawl":4,"Bhubaneswar":4,"Daman":5,"Gurugram":4,
                "Lucknow":2,"Mumbai":2,"Raipur":3,"Srinagar":6}
    for city,rank in expected.items():
        peak=json.loads(Path(miniature(city,False).path).read_bytes())
        core=peak["core"]
        ref=core["reference"]
        assert ref["name"]==f"Hotspot {rank}"
        assert ref["product"]==peak["reference"]["product"]
        assert ref["maximum"] <= peak["reference"]["maximum"]
        assert (core["lat"],core["lon"])==(ref["lat"],ref["lon"])
        assert core["city"]==city and core["streets"]
        assert len(core["buildings"])>=100>len(peak["buildings"])
        assert len(core["soil"])==6
        assert core["well"] is None or core["well"]["km"]<=25
        assert base64.b64decode(core["rgb"].split(",")[1]).startswith(b"\x89PNG")
        for b in core["buildings"]:
            assert len(b["pts"])>=3 and all(abs(x)<=320 for p in b["pts"] for x in p)

def test_detail_sources():
    for region in INDIA_REGIONS:
        d=json.loads(Path(miniature(region["city"], False).path).read_bytes())
        for block in [d]+([d["core"]] if "core" in d else []):
            for field in ["canopy","lamps","planting"]:
                assert all(max(abs(x),abs(z))<=320 for x,z in block[field])
            assert block["planting"]
            for b in block["buildings"]:
                if "prior" in b:
                    assert b["h"] is None and 2<=b["prior"]<=100
