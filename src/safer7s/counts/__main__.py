"""Build every counts table: `uv run python -m safer7s.counts`.

Each step stops with an error, naming the file, page and failed check, if the
numbers we extract do not reproduce the City's own printed totals.
"""
from safer7s import paths
from safer7s.counts import crosscheck, intersections, reverse_lane, segments


def main() -> None:
    out = paths.BUILD / "counts"
    turning = intersections.build(out)
    print(f"intersection_15min: {len(turning):,} rows, "
          f"{turning.location_id.nunique()} locations — all checks passed")
    hourly, daily = segments.build(out)
    print(f"segment_hourly: {len(hourly):,} rows; segment_daily: {len(daily):,} rows, "
          f"{hourly.site_id.nunique()} sites — all checks passed")
    use, summary = reverse_lane.build(out, segment_hourly=hourly)
    print(f"reverse_lane_use: {len(use):,} rows, {use.site_id.nunique()} sites — all checks passed")
    cc = crosscheck.build(turning, daily, summary, out)
    print(f"crosscheck_handoff: {len(cc)} comparisons written (a check, not a pass/fail)")
    print(f"outputs in {out}")


if __name__ == "__main__":
    main()
