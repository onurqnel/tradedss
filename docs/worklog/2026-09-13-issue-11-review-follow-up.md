# 2026-09-13: Issue #11: the #1/#2 review follow-up (runner, contracts, schema, ingestion identity, secret path)

## Work

- Worked issue #11 from `main` `f739dd4` with `/work-issue 11`; plan approved by the
  owner, then ten local commits by concern (`ec45b72` runner and CLI boundary,
  `43c63d6` contract/settings/claim validation, `24bfed2` migration `0003`, `c3a5425`
  write adapters, `aaab455` the two expected-value changes for the hashed feed,
  `d8eadb3` the hashed feed, `d544275` the ingestion boundary, `7081a41` secret path
  and Makefile scope, `3a953af` R60 by session index, `e1a110e` shared test inputs),
  plus this documentation commit. Nothing pushed; no issue edited.
- The twelve decisions the issue required were put to the owner with
  `AskUserQuestion` before code and all taken as the recommended option: bar content =
  the six hashed texts with `interval_end`/`quality_status` compared on conflict; the
  feed hashed as a top-level manifest field; a registered identity under another hash
  refused before any write; one `_ensure` helper with an explicit compared-column
  table (a changed binding is a conflict); `0003` mirrors the two range CHECKs and the
  schema owns NULL-ness, vocabularies, ordering and ranges; collection and storage
  rights gated; one error boundary per command with only row-caused errors recorded as
  `rejected`; `--tb=short` in `addopts` and `.env` sourced inside the two recipes; rows
  never later than their raw object and a closed bar never ready before its end; empty
  and transaction-controlling files refused at discovery; no PLAUSIBLE item; local
  commits in groups, no push. Recorded in the ADR section "Review follow-up of #1 and
  #2 (2026-09-13, issue #11)"; #11 placed after #4 and before #12 in `CLAUDE.md`,
  design 06, the design README and the worklog index sentence.
- Measured before writing code (CPython 3.14.7, psycopg 3.3.5, PostgreSQL 17 in
  Compose, GNU make; database probes through `make test` with `PYTEST_ADDOPTS` naming
  a scratch file): `"５４３２".isdecimal()` is `True` and `.isascii()` `False`;
  `RunMode(True)` and `RunMode(1.0)` both give `ORIGINAL`; `Timeframe("2h")` raises
  `ValueError`; `date(…) < datetime(…)` is a `TypeError`; `isinstance(113.0, int)` is
  `False`; `csv.field_size_limit()` is 131072 and an unbalanced 140,000-character
  quote raises `_csv.Error: field larger than field limit`; `csv.reader` passes
  `"a\x00"` through; `Path("0002_b.SQL").suffix` is `.SQL`; the comment-stripping
  regex leaves both repository migrations non-empty and free of transaction words and
  classifies the nine probe texts as intended (`-- COMMIT` and `'COMMIT'` accepted);
  a file with `COMMIT;` inside `connection.transaction()` leaves the connection `IDLE`
  and the table committed while the error rolls back nothing; a session-level
  `pg_advisory_lock` blocks behind another session's `pg_advisory_xact_lock` on the
  same key (`wait_event = advisory`), is acquired 0.5 s later and stays held across
  the runner's later commits; three connections racing `CREATE TABLE IF NOT EXISTS`
  after the session lock all complete, without it two of three die with
  `UniqueViolation`; a NUL text parameter raises `DataError: PostgreSQL text fields
  cannot contain NUL (0x00) bytes` and leaves the transaction `INTRANS`;
  `dataclasses.replace` works on the frozen `slots=True` manifest; a make recipe
  `if [ -f .env ]; then set -a; . ./.env; set +a; fi; cmd` sees the values (trailing
  space kept, `#` kept, `$HOME_x` expanded to empty, a quoted value unquoted) while an
  unrelated target sees nothing, a missing file changes no exit code and `-ec` is
  survived; an exported `POSTGRES_PORT=59999` still beats `--env-file .env.example`
  in `docker compose config` (so only removing the file-scope export fixes
  `compose-check`); `sha256sum`: `0001_core.sql` `1bf63f7fb898…185ca`,
  `0002_ingestion_text.sql` `a21f00c2…3ef7b`, `0003_constraint_shapes.sql`
  `80b5f2fe…6aea7fe`, the 417-byte hand-written dataset document with
  `"feed":"fixture"` `b623408e…5041`, the demo manifest's hashed fields as sorted-keys
  JSON (9,368 bytes, plain `json`) `de0b542f…50b8`; SYN-A8 closes at session index
  199 = 2026-06-02 (49.95) and 259 = 2026-08-27 (52.95) give R60 `0.06006006`, row
  offset −61 = 2026-06-01 (49.90) gives `0.06112224`; the second `ingest_dataset` of
  the two-loads test (12,613 existing bars, now with the conflict-compare `SELECT`
  over `unnest … WITH ORDINALITY`) takes 3.65 s.
