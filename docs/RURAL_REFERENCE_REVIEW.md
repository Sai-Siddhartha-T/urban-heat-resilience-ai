# Rural reference review gate

Status: unreviewed; Landsat SUHII requests are rejected before cache access or retrieval.

Proposed protocol (requires scientific review before implementation):

1. Use a verified, dated municipal polygon and a contemporary independently sourced built-up footprint. Municipal boundaries alone do not define rural land.
2. Assess candidate reference rings at 5–15 km and 15–25 km beyond the built-up edge. These are sensitivity scenarios, not validated universal distances. Remove surrounding settlements and growth corridors using a dated multi-year built-up change layer.
3. Exclude permanent and seasonal water, wetlands, irrigated land where inappropriate to the comparison, industrial surfaces, bare extraction sites and pixels with mixed urban cover. Document land-cover source, epoch, class definitions and exclusions. Report alternative agricultural and natural-cover references separately.
4. Match elevation distributions using a documented DEM and review thresholds against local terrain; publish residual elevation differences. Do not silently accept an arbitrary elevation threshold.
5. Compare urban and rural statistics on identical acquisition dates with identical cloud, saturation and thermal-uncertainty masks. Publish per-date coverage in both regions; select minimum coverage thresholds before estimating SUHII.
6. Estimate each acquisition's urban area-weighted LST minus rural area-weighted LST, then summarize paired differences. Do not subtract independently sampled period composites and imply acquisition matching.
7. Report sample counts, coverage, spatial distributions, between-date variability, spatial block and acquisition-level bootstrap intervals, and sensitivity to reference distance, land cover and elevation thresholds. Spatial pixels are correlated; naive pixel-level standard errors are not defensible.

Approval record must bind reviewer, date, methodology version, reference geometry hash, built-up/land-cover/DEM versions, acquisition rules, coverage thresholds and sensitivity results. No reference is currently approved. Thermal SUHII is a surface contrast, not air-temperature UHI or human heat exposure.
