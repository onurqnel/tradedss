# 2026-09-13: Code review of the closed issues #1 and #2

## Work

- Reviewed the committed work of issue #1 (range `4f7f106..033d464`,
  implementation `e5a3cc1`) and issue #2 (range `033d464..d145d33`,
  implementation `7bbaac1`) on 2026-09-11 and 2026-09-13, read-only: no
  source, test, fixture, migration or issue was changed and nothing was
  committed. Read first: root and directory `CLAUDE.md` files, the design
  index, the ADR sections of 2026-09-08 to 2026-09-10, the two #1/#2 worklog
  entries, `gh issue view 1` and `2` with comments.
- Procedure: `/code-review max` once per range (ten finder angles each), then
  dimension finders per the review brief (#1: decimal-v1/utc-v1 and the trust
  boundary, point-in-time and missing data, test independence and
  documentation, idempotency, runner and secrets; #2: point-in-time and
  idempotency, test independence, fixture integrity and documentation).
  Fourteen finders reported for #1, twelve for #2. Every surviving candidate
  was reproduced by a verifier who had not found it (the review lead with
  throwaway scripts in the session scratchpad, never under `tests/`); one
  candidate the lead found itself (the bar feed outside the manifest hash)
  was confirmed by a separate verifier agent without a database. Database
  reproductions ran against one throwaway `swing_test_<pid>_<n>` database
  per test through `make test` with `PYTEST_ADDOPTS` naming the scratch file,
  so the `.env` values stayed inside make; every direct pytest run passed
  `--tb=short`. Secrets in the reproductions were fake probe values.
