"""Repeatable candidate topology audit; never treats internal holes as proven errors."""
import json
from pathlib import Path
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from app.services.boundaries import validate_boundary

root = Path("backend/data/boundaries")
wards = [shape(f["geometry"]) for f in json.loads((root / "ahmedabad-wards.geojson").read_text())["features"]]
union = unary_union(wards)
parts = list(union.geoms) if union.geom_type == "MultiPolygon" else [union]
overlaps = []
for i, a in enumerate(wards):
    for j in range(i + 1, len(wards)):
        overlap = a.intersection(wards[j])
        if overlap.area > 0:
            overlaps.append({"ward_indices": [i, j], "area_km2": validate_boundary(mapping(overlap))["area_km2"]})
report = {"decision": "candidate_only", "official_comparator": None,
          "reason": "No independently authenticated current AMC vector boundary obtained.",
          "ward_count": len(wards), "all_wards_valid": all(w.is_valid for w in wards),
          "union": validate_boundary(mapping(union)), "overlaps": overlaps,
          "interior_ring_count": sum(len(p.interiors) for p in parts),
          "coverage_comparison": "blocked: authoritative comparator missing",
          "gaps": "Interior rings are potential gaps or intentional exclusions; require official comparison."}
Path("docs/evidence/boundary-audit.json").write_text(json.dumps(report, indent=2))
