"""Traffic on the 7s is down, not up: today's counts against what the City counted and forecast before (Jeremy, 2026-11-28).

Two comparisons, each like for like:

1. **Peak hour since the 2021 study.** The 2021 study (Burgess & Niple) based its findings on turning counts taken
   November 27 and 29, 2018 (Traffic Research & Analysis, appendices E and F). The City counted the same
   intersections again on April 28, 2026. For each intersection between McDowell Rd and Northern Ave counted both
   times, this takes the morning southbound and evening northbound approach volume (every vehicle arriving
   from that direction, all turns included) in that count's peak hour. "Peak hour" follows the 2018 sheets' own
   definition: the busiest hour for the whole intersection within the counted period (6:30-8:30 AM and
   4-6 PM in 2018; the 2026 search is limited to the same hours).

2. **Daily traffic since 2010.** The City's October 6, 2010 public-hearing presentation (slide 26) gives each
   one-mile stretch's daily traffic in 2005 ("City of Phoenix Traffic Volume Map") and its 2030 forecast ("MAG
   Model"), transcribed in data/transcribed/. The City's 2026 24-hour tube counts (two directions, one weekday)
   sit inside four of those stretches on each street; each is compared with its stretch.

What the documents themselves said (no calculation): the 2010 deck's slide 30 reports a 30% fall in daily traffic on
the reverse-lane streets from 2005 to 2009 (14% citywide), and slide 31 concludes "Removal would result in loss of
capacity with same demand." The 2021 study gives no traffic forecast anywhere (searched, study and appendices); it
says only that "Future growth (from 2007 to present day and future cases) will likely result in increased
congestion" (p. 9). Its daily volumes (7th Ave 35,000-62,000, 7th St 46,000-65,000; pp. 15 and 27) were estimated
from the peak-period counts, not counted over 24 hours, so they are reported but not compared (claims rules).

Not adjusted for season: the 2018 counts are late November, the 2026 counts late April, each a single weekday.
"""
from __future__ import annotations

import hashlib
import re

import pandas as pd
import pdfplumber

from . import paths

APPENDICES = paths.RAW / "2021-study" / "reverse-lanes-study-appendices-2021.pdf"
SLIDE26 = paths.ROOT / "data" / "transcribed" / "2010-presentation_slide26_daily-volumes.csv"
COUNT_SHEET_PAGES = range(700, 1500)  # 0-based page indexes; the 2018 count sheets are on PDF pages 736-1455

# 2018 sheet name -> 2026 count location, McDowell Rd to Northern Ave. Two 2026 names differ from 2018:
# "MED CENTER" is the VA Medical Center / Glenrosa signal and "CENTRAL HIGH SCHOOL" is Campbell Ave.
MATCH = {
    "7th Ave": {"MCDOWELL RD": "7TH AVE & MCDOWELL RD", "ENCANTO BLVD": "7TH AVE & ENCANTO BLVD",
                "THOMAS RD": "7TH AVE & THOMAS RD", "EARLL DR": "7TH AVE & EARLL DR", "OSBORN RD": "7TH AVE & OSBORN RD",
                "INDIAN SCHOOL RD": "7TH AVE & INDIAN SCHOOL RD", "CAMPBELL AVE": "7TH AVE & CAMPBELL AVE",
                "CAMELBACK RD": "7TH AVE & CAMELBACK RD", "MISSOURI AVE": "7TH AVE & MISSOURI AVE",
                "BETHANY HOME RD": "7TH AVE & BETHANY HOME RD", "MARYLAND AVE": "7TH AVE & MARYLAND AVE",
                "GLENDALE AVE": "7TH AVE & GLENDALE AVE", "NORTHERN AVE": "7TH AVE & NORTHERN AVE"},
    "7th St": {"MCDOWELL RD": "7TH ST & MCDOWELL RD", "PALM LN": "7TH ST & PALM LN", "VIRGINIA AVE": "7TH ST & VIRGINIA AVE",
               "THOMAS RD": "7TH ST & THOMAS RD", "OSBORN RD": "7TH ST & OSBORN RD",
               "INDIAN SCHOOL RD": "7TH ST & INDIAN SCHOOL RD", "VA MED/ GLENROSA": "7TH ST & MED CENTER",
               "CAMPBELL AVE": "7TH ST & CENTRAL HIGH SCHOOL", "HIGHLAND AVE": "7TH ST & HIGHLAND AVE",
               "CAMELBACK RD": "7TH ST & CAMELBACK RD", "MISSOURI AVE": "7TH ST & MISSOURI AVE",
               "BETHANY HOME RD": "7TH ST & BETHANY HOME RD", "ROSE LANE": "7TH ST & ROSE LN",
               "MARYLAND AVE": "7TH ST & MARYLAND AVE", "GLENDALE AVE": "7TH ST & GLENDALE AVE",
               "NORTHERN AVENUE": "7TH ST & NORTHERN AVE"},
}
WINDOWS_2026 = {"AM": ("06:30", "08:15"), "PM": ("16:00", "17:45")}  # interval starts: the hours counted in 2018
APPROACH = {"AM": ("Southbound", slice(0, 4)), "PM": ("Northbound", slice(8, 12))}  # 2018 Pk Vol columns: SB, WB, NB, EB x (LT, Thru, RT, U)

