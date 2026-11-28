"""Intersection turning counts: the City's 15-minute summaries, as one tidy table.

Source: All Traffic Data for the City of Phoenix, study AZ-37145,
`Intersection Volume Data/37145_wk{1,2}-{AM,Noon,PM}-15-Minute Summary.pdf`.

- Week 1 (wk1) is the reverse-lane corridors, 7th St and 7th Ave: 38 locations,
  counted Tuesday, April 28, 2026.
- Week 2 (wk2) is the comparison streets, 16th St, 19th Ave and Central Ave:
  28 locations, counted Tuesday, May 5, 2026.
- Each file is one counting period: AM 5:00-9:45, Noon 11:00-1:45, PM 3:00-6:45
  (start times of 15-minute intervals).

The reports come in two templates:

- Four-leg template (64 of the 66 locations): one table with Eastbound,
  Westbound, Northbound and Southbound approaches, each with U-Turn / Left /
  Thru / Right columns, then Total, Rolling Hour and four pedestrian-crossing
  columns. We record U-Turn as U, Left as L, Thru as T and Right as R.
- Eight-direction template (location 1, 7th St & Dunlap Ave / Cave Creek Rd, and
  location 28, 19th Ave & McDowell Rd / Grand Ave, where a diagonal street
  meets the intersection): two tables, the first for Westbound /
  Northwestbound / Northbound / Northeastbound and the second for Eastbound /
  Southeastbound / Southbound / Southwestbound (+ Total, Rolling Hour). Each
  approach has U, HL (hard left), L, BL (bear left), T, BR (bear right), R and
  HR (hard right) columns, many blank. These tables also print a "Count Total"
  row and a "Peak Hour" row.

What we output: one row per location, period, 15-minute interval, approach and
movement, with the vehicle count printed in the PDF. A printed 0 is kept as 0.
A blank cell (an approach or movement that does not exist at that
intersection) is left out. Pedestrian crossings and bicycles are not included.

Self-checks (all must pass, or build() stops and says where and why):

1. interval_total    Each interval's movements, summed over every approach,
                     equal the printed "Total" for that interval.
2. rolling_hour      Each printed "Rolling Hour" equals that interval's Total
                     plus the next three.
3. count_total       (eight-direction template) every column's 15-minute
                     values add up to the printed "Count Total" row.
4. peak_hour_row     (eight-direction template) the printed "Peak Hour" row
                     equals the sum of the four 15-minute intervals of the
                     printed peak hour.
5. peak_table        The separate "Peak Rolling Hour Flow Rates" table (by
                     vehicle type): its Total row equals the sum of the four
                     peak-hour intervals for every movement, and the
                     vehicle-type rows add up to its Total row.
6. approach_total    (four-leg template, which has no Count Total row) the
                     whole-period total for each approach printed in
                     parentheses on the diagram ("Total study counts contained
                     in parentheses") equals the sum of that approach's
                     15-minute values. Vehicles entering from the north
                     (Southbound), south (Northbound), east (Westbound) and west
                     (Eastbound), plus vehicles leaving by each leg.
7. intervals         Every table has exactly the expected run of 15-minute
                     intervals for its period, with no gaps or repeats.
   (also)            A column must be printed in all of a period's intervals
                     or in none of them (blank_consistency; logged only if broken).
8. locations         Each file has the expected number of locations, the
                     expected count date and period, and every location appears
                     in all three periods.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from safer7s import paths
from safer7s.counts._layout import Line, Word, clock_to_24h, is_int, pdf_lines, to_int

SOURCE_DIR_NAME = "Intersection Volume Data"
PERIODS = ("AM", "Noon", "PM")
# Week number -> what was counted, and when.
WEEKS = {
    1: {"date": "2026-04-28", "locations": 38},
    2: {"date": "2026-05-05", "locations": 28},
}
# First interval start (24h) and number of 15-minute intervals per period.
PERIOD_INTERVALS = {"AM": ("05:00", 20), "Noon": ("11:00", 12), "PM": ("15:00", 16)}

DIRECTIONS = (
    "Northbound", "Southbound", "Eastbound", "Westbound",
    "Northeastbound", "Northwestbound", "Southeastbound", "Southwestbound",
)
# Column header label -> movement code. The four-leg template spells out
# U-Turn / Left / Thru / Right; the eight-direction template uses codes.
MOVEMENT_LABELS = {
    "U": "U", "HL": "HL", "L": "L", "BL": "BL", "T": "T", "BR": "BR", "R": "R", "HR": "HR",
    "U-Turn": "U", "Left": "L", "Thru": "T", "Right": "R",
}
# Labels that start a new approach's group of columns.
GROUP_START = {"U", "U-Turn"}
# Non-movement columns.
OTHER_LABELS = {
    "Total": "total", "Hour": "rolling_hour",
    "West": "ped_west", "East": "ped_east", "South": "ped_south", "North": "ped_north",
}
STUDY_STREETS = {
    "7TH ST": "7th St", "7TH AVE": "7th Ave", "16TH ST": "16th St",
    "19TH AVE": "19th Ave", "CENTRAL AVE": "Central Ave",
}
# A printed value's right edge sits this far (in points) to the right of the
# centre of its column header: values are right-aligned in cells whose header
# is centred. Measured offsets in these files run from about 4 to 13 points;
# columns are at least 20 points apart.
VALUE_OFFSET_RANGE = (2.0, 16.0)

OUT_COLUMNS = [
    "location_id", "location_name", "study_street", "cross_street", "count_date",
    "period", "interval_start", "approach", "movement", "volume",
    "source_file", "source_page",
]


class CountsCheckFailed(AssertionError):
    """Raised when extracted numbers do not reproduce the City's own printed totals."""


