# Municipal coverage review, 19 December 2026

The 15 published footprints use government GIS layers. Local records support ward counts or naming. Approval in the source system does not certify every boundary against the latest gazette. Valid percentages refer only to the displayed footprint.

| City | Footprint | Valid LST | Source review |
|---|---|---:|---|
| Agartala | [51 wards](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3/query?where=ulbcode%3D%27801523%27%20AND%20status%3D%27APPROVED%27&outFields=ulbcode,wardname,wardcode,status,updateddate&outSR=4326&f=geojson) | 99.74% | [Local records](https://sec.tripura.gov.in/sites/default/files/Delimitation_of_Constituencies.pdf) · [ward audit](agartala-coverage.json) |
| Ahmedabad | Study window | 99.46% | 48 SBM records from 2021. Ward numbering differs from the municipal roster. The current extent was not verified. |
| Aizawl | Study window | 88.81% | 25 features with 18 distinct codes and extensive overlaps. |
| Bengaluru | Study window | 97.73% | 198 legacy BBMP polygons. The new corporation boundaries and ward numbers were not reconciled. |
| Bhopal | [85 wards](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/Map/MapServer/4/query?where=ulbcode%3D%27802312%27%20AND%20status%3D%27APPROVED%27&outFields=ulbcode,wardname,wardcode,status,updateddate&outSR=4326&f=geojson) | 99.64% | [Local records](https://mptownplan.gov.in/LU-panel/Bhopal/Amrut/ENGLISH/VOL1.pdf) · [ward audit](bhopal-coverage.json) |
| Bhubaneswar | [67 wards](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/Map/MapServer/4/query?where=ulbcode%3D%27801859%27%20AND%20status%3D%27APPROVED%27&outFields=ulbcode,wardname,wardcode,status,updateddate&outSR=4326&f=geojson) | 89.54% | [Local records](https://www.bmc.gov.in/about/zones-wards) · [ward audit](bhubaneswar-coverage.json) |
| Chandigarh | [35 wards](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3/query?where=ulbcode%3D%27800286%27%20AND%20status%3D%27APPROVED%27&outFields=ulbcode,wardname,wardcode,status,updateddate&outSR=4326&f=geojson) | 92.54% | [Local records](https://chandigarh.gov.in/cadmin/uploads/1791371914.pdf) · [ward audit](chandigarh-coverage.json) |
| Chennai | [200 wards](https://gisgcc.chennaicorporation.gov.in/server/rest/services/GCCDepts/GCC_COLLABORATION_LAYER/MapServer/6/query?where=1%3D1&outFields=*&outSR=4326&f=geojson) | 51.35% | Greater Chennai Corporation GIS |
| Daman | [15 wards](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3/query?where=ulbcode%3D%27802638%27%20AND%20status%3D%27APPROVED%27&outFields=ulbcode,wardname,wardcode,status,updateddate&outSR=4326&f=geojson) | 87.02% | [Local records](https://cdnbbsr.s3waas.gov.in/s371e09b16e21f7b6919bbfc43f6a5b2f0/uploads/2025/09/202509301617056389.pdf#page=20) · [ward audit](daman-coverage.json) |
| Dehradun | [100 wards](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3/query?where=ulbcode%3D%27800309%27%20AND%20status%3D%27APPROVED%27&outFields=ulbcode,wardname,wardcode,status,updateddate&outSR=4326&f=geojson) | 99.96% | [Local records](https://nndehradun.uk.gov.in/ward-details-parsiman/) · [ward audit](dehradun-coverage.json) |
| Delhi | Study window | 98.16% | 235 approved MCD records for 250 wards. Missing codes 22, 26, 30, 36, 70, 77, 81, 124, 145, 146, 154, 200, 228, 235 and 250. |
| Gangtok | Study window | 94.99% | 19 polygons predate the 21-ward reorganisation. |
| Gurugram | [36 wards](https://onemapdepts.gmda.gov.in/server/rest/services/onemap/Boundary_GMDA/MapServer/66/query?where=1%3D1&outFields=*&outSR=4326&f=geojson) | 99.95% | Gurugram Metropolitan Development Authority |
| Guwahati | Study window | 99.98% | Wards 15 and 59 have identical geometries. |
| Hyderabad | Study window | 68.91% | 145 approved polygons. The current municipal reorganisation could not be reconciled. |
| Imphal | Study window | 97.33% | No approved features returned for ULB 801487. |
| Itanagar | Study window | 99.99% | No matching approved municipal polygons located. |
| Jaipur | Study window | 89.15% | 150 Greater Jaipur records do not establish the complete current city footprint. |
| Kavaratti | Study window | 30.18% | No verified municipal layer. Local panchayat coverage requires separate verification. |
| Kochi | [76 wards](https://wardmap.ksmart.live/) | 92.82% | [Local records](https://sec.kerala.gov.in/public/cnstncy/wd/d0f41644-754b-4b6e-a8dc-97ecbf5fee16) |
| Kohima | Study window | 84.47% | No matching approved municipal polygons located. |
| Kolkata | Study window | 98.85% | No complete municipal geometry verified. The state GIS request timed out. |
| Leh | Study window | 32.26% | Only two approved records returned for ULB 800047. |
| Lucknow | Study window | 97.01% | 110 records from early 2022. Later ward changes could not be reconciled. |
| Ludhiana | Study window | 96.62% | Primary service returned open records. Alternate layer has 95 features and 94 distinct codes. |
| Mumbai | Study window | 78.08% | Administrative records 23 and 24 both label Ward T. Ward S is absent. Electoral wards are a different geography. |
| Panaji | [30 wards](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3/query?where=ulbcode%3D%27803243%27%20AND%20status%3D%27APPROVED%27&outFields=ulbcode,wardname,wardcode,status,updateddate&outSR=4326&f=geojson) | 98.28% | [Local records](https://sec.goa.gov.in/local-bodies-statistics/) · [ward audit](panaji-coverage.json) |
| Patna | [75 wards](https://pmcworkshop.bihar.gov.in/gmw/ward-boundaries/) | 98.57% | Patna Municipal Corporation GIS (2013 records) |
| Puducherry | [33 wards](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3/query?where=ulbcode%3D%27804036%27%20AND%20status%3D%27APPROVED%27&outFields=ulbcode,wardname,wardcode,status,updateddate&outSR=4326&f=geojson) | 89.94% | [Local records](https://pdymun.in/constituencies.php) · [ward audit](puducherry-coverage.json) |
| Raipur | Study window | 98.49% | Wards 66 and 68 have identical geometries. |
| Ranchi | [53 wards](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/Map/MapServer/4/query?where=ulbcode%3D%27801794%27%20AND%20status%3D%27APPROVED%27&outFields=ulbcode,wardname,wardcode,status,updateddate&outSR=4326&f=geojson) | 78.47% | [Local records](https://ranchi.nic.in/notice/ranchi-nagar-nigam-election-2025/) · [ward audit](ranchi-coverage.json) |
| Shillong | Study window | 26.85% | No matching approved municipal polygons located. |
| Shimla | [34 wards](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3/query?where=ulbcode%3D%27800137%27%20AND%20status%3D%27APPROVED%27&outFields=ulbcode,wardname,wardcode,status,updateddate&outSR=4326&f=geojson) | 99.93% | [Local records](https://sechimachal.nic.in/assets/files/MC_shimla/final_delimitation_mc_shimla.pdf) · [ward audit](shimla-coverage.json) |
| Sri Vijaya Puram | Study window | 70.40% | No approved features for Port Blair ULB 804041. |
| Srinagar | [74 wards](https://smcsrinagar.jk.gov.in/Home/WarsMaps) | 83.13% | Srinagar Municipal Corporation |
| Vijayawada | Study window | 90.51% | 61 approved features. Missing codes 9, 26 and 55 in the 64-ward sequence. |

The [SBM production layer](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/GISProductionData/MapServer/3) and [alternate map layer](https://prodgis.sbmurban.org/server/rest/services/SBMGISProduction/Map/MapServer/4) were checked separately. Bhopal, Bhubaneswar and Ranchi use the complete alternate snapshots. All common polygons matched the production layer. The additional polygons lack independent current confirmation. Puducherry had two identical copies of ward 2. Only one is included. Shared edges may overlap slightly. The union counts each observation once.
