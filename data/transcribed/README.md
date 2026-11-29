# Transcribed figures

Numbers typed by hand from a source in `data/raw/` that has no machine-readable text. Each file names its source page; anyone can check the numbers against it. `tests/test_release.py` pins every value, so a change shows up as a failing test.

| File | Source | What it holds |
|---|---|---|
| `2010-presentation_slide26_daily-volumes.csv` | `data/raw/2010-city/2010-10-06_reverse-lanes-public-hearing-presentation.pdf`, page 26 ("Estimated Future Traffic - 2030") | Vehicles per day on each one-mile stretch of 7th Avenue and 7th Street between McDowell Rd and Northern Ave. **2005:** the City's traffic volume map (slide credit: "City of Phoenix Traffic Volume Map"). **2030:** the forecast (slide credit: "MAG Model"). The slide shows thousands with one decimal (e.g. 34.5), stored here as vehicles (34500). Read from a 300 dpi render on 2026-11-28 by Claude Code, and the readings were checked a second time. |
