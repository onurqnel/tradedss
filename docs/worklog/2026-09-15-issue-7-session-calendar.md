# 2026-09-15: Issue #7: the versioned session calendar `nyse-v1` and the packaged tzdata

## Work

- **Trigger and reading.**
  - Issue #7 (M1-02) was worked as `/work-issue 7` in plan mode.
  - Read, in the protocol's order:
    - the issue body and both comments; the owner's current-scope comment of 2026-09-14
      holds;
    - the root, calculation, replay, ingestion and reporting `CLAUDE.md`;
    - the ADR Deferred list, decimal-v1 and utc-v1, and the #1, #2, #4, #5, #11, #12 and #6
      sections;
    - design 03 "Sessions and bars";
    - issue #13, which is blocked by #7;
    - the last two worklog entries.
  - One session, so no planning-with-files plan was started. The approved plan is
    `~/.claude/plans/7-cozy-harp.md`, outside the repo; this entry is the record.
- **Owner decisions (2026-09-15, one grilling round; each the recommended option).**
  1. `SessionWindow` stays the engine type. The calendar yields the #1 `MarketSession`.
  2. `RunConfiguration.calendar_hash` replaces `session_list_hash`:
     - the calendar bytes are archived;
     - the record becomes `run-record-v2`.
  3. The calendar covers 2025-08-15 to 2028-12-31. A run derives its sessions over the
     dataset's coverage.
  4. Test seams:
     - the public functions;
     - `replay_original_run`;
     - the `postgres` demo CLI test.

  A replay whose recorded versions are unavailable is `non_reproducible`. That is the owner's
  comment and design 06 criterion 6, not a new question. The owner also allowed the Compose
  `db` to start for the runs and stop afterwards.
- **Measured before writing code** (`.venv/bin/python -B`, CPython 3.14.7):
  - **Lookup order.**
    - `zoneinfo.TZPATH == ('/usr/share/zoneinfo',)`, with no `+VERSION`.
    - `tzdata.zi` says `# version 2026c`.
    - The venv held no `tzdata` package.
    - `ZoneInfo._new_instance` (`/usr/lib/python3.14/zoneinfo/_zoneinfo.py:66-77`) opens a
      `TZPATH` file first and uses the package only as a fallback.
  - **The package.**
    - `uv lock --offline` added `tzdata` from the cache.
    - `uv sync --frozen --offline` failed: the cache held the index entry, not the wheel.
    - One online `uv sync --frozen` installed `tzdata==2026.3`.
    - `tzdata.IANA_VERSION == '2026c'` (`__version__` 2026.3), with no `py.typed`.
    - The package's `America/New_York` bytes differ from the system file's.
  - **Offsets and folds** from the package zone:
    - 09:30 is 14:30Z on 2026-01-15 and 13:30Z on 2026-08-28.
    - The DST pairs 2025-10-31 / 2025-11-03 and 2026-03-06 / 2026-03-09 give the fixture's
      UTC opens.
    - The `fold` readings disagree for 2026-03-08 02:30 (−05:00 / −04:00) and 2025-11-02
      01:30.
  - **Decoy.** With `reset_tzpath` pointed at a directory holding the package's UTC file as
    `America/New_York`, `ZoneInfo(key)` reads +00:00 and `ZoneInfo.from_file` on the
    package file reads −05:00.
  - **Cairo, weekday transitions.** 2026-04-24 (Fri) 00:30 does not exist
    (+02:00 / +03:00), and 2026-10-29 (Thu) 23:30 occurs twice.
  - **Sources.**
    - `curl` fetched `https://www.nyse.com/trade/hours-calendars`: 109,215 bytes, sha256
      `99ecda73…eec74`. The raw table text gives the 2026–2028 holidays and the footnoted
      early closes.
    - The WebFetch tool's summary of the same page listed 2026-07-03 as an early close,
      dropped Thanksgiving and made 2027-12-24 an early close, so it was not used.
    - The ICE press release was a Cloudflare challenge, and the Wayback query returned 429.
    - The 2025 rows come from `https://www.nyse.com/publicdocs/ICE_NYSE_2025_Yearly_Trading_Calendar.pdf`
      (sha256 `3e8b540a…4226e`, one page). It was read visually because its colour marks
      carry no text: 2025-09-01, 11-27 and 12-25 are closed; 11-28 and 12-24 close early.
  - **Shell values** (plain `json`, `sha256sum`):
    - The `definition` object is 2270 canonical bytes, `3002384e…6496e4`.
    - All 39 dates are ascending weekdays with no overlap.
    - The fixture window matched `sessions.csv` with 0 mismatches.
    - The file hashes to `1e36af51…0a5e`.
    - The new configuration document is 377 bytes, `942c178a…7e6c`.
