"""Explicit, validated analysis boundaries; never infer municipal extent from a box."""
import hashlib
import json
from pathlib import Path

from pyproj import Geod
from shapely.geometry import shape, mapping, box
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2] / "data" / "boundaries"


def validate_boundary(geometry):
    polygon = shape(geometry)
    if polygon.geom_type not in {"Polygon", "MultiPolygon"} or polygon.is_empty or not polygon.is_valid:
        raise ValueError("Boundary must be a valid nonempty Polygon or MultiPolygon.")
    west, south, east, north = polygon.bounds
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("Boundary must use EPSG:4326 longitude/latitude coordinates.")
    # Sum individual polygon areas to avoid ring orientation cancellation.
    from shapely.geometry.polygon import orient
    parts = polygon.geoms if polygon.geom_type == "MultiPolygon" else [polygon]
    area = sum(abs(Geod(ellps="WGS84").geometry_area_perimeter(orient(p))[0]) for p in parts)
    if area <= 0:
        raise ValueError("Boundary area must be positive.")
    return {"valid": True, "crs": "EPSG:4326", "area_km2": area / 1e6, "bounds": list(polygon.bounds)}


def boundary_registry():
    result = []
    for path in sorted(ROOT.glob("*.boundary.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        record["validation"] = validate_boundary(record["geometry"])
        record["validation_status"] = "candidate" if not record.get("approved_for_citywide_analysis") else "verified"
        record["authoritative_analysis_allowed"] = boundary_approved(record["id"], record.get("version"))
        result.append(record)
    return result


def boundary_approved(boundary_id, version):
    """Fail closed: approval must bind a version and a documented reviewer decision."""
    if not boundary_id or not version:
        return False
    for path in ROOT.glob("*.boundary.json"):
        record = json.loads(path.read_text(encoding="utf-8"))
        review = record.get("verification", {})
        if record.get("id") == boundary_id and record.get("version") == version:
            return bool(record.get("approved_for_citywide_analysis") and
                        review.get("decision") == "approved" and review.get("reviewer") and
                        review.get("report") and review.get("source_sha256") == record.get("source_sha256"))
    return False


def import_ahmedabad():
    raw = (ROOT / "ahmedabad-wards.geojson").read_bytes()
    source = json.loads(raw)
    declared = source.get("crs", {}).get("properties", {}).get("name", "EPSG:4326")
    if declared not in {"EPSG:4326", "urn:ogc:def:crs:OGC:1.3:CRS84"}:
        raise ValueError(f"Unsupported source CRS: {declared}")
    polygons = [shape(f["geometry"]) for f in source["features"]]
    for polygon in polygons:
        validate_boundary(mapping(polygon))
    merged = unary_union(polygons)
    record = {
        "id": "ahmedabad-municipal-candidate", "city": "Ahmedabad",
        "label": "Ahmedabad municipal wards — historical candidate",
        "kind": "administrative_candidate", "approved_for_citywide_analysis": False,
        "source": "https://github.com/datameet/Municipal_Spatial_Data/tree/master/Ahmedabad",
        "provider": "DataMeet; digitized from AMC published Google Map",
        "retrieved_on": "2026-11-10", "effective_date": None,
        "license": "CC BY-SA 2.5 India (Ahmedabad-specific source notice)",
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "crs": "EPSG:4326", "geometry": mapping(merged),
        "validation": validate_boundary(mapping(merged)),
        "ward_count": len(polygons),
        "limitations": ["Effective date and current AMC extent require authoritative verification.",
                         "Dissolve preserves source gaps; no automatic geometry repair performed."],
    }
    (ROOT / "ahmedabad.boundary.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    core = {"id": "ahmedabad-core-test", "city": "Ahmedabad", "label": "Ahmedabad core-area experiment (not municipal extent)",
            "kind": "test_area", "approved_for_citywide_analysis": False,
            "crs": "EPSG:4326", "source": "Existing Landsat core-area experiment",
            "geometry": mapping(box(72.5214, 22.9725, 72.6214, 23.0725))}
    (ROOT / "ahmedabad-core.boundary.json").write_text(json.dumps(core, indent=2), encoding="utf-8")
    return record["validation"]
