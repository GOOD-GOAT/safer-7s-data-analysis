"""Segment tube counts: hourly vehicle volumes from the City's 24-hour counts.

Source: All Traffic Data for the City of Phoenix, study AZ-37145,
`Segment Volume Data/<site number>. <site description>-VOL-SPEED.pdf` (41 sites).

Each file starts with a "Vehicle Volume Report - Hourly" page: a week-shaped
grid (Monday ... Sunday, then 3-, 5- and 7-day averages), each day split into
the two directions of travel and their Total, one row per hour, followed by
printed subtotals (6:00 AM - 9:00 AM, 3:00 PM - 6:00 PM, 6:00 AM - 7:00 PM and
the whole day, 12:00 AM - 12:00 AM). A "-" means that day was not counted.
In these files each site was counted on one weekday (Tue Apr 28, Wed Apr 29 or
Thu Apr 30, 2026; Thu May 7 for site 76) and, at most sites, on the following
Saturday. The column headings give the date of each weekday column.

The rest of each file is a "Vehicle Speed Report", one page per direction and
day, whose hourly "Total" column is a second printing of the same hourly
volumes. We use it as an independent check.

Outputs:
- segment_hourly.csv: one row per site, date, hour (0-23) and direction.
- segment_daily.csv:  one row per site, date and direction with the whole-day
  total as printed, the printed 6-9 AM, 3-6 PM and 6 AM-7 PM subtotals, and
  the sum of our hourly rows.

Self-checks (all must pass, or build() stops and says where and why):
1. direction_sum   each hour's two directions add up to the printed Total.
2. daily_total     the 24 hourly values add up to the printed whole-day total
                   (each direction and Total).
3. subtotal        the printed 6-9 AM, 3-6 PM and 6 AM-7 PM rows equal the sum
                   of their hours.
4. speed_report    every hourly volume equals the hourly Total on that
                   direction's speed-report page for that day, and the speed
                   page's whole-day total equals the volume page's.
5. site            site number and description printed in the PDF match the
                   file name; every counted day has all 24 hours.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from safer7s import paths
from safer7s.counts._layout import Line, clock_to_24h, pdf_lines

SOURCE_DIR_NAME = "Segment Volume Data"
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
DIRECTION_NAMES = {"Northbound": "NB", "Southbound": "SB", "Eastbound": "EB", "Westbound": "WB"}
STUDY_STREETS = {
    "N 7th St": "7th St", "N 7th Ave": "7th Ave", "N 16th St": "16th St",
    "N 19th Ave": "19th Ave", "N Central Ave": "Central Ave",
}
# Printed subtotal rows -> the hours (start of hour, 0-23) they cover.
SUBTOTALS = {
    "6:00 AM - 9:00 AM": ("am_6_9", range(6, 9)),
    "3:00 PM - 6:00 PM": ("pm_3_6", range(15, 18)),
    "6:00 AM - 7:00 PM": ("day_6_19", range(6, 19)),
    "12:00 AM - 12:00 AM": ("whole_day", range(0, 24)),
}
_FILE = re.compile(r"^(\d+)\. (.+)-VOL-SPEED\.pdf$")
_SPLIT = re.compile(r"^(.*?) ([NSEW]\.O .*)$")  # "N 7th St S.O E Rose Ln" -> street, location
_NUM = re.compile(r"^\d+$")
_SPEED_TITLE = re.compile(r"^Vehicle Speed Report \((\w+) - (\d{2}/\d{2}/\d{4})\)$")
_HOUR = re.compile(r"^\d{1,2}:00$")

HOURLY_COLUMNS = [
    "site_id", "site_name", "street", "location", "study_street", "date", "weekday",
    "hour", "direction", "volume", "source_file",
]
DAILY_COLUMNS = [
    "site_id", "site_name", "street", "location", "study_street", "date", "weekday",
    "direction", "volume", "hourly_sum", "am_6_9", "pm_3_6", "day_6_19", "source_file",
]


class CountsCheckFailed(AssertionError):
    """Raised when extracted numbers do not reproduce the City's own printed totals."""


def _cell(text: str) -> int | None:
    if text == "-":
        return None
    if not _NUM.match(text):
        raise ValueError(f"unexpected cell {text!r}")
    return int(text)


def _row(line: Line, n_label: int, headers: list) -> list[int | None]:
    """The numeric cells of a grid row, checked against the header positions.

    Every cell is printed (a number or "-"), so cells are read in order; as a
    guard, each one must also sit closer to its own header than to any other.
    """
    cells = line.words[n_label:]
    if len(cells) != len(headers):
        raise ValueError(
            f"page {line.page}: row {line.text[:30]!r} has {len(cells)} cells, "
            f"expected {len(headers)}"
        )
    for i, w in enumerate(cells):
        nearest = min(range(len(headers)), key=lambda j: abs(headers[j].xc - w.xc))
        if nearest != i:
            raise ValueError(f"page {line.page}: cell {w.text} at column {i} sits under header {nearest}")
    return [_cell(w.text) for w in cells]


