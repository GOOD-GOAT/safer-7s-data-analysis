"""The data release the website renders: release/site_data.json plus release/reconciliation.md.

Every figure here is computed from data/raw by this package. The Chat agent's 2026-11-28 results
(reference/) are read ONLY to print the side-by-side reconciliation; nothing published comes from them.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

import pandas as pd

from . import crashes as cr
from . import paths
from . import rates as R
from . import costs
from . import lanes
from . import hourly_traffic as HT
from . import am_pm
from . import traffic_trend as TT

RELEASE = paths.ROOT / "release"
MILE_SEGMENTS = [("McDowell–Thomas", "MCDOWELL RD", "THOMAS RD"),
                 ("Thomas–Indian School", "THOMAS RD", "INDIAN SCHOOL RD"),
                 ("Indian School–Camelback", "INDIAN SCHOOL RD", "CAMELBACK RD"),
                 ("Camelback–Bethany Home", "CAMELBACK RD", "BETHANY HOME RD"),
                 ("Bethany Home–Glendale", "BETHANY HOME RD", "GLENDALE AVE"),
                 ("Glendale–Northern", "GLENDALE AVE", "NORTHERN AVE")]


def _r(x, n=2):
    return None if pd.isna(x) else round(float(x), n)


def segment_rates(crashes: pd.DataFrame, stretch: pd.DataFrame, lats: pd.DataFrame, n_weekdays: int) -> list[dict]:
    """Crash rates per one-mile segment (mile road to mile road) for the corridor heat map."""
    out = []
    for street in cr.STREETS:
        known = lats[lats["study_street"] == street].set_index("cross_street")["latitude"]
        s = stretch[stretch["study_street"] == street]
        for name, south, north in MILE_SEGMENTS:
            a = R._match_cross(south, pd.Series(known.index)); b = R._match_cross(north, pd.Series(known.index))
            if a is None or b is None:
                continue
            lo, hi = known[a], known[b]
            ov = ((s[["lat_to"]].clip(upper=hi).values.ravel() - s[["lat_from"]].clip(lower=lo).values.ravel())
                  / (s["lat_to"] - s["lat_from"]).values).clip(0, 1)
            seg_vmt = s.assign(vm=s["vehicle_miles"] * ov)
            c = crashes[(crashes["street"] == street) & crashes["latitude"].between(lo, hi, inclusive="left")]
            row = {"street": street, "segment": name, "lat_south": _r(lo, 5), "lat_north": _r(hi, 5)}
            for w, hours in [("reverse", R.WINDOWS["am"] + R.WINDOWS["pm"]), ("outside", R.WINDOWS["outside"]),
                             ("pm", R.WINDOWS["pm"]), ("am", R.WINDOWS["am"])]:
                vm = seg_vmt[seg_vmt["hour"].isin(hours)]["vm"].sum() * n_weekdays
                n = int((c["window"].isin(["am", "pm"]) if w == "reverse" else c["window"].eq(w)).sum())
                row[f"{w}_n"] = n
                row[w] = _r(n / vm * 1e6) if vm else None
            for w in ("reverse", "pm", "am"):
                row[f"{w}_ratio"] = _r(row[w] / row["outside"]) if row[w] and row["outside"] else None
            out.append(row)
    return out


def crash_profile(c: pd.DataFrame) -> list[dict]:
    rows = []
    for s, g in c.groupby("street"):
        rev = g[g["reverse_hours"]]
        out = g[g["window"] == "outside"]
        rows.append({
            "street": s, "reverse_lanes": s in cr.REVERSE_LANE_STREETS,
            "crashes_all": len(g), "crashes_weekday": int((g["weekday"] < 5).sum()),
            "crashes_reverse_hours": len(rev), "crashes_am": int((g["window"] == "am").sum()),
            "crashes_pm": int((g["window"] == "pm").sum()), "crashes_outside": len(out),
            "persons_injured_reverse_hours": int(rev["persons_injured"].sum()),
            "serious_injury_crashes_reverse_hours": int(rev["severity"].eq("serious").sum()),
            "center_lane_share_reverse": _r(rev["center_lane"].mean()),
            "center_lane_share_outside": _r(out["center_lane"].mean()),
            "sideswipe_same_share_reverse": _r(rev["collision"].eq("sideswipe_same").mean()),
            "sideswipe_same_share_outside": _r(out["collision"].eq("sideswipe_same").mean()),
            "head_on_or_opposite_sideswipe_reverse": int(rev["collision"].isin(["head_on", "sideswipe_opposite"]).sum()),
            "fatal_crashes": int((g["deaths"] > 0).sum()), "deaths": int(g["deaths"].sum()),
            "fatal_crashes_reverse_hours": int((rev["deaths"] > 0).sum()),
        })
    return rows


def excess_by_year(c: pd.DataFrame, t: pd.DataFrame, value: str = "crashes") -> list[dict]:
    """Pattern-method excess per calendar year, holding 2026 vehicle-miles fixed."""
    pat = {w: R.pooled_ratio(t, R.COMPARISON, w) for w in ("am", "pm")}
    n_all = R.weekdays(R.STUDY_START, R.STUDY_END)
    rows = []
    for y in range(2021, 2026):
        n = R.weekdays(dt.date(y, 1, 1), dt.date(y, 12, 31))
        obs = exp = 0.0
        for s in cr.REVERSE_LANE_STREETS:
            for w in ("am", "pm"):
                sel = c[(c["year"] == y) & (c["street"] == s) & (c["window"] == w)]
                obs += len(sel) if value == "crashes" else sel["persons_injured"].sum()
                exp += t.loc[s, "outside_rate"] * pat[w] * t.loc[s, f"{w}_vmt"] / n_all * n / 1e6
        rows.append({"year": y, "observed": int(obs), "expected": _r(exp, 1), "excess": _r(obs - exp, 1)})
    return rows


def counter_block(c, t, t_inj, as_of: dt.date) -> dict:
    """Confirmed (May 21-Dec 31, 2025) plus an estimate since Jan 1, 2026, two ways."""
    base = R.counter(c, t, t_inj, as_of)
    last = dt.date.fromisoformat(base["confirmed_through"])
    n_est = R.weekdays(last + dt.timedelta(1), as_of)
    out = {"start": base["start"], "confirmed_through": base["confirmed_through"], "as_of": base["as_of"],
           "weekdays_estimated": n_est, "method": "pattern",
           "estimate_rate": "2021-2025 average (ADR 0002)"}
    for label, table, value in (("crashes", t, "crashes"), ("persons_injured", t_inj, "persons_injured")):
        by_year = excess_by_year(c, table, value)
        y2025 = next(r for r in by_year if r["year"] == 2025)
        per_wd_2025 = y2025["excess"] / R.weekdays(dt.date(2025, 1, 1), dt.date(2025, 12, 31))
        b = base[label]
        out[label] = {
            # what the counter shows (ADR 0002): confirmed + estimate at the 2021-2025 average
            "confirmed": _r(b["confirmed"], 1),
            "estimated": _r(b["estimated_since_last_record"], 1),
            "total": _r(b["total"], 1),
            "estimated_per_weekday": _r(b["per_weekday_2021_2025"], 4),
            # alternatives, for the method page
            "per_year_2021_2025": _r(b["per_year_2021_2025"], 1),
            "per_year_2025": y2025["excess"],
            "estimate_at_2025_rate": _r(per_wd_2025 * n_est, 1),
            "estimate_at_2021_2025_average": _r(b["estimated_since_last_record"], 1),
            "total_at_2025_rate": _r(b["confirmed"] + per_wd_2025 * n_est, 1),
            "total_at_2021_2025_average": _r(b["total"], 1),
        }
    return out


def tube_daily(lats: pd.DataFrame) -> dict:
    d = pd.read_csv(paths.BUILD / "counts" / "segment_daily.csv")
    d = d[d["study_street"].notna() & ~d["weekday"].isin(["Saturday", "Sunday"])]
    per_site = d.groupby(["study_street", "site_id", "location"])["volume"].sum().reset_index()
    # place each tube site by its reference cross street's latitude in the crash records
    allx = lats.groupby("cross_street")["latitude"].median()
    def lat_of(loc: str):
        name = " ".join(loc.split()[2:]).upper()  # 'S.O E Rose Ln' -> 'ROSE LN'
        m = R._match_cross(name, pd.Series(allx.index))
        return allx.get(m) if m else None
    per_site["latitude"] = per_site["location"].map(lat_of)
    per_site["in_reach"] = per_site["latitude"].between(cr.LAT_SOUTH, cr.LAT_NORTH)
    inr = per_site[per_site["in_reach"]]
    return {"weekday_two_way_average_in_reach": {s: int(round(v)) for s, v in inr.groupby("study_street")["volume"].mean().items()},
            "sites": per_site.astype(object).where(per_site.notna(), None).to_dict(orient="records")}


def reverse_lane_use() -> list[dict]:
    s = pd.read_csv(paths.BUILD / "counts" / "reverse_lane_summary.csv")
    s = s[(s["period"].str.startswith("morning") & s["direction"].eq("SB")) | (s["period"].str.startswith("evening") & s["direction"].eq("NB"))]
    hours = {True: 3, False: 2}  # morning period 6-9 (3 h), evening 4-6 (2 h)
    return [{"site": r.site_name, "direction": r.direction, "period": r.period,
             "reverse_lane_per_hour": _r(r.reverse_lane_per_hour, 1), "share": _r(r.reverse_lane_share, 3),
             "all_lanes_per_hour": _r(r.all_lanes_vehicles / hours[r.period.startswith("morning")], 0)}
            for r in s.itertuples()]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(as_of: dt.date | None = None) -> dict:
    as_of = as_of or dt.date.today()
    r = R.build(as_of)
    c, t, ti = r["crashes"], r["rates"], r["rates_injured"]
    units = cr.load_units()
    lats = R.intersection_latitudes(units)
    street_rates = [{"street": s, "reverse_lanes": s in cr.REVERSE_LANE_STREETS,
                     **{k: _r(t.loc[s, k]) for k in ["reverse_rate", "outside_rate", "am_rate", "pm_rate",
                                                     "reverse_ratio", "am_ratio", "pm_ratio"]},
                     "injury_reverse_ratio": _r(ti.loc[s, "reverse_ratio"]),
                     "reverse_crashes": int(t.loc[s, "reverse_n"]), "outside_crashes": int(t.loc[s, "outside_n"])}
                    for s in t.index]
    ex = r["excess"].assign(measure="crashes")
    exi = r["excess_injured"].assign(measure="persons_injured")
    excess = pd.concat([ex, exi]).round({"expected": 1, "excess": 1}).to_dict(orient="records")
    data = {
        "meta": {
            "built": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "as_of": as_of.isoformat(),
            "crash_years": "2021-2025", "crash_records_through": r["counter"]["confirmed_through"],
            "scope": "weekdays, McDowell Rd to Northern Ave",
            "units": "crashes per million vehicle-miles",
            "volume_source": "City of Phoenix 2026 intersection turning counts (7th St and 7th Ave on 2026-04-28; 16th St, 19th Ave and Central Ave on 2026-05-05), one weekday each",
            "reverse_hours": "weekdays 6-9 AM and 4-6 PM (crash hours 6, 7, 8, 16, 17)",
            "outside_reverse_hours": "the other counted weekday hours: 5, 9, 11, 12, 13, 15, 18",
            "weekdays_2021_2025": r["weekdays"],
            "sources": {p.name: sha256(p) for p in sorted((paths.RAW).rglob("*")) if p.is_file()},
        },
        "street_rates": street_rates,
        "comparison_pattern": {"crashes": {w: _r(R.pooled_ratio(t, R.COMPARISON, w), 3) for w in ("am", "pm", "reverse")},
                               "persons_injured": {w: _r(R.pooled_ratio(ti, R.COMPARISON, w), 3) for w in ("am", "pm", "reverse")}},
        "segment_rates": segment_rates(c, r["stretches"], lats, r["weekdays"]),
        # the nearby streets' pooled crash rate per million vehicle-miles in each window: the map's yardstick
        "comparison_rate": {w: _r(R.pooled_rate(t, R.COMPARISON, w)) for w in ("am", "pm", "reverse", "outside")},
        "crash_profile": crash_profile(c),
        "excess_2021_2025": excess,
        "excess_by_year": {"crashes": excess_by_year(c, t), "persons_injured": excess_by_year(c, ti, "persons_injured")},
        "counter": counter_block(c, t, ti, as_of),
        "reverse_lane_use": reverse_lane_use(),
        "tube_counts": tube_daily(lats),
        "costs": costs.cost_comparison(c, r["stretches"], r["weekdays"]),
        "lane_load": lanes.lane_load(),
        "am_vs_pm": am_pm.am_vs_pm(c, units, r["stretches"], r["weekdays"]),
        "hourly_traffic_counted": None,  # filled below from the tube-site placement
        "notes": r["notes"],
    }
    data["hourly_traffic_counted"] = HT.hourly_traffic(data["tube_counts"]["sites"])
    data["traffic_trend"] = TT.traffic_trend(data["tube_counts"]["sites"], data["segment_rates"])
    RELEASE.mkdir(exist_ok=True)
    (RELEASE / "site_data.json").write_text(json.dumps(data, indent=1, default=str, allow_nan=False))
    write_map_data(c)
    return data


WINDOW_CODE = {"am": 1, "pm": 2, "outside": 3, "other": 0}


def write_map_data(c: pd.DataFrame) -> None:
    """Per-crash points for the corridor heat map and hour-by-weekday counts for the time heat map.

    crash_points.json: {"fields": [...], "rows": [[lat, lon, street_index, window_code, weekday, persons_injured], ...]}
    window_code: 1 AM reverse, 2 PM reverse, 3 outside reverse hours (weekday counted hours), 0 other.
    time_grid.json: {street: [[weekday, hour, crashes], ...]} over all days and hours, 2021-2025.
    """
    streets = list(cr.STREETS)
    rows = [[round(r.latitude, 5), round(r.longitude, 5), streets.index(r.street), WINDOW_CODE[r.window],
             int(r.weekday), int(r.persons_injured)] for r in c.itertuples()]
    (RELEASE / "crash_points.json").write_text(json.dumps(
        {"streets": streets, "fields": ["lat", "lon", "street", "window", "weekday", "persons_injured"],
         "window_codes": {"1": "am reverse", "2": "pm reverse", "3": "outside reverse hours", "0": "other"},
         "years": "2021-2025", "rows": rows}, separators=(",", ":")))
    grid = {s: g.groupby(["weekday", "hour"]).size().reset_index().values.tolist() for s, g in c.groupby("street")}
    (RELEASE / "time_grid.json").write_text(json.dumps({"years": "2021-2025", "fields": ["weekday", "hour", "crashes"], "streets": grid}, separators=(",", ":")))


if __name__ == "__main__":
    d = build()
    print(json.dumps(d["counter"], indent=1))