DOCUMENTS = {
    "presentation_2010": {
        "source": "City of Phoenix Street Transportation Department, reverse lane public hearing presentation, October 6, 2010 (Kerry Wilcoxon, P.E.); copy as archived (a SlidePlayer capture)",
        "reverse_lane_streets_daily_traffic_change_2005_2009": -0.30,
        "citywide_daily_traffic_change_2005_2009": -0.14,
        "change_slide": 30,
        "conclusion": "Removal would result in loss of capacity with same demand",
        "conclusion_slide": 31,
    },
    "council_2010": {
        "source": "City Council Policy Session minutes, December 14, 2010",
        # Minutes pp. 6-7. Nine seats; Johnson and DiCiccio absent, Neely by phone and gone before the sign vote.
        # The "majority of the full Council" sentence is written in the paragraph on the substitute motion and
        # speaks of "the item"; the pilot and sign motions are recorded only as "failed". Never attach the reason
        # to the pilot motion alone (corrected 2026-11-28).
        "motions": [
            {"motion": "one-year pilot removing the 7th Avenue reverse lanes (three lanes southbound, two northbound), with the Task Force recommendations", "for": 4, "against": 3, "result": "failed", "page": 6},
            {"motion": "substitute: staff to research the idea and return after the first of the year with costs and traffic impact, with the Task Force recommendations", "for": 4, "against": 3, "result": "failed", "page": 6},
            {"motion": "remove the reverse-lane signs on 7th Street and 7th Avenue for one year", "for": 4, "against": 2, "result": "failed", "page": 7},
            {"motion": "accept the Ad Hoc Task Force recommendations", "for": 5, "against": 1, "result": "passed", "page": 7},
        ],
        "majority_rule": "Due to the nature of the item, it required a majority of the full Council to pass.",
        "majority_rule_page": 6,
        "full_council_seats": 9,
    },
    "study_2021": {
        "source": "Burgess & Niple, 7's Reverse Lane Study, December 2021",
        "numeric_traffic_forecast": None,
        "growth_statement": "Future growth (from 2007 to present day and future cases) will likely result in increased congestion and travel delays",
        "growth_statement_page": 9,
        "estimated_daily_range": {"7th Ave": [35000, 62000], "7th St": [46000, 65000]},
        "estimated_daily_note": "estimated from the 2018 peak-period counts (K-factor 8%), not counted over 24 hours",
    },
}


def _cross_of(name: str) -> str:
    """'N 7TH ST & E OSBORN RD' -> 'OSBORN RD'; '7TH STREET & NORTHERN AVENUE' -> 'NORTHERN AVENUE'."""
    x = name.split("&", 1)[1].strip()
    return re.sub(r"^(At |E |W )", "", x).replace(" (Central High School)", "").strip()


