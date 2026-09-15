# 2026-09-15: Issue #13: review of the uncommitted tree and the owner's fixes

## Work

- **Trigger.** The owner's correctness review of the uncommitted #13 tree (`git diff HEAD` on
  `main` at `fd5a907`, plus the untracked 0006 and the #13 worklog entry), before any commit.
- **Review** (read-only, in plan mode).
  - A workflow ran five reviewers, each followed by an adversarial verifier (`wf_8b02fdd3-69d`,
    10 agents, 0 errors). The dimensions were engine edges, callers and reporting, persistence,
    the record and configuration, and evidence and records.
  - Every finding was reproduced by its finder with a stdin probe or an in-memory mutant, and
    re-run by its verifier. The top one was re-run by the lead.
  - The report is `~/.claude/plans/review-the-uncommitted-work-staged-codd.md`, outside the
    repo; this entry is the record.
  - Findings:
    1. *medium:* `completion_wait_seconds` of at least 86 400 000 000 000 escapes the record
       loader as `OverflowError`, so `swing verify`, `swing replay` and the preview crash
       instead of refusing.
    2. *low:* no test separates the #6 guard at C from the guard at the close.
    3. *low:* no test refuses a `run-record-v3` document without the wait.
    4. *low, unreachable in production:* a hand-built snapshot whose row expires by its
       `as_of` makes `known_at` precede the daily cutoff and hides `split_unresolved`.
    5. *low:* README, `tests/reference/README.md` and the #13 worklog entry misstate the code or
       the red evidence.
    6. *info:* the 0006 refusal test's regex also matches a failing DROP or ADD; the
       `preview.py` docstring is stale.
  - Pre-existing and not proposed: the status-blind finality CHECK and the unhashed extra
    record keys.
  - Holds: the engine edges at C − 1 µs, C and C + 1 µs; no caller bypass; finality and 0006
    agree on every engine triple; the configuration bytes and hash; the pinned literals; every
    hand derivation.
- **Owner decision (2026-09-15):** make all six fixes (F1–F6).
- **Measured before writing code** (`.venv/bin/python -B`, CPython 3.14.7):
  - `issubclass(OverflowError, ValueError)` is `False`; the MRO is `OverflowError`,
    `ArithmeticError`, `Exception`.
  - `timedelta.max.days` is `999999999`.
  - `timedelta(seconds=86_399_999_999_999)` is 999 999 999 days.
  - `86_400_000_000_000` raises `OverflowError: days=1000000000; must have magnitude <=
    999999999`, and `10**20` raises `Python int too large to convert to C int`.
  - `dataclasses.replace(_hand_snapshot(HAND_EXPIRY), as_of=HAND_EXPIRY)` gives a snapshot
    whose `as_of` equals its row's expiry, 16:00Z.
- **Built** (tests first):
  - **F1:** `record.run_record_from_document` converts `OverflowError` to `RecordError` too.
    Test: `test_replay.py::test_an_out_of_range_completion_wait_is_refused_not_raised`
    (86 400 000 000 000 s is 10⁹ days, one past the maximum; 10**20).
  - **F2:** `test_reclaim.py::test_an_after_close_minute_ready_at_the_instant_is_seen_by_the_session_guard`.
    A HAND minute starting at the 16:00Z close and ready at exactly 16:01Z gives WAIT_ABOVE
    UNKNOWN `session_unknown` at 16:01Z and 16:30Z, with 5 of 5 intervals available (the
    15:30 bar is ready at 16:01Z). Without the minute the row is RECLAIMED. `_hand` gains
    `extra_bars`.
  - **F3:** `test_replay.py::test_a_run_record_v3_document_without_the_completion_wait_is_refused`.
  - **F4:** `evaluate_reclaim` raises `ContractError` for a row whose setup expires at or before
    the snapshot's `as_of`, the funnel's own invariant (`_freeze`).
    Test: `test_reclaim.py::test_a_row_that_expires_by_the_snapshot_cutoff_is_refused`. A
    snapshot `as_of` of 16:00Z or 17:00Z is refused; 15:59:59.999999Z gives RECLAIMED.
    One sentence was added to the ADR's "Data after the instant" bullet.
  - **F5:** wording.
    - `README.md`: every outcome but UNKNOWN is final from the instant on.
    - `tests/reference/README.md`: the #12 clause, the #13 bullet's two cutoffs, and the
      follow-up paragraph.
    - The `preview.py` docstring.
    - The #13 worklog entry, corrected in place: the two boundary controls, the mutant
      selection, commit 2 staying green, and the red run's four green cases.
  - **F6:** `test_results_persistence.py::test_0006_refuses_a_stored_open_interval_missing_row`
    also matches `violated by some row`, PostgreSQL's row-validation text.
  - `ruff format` reflowed `test_reclaim.py`.
- **Commit split.** These hunks join the #13 entry's planned commits:
  - F2, F4 and `extra_bars` go with commit 4 (the engine);
  - F6 goes with commit 5 (0006);
  - F1 and F3 go with commit 6 (the record);
  - F5 goes with commit 8 (the documentation), with this entry.

## Verification (with exit codes)

