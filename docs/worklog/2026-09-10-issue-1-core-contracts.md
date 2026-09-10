# 2026-09-10: Issue #1, core contracts, schema, migration runner and the `swing` CLI

## Work

- Ran `/work-issue 1` in plan mode first: read the root and directory
  `CLAUDE.md` files, issue #1 with both comments, the ADR (Deferred,
  decimal-v1, utc-v1, minimum CI), design 02, 05 and 06, the two latest
  worklog entries, and issues #2 and #7 for the coordinated names. Three
  decisions the design leaves open were put to the owner and taken before
  code: Compose PostgreSQL 17 on a non-default port; settings from the process
  environment only with a Makefile `-include .env`; `postgres` tests skip with
  a reason without configuration and `SWING_REQUIRE_DATABASE=1` turns the skip
  into a failure. All are in the ADR section of this date.
- Measured before writing code (CPython 3.14.7, psycopg 3.3.5 binary, libpq
  180006, Docker 29.7.2, Compose 5.5.1, PostgreSQL 17.11 in the container):
  `uv` is not on `PATH`, `.tools/bootstrap/bin/uv` is 0.12.10; a host
  PostgreSQL 18.6 holds 127.0.0.1:5432, so `.env` publishes 55432; the Docker
  daemon's default runtime is the absent `nvidia-container-runtime`
  (`/etc/docker/daemon.json`), so an ignored `compose.local.yaml` pins
  `runtime: runc`; with `internal: true` on the Compose network the container
  reported `PortBindings` but `NetworkSettings.Ports` was `null` and nothing
  listened on 55432, with `internal: false` the loopback listener appeared;
  a no-parameter `execute(str)` runs two statements and keeps `'100%'`
  literal; `options=-c TimeZone=UTC` gives `parameter_status("TimeZone") ==
  "UTC"` and a `timestamptz` written at `-04:00` loads as
  `2026-09-08T17:45:30.123456+00:00` with `tzinfo is UTC`; a naive
  `13:45:30` inserted under `America/New_York` came back as `17:45:30Z`
  (silent completion, hence `to_utc_instant` before every bind);
  `numeric` round-trips `12345.67890123` and `101.50` exactly while
  `Decimal("1E+2")` returns as `Decimal("100")`; `str(Decimal("2E-8"))` is
  `2E-8`, so tests compare values and canonical text; a wrong password gives
  `OperationalError` whose text contains neither password; `CREATE DATABASE`
  raises `ActiveSqlTransaction` unless autocommit and `DROP DATABASE … WITH
  (FORCE)` works with an open session; `pg_advisory_xact_lock` inside a
  savepoint stays held until the outer transaction ends (hence the runner's
  idle-connection rule); a failing multi-statement string rolls back its
  `CREATE TABLE`; editing `pyproject.toml` makes `uv run --frozen --offline`
  rebuild the editable package, which needs hatchling from
  `UV_CACHE_DIR=.cache/uv` (the Makefile's cache), not the user cache.
  `sha256sum` over hand-written bytes: closed bar `38cef122…c3bb`, corrected
  close `50a77733…03a2`, open bar `7b4a0858…5579`, dataset document
  `a8c0be8a…5416`, run document `054e1a8c…1f64`, empty input `e3b0c442…b855`,
  `CREATE TABLE probe (id integer PRIMARY KEY);\n` `dd7a46da…0f54`.
- Test first: `test_core_contracts.py`, `test_manifest_contract.py`,
  `test_database_settings.py` failed at import; then `test_migrations.py`,
  `test_core_storage.py` and `conftest.py` failed at import; then
  `test_cli.py` failed at import. Two of my own test expectations were wrong
  and corrected before the code was touched: `str()` of a small `Decimal` is
  exponent form, and a round-trip close outside `[low, high]` is rejected by
  the contract. No existing expected value changed.
- Code: `types.py` gains the enums and twelve frozen nominal dataclasses;
  `contracts.py` (new, pure) binds decimal-v1/utc-v1 at the input boundary
  and defines the canonical JSON form, `bar_content_hash`,
  `bar_logical_key_text` and the two manifest hashes; `settings.py` (new),
  `database.py` (UTC-session `connect`, `insert_instrument`,
  `insert_raw_object`, `insert_bar_revision` with `ON CONFLICT DO NOTHING`),
  `migrations.py` (new runner); `migrations/0001_core.sql` (13 tables);
  `src/swing/cli.py` with `[project.scripts] swing`; Makefile `-include .env`,
  named `export`, `db-upgrade`; `compose.yaml` network no longer `internal`;
  `tests/typecheck/trust_boundary.py` gains the bar-from-claim negative case.
  Docs: README, `migrations/README.md`, `tests/reference/README.md`,
  `.env.example` (`POSTGRES_HOST`, port note), root `CLAUDE.md` (one bullet,
  149 lines), two status sentences in design `README.md` and 06, and the ADR
  (type boundary, directory mapping, Compose bullet, Deferred list, new dated
  section). The owner's `.env` was created blind by the shell (`openssl rand`
  appended without echo) and never read.

