# Heatwise Boundary Provenance Audit

**Date:** December 21, 2026  
**Registry audited:** [municipal-sources.json](file:///d:/Urban-Heat-Resilience-AI/backend/data/boundaries/municipal-sources.json)  
**Per-city verification table:** [city-data-coverage.csv](file:///d:/Urban-Heat-Resilience-AI/docs/validation/city-data-coverage.csv)

---

## Summary
- **Registered & SHA-256 verified ward boundary snapshots:** **20 / 36** cities (`Chennai`, `Gurugram`, `Patna`, `Srinagar`, `Kochi`, `Chandigarh`, `Shimla`, `Dehradun`, `Panaji`, `Bhopal`, `Bhubaneswar`, `Ranchi`, `Daman`, `Agartala`, `Puducherry`, `Mumbai`, `Lucknow`, `Gangtok`, `Ahmedabad`, `Kolkata`).
- **Unregistered / unavailable ward layers:** **16 / 36** cities.
- **Allocation policy:** Across all 36 cities, ward boundaries are **never** used to allocate weather-based risk scores or Operations Center cooling recommendations (`used_for_allocation: False`).
- **Legal status:** All 20 registered snapshots carry verified file checksums and expected feature counts, with current legal/delimitation status explicitly labeled as unconfirmed.
- **No unverified boundaries are promoted to authoritative status.**
