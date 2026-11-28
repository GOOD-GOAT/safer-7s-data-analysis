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
