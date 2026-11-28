"""Tests for safer7s.counts, run against the City's real PDFs in data/raw.

Two kinds of test:
- Self-checks: every number we extract must reproduce the totals the City's
  own reports print (Count Total rows, Total and Rolling Hour columns, peak-hour
  tables, diagram totals, daily totals, speed-report totals).
- Spot values: individual numbers read by eye from the PDFs (via
  `pdftotext -layout`), so a column-placement mistake that happened to keep
  the totals right would still be caught.
"""
import pytest

from safer7s.counts import intersections, reverse_lane, segments


@pytest.fixture(scope="module")
def turning():
    return intersections.extract()  # (counts, checks)


@pytest.fixture(scope="module")
def tubes():
    return segments.extract()  # (hourly, daily, checks)


@pytest.fixture(scope="module")
def reverse(tubes):
    return reverse_lane.extract(segment_hourly=tubes[0])  # (use, summary, checks)


def _v(df, loc, period, interval, approach, movement):
    r = df[(df.location_id == loc) & (df.period == period) & (df.interval_start == interval)
           & (df.approach == approach) & (df.movement == movement)]
    assert len(r) == 1, (loc, period, interval, approach, movement, len(r))
    return int(r.volume.iloc[0])


# ---------------------------------------------------------------- intersections

def test_intersection_self_checks_all_pass(turning):
    _, checks = turning
    bad = checks[~checks.passed]
    assert bad.empty, bad.to_string()


@pytest.mark.parametrize("check, minimum", [
    ("interval_total", 3168),   # 66 locations x (20 + 12 + 16) intervals
    ("rolling_hour", 3168),
    ("count_total", 1),         # eight-direction template (locations 1 and 28)
    ("peak_hour_row", 1),
    ("peak_table", 1),
    ("approach_total", 64 * 3 * 8),  # four-leg template diagrams
])
def test_intersection_checks_actually_ran(turning, check, minimum):
    _, checks = turning
    assert (checks.check == check).sum() >= minimum


def test_intersection_coverage(turning):
    df, _ = turning
    locs = df[["location_id", "study_street", "count_date"]].drop_duplicates()
    assert len(locs) == 66
    assert set(locs[locs.count_date == "2026-04-28"].study_street) == {"7th St", "7th Ave"}
    assert (locs.count_date == "2026-04-28").sum() == 38
    assert set(locs[locs.count_date == "2026-05-05"].study_street) == {"16th St", "19th Ave", "Central Ave"}
    assert (locs.count_date == "2026-05-05").sum() == 28
    per = df.groupby(["location_id", "period"]).interval_start.nunique().unstack()
    assert (per["AM"] == 20).all() and (per["Noon"] == 12).all() and (per["PM"] == 16).all()
    assert df.volume.ge(0).all()


def test_location_1_spot_values(turning):
    """7th St & Dunlap Ave (Cave Creek Rd), PM: the eight-direction template."""
    df, _ = turning
    assert _v(df, 1, "PM", "16:00", "Northbound", "T") == 219
    pm = df[(df.location_id == 1) & (df.period == "PM")]
    nb_t = pm[(pm.approach == "Northbound") & (pm.movement == "T")]
    assert nb_t.volume.sum() == 3357            # printed Count Total
    assert pm[pm.interval_start == "15:00"].volume.sum() == 825   # printed Total, 3:00 PM
    # Southwestbound (Cave Creek Rd) at 3:00 PM: BL 30, BR 91, HR 5. A plain
    # whitespace split of this line loses a column, so this pins x-placement.
    assert _v(df, 1, "PM", "15:00", "Southwestbound", "BL") == 30
    assert _v(df, 1, "PM", "15:00", "Southwestbound", "BR") == 91
    assert _v(df, 1, "PM", "15:00", "Southwestbound", "HR") == 5
    assert _v(df, 1, "PM", "15:00", "Southbound", "HL") == 2
    assert set(pm.approach) == {"Westbound", "Northbound", "Eastbound", "Southbound", "Southwestbound"}
    # AM table runs onto a second page: 9:45 AM Eastbound BL = 55.
    assert _v(df, 1, "AM", "09:45", "Eastbound", "BL") == 55


def test_location_28_spot_values(turning):
    """19th Ave & McDowell Rd (Grand Ave), PM 3:00: diagonal approaches."""
    df, _ = turning
    assert _v(df, 28, "PM", "15:00", "Northwestbound", "T") == 200
    assert _v(df, 28, "PM", "15:00", "Northwestbound", "BL") == 31
    assert _v(df, 28, "PM", "15:00", "Southeastbound", "BR") == 104
    assert _v(df, 28, "PM", "15:00", "Northbound", "BL") == 102
    pm = df[(df.location_id == 28) & (df.period == "PM")]
    assert pm[pm.interval_start == "15:00"].volume.sum() == 1144


