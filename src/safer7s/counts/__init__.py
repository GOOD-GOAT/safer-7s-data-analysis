"""The City of Phoenix's 2026 traffic counts (All Traffic Data, study AZ-37145), read from its PDFs.

Three parsers, each with a build() that writes a tidy CSV and Parquet file to
build/counts/ and refuses to finish if the extracted numbers do not reproduce
the totals the City's own reports print:

- intersections: 15-minute turning counts at 66 intersections (AM, Noon, PM).
- segments:      hourly 24-hour tube counts at 41 road segments.
- reverse_lane:  15-minute lane-by-lane counts at 6 reverse-lane sites.

Run all three with:  uv run python -m safer7s.counts
"""
