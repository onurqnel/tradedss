# 2026-09-14: Issue #6: the offline acceptance suite, the stage-6 session guard and the demo timing

## Work

- **Trigger and rules.**
  - The owner asked in prose for #6 in plan mode, so `/work-issue` was followed from its skill
    file.
  - Read: the issue body and its four comments (the 2026-09-14 current-scope comment holds);
    the ADR Deferred list and the decimal-v1, utc-v1, #4, #11, #12 and #5 sections; design 06,
    03 and 02; `tests/reference/README.md`; and the last two worklog entries.
  - The approved plan is `~/.claude/plans/hazy-rolling-sphinx.md`, outside the repo. No
    planning-with-files plan was used.
  - ponytail was at `full`.
- **Scope from the 2026-09-14 comment.** AC1, AC3, AC6 and AC7 were delivered by #2–#5 tests
  and are only re-run. Four items remained:
  1. the correction appended after the record
  2. the 5.01 future-bar flip
  3. a wrong session or time zone at the trigger
  4. this acceptance record
- **Measured before writing code.** Read-only probes, in memory, with
  `uv run --frozen --offline python`, importing the test helpers. They confirmed hand values
  and were never the source of an expected value.
  - **Stage 6 under a shifted session** (the `_hand` setup: pivot 50.00, ε 0.20, boundary
    47.00; closes 46.90, 50.30, 49.70, 50.30, 50.40, cutoff 17:05Z):

    | Session row | Result |
    |---|---|
    | the listed 13:30–16:00Z | INVALID `base_broken` at 46.90 |
    | 30 minutes later, 14:00–16:30Z | **RECLAIMED at 15:30Z, close 50.30**: a false trigger |
    | an hour later, 14:30–17:00Z | ABOVE `interval_pending` |
    | an hour earlier, 12:30–15:00Z | INVALID `interval_missing` |

    So the issue's "wrong session/timezone cannot create a trigger" did not hold.
  - **The daily funnel at 2026-08-28T20:05Z** with the next-session bars, with and without the
    correction:
    - d = 2026-08-28 and there is no next session
    - SYN-B1 universe PASS: `raw_close` 5.01000000, `median_dollar_volume_20`
      49050000.00000000, `history_sessions` 261.00000000
    - universe (10, 4, 1)
    - watchlist empty, with SYN-A1 and SYN-A2 setup UNKNOWN `next_session_unknown`
    - the snapshot hash differs from the pinned one
  - **Host.**
    - 16 CPUs (11th Gen Intel Core i7-11800H), kernel 6.18.51-1-lts, systemd 261.
    - cgroup v2, with `cpu`, `memory` and `pids` delegated to the user manager.
    - CPU 0's hyperthread sibling is 8.
    - `/tmp`, and so the session scratchpad, is tmpfs; the repository is on ext4.
    - There is no `/usr/bin/time`.
    - `compose.yaml` sets no CPU or memory limit.
