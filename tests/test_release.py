"""Pins the published figures. If a code change moves any of these, the test fails and the change
has to be explained in the reconciliation before the site can show the new number."""
import datetime as dt

import pytest

from safer7s import release


@pytest.fixture(scope="module")
def d():
    return release.build(dt.date(2026, 11, 28))


def rate(d, street):
    return next(r for r in d["street_rates"] if r["street"] == street)


def test_reverse_hour_ratios(d):
    assert rate(d, "7th St")["reverse_ratio"] == pytest.approx(1.62, abs=0.005)
    assert rate(d, "7th St")["pm_ratio"] == pytest.approx(2.22, abs=0.005)
    assert rate(d, "7th Ave")["reverse_ratio"] == pytest.approx(1.36, abs=0.005)
    assert rate(d, "7th Ave")["pm_ratio"] == pytest.approx(1.67, abs=0.005)
    for s in ("16th St", "19th Ave", "Central Ave"):
        assert 0.7 <= rate(d, s)["reverse_ratio"] <= 1.0


def test_comparison_pattern(d):
    assert d["comparison_pattern"]["crashes"]["reverse"] == pytest.approx(0.905, abs=0.001)


def test_excess_2021_2025(d):
    tot = {}
    for r in d["excess_2021_2025"]:
        key = (r["measure"], r["method"])
        tot[key] = tot.get(key, 0) + r["excess"]
    assert tot[("crashes", "pattern")] == pytest.approx(642.7, abs=1)
    assert tot[("crashes", "own")] == pytest.approx(538.2, abs=1)
    assert tot[("persons_injured", "pattern")] == pytest.approx(235.8, abs=1)


def test_counter(d):
    c = d["counter"]
    assert c["start"] == "2025-05-21" and c["confirmed_through"] == "2025-12-31"
    assert c["crashes"]["confirmed"] == pytest.approx(41.0, abs=0.5)
    assert c["crashes"]["per_year_2021_2025"] == pytest.approx(128.5, abs=0.5)
    assert c["persons_injured"]["confirmed"] == pytest.approx(12.1, abs=0.5)
    # ADR 0002: the estimate uses the 2021-2025 average
    assert c["estimate_rate"].startswith("2021-2025 average")
    assert c["crashes"]["total"] == pytest.approx(157.8, abs=0.5)
    assert c["persons_injured"]["total"] == pytest.approx(54.9, abs=0.5)


def test_reverse_lane_use_evening_rose_ln(d):
    r = next(x for x in d["reverse_lane_use"] if x["site"].endswith("Rose Ln") and "7th St" in x["site"] and x["direction"] == "NB")
    assert r["reverse_lane_per_hour"] == pytest.approx(17.0, abs=0.1) and r["share"] == pytest.approx(0.011, abs=0.001)
    assert r["all_lanes_per_hour"] == pytest.approx(1532, abs=1)


def test_sources_fingerprinted(d):
    assert d["meta"]["sources"]["Crash_Data.zip"] == "0136e90ac9828d43d932e180271c2ca459a055b329803c17cc302d5a37729341"


def test_costs(d):
    c = d["costs"]
    assert c["fatal_excluded"] is True
    assert c["city_sign_change_2024_dollars"] == 2_620_000
    assert c["reverse_hours"]["economic_per_year"] == pytest.approx(4_300_000, abs=50_000)
    assert c["evening"]["economic_per_year"] > c["city_sign_change_2024_dollars"]


def test_lane_load(d):
    ev, am = d["lane_load"]["evening"], d["lane_load"]["morning"]
    assert ev["increase_pct_min"] == pytest.approx(0.4, abs=0.05) and ev["increase_pct_max"] == pytest.approx(9.8, abs=0.05)
    assert ev["per_lane_if_shared_max"] == 577
    assert am["increase_pct_min"] == pytest.approx(15.7, abs=0.05) and am["increase_pct_max"] == pytest.approx(33.5, abs=0.05)
    assert all(s["regular_lanes"] == 3 for s in ev["sites"]) and all(s["regular_lanes"] == 2 for s in am["sites"])


def test_adot_costs(d):
    # ADOT 2024 Crash Facts Table 1-5 applied per excess crash: about $5.9M a year, $3.8M in the evening
    c = d["costs"]
    assert c["reverse_hours"]["adot_per_year"] == pytest.approx(5_860_000, abs=50_000)
    assert c["evening"]["adot_per_year"] == pytest.approx(3_780_000, abs=50_000)
    assert c["reverse_hours"]["economic_per_year"] < c["reverse_hours"]["adot_per_year"] < c["reverse_hours"]["comprehensive_per_year"]


def test_cost_per_excess_crash(d):
    assert d["costs"]["economic_per_excess_crash"] == pytest.approx(33_000, abs=1_500)