def counts_2018() -> pd.DataFrame:
    """Peak-hour approach volumes from the 2018 count sheets in the 2021 appendices (vehicles only).

    Reading 800 pages takes a few minutes, so the result is cached in build/ under the appendices' fingerprint.
    """
    fp = hashlib.sha256(APPENDICES.read_bytes()).hexdigest()[:16]
    cache = paths.BUILD / "counts" / f"turning_2018_{fp}.csv"
    if cache.exists():
        return pd.read_csv(cache, dtype={"am_peak_2018": str, "pm_peak_2018": str})
    df = _parse_2018()
    cache.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(cache, index=False)
    return df


def _parse_2018() -> pd.DataFrame:
    rows, cur, kind, per = {}, None, None, None
    with pdfplumber.open(APPENDICES) as pdf:
        for i in COUNT_SHEET_PAGES:
            text = pdf.pages[i].extract_text() or ""
            for line in text.split("\n"):
                if m := re.search(r"Intersection ID:\s*(\d+)\s+(.*\S)", line):
                    cur = {"sheet_id": m.group(1), "name": m.group(2), "page": i + 1}
                if m := re.search(r"Count Date:\s*(\d+/\d+/\d+)", line):
                    cur["date"] = m.group(1)
                if m := re.search(r"(AM|MID|PM) Peak Hr:\s*(\d+:\d+)", line):
                    per = m.group(1); cur[per + "_peak"] = m.group(2)
                if m := re.search(r"Pk Vol\s+((?:\d+\s+){16}\d+)", line):
                    cur[per] = list(map(int, m.group(1).split()))
                if m := re.search(r"^(\w[\w ]*?) Page \d+ of \d+$", line.strip()):
                    kind = m.group(1)
                    if kind == "Vehicles" and cur and "AM" in cur and "PM" in cur:
                        rows[cur["name"]] = cur  # repeated sheets (7th St McDowell-Osborn appear twice) collapse
    out = []
    for r in rows.values():
        street = "7th St" if re.search(r"7TH (ST|STREET)\b", r["name"]) else "7th Ave"
        cross = _cross_of(r["name"])
        if cross not in MATCH[street]:
            continue
        out.append({"street": street, "cross_2018": cross, "location_2026": MATCH[street][cross], "date_2018": r["date"],
                    "am_peak_2018": r["AM_peak"], "pm_peak_2018": r["PM_peak"],
                    "am_sb_2018": sum(r["AM"][APPROACH["AM"][1]]), "pm_nb_2018": sum(r["PM"][APPROACH["PM"][1]]),
                    "source_page": r["page"]})
    return pd.DataFrame(out)


def counts_2026() -> pd.DataFrame:
    x = pd.read_parquet(paths.BUILD / "counts" / "intersection_15min.parquet")
    out = []
    for loc, g in x[x["study_street"].isin(["7th St", "7th Ave"])].groupby("location_name"):
        row = {"location_2026": loc, "date_2026": g["count_date"].iloc[0]}
        for per, (lo, hi) in WINDOWS_2026.items():
            p = g[(g["period"] == per) & g["interval_start"].between(lo, hi)]
            total = p.groupby("interval_start")["volume"].sum().sort_index()
            hourly = total.rolling(4).sum().dropna()
            start = total.index[total.index.get_loc(hourly.idxmax()) - 3]
            hour = total.index[total.index.get_loc(start): total.index.get_loc(start) + 4]
            approach = APPROACH[per][0]
            row[f"{per.lower()}_peak_2026"] = start
            row[f"{per.lower()}_{'sb' if per == 'AM' else 'nb'}_2026"] = int(p[p["interval_start"].isin(hour) & p["approach"].eq(approach)]["volume"].sum())
        out.append(row)
    return pd.DataFrame(out)