@dataclass
class Column:
    key: tuple  # ("move", approach, movement) or ("other", name)
    xc: float   # centre of the header label


@dataclass
class Table:
    kind: str        # "counts" (15-minute table) or "peak" (Peak Rolling Hour Flow Rates)
    columns: list[Column]
    page: int
    rows: dict = field(default_factory=dict)       # row label -> {column key: value}
    row_pages: dict = field(default_factory=dict)  # row label -> page number
    order: list = field(default_factory=list)      # row labels in printed order


@dataclass
class LocationPeriod:
    source_file: str
    week: int
    period_in_file: str
    location_id: int
    location_name: str
    period: str
    page: int
    count_date: str | None = None
    peak_start: str | None = None  # 24h start of the printed peak hour
    tables: list[Table] = field(default_factory=list)
    diagram_totals: list[Word] = field(default_factory=list)  # "(1,234)" words


# --------------------------------------------------------------------------
# Reading the PDF
# --------------------------------------------------------------------------

_LOCATION = re.compile(r"^Location:\s*(\d+)\s+(.+?)\s+(AM|Noon|PM)$")
_DATE = re.compile(r"^Date:\s*\w+,\s*(\w+ \d{1,2}, \d{4})$")
_PEAK = re.compile(r"^Peak Hour:\s*(\d{1,2}:\d{2}) (AM|PM) - (\d{1,2}:\d{2}) (AM|PM)$")
_TIME = re.compile(r"^\d{1,2}:\d{2}$")
_HHMM = re.compile(r"^\d{2}:\d{2}$")
# "(1,234)"; the diagram prints "()" where a leg carries no traffic at all.
_PAREN_INT = re.compile(r"^\((\d{1,3}(?:,\d{3})*)?\)$")
_PHONE_TAIL = re.compile(r"^\d{3}-\d{4}$")


def _build_columns(dir_line: Line, head_line: Line, page: int) -> list[Column]:
    """Turn a direction-name line and the column-label line under it into columns.

    Movement labels come in one group per approach (each group starts with
    U / U-Turn). Groups are matched to the direction names left to right, and
    each direction name must sit above its own group.
    """
    dirs = [w for w in dir_line.words if w.text in DIRECTIONS]
    groups: list[list[Word]] = []
    others: list[Word] = []
    for w in head_line.words:
        if w.text in MOVEMENT_LABELS:
            if w.text in GROUP_START or not groups:
                groups.append([])
            groups[-1].append(w)
        elif w.text in OTHER_LABELS and groups:  # only labels to the right of the movements
            others.append(w)
    if len(groups) != len(dirs):
        raise ValueError(
            f"page {page}: {len(dirs)} direction names but {len(groups)} column groups"
        )
    cols: list[Column] = []
    for d, g in zip(dirs, groups):
        if not (g[0].x0 - 5 <= d.xc <= g[-1].x1 + 5):
            raise ValueError(f"page {page}: direction {d.text} is not above its columns")
        for w in g:
            cols.append(Column(("move", d.text, MOVEMENT_LABELS[w.text]), w.xc))
    for w in others:
        cols.append(Column(("other", OTHER_LABELS[w.text]), w.xc))
    cols.sort(key=lambda c: c.xc)
    return cols


