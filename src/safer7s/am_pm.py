"""Why the evening reverse hours are worse than the morning ones (Jeremy, 2026-11-28).

Each figure is a crash rate per million vehicle-miles in a reverse window (am or pm), divided by the same
street's rate outside reverse hours: "N times its usual rate". The pooled nearby streets (16th St,
19th Ave, Central Ave) give the same ratio at the same hours, so the ordinary morning and evening rush
is visible for comparison.

Crash kinds, from the City's records (ADOT codes):
  - sideswipe_same: collision manner 6, same-direction sideswipe.
  - lane_change: at least one vehicle coded "Changing Lanes".
  - nb_left_turn / sb_left_turn: at least one northbound (southbound) vehicle coded "Making Left Turn".
  - nb_only / sb_only: every vehicle with a north/south travel direction went that one way.

Two explanations go with the numbers (claims rules): southbound has two regular lanes and northbound three,
so the morning reverse lane adds a needed third southbound lane while the evening one adds a barely used
fourth northbound lane; and evening drivers head home to destinations along the corridor that need left
turns. The crash records show WHICH crashes rise. They don't record where drivers were going, so the
destination part is an inference, always worded "likely".
"""
from __future__ import annotations

import pandas as pd

from . import crashes as cr
from . import rates as R

KINDS = ("all", "sideswipe_same", "lane_change", "nb_left_turn", "sb_left_turn", "nb_only", "sb_only")
GROUPS = ("7th St", "7th Ave", "nearby")


def _flags(c: pd.DataFrame, units: pd.DataFrame) -> pd.DataFrame:
    """One boolean column per crash kind, indexed like c."""
    u = units[units["IncidentID"].isin(c["IncidentID"])]
    direction = u["TravelDire"].map({"1": "N", "2": "S"})
    action = u["UnitActi_1"]

    def has(mask: pd.Series) -> pd.Series:
        return c["IncidentID"].isin(u.loc[mask, "IncidentID"])

    north, south = has(direction.eq("N")), has(direction.eq("S"))
    return pd.DataFrame({
        "all": True,
        "sideswipe_same": c["collision"].eq("sideswipe_same"),
        "lane_change": has(action.eq("Changing Lanes")),
        "nb_left_turn": has(action.eq("Making Left Turn") & direction.eq("N")),
        "sb_left_turn": has(action.eq("Making Left Turn") & direction.eq("S")),
        "nb_only": north & ~south,
        "sb_only": south & ~north,
    }, index=c.index)


def am_vs_pm(crashes: pd.DataFrame, units: pd.DataFrame, stretch: pd.DataFrame, n_weekdays: int) -> dict:
    vmt = R.window_vmt(stretch)
    vmt.loc["nearby"] = vmt.loc[list(R.COMPARISON)].sum()
    c = crashes[crashes["window"].isin(["am", "pm", "outside"])].copy()
    c["group"] = c["street"].where(c["street"].isin(cr.REVERSE_LANE_STREETS), "nearby")
    f = _flags(c, units)
    out: dict = {"definition": "crash rate per million vehicle-miles in the window / the same street's rate outside reverse hours, weekdays 2021-2025",
                 "ratios": {}, "counts": {}}
    for g in GROUPS:
        out["ratios"][g], out["counts"][g] = {}, {}
        for k in KINDS:
            n = {w: int((f[k] & c["group"].eq(g) & c["window"].eq(w)).sum()) for w in ("am", "pm", "outside")}
            rate = {w: n[w] / (vmt.loc[g, w] * n_weekdays / 1e6) for w in n}
            out["counts"][g][k] = n
            out["ratios"][g][k] = {w: (round(rate[w] / rate["outside"], 2) if rate["outside"] else None) for w in ("am", "pm")}

    # The evening northbound left turn on the 7s: who hits whom.
    rev = c[c["group"].isin(cr.REVERSE_LANE_STREETS) & c["window"].eq("pm")]
    u = units[units["IncidentID"].isin(rev["IncidentID"])]
    turner = u["UnitActi_1"].eq("Making Left Turn") & u["TravelDire"].eq("1")
    ids = set(u.loc[turner, "IncidentID"])
    other = u[u["IncidentID"].isin(ids) & ~turner]
    straight_nb = other["UnitActi_1"].eq("Going Straight Ahead") & other["TravelDire"].eq("1")
    at_int = rev[rev["IncidentID"].isin(ids)]["IncidentID"].isin(u.loc[u["Intersecti"].eq("1"), "IncidentID"])
    out["evening_nb_left_turn"] = {
        "crashes": len(ids),
        "turning_from_inside_lane": int(u.loc[turner & u["Lane"].eq("1"), "IncidentID"].nunique()),
        "hit_by_northbound_going_straight": int(other.loc[straight_nb, "IncidentID"].nunique()),
        "other_vehicle_in_center_lane": int(other.loc[other["Lane"].eq(cr.LANE_CENTER), "IncidentID"].nunique()),
        "away_from_intersections": int((~at_int).sum()),
    }
    return out
