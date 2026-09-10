# 2026-09-10: Issue #2, synthetic fixtures and idempotent local ingestion

## Work

- Ran `/work-issue` (no number given; #9 and #1 are closed, so #2) in plan
  mode first: root and directory `CLAUDE.md` files, issue #2 with its three
  comments (the qanat fixture-design notes), the ADR, design 02, 04, 06 and 03,
  issues #3, #4, #6 and #7 for what they expect from the fixtures, the two
  latest worklog entries. Four decisions the design leaves open were put to
  the owner and taken before code: arithmetic (not geometric) closed-form
  series; migration `0002_ingestion_text.sql` plus a `swing ingest`
  subcommand; three price bases per instrument with one split and one dividend
  stock, `corporate_actions.csv` as data only; real NYSE session dates listed
  by hand. All four are in the ADR section of this date.
- Measured before writing code (CPython 3.14.7, uv 0.12.10 at
  `.tools/bootstrap/bin/uv`, psycopg 3.3.5, jsonschema 4.26.0, PostgreSQL
  17.11 in Compose): under decimal-v1 `100.00 + 259 × 0.25 = 164.75`,
  `2.00 / 123.90` quantizes to `0.01614205`, `0.205` to `0.20500000`,
  `40.00 × 0.99 = 39.6000`; `csv.DictReader` keeps `SYNB.B`, `0SYN6`,
  `0012345` and `2026-09-08T11:00:05-05:00` verbatim, a short row gives `None`
  and a long row a `None` key, a duplicate header keeps the last value;
  `Draft202012Validator` rejects the extra field `extractor_type` and a number
  for `raw_value_text`, treats `True` as not an integer, and accepts
  `2026-09-08 13:00:00` as `date-time` even with a `FormatChecker`, so the code
  parses instants itself; `os.open(..., O_EXCL)` refuses an existing file and
  `os.replace` of a temp file leaves no leftover; `executemany(...,
  returning=True)` with `ON CONFLICT DO NOTHING RETURNING` yields one result
  set per row (13,000 rows: 1.36 s to insert, 0.82 s when every row
  conflicts); `uv lock --offline` cannot resolve after moving `jsonschema`
  between groups (no registry metadata in the cache), so the lock was
  refreshed online once, moving only the group; the NYSE page lists 2026–2028
  (2026 closures and the 2026-11-27 / 2026-12-24 early closes confirmed;
  accessed 2026-09-10), the 2025 dates inside the window come from that year's
  schedule; the 260-session window ending 2026-08-27 starts 2025-08-15 and
  puts 2025-11-28 at index 73, 2026-01-23 at 110, 2026-03-23 at 150,
  2026-06-04 at 201, 2026-08-14 at 250. `sha256sum`: `abc` →
  `ba7816bf…15ad`, the note → `8c203c15…d1dd` (759 code points, evidence
  `about 3%` at 113–121).
- Test first: `test_raw_archive.py`, `test_bar_csv_grammar.py`,
  `test_text_fixture.py` and `test_fixture_ingestion.py` failed at import;
  `test_demo_fixture_manifest.py`, `test_fixture_reference_examples.py` and
  `test_demo_fixture_generator.py` had no files to read. Four of my own
  expectations were corrected before or while the code was written, each
  independently of the code: three session-date literals were one session off
  (2025-11-03 is index 55, the split index 150 is 2026-03-23, the ex-date index
  201 is 2026-06-04), a malformed string comparison in the split check, the
  manifest input order (the #1 contract sorts by `input_kind` first), and an
  `IDLE` assertion placed after the test's own `SELECT`s. The two migration
  list assertions in `test_migrations.py` changed because the directory now
  holds `0002`; that is the only change to an existing test and it is not a
  numeric expected value.
- Code: `migrations/0002_ingestion_text.sql` (five tables); `archive.py`
  (`RawArchive`); `market_data.py` (`fixture-csv-v1`, three instrument file
  parsers); `text.py` (`load_claim_schema`, `validate_claim_payload`);
  `dataset.py` (new: `load_manifest`, `ingest_dataset`, `ingest_bar_file`);
  `database.py` (ten more adapters, batch bar insert); `types.py` and
  `contracts.py` (four record types with validated constructors);
  `cli.py` (`swing ingest`); `schemas/dataset-manifest.schema.json`;
  `scripts/generate_demo_fixtures.py` and the 63 files under
  `fixtures/demo/` (58 manifest inputs, 12,613 bar rows: 3 × 3,789 daily, 45
  next-session, 1,200 minute, 1 open snapshot); `scripts/check_scaffold.py`
  validates the manifest and claim payloads; `trust_boundary.py` gains the
  claim case; `jsonschema` moved to runtime dependencies. Docs: README,
  `fixtures/demo/README.md` (rewritten), `migrations/README.md`,
  `tests/reference/README.md`, `.env.example`, design `README.md` and `06`
  status sentences, ADR (Deferred list, directory mapping, new dated
  section).
- Two defects found by the tests and fixed: the schema pre-check ran a bare
  `SELECT` outside a transaction block, so the per-input transactions nested
  as savepoints and the CLI committed only on connection exit (now inside its
  own transaction); lambdas inside comprehensions captured the loop row
  (rewritten as row functions).
- The Compose container had exited (`Exited (0)`, two hours before) when the
  database tests first ran; it was started again with the machine-local
  override. A failed connection under pytest's default traceback printed the
  connection parameters including `POSTGRES_PASSWORD` into the tool output of
  this session; the README and `tests/reference/README.md` now say to run the
  `postgres` tests with `--tb=short`, and the owner should treat the local
  Compose password as exposed to this session's transcript.

## Verification (with exit codes)

Exit codes read from `pipestatus` directly after each command; `uv` override
recorded with the command; every `uv run` used `UV_CACHE_DIR=.cache/uv`; the
shell sourced `.env` for the direct `pytest` and `swing ingest` runs and
printed no value.

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `80 files already formatted`, mypy `Success: no issues found in 41 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 2 JSON schema(s), and 2 payload(s).`, Prettier |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` | 0 | `311 passed in 23.44s`, 0 skipped (184 before this issue) |
| `make UV=.tools/bootstrap/bin/uv test` with `.env` moved away | 0 | `287 passed, 24 skipped in 2.03s`; `pytest -rs` shows all 24 skips as `PostgreSQL tests skipped, not passed: …` |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `.tools/bootstrap/bin/uv lock` (online, once, after moving `jsonschema`) | 0 | `Resolved 34 packages in 456ms`; the diff moves `jsonschema` from the dev group to `dependencies`, no version changed |
| `git diff --check` | 0 | no whitespace errors |
| `make UV=.tools/bootstrap/bin/uv db-upgrade` (twice) | 0 / 0 | `0001 core skipped`, `0002 ingestion_text applied`; then both `skipped` |
| `uv run --frozen --offline swing ingest --manifest fixtures/demo/manifest.json --raw-dir .local/raw` (twice, `.local/raw` empty before) | 0 / 0 | first: 58 input lines `inserted=… existing=0 raw=stored` and `dataset demo 1 manifest_hash=b0a59cd6…8461 registered` in 1.6 s wall; second: 58 lines `inserted=0`, `raw=present`, `already registered` |
| `docker exec swing-trade-db-1 psql … counts` | 0 | `raw_object 58`, `bar_revision 12613`, `ingestion_attempt 116`, `claim 1`, `dataset_manifest 1`, `schema_migration 2`, 0 leftover `swing_test_%` databases; 58 files under `.local/raw` |
| `UV_PROJECT_ENVIRONMENT=<scratch> uv sync --frozen --offline --no-dev` then that interpreter importing `swing.ingestion.dataset`, `text`, `market_data`, `archive`, `cli` and running `swing ingest --help` and `swing ingest` without `POSTGRES_*` | 0 / 0 / 2 | pytest and mypy not importable, jsonschema importable; help printed; the configuration error names the variables and exits 2 |
| `python scripts/generate_demo_fixtures.py --output <scratch>` then `diff -rq` against `fixtures/demo` | 0 | no difference apart from `README.md` |
| WebFetch of nyse.com/trade/hours-calendars | — | 2026–2028 table reproduced verbatim on the second fetch; the first summary was wrong about weekdays and was not used |

Not run: `make web-build`, `make web-test` (no web change); `make compose-check`
(no Compose change).

## Not done

- `corporate_action_revision` table and contract: `corporate_actions.csv` is
  shipped as data only; design 03 keeps the contract with #3/#4, so the
  "unresolved split" condition still has no data source.
- `calendar_version` and `tzdata_version` values and the loading of
  `sessions.csv` into `market_session`: #7. The fixture's session list is a
  hand-written table that #7 must reproduce.
- `swing demo`, `swing replay`, `swing verify` and any report: #5. `swing
  ingest` is the only new command; `SWING_ARTIFACT_DIR` stays a placeholder.
- The engine-side use of the documented examples (returns, SMA, ATR, dollar
  volume, the reclaim sequence) is #3's and #4's; this issue only ships the
  values and checks them against the fixture rows with plain `Decimal`
  arithmetic.
- The leaked-evaluation end-to-end test (old manifest equals the original
  run, a leaked manifest gives the documented different list) is #6's; the
  traps exist and are documented.
- `uv lock --offline` cannot re-resolve a moved dependency from the cache; the
  one online lock run is recorded above, not hidden.
- Commit, push, CI run and the close of issue #2 wait for the owner's
  instruction; no issue was edited.
