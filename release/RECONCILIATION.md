# Reconciliation: Chat agent handoff (2026-11-28) vs this analysis

Built 2026-11-28 from the City of Phoenix files in `data/raw/` (fingerprints in `SOURCES.md`). Scope throughout: weekdays, McDowell Rd to Northern Ave, crashes 2021-2025, vehicle-miles from the City's single-day 2026 intersection counts. Rates are crashes per million vehicle-miles. "Ratio" = a street's reverse-hour rate ÷ its own rate outside reverse hours.

## Crash rates and ratios

| Street | Reverse hours | Outside | Ratio | AM ratio | PM ratio | PM rate |
|---|---|---|---|---|---|---|
| 7th St | 12.3 → **12.59** | 7.7 → **7.75** | 1.6 → **1.62** | 1.07 → **1.10** | 2.21 → **2.22** | 17.0 → **17.21** |
| 7th Ave | 8.5 → **8.64** | 6.3 → **6.34** | 1.4 → **1.36** | 1.1 → **1.10** | 1.7 → **1.67** | 10.5 → **10.60** |
| 16th St | 8.0 → **7.90** | 8.4 → **8.21** | 1.0 → **0.96** | 0.8 → **0.79** | 1.1 → **1.13** | 9.6 → **9.26** |
| 19th Ave | 9.1 → **9.02** | 9.2 → **9.04** | 1.0 → **1.00** | 1.0 → **0.99** | 1.0 → **1.00** | 9.1 → **9.05** |
| Central Ave | 5.3 → **5.16** | 7.2 → **7.04** | 0.7 → **0.73** | 0.7 → **0.72** | 0.8 → **0.75** | 5.5 → **5.28** |

Handoff → **recomputed**. Every ratio agrees to within 0.04. Vehicle-miles here come from each stretch between neighbouring counted intersections (northbound arrivals at its north end + southbound arrivals at its south end, × its length). The handoff's exact vehicle-mile method wasn't documented.

## Excess crashes and persons injured, 2021-2025 (7th St + 7th Ave)

