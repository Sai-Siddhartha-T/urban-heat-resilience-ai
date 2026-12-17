import pytest
from app.services.boundaries import boundary_registry, validate_boundary


def test_boundary_registry_preserves_test_area_and_candidate():
    records = boundary_registry()
    assert {r["city"] for r in records if r["kind"] == "test_area"} == {"Ahmedabad", "Delhi", "Hyderabad"}
    candidate = next(r for r in records if r["kind"] == "administrative_candidate")
    assert 400 < candidate["validation"]["area_km2"] < 500
    assert candidate["approved_for_citywide_analysis"] is False
    assert candidate["source_sha256"]
    assert next(r for r in records if r["kind"] == "test_area")


@pytest.mark.parametrize("geometry", [
    {"type": "Point", "coordinates": [72, 23]},
    {"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]},
    {"type": "Polygon", "coordinates": [[[200, 0], [201, 0], [201, 1], [200, 0]]]},
])
def test_reject_invalid_boundaries(geometry):
    with pytest.raises(ValueError):
        validate_boundary(geometry)
