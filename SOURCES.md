# Sources

Every input file, kept exactly as received. The SHA-256 fingerprint proves a file hasn't been altered: anyone can recompute it (`shasum -a 256 <file>`) and compare. Scripts read only these files. Anything they unpack goes into the ignored `build/` folder.

## 2026: City of Phoenix Midtown Core Transportation Study (WSP)

Received from the City of Phoenix as three zip files, downloaded 2026-11-25. Per the Chat agent's handoff, the material came through a public records request. The request number and date are still to be confirmed.

| File | SHA-256 | Contents |
|---|---|---|
| `data/raw/2026-midtown-study/Crash_Data.zip` | `0136e90ac9828d43d932e180271c2ca459a055b329803c17cc302d5a37729341` | `Phoenix Midtown Crashes_2021_2025.xlsx`: 32,460 vehicle-unit rows, 15,725 crashes, 2021-01-01 to 2025-12-31, the whole study area (19th Ave to 16th St, McDowell to Dunlap). Also `Crash definition tables.xls` (ADOT code tables). Workbook metadata: created 2025-11-25 by WSP, folder "Good Goat Shared Data". |
| `data/raw/2026-midtown-study/Intersection_Data.zip` | `392bb4b8e32073dd7eb6ddc4308fea7baa44acf5294e805fce2222b2d543a1f8` | 2026 intersection turning counts (15-minute summaries), queue data and lane-use data, collected by All Traffic Data for the City (study AZ-37145). The 7s were counted 2026-04-28; 16th St, 19th Ave and Central on 2026-05-05. |
| `data/raw/2026-midtown-study/Segment_Data.zip` | `91aba6632e1b97a6619ed7d87b650147a6ba2b398c518a071ad9492ffd07a676` | 2026 segment volume/speed tube counts (2026-04-28 to 05-09) and reverse-lane utilization counts. |

## 2021: Burgess & Niple, "7's Reverse Lane Study" (Technical Memorandum, December 2021)

The copies GOOD|GOAT holds. The City publishes the study at https://www.phoenix.gov/content/dam/phoenix/streetssite/documents/reverse_lane_study_december_2021.pdf. Whether these bytes match the City's current copy has not been checked yet.

| File | SHA-256 | Contents |
|---|---|---|
| `data/raw/2021-study/reverse-lanes-study-2021.pdf` | `c29c007f0e46a05ac626e13b4d6cece36de44752c9076b9238e02811d215a1f0` | The study (project ST89340552-1). |
| `data/raw/2021-study/reverse-lanes-study-appendices-2021.pdf` | `82d3eeaf4ec4829bfa9d9a2a611fdec91c360c7b5ea6cdeefec8598b7d1849f4` | Appendices. E and F hold the November 27 and 29, 2018 turning counts (Traffic Research & Analysis). |

## OpenStreetMap street extract (background map only)

| File | SHA-256 | Contents |
|---|---|---|
| `data/raw/osm/midtown_roads_2026-11-28.json` | `9195b55a46e7b4e7d0ccee6981714cf87a69abc588d0504876a8794e15102382` | Roads and light rail in 33.452-33.572 N, 112.115-112.030 W, from the Overpass API (overpass-api.de), OSM data as of 2026-11-28T18:50:51Z. (c) OpenStreetMap contributors, ODbL 1.0. It is used only to draw `release/basemap.webp`, never in any calculation. |

## Reference (not an input)

`reference/chat-handoff_2026-11-28_site_data.json` is the Chat agent's results from 2026-11-28. Reconciliation checks the recomputed figures against it. Nothing on the site reads it.
