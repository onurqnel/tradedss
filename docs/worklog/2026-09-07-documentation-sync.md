# 2026-09-07: Documentation sync

## Work

- Aligned the README, development plan, system design, architecture
  decisions, and root instructions with the current scope of the React/FastAPI
  skeleton. Updated the schema, migration, and numeric reference documents with
  the presentation layer's limits.
- Matched the old directory examples in the design to
  `src/swing/calculation/` and `docs/architecture-decisions.md`. Marked the
  early operations suggestions as historical context and explained the current
  automation deferrals.
- Stated separately what is wired (the presentation link) and what is not
  implemented (data loading, PostgreSQL adapter, calculation, replay, real
  result APIs). No code changed.

## Verification

- `web/tests/` does not exist. Playwright test listing reported
  `No tests found`, 0 files, 0 tests. The configuration and Make target remain;
  the earlier 8 passing tests are not presented as today's scope.
- `make check` with the local UV/NPM overrides passed. Browser tests and the
  web build were not rerun for Markdown-only changes; `make check` does not
  detect missing browser scenarios.
- 24 local link targets across 16 documents were verified with a Markdown
  parser. `git diff --check` passed.