def peak_hour() -> dict:
    m = counts_2018().merge(counts_2026(), on="location_2026", how="left", validate="one_to_one")
    assert m["am_sb_2026"].notna().all(), "every 2018 intersection must have a 2026 count"
    streets = {}
    for street, g in m.groupby("street"):
        streets[street] = {"intersections": int(len(g))}
        for k in ("am_sb", "pm_nb"):
            a, b = int(g[f"{k}_2018"].sum()), int(g[f"{k}_2026"].sum())
            ch = g[f"{k}_2026"] / g[f"{k}_2018"] - 1
            streets[street][k] = {"y2018": a, "y2026": b, "change": round(b / a - 1, 3),
                                  "change_min": round(float(ch.min()), 3), "change_max": round(float(ch.max()), 3)}
    rows = m.assign(am_change=(m["am_sb_2026"] / m["am_sb_2018"] - 1).round(3),
                    pm_change=(m["pm_nb_2026"] / m["pm_nb_2018"] - 1).round(3))
    return {"definition": "peak-direction approach volume (all turns) in the intersection's busiest hour: morning southbound (counted 6:30-8:30 AM), evening northbound (4-6 PM); same intersections, McDowell Rd to Northern Ave",
            "dates_2018": sorted(m["date_2018"].unique().tolist()), "dates_2026": sorted(m["date_2026"].unique().tolist()),
            "streets": streets, "intersections": rows.to_dict(orient="records")}


def daily(sites: list[dict], segments: list[dict]) -> dict:
    """2026 weekday tube counts against the 2010 deck's 2005 count and 2030 forecast for the same one-mile stretch."""
    s26 = pd.read_csv(SLIDE26)
    out = []
    for seg in segments:
        if seg["street"] not in ("7th St", "7th Ave"):
            continue
        inside = [s for s in sites if s["study_street"] == seg["street"] and s.get("latitude") is not None
                  and seg["lat_south"] <= s["latitude"] < seg["lat_north"]]
        ref = s26[(s26["street"] == seg["street"]) & (s26["segment"] == seg["segment"])]
        if not inside or ref.empty:
            continue
        assert len(inside) == 1, f"one tube site per stretch expected: {seg['street']} {seg['segment']}"
        v, r = inside[0]["volume"], ref.iloc[0]
        out.append({"street": seg["street"], "segment": seg["segment"], "site_2026": inside[0]["location"],
                    "y2005": int(r["adt_2005"]), "forecast_2030": int(r["adt_2030_forecast"]), "y2026": int(v),
                    "forecast_growth": round(r["adt_2030_forecast"] / r["adt_2005"] - 1, 3),
                    "change_vs_2005": round(v / r["adt_2005"] - 1, 3),
                    "change_vs_forecast": round(v / r["adt_2030_forecast"] - 1, 3)})
    d = pd.DataFrame(out)
    tot = d.groupby("street")[["y2005", "forecast_2030", "y2026"]].sum()
    streets = {st: {"stretches": int((d["street"] == st).sum()), "y2005": int(t.y2005), "forecast_2030": int(t.forecast_2030),
                    "y2026": int(t.y2026), "forecast_growth": round(t.forecast_2030 / t.y2005 - 1, 3),
                    "change_vs_2005": round(t.y2026 / t.y2005 - 1, 3), "change_vs_forecast": round(t.y2026 / t.forecast_2030 - 1, 3)}
               for st, t in tot.iterrows()}
    return {"definition": "vehicles per day, both directions. 2005 and 2030 forecast: 2010 City presentation slide 26 (transcribed). 2026: City 24-hour tube count, one weekday, inside the same one-mile stretch",
            "streets": streets, "stretches": out}


def traffic_trend(sites: list[dict], segments: list[dict]) -> dict:
    return {"peak_hour": peak_hour(), "daily": daily(sites, segments), "documents": DOCUMENTS,
            "not_adjusted": "no seasonal adjustment: 2018 counts late November, 2026 counts late April, one weekday each"}
