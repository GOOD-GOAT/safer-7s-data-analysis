"""Crash records: from the City's 2021-2025 workbook to one row per crash on the five study streets.

Source: "Phoenix Midtown Crashes_2021_2025.xlsx" inside data/raw/2026-midtown-study/Crash_Data.zip
(see SOURCES.md). The workbook has one row per *vehicle unit* (32,460 rows); a crash appears once
per unit involved, so we collapse to one row per IncidentID. Code meanings come from the ADOT code
tables shipped with it ("Crash definition tables.xls").

Rules, all chosen to match the City's own definitions and the campaign glossary (home repo CONTEXT.md):

- A crash belongs to a study street when its route is that street, or its cross street is that street
  and it happened within 150 feet of the intersection.
- Common reach: McDowell Rd to Northern Ave, as latitude 33.4650-33.5540 (both 7s have reverse lanes
  over this reach; 7th St's continue to Dunlap, which this analysis does not count).
- Reverse hours: weekdays, crash hour 6, 7, 8 (6:00-8:59 AM) and 16, 17 (4:00-5:59 PM).
- Outside reverse hours: the other weekday hours the City's 2026 counts cover: 5, 9, 11, 12, 13, 15, 18.
- Center lane involved: at least one unit coded Lane 0 (TWO_WAY_LEFT_TURN, the lane that reverses).
"""
from __future__ import annotations

import pandas as pd

from . import paths

STREETS = {
    # display name: normalized route/cross-street name as it appears in the records
    "19th Ave": "19TH AVE",
    "7th Ave": "7TH AVE",
    "Central Ave": "CENTRAL AVE",
    "7th St": "7TH ST",
    "16th St": "16TH ST",
}
REVERSE_LANE_STREETS = ("7th St", "7th Ave")
LAT_SOUTH, LAT_NORTH = 33.4650, 33.5540  # McDowell Rd .. Northern Ave
CROSS_STREET_MAX_FEET = 150
AM_REVERSE_HOURS = (6, 7, 8)
PM_REVERSE_HOURS = (16, 17)
OUTSIDE_HOURS = (5, 9, 11, 12, 13, 15, 18)

# ADOT code tables (Crash definition tables.xls)
COLLISION = {"1": "single_vehicle", "2": "angle", "3": "left_turn", "4": "rear_end", "5": "head_on",
             "6": "sideswipe_same", "7": "sideswipe_opposite", "8": "rear_to_side", "9": "rear_to_rear",
             "10": "u_turn", "97": "other", "99": "unknown"}
SEVERITY = {"1": "no_injury", "2": "possible", "3": "minor", "4": "serious", "5": "fatal", "99": "unknown"}
LANE_CENTER = "0"  # TWO_WAY_LEFT_TURN
OFFSET_UNIT_MILES = "1"

WORKBOOK = "Crash Data/Phoenix Midtown Crashes_2021_2025.xlsx"


def _norm_route(s: pd.Series) -> pd.Series:
    """'07  7TH                 ST' -> '7TH ST' (drop the leading city code, collapse spaces)."""
    s = s.fillna("").str.split().str.join(" ")
    return s.str.replace(r"^\d{2} ", "", regex=True).str.upper()


def load_units() -> pd.DataFrame:
    """The workbook as received, every column as text (no type guessing on IDs or codes)."""
    folder = paths.unpack()
    return pd.read_excel(folder / WORKBOOK, dtype=str)


def to_crashes(units: pd.DataFrame) -> pd.DataFrame:
    """One row per crash with the fields the analysis uses."""
    u = units.copy()
    u["center_lane_unit"] = u["Lane"].eq(LANE_CENTER)
    per_crash_units = u.groupby("IncidentID").agg(
        units=("UnitID", "nunique"),
        center_lane=("center_lane_unit", "any"),
        pedestrian=("UnitType", lambda s: s.eq("2").any()),
        pedalcyclist=("UnitType", lambda s: s.eq("3").any()),
    )
    c = u.drop_duplicates("IncidentID").set_index("IncidentID")
    out = pd.DataFrame(index=c.index)
    t = pd.to_datetime(c["Incident_1"])
    out["datetime"] = t
    out["date"] = t.dt.date
    out["year"] = t.dt.year
    out["weekday"] = t.dt.day_of_week  # Monday=0
    out["hour"] = t.dt.hour
    out["latitude"] = pd.to_numeric(c["Latitude"])
    out["longitude"] = pd.to_numeric(c["Longitude"])
    out["route"] = _norm_route(c["RouteName"])
    out["cross_street"] = c["CrossingFe"].fillna("").str.split().str.join(" ").str.upper()
    offset = pd.to_numeric(c["Offset"], errors="coerce")
    out["offset_feet"] = offset.where(c["OffsetUnit"].ne(OFFSET_UNIT_MILES), offset * 5280)
    out["collision"] = c["CollisionM"].map(COLLISION).fillna("other")
    out["severity"] = c["InjurySeve"].map(SEVERITY).fillna("unknown")
    out["persons_injured"] = pd.to_numeric(c["TotalInjur"]).fillna(0).astype(int)
    out["deaths"] = pd.to_numeric(c["TotalFatal"]).fillna(0).astype(int)
    out = out.join(per_crash_units)
    return out.reset_index()


def assign_street(crashes: pd.DataFrame) -> pd.Series:
    """Study street per crash (route match first, then cross street within 150 ft), else None."""
    street = pd.Series(pd.NA, index=crashes.index, dtype="object")
    for name, key in STREETS.items():
        on_route = crashes["route"].str.startswith(key) & street.isna()
        street[on_route] = name
    for name, key in STREETS.items():
        near = (crashes["cross_street"].str.startswith(key)
                & (crashes["offset_feet"].isna() | (crashes["offset_feet"] <= CROSS_STREET_MAX_FEET))
                & street.isna())
        street[near] = name
    return street


def window_of(weekday: pd.Series, hour: pd.Series) -> pd.Series:
    """am / pm (reverse hours), outside (counted weekday hours), or other."""
    w = pd.Series("other", index=hour.index)
    wk = weekday < 5
    w[wk & hour.isin(AM_REVERSE_HOURS)] = "am"
    w[wk & hour.isin(PM_REVERSE_HOURS)] = "pm"
    w[wk & hour.isin(OUTSIDE_HOURS)] = "outside"
    return w


def study_crashes() -> pd.DataFrame:
    """Crashes on the five study streets, McDowell to Northern, with their time window."""
    c = to_crashes(load_units())
    c["street"] = assign_street(c)
    c = c[c["street"].notna() & c["latitude"].between(LAT_SOUTH, LAT_NORTH)].copy()
    c["window"] = window_of(c["weekday"], c["hour"])
    c["reverse_hours"] = c["window"].isin(["am", "pm"])
    c["reverse_lane_street"] = c["street"].isin(REVERSE_LANE_STREETS)
    return c.reset_index(drop=True)


def build() -> pd.DataFrame:
    out = paths.BUILD / "crashes"
    out.mkdir(parents=True, exist_ok=True)
    c = study_crashes()
    c.to_csv(out / "study_crashes.csv", index=False)
    return c


if __name__ == "__main__":
    df = build()
    print(df.groupby(["street", "window"]).size().unstack(fill_value=0))
