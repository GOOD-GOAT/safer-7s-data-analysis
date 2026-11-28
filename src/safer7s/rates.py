"""Crash rates per million vehicle-miles, reverse-hour ratios, excess crashes and the counter.

Method (home repo ADR 0001 and CONTEXT.md):

Vehicle-miles. The City counted every turning movement at each study-street intersection on one
Tuesday (the 7s on 2026-04-28, the comparison streets on 2026-05-05) for 5-10 AM, 11 AM-2 PM and
3-7 PM. Along a street, order the counted intersections south to north. Traffic on the stretch
between two neighbours A (south) and B (north) is:
    northbound = everything arriving at B on its Northbound approach (it just drove the stretch)
    southbound = everything arriving at A on its Southbound approach
Vehicle-miles for an hour = (northbound + southbound) x the stretch's length, summed over the
stretches between McDowell Rd and Northern Ave. Stretch length comes from the intersections'
latitudes (taken from the City's own crash records at those intersections).

Rates. crash rate = crashes in a window over 2021-2025 weekdays / (that window's weekday vehicle-
miles x the number of weekdays) x 1,000,000. Holidays are not removed (stated on the method page).

Excess crashes (three calculations, shown side by side; the counter uses "pattern"):
    pattern  - the 7s' reverse-hour rate if it changed the way the comparison streets' rates do:
               expected = own outside rate x comparison streets' reverse-hour ratio
    own      - the 7s' reverse-hour rate if it equalled the street's own outside rate
    street   - the 7s' reverse-hour rate if it equalled the comparison streets' reverse-hour rate
Excess = observed crashes - expected crashes for the same vehicle-miles. Same for persons injured.
"""
from __future__ import annotations

import datetime as dt
import math

import pandas as pd

from . import crashes as cr
from . import paths

MILES_PER_DEGREE_LAT = 69.05
WINDOWS = {"am": cr.AM_REVERSE_HOURS, "pm": cr.PM_REVERSE_HOURS, "outside": cr.OUTSIDE_HOURS}
COMPARISON = ("16th St", "19th Ave", "Central Ave")
STUDY_START, STUDY_END = dt.date(2021, 1, 1), dt.date(2025, 12, 31)
COUNTER_START = dt.date(2025, 5, 21)  # ADR 0003: the council chose another study

# Mile roads, south to north, for one-mile segments (latitude where they cross the study streets
# is measured from the crash records; these are labels and order only).
MILE_ROADS = ["MCDOWELL RD", "THOMAS RD", "INDIAN SCHOOL RD", "CAMELBACK RD", "BETHANY HOME RD",
              "GLENDALE AVE", "NORTHERN AVE"]


def weekdays(a: dt.date, b: dt.date) -> int:
    """Mon-Fri dates from a to b inclusive."""
    days = (b - a).days + 1
    return sum(1 for i in range(days) if (a + dt.timedelta(i)).weekday() < 5)


def intersection_latitudes(units: pd.DataFrame) -> pd.DataFrame:
    """Median latitude of crashes recorded AT each study-street intersection (offset 0), by name."""
    c = cr.to_crashes(units)
    at = c[(c["offset_feet"].fillna(0) == 0)]
    rows = []
    for street, key in cr.STREETS.items():
        a = at[at["route"].str.startswith(key)].groupby("cross_street")["latitude"].median()
        b = at[at["cross_street"].str.startswith(key)].groupby("route")["latitude"].median()
        both = pd.concat([a, b]).groupby(level=0).median()
        rows += [{"study_street": street, "cross_street": k, "latitude": v} for k, v in both.items()]
    return pd.DataFrame(rows)


def _match_cross(name: str, known: pd.Series) -> str | None:
    """Match a count-sheet cross-street name ('DUNLAP AVE') to a crash-record name."""
    name = " ".join(name.upper().split())
    if name in set(known):
        return name
    first = name.split()[0]
    hits = [k for k in known if k.split() and k.split()[0] == first]
    return hits[0] if len(hits) == 1 else None


def hourly_approach_volumes(counts: pd.DataFrame) -> pd.DataFrame:
    """Vehicles per hour on each intersection's Northbound and Southbound approaches."""
    c = counts[counts["approach"].isin(["Northbound", "Southbound"])].copy()
    c["hour"] = c["interval_start"].str.slice(0, 2).astype(int)
    return (c.groupby(["study_street", "location_id", "cross_street", "approach", "hour"])["volume"]
             .sum().unstack("approach", fill_value=0).reset_index())


