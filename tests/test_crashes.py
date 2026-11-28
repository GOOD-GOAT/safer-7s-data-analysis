"""Crash pipeline checks against the City's workbook. Pinned values were verified on 2026-11-28 and
agree with the Chat agent's 2026-11-28 handoff except where noted in the reconciliation report."""
import pandas as pd
import pytest

from safer7s import crashes as cr


@pytest.fixture(scope="module")
def c():
    return cr.study_crashes()


def test_workbook_shape():
    u = cr.load_units()
    assert len(u) == 32_460
    assert u["IncidentID"].nunique() == 15_725


def test_date_range(c):
    t = pd.to_datetime(c["datetime"])
    assert t.min() >= pd.Timestamp("2021-01-01") and t.max() <= pd.Timestamp("2026-01-01")


def test_reverse_hour_counts(c):
    rev = c[c["reverse_hours"]].groupby("street").size().to_dict()
    assert rev == {"7th St": 989, "7th Ave": 593, "16th St": 444, "19th Ave": 392, "Central Ave": 242}


def test_all_crash_counts(c):
    allc = c.groupby("street").size().to_dict()
    assert allc["7th St"] == 2_445 and allc["7th Ave"] == 1_714 and allc["16th St"] == 1_716
    assert allc["Central Ave"] == 992
    assert allc["19th Ave"] == 1_645  # handoff: 1,644


def test_persons_injured_reverse_hours_on_the_7s(c):
    inj = c[c["reverse_hours"]].groupby("street")["persons_injured"].sum()
    assert inj["7th St"] == 310 and inj["7th Ave"] == 225


def test_reverse_hour_fatal_crashes(c):
    f = c[c["reverse_hours"] & (c["deaths"] > 0)].groupby("street").size().to_dict()
    # handoff said 0 on every comparison street; the City's records show 3 and 4.
    assert f == {"7th St": 1, "7th Ave": 1, "16th St": 3, "19th Ave": 4}


def test_windows_are_weekday_only(c):
    assert (c.loc[c["window"] != "other", "weekday"] < 5).all()


def test_mile_offsets_converted():
    u = cr.load_units()
    c = cr.to_crashes(u).set_index("IncidentID")
    first = u.drop_duplicates("IncidentID").set_index("IncidentID")
    miles = first[first["OffsetUnit"] == cr.OFFSET_UNIT_MILES]
    assert len(miles) > 0  # some records measure the offset in miles
    expected = pd.to_numeric(miles["Offset"]) * 5280
    assert (c.loc[miles.index, "offset_feet"] - expected).abs().max() < 1e-6
