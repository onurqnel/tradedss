# 2026-09-14: Issue #6: review of the uncommitted tree, the recorded guard limits, three tests and documentation fixes

## Work

- **Trigger and rules.**
  - The owner asked, in plan mode, for a findings-only review of the uncommitted #6 tree
    (`git diff HEAD` on base `31174f1` plus `test_mvp_acceptance.py` and the #6 worklog entry).
    Afterwards the owner asked, in prose, for the follow-ups. This session took over the files
    because the #6 session was idle (owner's answer).
  - Read: issue #6 and its four comments (the 2026-09-14 comment holds); issue #13 and its
    comment; the ADR sections on #6, #12 and #5 finality, decimal-v1 and utc-v1; root,
    calculation and reporting CLAUDE.md.
  - The findings report is `~/.claude/plans/review-the-uncommitted-work-giggly-seahorse.md`,
    outside the repo; this entry is the record.
- **How the review ran.**
  - The built-in `code-review` skill at `high`, as a forked reviewer.
  - The session's own reading and in-memory probes (`.venv/bin/python -B`, pytest with
    `-p no:cacheprovider`; nothing written to the repo).
  - Two read-only workflows: `review-issue-6` (15 agents: skeptics tried to refute each finding,
    three hunters looked for more) and `verify-issue-6-fixes` (after the fixes).
- **Measured before writing code** (in memory):
  - With `reclaim.starts_between_sessions` stubbed to `False`, the new stage-6 tests gave
    `4 failed, 2 passed`: the four shifted-session cases need the guard; the control and holiday
    tests are characterisation, as the #6 entry says.
  - The demo's canonical result, recomputed with the fixture inputs and the demo dataset hash,
    is `aafd5feb…eaca5` with the guard and without it. The guard returned `False` for SYN-A1 and
    SYN-A2 at 20:05Z, 15:10Z and 13:00Z.
  - F1, a hand case with one minute starting 16:00Z and ready 16:10Z:

    | At 16:05Z (final) | At 16:15Z |
    |---|---|
    | RECLAIMED, 1 event | WAIT_ABOVE / UNKNOWN `session_unknown`, 0 events |
    | INVALID `base_broken` | `session_unknown` |
    | EXPIRED `session_ended` | `session_unknown` |

    Regular 2026-08-31 minutes did the same while the list ended on 2026-08-28; with 2026-08-31
    listed, the row stayed RECLAIMED.
  - Calibration: without the guard, a later correction of an in-session minute (the 14:59Z
    minute re-issued at 46.90, ready 16:10Z) turned RECLAIMED at 16:05Z into INVALID
    `base_broken` at 16:15Z.
  - What the after-close side buys: a regular day listed with a 15:00Z close against data to
    16:00Z was `session_unknown` with the guard, EXPIRED `session_ended` without it.
  - G1 (a workflow hunter, confirmed by a skeptic): the row listed 30 minutes late with its
    13:30–13:59Z minutes ready only at 18:00Z was RECLAIMED with one event at 15:35Z and
    16:35Z, and `session_unknown` at 18:05Z; with the minutes absent, RECLAIMED at 23:00Z. The
    same without the guard.
- **Findings and what was done:**

  | Finding | Severity | Action |
  |---|---|---|
  | F1: a later-ready minute outside the session reopens a final outcome | medium, latent | owner decision: rule kept, recorded in the ADR limits and #6 Not done; feeds #13 |
  | G1: a late-listed row with delayed or absent pre-open minutes can still trigger | low | recorded in the ADR limits and #6 Not done; decision 1's heading narrowed to what the ready bars show |
  | T2: nothing pinned the guard's place before the corporate-action and split checks | low | `test_reclaim.py::test_the_session_guard_runs_before_the_corporate_action_and_split_checks` |
  | T3: no direct test of `starts_between_sessions`; the bounded after-close branch never ran | low | `test_sessions.py::test_a_start_between_the_session_and_its_listed_neighbours_is_flagged` |
  | F3: the traceability test accepted a wrong per-row citation | low | `test_every_report_row_traces_to_the_recorded_run` asserts each row's exact files |
  | D1–D8: documentation mismatches | low, nit | fixed (below) |
  | F2, F4, T5 | nit | not done (below) |