def _place_values(values: list[Word], cols: list[Column], page: int, label: str) -> dict:
    """Put each printed number under its column header.

    A value belongs to the right-most column whose header centre is left of the
    value's right edge (values are right-aligned, headers centred). The gap must
    be within VALUE_OFFSET_RANGE, and no column may receive two values;
    otherwise we stop rather than guess.
    """
    out: dict = {}
    lo, hi = VALUE_OFFSET_RANGE
    for w in values:
        left = [c for c in cols if c.xc < w.x1]
        if not left:
            raise ValueError(f"page {page}, row {label!r}: value {w.text} left of every column")
        col = left[-1]
        gap = w.x1 - col.xc
        if not (lo <= gap <= hi):
            raise ValueError(
                f"page {page}, row {label!r}: value {w.text} at x1={w.x1:.1f} is "
                f"{gap:.1f}pt from nearest header {col.key}; cannot place it safely"
            )
        if col.key in out:
            raise ValueError(f"page {page}, row {label!r}: two values under {col.key}")
        out[col.key] = to_int(w.text)
    return out


def _row_label(line: Line) -> tuple[str, list[Word]] | None:
    """Split a table row into its label and its numeric words, or None if not a row."""
    t = line.texts
    if len(t) >= 2 and _TIME.match(t[0]) and t[1] in ("AM", "PM"):
        label, rest = clock_to_24h(t[0], t[1]), line.words[2:]
    else:
        n = 0
        while n < len(t) and not is_int(t[n]):
            n += 1
        if n == 0 or n == len(t):
            return None
        label, rest = " ".join(t[:n]), line.words[n:]
    bad = [w.text for w in rest if not is_int(w.text)]
    if bad:
        raise ValueError(f"page {line.page}: row {label!r} has non-numeric cells {bad}")
    return label, rest


def parse_file(path: Path, week: int, period: str) -> list[LocationPeriod]:
    """Read one 15-Minute Summary PDF into per-location tables (no checking yet)."""
    out: list[LocationPeriod] = []
    loc: LocationPeriod | None = None
    table: Table | None = None
    pending_dirs: Line | None = None
    pending_kind: str | None = None

    for line in pdf_lines(path):
        text = line.text
        t = line.texts
        m = _LOCATION.match(text)
        if m:
            loc = LocationPeriod(
                source_file=path.name, week=week, period_in_file=period,
                location_id=int(m.group(1)), location_name=m.group(2).strip(),
                period=m.group(3), page=line.page,
            )
            out.append(loc)
            table, pending_dirs = None, None
            continue
        if loc is None:
            continue
        if (m := _DATE.match(text)):
            loc.count_date = datetime.strptime(m.group(1), "%B %d, %Y").date().isoformat()
            continue
        if (m := _PEAK.match(text)):
            loc.peak_start = clock_to_24h(m.group(1), m.group(2))
            continue
        if text.startswith("Traffic Counts - Motorized Vehicles") or text.startswith(
            "Peak Rolling Hour Flow Rates"
        ) or text.startswith("Peak Hour -"):
            table = None
            continue
        # Whole-period totals printed in parentheses on the four-leg diagram,
        # which sits above the table on the location's first page. Skip the
        # contractor's phone number "(303) 216-2439".
        if table is None and line.page == loc.page:
            for i, w in enumerate(line.words):
                if _PAREN_INT.match(w.text):
                    nxt = line.words[i + 1].text if i + 1 < len(line.words) else ""
                    if not _PHONE_TAIL.match(nxt):
                        loc.diagram_totals.append(w)
        n_dirs = sum(1 for x in t if x in DIRECTIONS)
        if n_dirs >= 2:
            pending_dirs = line
            pending_kind = "counts" if "Interval" in t else None
            table = None
            continue
        if pending_dirs is not None and sum(1 for x in t if x in MOVEMENT_LABELS) >= 4:
            kind = pending_kind or ("peak" if "Vehicle" in t else "counts")
            cols = _build_columns(pending_dirs, line, line.page)
            table = Table(kind=kind, columns=cols, page=line.page)
            loc.tables.append(table)
            pending_dirs = None
            continue
        if table is None:
            continue
        row = _row_label(line)
        if row is None:
            continue
        label, values = row
        if label in table.rows:
            raise ValueError(f"{path.name} page {line.page}: row {label!r} printed twice")
        table.rows[label] = _place_values(values, table.columns, line.page, label)
        table.row_pages[label] = line.page
        table.order.append(label)
    return out


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