- **Built.**
  - **Time-zone data:**
    - `tzdata>=2026.3` as a direct dependency.
    - `timebase.tzdata_version`, `timebase.packaged_zone` and `timebase.local_instant`.
  - **The calendar:**
    - `calendars/nyse-v1.json` and `schemas/calendar.schema.json`, added to the
      `check_scaffold.py` payloads.
    - The pure `session_calendar` module: `calendar_from_document`, `market_session`,
      `session_windows`.
    - The file boundary `infrastructure/calendars.py`.
  - **Run and replay wiring:**
    - `record.py`: `calendar_hash`, `run-record-v2`, and both versions required.
    - `original.py`: the calendar read by hash, the version check, and the sessions over the
      coverage.
    - `runs.py` and `cli.py`: `--calendar`, the calendar archived, the versions recorded.
    - `dataset.py`: `FixtureRunDefaults.session_list` removed.
    - The report's `calendar_hash`.
  - **Docstrings** that promised #7, and the `ponytail:` comment in `sessions.py`, which lost
    its "until #7" clause.
- **Tests** (hand values; red observed before each green):
  - **Slice 1, `timebase`.** Collection error (red), then 4 passed.
  - **Slice 2, the calendar.** Collection error, then 34 passed.
  - **Slice 3, the file boundary.** Collection error, then 36 passed.
  - **Slice 4, record and replay.** 21 failed and 7 errors, then 37 passed with 1 failure:
    the hand byte count 381 → 377 was not yet updated in the literal change. mypy refused
    `**dict` into `_record`, and the test was rewritten.
  - **Slice 5, demo and report.** 20 failed, 62 passed and 18 skipped on the non-database
    tests, then green.
  - **Expected-value change** (its own hunk for the commit split): `test_replay.py`
    `CONFIGURATION_HASH` `5e43f35e…` (381 bytes) becomes `942c178a…` (377 bytes). The
    rationale is decision 2: `calendar_hash` replaces `session_list_hash`.
  - **Count:** 739 → 782 tests, and 783 after the sweep's new demo test. `test_session_calendar_v1_contract.py` has 36.
    `test_replay.py` gains 6 tests and 1 import-scan case. `test_cli_demo.py` gains 1.
    `test_run_defaults.py` loses its undeclared-sessions case.