- Test first, each group observed red before its code: G1 21 failed (`DID NOT
  RAISE MigrationDiscoveryError` for the empty, comment-only, `COMMIT;`, `begin;`,
  `.SQL` and non-UTF-8 files, the ahead database, the renamed file, the runtime guard,
  `on_outcome` unknown, `DatabaseSessionError` import); G2 25 failed (`TypeError` on a
  datetime coverage pair, `DID NOT RAISE ContractError` for `"XYZ"`, `RunMode(True)`,
  `"2h"`, `issuer_name=""`, `ConfigurationError` for `５４３２`,
  `ClaimValidationError` for `113.0`); G3 `DID NOT RAISE CheckViolation`; G4 the
  `ENSURED` import error; G5a 12 failed plus 30 errors on the `feed` keyword and the
  new literals; G6 63 failed (the new `parse_bar_file` arguments, `DID NOT RAISE
  IngestionError` for the identity and metadata faults, `assert 12568 < 12567`, the
  `csv.Error` and `DataError` escapes, the missing `_now`); G7's secret-path test
  first failed with the fake password visible on the echoed source line (moved into
  the environment) and, with `PYTEST_ADDOPTS` naming the file, forked pytest
  recursively until the machine ran out of memory three times (the child now inherits
  neither `PYTEST_ADDOPTS` nor `POSTGRES_*` and refuses to recurse through a marker
  variable); G8's assertion `0.06006006` cannot hold under the row offset (the review's
  `0.06112224`).
- Runner: `discover_migrations` refuses empty/comment-only files, transaction control
  outside comments and literals, `.SQL`-like suffixes, unreadable and non-UTF-8 files;
  `apply_migrations` holds the session lock for the run, checks the history first
  (`MigrationHistoryError`, renamed file), asserts `INTRANS` after each file, wraps SQL
  errors (`MigrationApplyError`), reports through `on_outcome`; `main` maps
  `psycopg.Error` and `DatabaseSessionError` to exit 1; the CLI tests run in-process
  with explicit paths and one subprocess smoke test.
- Contracts: `_require_calendar_date`, `_vocabulary`, `_run_mode`, `optional_text` on
  the three optional names, the closed-bar readiness rule, `feed` hashed, one document
  builder, `dataclasses.replace`, `contract_value_text` deleted; `POSTGRES_PORT`
  ASCII-only; claim offsets real ints. Schema: `0003_constraint_shapes.sql`.
  Adapters: `EnsuredTable`/`ENSURED`/`_ensure`, the batch conflict compare,
  `registered_manifest_hash`. Ingestion: `INPUT_KINDS`, `InputReceipt`,
  `TextMetadata`, `load_manifest` validating rights and metadata, the identity
  pre-check, receipt-order loading, `_REJECTED_ERRORS`, `_run_window`, NUL-escaped
  error text, unqualified `to_regclass`; the grammar rejects NUL, converts
  `csv.Error`, checks rows against the object's times. Generator: top-level `feed`,
  `dataset_manifest_document`, `sha256_hex`, `INPUT_KINDS`, `numeric_localcontext`,
  integer minute counts; regenerated tree differs only in `manifest.json`.
  Tests: 93 new (447 → 540), one module-scoped loaded database for the read-only
  ingestion tests, shared `NoOffset`/`fixture_rows`/`hand_bar_revision` in the
  conftest, hand checksums replacing the `hashlib` recomputations.
