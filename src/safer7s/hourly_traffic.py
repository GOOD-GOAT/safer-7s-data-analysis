"""Counted hourly traffic by street: the City's 2026 24-hour tube counts, two directions combined.

For each study street, the average over its tube sites between McDowell Rd and Northern Ave of vehicles
per hour, for the counted weekday (one Tuesday, Wednesday or Thursday per site, late April 2026) and,
where counted, a Saturday. Sites placed north of Northern by their reference cross street are left out;
sites whose cross street can't be placed are kept (they lie on the study streets between the corridor ends
as far as can be told) and listed.

This is measured data only. Estimates for other days of the week (day-of-week factors) are a separate,
labelled step.
"""
from __future__ import annotations

import pandas as pd

from . import paths


def hourly_traffic(site_placement: list[dict]) -> dict:
    h = pd.read_csv(paths.BUILD / "counts" / "segment_hourly.csv")
    h = h[h["study_street"].notna()]
    out_of_reach = {s["site_id"] for s in site_placement if s.get("in_reach") is False and s.get("latitude") is not None}
    h = h[~h["site_id"].isin(out_of_reach)]
    two_way = h.groupby(["study_street", "site_id", "date", "weekday", "hour"])["volume"].sum().reset_index()
    out = {}
    weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    for street, g in two_way.groupby("study_street"):
        wk = g[g["weekday"].isin(weekdays)]
        sat = g[g["weekday"] == "Saturday"]
        wk_hour = wk.groupby("hour")["volume"].mean().reindex(range(24), fill_value=0)
        block = {"weekday": [int(round(v)) for v in wk_hour],
                 "weekday_sites": sorted(int(s) for s in wk["site_id"].unique()),
                 "weekday_dates": sorted(wk["date"].unique().tolist())}
        # Saturday: only some sites were counted on a Saturday. Use the sites counted on BOTH days: their
        # Saturday/weekday ratio scales the street's weekday total, and their Saturday hours give the shape.
        both = sorted(set(sat["site_id"]) & set(wk["site_id"]))
        if both:
            s_b, w_b = sat[sat["site_id"].isin(both)], wk[wk["site_id"].isin(both)]
            ratio = s_b["volume"].sum() / w_b["volume"].sum()
            shape = s_b.groupby("hour")["volume"].sum().reindex(range(24), fill_value=0)
            shape = shape / shape.sum()
            block["saturday"] = [int(round(v)) for v in shape * wk_hour.sum() * ratio]
            block["saturday_to_weekday_ratio"] = round(float(ratio), 3)
            block["saturday_sites"] = [int(x) for x in both]
            block["saturday_dates"] = sorted(s_b["date"].unique().tolist())
        out[street] = block
    return out