def parse_file(path: Path) -> dict:
    m = _FILE.match(path.name)
    if not m:
        raise ValueError(f"unexpected file name {path.name}")
    site_id, site_name = int(m.group(1)), m.group(2)
    sm = _SPLIT.match(site_name)
    street, location = (sm.group(1), sm.group(2)) if sm else (site_name, "")
    lines = pdf_lines(path)

    vol = [l for l in lines if l.page == 1]
    info = {"file": path.name, "site_id": site_id, "site_name": site_name,
            "street": street, "location": location,
            "study_street": STUDY_STREETS.get(street)}
    for l in vol:
        if l.text.startswith("Site Description:"):
            info["printed_name"] = l.text.split(":", 1)[1].strip()
        elif l.text.startswith("Site Number:"):
            info["printed_id"] = int(l.texts[2])
        elif l.text.startswith("Start Date:"):
            info["start"] = datetime.strptime(l.texts[2], "%m/%d/%Y").date()
        elif l.text.startswith("End Date:"):
            info["end"] = datetime.strptime(l.texts[2], "%m/%d/%Y").date()
    if not any(l.text.startswith("Vehicle Volume Report - Hourly") for l in vol):
        raise ValueError(f"{path.name}: page 1 is not the hourly volume report")

    # Header lines: weekday names, then the date under each, then directions.
    i_days = next(i for i, l in enumerate(vol) if l.texts[0] == "Monday")
    date_line, dir_line = vol[i_days + 1], vol[i_days + 2]
    dates = date_line.words[1:8]  # skip "Time"; first 7 are the weekday columns
    dir_words = dir_line.words
    if len(dir_words) != 27 or [w.text for w in dir_words[2:21:3]] != ["Total"] * 7:
        raise ValueError(f"{path.name}: unexpected direction header {dir_line.text}")
    d1, d2 = dir_words[0].text, dir_words[1].text
    for k in range(7):
        if [w.text for w in dir_words[3 * k:3 * k + 3]] != [d1, d2, "Total"]:
            raise ValueError(f"{path.name}: direction header out of pattern")
    info["directions"] = (d1, d2)

    hourly: dict[tuple, int] = {}       # (day index, column name, hour) -> volume
    printed: dict[tuple, int] = {}      # (day index, column name, subtotal key) -> volume
    for l in vol[i_days + 3:]:
        t = l.texts
        if " ".join(t[:5]) in SUBTOTALS:
            continue  # subtotal rows are read below
        if len(t) >= 2 and _HOUR.match(t[0]) and t[1] in ("AM", "PM"):
            hour = int(clock_to_24h(t[0], t[1])[:2])
            cells = _row(l, 2, dir_words)
            for k in range(7):
                for j, name in enumerate((d1, d2, "Total")):
                    v = cells[3 * k + j]
                    if v is not None:
                        hourly[(k, name, hour)] = v
    for l in vol[i_days + 3:]:
        t = l.texts
        label = " ".join(t[:5])
        if label in SUBTOTALS:
            cells = _row(l, 5, dir_words)
            key = SUBTOTALS[label][0]
            for k in range(7):
                for j, name in enumerate((d1, d2, "Total")):
                    v = cells[3 * k + j]
                    if v is not None:
                        printed[(k, name, key)] = v
    days = sorted({k for (k, _, _) in hourly})
    info["days"] = {}
    for k in days:
        d = datetime.strptime(dates[k].text, "%m/%d/%y").date()
        if d.strftime("%A") != WEEKDAYS[k]:
            raise ValueError(f"{path.name}: column {WEEKDAYS[k]} is dated {d}")
        info["days"][k] = d
    info["hourly"], info["printed"] = hourly, printed

    # Speed report pages: hourly Total per direction and date.
    speed: dict[tuple, int] = {}
    current = None
    for l in lines:
        if l.page == 1:
            continue
        m2 = _SPEED_TITLE.match(l.text)
        if m2:
            current = (DIRECTION_NAMES[m2.group(1)], datetime.strptime(m2.group(2), "%m/%d/%Y").date())
            continue
        if current is None:
            continue
        t = l.texts
        if len(t) >= 3 and _HOUR.match(t[0]) and t[1] in ("AM", "PM") and _NUM.match(t[2]):
            speed[current + (int(clock_to_24h(t[0], t[1])[:2]),)] = int(t[2])
        elif " ".join(t[:5]) == "12:00 AM - 12:00 AM" and _NUM.match(t[5]):
            speed[current + ("whole_day",)] = int(t[5])
            current = None
    info["speed"] = speed
    return info