def _expected_intervals(period: str) -> list[str]:
    start, n = PERIOD_INTERVALS[period]
    t0 = datetime.strptime(start, "%H:%M")
    return [(t0 + timedelta(minutes=15 * i)).strftime("%H:%M") for i in range(n)]


class _Checks:
    """Collects every check result, passed or failed, for the audit file."""

    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, lp: LocationPeriod | None, page, check, item, expected, found, source_file=""):
        self.rows.append({
            "source_file": lp.source_file if lp else source_file,
            "source_page": page,
            "location_id": lp.location_id if lp else None,
            "period": lp.period if lp else None,
            "check": check,
            "item": item,
            "expected": expected,
            "found": found,
            "passed": expected == found,
        })


def _check_location(lp: LocationPeriod, ck: _Checks) -> None:
    counts = [t for t in lp.tables if t.kind == "counts"]
    peaks = [t for t in lp.tables if t.kind == "peak"]
    intervals = _expected_intervals(lp.period)
    eight_dir = any(
        c.key[0] == "move" and c.key[1] not in ("Northbound", "Southbound", "Eastbound", "Westbound")
        for t in counts for c in t.columns
    )
    ck.add(lp, lp.page, "tables", "counts tables / peak tables",
           (2, 2) if eight_dir else (1, 1), (len(counts), len(peaks)))
    if not counts:
        return

    # 7. Intervals present, in order, no gaps.
    for t in counts:
        got = [r for r in t.order if _HHMM.match(r)]
        ck.add(lp, t.page, "intervals", f"table on page {t.page}", intervals, got)

    # Per-interval sums of all movements across all counts tables.
    move_sum = {iv: 0 for iv in intervals}
    for t in counts:
        for iv in intervals:
            for k, v in t.rows.get(iv, {}).items():
                if k[0] == "move":
                    move_sum[iv] += v
    total_table = [t for t in counts if any(c.key == ("other", "total") for c in t.columns)]
    ck.add(lp, lp.page, "tables", "tables with a Total column", 1, len(total_table))
    if len(total_table) != 1:
        return
    tt = total_table[0]
    printed_total = {iv: tt.rows.get(iv, {}).get(("other", "total")) for iv in intervals}

    # 1. Interval totals.
    for iv in intervals:
        ck.add(lp, tt.row_pages.get(iv), "interval_total", iv, printed_total[iv], move_sum[iv])

    # 2. Rolling hour = this interval's Total plus the next three.
    for i, iv in enumerate(intervals):
        rh = tt.rows.get(iv, {}).get(("other", "rolling_hour"))
        if i + 3 < len(intervals):
            expect = sum(printed_total[x] or 0 for x in intervals[i:i + 4])
            ck.add(lp, tt.row_pages.get(iv), "rolling_hour", iv, expect, rh)
        else:
            ck.add(lp, tt.row_pages.get(iv), "rolling_hour", f"{iv} (blank: under an hour left)", None, rh)

    # 3. Count Total row, and 4. Peak Hour row (eight-direction template only).
    peak_ivs = []
    if lp.peak_start in intervals:
        i0 = intervals.index(lp.peak_start)
        peak_ivs = intervals[i0:i0 + 4]
    ck.add(lp, lp.page, "peak_hour_known", "printed peak hour lies inside the period", 4, len(peak_ivs))
    for t in counts:
        has_ct = "Count Total" in t.rows
        if eight_dir:
            ck.add(lp, t.page, "count_total_present", f"table on page {t.page}", True, has_ct)
            ck.add(lp, t.page, "peak_hour_row_present", f"table on page {t.page}", True, "Peak Hour" in t.rows)
        for c in t.columns:
            if c.key[0] != "move" and c.key != ("other", "total"):
                continue  # rolling hour and pedestrian columns are not summed
            vals = [t.rows.get(iv, {}).get(c.key) for iv in intervals]
            present = [v for v in vals if v is not None]
            if present and len(present) != len(vals):
                ck.add(lp, t.page, "blank_consistency", str(c.key), "all or none blank",
                       f"{len(present)} of {len(vals)} intervals printed")
            if has_ct:
                ck.add(lp, t.row_pages["Count Total"], "count_total", str(c.key),
                       t.rows["Count Total"].get(c.key), sum(present) if present else None)
            if "Peak Hour" in t.rows and peak_ivs:
                pv = [t.rows.get(iv, {}).get(c.key) for iv in peak_ivs]
                pv = [v for v in pv if v is not None]
                ck.add(lp, t.row_pages["Peak Hour"], "peak_hour_row", str(c.key),
                       t.rows["Peak Hour"].get(c.key), sum(pv) if pv else None)

    # 5. Peak Rolling Hour Flow Rates table(s).
    count_cols = {}
    for t in counts:
        for c in t.columns:
            if c.key[0] == "move" or c.key == ("other", "total"):
                vals = [t.rows.get(iv, {}).get(c.key) for iv in peak_ivs]
                vals = [v for v in vals if v is not None]
                count_cols[c.key] = sum(vals) if vals else None
    for t in peaks:
        total_label = next((r for r in t.order if r in ("Total", "Count Total")), None)
        ck.add(lp, t.page, "peak_table_total_row", f"table on page {t.page}", True, total_label is not None)
        if total_label is None:
            continue
        trow = t.rows[total_label]
        for c in t.columns:
            if c.key[0] != "move" and c.key != ("other", "total"):
                continue
            ck.add(lp, t.row_pages[total_label], "peak_table", str(c.key),
                   trow.get(c.key), count_cols.get(c.key))
            types = [t.rows[r].get(c.key) for r in t.order if r != total_label]
            types = [v for v in types if v is not None]
            ck.add(lp, t.row_pages[total_label], "peak_table_vehicle_types", str(c.key),
                   trow.get(c.key), sum(types) if types else None)

    # 6. Whole-period approach totals in parentheses on the four-leg diagram.
    if not eight_dir:
        _check_diagram(lp, counts[0], intervals, ck)