- **Tests** (tests/reference; they pin behaviour the #6 code already has, so red came from
  mutants, in memory or through a plugin, never from the code under test):
  - `test_sessions.py`: eight starts beside a session with listed neighbours, 2026-08-27, 28 and a
    hand 2026-08-31: `[False, True, True, False, False, True, True, False]`. The same session
    listed alone flags both sides; no start flags nothing. The bounds are written by hand from the
    rule: a one-minute bar of a session starts from the open to one minute before the close.
  - `test_reclaim.py`: `_split` takes the instrument, `_hand` takes `corporate_actions` (defaults
    keep every earlier test identical). Two cases on the row 30 minutes late: without a source,
    and with a 2-for-1 split of `HAND` effective 2026-08-28, known 12:00Z. The listed-session
    control gives `corporate_actions_unknown` and INVALID `split_pending`; the shifted row gives
    `session_unknown`, `missing=("session",)`, 5/4 intervals, no event.
  - `test_mvp_acceptance.py`: `_bar_files` writes the fixture README's file list per instrument
    (three daily files, the three next-session files, the minute files of SYN-A1 and SYN-A2 with
    SYN-A2's open snapshot). Every candidate, instrument, sector (by proxy) and stage-6 row cites
    exactly those `(ref, manifest hash)` pairs.
  - Mutants: the guard moved after the split checks, and each of the four comparisons in
    `starts_between_sessions` flipped (`<` to `<=`, `>=` to `>`), each turned the new non-database
    tests red; `swing.runs._raw_inputs` shifted by one instrument (a scratch plugin) failed the
    traceability test.
  - Test count: 736 → 739.
- **Documentation:**
  - ADR, #6 section: the sixth owner choice in the intro; decision 1's heading reads "A wrong
    session or zone that the ready bars show cannot trigger"; its limits are a list with G1 and
    F1; the status links this entry. No new section: the choice is recorded in the same-day,
    uncommitted #6 section it qualifies.
  - `fixtures/demo/README.md`: a dated correction after the Traps section, in the style of the
    2026-09-11 one (the #2 sentence stays): neither flip changes the candidate list the way it
    says.
  - `docs/development.md`: the no-dev sync is for a separate clone; in the working checkout it
    removes the dev tools until the next `make install` or plain `uv run`.
  - `tests/reference/README.md`: the #6 bullets name the new tests, the three shifted rows and the
    exact per-row files.
  - #6 worklog entry: the data-quality table (the unended-interval test under "Open bar", not
    "Delayed data"; a row for the valid sequence's one event; the new tests under "Wrong session");
    "Not run" moved into Not done; G1 and F1 under Not done; the walkthrough tree's `src/` files
    only were byte-equal to the final tree; a line starting with `#13` rewrapped (MD018).
  - `docs/worklog.md`: this entry's row.
- **The database.** The Compose `db` had exited cleanly 49 minutes before the fix runs (the
  first run was refused). The owner chose to start it for the runs and stop it afterwards:
  `docker compose -f compose.yaml -f compose.local.yaml up -d db` (the ignored override pins
  `runtime: runc`), and `docker compose … stop db` at the end.

## Verification (with exit codes)

`uv` is not on this host's `PATH`: every `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`,
and the direct lock check with `UV_CACHE_DIR=<repo>/.cache/uv`. Database runs ran under
`ulimit -u 4096` and `timeout`, piped through `grep -iv password`, after `docker compose ps`.

| Command | Exit | Result |
|---|---|---|
| `gh issue view 6 --repo onurqnel/swing-trade`, then with `--comments`; the same for #13 | 0, 0, 0, 0 | bodies and comments |
| review: new stage-6 tests with the guard stubbed (in memory, `-k`) | 1 | `4 failed, 2 passed` |
| review: `pytest --collect-only -q tests/reference` | 0 | `736 tests collected` |
| review: `pytest` over `test_reclaim.py`, `test_daily_funnel.py`, `test_reporting.py`, `test_sessions.py` | 0 | `95 passed` |
| review: `docker compose ps` | 0 | `swing-trade-db-1` healthy |
| review: `make check` | 0 | Ruff, mypy `Success: no issues found in 81 source files`, configuration check, Prettier |
| review: `SWING_REQUIRE_DATABASE=1 make test` | 0 | `736 passed in 111.10s`, none skipped |
| review: `test_mvp_acceptance.py` in reversed order (scratch plugin via `PYTHONPATH`, `PYTEST_ADDOPTS`) | 0 | `4 passed` |
| fixes: the new tests unmutated, then five mutants (in memory, one process each) | 0; 1 each | green; red under every mutant |
| fixes: `pytest` over the four non-database modules above | 0 | `98 passed` |
| fixes: `ruff format --check` / `ruff check` over the three test files | 0, 0 | `3 files already formatted`; `All checks passed!` |
| fixes: `PYTEST_ADDOPTS="-q tests/reference/test_mvp_acceptance.py" SWING_REQUIRE_DATABASE=1 make test`, first attempt | 2 | connection refused on 55432: the `db` container had exited; not a result |
| `docker compose ps -a` | 0 | `Exited (0) 49 minutes ago` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d db`, then a health wait | 0 | `Up (healthy)` |
| fixes: the same `test_mvp_acceptance.py` run | 0 | `4 passed in 16.59s` |
| fixes: the same with `-p mutant_raw_inputs` | 2 | `1 failed, 3 passed`: the traceability test, as intended |
| fixes: `SWING_REQUIRE_DATABASE=1 make test` | 0 | `739 passed in 198.31s`, none skipped |
| fixes: `make check` | 0 | Ruff `All checks passed!`, `147 files already formatted`, mypy `Success: no issues found in 81 source files`, the configuration check, Prettier |
| fixes: `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| fixes: `git diff --check` | 0 | no whitespace error in the tracked changes |
| fixes: `grep -nE ' +$'` over the untracked files | 1 | none |
| fixes: lines starting with `#<digit>` in added text and the untracked entry | 0 | one, the #6 entry's `#13 changes finality`, rewrapped |
| fixes: `verify-issue-6-fixes` workflow (8 read-only agents) | completed, 0 agent errors | nits only. Acted on: the #6 entry names and links this later review; the fixture README correction reworded; the test docstring lists the README's file list. Refuted by skeptics: a caveat on the AC4 row, extra rows in the data-quality table |
| fixes: the `test_mvp_acceptance.py` run again, after the docstring edit | 0 | `4 passed in 16.99s` |
| fixes: `make check`, after the last edits | 0 | Ruff `All checks passed!`, `148 files already formatted`, mypy `Success: no issues found in 81 source files`, the configuration check, Prettier |
| `docker compose -f compose.yaml -f compose.local.yaml stop db` | 0 | `Exited (0)`, the state the owner left it in |
| `git commit` three times, on the owner's ask | 0 | a `&& \` after two heredoc markers made zsh swallow their subject lines; the three unpushed commits were redone with `git reset --mixed 31174f1` and `-F` message files, the tree `fd25eb39…` identical before and after: `eeb8b5c`, `c470d3f`, `96d008b` |
| `eeb8b5c` and `c470d3f` each in a scratch worktree (`PYTHONPATH` on its `src`): Ruff, format, mypy, the tests that need no database | 0 | `639 passed, 95 skipped`; `640 passed, 99 skipped`; mypy 80 and 81 source files |
| `git push origin main` | 0 | `31174f1..96d008b  main -> main` |
| `gh run watch 34906088295 --exit-status` | 0 | `success`; log: `All checks passed!`, `148 files already formatted`, mypy `Success: no issues found in 81 source files`, `640 passed, 99 skipped` (the `postgres` tests; no database service in CI) |
| `gh issue comment 6` then `gh issue close 6 --reason completed` | 0, 0 | summary comment `issuecomment-5671896800`; state `CLOSED`, reason `COMPLETED`, 2026-09-14T22:52:47Z; the work-order row M1-01 now reads `closed` |

## Not done

- **F1 in code.** The owner kept the guard's rule; bounding the after-close side is not done.
  The reopening is recorded as a limit and feeds #13's decision on a minute arriving after the
  completeness instant.
- **F2**, the "hash differs" assertions in `test_daily_funnel.py` and `test_mvp_acceptance.py`:
  true for any later cutoff, because the cutoff is in the canonical document. Kept: the value
  assertions beside them carry the proof, and the pre-existing correction test has the same
  line.
- **F4**, the `session_unknown` report sentence in `templates.py`: it says the bars "fall outside
  that session", while the guard flags only starts between the session and its listed
  neighbours. Not changed: no `src/` change was taken in the follow-up, and the sentence is never
  false when shown.
- **T5**, the later-cutoff CLI test does not assert SYN-A1/A2 setup UNKNOWN
  `next_session_unknown`; the engine test in `test_daily_funnel.py` does.
- **A comment on #13** naming the reopening: a GitHub write, which waits for the owner's ask.
- **`make web-build`, `make web-test`, `make compose-check`**: not run. Nothing under `web/`,
  `src/swing/api/` or a Compose file changed; the database started from the existing files.
- **The demo timing** was not measured again; no `src/` file changed.
