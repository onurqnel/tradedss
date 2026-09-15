# 2026-09-15: Issue #13: the stage-6 completeness instant, final `interval_missing` and `run-record-v3`

## Work

- **Trigger and reading.**
  - Issue #13 (M1-03) was worked as `/work-issue 13` in plan mode.
  - Read, in the protocol's order:
    - the issue body and both owner comments; the 2026-09-14 current-scope comment holds where
      it and the body differ, and the 2026-09-15 comment names the calendar close and the
      configuration literal `942c178a…`;
    - the root, calculation, replay and reporting `CLAUDE.md`;
    - the ADR Deferred list, decimal-v1 and utc-v1, and the #4, #12, #5, #6 and #7 sections;
    - design 03 "Stage 6" and "Sessions and bars", design 02 "Three kinds of time" and
      "Point-in-time rules";
    - the last two worklog entries.
  - One session, so no planning-with-files plan was started. The approved plan is
    `~/.claude/plans/13-atomic-sunrise.md`, outside the repo; this entry is the record.
- **Owner decisions (2026-09-15, one grilling round; each the recommended option).** C is the
  reclaim session's `close_at` plus 60 s.
  1. **Freeze at C, pending before it.** At a cutoff at or after C, stage 6 reads every input as
     of C: minutes, corrections and split knowledge. A bar ready exactly at C counts. Before C
     every hole is pending; at or after C a hole is INVALID `interval_missing`, and final.
  2. **A contract constant.** `RECLAIM_COMPLETION_WAIT`, pinned in the hashed
     `ReclaimConfiguration`; the record becomes `run-record-v3`.
  3. **The #6 guard is frozen too.**
  4. **Test seams:** the public ones.

  Defaults taken without a question, and recorded in the plan and the ADR:
  - UNKNOWN stays open;
  - `canonical-output-v1` gains no field;
  - 0006 validates the rows already stored.
- **Measured before writing code** (`.venv/bin/python -B`, CPython 3.14.7; shell `sha256sum`):
  - `min()` and `+ timedelta(seconds=60)` on aware UTC datetimes give `20:01:00+00:00`. An
    instant with a −04:00 offset equals it and hashes alike, and `functools.cache` called it
    once for both.
  - The latest `ready_at` of the 2026-08-28 minute files is `2026-08-28T20:01:00Z` for SYN-A1
    and SYN-A2, and the 2025-11-28 files end at `18:01:00Z`. The open snapshot (19:59:30Z) is
    not closed. So the fixture's data is complete exactly at C, and freezing at C changes no
    fixture outcome.
  - The configuration document: the old bytes rebuilt by hand gave 377 bytes and `942c178a…7e6c`
    (control). The new bytes, with `"completion_wait_seconds":60` first in the `reclaim` block,
    give 406 bytes and `b8f4452e82b6f1e3fa7c678087b6e1cb35487bde8a1e821ff6637b1245eec156`.
  - `record._int` refuses a bool and anything that is not an `int`.
  - `sha256sum migrations/0006_stage6_completeness.sql` gives `d03fb1b50108eee26e1944752c753272db473f79de3759af0303e08babb933de`.
  - `apply_migrations` wraps a failing file as `MigrationApplyError("migration <label> failed and
    was rolled back: <primary message>")`, and the file is rolled back with its version record.
- **Built.**
  - **`src/swing/calculation/reclaim.py`:**
    - `RECLAIM_COMPLETION_WAIT = timedelta(seconds=60)`.
    - `_evaluate_row` computes `complete_at = session.close_at + RECLAIM_COMPLETION_WAIT` and
      `known_at = min(cutoff, complete_at)`. `known_at` feeds the minute selection, the interval
      bars, the #6 guard's minutes and `_split_reason`.
    - `_walk` takes `complete = cutoff >= complete_at` in place of the #12 test
      `bars[-1] is not None`.
    - `evaluate_reclaim` selects through a cached function keyed by the information cutoff.
    - The module docstring states the new rule.
  - **`src/swing/infrastructure/finality.py`:** INVALID `interval_missing` is final.
  - **`migrations/0006_stage6_completeness.sql`:** replaces `reclaim_evaluation_finality`; 0005
    is untouched.
  - **`src/swing/replay/record.py`:**
    - `ReclaimConfiguration.completion_wait`, defaulting to the constant and written as
      `completion_wait_seconds`;
    - `make_run_record` refuses any other wait;
    - the loader reads the field through `_int`;
    - `RUN_RECORD_VERSION = "run-record-v3"`.
  - **`src/swing/reporting/templates.py`:** the `interval_missing` sentence.
  - Docstrings naming v2: `replay/__init__.py`, `reporting/artifacts.py`.