def _check_diagram(lp: LocationPeriod, t: Table, intervals: list[str], ck: _Checks) -> None:
    words = sorted(lp.diagram_totals, key=lambda w: (w.top, w.x0))
    rows: list[list[Word]] = []
    for w in words:
        if rows and abs(w.top - rows[-1][0].top) <= 5:
            rows[-1].append(w)
        else:
            rows.append([w])
    shape = [len(r) for r in rows]
    ck.add(lp, lp.page, "diagram_layout", "four rows of two parenthesised totals", [2, 2, 2, 2], shape)
    if shape != [2, 2, 2, 2]:
        return
    def val(w: Word) -> int:
        digits = _PAREN_INT.match(w.text).group(1)
        return 0 if digits is None else to_int(digits)  # "()" = no vehicles
    (n_left, n_right), (w_left, w_right), (s_left, s_right), (b_left, b_right) = [
        sorted(r, key=lambda w: w.x0) for r in rows
    ]

    def tot(approach: str, movements: tuple[str, ...] = ("U", "L", "T", "R")) -> int:
        return sum(
            t.rows[iv].get(("move", approach, m), 0) for iv in intervals for m in movements
        )

    def exits(*parts: tuple[str, str]) -> int:
        return sum(tot(a, (m,)) for a, m in parts)

    # Template layout (verified against the peak-hour numbers printed beside
    # each total): top row = north leg (entering southbound | leaving north),
    # second row = west leg leaving | east leg entering westbound,
    # third row = west leg entering eastbound | east leg leaving,
    # bottom row = south leg leaving | entering northbound.
    pairs = [
        ("entering Southbound (north leg)", val(n_left), tot("Southbound")),
        ("entering Westbound (east leg)", val(w_right), tot("Westbound")),
        ("entering Eastbound (west leg)", val(s_left), tot("Eastbound")),
        ("entering Northbound (south leg)", val(b_right), tot("Northbound")),
        ("leaving by north leg", val(n_right), exits(
            ("Northbound", "T"), ("Eastbound", "L"), ("Westbound", "R"), ("Southbound", "U"))),
        ("leaving by west leg", val(w_left), exits(
            ("Westbound", "T"), ("Northbound", "L"), ("Southbound", "R"), ("Eastbound", "U"))),
        ("leaving by east leg", val(s_right), exits(
            ("Eastbound", "T"), ("Southbound", "L"), ("Northbound", "R"), ("Westbound", "U"))),
        ("leaving by south leg", val(b_left), exits(
            ("Southbound", "T"), ("Westbound", "L"), ("Eastbound", "R"), ("Northbound", "U"))),
    ]
    for item, printed, computed in pairs:
        ck.add(lp, lp.page, "approach_total", item, printed, computed)