- Measured before writing the drafts (CPython 3.14.7, psycopg 3.3.5,
  jsonschema 4.26.0, PostgreSQL 17 in Compose, GNU make): psycopg accepts an
  `EMPTY_QUERY` result as success, so an empty or comment-only migration is
  applied and recorded with checksum `e3b0c442…b855`; a `COMMIT;` inside a
  migration file commits its DDL and leaves no version row, and
  `"COMMIT" in sql.upper().split()` is `False` for that file; two runners on
  an empty database race on `CREATE TABLE IF NOT EXISTS schema_migration`
  (`UniqueViolation pg_type_typname_nsp_index`); `main()` lets
  `UndefinedTable`, `UniqueViolation`, `DataError`, `ContractError` and
  `FileNotFoundError` escape as tracebacks; `market_session_shape` stores a
  regular session with `close_at NULL` and `bar_revision_range` stores
  `open 98.00` with `low 99.25`; `make_dataset_manifest` gives three hashes
  for one coverage day (`date`, aware `datetime`, naive `datetime`);
  `instrument_ids="XYZ"` becomes `('X', 'Y', 'Z')`; enum vocabularies raise
  `ValueError`, not `ContractError`; `str.isdecimal` accepts `５４３２`;
  pytest's default traceback prints `conninfo`, `kwargs` and `params` with
  the password (fake `FAKE-SECRET-PROBE`, closed port) and `--tb=short`
  prints none, while `assert password not in text` prints the operand even
  under `--tb=short`; a file-scope make `export` reaches every recipe and
  keeps a trailing space in a value; an exported `POSTGRES_PORT=59999` beats
  `--env-file .env.example` in `docker compose config`. For #2: `swing
  ingest` twice on a fresh database leaves every count identical except
  `ingestion_attempt` 58 -> 116 and the archive at 58 files; a changed file
  under the unchanged manifest is refused before any write; the correction
  file becomes a second revision (six SYN-B1 rows for 2026-08-27, 4.99 ready
  20:01Z and 5.02 ready 06:00Z the next day); a manifest copy with
  `fixture.feed = other-feed` keeps `manifest_hash b0a59cd6…8461`, prints
  `already registered` and doubles `bar_revision` to 25,226; a re-hashed
  manifest under `demo/1` fails with `UniqueViolation dataset_manifest_identity`
  after 57 inputs are committed; `ready_at < received_at` in the unhashed
  `fixture.inputs` block escapes as `ContractError` after 12 committed inputs;
  a changed identifier binding returns `False` and keeps `valid_to NULL`; a
  NUL byte in a rejected header raises `DataError` from the rejection handler
  (0 attempts, 1 orphaned raw object); a role-named schema puts the tables
  outside `public` and `swing ingest` exits 1 "tables are missing"; rights all
  `false` still ingest; rows dated a year before their raw object are
  accepted; the two-loads reference test's second run stays `INTRANS` (58
  attempts visible to another connection, not 116); the open snapshot gets
  the higher `bar_revision_id`; `jsonschema` `integer` accepts `113.0`;
  `csv.Error` escapes `parse_bar_file` for a 128 KiB unbalanced quote;
  archived objects are mode `0600`. Grammar probes at d145d33: BOM,
  trailing blank line, a leading space before a price, `TRUE`, `-1`, full-width digits, empty id,
  `ready < received`, `high < low`, `open` outside `[low, high]`, `2h`,
  `end == start` rejected; CRLF, quoted field, `volume 0`, a closed bar
  received before its interval end and a NUL inside a value accepted.
  Clean: all 58 manifest `content_hash` values equal `sha256sum` of the files,
  the `manifest_hash` recomputes through the #1 contract, the generator
  reproduces the tree (`diff -rq`: only `README.md`), no credential-like
  string in fixtures, tests or docs, no design-03 threshold in `src/`,
  the fixture README's file and row counts match the tree.
- Deliverables in the session scratchpad (`draft-issue-1.md`,
  `draft-issue-2.md`, `docs-contradictions.md`): two draft follow-up issue
  bodies with the reproduced defects, the owner decisions needed before code,
  scope, acceptance criteria and definition of done, and a separate
  documentation-only list of 27 statements the code contradicts or that were
  verified. Nothing was filed; the owner decides.
- Between the two sessions the scratchpad directory was cleared by the
  machine, so the finder outputs and reproduction logs on disk were lost; the
  drafts were rewritten on 2026-09-13 from the session record (every
  reproduction output quoted above was observed in this session's tool
  output). Three #2 dimension finders (decimal-v1/utc-v1 in the generator,
  grammar and secrets, tests and docs) were terminated by an API session
  limit on 2026-09-11; the tests-and-docs finder was relaunched on
  2026-09-13 and the grammar probes were run by the lead. The relaunched
  finder recomputed the #2 reference literals independently (returns, SMA,
  ATR and dollar-volume values, the half-hour closes and daily aggregates of
  both minute sessions, the session indexes, the `abc`, empty-input and note
  hashes, the 759 code points and the 113-121 span) and found no mismatch;
  its one numeric finding was reproduced: `test_fixture_reference_examples.py`
  computes R60 as `closes[-1] / closes[-61]`, a row offset, so for the gapped
  `SYN-A8` file `rows[-61]` is 2026-06-01 (close 49.90, R60 `0.06112224`)
  while session index 199 is 2026-06-02 (49.95, the documented `0.06006006`);
  the ranking assertion still holds. It also found the generator's two
  `quantize` calls outside `numeric_localcontext` and a float from
  `timedelta.total_seconds()` in an assertion, and that `_date`'s
  `replace(tzinfo=UTC)` idiom is already gone on main (`parse_calendar_date`).
- While the review ran, another session moved `main` from `d8528f8` to
  `59a6811` (issue #10 close) and later left uncommitted #4 work in the tree
  (four untracked `tests/reference/test_*.py`, later also tracked
  modifications under `src/swing/calculation/` and `src/swing/replay/`). The
  in-scope #1/#2 files did not change in `d8528f8..59a6811`. The verification
  set below therefore ran once on the main tree and once on a scratchpad
  worktree at `59a6811`; the untracked files were the only difference at that
  time. The worktree was removed afterwards (`git worktree prune`).

## Verification (with exit codes)

All commands on 2026-09-11 unless dated; `uv` is not on `PATH`, so every make
call used `UV=.tools/bootstrap/bin/uv` and `UV_CACHE_DIR=.cache/uv`; exit
codes read from `$?` directly after each command.

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` (main tree, four untracked test files of another session present) | 2 | Ruff `Found 17 errors`, all in `tests/reference/test_aggregation.py`, `test_reclaim.py`, `test_replay.py`, `test_sessions.py` (untracked, not part of #1/#2) |
| `make UV=… check` in a scratchpad worktree at `59a6811` (`web/node_modules` and `.tools` symlinked, same caches) | 0 | `All checks passed!`, `98 files already formatted`, mypy `Success: no issues found in 52 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, `All matched files use Prettier code style!` |
| `SWING_REQUIRE_DATABASE=1 make UV=… test` (main tree) | 2 | `collected 376 items / 4 errors`: `ModuleNotFoundError: No module named 'swing.calculation.aggregation'` and siblings from the four untracked files |
| `PYTEST_ADDOPTS="--ignore=tests/reference/test_aggregation.py --ignore=tests/reference/test_reclaim.py --ignore=tests/reference/test_replay.py --ignore=tests/reference/test_sessions.py --tb=short" SWING_REQUIRE_DATABASE=1 make UV=… test` | 0 | `376 passed in 22.55s`, 0 skipped; no tracked file modified before or after |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 0.89ms` |
| `git diff --check` (2026-09-13, after writing this entry and its index row) | 0 | no whitespace errors |
| Scratch `test_repro_db1.py` through `make test` with `PYTEST_ADDOPTS` (#1 database reproductions) | 0 | `8 passed in 1.17s`; outputs as listed under Work |
| Scratch `test_repro_db2.py` (#2 idempotency, changed bytes, correction, feed) | 0 | `4 passed in 8.50s` |
| Scratch `test_repro_db3.py` (#2 identity conflict, unwrapped errors, binding drift, NUL, schema, rights, backdating, nesting, clock) | 1 then 0 | first run `1 failed, 9 passed` (the C2 probe swapped two equal instants and was corrected to `ready_at = received_at - 1 s`); rerun of `C2` and `C17` `2 passed` |
| Scratch `test_repro_tb.py` with the default traceback (fake password, closed port) | 1 | expected failure showing `password=FAKE-SECRET-PROBE` in `conninfo`, `kwargs`, `params`; with `--tb=short` no occurrence |
| Scratch `pure1.py`, `pure2.py`, `grammar_probe.py` (2026-09-13) | 0 | outputs as listed under Work |
| Scratch Makefile (`-include .env` + `export`, fake `.env`) `make other` | 0 | `'FAKEPW '` printed by an unrelated target |
| `POSTGRES_PORT=59999 POSTGRES_PASSWORD=x docker compose --env-file .env.example -f compose.yaml config` | 0 | `published: "59999"` |
| `python scripts/generate_demo_fixtures.py --output <scratch>` then `diff -rq <scratch> fixtures/demo` | 0 / 1 | only `README.md` differs |
| Manifest hash check (python `hashlib` over 58 inputs; contract recomputation) | 0 | `mismatches 0`; recomputed `b0a59cd6…8461` equals the declared hash |
| `python3` over `SYN-A8.split_adjusted.csv` and `sessions.csv` (2026-09-13) | 0 | `rows[-61]` = 2026-06-01, 49.90, R60 `0.06112224`; session index 199 = 2026-06-02, 49.95, R60 `0.06006006` |
| `docker exec swing-trade-db-1 psql … count of swing_test_%` (2026-09-13) | 0 | `0` leftover throwaway databases |
| `git worktree prune` (2026-09-13) | 0 | the two review worktrees (`d145d33`, `59a6811`) removed from `.git/worktrees` |

Not run: `make web-build`, `make web-test`, `make compose-check` (no web or
Compose change); `git diff --no-index /dev/null .env` (a finder's claim that
the `git diff *` allow rule would print the secret; deliberately not
executed, reported as PLAUSIBLE).

## Not done

- No GitHub issue was created and #1/#2 were not commented; the drafts are in
  the scratchpad and in this session's final report.
- Items reported as PLAUSIBLE were not reproduced (listed in each draft):
  the `git diff --no-index` bypass, `canonical_output_contract_version`
  unpinned, `feature_value` `pass` with `NULL`, no `connect_timeout`, the
  `|` separator in `bar_logical_key_text`, `created_at < as_of`, the archive
  check-then-act race and `.tmp-*` leftovers, infrastructure errors recorded
  as `rejected`, unverified `later_revisions` hashes, missing retention
  metadata.
- Two #2 dimension finders (decimal-v1/utc-v1 in the generator; grammar,
  secrets and process) were lost to the session limit and not relaunched;
  the lead's grammar probes and the successful finders cover part of that
  ground, not all of it (the generator's arithmetic was checked only through
  the hash, count and regeneration checks and the #2 reference tests).
- The verification set was not rerun after the other session's tracked
  modifications appeared on 2026-09-13; the recorded runs are from the tree
  state of 2026-09-11 (`59a6811` plus four untracked files).
- The review worktrees' on-disk directories were removed by the machine
  between sessions, not by the review; only the metadata prune was run.
