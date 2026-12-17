# Ahmedabad candidate topology audit

Decision: candidate only. No corrections applied. Source SHA-256: 6df8e70d38c0a961912fd9cc6a86e438522f172b836ff9f9da56068ad44fdac1

All 48 polygons pass geometry and coordinate-range checks. The source declares one CRS; individual coordinate ranges cannot independently prove georeferencing.
No per-ward effective dates are present (source properties contain ward names). Consistent administrative vintage cannot be established.
No exact or near-duplicate pairs at intersection/union >= 0.99 were detected.

Sliver screening uses area < 0.001 km². This is a review heuristic, not an automatic correction rule.

| Ward A | Ward B | Overlap km² | % A | % B | Sliver candidate |
|---|---|---:|---:|---:|---|
| 48 RAMOL HATHIJAN | 47 VATVA | 0.14770135 | 0.48007 | 1.30726 | False |
| 48 RAMOL HATHIJAN | 43 BHAIPURA HATKESHWAR | 0.00320692 | 0.01042 | 0.16529 | False |
| 48 RAMOL HATHIJAN | 42 INDRAPURI | 0.00950587 | 0.03090 | 0.28640 | False |
| 48 RAMOL HATHIJAN | 41 VASTRAL | 0.00009069 | 0.00029 | 0.00067 | True |
| 47 VATVA | 46 LAMBHA | 0.00416070 | 0.03683 | 0.00865 | False |
| 47 VATVA | 44 KHOKHRA | 0.00367529 | 0.03253 | 0.10250 | False |
| 46 LAMBHA | 45 ISANPUR | 0.00099461 | 0.00207 | 0.02432 | True |
| 46 LAMBHA | 35 BAHERAMPURA | 0.00729391 | 0.01516 | 0.07135 | False |
| 46 LAMBHA | 34 MAKTAMPURA | 0.37733427 | 0.78403 | 1.47778 | False |
| 45 ISANPUR | 36 DANILIMDA | 0.00000072 | 0.00002 | 0.00002 | True |
| 45 ISANPUR | 35 BAHERAMPURA | 0.00006622 | 0.00162 | 0.00065 | True |
| 44 KHOKHRA | 43 BHAIPURA HATKESHWAR | 0.00183324 | 0.05113 | 0.09449 | False |
| 44 KHOKHRA | 39 AMRAIWADI | 0.00446467 | 0.12451 | 0.14209 | False |
| 44 KHOKHRA | 38 GOMTIPUR | 0.00021822 | 0.00609 | 0.00674 | True |
| 44 KHOKHRA | 37 MANINAGAR | 0.00785473 | 0.21905 | 0.17284 | False |
| 43 BHAIPURA HATKESHWAR | 42 INDRAPURI | 0.02090859 | 1.07764 | 0.62995 | False |
| 42 INDRAPURI | 41 VASTRAL | 0.01410529 | 0.42498 | 0.10467 | False |
| 42 INDRAPURI | 40 ODHAV | 0.00029252 | 0.00881 | 0.00535 | True |
| 42 INDRAPURI | 39 AMRAIWADI | 0.00426164 | 0.12840 | 0.13563 | False |
| 42 INDRAPURI | 25 VIRATNAGAR | 0.00094345 | 0.02843 | 0.02521 | True |
| 41 VASTRAL | 40 ODHAV | 0.01218792 | 0.09044 | 0.22301 | False |
| 40 ODHAV | 25 VIRATNAGAR | 0.02401873 | 0.43949 | 0.64169 | False |
| 40 ODHAV | 24 NIKOL | 0.01619460 | 0.29633 | 0.14099 | False |
| 39 AMRAIWADI | 38 GOMTIPUR | 0.00213606 | 0.06798 | 0.06595 | False |
| 39 AMRAIWADI | 25 VIRATNAGAR | 0.00001664 | 0.00053 | 0.00044 | True |
| 38 GOMTIPUR | 37 MANINAGAR | 0.00002672 | 0.00082 | 0.00059 | True |
| 38 GOMTIPUR | 28 KHADIA | 0.01251600 | 0.38641 | 0.38310 | False |
| 38 GOMTIPUR | 27 SARASPUR-RAKHIYAL | 0.00003017 | 0.00093 | 0.00099 | True |
| 38 GOMTIPUR | 25 VIRATNAGAR | 0.01691320 | 0.52217 | 0.45186 | False |
| 37 MANINAGAR | 28 KHADIA | 0.00000246 | 0.00005 | 0.00008 | True |
| 36 DANILIMDA | 35 BAHERAMPURA | 0.00396366 | 0.11182 | 0.03877 | False |
| 35 BAHERAMPURA | 31 VASNA | 0.02994768 | 0.29295 | 0.53731 | False |
| 35 BAHERAMPURA | 30 PALDI | 0.06939216 | 0.67881 | 1.24136 | False |
| 30 PALDI | 29 JAMALPUR | 0.07766250 | 1.38931 | 2.76082 | False |
| 29 JAMALPUR | 28 KHADIA | 0.00152381 | 0.05417 | 0.04664 | False |
| 29 JAMALPUR | 18 NAVRANGPURA | 0.09004252 | 3.20092 | 0.75080 | False |
| 29 JAMALPUR | 17 SHAHPUR | 0.00106506 | 0.03786 | 0.02819 | False |
| 28 KHADIA | 21 DARIYAPUR | 0.00148302 | 0.04539 | 0.09157 | False |
| 28 KHADIA | 16 SHAHIBAG | 0.00103044 | 0.03154 | 0.02325 | False |
| 27 SARASPUR-RAKHIYAL | 26 BAPUNAGAR | 0.02670286 | 0.87323 | 0.99637 | False |
| 27 SARASPUR-RAKHIYAL | 22 INDIA COLONY | 0.01780369 | 0.58221 | 0.38958 | False |
| 26 BAPUNAGAR | 22 INDIA COLONY | 0.02898800 | 1.08164 | 0.63431 | False |
| 25 VIRATNAGAR | 24 NIKOL | 0.00349977 | 0.09350 | 0.03047 | False |
| 25 VIRATNAGAR | 23 THAKKARBAPANAGAR | 0.00284656 | 0.07605 | 0.09199 | False |
| 24 NIKOL | 23 THAKKARBAPANAGAR | 0.00868976 | 0.07565 | 0.28082 | False |
| 24 NIKOL | 12 NARODA | 0.00309786 | 0.02697 | 0.02237 | False |
| 23 THAKKARBAPANAGAR | 22 INDIA COLONY | 0.00724997 | 0.23429 | 0.15864 | False |
| 23 THAKKARBAPANAGAR | 12 NARODA | 0.00038456 | 0.01243 | 0.00278 | True |
| 22 INDIA COLONY | 13 SAIJPUR BOGHA | 0.03245578 | 0.71019 | 1.04434 | False |
| 21 DARIYAPUR | 17 SHAHPUR | 0.00109674 | 0.06772 | 0.02903 | False |
| 21 DARIYAPUR | 16 SHAHIBAG | 0.00466138 | 0.28782 | 0.10519 | False |
| 18 NAVRANGPURA | 17 SHAHPUR | 0.04009202 | 0.33430 | 1.06107 | False |
| 17 SHAHPUR | 16 SHAHIBAG | 0.00083669 | 0.02214 | 0.01888 | True |
| 17 SHAHPUR | 10 S.P.STADIUM | 0.10899401 | 2.88461 | 2.07725 | False |
| 16 SHAHIBAG | 15 ASARWA | 0.00631914 | 0.14260 | 0.25915 | False |
| 15 ASARWA | 14 KUBERNAGR | 0.00346792 | 0.14222 | 0.15519 | False |
| 15 ASARWA | 13 SAIJPUR BOGHA | 0.00002132 | 0.00087 | 0.00069 | True |
| 14 KUBERNAGR | 11 SARDARNAGAR | 0.00064421 | 0.02883 | 0.00739 | True |
| 13 SAIJPUR BOGHA | 12 NARODA | 0.00005819 | 0.00187 | 0.00042 | True |
| 11 SARDARNAGAR | 04 SABARMATI | 0.00031916 | 0.00366 | 0.00326 | True |