- The three memory outages of this session: the secret-path test's child pytest
  inherited `PYTEST_ADDOPTS="tests/reference/test_database_settings.py …"`, collected
  itself and spawned another child without end. The full-suite run before it (no file
  names in the variable) had passed; the later runs of the two files alone were the
  fork bomb. Fixed as above; every later pytest run was started under a `ulimit -u`
  cap 250 above the session's thread count.

## Verification (with exit codes)

All on 2026-09-13 on the final tree (`e1a110e` plus this commit's documents); `uv` is
not on `PATH`, so every make call used `UV=.tools/bootstrap/bin/uv` and
`UV_CACHE_DIR=.cache/uv`; exit codes read from `$?` with output redirected to the
scratchpad; the Compose database `swing-trade-db-1` was restarted after the reboot
(`docker compose -f compose.yaml -f compose.local.yaml up -d db`, exit 0, healthy);
every test log was searched for "password" (0 occurrences).

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `115 files already formatted`, mypy `Success: no issues found in 64 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, Prettier `All matched files use Prettier code style!` |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` (under `ulimit -u`) | 0 | `540 passed in 39.03s`, 0 skipped (447 before this issue) |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 6ms` |
| `git diff --check` (after this entry) | 0 | no whitespace errors |
| `make compose-check` (Makefile changed) | 0 | `docker compose --env-file .env.example config --quiet` |
| `POSTGRES_PORT=59999 make compose-check` | 0 | exit 0 as well; `docker compose … config` with the same export still shows `published: "59999"` (the environment beats `--env-file`), so the recipe scope, not Compose, is what changed |
| scratch `make -f Makefile -f probe.mk probe` (an unrelated target counting `POSTGRES_*` names) | 0 | `0 POSTGRES_ names in an unrelated recipe`; `make -n test` shows `if [ -f .env ]; then set -a; . ./.env; set +a; fi; uv run --frozen --offline pytest` |
| `python scripts/generate_demo_fixtures.py --output <scratch>` then `diff -rq <scratch> fixtures/demo` | 0 / 1 | only `README.md` (not generated) differs |
| scratch pytest with a fake password against a closed port, long traceback vs the repository configuration | 1 / 1 | 4 occurrences of the fake value in `conninfo`/`kwargs`/`params` vs 0 (the source line was the last occurrence, removed by passing the value through the environment) |
| per-group runs recorded above (red then green), e.g. G1 `56 passed in 4.13s`, G4 `515 passed`, G6 `537 passed in 44.36s` | 2 then 0 | as listed under Work |

Not run: `make web-build`, `make web-test` (no web change); `make db-upgrade` against
the owner's local database (the CLI test `test_db_upgrade_applies_to_the_isolated_database`
prints `0003 constraint_shapes applied` on a throwaway database instead, so the local
`swing_trade` database was not migrated by this session).

## Not done

- Nothing pushed; issue #11 not commented or closed; the CI run waits for the push.
  `/code-review` was not run on the ten commits (the owner ran it before closing #10
  and #4; recommended here too before closing).
- The owner's local `swing_trade` database still lacks `0003`; `make db-upgrade`
  applies it.
- The review session's worklog `2026-09-13-review-issues-1-2.md` and its index row,
  left uncommitted by that session, are committed here as their own commit so that
  this entry's provenance links resolve.
- Deferred by decision: the PLAUSIBLE review items (`feature_value` pass with NULL,
  `connect_timeout`, the `later_revisions` hash check, the contract-version pin, the
  archive race and mode, `|` in key texts).
- The `0002` rights comment stays as written (applied files are immutable); the ADR
  and `migrations/README.md` record that it is superseded.
- The lexical transaction-control guard refuses plpgsql bodies and `CASE … END`; a
  future migration needing them must extend the guard (documented).
