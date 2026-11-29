# Sources

Every input file, kept exactly as received. The SHA-256 fingerprint proves a file hasn't been altered: anyone can recompute it (`shasum -a 256 <file>`) and compare. Scripts read only these files. Anything they unpack goes into the ignored `build/` folder.

## 2026: City of Phoenix Midtown Core Transportation Study (WSP)

Received from the City of Phoenix through a public records request (confirmed by Jeremy Thacker, 2026-11-28) as three zip files, downloaded 2026-11-25. The request number and date are still to be recorded here.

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
| `data/raw/2021-study/reverse-lanes-study-appendices-2021.pdf` | `82d3eeaf4ec4829bfa9d9a2a611fdec91c360c7b5ea6cdeefec8598b7d1849f4` | Appendices. E and F hold the November 27 and 29, 2018 turning counts (Traffic Research & Analysis, PDF pages 736-1455), read by `traffic_trend` for the peak-hour comparison. |

## 2010: City of Phoenix, reverse lane public hearing and City Council

Copies GOOD|GOAT holds (Jeremy Thacker's campaign files, saved 2025-06-07). The presentation and Council records are used for the traffic comparison (`traffic_trend`). All of these files are also the sources for the History page on safer7s.com; no calculation reads the task force minutes.

| File | SHA-256 | Contents |
|---|---|---|
| `data/raw/2010-city/2010-10-06_reverse-lanes-public-hearing-presentation.pdf` | `4b8e275a15eaa8240f805e5ee59865764fce293859aaae4edd260f6a1eb2bc6b` | Street Transportation Department presentation, "7th Avenue and 7th Street Reverse Lanes", reverse lane public hearing, Sunnyslope Community Center, October 6, 2010 (Kerry Wilcoxon, P.E.), 42 slides. **This is not a City file.** It is a capture from SlidePlayer, a slide-sharing site; each page shows SlidePlayer's controls. The December 14, 2010 minutes below record Mr. Wilcoxon presenting the history and previous studies to the Council. An official City copy is an open records item. Used: slide 26 (2005 daily traffic and the 2030 forecast, transcribed in `data/transcribed/`), slide 30 (traffic change 2005-2009), slide 31 (engineering findings). |
| `data/raw/2010-city/2010-08-31_ad-hoc-task-force-minutes.pdf` | `aaedf1872e66ff856720deb7de40d39249fc111ac40bc9a5444a57e73b118427` | Ad Hoc Task Force on the Reverse Lanes, minutes of its first meeting, August 31, 2010 (scanned, 4 pages): staff's overview of the lanes' history, earlier studies, crash histories and four operating scenarios with costs. |
| `data/raw/2010-city/2010-09-21_ad-hoc-task-force-minutes.pdf` | `375f93f2d293693659d87b802efee8e38b523fe77e41f17fff8ec7f97456bf1a` | Task Force minutes, September 21, 2010 (scanned, 4 pages): speeds, crashes by month, school zones, bus bays and the street capital budget. |
| `data/raw/2010-city/2010-11-22_ad-hoc-task-force-minutes_pages-1-5.pdf` | `e67cf10565f3c3fe2a3501a15a31d41b4de0b4ef1344f9dea9cb7d4b6dd38deb` | Task Force minutes, November 22, 2010 (scanned, 5 pages): results of the online survey (over 2,200 responses, 53% for removal), the three public meetings (119 comment cards: 54% to keep the lanes, 40% to remove them) and 109 emails; police citations in reverse-lane hours; the ranking of 22 options. **An excerpt we made:** pages 1-5 of a 108-page file whose SHA-256 is `d75662f695d3abcd54b57a5c96c288a2b774e93eb1a1ed9769f318314a2d4128`. Pages 6-108 are 103 copies of a residents' petition, "Eliminate the reverse lane on 7th Street and 7th Avenue," signed with private names and addresses; they are left out to protect the signers. Cut with `qpdf --empty --pages <file> 1-5 --` on 2026-11-28. |
| `data/raw/2010-city/2010-12-01_ad-hoc-task-force-minutes.pdf` | `f8641a1469cf4e1a2716f8f1ffcade689a3cf3109ae9585fb370aa683c6e76cf` | Task Force minutes, December 1, 2010 (scanned, 5 pages): the final show of hands (6 for Option 4, "Maintain lanes as is with education campaign and increased enforcement"; 3 for Option 19, "Remove reverse lanes and restripe 7th Street to 3 lanes southbound, 2 lanes northbound"), no consensus to remove or substantially change the lanes, and six recommendations if they stay. |
| `data/raw/2010-city/2010-12-14_city-council-report_reverse-lanes.pdf` | `355f7eb2b5b1fa21144c7166960af9ad1091608be27e368629f798b2892e6056` | City Council Report, policy agenda item 7, December 14, 2010: the Ad Hoc Task Force's recommendations (scanned, City Clerk stamp). |
| `data/raw/2010-city/2010-12-14_city-council-policy-session-minutes.pdf` | `3f6f3201c2c8b9667135dc4b45c1e3c6a39bbee64f528b06dd9ca3dac4048615` | City Council Policy Session minutes, December 14, 2010 (scanned). A one-year pilot removing the 7th Avenue reverse lanes got 4 votes for and 3 against and failed, as did a substitute study motion (4 for, 3 against) and a one-year removal of the reverse-lane signs on both streets (4 for, 2 against). The minutes record that the item "required a majority of the full Council to pass" (p. 6), five of nine seats. The Task Force recommendations then passed 5 to 1 (p. 7). |

## 2024: ADOT, Arizona Motor Vehicle Crash Facts, "State Adjusted Crash Costs" (Table 1-5)

Supplied by Jeremy Thacker on 2026-11-28 as a screenshot of the report's "Statewide Economic Loss Due to Motor Vehicle Crashes" page (Tables 1-4 and 1-5; source line "Crash Costs for Highway Safety Analysis (FHWA)"). The edition is identified as 2024 because the statewide fatality total divided by the fatality cost gives 1,228 deaths, ADOT's published 2024 count. The report is at https://azdot.gov/sites/default/files/2025-07/2024-Crash-Facts.pdf. azdot.gov refuses automated downloads, so the PDF itself is not archived here yet. Adding it, and checking the page number and the basis text, is an open item.

| File | SHA-256 | Contents |
|---|---|---|
| `data/raw/adot/2024-crash-facts_economic-loss-page.png` | `25c01c3eaf252ed0221d7594dcde7c84b7d463c9ba5b7662c93d2531d44ac43a` | Per-unit costs: fatality $9,515,371; suspected serious injury $550,499; suspected minor injury $149,132; possible injury $103,145; property damage only $10,680. The statewide totals show the injury values apply per person and the property-damage value per crash. Used only for the "Arizona's own crash costs" line (`costs.*.adot_per_year`). |

## OpenStreetMap street extract (background map only)

| File | SHA-256 | Contents |
|---|---|---|
| `data/raw/osm/midtown_roads_2026-11-28.json` | `9195b55a46e7b4e7d0ccee6981714cf87a69abc588d0504876a8794e15102382` | Roads and light rail in 33.452-33.572 N, 112.115-112.030 W, from the Overpass API (overpass-api.de), OSM data as of 2026-11-28T18:50:51Z. (c) OpenStreetMap contributors, ODbL 1.0. It is used only to draw `release/basemap.webp`, never in any calculation. |

## Transcribed figures

`data/transcribed/` holds numbers typed from a source above that has no text layer (the 2010 slide 26). Its README names the source page; the tests pin every value.

## Reference (not an input)

`reference/chat-handoff_2026-11-28_site_data.json` is the Chat agent's results from 2026-11-28. Reconciliation checks the recomputed figures against it. Nothing on the site reads it.
