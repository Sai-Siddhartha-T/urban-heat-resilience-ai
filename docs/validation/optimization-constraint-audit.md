# Heatwise Optimization Constraint Audit

**Date:** December 21, 2026  
**Source files audited:** `backend/app/services/optimization.py`, `backend/app/services/planning.py`, `backend/app/routes/optimization.py`

---

## 1. Decision Variables & Objective
- **Variables:** Discrete integer levels per `(zone_id, intervention_key)` in increments of **5 percentage points** of total zone area (`0` to `int(cap // 5)`).
- **Objective:** Maximize hypothetical surface cooling weighted by population, elderly share, and surface heat priority proxy. Explicitly flagged with `"hypothetical": true`.
- **Financial variables:** None. Zero budget/cost terms exist.

## 2. Constraint Audit Matrix

| Constraint | Implemented? | Mechanism | Verified By |
| --- | --- | --- | --- |
| Ground / roof / road surface capacity | Yes | Per-surface sum of `v * 5 <= int(cap)` | `feasible_standard`, `conflicting_constraints` |
| Protected area exclusion (ground) | Yes | Sets ground `cap = 0.0` when `zone["protected"]` is `True` | `protected_zone_ground_coverage_pct == 0` |
| Vegetation ceiling (`max_vegetation_pct`) | Yes | Caps sum of `vegetation=True` interventions | `conflicting_constraints` |
| Water availability (`water_limit`) | Yes | Sum of `water_per_pct * area_km2` across zones `<= water_limit` | `zero_water_passive_only`, `negative_water_infeasible` |
| Minimum cooling target (`min_cooling`) | Yes | Enforces mean cooling lower bound or returns `INFEASIBLE` with diagnostics | `infeasible_min_cooling_5c` |
| Duplicate zone prevention | Yes | API rejects duplicate `zone_ids` | `routes/optimization.py:16-17` |
| Half-water alternative generation | Yes | Automatic second solve at `water_limit * 0.5` | `feasible_standard` (`has_alternative: true`) |
| Parcel ownership / legal permissions | Not verified | External municipal data required | Disclosed in `ASSUMPTIONS` and UI |
| Structural roof-load rating | Not verified | Engineering inspection required | Disclosed in `ASSUMPTIONS` and UI |
| Actual water utility capacity | User-supplied | Model accepts `water_limit` parameter | Disclosed as unverified assumption |

## 3. Literature-Grounded Intervention Catalog (`planning.py`)
All 8 interventions carry explicit citations, cooling uncertainty tuples `(low, high)`, and surface compatibility (`ground`, `roof`, `road`):
- `trees` (ground, 20 m³/day, Bowler et al. 2010; Akbari et al. 2001)
- `vegetation` (ground, 10 m³/day, Gill et al. 2007; Dimoudi & Nikolopoulou 2003)
- `parks` (ground, 15 m³/day, Oliveira et al. 2011; Chang et al. 2007)
- `cool_roofs` (roof, **0 m³/day**, Akbari et al. 2012; Santamouris 2014)
- `pavements` (road, **0 m³/day**, Santamouris et al. 2012; Ferguson 2005)
- `corridors` (ground, 15 m³/day, Coutts et al. 2016; Norton et al. 2015)
- `roof_gardens` (roof, 12 m³/day, Santamouris 2014; Berardi et al. 2014)
- `water` (ground, 40 m³/day, Theeuwes et al. 2013; Manteghi et al. 2015)
