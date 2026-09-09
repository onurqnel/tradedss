# 2026-09-08: ISO 8601 parser, deferred checks, commits and first CI run

## Work

- `src/swing/calculation/timebase.py` received two changes. `parse_instant_text()`
  checks `YYYY-MM-DDThh:mm:ss[.f](Z|±hh:mm)` with a single anchored
  `re.fullmatch`, validates the calendar with `datetime.fromisoformat`, and
  normalises to UTC with `to_utc_instant()`. More than six fraction digits,
  text without an offset, and any other grammar raise `TimePolicyError`;
  `fromisoformat`'s `ValueError` is converted to the same type. Second,
  `to_utc_instant()` now converts the `OverflowError` from `astimezone(UTC)`
  into `TimePolicyError`. The function is not called anywhere yet; wiring it
  into the ingestion boundary is #1's work.
- CPython 3.14.7 behaviours measured before writing code: `fromisoformat`
  silently truncates seven or nine fraction digits to `microsecond=123456`, so
  digits are counted before calling it; the space separator, comma fraction,
  seconds-less `T13:45Z`, basic format `20260908T134530Z`, week date, and the
  `+0530`, `+05`, `+05:30:15` offsets are all accepted by `fromisoformat` and
  are all rejected as out of grammar; `+05:60` silently becomes `+06:00` and
  `T24:00:00Z` silently becomes the next day, so the regex bounds hours to
  00–23 and offset minutes to 00–59; `9999-12-31T23:59:59.999999-01:00` and
  `0001-01-01T00:00:00+01:00` parse but `astimezone(UTC)` raises
  `OverflowError`, which the old `to_utc_instant()` leaked; `-00:00` is read
  as UTC and accepted because the instant is determinate.
- The space separator is rejected: `utc-v1` defines one interchange grammar,
  space is not canonical, ISO 8601 itself does not allow it, and raw text is
  preserved so rejection is lossless. Fewer than six fraction digits are a
  decimal fraction (`.1` → 100000 µs).
- Tests were written in TDD order and each step observed: the overflow test
  failed with `OverflowError` (`2 failed, 17 passed`), passed after the guard
  (`19 passed`); the parser tests failed to import `parse_instant_text`, then
  passed (`70 passed` in the file). Total 58 → 111. Expected values were
  written by hand; a single test pins `fromisoformat`'s truncation for CPython
  and says so in its docstring.
- User decisions: `types.py` input validation stays in #1; the versioned
  session calendar and tzdata versioning go to a separate task (measured:
  `tzdata` not installed, `zoneinfo.TZPATH == ('/usr/share/zoneinfo',)`, no
  `+VERSION` file, `ZoneInfo("America/New_York")` loads but the IANA version
  cannot be discovered locally); several logical commits plus push;
  `.obsidian/` added to `.gitignore`.
- README gained the `parse_instant_text` behaviour and a `COMPOSE` override
  example; a stray three-line duplicate at its end was removed.
  `tests/reference/README.md` and the #1 row in `devplan.md` were updated.

## Deferred checks (run for the first time this session)

| Command | Exit | Result |
|---|---|---|
| `make NPM=… web-build` | 0 | `tsc --noEmit` + Vite 8.2.2; 1824 modules, `dist/assets/index-*.js` 254.32 kB |
| `make NPM=… web-test` | 2 (Playwright 1) | uvicorn started on 18001, then `Error: No tests found`; `web/tests/` missing. Not a success |
| `make COMPOSE=.tools/docker-compose-linux-x86_64 compose-check` | 0 | Compose v5.5.0 `config --quiet` passed |
| `make compose-check` (default `docker compose`) | 2 (docker 125) | `docker: unknown command: docker compose`; Docker 29.7.2 installed, no Compose plugin |

## Verification (local UV/NPM overrides, with exit codes)

| Command | Exit | Result |
|---|---|---|
| `make install` | 0 | `Checked 32 packages`; `npm ci` 36 packages |
| `make check` | 0 | Ruff lint + format (37 files unchanged), strict mypy `Success` on 21 source files, TOML/schema, web static checks |
| `make test` | 0 | `collected 111 items` → `111 passed in 0.06s` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace errors |

Versions: CPython 3.14.7, uv 0.12.10, pytest 8.4.2, Ruff 0.16.6, mypy 1.20.2,
local Node.js 20.20.2 (CI uses Node.js 24), Vite 8.2.2, Playwright 1.63.0,
Docker 29.7.2, Compose v5.5.0.

## Commits, push, and first GitHub Actions run

- The working tree was split into five commits by file (no `git add -A`;
  `.obsidian/` stayed ignored): `ac89209` Ignore Obsidian editor state;
  `90575f6` Record decimal-v1, utc-v1 and minimum CI decisions; `2f23115` Add
  decimal-v1 and utc-v1 policy modules with an ISO 8601 parser; `c2044d8` Add
  pytest reference tests for the decimal-v1 and utc-v1 contracts; `7c0df93`
  Add a minimal CI test step and document the policy work. The full
  verification protocol ran only on the final state; intermediate commits were
  not verified individually (the third has no `make test` target yet).
- `git push origin main` exit 0 (`f264f53..7c0df93`). First real CI run:
  <https://github.com/onurqnel/swing-trade/actions/runs/34268012035>,
  `success`, 30 s. `Install dependencies`, `Check`, and `Test` each `success`.
  Runner log: `Using CPython 3.14.7`, `Success: no issues found in 21 source
  files`, `collected 111 items`, `111 passed in 0.44s`, matching the local
  count.
- The worklog commit `cde09ba` triggered a second run,
  <https://github.com/onurqnel/swing-trade/actions/runs/34268195530>, also
  `success` (recorded in the next entry).

## Not done

`web/tests/` scenarios were not written and no browser test success is
claimed. `types.py` input validation stays in #1. Session calendar and tzdata
versioning went to a separate task. The `docker compose` plugin was not
installed; the local Compose binary override was used. No production code
calls the policy functions yet.