- Owner review of the Not-done list (same day): the #7 values, the #5
  producers and the other write adapters stay with their issues; the
  advisory-lock gap belonged to #1 and was closed with
  `test_a_second_runner_waits_for_the_lock_and_then_skips` in
  `test_migrations.py`: one connection holds `pg_advisory_xact_lock`, applies
  `0001_core.sql` and its version row in an open transaction while a second
  runner in a thread must show `wait_event_type = 'Lock'` in
  `pg_stat_activity`, then report `skipped` after the commit, leaving one
  version row. With the lock statement replaced by `pass` in a backed-up copy
  of `migrations.py` the test failed (the runner raised after the commit and
  returned nothing); the file was restored and the restore checked.
  Ruff's `I001` reordered two constants in the test's import block.

## Verification (with exit codes)

Exit codes read from `pipestatus` directly after each command; `uv` override
recorded with the command; every `uv run` used `UV_CACHE_DIR=.cache/uv`.

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `68 files already formatted`, mypy `Success: no issues found in 32 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), …`, Prettier |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` (no `POSTGRES_*` in the shell; the Makefile include supplied them) | 0 | `183 passed in 2.67s`, 0 skipped |
| `make UV=.tools/bootstrap/bin/uv test` with `.env` moved away | 0 | `169 passed, 14 skipped`; `pytest -rs` shows every skip as `PostgreSQL tests skipped, not passed: POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD not set …` |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` with `.env` moved away | 2 | make `Error 1`: the required-database switch fails instead of skipping |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages`; lock unchanged by `[project.scripts]` |
| `git diff --check` | 0 | no whitespace errors |
| `make compose-check` | 0 | Compose config valid after the network change |
| `docker compose -f compose.yaml -f compose.local.yaml up -d db` | 0 | `swing-trade-db-1` healthy, `127.0.0.1:55432` listening, network `internal=false`, PostgreSQL 17.11 |
| `env -u POSTGRES_* … uv run --frozen --offline swing --help` | 0 | usage with the `db` command, no connection |
| `make UV=.tools/bootstrap/bin/uv db-upgrade` (first) | 0 | `0001 core applied` |
| `make UV=.tools/bootstrap/bin/uv db-upgrade` (second) | 0 | `0001 core skipped` |
| `docker exec swing-trade-db-1 psql -U swing -d swing_trade -At -c …` | 0 | 14 base tables in `public`; `schema_migration` row `1\|core\|1bf63f7fb898`; 0 leftover `swing_test_%` databases |
| Probe script against the Compose database (scratchpad) | 0 | the measured facts listed under Work |

After the concurrency test, same day, same overrides:

| Command | Exit | Result |
|---|---|---|
| `pytest tests/reference/test_migrations.py -k second_runner` with the lock present, then with it mutated to `pass`, then restored | 0 / 1 / — | `1 passed`; `1 failed` (`assert [] == [(MigrationOutcome(… 'skipped'),)]`); `0` mutation lines remain |
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `69 files already formatted`, mypy `Success: no issues found in 32 source files`, `Validated 2 TOML file(s), …` (a first run exited 2 on `I001` in the new test; fixed with `ruff check --fix`) |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` | 0 | `184 passed in 3.53s`, 0 skipped |
| `env -u POSTGRES_* -u SWING_REQUIRE_DATABASE … uv run --frozen --offline pytest -rs` (outside `make`, so the include does not apply) | 0 | `169 passed, 15 skipped`; all 15 skips read `PostgreSQL tests skipped, not passed: POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD not set …` |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace errors |
| `make compose-check` | 0 | config valid |
| `docker exec swing-trade-db-1 psql … "SELECT count(*) FROM pg_database WHERE datname LIKE 'swing_test_%'"` | 0 | `0` leftover test databases |

Not run: `make web-build`, `make web-test` (no web change).

## Not done

- `calendar_version` and `tzdata_version` values, the session function and
  the calendar file: #7. The columns and manifest fields exist and stay
  `None`/required-text as recorded.
- Producers of `code_revision`, `code_revision_dirty`, `dependency_lock_hash`
  and `configuration_hash` (git and lock-file reads): #5 builds the run; the
  contract validates the values.
- Write adapters exist only for `instrument`, `raw_object` and `bar_revision`;
  the other tables are exercised by direct SQL in tests and get adapters with
  #2–#4. `archive.py` is still a placeholder (#2).
- The advisory lock is exercised by two connections in one process (a thread
  and the test's own connection), not by two operating-system processes.
- The Docker runtime pin and the host port choice are machine-local
  (`compose.local.yaml`, `.env`), documented in the README, not committed.
- Commit, push, CI run and the close of issue #1 follow on the owner's
  instruction of 2026-09-10 and are recorded in the next entry.
