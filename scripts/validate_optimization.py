"""Reproducible OR-Tools CP-SAT validation scenarios (no financial costs, no fabricated claims)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))

from app.services.optimization import optimize  # noqa: E402

OUT_PATH = REPO / "docs" / "validation" / "optimization_validation_results.json"

ZONES = [
    {
        "id": "z-open",
        "name": "Open Candidate Area",
        "area_km2": 1.0,
        "available_land_pct": 30.0,
        "roof_pct": 25.0,
        "road_pct": 20.0,
        "protected": False,
        "population": 12000,
        "elderly_pct": 12.0,
        "predicted_lst": 42.5,
        "predicted_suhii": 3.5,
        "risk_score": 78.0,
    },
    {
        "id": "z-protected",
        "name": "Protected Heritage/Eco Zone",
        "area_km2": 1.0,
        "available_land_pct": 40.0,
        "roof_pct": 15.0,
        "road_pct": 10.0,
        "protected": True,
        "population": 4000,
        "elderly_pct": 10.0,
        "predicted_lst": 39.0,
        "predicted_suhii": 1.8,
        "risk_score": 45.0,
    },
]


def _summary(res: dict) -> dict:
    return {
        "status": res.get("status"),
        "feasible": res.get("feasible"),
        "water_used": res.get("water_used"),
        "water_limit": res.get("water_limit"),
        "mean_cooling": res.get("mean_cooling"),
        "hypothetical": res.get("hypothetical"),
        "selection_count": len(res.get("selections") or []),
        "violations_count": len(res.get("violations") or []),
        "has_alternative": res.get("alternative") is not None,
    }


def run() -> dict:
    feasible = optimize(ZONES, water_limit=1000, max_vegetation_pct=40, min_cooling=0.2, land_limit_pct=100)
    repeat = optimize(ZONES, water_limit=1000, max_vegetation_pct=40, min_cooling=0.2, land_limit_pct=100)
    protected_ground_used = sum(
        float(s.get("coverage_pct", 0.0))
        for s in (feasible.get("selections") or [])
        if s.get("zone_id") == "z-protected" and s.get("surface") == "ground"
    )
    infeasible_cooling = optimize(ZONES, water_limit=500, max_vegetation_pct=40, min_cooling=5.0, land_limit_pct=100)
    zero_water = optimize(ZONES, water_limit=0, max_vegetation_pct=40, min_cooling=0.0, land_limit_pct=100)
    negative_water = optimize(ZONES, water_limit=-50, max_vegetation_pct=40, min_cooling=0.0, land_limit_pct=100)
    empty = optimize([], water_limit=1000, max_vegetation_pct=40, min_cooling=0.0, land_limit_pct=100)
    conflicting = optimize(ZONES, water_limit=0, max_vegetation_pct=0, min_cooling=1.5, land_limit_pct=0)

    payload = {
        "scenarios": {
            "feasible_standard": _summary(feasible),
            "deterministic_repeat_matches": feasible.get("selections") == repeat.get("selections"),
            "protected_zone_ground_coverage_pct": protected_ground_used,
            "infeasible_min_cooling_5c": _summary(infeasible_cooling),
            "zero_water_passive_only": _summary(zero_water),
            "negative_water_infeasible": _summary(negative_water),
            "empty_candidate_set": _summary(empty),
            "conflicting_constraints": _summary(conflicting),
        },
        "note": "Test zones above are synthetic stress-test inputs for verifying CP-SAT constraint enforcement, not verified real-world parcels.",
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return payload


if __name__ == "__main__":
    run()