Every `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`, and direct uv commands
used `UV_CACHE_DIR=<repo>/.cache/uv`. Pytest ran from `.venv/bin/python -B -m pytest -p
no:cacheprovider` with `--basetemp` in the session scratchpad, under `ulimit -u 4096` and
`timeout`, without `POSTGRES_*`.

| Command | Exit | Result |
|---|---|---|
| `docker compose -f compose.yaml -f compose.local.yaml ps` (review start) | 0 | `db` not running |
| review workflow `wf_8b02fdd3-69d` | completed | 10 agents, 0 errors; findings above |
| lead's overflow probe (the demo `run.json` as v3, in memory) | 0 | `86399999999999 -> RecordError`, `86400000000000 -> ESCAPED OverflowError`, `10**20 -> ESCAPED OverflowError` |
| measurement probe above | 0 | as measured above |
| red: pytest, the four new tests | 1 | `2 failed, 2 passed`: `record.py:386: OverflowError`, `DID NOT RAISE ContractError`; F2 and F3 green (they close gaps) |
| guard-at-close mutant (`reclaim.py`, the guard's minutes at `min(cutoff, close_at)`): control, mutant | 0, 1 | `51 passed`; `1 failed, 50 passed`, only the F2 test |
| default-60 mutant (`record.py`, `reclaim_block.get("completion_wait_seconds", 60)`): control, mutant | 0, 1 | `49 passed`; `1 failed, 48 passed`, only the F3 test |
| green: pytest, the four new tests | 0 | `4 passed` |
| `.venv/bin/ruff format` on the six changed Python files | 0 | `1 file reformatted, 5 files left unchanged` |
| pytest `tests/reference` | 0 | `719 passed, 102 skipped` (715 + 4) |
| `make check` | 0 | Ruff `All checks passed!`, `154 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated … 4 JSON schema(s), and 4 payload(s)`, Prettier |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace error in the tracked changes |
| trailing-space grep over 0006 and the #13 entry | 1 | none |
| after the documents and the index row: `make check` | 0 | Ruff `All checks passed!`, `155 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated … 4 JSON schema(s), and 4 payload(s)`, Prettier |
| after the documents and the index row: `git diff --check`; trailing-space grep over 0006 and both #13 entries | 0, 1 | no whitespace error; none |
| `docker compose … up -d --wait db` (first try) | not run | refused by the auto-mode permission classifier ("Modify Shared Resources") |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait db` (owner allowed) | 0 | `Healthy`, `postgres:17-bookworm` |
| F6 through `make test`, with `PYTEST_ADDOPTS` selecting the test and a scratch plugin setting `MIGRATIONS_DIR`: real 0006, misnamed DROP, `NOT VALID` | 0, 2, 2 | `1 passed`; `Regex pattern did not match`, input `… constraint "reclaim_evaluation_finality_x" … does not exist`; `DID NOT RAISE <class '…MigrationApplyError'>` |
| in-memory `re.search` of both regexes on that DROP message | 0 | the old regex matches (`True`), the new one does not (`False`): only the new test catches it |
| `PYTEST_ADDOPTS="-p no:cacheprovider" SWING_REQUIRE_DATABASE=1 make test` | 0 | `821 passed in 113.26s`, none skipped |
| `docker compose -f compose.yaml -f compose.local.yaml stop db` | 0 | `Exited (0)`, the state it was found in |
| the eight commits of the planned split (owner's ask): split files staged by hunk with `git apply --cached` from a scratch script that picks hunks by header, then `git commit -F -` | 0 | `a0da79f` … `10c8b7b`; the clean status after the last commit shows the tip is the verified tree |
| `git push origin main` | 0 | `fd5a907..10c8b7b  main -> main` |
| first CI lookup (`gh run list --commit 10c8b7b0`, a mistyped prefix) | 1 | no run found, so the watch got a 404; re-run by the full SHA |
| `gh run watch 35016262602 --exit-status` | 0 | `success`; log: `All checks passed!`, `155 files already formatted`, mypy `Success: no issues found in 84 source files`, `719 passed, 102 skipped` (the `postgres` tests skip: CI has no database service) |
| `gh issue comment 13`, `gh issue close 13 --reason completed` | 0, 0 | summary `issuecomment-5687228833`; state `CLOSED`, reason `COMPLETED`, 2026-09-15T19:55:25Z; the work-order row M1-03 now reads `closed` |

## Not done

- **Database runs.** They were first held back: the permission classifier refused to start
  the Compose `db`. The owner then allowed it, and they ran afterwards (see the table).
- **`make web-build`, `make web-test`, `make compose-check`:** nothing under `web/` or Compose
  changed.
- **Not fixed** (pre-existing, not proposed):
  - the finality CHECK ignores `status`, so the schema admits 70 triples the engine never
    produces; a stricter CHECK needs a new migration;
  - unknown keys in the record's `configuration` and `reclaim` blocks load unhashed.
- **Commits, push and close:** done on the owner's ask; see the table.
- **Scratchpad note:** one reviewer wrote pytest output to a scratchpad file outside its
  `--basetemp`. No repository file was touched by the review.
- **`ponytail:` markers:** none added.