def test_am_vs_pm(d):
    """Why the evening is worse (claims rules): the figures the site quotes."""
    a = d["am_vs_pm"]["ratios"]
    # same-direction sideswipes on 7th St: about 5x usual in the evening, about 2x in the morning
    assert a["7th St"]["sideswipe_same"]["pm"] == pytest.approx(5.0, abs=0.1)
    assert a["7th St"]["sideswipe_same"]["am"] == pytest.approx(2.1, abs=0.1)
    # northbound left-turn crashes in the evening: about 5x on both 7s, under 1.5x on the nearby streets
    assert a["7th St"]["nb_left_turn"]["pm"] == pytest.approx(5.6, abs=0.1)
    assert a["7th Ave"]["nb_left_turn"]["pm"] == pytest.approx(5.0, abs=0.1)
    assert a["nearby"]["nb_left_turn"]["pm"] == pytest.approx(1.44, abs=0.03)
    # the excess runs in the direction the lane serves
    assert a["7th St"]["nb_only"]["pm"] > 3.5 and a["7th St"]["sb_only"]["am"] > 1.7
    e = d["am_vs_pm"]["evening_nb_left_turn"]
    assert e["crashes"] == 144 and e["hit_by_northbound_going_straight"] == 104 and e["other_vehicle_in_center_lane"] == 68


def test_traffic_trend_peak_hour(d):
    """Traffic is down since the 2021 study (claims rules): same intersections, same peak-hour definition."""
    p = d["traffic_trend"]["peak_hour"]
    assert p["streets"]["7th St"]["intersections"] == 16 and p["streets"]["7th Ave"]["intersections"] == 13
    assert p["streets"]["7th St"]["am_sb"]["y2018"] == 35594 and p["streets"]["7th Ave"]["pm_nb"]["y2018"] == 27516
    assert p["streets"]["7th St"]["am_sb"]["change"] == pytest.approx(-0.28, abs=0.005)
    assert p["streets"]["7th St"]["pm_nb"]["change"] == pytest.approx(-0.29, abs=0.005)
    assert p["streets"]["7th Ave"]["am_sb"]["change"] == pytest.approx(-0.32, abs=0.005)
    assert p["streets"]["7th Ave"]["pm_nb"]["change"] == pytest.approx(-0.31, abs=0.005)
    # every intersection fell, in both peaks
    for r in p["intersections"]:
        assert r["am_change"] < 0 and r["pm_change"] < 0, r["location_2026"]
    assert p["dates_2018"] == ["11/27/2018", "11/29/2018"] and p["dates_2026"] == ["2026-04-28"]


def test_traffic_trend_daily(d):
    """2026 daily counts against the 2010 deck's 2005 counts and 2030 forecast, same one-mile stretches."""
    t = d["traffic_trend"]["daily"]
    # the transcription of slide 26 (data/transcribed/), pinned value by value through the matched stretches
    got = {(r["street"], r["segment"]): (r["y2005"], r["forecast_2030"], r["y2026"]) for r in t["stretches"]}
    assert got == {
        ("7th Ave", "McDowell–Thomas"): (34500, 44400, 33679), ("7th Ave", "Thomas–Indian School"): (35600, 42500, 28494),
        ("7th Ave", "Camelback–Bethany Home"): (35900, 40100, 20464), ("7th Ave", "Bethany Home–Glendale"): (28100, 35000, 18514),
        ("7th St", "McDowell–Thomas"): (41300, 45900, 30587), ("7th St", "Thomas–Indian School"): (37700, 42300, 28543),
        ("7th St", "Camelback–Bethany Home"): (37800, 39600, 26210), ("7th St", "Bethany Home–Glendale"): (32600, 37400, 27188),
    }
    assert t["streets"]["7th St"]["change_vs_2005"] == pytest.approx(-0.25, abs=0.005)
    assert t["streets"]["7th Ave"]["change_vs_2005"] == pytest.approx(-0.25, abs=0.005)
    assert t["streets"]["7th St"]["change_vs_forecast"] == pytest.approx(-0.32, abs=0.005)
    assert t["streets"]["7th Ave"]["change_vs_forecast"] == pytest.approx(-0.38, abs=0.005)
    assert d["traffic_trend"]["documents"]["study_2021"]["numeric_traffic_forecast"] is None


def test_slide26_transcription_complete():
    import pandas as pd
    from safer7s import traffic_trend as T
    s = pd.read_csv(T.SLIDE26)
    assert len(s) == 12 and s["adt_2030_forecast"].gt(s["adt_2005"]).all()


def test_council_2010_votes_match_minutes():
    """Dec 14, 2010 minutes pp. 6-7, read from the scan on 2026-11-28. The majority-of-the-full-Council reason is
    quoted on its own, never attached to the pilot motion alone."""
    from safer7s import traffic_trend as T
    c = T.DOCUMENTS["council_2010"]
    assert [(m["for"], m["against"], m["result"]) for m in c["motions"]] == [
        (4, 3, "failed"), (4, 3, "failed"), (4, 2, "failed"), (5, 1, "passed")]
    assert all(m["for"] > m["against"] for m in c["motions"])
    assert c["full_council_seats"] // 2 + 1 == 5
    assert "pilot_motion" not in c