def stretches(counts: pd.DataFrame, lats: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Hourly two-way volume and length of each stretch between neighbouring counted intersections."""
    vol = hourly_approach_volumes(counts)
    notes, rows = [], []
    for street, g in vol.groupby("study_street"):
        known = lats[lats["study_street"] == street].set_index("cross_street")["latitude"]
        locs = g[["location_id", "cross_street"]].drop_duplicates()
        locs["match"] = locs["cross_street"].map(lambda n: _match_cross(n, pd.Series(known.index)))
        for _, r in locs[locs["match"].isna()].iterrows():
            notes.append(f"{street}: no latitude for count location {r.location_id} {r.cross_street}; bridged by its neighbours")
        locs = locs.dropna(subset=["match"]).copy()
        locs["latitude"] = locs["match"].map(known)
        locs = locs[locs["latitude"].between(cr.LAT_SOUTH - 0.002, cr.LAT_NORTH + 0.002)].sort_values("latitude")
        ordered = list(locs.itertuples())
        for a, b in zip(ordered, ordered[1:]):
            miles = (b.latitude - a.latitude) * MILES_PER_DEGREE_LAT
            nb = g[g.location_id == b.location_id].set_index("hour")["Northbound"]
            sb = g[g.location_id == a.location_id].set_index("hour")["Southbound"]
            hours = sorted(set(nb.index) | set(sb.index))
            for h in hours:
                rows.append({"study_street": street, "from": a.cross_street, "to": b.cross_street,
                             "lat_from": a.latitude, "lat_to": b.latitude, "miles": miles, "hour": h,
                             "northbound": int(nb.get(h, 0)), "southbound": int(sb.get(h, 0))})
    s = pd.DataFrame(rows)
    s["vehicles"] = s["northbound"] + s["southbound"]
    s["vehicle_miles"] = s["vehicles"] * s["miles"]
    return s, notes


def window_vmt(stretch: pd.DataFrame) -> pd.DataFrame:
    """Weekday vehicle-miles per street per window (one count day)."""
    out = {}
    for w, hours in WINDOWS.items():
        out[w] = stretch[stretch["hour"].isin(hours)].groupby("study_street")["vehicle_miles"].sum()
    v = pd.DataFrame(out)
    v["reverse"] = v["am"] + v["pm"]
    return v


def rate_table(crashes: pd.DataFrame, vmt: pd.DataFrame, n_weekdays: int, value: str = "crashes") -> pd.DataFrame:
    """Rates per million vehicle-miles by street and window, plus reverse-hour ratios."""
    c = crashes.copy()
    c["n"] = 1 if value == "crashes" else c["persons_injured"]
    counts = c.groupby(["street", "window"])["n"].sum().unstack(fill_value=0)
    counts["reverse"] = counts.get("am", 0) + counts.get("pm", 0)
    t = pd.DataFrame(index=vmt.index)
    for w in ["am", "pm", "reverse", "outside"]:
        t[f"{w}_n"] = counts[w].reindex(t.index).fillna(0).astype(int)
        t[f"{w}_vmt"] = vmt[w] * n_weekdays
        t[f"{w}_rate"] = t[f"{w}_n"] / t[f"{w}_vmt"] * 1e6
    for w in ["am", "pm", "reverse"]:
        t[f"{w}_ratio"] = t[f"{w}_rate"] / t["outside_rate"]
    return t


def pooled_ratio(t: pd.DataFrame, streets, w: str = "reverse") -> float:
    """Comparison streets' combined reverse-hour ratio (pooled crashes over pooled vehicle-miles)."""
    s = t.loc[list(streets)]
    return (s[f"{w}_n"].sum() / s[f"{w}_vmt"].sum()) / (s["outside_n"].sum() / s["outside_vmt"].sum())


def pooled_rate(t: pd.DataFrame, streets, w: str = "reverse") -> float:
    s = t.loc[list(streets)]
    return s[f"{w}_n"].sum() / s[f"{w}_vmt"].sum() * 1e6


def excess(t: pd.DataFrame, streets=cr.REVERSE_LANE_STREETS, windows=("am", "pm")) -> pd.DataFrame:
    """Excess over the study period by street, window and method (pattern / own / street)."""
    rows = []
    for w in windows:
        pattern = pooled_ratio(t, COMPARISON, w)
        comp_rate = pooled_rate(t, COMPARISON, w)
        for s in streets:
            r = t.loc[s]
            observed, vmt = r[f"{w}_n"], r[f"{w}_vmt"]
            expected = {
                "pattern": r["outside_rate"] * pattern * vmt / 1e6,
                "own": r["outside_rate"] * vmt / 1e6,
                "street": comp_rate * vmt / 1e6,
            }
            for m, e in expected.items():
                rows.append({"street": s, "window": w, "method": m, "observed": int(observed),
                             "expected": e, "excess": observed - e})
    return pd.DataFrame(rows)


def counter(crashes: pd.DataFrame, t: pd.DataFrame, t_inj: pd.DataFrame, as_of: dt.date) -> dict:
    """Confirmed excess from COUNTER_START to the last record, then an estimate to as_of (pattern method)."""
    last = crashes["datetime"].max().date() if hasattr(crashes["datetime"].max(), "date") else STUDY_END
    n_all = weekdays(STUDY_START, STUDY_END)
    out = {"start": COUNTER_START.isoformat(), "confirmed_through": last.isoformat(), "as_of": as_of.isoformat()}
    for label, table, col in (("crashes", t, None), ("persons_injured", t_inj, "persons_injured")):
        ex = excess(table)
        ex = ex[ex["method"] == "pattern"]
        per_weekday_expected = ex.groupby(["street", "window"])["expected"].sum() / n_all
        # confirmed: observed in the counter window minus expected for that many weekdays
        win = crashes[(crashes["date"] >= COUNTER_START) & crashes["reverse_lane_street"] & crashes["reverse_hours"]]
        observed = len(win) if col is None else int(win[col].sum())
        n_conf = weekdays(COUNTER_START, last)
        confirmed = observed - per_weekday_expected.sum() * n_conf
        annual = ex["excess"].sum() / 5
        per_weekday_excess = ex["excess"].sum() / n_all
        n_est = weekdays(last + dt.timedelta(1), as_of) if as_of > last else 0
        estimated = per_weekday_excess * n_est
        out[label] = {"confirmed": confirmed, "estimated_since_last_record": estimated,
                      "total": confirmed + estimated, "per_year_2021_2025": annual,
                      "per_weekday_2021_2025": per_weekday_excess}
    return out


def build(as_of: dt.date | None = None) -> dict:
    """Everything the site needs from crashes + counts. Requires build/counts/intersection_15min.csv."""
    as_of = as_of or dt.date.today()
    units = cr.load_units()
    crashes = cr.study_crashes()
    crashes["date"] = pd.to_datetime(crashes["datetime"]).dt.date
    counts = pd.read_csv(paths.BUILD / "counts" / "intersection_15min.csv")
    lats = intersection_latitudes(units)
    stretch, notes = stretches(counts, lats)
    vmt = window_vmt(stretch)
    n = weekdays(STUDY_START, STUDY_END)
    t = rate_table(crashes, vmt, n)
    t_inj = rate_table(crashes, vmt, n, value="persons_injured")
    out_dir = paths.BUILD / "rates"
    out_dir.mkdir(parents=True, exist_ok=True)
    stretch.to_csv(out_dir / "stretches.csv", index=False)
    t.to_csv(out_dir / "rates_crashes.csv")
    t_inj.to_csv(out_dir / "rates_persons_injured.csv")
    ex = excess(t)
    ex_inj = excess(t_inj)
    ex.to_csv(out_dir / "excess_crashes.csv", index=False)
    ex_inj.to_csv(out_dir / "excess_persons_injured.csv", index=False)
    return {"rates": t, "rates_injured": t_inj, "excess": ex, "excess_injured": ex_inj,
            "counter": counter(crashes, t, t_inj, as_of), "notes": notes, "stretches": stretch,
            "weekdays": n, "crashes": crashes}


if __name__ == "__main__":
    r = build()
    pd.set_option("display.width", 200)
    print(r["rates"].round(2).T)
    print(r["excess"].groupby(["method", "street"])["excess"].sum().round(0))
    print(r["counter"])
    print("\n".join(r["notes"]))
