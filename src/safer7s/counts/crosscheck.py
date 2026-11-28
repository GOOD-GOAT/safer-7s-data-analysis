"""Compare our extractions with the Chat agent's earlier results (a check, not truth).

The earlier figures come from reference/chat-handoff_2026-11-28_site_data.json
and from Section 6 of the home repo's
docs/handoffs/2026-11-28_chat-findings-handoff.md (the per-hour table by street
is only in the handoff document, so it is copied below with that citation).
Nothing published reads this comparison; it is written to
build/counts/crosscheck_handoff.csv for the reconciliation report.

Methods used for our side (the earlier analyst's exact methods are unknown):

- Average vehicles per hour, both directions, by street (intersection counts):
  for each counted intersection on the street, add every vehicle entering on
  the street's own two approaches (Northbound + Southbound, all movements)
  over the window, divide by the window's hours, then take the plain mean over
  the street's intersections. Windows: 6-9 a.m. = intervals 06:00-08:45,
  4-6 p.m. = 16:00-17:45, midday = the whole Noon count, 11:00-13:45.
  Two versions: every counted intersection on the street, and only the seven
  mile-road crossings from McDowell Rd to Northern Ave that every street has.
- Weekday daily traffic (tube counts): each study-street site's printed
  whole-day total, both directions, on its counted weekday; plain mean over
  the street's sites. Two versions: all sites, and excluding the three sites
  the earlier means appear to have left out (87, 93, 94).
- Reverse-lane use: reverse_lane.summarize() (reverse-lane vehicles per hour,
  and share of all vehicles in that direction, 6-9 a.m. southbound and
  4-6 p.m. northbound).
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from safer7s import paths

REFERENCE = paths.ROOT / "reference" / "chat-handoff_2026-11-28_site_data.json"

# Handoff Section 6, "Average vehicles per hour, both directions (intersection counts)".
HANDOFF_VPH = {
    "7th St": {"6-9 a.m.": 1852, "4-6 p.m.": 2364, "midday": 1702},
    "7th Ave": {"6-9 a.m.": 1600, "4-6 p.m.": 2045, "midday": 1441},
    "16th St": {"6-9 a.m.": 1176, "4-6 p.m.": 1763, "midday": 1308},
    "19th Ave": {"6-9 a.m.": 885, "4-6 p.m.": 1417, "midday": 987},
    "Central Ave": {"6-9 a.m.": 1033, "4-6 p.m.": 1395, "midday": 935},
}
WINDOWS = {"6-9 a.m.": ("06:00", "09:00", 3), "4-6 p.m.": ("16:00", "18:00", 2),
           "midday": ("11:00", "14:00", 3)}
MILE_ROADS = {"MCDOWELL RD", "THOMAS RD", "INDIAN SCHOOL RD", "CAMELBACK RD",
              "BETHANY HOME RD", "GLENDALE AVE", "NORTHERN AVE"}
# Earlier means match exactly without these sites (all named for streets
# north of the McDowell-Northern reach, per the handoff's stated scope; not
# independently verified here).
TUBE_SITES_LEFT_OUT = {87, 93, 94}
# Handoff site label -> reverse-lane site number.
RL_SITES = {
    "7th St s/o Rose Ln": 67, "7th Ave s/o Rose Ln": 68, "7th Ave s/o Indianola Ave": 69,
    "7th St s/o Clarendon Ave": 70, "7th St s/o Colter St": 71, "7th Ave s/o Colter St": 72,
}


def compare(intersections: pd.DataFrame, seg_daily: pd.DataFrame, rl_summary: pd.DataFrame) -> pd.DataFrame:
    ref = json.loads(REFERENCE.read_text())
    rows = []

    # 1. Average vehicles per hour by street.
    ns = intersections[intersections.approach.isin(["Northbound", "Southbound"])]
    for window, (start, end, hours) in WINDOWS.items():
        w = ns[(ns.interval_start >= start) & (ns.interval_start < end)]
        per_loc = (w.groupby(["study_street", "location_id", "cross_street"]).volume.sum() / hours).reset_index()
        for scope, sub in (("all counted intersections", per_loc),
                           ("7 mile-road crossings McDowell-Northern", per_loc[per_loc.cross_street.isin(MILE_ROADS)])):
            for street, g in sub.groupby("study_street"):
                rows.append({
                    "measure": "avg vehicles/hour, both directions (NB+SB approaches)",
                    "subject": street, "period": window, "handoff": HANDOFF_VPH[street][window],
                    "ours": round(g.volume.mean()), "n": len(g), "our_scope": scope,
                })

    # 2. Weekday daily tube volumes by street.
    wd = seg_daily[(seg_daily.weekday != "Saturday") & seg_daily.study_street.notna()]
    site_day = wd.groupby(["study_street", "site_id"]).volume.sum().reset_index()
    for street, handoff in ref["daily_volume"]["2026_weekday_tube"].items():
        for scope, sub in (("all study-street tube sites", site_day),
                           ("excluding sites 87, 93, 94", site_day[~site_day.site_id.isin(TUBE_SITES_LEFT_OUT)])):
            g = sub[sub.study_street == street]
            rows.append({
                "measure": "weekday daily vehicles, both directions (tube)", "subject": street,
                "period": "24 h", "handoff": handoff, "ours": round(g.volume.mean()), "n": len(g),
                "our_scope": f"{scope}; site range {g.volume.min()}-{g.volume.max()}",
            })

    # 3. Reverse-lane use.
    for item in ref["reverse_lane_use"]:
        site = RL_SITES[item["site"]]
        s = rl_summary[rl_summary.site_id == site]
        am = s[(s.direction == "SB") & s.period.str.startswith("morning")].iloc[0]
        pm = s[(s.direction == "NB") & s.period.str.startswith("evening")].iloc[0]
        for label, handoff, ours in (
            ("6-9 a.m. SB reverse lane vehicles/hour", item["am_sb_vph"], am.reverse_lane_per_hour),
            ("6-9 a.m. SB reverse lane share", item["am_share"], am.reverse_lane_share),
            ("4-6 p.m. NB reverse lane vehicles/hour", item["pm_nb_vph"], pm.reverse_lane_per_hour),
            ("4-6 p.m. NB reverse lane share", item["pm_share"], pm.reverse_lane_share),
        ):
            rows.append({"measure": "reverse-lane use", "subject": f"{item['site']} (site {site})",
                         "period": label, "handoff": handoff,
                         "ours": round(ours, 3) if "share" in label else round(ours, 1),
                         "n": 1, "our_scope": "reverse_lane_summary"})
    out = pd.DataFrame(rows)
    out["difference_pct"] = ((out.ours - out.handoff) / out.handoff * 100).round(1)
    return out


def build(intersections, seg_daily, rl_summary, out_dir: Path | None = None) -> pd.DataFrame:
    out_dir = out_dir or paths.BUILD / "counts"
    out_dir.mkdir(parents=True, exist_ok=True)
    df = compare(intersections, seg_daily, rl_summary)
    df.to_csv(out_dir / "crosscheck_handoff.csv", index=False)
    return df