- **Changed expected values** (test-only hunks, apart from the new tests and the code, each with
  its rationale):
  - `test_reclaim.py`:
    - `test_a_hole_is_pending_while_the_last_interval_is_unavailable`: the cutoff moves from
      16:05Z to 16:00:30Z, before the hand instant 16:01Z; the values are unchanged.
    - The delayed-minute test gains `later_reclaims`; at 20:35Z the minute ready at 20:30Z now
      leaves the evaluation equal to 20:05Z's, INVALID `interval_missing` (decision 1).
    - `test_minutes_outside_the_listed_session_cannot_trigger[row-1h-early]`: INVALID FAIL
      `interval_missing`, missing 12:30 and 13:00, 3 available (decision 3; hand counts at the
      listed instant 15:01Z).
    - The #12 test name `test_every_hole_is_a_gap_once_the_last_interval_is_available` becomes
      `…_once_the_session_is_complete` (review).
  - `test_results_persistence.py`: `interval_missing` moves from `OPEN` to `FINAL` and joins
    `FINAL_INVALID`. `FINAL_INVALID` was found by the first database run, not in the plan.
  - `test_replay.py`: `CONFIGURATION_HASH` and `CONFIGURATION_BYTES` (406 bytes). The
    `run-record-v2` strings become v3 in `test_replay.py`, `test_cli_demo.py` and
    `test_preview.py`, and in the `test_artifacts.py` and `test_preview.py` docstrings.
- **New tests** (hand values; red observed before green unless noted):
  - `test_reclaim.py`, 8 cases:
    - a last interval absent at 16:01Z and 16:30Z (equal evaluations);
    - every bar but the last, pending at 16:00:59Z and a gap at 16:01Z;
    - a middle hole with the last bar ready at 16:00Z, pending at 16:00:30Z;
    - a split known at 16:30Z (RECLAIMED at 16:05Z and 17:00Z) and one known at exactly 16:01Z
      (`split_pending`; a boundary control, green before the code too);
    - the 14:03 minute ready at 20:01:00Z (RECLAIMED, key `1aa36508…`; a boundary control,
      green before the code too) and at 20:01:00.000001Z (INVALID at 20:05Z and 20:35Z);
    - a SYN-A1 print starting at 20:00Z, ready at 20:30Z, which leaves 20:35Z equal to 20:05Z.
  - `test_replay.py`:
    - the record refuses a 90 s wait, and the loader refuses `True`, `"60"`, `60.0` and `None`;
    - a `run-record-v2` document is refused by name.
  - `test_migrations.py` and `test_cli.py`: the 0006 pin and the last applied line, in the
    migration's own change, as 0003 and 0005 did.
  - After the review:
    - `test_reporting.py` pins the `interval_missing` sentence (red: `'…a gap, final.' == '…:
      a data gap.'`).
    - `test_results_persistence.py`: `test_0006_refuses_a_stored_open_interval_missing_row`
      closes a gap. It passed on its first run. Run against a scratch copy of `migrations/`
      whose 0006 ends `) NOT VALID;`, it fails (`DID NOT RAISE`), and it passes on an identical
      copy.
  - **Count:** 805 → 817.
- **Mutants** (in memory; a pytest plugin under the scratchpad replaces one string in one
  module before collection):
  - The no-op control survived: `50 passed`. The 50-test selection was not recorded; the review
    re-ran every mutant over `test_reclaim`, `test_replay`, `test_results_persistence`,
    `test_preview` and `test_artifacts` (control `161 passed, 24 skipped`), and all were killed.
  - All 11 others were killed, with failures per mutant:
    - reclaim: wait 600 s (8), wait 59 s (15), no freeze (5), `>` for `>=` at the instant (3),
      the guard at the real cutoff (2), the split at the real cutoff (1), the #12 gap rule (3);
    - finality open (1);
    - record: no wait refusal (1), `run-record-v2` (3), no wait in the document (4).