- **Owner decisions** (2026-09-14, AskUserQuestion, two rounds, each the recommended option;
  recorded in the ADR section "Offline acceptance suite, the stage-6 session guard and the
  demo timing"):
  1. a stage-6 guard plus tests
  2. the 5.01 flip asserted at the engine and through the CLI
  3. the timing under emulation, with PostgreSQL inside the budget
  4. the data-quality list is the trigger list
  5. evidence removal asserted both ways
- **Plan review.** A Plan agent checked the draft. It found:
  - the missing `/usr/bin/time`
  - shifted-session tests that would pass on the old `session is None` path without
    interval counts
  - the guard's place before the corporate-action and split checks, so a split can never make
    an untrusted row final
  - `0,8` as one physical core's two hyperthreads
  - the tmpfs scratchpad
  - `psql -d postgres` for the reset

  All six were applied.
- **Code** (the only production change):
  - `sessions.starts_between_sessions` says whether a selected minute starts in
    `[previous listed close, open)` or `[close, next listed open)`. An absent neighbour leaves
    that side unbounded.
  - `reclaim._evaluate_row` then returns WAIT_ABOVE / UNKNOWN / `session_unknown` with
    `missing=("session",)` and the derived interval counts. This follows the #12 rule; the
    guard runs before the corporate-action and split checks.
  - The `session_unknown` report sentence in `templates.py` names both causes.
  - The triple already exists, so the vocabulary, `finality.py`, the 0005 CHECKs and the
    canonical contract are unchanged, and the fixture result still hashes to `aafd5feb…eaca5`.
- **Tests, red then green** (`mattpocock-skills:tdd`, at the seams in the approved plan):
  - `test_reclaim.py`:
    - `_hand` gains `sessions=` and `offset=`, and `_hand_snapshot` takes the expiry.
    - `test_minutes_outside_the_listed_session_cannot_trigger` has four cases: the row
      30 minutes late (5/4), an hour late (5/3), an hour early (5/3), and minutes in New York
      time written as UTC (5/0).
    - Before the guard, `pytest … -k …` exited 1 with `4 failed, 2 passed`. The 30-minute case
      was RECLAIMED, the others `interval_pending`, `interval_missing` and `interval_pending`.
    - After the guard, the four modules passed: `95 passed`.
    - Two tests are characterisation tests, green on their first run:
      `test_the_listed_session_breaks_the_base_in_its_first_interval` (the control) and
      `test_a_holiday_on_the_expiry_date_cannot_trigger`. The holiday test goes through the
      existing no-session path and passes with or without the guard.
  - `test_daily_funnel.py`: `test_the_next_session_bar_flips_syn_b1_at_a_later_cutoff` holds
    the probe's values, derived by hand from the fixture README. The window of sessions
    241–260 holds closes 4.81 … 4.99 and 5.01 at 10,000,000 shares; the sorted 10th and 11th
    are 4.90 and 4.91, so the median is 49,050,000. It characterises existing behaviour, so it
    was green on its first run.
  - New `test_mvp_acceptance.py` (`postgres`, one module database). Its fixture runs
    `db upgrade` and the demo, then appends the correction with `ingest_bar_file` (3 rows read,
    3 inserted, the raw object created; hash checked against `later_revisions`). Four tests,
    green on their first run:
    - `test_a_correction_appended_after_the_record_leaves_the_replay_equal`: two revisions per
      SYN-B1 cutoff-day key (4.99, 5.02); replay `reproduced` and byte-equal; `verify` equal
      with no database; also equal without the correction object
    - `test_removing_original_evidence_is_non_reproducible_never_the_later_revision`
    - `test_every_report_row_traces_to_the_recorded_run`: 21 rows, and the event's stored
      triggering revision sits in the manifest's SYN-A1 minute file
    - `test_a_later_cutoff_run_sees_the_next_session_bar`: 5.01 PASS, universe
      (10, 4, 1), no candidate, `insufficient_data`, no stage-6 row, still one `signal_event`,
      and the run replays `reproduced`
  - Test count: 725 → 736.
- **Review (`/work-issue` step 5).** `mattpocock-skills:code-review` ran its standards and spec
  sub-agents over `git diff HEAD` plus the untracked test file.
  - Acted on:
    - `outside_session` renamed `starts_between_sessions`: a bar inside a neighbouring session
      is outside too, but is not flagged.
    - The unused default of `_hand_snapshot` dropped.
  - Kept, with reasons:
    - `module_database` for a module that writes. `test_cli_demo.py`'s `sets` already writes a
      second run into its module database. The correction is appended once in the fixture,
      and the one writing test adds no event, so no test depends on order. In the owner's
      follow-up the same day, the fixture's docstring and the conftest head now say so: the
      tests share one setup, and a test that writes leaves nothing the others read.
    - The two `session_unknown` outcome blocks, the same pattern as the corporate-action
      branch.
    - `starts_between_sessions` comparing aware instants without `to_utc_instant`: both sides
      are aware, so the comparison is exact.
    - The report sentence, which states the cause when the row is unknown.
  - Taken in the follow-up: `_manifest()` in `test_mvp_acceptance.py` is cached with
    `functools.cache`.
  - Spec findings:
    - The holiday test is characterisation (recorded above).
    - The CLI flip runs on a database and archive that also hold the correction. The demo
      reads only the manifest's inputs, so `raw_close` 5.01 is the next-session bar either
      way, and the engine test isolates it.
    - Both departures from the 2026-09-14 comment are recorded in the ADR.
  - Step 4 then ran again (table below).
- **Acceptance criteria of the issue body, with their evidence:**

  | AC | Evidence |
  |---|---|
  | 1 end-to-end test | `test_cli_demo.py::test_demo_replay_and_verify_reproduce_the_fixture_end_to_end` (db upgrade, demo, replay, verify on an isolated database) and the four `test_mvp_acceptance.py` tests |
  | 2 existing suites, mypy, no pass by skipping | `SWING_REQUIRE_DATABASE=1 make test`: 736 passed, none skipped. `make check`'s mypy covers `tests/typecheck/` and `tests/reference/` (`files` in `pyproject.toml`). CI has no database service, so it skips every `postgres` test; a CI run is never evidence for them |
  | 3 no duplicate bar, revision or event | `test_fixture_ingestion.py::test_two_loads_of_identical_bytes_create_no_new_bar_revision_or_raw_object`, `test_cli_demo.py::test_a_second_demo_run_keeps_the_one_event_its_first_run_recorded`; the later-cutoff run leaves one `signal_event` |
  | 4 no false trigger | the data-quality table below |
  | 5 future data and later corrections | `test_mvp_acceptance.py` (correction appended after the record; original evidence removed); the next-session bars are dataset inputs, so they cannot be appended after the record (2026-09-14 comment); the 5.01 counter-check in `test_daily_funnel.py` and `test_mvp_acceptance.py` |
  | 6 canonical comparison and lineage | `test_daily_funnel.py::test_the_canonical_document_is_stable_and_excludes_execution_identity`, `test_replay.py::test_a_replay_under_another_run_id_reproduces_the_recorded_hash`, `test_mvp_acceptance.py::test_every_report_row_traces_to_the_recorded_run` |
  | 7 trust boundaries | `test_text_fixture.py::test_out_of_schema_or_unverifiable_claims_are_rejected`, `test_reporting.py::test_a_script_bearing_note_stays_escaped_text`, `test_cli_demo.py::test_verify_prints_every_untrusted_text_escaped`. "No provider, LLM, broker or notification path" rests on static evidence: `test_cli_demo.py::test_the_runtime_imports_only_the_standard_library_and_the_declared_dependencies` (an AST import allowlist), plus the ingestion and replay import scans. `tests/typecheck/trust_boundary.py` runs under mypy |
  | 8 frozen install and walkthrough | the clean no-dev walkthrough below |
  | 9 demo time | the timing below |

- **Data-quality failures** (decision 4). Each failure maps to the tests that pin it:

  | Failure | Tests |
  |---|---|
  | Open bar | `test_aggregation.py::test_the_open_snapshot_cannot_complete_the_last_interval`, `test_revision_selection.py::test_the_open_snapshot_listed_last_never_beats_the_closed_revision`, `test_cli_demo.py::test_a_mid_session_stage_6_cutoff_records_an_open_reclaim_state`, `test_reclaim.py::test_an_interval_that_has_not_ended_at_the_cutoff_yields_no_bar` |
  | Missing daily bar | `test_daily_funnel_robustness.py::test_one_missing_historical_bar_leaves_the_cut_band_unknown`; SYN-A8 UNKNOWN in `test_daily_funnel.py` |
  | Missing required interval | `test_aggregation.py::test_a_missing_minute_leaves_the_interval_unavailable_never_partial`, `test_reclaim.py::test_a_gap_before_a_later_bar_invalidates`, `test_reclaim.py::test_every_hole_is_a_gap_once_the_last_interval_is_available` |
  | Delayed data | `test_reclaim.py::test_delayed_or_absent_data_cannot_trigger`, `::test_the_last_interval_is_pending_not_expired_until_it_is_ready`, `::test_a_delayed_minute_is_pending_until_the_session_is_complete_then_a_gap` |
  | Unresolved split | `test_reclaim.py::test_splits_learned_late_invalidate_the_frozen_setup`, `test_daily_funnel.py::test_split_resolution_pending_and_unknown_cases` |
  | No corporate-action source | `test_reclaim.py::test_no_corporate_action_source_cannot_trigger`, `test_daily_funnel.py::test_no_corporate_action_input_makes_stage_5_unknown` |
  | Expiry | `test_reclaim.py::test_syn_a2_breaks_out_once_and_expires_without_an_event` |
  | Valid above/lost/reclaimed: one event (the review follow-up adds this row) | `test_reclaim.py::test_syn_a1_reclaims_once_with_the_documented_sequence`, `::test_the_reclaim_is_terminal_and_emits_exactly_one_event`; end to end `test_cli_demo.py::test_a_second_demo_run_keeps_the_one_event_its_first_run_recorded` |
  | First breakout only | `test_reclaim.py::test_the_first_breakout_alone_is_not_a_reclaim` and the SYN-A2 test above |
  | Unavailable revision or evidence | `test_replay.py::test_missing_evidence_is_an_explicit_non_reproducible_status`, `::test_damaged_evidence_is_non_reproducible`, `test_mvp_acceptance.py::test_removing_original_evidence_is_non_reproducible_never_the_later_revision` |
  | Holiday | `test_sessions.py::test_a_holiday_yields_no_interval`, `test_reclaim.py::test_a_holiday_on_the_expiry_date_cannot_trigger` |
  | Wrong session or time zone | `test_reclaim.py::test_minutes_outside_the_listed_session_cannot_trigger` (four cases), `::test_no_session_closing_at_the_expiry_is_unknown`, `::test_the_session_guard_runs_before_the_corporate_action_and_split_checks` (two cases, review follow-up), `test_sessions.py::test_a_start_between_the_session_and_its_listed_neighbours_is_flagged` (review follow-up), `test_utc_v1_contract.py::test_a_naive_instant_is_rejected_everywhere`, `test_daily_funnel.py::test_a_naive_cutoff_is_rejected` |
  | 13 / 7 intervals | `test_sessions.py::test_a_regular_fixture_session_yields_thirteen_closed_intervals`, `::test_the_thirteen_hundred_early_close_yields_seven`, `::test_a_market_session_early_close_from_the_contract_yields_seven`, `::test_dst_boundaries_keep_thirteen_intervals_anchored_at_the_local_open` |
  | No data, empty list | `test_daily_funnel.py::test_a_cutoff_before_readiness_is_a_valid_empty_result`; end to end, `test_mvp_acceptance.py::test_a_later_cutoff_run_sees_the_next_session_bar` |

  Ingestion rejections (grammar, NUL, backdated, conflict, rights) stay with #2 and #11 and ran
  inside `make test`.
- **Clean install and walkthrough** (criterion 8):
  - **The tree.** Taken after the review fixes and before the docs of this entry were written:
    - `git clone` of `31174f1` into the ignored `.local/acceptance/clean`
    - the uncommitted diff applied with `git apply`, and `test_mvp_acceptance.py` copied in;
      the import-order fix copied in afterwards
    - code files byte-equal to the working tree (`cmp`)
    - no `.env` in the clone
  - **The install.** `uv sync --frozen --offline --no-dev` gave Python 3.14.7. `pytest`,
    `mypy` and `ruff` do not import; `swing` and `psycopg` do.
  - **The database.** A throwaway `postgres:17-bookworm` container, PostgreSQL 17.11, ran with
    `--runtime runc --cpuset-cpus 0,8 --memory 2g --memory-swap 2g`,
    `POSTGRES_HOST_AUTH_METHOD=trust`, on `127.0.0.1:55433`. The CLI got `POSTGRES_*` in its
    environment, with the placeholder password `unused-trust-auth`, which trust auth ignores.
    No `.env` was read, and the owner's Compose database was not touched.
  - **The commands**, each `uv run --no-dev --frozen --offline swing …` from the clone:

    | Command | Exit | Output |
    |---|---|---|
    | `db upgrade` | 0 | `0001 core` … `0005 run_results applied` |
    | `demo --manifest fixtures/demo/manifest.json --output …/walk/demo --raw-dir …/walk/raw` | 0 | `result_hash=aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5`, `candidates=2 events recorded by this run=1` |
    | `replay --run-manifest …/walk/demo/run.json --output …/walk/replay --raw-dir …/walk/raw` | 0 | `reproduced` |
    | `verify --left …/walk/demo --right …/walk/replay` | 0 | `equal: canonical-output-v1 aafd5feb…eaca5` |

    After the runs, `pytest` still did not import.
- **Identities of the walkthrough run:**

  | Identity | Value |
  |---|---|
  | Dataset manifest | `de0b542f00f2d0ea42ec6346fd326275ec3f3814c6606fc177d8731fa80650b8` |
  | Setup | `base_reclaim` `v1`, definition hash `ffaaf7a90ca06aeadef5a5419fd35a0473fd1f38bf5a129aec0123925908ca61` |
  | Result | `aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5` |
  | Code | `31174f14d9995a811dc01e93a27f09e86d8bba1b`, dirty `true` |
  | Lock | `d12c9817e3f43dcef24e4e2d9c01687465eeeaffdca359da3d53f68c1bc6a165` |
  | Run manifest | `10929279f582f4218b99675c797155fa98e9c01f88f86f068c037be81978dbd6` |
  | `calendar_version`, `tzdata_version` | both `null` (#7) |

- **Demo timing** (criterion 9, decision 3):
  - **The timed command.** A stdlib wrapper, `timed.py`, runs the command through `subprocess`
    and measures `time.monotonic()`, `RUSAGE_CHILDREN.ru_maxrss` and the scope's own
    `memory.max` and `memory.swap.max`:
    `systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0 taskset -c 0,8 .venv/bin/python timed.py uv run --no-dev --frozen --offline swing demo --manifest fixtures/demo/manifest.json --output … --raw-dir …`
  - **The emulation.** The CLI and the container share CPUs 0 and 8, one physical core's two
    hyperthreads, and each has 2 GB of memory and no swap.
  - **Per run.** Each run started from a fresh database
    (`docker exec … psql -U swing -d postgres -c 'DROP DATABASE IF EXISTS swing_acceptance WITH (FORCE)' -c 'CREATE DATABASE swing_acceptance'`),
    a `db upgrade`, and a fresh raw directory and output, all on ext4.
  - **What is excluded:** the install, the reset and `db upgrade`. `uv run`'s start is
    included. The walkthrough had already compiled the bytecode.

    | Run | Exit | Elapsed | Largest child RSS |
    |---|---|---|---|
    | 1, empty database | 0 | 5.983 s | 68,272 KB |
    | 2, empty database | 0 | 3.546 s | 68,224 KB |
    | 3, empty database | 0 | 5.013 s | 68,340 KB |
    | 4, empty database | 0 | 3.114 s | 68,312 KB |
    | 5, empty database | 0 | 3.076 s | 68,260 KB |
    | 5 again, dataset already ingested | 0 | 2.955 s | 68,132 KB |

    Every run reported `cpus=[0, 8]`, `memory.max` 2147483648 and `memory.swap.max` 0.
  - **Verdict: met under emulation on a 16-core host.** The median is 3.546 s and the max
    5.983 s, against ≤ 10 s. This is not a 2 vCPU / 4 GB VM: the core turbo-boosts, and a
    CPU-set emulation does not model a hypervisor.
  - The container was stopped and removed with `docker stop`.
- **The timing spread** (the owner's follow-up the same day). It used a new clone of the same
  tree, the same limited container and the same scope, each run on a fresh database.
  - **Series A**, 20 runs of the timed command after one untimed warm-up:
    - All exited 0. Median 3.152 s, min 3.074 s, 90th percentile 4.335 s, max 5.298 s.
    - 13 runs took 3.07–3.17 s and 7 took 3.46–5.30 s.
    - The `some` stall per run in `cpu.pressure` and `io.pressure` was at most 0.026 s CPU and
      0.011 s IO for the CLI's scope, and 0.037 s CPU and 0.125 s IO for the container. Nothing
      waited.
  - **Process start.** `swing --help` takes 0.44–0.46 s through
    `uv run --no-dev --frozen --offline` and 0.21 s from the clone's `.venv/bin/swing` once
    warm, so `uv run` adds about 0.23 s.
  - **Series B and C**, 20 runs each of an in-process demo. The scratch script `phased.py`
    wraps, by name, the functions `swing.runs` and `swing.cli` call, and times each.
    - Fast runs total 2.85–2.96 s: `ingest_dataset` 1.96–2.05 s, `_evaluate` 0.72–0.81 s,
      `persist_run` 0.04 s, the code identity 0.02 s, and rendering plus the swap under 0.04 s.
    - In a slow run, one window of about 1–2 s runs at half speed. It is either `_evaluate`
      (1.37–1.52 s) with `persist_run` (0.05–0.07 s), or the import (0.36–0.39 s) with
      `ingest_dataset` (2.2–3.9 s).
    - `_evaluate`'s CPU time equals its wall time in every run (1.422 s of 1.440 s in a slow
      one). The process does not wait; the same pure-Python work gets half the cycles.
    - PostgreSQL's autovacuum and autoanalyze counts after each run do not follow the slow
      runs: 0/1 in slow and fast runs alike.
  - **Idle host.** Over 30 s with nothing of this work running, CPUs 0 and 8 were at most 7 %
    busy (the ACPI IRQ thread took 2.7 %), and the clocks moved between 800 MHz and 4.5 GHz.
  - **Series D**, 12 in-process runs with CPU 0/8's `scaling_cur_freq` sampled every 0.1 s:

    | Runs | Total | Mean clock during the run |
    |---|---|---|
    | 7 fast | 2.87–3.07 s | 4.27–4.54 GHz |
    | 4 slow | 4.73–5.57 s | 2.30–2.80 GHz |
    | D8 (a slow `_evaluate` only) | 3.91 s | 3.37 GHz |

    `_evaluate` doubles when the clock halves.
  - **Cause: the laptop CPU's clock.** Under back-to-back load the i7-11800H drops from about
    4.5 GHz to about 2.3 GHz for a few seconds at a time, and whatever phase falls into that
    window runs at half speed. Whether the power limit or the thermal limit triggers it was not
    read. It is not the code, PostgreSQL, IO or other processes. The slowest demo measured,
    5.983 s, stays under 10 s.
  - The container was stopped and removed with `docker stop`.

## Verification (with exit codes)

`uv` is not on this host's `PATH`. Each command used the machine-local
`.tools/bootstrap/bin/uv`, recorded with the command, and `UV_CACHE_DIR=.cache/uv`. Every
database run was preceded by `docker compose ps` (`swing-trade-db-1 running healthy`), ran
under `ulimit -u` and `timeout`, and was piped through `grep -iv password`.

| Command | Exit | Result |
|---|---|---|
| `gh issue view 6 --repo onurqnel/swing-trade`, then with `--comments` | 0, 0 | body and four comments |
| the two probes (`uv run --frozen --offline python -`, in memory) | 0, 0 | the tables under "Measured before writing code" |
| `uv run --frozen --offline pytest tests/reference/test_reclaim.py -q -k "outside_the_listed or holiday_on_the_expiry or listed_session_breaks"` before the guard | 1 | `4 failed, 2 passed` (red) |
| `uv run --frozen --offline pytest tests/reference/test_reclaim.py tests/reference/test_daily_funnel.py tests/reference/test_reporting.py tests/reference/test_sessions.py -q` after the guard | 0 | `95 passed in 2.04s` |
| `ruff format` / `ruff check` over the six changed files (first attempt) | 2 | not run: zsh passed the `$F` list as one path |
| the same, paths written out | 0, 0 | `1 file reformatted, 5 files left unchanged`; `All checks passed!` |
| `PYTEST_ADDOPTS="tests/reference/test_mvp_acceptance.py -q -rs" SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` | 0 | `4 passed in 7.92s` |
| `make UV=.tools/bootstrap/bin/uv typecheck` | 0 | `Success: no issues found in 81 source files` |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test`, before the review | 0 | `736 passed in 105.79s` |
| `make UV=.tools/bootstrap/bin/uv check`, before the review | 0 | as the final row |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test`, after the review fixes | 0 | `736 passed in 102.66s` |
| `make UV=.tools/bootstrap/bin/uv check`, after the rename | 2 | Ruff `I001`: the renamed import sorted after `session_closing_at`; fixed |
| `make UV=.tools/bootstrap/bin/uv check`, again | 2 | `make: .tools/bootstrap/bin/uv: No such file or directory`: a parallel command had moved the shared shell into the clone; not a result |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check`, after the review fixes | 0 | no whitespace error |
| clean clone: `git clone`, `git apply`, `cp --parents` | 0 | tree above |
| `uv sync --frozen --offline --no-dev` in the clone | 0 | dev packages absent |
| `docker run -d --rm --name swing-acceptance-db …` and `pg_isready` | 0, 0 | `accepting connections`, PostgreSQL 17.11 |
| walkthrough `db upgrade`, `demo`, `replay`, `verify` | 0, 0, 0, 0 | table above |
| six timed runs | 0 each | table above |
| `docker stop swing-acceptance-db` | 0 | no container left |
| final: `SWING_REQUIRE_DATABASE=1 make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv test` | 0 | `736 passed in 103.69s`, no skip |
| final: `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv check` | 0 | Ruff `All checks passed!`, `146 files already formatted`, mypy `Success: no issues found in 81 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, Prettier `All matched files use Prettier code style!` |
| final: `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 0.49ms` |
| final: `git diff --check` | 0 | no whitespace error in the tracked changes |
| `grep -nE ' +$'` over this entry and `test_mvp_acceptance.py` (untracked, outside `git diff`) | 1 | no trailing whitespace |
| added lines starting with `#<digit>` (MD018), over `git diff -U0` and this entry | 1 | none |
| `rm -rf .local/acceptance`, after listing it (`clean`, `timing`, `walk`, `work.patch`) | 0 | the scratch sets are gone; `.local/raw` stays |
| follow-up: `git clone`, `git apply`, `cp --parents`, then `uv sync --directory <clone> --frozen --offline --no-dev` | 0, 0 | base `31174f1` plus 12 changed files; `pytest` does not import |
| follow-up: `docker run -d --rm --name swing-acceptance-db …` (the same flags) and `pg_isready` | 0, 0 | `accepting connections` |
| follow-up: series A, 20 timed runs after an untimed warm-up | 0 each | median 3.152 s, max 5.298 s |
| follow-up: `swing --help` through `uv run --no-dev --frozen --offline` and through `.venv/bin/swing`, 5 each | 0 each | 0.44–0.46 s, and 0.21 s once warm |
| follow-up: series B, C and D (20, 20 and 12 in-process runs) | 0 each | the spread above |
| follow-up: 30 s idle sampling of `/proc/stat` and `scaling_cur_freq` | 0 | CPUs 0 and 8 at most 7 % busy |
| follow-up: `docker stop swing-acceptance-db` | 0 | no container left |
| follow-up, after the conftest and `_manifest` edits: `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv check` | 0 | Ruff `All checks passed!`, `147 files already formatted`, mypy `Success: no issues found in 81 source files`, the configuration check, Prettier |
| follow-up: `SWING_REQUIRE_DATABASE=1 make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv test` | 0 | `736 passed in 101.61s`, no skip |
| follow-up: `rm -rf .local/acceptance`, after listing it (`clean`, `timing`, `work.patch`) | 0 | removed; `.local/raw` stays |

## Not done

- **`make web-build`, `make web-test` and `make compose-check`: not run.** Nothing under
  `web/` or `src/swing/api/` changed, and neither did any Compose file; the timing container
  was started with `docker run`, not Compose.
- **Criterion 5's calendar clause and criterion 6's version fields.** The calendar clause of
  06 criterion 5 (counts from the versioned calendar) and the `calendar_version`/
  `tzdata_version` part of criterion 6 wait for #7. The walkthrough run records both as
  `null`.
- **Stage-6 outcomes after the close.** They are asserted at the recorded cutoff only,
  because issue #13 changes finality after the close.
- **A session list and bars shifted together.** Nothing short of #7's calendar can detect them.
- **A row listed late whose pre-open minutes are delayed or absent** (found by the owner's
  later review of this tree, [its entry](2026-09-14-issue-6-review-and-fixes.md); recorded in
  the ADR limits). The guard reads only the minutes ready at the cutoff, so such a row can
  still trigger, as it did before the guard.
- **A final outcome reopened by a later minute outside the session** (found by the same later
  review; recorded in the ADR limits; the owner kept the rule). An after-hours or next-session minute
  ready at a later cutoff turns RECLAIMED, INVALID or EXPIRED into the open `session_unknown`.
  It feeds the decision of issue #13 on a minute arriving after the completeness instant.
- **The `ponytail:` marker** in `src/swing/calculation/sessions.py`, inside
  `starts_between_sessions`. A feed's pre- or post-market minutes also land between sessions
  and would make every row `session_unknown`. The upgrade path is for the feed's adapter to
  filter them when a live feed arrives.
- **The timing target on a real 2 vCPU / 4 GB VM.** It was not measured; only the emulation
  above was. QEMU and `/dev/kvm` are on this host, and a local VM needs a guest image that the
  owner has not asked for. The spread is explained (the clock drop above), but whether the
  power limit or the thermal limit causes it was not read.
- **The walkthrough's tree** predates this entry and the documentation edits. Its `src/` files
  were byte-equal to the final tree; `tests/reference/conftest.py` and
  `test_mvp_acceptance.py` changed after it (the follow-up edits above), and the review
  follow-up changed only tests and documentation.
- **Kept after the review**, with the reasons given under Work: the repeated outcome block and
  the comparison without `to_utc_instant`.
- **The work-order table** still lists #6 as open. The owner closes the issue.
- **No commit, push or issue edit.** Each waits for the owner's ask. The owner's review ran in
  a separate session the same day; its findings, the fixes and their checks are in
  [that day's review entry](2026-09-14-issue-6-review-and-fixes.md).
