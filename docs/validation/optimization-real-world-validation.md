# Heatwise Optimization Real-World Validation Report

**Date:** December 21, 2026  
**Reproducible script:** [validate_optimization.py](file:///d:/Urban-Heat-Resilience-AI/scripts/validate_optimization.py)  
**Machine-readable results:** [optimization_validation_results.json](file:///d:/Urban-Heat-Resilience-AI/docs/validation/optimization_validation_results.json)

---

## 1. System Audited
- **Solver:** Google OR-Tools CP-SAT (`backend/app/services/optimization.py`, wrapped by `solver_worker.isolated`)
- **API:** `POST /api/optimization/run`, `GET /api/optimization/results` (`backend/app/routes/optimization.py`)
- **Catalog & Simulator:** `backend/app/services/planning.py` (`INTERVENTIONS`, `ASSUMPTIONS`, `LITERATURE_REFERENCES`)
- **Financial costs / budgets:** **Zero** (completely absent from objective, variables, and constraints)

---

## 2. Reproducible Validation Scenario Results

Synthetic stress-test zones (`z-open` and `z-protected`, clearly tagged as non-real-world test fixtures) were executed through `optimize()`:

| Scenario | Status | Feasible | Water Used / Limit (m³/day) | Hypothetical Mean Cooling (°C) | Selections | Violations | Alternative |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| `feasible_standard` | `OPTIMAL` | `true` | 600.0 / 1000.0 | 1.355 | 2 | 0 | `true` |
| `zero_water_passive_only` | `OPTIMAL` | `true` | 0.0 / 0.0 | 0.830 | 2 | 0 | `true` |
| `infeasible_min_cooling_5c` | `INFEASIBLE` | `false` | 0.0 / 500.0 | 0.000 | 0 | 3 | `false` |
| `negative_water_infeasible` | `INFEASIBLE` | `false` | 0.0 / -50.0 | 0.000 | 0 | 3 | `false` |
| `empty_candidate_set` | `OPTIMAL` | `true` | 0.0 / 1000.0 | 0.000 | 0 | 0 | `false` |
| `conflicting_constraints` | `INFEASIBLE` | `false` | 0.0 / 0.0 | 0.000 | 0 | 6 | `false` |

Additional checks:
- **Determinism:** Identical repeated runs returned identical `selections` (`deterministic_repeat_matches: true`).
- **Protected-zone enforcement:** `protected_zone_ground_coverage_pct = 0`.
- **Duplicate zone rejection:** Enforced at API layer (`if len(req.zone_ids) != len(set(req.zone_ids)): raise ValueError(...)`).

---

## 3. Geographic Input Distinction & Limitations

A **mathematically optimal CP-SAT solution is NOT a verified real-world implementation plan**. Before execution, the following must be verified locally:
- Parcel-level land ownership and legal access permissions.
- Structural roof load ratings for rooftop gardens / cool roofs.
- Municipal water supply capacity and irrigation maintenance.
- Current legal status of administrative/ward boundary snapshots.
- Actual local microclimatic cooling benefits (e.g., ENVI-met or post-intervention monitoring), since all catalog cooling coefficients are literature-derived hypothetical ranges with uncertainty bounds (`cooling_uncertainty`) and a `3.0 °C` saturation ceiling.

---

## 4. Separation from Operations Center Rule-Based Suggestions
As fixed in the Operations Center audit, `POST /api/india/city` and the six Operations Center action buttons expose **preliminary regional rules (`generation_method: "regional_rules"`, `solver_used: false`)**, explicitly separated from the OR-Tools CP-SAT solver at `POST /api/optimization/run`.