- **Review** (`mattpocock-skills:code-review`, two read-only subagents over `git diff HEAD` and
  the untracked 0006 file).

  | Finding | Axis | Action |
  |---|---|---|
  | worklog missing | both | this entry and its index row |
  | changed expected values mixed with code | standards | each is a test-only hunk; the commit split below keeps them apart, and no commit was made |
  | `finality.py` said 0005 holds the CHECK | both | now 0006, which replaced it |
  | report sentence repeats finality, which reaches reporting as data | standards | sentence drops "final"; pinned in `test_reporting.py` |
  | report sentence not pinned | spec | same pin |
  | 0006's refusal of an open row untested | spec | `postgres` test added |
  | #12 test name | standards | renamed |
  | a pre-instant final outcome can still change when bars are ready in under 60 s | spec | stated in the ADR's Finality bullet |
  | conditional assertions in two parametrized tests | standards | kept: each branch is pinned to hand values |
  | `@cache` selector | standards | kept: the ADR records it; #12's one selection per run |
  | `completion_wait` has a default, and whole seconds only | standards | kept: `make_run_record` refuses any other value, so only 60 s reaches a record |

- **Planned commit split** (on the owner's ask). The literals come first, each red before its
  code, except commit 2's moved cutoff and rename, which stay green (their values are
  unchanged):
  1. `test_replay.py`/`test_cli_demo.py`/`test_preview.py`/`test_artifacts.py`: the
     configuration literal and `run-record-v3` (decision 2).
  2. `test_reclaim.py`: the three changed expectations and the rename (decisions 1 and 3).
  3. `test_results_persistence.py`: `FINAL`, `OPEN`, `FINAL_INVALID`.
  4. The engine rule with its new `test_reclaim.py` cases.
  5. Finality, 0006, its pins and the refusal test.
  6. The record with its new `test_replay.py` cases.
  7. The report sentence with its pin.
  8. The documentation.
