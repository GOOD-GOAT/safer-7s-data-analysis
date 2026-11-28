# AGENTS.md — safer-7s-data-analysis

Part of Safer 7s; read `../CONTEXT-MAP.md`, `../CONTEXT.md` and `../docs/claims-rules.md` (home repo `GOOD-GOAT/safer-7s-home`) first.

1. `data/raw/` is as received. Never edit, re-save or re-export a file there; add new inputs with their SHA-256 in `SOURCES.md`.
2. Scripts unpack and derive into `build/` (ignored). The only published outputs are the release files the scripts write.
3. Output labels use the home glossary's terms exactly (excess crashes, persons injured, reverse hours, outside reverse hours).
4. `reference/` holds other people's results for reconciliation only; nothing published reads from it.
5. This repo goes public at launch — never commit anything you wouldn't publish.
