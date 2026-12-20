# City miniatures

The 640 m squares use a local east/south grid in metres at the hottest valid pixel of the highest-peak connected hotspot in each default Heatwise Landsat composite. The product digest and point are recorded in each JSON file. Kavaratti has no qualifying hotspot and uses the project island centre instead. The scene stays at this reference if another planning area is selected.

- [Google Open Buildings v3](https://sites.research.google/gr/open-buildings/) © Google, CC BY 4.0. Footprint centroids inside the square at confidence ≥0.70. Median [2023 temporal height](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1) sampled at 4 m. Estimates below 2 m or above 100 m are missing. Unresolved buildings use a 4 m display extrusion.
- [OpenFreeMap](https://openfreemap.org/) 20261214_190122_pt zoom 14 vector tiles, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. Roads, paths, parks and water are clipped at tile and study boundaries. Widths are visual conventions. The derived OSM layers remain under ODbL.
- Modified Copernicus Sentinel-2 SR Harmonized 2024–25. Median of up to 24 least cloudy scenes below 40% scene cloud, SCL 4–7. RGB 10 m bands displayed in 128 px thumbnails.
- [OpenLandMap](https://developers.google.com/earth-engine/datasets/catalog/OpenLandMap_SOL_SOL_TEXTURE-CLASS_USDA-TT_M_v02) USDA texture classes, 250 m, 0/10/30/60/100/200 cm. A single profile does not describe every parcel.
- [CGWB-derived records](https://huggingface.co/datasets/therajasekhar/india-public-groundwater-levels) via Kuruva et al., snapshot 8301aa1fd9911dcf7083914d19ae98bf7ecb0c47. Nearest available coordinate within 25 km with 2020–25 depth between 0 and 200 m. Latest date, median for repeated coordinates on that day. No interpolation to the block. Slab spacing and colours are illustrative.

| City | Footprints | Modelled heights | Road/path segments | Surface soil class | Well distance km |
|---|---:|---:|---:|---:|---:|
| Agartala | 669 | 436 | 104 | 4 | 1.74 |
| Ahmedabad | 756 | 654 | 35 | 4 | 3.7 |
| Aizawl | 52 | 26 | 9 | 4 | — |
| Bengaluru | 283 | 204 | 60 | 4 | 3.47 |
| Bhopal | 165 | 123 | 29 | 4 | 1.59 |
| Bhubaneswar | 13 | 5 | 9 | 9 | 3.01 |
| Chandigarh | 282 | 236 | 48 | 7 | 2.11 |
| Chennai | 502 | 400 | 78 | 4 | 2.2 |
| Daman | 91 | 67 | 7 | 4 | 0.42 |
| Dehradun | 123 | 64 | 23 | 4 | 0.76 |
| Delhi | 195 | 91 | 55 | 7 | 1.88 |
| Gangtok | 832 | 703 | 45 | 7 | 17.65 |
| Gurugram | 28 | 9 | 5 | 7 | 2.62 |
| Guwahati | 674 | 346 | 89 | 4 | 1.7 |
| Hyderabad | 152 | 95 | 30 | 4 | 1.59 |
| Imphal | 1321 | 1105 | 60 | 4 | — |
| Itanagar | 274 | 180 | 20 | 4 | 0.86 |
| Jaipur | 212 | 136 | 35 | 6 | 2.79 |
| Kavaratti | 87 | 81 | 19 | 7 | — |
| Kochi | 1157 | 929 | 97 | 4 | 2.0 |
| Kohima | 292 | 160 | 20 | 4 | 1.92 |
| Kolkata | 601 | 421 | 47 | 4 | 2.77 |
| Leh | 142 | 83 | 18 | 9 | — |
| Lucknow | 1 | 0 | 1 | 7 | 9.22 |
| Ludhiana | 508 | 457 | 66 | 6 | 3.45 |
| Mumbai | 12 | 0 | 7 | 4 | 4.54 |
| Panaji | 153 | 124 | 29 | — | 2.74 |
| Patna | 350 | 238 | 46 | 4 | 5.67 |
| Puducherry | 1300 | 1195 | 85 | 4 | 1.66 |
| Raipur | 2 | 0 | 2 | 4 | 1.05 |
| Ranchi | 347 | 243 | 73 | 6 | 2.39 |
| Shillong | 128 | 51 | 25 | 4 | 2.77 |
| Shimla | 651 | 582 | 55 | 4 | — |
| Sri Vijaya Puram | 127 | 43 | 27 | 4 | 0.74 |
| Srinagar | 3 | 2 | 2 | 7 | 5.11 |
| Vijayawada | 180 | 166 | 15 | 6 | 9.6 |

## Refreshing the samples

Run from the project root in a clean staging checkout with the existing sample set. Use a running Heatwise server with the validated raster products and an authenticated Earth Engine project. Use the project Python environment with PYTHONPATH pointing to backend. Install mapbox-vector-tile and DuckDB into work/vectorlibs separately to avoid altering the application protobuf version.

1. Run scripts/city_blocks/prepare.py with the local server base URL as its argument. It preserves existing acquisitions by refusing a used staging directory.
2. Run roads.py, buildings.py, soilee.py and ground.py in scripts/city_blocks. Check for failed downloads and rerun the relevant acquisition before assembly.
3. Run assemble.py and bclip.py in that folder. Inspect the 36 PNG and JSON pairs in work/city_blocks, update tile dates and provenance if changed, and promote reviewed pairs together to backend/data/city_blocks. Run backend/tests/test_city_blocks.py.

All geometry uses local east and south offsets. Polygons are clipped to the square. Footprints crossing its edges may be partial. The mitigation view applies user percentages as illustrative treatments. The percentages do not establish roof eligibility, land ownership, irrigation availability or measured cooling.

## Street detail and built-up alternatives

The initial camera looks toward a cluster of mapped footprints near a road. Cluster scoring favours proximity to the sample centre. Reset view shows the complete 640 m sample and the subsurface layers. The camera target is not a second temperature measurement. Windows, colours, parapets, mechanical enclosures, ledges and road markings are illustrative. No decorative towers or estimated extra floors were added to the mapped skyline.

If the highest peak has fewer than 100 mapped footprints, the default urban view uses a second measured hotspot where available. The Highest peak control retains the original sample. The alternative has its own location, peak temperature, imagery, building heights, streets, soil profile and well lookup. The planning target does not move when switching the miniature.

| City | Displayed hotspot rank | Mapped footprints |
| --- | ---: | ---: |
| Aizawl | 4 | 1774 |
| Bhubaneswar | 4 | 754 |
| Daman | 5 | 222 |
| Gurugram | 4 | 128 |
| Lucknow | 2 | 392 |
| Mumbai | 2 | 513 |
| Raipur | 3 | 440 |
| Srinagar | 6 | 2453 |

Candidate selection compares ranks 2–7 using footprint count capped at 300 multiplied by road segment count capped at 10 and divided by 10. Ties favour the earlier rank. The rule selects a legible neighbourhood for inspection, not an administrative centre or a population risk ranking.

To refresh these alternatives after the primary samples, run candidates.py with the server base URL from the repository root. From work/urban run buildings.py, roads.py and soilee.py with absolute backend and vector library paths on PYTHONPATH. Run select_core.py then ground.py targets.json, assemble.py and bclip.py there. Finally run attach_core.py from the repository root and verify the regression tests and the rank table. Always use a fresh staging folder to prevent mismatched caches.

## Canopy, height gaps and live previews

The 36 opening views include 19,139 footprints. Google Open Buildings Temporal provides 15,370 modelled 2023 heights. For 1,474 gaps, the median 2020–22 height grid is sampled at 4 m within the polygon and the median retained only in the 2–100 m range. The other 2,295 use a 4 m display height. No heights are survey measurements.

Canopy symbols mark 10 m cells with [ESA WorldCover 2021](https://developers.google.com/earth-engine/datasets/catalog/ESA_WorldCover_v200) class 10 or a median 2024–25 tree score of at least 0.5 in [Dynamic World](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1). Includes modified Copernicus Sentinel data, ESA WorldCover project 2021, and Dynamic World V1, CC BY 4.0. Masking mapped buildings, road corridors and water removes conflicting centres. These 27,440 cells indicate historical canopy evidence, not individual stems, species or current inventory. No qualifying cells remain in the Leh sample. Proposed planting uses brighter green.

[Poly Haven](https://polyhaven.com/license) CC0 diffuse maps [asphalt](https://polyhaven.com/a/asphalt_02), [pavement](https://polyhaven.com/a/pavement_02) and [concrete](https://polyhaven.com/a/concrete_wall_007) are locally bundled material examples. Façades, lamps, widths and markings are illustrative. Roadside planting and lamp candidates follow offset road lines. Tree placement, park locations and roof treatments require field review. The live overlay represents a design proposal and does not predict cooling.

After refreshing both samples run scripts/city_blocks/detail.py twice, once with --cover and once without, in clean staging. Verify all 44 files per grid and run scripts/city_blocks/enrich.py. Regenerate cached grids whenever centres change.

## Additional building and tree sources

The earlier counts above describe the initial data pass. For the remaining gaps, annual.py downloads annual 2016–23 Google Open Buildings Temporal grids. mapped.py checks OpenStreetMap tree nodes and explicit building heights. match.py requires 70% intersection over union for height tags. No such height matched the missing buildings in the 36 opening views. For a model estimate, at least half of the 4 m sample centres inside the footprint must have valid heights in a year. The newest qualifying year contributes its median. This recovered 1,143 model estimates. The other 1,152 openings retain the disclosed display assumption. Historical models can describe earlier structures.

crowns.py reads the [Meta/WRI CHMv2](https://registry.opendata.aws/dataforgood-fb-forestsv2/) canopy height tiles. The opening views contain 12,941 estimated crown peaks and four individually mapped OSM tree points. Crown peaks above 3 m from a smoothed one-metre grid are filtered against buildings, streets and mapped points. These replace the coarse grid symbols. An inferred peak can miss a tree or split a single crown. No stem census or tree survey is implied. The new material set adds Poly Haven CC0 brick_wall_001, clay_plaster and blue_plaster_wall. These are photographic examples, not photographs of individual properties.

mitigation-controls.json records changed pixels in cropped, downsampled browser screenshots against the baseline for each city in order of planting, pocket parks, green corridors, reflective paving, cool roofs and green roofs. This checks rendering only.