# --------------------------------------------------------------------------
# Tidy output
# --------------------------------------------------------------------------

def _tidy(lp: LocationPeriod) -> list[dict]:
    study, cross = (s.strip() for s in lp.location_name.split("&", 1))
    recs = []
    for t in lp.tables:
        if t.kind != "counts":
            continue
        for iv in _expected_intervals(lp.period):
            for key, v in t.rows.get(iv, {}).items():
                if key[0] != "move":
                    continue
                recs.append({
                    "location_id": lp.location_id,
                    "location_name": lp.location_name,
                    "study_street": STUDY_STREETS[study],
                    "cross_street": cross,
                    "count_date": lp.count_date,
                    "period": lp.period,
                    "interval_start": iv,
                    "approach": key[1],
                    "movement": key[2],
                    "volume": v,
                    "source_file": lp.source_file,
                    "source_page": t.row_pages[iv],
                })
    return recs


def extract() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse all six files and run every check. Returns (counts, checks)."""
    src = paths.unpack() / SOURCE_DIR_NAME
    ck = _Checks()
    records: list[dict] = []
    seen: dict[tuple, set] = defaultdict(set)  # (week, location_id) -> periods
    for week, spec in WEEKS.items():
        for period in PERIODS:
            path = src / f"37145_wk{week}-{period}-15-Minute Summary.pdf"
            lps = parse_file(path, week, period)
            ck.add(None, None, "locations", f"wk{week} {period}: number of locations",
                   spec["locations"], len(lps), source_file=path.name)
            ids = [lp.location_id for lp in lps]
            ck.add(None, None, "locations", f"wk{week} {period}: location numbers unique",
                   len(ids), len(set(ids)), source_file=path.name)
            for lp in lps:
                ck.add(lp, lp.page, "locations", "period printed matches file", period, lp.period)
                ck.add(lp, lp.page, "locations", "count date", spec["date"], lp.count_date)
                study = lp.location_name.split("&", 1)[0].strip()
                ck.add(lp, lp.page, "locations", "study street named first", True, study in STUDY_STREETS)
                seen[(week, lp.location_id)].add(lp.period)
                _check_location(lp, ck)
                if study in STUDY_STREETS:
                    records.extend(_tidy(lp))
    for (week, loc), periods in sorted(seen.items()):
        ck.add(None, None, "locations", f"wk{week} location {loc}: counted in all three periods",
               sorted(PERIODS), sorted(periods))
    df = pd.DataFrame.from_records(records, columns=OUT_COLUMNS)
    checks = pd.DataFrame.from_records(ck.rows)
    for c in ("expected", "found"):
        checks[c] = checks[c].map(lambda v: "" if v is None else str(v))
    return df, checks


def failures(checks: pd.DataFrame) -> pd.DataFrame:
    return checks[~checks["passed"]]


def build(out_dir: Path | None = None) -> pd.DataFrame:
    """Write build/counts/intersection_15min.{csv,parquet} and the check log.

    Stops with CountsCheckFailed (after writing the check log) if any check fails.
    """
    out_dir = out_dir or paths.BUILD / "counts"
    out_dir.mkdir(parents=True, exist_ok=True)
    df, checks = extract()
    checks.to_csv(out_dir / "intersection_checks.csv", index=False)
    bad = failures(checks)
    if len(bad):
        raise CountsCheckFailed(
            f"{len(bad)} intersection checks failed; see {out_dir / 'intersection_checks.csv'}\n"
            + bad.head(30).to_string()
        )
    df.to_csv(out_dir / "intersection_15min.csv", index=False)
    df.to_parquet(out_dir / "intersection_15min.parquet", index=False)
    return df
