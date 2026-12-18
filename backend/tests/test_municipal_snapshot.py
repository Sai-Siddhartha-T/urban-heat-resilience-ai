import hashlib
import json

import pytest
from fastapi import HTTPException
from shapely.geometry import shape

from app.routes.india import municipal_wards
from app.services.boundaries import ROOT


def test_gcc_ward_snapshot():
    raw = (ROOT / "chennai-wards.geojson").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == "20e0400f1042737026bd693a6c7d6b2e1ea61db13980c4803aa086b970914737"
    response = municipal_wards(digest)
    features = json.loads(response.body)["features"]
    assert sorted(f["properties"]["pro_ward_n"] for f in features) == list(
        range(1, 201)
    )
    assert all(shape(f["geometry"]).is_valid for f in features)
    with pytest.raises(HTTPException) as error:
        municipal_wards("0" * 64)
    assert error.value.status_code == 404


def test_core_refresh_preserves_municipal_index(tmp_path, monkeypatch):
    from app.services import landsat, india_regions

    monkeypatch.setattr(landsat, "_cache_dir", lambda: tmp_path)
    key = "a" * 64
    (tmp_path / f"{key}.json").write_text(
        json.dumps({"municipal_source": {"wards": 200}})
    )
    india_regions._save_india_product("Chennai", key)
    india_regions._save_india_product("Chennai", "b" * 64)
    assert india_regions._load_india_products_index()["chennai"] == key


@pytest.mark.parametrize(
    "city", list(json.loads((ROOT / "municipal-sources.json").read_text()))
)
def test_registered_wards(city):
    record = json.loads((ROOT / "municipal-sources.json").read_text())[city]
    response = municipal_wards(record["sha256"])
    wards = json.loads(response.body)["features"]
    if record["url"].startswith("https://prodgis.sbmurban.org/"):
        from app.services.boundaries import validate_sbm_wards

        validate_sbm_wards(wards, record)
    numbers = {str(f["properties"][record["field"]]) for f in wards}
    expected = record.get("ids", [str(n) for n in range(1, record["wards"] + 1)])
    assert numbers == set(expected)
    assert len(wards) == len(numbers) == record["wards"]
    for feature in wards:
        polygon = shape(feature["geometry"])
        assert polygon.is_valid and polygon.area > 0


def test_kochi_ward_union():
    from shapely.ops import unary_union

    roster = json.loads((ROOT / "kochi-roster.json").read_text())
    features = json.loads((ROOT / "kochi-wards.geojson").read_text())["features"]
    assert {str(f["properties"]["ward"]) for f in features} == set(roster)
    assert len(roster) == 76
    polygons = [shape(f["geometry"]) for f in features]
    assert sum(p.area for p in polygons) == pytest.approx(
        unary_union(polygons).area, abs=1e-12
    )


def test_sbm_overlap_and_status_checks():
    from app.services.boundaries import validate_sbm_wards

    record = json.loads((ROOT / "municipal-sources.json").read_text())["Shimla"]
    wards = json.loads((ROOT / record["file"]).read_text())["features"]
    wards[0]["properties"]["status"] = "OPEN"
    with pytest.raises(ValueError, match="Unapproved"):
        validate_sbm_wards(wards, record)
    wards[0]["properties"]["status"] = "APPROVED"
    wards[0]["geometry"] = wards[1]["geometry"]
    with pytest.raises(ValueError, match="overlap"):
        validate_sbm_wards(wards, record)
