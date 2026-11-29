# safer-7s-data-analysis

Computes every number on **[safer7s.com](https://safer7s.com)** from the City of Phoenix's own files, so anyone can check the work. Safer 7s is a project of [GOOD|GOAT](https://goodgoat.net), a nonpartisan 501(c)(3) in Phoenix.

- **Inputs:** `data/raw/`, exactly as received. `SOURCES.md` gives each file's origin and SHA-256 fingerprint. A few numbers that exist only as images (the City's 2010 slide 26) are typed into `data/transcribed/`, with the page each came from.
- **Code:** `src/safer7s/`. It reads only `data/raw/`, unpacks into the ignored `build/` folder, and writes the release.
- **Output:** `release/`. The website renders only `site_data.json` and the other files there, nothing else. `release/RECONCILIATION.md` checks the results against an earlier independent calculation.
- **Method, in plain English:** [safer7s.com/how-we-know](https://safer7s.com/how-we-know). Crash rate = crashes per million vehicle-miles driven. Vehicle-miles come from the City's 2026 intersection turning counts. "Excess crashes" compares the 7th Street and 7th Avenue reverse hours with the pattern on 16th Street, 19th Avenue and Central Avenue, at the same hours.

## Rerun it

Needs [uv](https://docs.astral.sh/uv/).

```
uv run python -m safer7s.counts    # unpack and tidy the City's traffic counts into build/
uv run python -m safer7s.release   # crash rates, excess crashes, costs -> release/
uv run pytest                      # checks the published figures
```

Releases: each [GitHub release](https://github.com/GOOD-GOAT/safer-7s-data-analysis/releases) is tied to the exact commit that produced the site's numbers.

Questions or corrections: board@goodgoat.net