Every overlap is a source partition conflict requiring a dated authoritative shared-edge comparison. No overlap is treated as legitimate administrative coverage without that evidence.

| Interior ring | Area km² | Sliver candidate | Classification |
|---|---:|---|---|
| union-hole-0 | 0.04550790 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-1 | 0.00177807 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-2 | 0.00060113 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-3 | 0.00002434 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-4 | 0.00114191 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-5 | 0.00245333 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-6 | 0.01443528 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-7 | 0.00000000 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-8 | 0.00077172 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-9 | 0.00937030 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-10 | 0.00036404 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-11 | 0.03433597 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-12 | 0.00001227 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-13 | 0.00048832 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-14 | 0.00049715 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-15 | 0.00480859 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-16 | 0.07114552 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-17 | 0.00126758 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-18 | 0.00198775 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-19 | 0.00091403 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-20 | 0.00055660 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-21 | 0.00307632 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-22 | 0.00012234 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-23 | 0.00234912 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-24 | 0.00072676 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-25 | 0.00021112 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-26 | 0.00000043 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-27 | 0.00002205 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-28 | 0.01143457 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-29 | 0.00427025 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-30 | 0.00100176 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-31 | 0.00318244 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-32 | 0.00530924 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-33 | 0.00208717 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-34 | 0.00284847 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-35 | 0.00002280 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-36 | 0.00000956 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-37 | 0.00001895 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-38 | 0.00155857 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-39 | 0.00021573 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-40 | 0.00153736 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-41 | 0.00250609 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-42 | 0.01391216 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-43 | 0.00037953 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-44 | 0.00302442 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-45 | 0.00001848 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-46 | 0.00025904 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-47 | 0.00080057 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-48 | 0.00434374 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-49 | 0.00000283 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-50 | 0.00019174 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-51 | 0.00017451 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-52 | 0.00078056 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-53 | 8.53724532 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-54 | 0.00031017 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-55 | 0.00148266 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-56 | 0.00116995 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-57 | 0.00025595 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-58 | 0.00040004 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-59 | 0.00023055 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-60 | 0.00083760 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-61 | 0.00976164 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-62 | 0.00129339 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-63 | 0.00299159 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-64 | 0.01668457 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-65 | 0.03192310 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-66 | 0.00053212 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-67 | 0.00019023 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-68 | 0.00031003 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-69 | 0.00504516 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-70 | 0.00016381 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-71 | 0.00000046 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-72 | 0.00028238 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-73 | 0.00000137 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-74 | 0.00001765 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-75 | 0.00006887 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-76 | 0.00032015 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-77 | 0.00040172 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-78 | 0.00000018 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-79 | 0.00085067 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-80 | 0.00010055 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-81 | 0.00054879 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-82 | 0.00011142 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-83 | 0.00032193 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-84 | 0.00005448 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-85 | 0.00039072 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-86 | 0.00002541 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-87 | 0.04893101 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-88 | 0.00093912 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-89 | 0.00107451 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-90 | 0.00104796 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-91 | 0.00055235 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-92 | 0.00008994 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-93 | 0.00024997 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-94 | 0.00003957 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-95 | 0.00231579 | False | uncovered inter-ward gap; semantics unverified |
| union-hole-96 | 0.00032838 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-97 | 0.00002052 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-98 | 0.00033623 | True | uncovered inter-ward gap; semantics unverified |
| union-hole-99 | 0.00124922 | False | uncovered inter-ward gap; semantics unverified |

Each ring is retained. Classification as a legitimate water/excluded area or a topology error requires independent dated evidence; area and shape alone cannot establish this.
Original ward polygons contain zero interior rings. The 100 rings occur in the dissolved union and represent enclosed areas uncovered by any ward, totalling 8.930360 km²; 60 are below the area screening threshold. Their adjacency to source wards is recorded in JSON. These are not explicit interior exclusions encoded in individual source polygons.
The JSON companion contains every ward, source name, validity reason, CRS check, per-ward holes, overlap geometry and ring geometry. Exterior coverage gaps remain unknowable without an official extent.
Recommended correction procedure: obtain the dated official ward dataset, reconcile ward identifiers and effective dates, compare shared edges and exclusions, record reviewer/source/checksum, then create a new version. Preserve this source version unchanged.