def _check(rows: list, info: dict, check: str, item: str, expected, found) -> None:
    rows.append({"source_file": info["file"], "site_id": info["site_id"], "check": check,
                 "item": item, "expected": "" if expected is None else str(expected),
                 "found": "" if found is None else str(found), "passed": expected == found})


def extract() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Parse all segment files and run every check. Returns (hourly, daily, checks)."""
    src = paths.unpack() / SOURCE_DIR_NAME
    hourly_rows, daily_rows, checks = [], [], []
    files = sorted(src.glob("*-VOL-SPEED.pdf"), key=lambda p: int(p.name.split(".")[0]))
    _check(checks, {"file": "", "site_id": None}, "site", "number of segment files", 41, len(files))
    for path in files:
        info = parse_file(path)
        _check(checks, info, "site", "printed site number", info["site_id"], info.get("printed_id"))
        _check(checks, info, "site", "printed site description", info["site_name"], info.get("printed_name"))
        _check(checks, info, "site", "at least one counted day", True, len(info["days"]) > 0)
        d1, d2 = info["directions"]
        for k, day in info["days"].items():
            tag = f"{day.isoformat()} ({WEEKDAYS[k]})"
            _check(checks, info, "site", f"{tag} within printed start/end dates", True,
                   info["start"] <= day <= info["end"])
            for name in (d1, d2, "Total"):
                hrs = [info["hourly"].get((k, name, h)) for h in range(24)]
                _check(checks, info, "site", f"{tag} {name}: all 24 hours printed", 24,
                       sum(v is not None for v in hrs))
            for h in range(24):
                a, b = info["hourly"].get((k, d1, h)), info["hourly"].get((k, d2, h))
                _check(checks, info, "direction_sum", f"{tag} hour {h:02d}",
                       info["hourly"].get((k, "Total", h)), (a or 0) + (b or 0))
            for name in (d1, d2, "Total"):
                for label, (key, hours) in SUBTOTALS.items():
                    s = sum(info["hourly"].get((k, name, h), 0) for h in hours)
                    check = "daily_total" if key == "whole_day" else "subtotal"
                    _check(checks, info, check, f"{tag} {name} {label}",
                           info["printed"].get((k, name, key)), s)
            for name in (d1, d2):
                for h in range(24):
                    _check(checks, info, "speed_report", f"{tag} {name} hour {h:02d}",
                           info["hourly"].get((k, name, h)), info["speed"].get((name, day, h)))
                _check(checks, info, "speed_report", f"{tag} {name} whole day",
                       info["printed"].get((k, name, "whole_day")),
                       info["speed"].get((name, day, "whole_day")))
                base = {
                    "site_id": info["site_id"], "site_name": info["site_name"],
                    "street": info["street"], "location": info["location"],
                    "study_street": info["study_street"], "date": day.isoformat(),
                    "weekday": WEEKDAYS[k],
                }
                for h in range(24):
                    hourly_rows.append({**base, "hour": h, "direction": name,
                                        "volume": info["hourly"][(k, name, h)],
                                        "source_file": info["file"]})
                daily_rows.append({
                    **base, "direction": name,
                    "volume": info["printed"].get((k, name, "whole_day")),
                    "hourly_sum": sum(info["hourly"][(k, name, h)] for h in range(24)),
                    "am_6_9": info["printed"].get((k, name, "am_6_9")),
                    "pm_3_6": info["printed"].get((k, name, "pm_3_6")),
                    "day_6_19": info["printed"].get((k, name, "day_6_19")),
                    "source_file": info["file"],
                })
    return (pd.DataFrame(hourly_rows, columns=HOURLY_COLUMNS),
            pd.DataFrame(daily_rows, columns=DAILY_COLUMNS),
            pd.DataFrame(checks))


def build(out_dir: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Write segment_hourly / segment_daily (.csv, .parquet) and the check log."""
    out_dir = out_dir or paths.BUILD / "counts"
    out_dir.mkdir(parents=True, exist_ok=True)
    hourly, daily, checks = extract()
    checks.to_csv(out_dir / "segment_checks.csv", index=False)
    bad = checks[~checks["passed"]]
    if len(bad):
        raise CountsCheckFailed(
            f"{len(bad)} segment checks failed; see {out_dir / 'segment_checks.csv'}\n"
            + bad.head(30).to_string()
        )
    for name, df in (("segment_hourly", hourly), ("segment_daily", daily)):
        df.to_csv(out_dir / f"{name}.csv", index=False)
        df.to_parquet(out_dir / f"{name}.parquet", index=False)
    return hourly, daily