def test_four_leg_spot_values(turning):
    """7th Ave & Dunlap Ave (location 3), PM 3:00: U-Turn/Left/Thru/Right template."""
    df, _ = turning
    assert _v(df, 3, "PM", "15:00", "Eastbound", "U") == 0
    assert _v(df, 3, "PM", "15:00", "Eastbound", "L") == 11
    assert _v(df, 3, "PM", "15:00", "Eastbound", "T") == 124
    assert _v(df, 3, "PM", "15:00", "Eastbound", "R") == 31
    assert _v(df, 3, "PM", "15:00", "Westbound", "T") == 233
    assert _v(df, 3, "PM", "15:00", "Northbound", "L") == 72
    assert _v(df, 3, "PM", "15:00", "Southbound", "R") == 13
    pm = df[(df.location_id == 3) & (df.period == "PM")]
    assert pm[pm.interval_start == "15:00"].volume.sum() == 724


# ---------------------------------------------------------------- segments

def test_segment_self_checks_all_pass(tubes):
    *_, checks = tubes
    bad = checks[~checks.passed]
    assert bad.empty, bad.to_string()
    for check in ("direction_sum", "daily_total", "subtotal", "speed_report"):
        assert (checks.check == check).sum() > 0


def test_segment_coverage(tubes):
    hourly, daily, _ = tubes
    assert hourly.site_id.nunique() == 41
    assert len(hourly) == len(daily) * 24
    assert (daily.volume == daily.hourly_sum).all()


def test_segment_spot_values(tubes):
    hourly, daily, _ = tubes

    def h(site, date, hour, d):
        r = hourly[(hourly.site_id == site) & (hourly.date == date) & (hourly.hour == hour)
                   & (hourly.direction == d)]
        assert len(r) == 1
        return int(r.volume.iloc[0])

    # Site 67, N 7th St S.O E Rose Ln, Tuesday 4/28/26.
    assert h(67, "2026-04-28", 7, "NB") == 659
    assert h(67, "2026-04-28", 7, "SB") == 1648
    assert h(67, "2026-04-28", 17, "NB") == 1566
    d67 = daily[(daily.site_id == 67)].set_index("direction")
    assert d67.loc["NB", "volume"] == 14448 and d67.loc["SB", "volume"] == 12740
    # Site 100, N 15th Ave N.O W Griswold Rd: Wednesday 4/29 and Saturday 5/2.
    assert h(100, "2026-04-29", 17, "NB") == 282
    assert h(100, "2026-05-02", 0, "SB") == 7
    # Site 73, W Northern Ave: an east-west site, Thursday 4/30.
    d73 = daily[(daily.site_id == 73) & (daily.date == "2026-04-30")].set_index("direction")
    assert d73.loc["EB", "volume"] == 11012 and d73.loc["WB", "volume"] == 12242
    row = daily[(daily.site_id == 67) & (daily.direction == "SB")].iloc[0]
    assert (row.street, row.location, row.study_street) == ("N 7th St", "S.O E Rose Ln", "7th St")


# ---------------------------------------------------------------- reverse lanes

def test_reverse_lane_checks_all_pass(reverse):
    *_, checks = reverse
    bad = checks[~checks.passed]
    assert bad.empty, bad.to_string()


def test_reverse_lane_spot_values(reverse):
    use, summary, _ = reverse
    assert use.site_id.nunique() == 6
    assert len(use) == 6 * 96 * (4 + 3)  # NB sheet 3 lanes + reverse, SB sheet 2 lanes + reverse

    def v(site, d, iv, lane):
        r = use[(use.site_id == site) & (use.direction == d) & (use.interval_start == iv)
                & (use.lane == lane)]
        assert len(r) == 1
        return int(r.volume.iloc[0])

    # Site 67, N 7th St S.O E Rose Ln, 4/28/2026.
    assert v(67, "NB", "16:00", "reverse lane") == 12
    assert v(67, "NB", "16:00", "Lane 3") == 139
    assert v(67, "SB", "07:00", "reverse lane") == 84
    assert v(67, "SB", "07:00", "Lane 1") == 106
    assert v(67, "SB", "07:00", "Lane 2") == 166
    assert set(use[use.lane == "reverse lane"].lane_label_in_pdf) == {"Lane Directional Changes"}
    s = summary[(summary.site_id == 67) & (summary.direction == "SB")
                & summary.period.str.startswith("morning")].iloc[0]
    assert s.reverse_lane_vehicles == 836 and s.all_lanes_vehicles == 3933
