"""If the reverse lane's traffic moved into the regular lanes: per-lane load in the busiest hour.

Source: the City's 2026 reverse-lane utilization counts (six sites, 15-minute counts by lane; parsed
in safer7s.counts.reverse_lane). The corridor has two regular southbound lanes, three regular
northbound lanes and the center lane, which reverses (Jeremy Thacker, 2026-11-28).

For each site and reverse period: find the busiest rolling hour of the regular lanes in the peak
direction, then add that hour's reverse-lane vehicles spread evenly across the regular lanes.
This is arithmetic on counts only. It does not estimate minutes of delay, which would need the
signals' timing (claims rules: delay minutes are held).
"""
from __future__ import annotations

import pandas as pd

from . import paths

PERIODS = {"evening": ("NB", (16, 17)), "morning": ("SB", (6, 7, 8))}


def lane_load() -> dict:
    u = pd.read_csv(paths.BUILD / "counts" / "reverse_lane_use.csv")
    out = {}
    for period, (direction, hours) in PERIODS.items():
        d = u[(u["direction"] == direction) & u["hour"].isin(hours)]
        rows = []
        for (site_id, name), g in d.groupby(["site_id", "site_name"]):
            by = g.pivot_table(index="interval_start", columns="lane", values="volume", aggfunc="sum").fillna(0).sort_index()
            regular = [c for c in by.columns if c != "reverse lane"]
            hourly = by[regular].sum(axis=1).rolling(4).sum()
            end = list(by.index).index(hourly.idxmax())
            win = by.iloc[end - 3:end + 1]
            per_lane = win[regular].sum().sum() / len(regular)
            rev = float(win["reverse lane"].sum())
            rows.append({"site_id": int(site_id), "site": name, "regular_lanes": len(regular),
                         "busiest_hour_starts": str(win.index[0]),
                         "per_lane_now": round(per_lane), "reverse_lane_vehicles": int(rev),
                         "per_lane_if_shared": round(per_lane + rev / len(regular)),
                         "increase_pct": round(100 * rev / len(regular) / per_lane, 1)})
        df = pd.DataFrame(rows)
        out[period] = {"direction": direction, "sites": rows,
                       "increase_pct_min": float(df["increase_pct"].min()), "increase_pct_max": float(df["increase_pct"].max()),
                       "per_lane_if_shared_max": int(df["per_lane_if_shared"].max()),
                       "per_lane_now_min": int(df["per_lane_now"].min()), "per_lane_now_max": int(df["per_lane_now"].max())}
    return out


if __name__ == "__main__":
    import json
    print(json.dumps(lane_load(), indent=1))