- **Review** (`mattpocock-skills:code-review`, two read-only subagents over `git diff HEAD`
  plus the untracked files).

  | Finding | Axis | Action |
  |---|---|---|
  | calculation reads package files (`packaged_zone`) | standards | recorded as a narrow exception in the ADR section; the issue places the release function in calculation |
  | ADR section and worklog missing | standards | written (this entry, the ADR section) |
  | `run-record-v1` refusal names only v2 | spec | message names both; test matches `'run-record-v1' is not 'run-record-v2'` |
  | dangling `"path the "` in the demo help | standards | rewrapped |
  | `SessionCalendar` without a docstring | standards | added |
  | calendar file read twice in `runs.py` | both | kept, reason under Not done |
  | no `functools.cache` on `packaged_zone` (the plan named it) | spec | kept uncached, reason under Not done |
  | no function returns the local open/close | spec | recorded in the ADR section (the calendar's wall clock; `MarketSession` shape decided) |
  | `_date`, `_object`, `_text` resemble helpers elsewhere | standards | kept, reason under Not done |
  | `tzdata` without an upper bound | standards | kept, reason in the ADR section |
  | stale `run-record-v1` in `development.md`, `migrations/README.md` | spec | updated; the `0005` comment stays (immutable) |

- **Owner decisions after the review** (2026-09-15, one AskUserQuestion round; each the
  recommended option):
  - The calculation exception stands: `packaged_zone` and `tzdata_version` read the locked
    package's files, as the ADR section records.
  - The kept review items stay as recorded: the double read, the uncached zone and the three
    helpers.
  - The demo timing is not re-measured.
  - The comment on #13 naming `session_calendar` as the calendar close's source is posted with
    #7's close.

  The owner runs the correctness `/code-review` in a separate session, before any commit.
- **Pre-review sweep.** Ultracode was on, so this ran as the workflow `issue-7-pre-review-sweep`:
  6 read-only agents, 4 finders and 2 skeptics, no edits.
  - **Calendar data.** Both calendar checks found no discrepancy.
    - The 2026–2028 rows were compared with the saved page's table and footnotes, parsed with
      the standard library: 10, 10 and 9 holidays; 2, 1 and 2 early closes.
    - The 2025 rows were compared with the PDF, rendered at 400 dpi per month.
  - **Findings.** 12 confirmed and 7 refuted. The refuted ones:
    - dated ADR bullets that point forward to #7;
    - the utc-v1 "no production code" sentence, already stale before #7;
    - the fixture manifest's description;
    - the #6 correction paragraph;
    - design 04's conditional;
    - the `next_session_unknown` report text.

    Each still holds or is dated history.
  - **Acted on:**
    - `README.md`: which replays are `non_reproducible`.
    - `docs/development.md`: the demo's step order, and the "names both values" scope; a
      `run-record-v1` file is refused.
    - `src/swing/calculation/CLAUDE.md` names the tzdata exception.
    - `schemas/README.md` names the calendar schema.
    - Design 02, 05 and 06 no longer present the tzdata blocker or the missing calendar
      path as open.
    - The ADR directory row gains `calendars/`, and the new section records that
      `fixture.sessions_file` is no longer checked against `data_only_files`.
    - The decoy test also checks the calendar's own sessions. A mutant switching
      `session_calendar` to a plain `ZoneInfo` lookup fails it, with the winter open at
      09:30Z.
    - A new `postgres` demo test runs a calendar of version `nyse-v2` with the package's
      `IANA_VERSION` patched to `2099z`. It finds both values in `run.json`, the copy's
      hash as `calendar_hash`, and the baseline result hash.
- **Documentation.**
  - The ADR gains the section "Session calendar `nyse-v1` and packaged tzdata (2026-09-15,
    issue #7)".
  - `README.md` ("Working today", the layout).
  - `docs/development.md` (the demo, the replay, the `run.json` row).
  - `tests/reference/README.md` (the #7 bullet, the check row).
  - `fixtures/demo/README.md` (the session list is no longer a run input).
  - `migrations/README.md`.
  - This entry and its index row.

## Verification (with exit codes)

`uv` is not on this host's `PATH`. Every `make` ran as
`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`, and direct uv commands used
`UV_CACHE_DIR=<repo>/.cache/uv`. The database runs ran under `ulimit -u 4096` and `timeout`,
piped through `grep -iv password`, after `docker compose ps`.

| Command | Exit | Result |
|---|---|---|
| `gh issue view 7 --repo onurqnel/swing-trade`, then with `--comments`; `gh issue view 13` | 0, 0, 0 | bodies and comments (the compound first call ended 2 on an absent `.planning`) |
| probes above (`.venv/bin/python -B`) | 0 each; the first tzdata probe script 1 | as listed; the script's last line read `_file_path`, which the C `ZoneInfo` lacks |
| `uv lock --offline` | 0 | `Resolved 34 packages`; `uv.lock` +2 lines |
| `uv sync --frozen --offline` | 1 | `Failed to download tzdata==2026.3`: wheel not cached |
| `uv sync --frozen` (online, once) | 0 | `+ tzdata==2026.3` |
| `curl` of the NYSE page, the 2025 PDF, the ICE release; Wayback query | 0, 0, 0, 0 | page and PDF used; ICE a Cloudflare challenge; Wayback 429 |
| slice red runs (pytest, piped to `tail`) | not captured | collection errors ×3; then `21 failed … 7 errors`; then `20 failed, 62 passed, 18 skipped` |
| `mypy src/swing/calculation/timebase.py` before the ignore | 1 | `Library stubs not installed for "tzdata"  [import-untyped]` |
| pytest `tests/reference` without `POSTGRES_*` | 0 | `682 passed, 100 skipped` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d db` | 0 | healthy after 6 s |
| `make check` (first two runs) | 2, 2 | `E501` in the `original.py` docstring, rewrapped |
| `SWING_REQUIRE_DATABASE=1 make test` (before the review) | 0 | `782 passed in 102.96s` |
| `code-review` standards and spec subagents | completed | findings in the table above |
| after the review: `make check` | 0 | Ruff `All checks passed!`, `151 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated … 4 JSON schema(s), and 4 payload(s)`, Prettier |
| after the review: `SWING_REQUIRE_DATABASE=1 make test` | 0 | `782 passed in 100.63s`, none skipped |
| after the review: `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| after the review: `git diff --check` | 0 | no whitespace error in the tracked changes |
| `ponytail:` and trailing-space scan of the diff and the untracked files; added `#<digit>` lines | 1, 1 | none added |
| `docker compose -f compose.yaml -f compose.local.yaml stop db` | 0 | `Exited (0)`, the state it was found in |
| `issue-7-pre-review-sweep` workflow (6 agents) | completed, 0 agent errors | 12 confirmed, 7 refuted; calendar transcription: no discrepancy |
| the decoy test, unmutated, then with `session_calendar.packaged_zone` replaced by `ZoneInfo` in memory | 0, 1 | `1 passed`; `1 failed` (winter open 09:30Z) |
| `docker compose -f compose.yaml -f compose.local.yaml up -d db` (again) | 0 | healthy after 6 s |
| after the sweep: `make check` | 0 | Ruff `All checks passed!`, `152 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated … 4 JSON schema(s), and 4 payload(s)`, Prettier |
| after the sweep: `SWING_REQUIRE_DATABASE=1 make test` | 0 | `783 passed in 108.42s`, none skipped |
| after the sweep: `uv lock --check --offline`, `git diff --check` | 0, 0 | `Resolved 34 packages`; no whitespace error |
| after the sweep: added `ponytail:` markers and `#<digit>` lines | 0, 1 | the only `ponytail:` hits are prose naming the existing marker; no `#<digit>` line |
| `docker compose -f compose.yaml -f compose.local.yaml stop db` (again) | 0 | `Exited (0)`, the state it was found in |

## Not done

- **Commit, push, the issue comment and close.** These wait for the owner's ask. Suggested
  split, following the #12 precedent:
  1. the `test_replay.py` configuration literal (`CONFIGURATION_HASH`,
     `CONFIGURATION_BYTES`, the 377 count) with its rationale, before the code that forces
     it;
  2. the dependency and `timebase`;
  3. the calendar;
  4. the run and replay wiring;
  5. the documentation.
- **`ponytail:` markers.** None added. The existing marker in `sessions.py` keeps its ceiling:
  a feed's pre- and post-market minutes would make every row `session_unknown` until its
  adapter filters them.
- **The calendar file read twice by `swing demo`**, once to load and once for the bytes, as
  with the setup file. It was kept because the demo evaluates the archived bytes through
  `resolve_recorded_inputs`, which checks the archived calendar's version against the
  manifest. The record cannot pair its hash with bytes other than those evaluated.
- **`packaged_zone` has no cache** (the plan named `functools.cache`). A cache would let the
  decoy test pass on a zone loaded before the decoy. `session_windows` loads the zone once per
  call. `market_session` loads it per call, about 520 times in the fixture test, all within
  0.3 s.
- **No function returns the local open and close.** They are the calendar's own wall clocks.
  `MarketSession` carries the UTC bounds, as decision 1 chose.
- **`_date`, `_object` and `_text` in `session_calendar.py`** resemble
  `market_data.parse_calendar_date`, `setup._require_keys` and `record._text`. `calculation`
  cannot import `ingestion`, the others are private, and merging them is a refactor outside
  #7.
- **The `market_session` table stays unwritten.** Its shape is #1's, and database tables are
  outside the issue.
- **Stored `run-record-v1` runs no longer replay.** This follows decision 2; they are refused
  by name. The `0005_run_results.sql` comment still says `run-record-v1`, because applied
  migrations are immutable.
- **The calendar's dates after 2026-08-28** serve no run yet (decision 3).
- **The demo timing** was not measured again. The demo now derives 261 sessions from the
  calendar.
- **`make web-build`, `make web-test` and `make compose-check`**: not run. Nothing under
  `web/`, `src/swing/api/` or a Compose file changed.
- **The work-order row M1-02 still reads `open`.** The owner closes the issue, and with it
  the row.
