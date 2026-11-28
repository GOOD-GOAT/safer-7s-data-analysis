"""What the excess crashes cost the public each year (FHWA direct and comprehensive costs; ADOT's state-adjusted costs).

The City sign-change figure is kept in the release for the record only; the site no longer compares with it (claims rules).

Unit costs: FHWA, "Crash Costs for Highway Safety Analysis" fact sheet FHWA-SA-25-021 (October 2025),
per CRASH by most severe injury (KABCO), 2024 dollars:
  - economic (medical, emergency services, property damage, lost work, insurance administration...)
  - comprehensive (economic plus quality-of-life losses)
Fatal (K) crashes are excluded: the analysis finds no excess in fatal crashes, and the campaign's
claims rules forbid attributing deaths to the reverse lanes.

City cost: Burgess & Niple, "7's Reverse Lane Study" (December 2021), preliminary estimate to remove
and replace reverse-lane signs: $1,050,000 (7th Ave) + $1,250,000 (7th St), 2021 dollars (pp. 3-4).
Brought to 2024 dollars with USDOT Benefit-Cost Analysis Guidance (2026 Update), Table A-7: 2021 -> 2024
multiplier 1.14.

Excess by severity uses the counter's method (surrounding-streets pattern, home ADR 0001), applied to
each severity class separately, 2021-2025 averaged per year.
"""
from __future__ import annotations

import pandas as pd

from . import rates as R

FHWA_2024 = {  # per crash, 2024 $ (FHWA-SA-25-021)
    "serious": {"economic": 272_700, "comprehensive": 1_705_100},   # A
    "minor": {"economic": 80_800, "comprehensive": 384_000},        # B
    "possible": {"economic": 53_000, "comprehensive": 204_600},     # C
    "no_injury": {"economic": 18_100, "comprehensive": 18_100},     # O (property damage only)
}
# Arizona's own values (Jeremy, 2026-11-28): ADOT, 2024 Arizona Motor Vehicle Crash Facts, Table 1-5 "State Adjusted
# Crash Costs" (source line: FHWA, Crash Costs for Highway Safety Analysis). ADOT applies the injury values per PERSON
# (its statewide totals divide to 1,228 killed, 3,580 serious, 24,087 minor, 26,759 possible) and the property-damage
# value per crash (82,614). The analysis counts excess CRASHES by their most severe injury, so applying these values
# per crash undercounts crashes that injure more than one person: the result is a floor, not an estimate of the whole.
# ADOT calls the result "economic loss", but a $9.5M fatality value implies quality-of-life losses are included, so the
# site never calls it "direct costs".
ADOT_2024 = {"serious": 550_499, "minor": 149_132, "possible": 103_145, "no_injury": 10_680}
CITY_SIGN_CHANGE_2021 = {"7th Ave": 1_050_000, "7th St": 1_250_000}
USDOT_2021_TO_2024 = 1.14
SOURCES = {
    "unit_costs": "FHWA Crash Costs for Highway Safety Analysis fact sheet, FHWA-SA-25-021 (Oct 2025), per crash, 2024 dollars",
    "city_cost": "Burgess & Niple, 7's Reverse Lane Study (Dec 2021), pp. 3-4: reverse-lane sign removal and replacement, 2021 dollars",
    "adot": "ADOT, 2024 Arizona Motor Vehicle Crash Facts, Table 1-5 State Adjusted Crash Costs (per person injured; per crash for property damage only)",
    "inflation": "USDOT Benefit-Cost Analysis Guidance, 2026 Update (Dec 2025), Table A-7, 2021 to 2024 multiplier 1.14",
}


def severity_class(c: pd.DataFrame) -> pd.Series:
    """Crash-level class: fatal, serious (A), minor (B), possible (C), no_injury (O). Unknown counts as no_injury
    only if nobody was recorded injured; otherwise as possible (the lowest injury level)."""
    s = c["severity"].copy()
    unknown = s.eq("unknown")
    s[unknown & (c["persons_injured"] > 0)] = "possible"
    s[unknown & (c["persons_injured"] == 0)] = "no_injury"
    return s


def excess_by_severity(crashes: pd.DataFrame, vmt: pd.DataFrame, n_weekdays: int, windows=("am", "pm")) -> pd.Series:
    """Pattern-method excess crashes per year, both 7s, by severity class."""
    c = crashes.copy()
    c["sev"] = severity_class(c)
    out = {}
    for sev in ["serious", "minor", "possible", "no_injury"]:
        t = R.rate_table(c[c["sev"] == sev], vmt, n_weekdays)
        e = R.excess(t, windows=windows)
        out[sev] = e[e["method"] == "pattern"]["excess"].sum() / 5
    return pd.Series(out)


def cost_comparison(crashes: pd.DataFrame, stretch: pd.DataFrame, n_weekdays: int) -> dict:
    vmt = R.window_vmt(stretch)
    res = {"sources": SOURCES, "fatal_excluded": True, "basis": "per crash, 2024 dollars, excess per year 2021-2025 (pattern method)"}
    city = sum(CITY_SIGN_CHANGE_2021.values())
    res["city_sign_change_2021_dollars"] = city
    res["city_sign_change_2024_dollars"] = round(city * USDOT_2021_TO_2024, -4)
    for label, windows in (("reverse_hours", ("am", "pm")), ("evening", ("pm",))):
        ex = excess_by_severity(crashes, vmt, n_weekdays, windows)
        block = {"excess_per_year": {k: round(float(v), 1) for k, v in ex.items()}}
        for kind in ("economic", "comprehensive"):
            # a class whose excess comes out negative contributes nothing (never a saving)
            block[f"{kind}_per_year"] = round(sum(max(0.0, ex[s]) * FHWA_2024[s][kind] for s in ex.index), -4)
        block["adot_per_year"] = round(sum(max(0.0, ex[s]) * ADOT_2024[s] for s in ex.index), -4)
        res[label] = block
    # The live economic-loss counter: the counter's excess crashes x the average direct cost of one excess crash
    # (2021-2025 severity mix, pattern method), so it moves in step with the crash counter.
    ex_all = excess_by_severity(crashes, vmt, n_weekdays)
    res["economic_per_excess_crash"] = round(res["reverse_hours"]["economic_per_year"] / float(ex_all.clip(lower=0).sum()), -1)
    return res


if __name__ == "__main__":
    r = R.build()
    import json
    print(json.dumps(cost_comparison(r["crashes"], r["stretches"], r["weekdays"]), indent=1))
