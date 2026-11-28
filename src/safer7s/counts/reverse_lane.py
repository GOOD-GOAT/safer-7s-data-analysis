"""Reverse-lane utilization: lane-by-lane 15-minute counts at six reverse-lane sites.

Source: All Traffic Data for the City of Phoenix, study AZ-37145,
`Reverse Lane Utilization Data/<site number>. <site description>.pdf`
(sites 67-72: three on 7th St, three on 7th Ave; one weekday each).

Each file is a spreadsheet printout with two sheets, one per direction of
travel. Each sheet lists 96 fifteen-minute intervals (a whole day) with one
column per regular lane ("Lane 1", "Lane 2", and on one direction "Lane 3")
and a last column the City's files label "Lane Directional Changes". That last
column is the VOLUME of vehicles in the reverse lane (the reversible center
lane) travelling in that sheet's direction; it is not a count of lane changes.
You can see this in the numbers: it is near zero overnight and large only
during the reversal in that sheet's direction.

What the files do NOT print:
- No direction labels. Which sheet is northbound and which southbound is not
  written anywhere in these files. We identify it by matching each sheet's
  hourly totals (all lanes, reverse lane included) against the same site's
  24-hour tube count on the same date (Segment Volume Data, same site number),
  which does label its directions. The match must be clear-cut (see
  DIRECTION_MATCH_MARGIN) or build() stops. The evidence is written to
  reverse_lane_checks.csv.
- No totals. There are no printed subtotals to reconcile against, so the
  checks are on completeness (all 96 intervals, every cell printed, one date)
  and on the direction match above.

Outputs:
- reverse_lane_use.csv: one row per site, interval, direction and lane.
- reverse_lane_summary.csv: per site and direction, the reverse lane's average
  hourly volume and its share of all traffic in that direction during the
  morning reversal (6-9 a.m.) and the evening reversal (4-6 p.m.).
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pandas as pd

from safer7s import paths
from safer7s.counts._layout import Line, clock_to_24h, pdf_lines

SOURCE_DIR_NAME = "Reverse Lane Utilization Data"
REVERSE_LANE_LABEL = "Lane Directional Changes"  # as printed in the City's files
REVERSE_LANE = "reverse lane"                   # our label (home glossary term)
# A sheet is assigned the direction whose tube-count hourly profile it matches;
# the other direction's mismatch must be at least this many times larger.
DIRECTION_MATCH_MARGIN = 3.0
# Reverse hours as the City states them: southbound 6-9 a.m., northbound 4-6 p.m.
MORNING = ("06:00", "09:00")
EVENING = ("16:00", "18:00")

_FILE = re.compile(r"^(\d+)\. (.+)\.pdf$")
_SPLIT = re.compile(r"^(.*?) ([NSEW]\.O .*)$")
_DATE = re.compile(r"^\d{2}/\d{2}/\d{4}$")
_NUM = re.compile(r"^\d+$")

OUT_COLUMNS = [
    "site_id", "site_name", "street", "location", "date", "interval_start", "hour",
    "direction", "lane", "lane_label_in_pdf", "volume", "sheet", "source_file", "source_page",
]


class CountsCheckFailed(AssertionError):
    """Raised when the reverse-lane files fail a completeness or matching check."""


def _lane_header(lines: list[Line], i: int) -> list[str]:
    """Column names of a sheet, read from its header line (the one with Date/Time/Lane)."""
    t = lines[i].texts
    lanes = [f"Lane {t[j + 1]}" for j in range(len(t) - 1) if t[j] == "Lane" and _NUM.match(t[j + 1])]
    # "Lane Directional" / "Changes" is printed on the lines just above/below.
    near = " ".join(l.text for l in lines[max(0, i - 2):i + 3])
    if "Directional" not in near or "Changes" not in near:
        raise ValueError(f"page {lines[i].page}: no '{REVERSE_LANE_LABEL}' column in header")
    return lanes + [REVERSE_LANE_LABEL]


def parse_file(path: Path) -> dict:
    m = _FILE.match(path.name)
    site_id, site_name = int(m.group(1)), m.group(2)
    sm = _SPLIT.match(site_name)
    lines = pdf_lines(path)
    sheets: list[dict] = []
    printed_site = None
    for i, l in enumerate(lines):
        t = l.texts
        if "Site" in t and "Code:" in t:
            printed_site = int(t[t.index("Code:") + 1])
            continue
        if "Start" in t and "Date:" in t:
            sheets.append({"columns": None, "rows": [], "page": l.page})
            continue
        if "Date" in t and "Time" in t and "Lane" in t:
            sheets[-1]["columns"] = _lane_header(lines, i)
            continue
        # Data row: spreadsheet row number, date, time, AM/PM, then one value per column.
        if len(t) >= 5 and _NUM.match(t[0]) and _DATE.match(t[1]) and t[3] in ("AM", "PM"):
            cols = sheets[-1]["columns"]
            vals = t[4:]
            if cols is None or len(vals) != len(cols) or not all(_NUM.match(v) for v in vals):
                raise ValueError(f"{path.name} page {l.page}: row {l.text!r} does not fit {cols}")
            sheets[-1]["rows"].append({
                "date": datetime.strptime(t[1], "%m/%d/%Y").date().isoformat(),
                "interval_start": clock_to_24h(t[2], t[3]),
                "values": dict(zip(cols, map(int, vals))),
                "page": l.page,
            })
    return {"file": path.name, "site_id": site_id, "site_name": site_name,
            "street": sm.group(1), "location": sm.group(2), "printed_site": printed_site,
            "sheets": sheets}


def _hourly(sheet: dict) -> dict[int, int]:
    out: dict[int, int] = {}
    for r in sheet["rows"]:
        h = int(r["interval_start"][:2])
        out[h] = out.get(h, 0) + sum(r["values"].values())
    return out


def extract(segment_hourly: pd.DataFrame | None = None):
    """Parse all six files, assign directions, run checks.

    Returns (use, summary, checks). segment_hourly is the tube-count table from
    safer7s.counts.segments (computed if not given).
    """
    if segment_hourly is None:
        from safer7s.counts import segments
        segment_hourly, _, _ = segments.extract()
    src = paths.unpack() / SOURCE_DIR_NAME
    files = sorted(src.glob("*.pdf"), key=lambda p: int(p.name.split(".")[0]))
    checks: list[dict] = []

    def check(info, item, expected, found, name):
        checks.append({"source_file": info["file"] if info else "", "site_id": info["site_id"] if info else None,
                       "check": name, "item": item, "expected": str(expected), "found": str(found),
                       "passed": expected == found})

    check(None, "number of reverse-lane files", 6, len(files), "files")
    records = []
    expected_ivs = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)]
    for path in files:
        info = parse_file(path)
        check(info, "printed site code matches file name", info["site_id"], info["printed_site"], "site")
        check(info, "two sheets (one per direction)", 2, len(info["sheets"]), "site")
        dates = {r["date"] for s in info["sheets"] for r in s["rows"]}
        check(info, "one count date", 1, len(dates), "site")
        day = min(dates)
        for n, s in enumerate(info["sheets"], start=1):
            check(info, f"sheet {n}: 96 intervals, midnight to 11:45 PM, in order",
                  expected_ivs, [r["interval_start"] for r in s["rows"]], "intervals")
            check(info, f"sheet {n}: has a '{REVERSE_LANE_LABEL}' column", True,
                  REVERSE_LANE_LABEL in (s["columns"] or []), "columns")

        # Direction of each sheet, from the tube count at the same site and date.
        tube = segment_hourly[(segment_hourly.site_id == info["site_id"]) & (segment_hourly.date == day)]
        tube_dirs = sorted(tube.direction.unique())
        check(info, f"tube count exists for site on {day}, NB and SB", ["NB", "SB"], tube_dirs, "direction_match")
        prof = {d: tube[tube.direction == d].set_index("hour").volume.to_dict() for d in tube_dirs}
        for n, s in enumerate(info["sheets"], start=1):
            hv = _hourly(s)
            diff = {d: sum(abs(hv.get(h, 0) - prof[d].get(h, 0)) for h in range(24)) for d in prof}
            best = min(diff, key=diff.get)
            other = max(diff, key=diff.get)
            ok = diff[other] >= DIRECTION_MATCH_MARGIN * max(diff[best], 1)
            s["direction"] = best
            s["match"] = {
                "sheet_day_total": sum(hv.values()),
                **{f"tube_{d}_day_total": sum(prof[d].values()) for d in prof},
                **{f"abs_hourly_diff_vs_{d}": diff[d] for d in prof},
            }
            check(info, f"sheet {n} matches tube {best} clearly "
                  f"(hourly abs diff {diff[best]} vs {diff[other]} for {other})",
                  True, ok, "direction_match")
        check(info, "the two sheets get different directions", 2,
              len({s["direction"] for s in info["sheets"]}), "direction_match")

        for n, s in enumerate(info["sheets"], start=1):
            for r in s["rows"]:
                for col, v in r["values"].items():
                    records.append({
                        "site_id": info["site_id"], "site_name": info["site_name"],
                        "street": info["street"], "location": info["location"],
                        "date": r["date"], "interval_start": r["interval_start"],
                        "hour": int(r["interval_start"][:2]), "direction": s["direction"],
                        "lane": REVERSE_LANE if col == REVERSE_LANE_LABEL else col,
                        "lane_label_in_pdf": col, "volume": v, "sheet": n,
                        "source_file": info["file"], "source_page": r["page"],
                    })
            checks.append({"source_file": info["file"], "site_id": info["site_id"],
                           "check": "direction_evidence", "item": f"sheet {n} -> {s['direction']}",
                           "expected": "", "found": str(s["match"]), "passed": True})
    use = pd.DataFrame(records, columns=OUT_COLUMNS)
    return use, summarize(use), pd.DataFrame(checks)


def summarize(use: pd.DataFrame) -> pd.DataFrame:
    """Reverse-lane volume per hour and share of the direction's traffic, by reversal."""
    rows = []
    for (site, name, direction), g in use.groupby(["site_id", "site_name", "direction"]):
        for label, (start, end) in (("morning reversal 6-9 a.m.", MORNING),
                                    ("evening reversal 4-6 p.m.", EVENING)):
            w = g[(g.interval_start >= start) & (g.interval_start < end)]
            hours = (int(end[:2]) - int(start[:2]))
            rev = int(w[w.lane == REVERSE_LANE].volume.sum())
            allv = int(w.volume.sum())
            rows.append({
                "site_id": site, "site_name": name, "direction": direction, "period": label,
                "reverse_lane_vehicles": rev, "all_lanes_vehicles": allv,
                "reverse_lane_per_hour": rev / hours,
                "reverse_lane_share": rev / allv if allv else None,
            })
    return pd.DataFrame(rows)


def build(out_dir: Path | None = None, segment_hourly: pd.DataFrame | None = None):
    """Write reverse_lane_use / reverse_lane_summary (.csv, .parquet) and the check log."""
    out_dir = out_dir or paths.BUILD / "counts"
    out_dir.mkdir(parents=True, exist_ok=True)
    use, summary, checks = extract(segment_hourly)
    checks.to_csv(out_dir / "reverse_lane_checks.csv", index=False)
    bad = checks[~checks["passed"]]
    if len(bad):
        raise CountsCheckFailed(
            f"{len(bad)} reverse-lane checks failed; see {out_dir / 'reverse_lane_checks.csv'}\n"
            + bad.to_string()
        )
    for name, df in (("reverse_lane_use", use), ("reverse_lane_summary", summary)):
        df.to_csv(out_dir / f"{name}.csv", index=False)
        df.to_parquet(out_dir / f"{name}.parquet", index=False)
    return use, summary
