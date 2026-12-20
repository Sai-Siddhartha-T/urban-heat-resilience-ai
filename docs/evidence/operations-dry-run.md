# Heatwise AI Operations Center — Chrome dry run

21 December 2026 · Ahmedabad · 00:26–00:27 IST

The existing Chrome profile ran the current local build with isolated job and review files. No real plan was approved or changed. Six completed jobs, zero running and zero outstanding decisions remained. Two reports were shown because one pre-existing demonstration export was counted alongside the new assessment.

| Action | Result | What the user receives |
| --- | --- | --- |
| Analyse a city | Passed | Apparent temperature at five weather sampling points |
| Investigate a hot neighbourhood | Passed with a tie limitation | Only Core was named. Core and East both displayed 20.7 °C. |
| Identify areas at risk | Passed | Nine screening areas. East scored highest at 16.8/100. The score is not a probability. |
| Find cooling solutions | Passed | Cool roofs in Core, tree cover in North and permeable paving in South |
| Create a city cooling action plan | Passed | A review request with the same three suggestions. Request changes cleared the queue and persisted after refresh. |
| Generate a report | Passed on retry | The first interaction left no saved report. Retrying created one. The Chrome download notification timed out, but the downloaded text file was found and every finding matched the saved result. |

## Other features

The status cards, activity timeline, review history, expandable results and report download worked. The question box returned an answer and a Sources control. Advanced System Details and city filters are implemented. Approve and Reject were verified in the earlier 36-city run, not repeated here.

## Issues to address

1. The chat answer listed Core, South and East as hot spots. South was 20.4 °C, below West at 20.5 °C. Use the same sorted data in chat and report, display ties and distinguish above-average locations from the maximum.
2. The review says ward-level data was used, while the report covers sampled locations. Label boundary availability separately from the evidence used in the plan.
3. The report gives current apparent temperatures and risk screening results without clearly identifying the forecast period for hazard. Add time windows and input dates.
4. The plan is a shortlist for review. It does not establish parcel suitability, costs, funding or measured cooling. The six buttons use shared city data and rules. The plan invokes the approval graph. The chat can use a language model or fallback logic.
5. Separate demonstration exports from current report counts. Make report creation and download feedback unambiguous.

## Downloaded findings

City heat report · Ahmedabad
Dec 21, 2026, 12:26 AM
Weather retrieved Dec 21, 2026, 12:26 AM
Open-Meteo · Sampled locations, not ward boundaries
Ahmedabad Core feels like 20.7 °C
Ahmedabad East feels like 20.7 °C
Ahmedabad West feels like 20.5 °C
Ahmedabad South feels like 20.4 °C
Ahmedabad North feels like 19.7 °C
Core — Moderate heat hazard, risk 16.2/100
North — Moderate heat hazard, risk 14.5/100
South — Moderate heat hazard, risk 11.3/100
East — Moderate heat hazard, risk 16.8/100
West — Moderate heat hazard, risk 14.5/100
Northwest — Moderate heat hazard, risk 9.7/100
Northeast — Moderate heat hazard, risk 13.0/100
Southwest — Moderate heat hazard, risk 8.0/100
Southeast — Moderate heat hazard, risk 15.3/100
Ahmedabad Core — consider Cool roofs on industrial/residential blocks
Ahmedabad North — consider Urban tree canopy along BRTS corridors
Ahmedabad South — consider Permeable pavements
Check land access, maintenance and suitability before choosing locations.