| Calculation | Handoff | Recomputed |
|---|---|---|
| Crashes, each street's own outside rate (most conservative) | 528 (370 + 158) | **538** (380 + 158) |
| Crashes, surrounding-streets pattern (the counter's method) | 640 (436 + 204) | **643** (441 + 202) |
| Crashes, street against street | not given | **505** (414 + 91) |
| Persons injured, own outside rate | 178 (116 + 62) | **181** (119 + 62) |
| Persons injured, surrounding-streets pattern | 217 (137 + 80) | **236** (149 + 87) |
| Per year, crashes | 105-130 | **108-129** (own and pattern); **101-129** with street against street |
| Per year, persons injured | 35-45 | **36-47** (own and pattern); **33-47** with street against street |

**Persons injured, pattern method:** this uses the comparison streets' *injury* pattern: their injury rate in reverse hours is 0.84× their other hours. The handoff appears to have applied their *crash* pattern (0.905×) to injuries. The injury pattern follows the glossary's definition of excess persons injured.

**"About 220 excess crashes during the new City study (2024-2025)"**: mislabelled in the handoff. The Midtown study did not exist in 2024. Recomputed, 2024 + 2025 = 260 (pattern method). **Not used.**

## Excess by year (pattern method, 2026 vehicle-miles held fixed)

| Year | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|
| Crashes | 97 | 146 | 140 | 159 | 101 |
| Persons injured | 27 | 46 | 61 | 72 | 29 |

## The counter (new; not in the handoff)

Starts 2025-05-21 (ADR 0003). The confirmed part runs from 2025-05-21 to 2025-12-31, the last crash record. Excess there: **41 crashes, 12 persons injured.** The estimate from 2026-01-01 to 2026-11-28 (237 weekdays) depends on which rate is projected:

| Projected at | Estimate since Jan 1, 2026 | Counter total as of 2026-11-28 |
|---|---|---|
| 2025's rate (101 crashes, 29 injured a year) | 92 crashes, 26 injured | **133 crashes, 39 injured** |
| 2021-2025 average (129 crashes, 47 injured a year) | 117 crashes, 43 injured | **158 crashes, 55 injured** |

**Decided (Jeremy, 2026-11-28; home ADR 0002): the counter uses the 2021-2025 average.** The 2025-rate row is kept for the method page.

## Crash costs (new; not in the handoff)

Excess crashes per year by severity (pattern method, both 7s, reverse hours): serious 2.4, minor 14.3, possible 13.0, no injury 100.1. Fatal crashes are excluded. Priced with FHWA per-crash unit costs (FHWA-SA-25-021, October 2025, 2024 dollars):

| | Reverse hours | Evening only |
|---|---|---|
| Direct (economic) cost per year | **$4.3M** | **$3.0M** |
| Comprehensive cost per year | $14.0M | $9.0M |
| City's 2021 estimate to remove and replace all reverse-lane signs, both streets | $2.30M in 2021 dollars = **$2.62M** in 2024 dollars (USDOT multiplier 1.14) | |

No published cost exists for ending only the evening reversal. The site claims "cost to the public", not "cost to the City", because the federal data separate government costs only as "state and local governments combined".

## Crash types and counts

| Figure | Handoff | Recomputed |
|---|---|---|
| Reverse-hour crashes (7th St / 7th Ave / 16th / 19th / Central) | 989 / 593 / 444 / 392 / 242 | **identical** |
| All crashes on each street | 2,445 / 1,714 / 1,716 / 1,644 / 992 | identical except 19th Ave **1,645** |
| Center-lane vehicle in reverse-hour crashes | 29% / 27% / 7% / 3% (7th St / 7th Ave / 16th / 19th) | **31% / 28% / 9% / 5%** (any unit coded Lane 0) |
| Same-direction sideswipes, share of reverse-hour crashes | 32% / 27% | **32% / 27%** |
| Head-on and opposite-direction sideswipes in reverse hours | 35 / 21 / 9 / 11 | **identical** |
| Persons injured in reverse-hour crashes on the 7s | 310 / 225 | **identical** |
| Fatal crashes in reverse hours, comparison streets | 0 / 0 / 0 | **16th St 3, 19th Ave 4, Central 0**: the handoff is wrong |
| Fatal crashes in reverse hours, 7s | 1 / 1 | **identical** (the same two crashes) |

## Traffic

| Figure | Handoff | Recomputed |
|---|---|---|
| Evening reverse-lane share, 7th St s/o Rose Ln | 17/hr (1%) | **17.0/hr (1.1%)** |
| All six reverse-lane sites, AM and PM | (table) | match to rounding |
| Weekday daily traffic (7th St / 7th Ave / 16th / 19th / Central) | 28,100 / 25,300 / 17,700 / 12,900 / 15,800 | **28,132 / 25,288 / 17,663 / 12,908 / 16,281** (tube sites placed McDowell-Northern by cross street) |

The City's lane-use files show three regular northbound lanes and two southbound, plus the center lane. That matches the corridor's layout (Jeremy, 2026-11-28).

## Not yet reproduced

These handoff figures need the 2018 counts in the 2021 study's appendices (E and F), which are not parsed yet:
- traffic down 30-37% from 2018 to 2026;
- the 2021 study's own counts implying about 35,000 vehicles a day;
- the 2014-2018 vs 2021-2025 crash comparison.

They also include about 950 restricted left turns in one day, which needs a list of which turns are restricted. None of these goes on the site until it is reproduced here.

## Handoff statements about the 2021 study, checked against its text

- **"It never calculated a crash rate":** not accurate. Page 1 says both corridors "experience crash rates that exceed the statewide averages" (its comparison is of crash-severity distributions against statewide figures). What holds: it never compared crashes **per mile driven** in reverse hours with other hours or with nearby streets.
- **"It saw the turn violations and didn't analyze them":** not accurate. Sections 11-12 (pp. 67-71) model prohibited left turns, but only for intersection **delay**, not for crashes.
- **"Same-direction sideswipes 2.3 times":** confirmed for 7th Avenue. The study says same-direction sideswipes occur "at 2.3 times the rate during standard" operation (Section 8). For 7th Street it gives a different comparison: sideswipes during reversible operation at 2.2 times the statewide average (Section 9).

## Data anomalies in the City's files (totals agree; not parsing errors)

- 7th Ave & Thomas, PM 6:15: northbound through = 0, against about 200-236 on either side.
- Reverse-lane site 67, northbound lane 1 at 12:00 = 2, against 69 and 50.
- Reverse-lane site 70, northbound lane 3 at 12:15 = 8, against 79 and 70.
- Tube site 69, southbound, drops from 347 at 9 PM to 69 at 10 PM.
- Five counted intersections have no matching crash-record location, so their neighbours span them: 7th Ave & US 10 ramps; 7th St & Med Center, Alive Ave, Central High School and US 10 ramps.