- **Records.**
  - The ADR gains "Stage-6 completeness instant (2026-09-15, issue #13)", with the replaced #4,
    #12, #5, #6 and #7 sentences listed.
  - `README.md` ("Where it stands"), `docs/development.md` (`run.json`, replay, preview),
    `migrations/README.md` (0006, v3), `tests/reference/README.md` (#13) and
    `fixtures/demo/README.md` (C is 20:01:00Z).
  - This entry and its index row.

## Verification (with exit codes)

`uv` is not on this host's `PATH`. Every `make` ran as
`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`, and direct uv commands used
`UV_CACHE_DIR=<repo>/.cache/uv`. Pytest ran without `PYTEST_ADDOPTS`, under `ulimit -u 4096` and
`timeout`. Database output was read through `grep -iv password` after `docker compose ps`.

| Command | Exit | Result |
|---|---|---|
| `gh issue view 13 --repo onurqnel/swing-trade`, then with `--comments` | 0, 0 | body and both owner comments (the first compound call listed no `.planning`) |
| probes above (`.venv/bin/python -B`, `sha256sum`) | 0 each | as measured above |
| `docker compose -f compose.yaml -f compose.local.yaml ps` | 0 | `db` not running |
| red run: pytest on `test_reclaim`, `test_replay`, `test_results_persistence`, `test_artifacts`, `test_preview`, `test_cli_demo` | 1 | `15 failed, 153 passed, 42 skipped`: the changed and new cases (`test_preview` through the v2 demo record), except four that the #12 rule passes too: the moved-cutoff hole test, the renamed gap test and the two boundary controls (found by the review) |
| pytest `tests/reference` without `POSTGRES_*`, after the code | 0 | `714 passed, 101 skipped` |
| `.venv/bin/ruff check`, `ruff format --check`, `mypy` | 1, 1, 0 | one `E501` in the new split test, reformatted with `ruff format` (0); mypy `Success: no issues found in 84 source files` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d db` | 0 | healthy after 8 s |
| `SWING_REQUIRE_DATABASE=1 make test` (first) | 2 | `1 failed, 814 passed`: `FINAL_INVALID` still held `interval_missing` open, refused by the 0006 CHECK |
| `make check` (first) | 0 | Ruff `All checks passed!`, `153 files already formatted`, mypy `Success`, `Validated … 4 JSON schema(s), and 4 payload(s)` |
| `SWING_REQUIRE_DATABASE=1 make test` (second) | 0 | `815 passed in 116.86s` |
| mutant runner (12 runs) | 0 for the no-op, 1 for each of the 11 | as listed above |
| `code-review` standards and spec subagents | completed | findings in the table above |
| red: `test_reporting.py -k interval_missing_sentence` | 1 | `'A 30-minute ...a gap, final.' == 'A 30-minute ...: a data gap.'` |
| after the review: `SWING_REQUIRE_DATABASE=1 make test` | 0 | `817 passed in 110.26s`, none skipped |
| after the review: `make check` | 0 | Ruff `All checks passed!`, `153 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, Prettier |
| after the review: `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| after the review: `git diff --check` | 0 | no whitespace error in the tracked changes |
| `ponytail:` count over `git diff HEAD` and 0006; trailing-space grep over 0006 | 0, 1 | no marker added; no trailing space |
| `docker compose -f compose.yaml -f compose.local.yaml stop db` | 0 | `db Exited (0)`, the state it was found in |
| owner's ask after the report ("do all doables"): `docker compose … up -d db` | 0 | healthy after 8 s |
| read-only `psql` in the Compose `db` (`PGOPTIONS=-c default_transaction_read_only=on`, credentials from the container's environment) | 0 | applied: `1 core, 2 ingestion_text, 3 constraint_shapes, 4 closed_bar_readiness, 5 run_results`; `reclaim_evaluation` holds 2 rows, 0 `interval_missing`, 0 open `interval_missing`; `default_transaction_read_only` `on` |
| `make web-build` | 0 | `✓ built in 262ms` |
| `make web-test` | 2 | Playwright `Error: No tests found`: `web/playwright.config.ts` has `testDir: "./tests"` and no `web/tests` exists; nothing under `web/` changed since `f7d85f9` |
| `make compose-check` | 0 | the configuration validates |
| `test_0006_refuses_a_stored_open_interval_missing_row` through `make test` (`PYTEST_ADDOPTS` with a plugin setting the module's `MIGRATIONS_DIR` to a scratch copy), identical copy, then a copy whose 0006 ends `) NOT VALID;` | 0, 2 | `1 passed, 35 deselected`; `DID NOT RAISE <class '…MigrationApplyError'>`, `1 failed`: the test catches a 0006 that skips the stored rows |
| `docker compose -f compose.yaml -f compose.local.yaml stop db` (again) | 0 | `db Exited (0)`, the state it was found in |

## Not done

- **No commit, push or issue edit.** Per the root rules they wait for the owner's ask. The owner's
  correctness `/code-review` of a numeric issue runs before any commit. The planned split is
  above; `test_reclaim.py`, `test_replay.py` and `test_results_persistence.py` each hold hunks
  of two commits and must be staged by hunk.
- **Stored `run-record-v2` runs no longer replay.** This follows decision 2; they are refused by
  name, and `make demo` rewrites the demo set.
- **0006 is not applied to the owner's Compose database.** That waits for the owner's review,
  as 0005 did. The read-only query shows it will apply there: 0001–0005 are applied, and the 2
  stored stage-6 rows hold no `interval_missing`. `make demo` then rewrites the demo set as
  `run-record-v3`.
- **The 60 s wait is still unmeasured** (design 03); measuring it on live data has no owning
  issue.
- **Pre-instant outcomes.** When every bar is ready in under 60 s, a RECLAIMED or EXPIRED row
  before the instant is final although data learned before the instant can change it. This
  follows the #5 table; the ADR's Finality bullet records it.
- **The weaker post-close guard.** Minutes after the close that become ready after the instant go
  unseen (decision 3, recorded in the ADR).
- **`make web-test` exits 2** with Playwright's `Error: No tests found`. `web/playwright.config.ts`
  points at `./tests`, which does not exist; the browser scenarios are #8 (M1-04). Nothing
  under `web/` changed since `f7d85f9`, so #13 does not cause it, and it is not fixed here.
  `make web-build` and `make compose-check` exit 0.
- **`ponytail:` markers:** none added.
