# safer-7s-data-analysis

Computes every number on the Safer 7s website (goodgoat.net/cases/safer-7s) from the City of Phoenix's own files, so anyone can check the work.

- **Inputs:** `data/raw/`, as received, with fingerprints in `SOURCES.md`.
- **Output:** one `site_data.json` plus a reconciliation report. The website renders only this output. *(Scripts in progress; launch target 2026-12-04.)*
- **Words:** campaign terms (reverse hours, excess crashes, surrounding-streets pattern) are defined in the home repo's `CONTEXT.md` (`GOOD-GOAT/safer-7s-home`). The method behind the headline number is ADR 0001 there.

Part of the Safer 7s project. Cloned inside `safer-7s-home` (see its `CONTEXT-MAP.md`).

Private while being built. Public at launch, with Jeremy's OK (home ADR 0005).
