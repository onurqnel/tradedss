# 2026-10-03: The boundaries comment after issue #26

## Work

- **Trigger.** Part C1 of the owner's review prompt for #26, chosen by the owner on 2026-10-03.
  It runs after part B's record commit `de61644` was pushed. There is no issue for it: the owner
  asked for this follow-up directly, and choosing it was the ask to commit and push.
- **The change.** Two comment lines in `tests/reference/test_daily_funnel_boundaries.py`
  (876-877), in `test_stage_5_reports_prior_and_corporate_action_unknowns_before_the_next_session`.
  They said: "Where `bars_missing` ranks among these is not pinned: issue #26 decides it (owner
  decision of 2026-10-01)." #26 decided it: a missing stage-5 feature stays the last stage-5
  unknown (owner decision 1 of 2026-10-02), and S6 of `test_daily_funnel.py` pins that on values.
  The lines now read: "A missing stage-5 feature (`bars_missing`) ranks after these unknowns: S6
  of `test_daily_funnel.py` pins that on values (issue #26, owner decision 1 of 2026-10-02)."
- **What the comment does not claim.** No `evaluate_daily` test pins that rank among this test's
  unknowns. A split check's own `bars_missing` comes before the next session (S5), so the comment
  speaks of the missing feature only.
- **Why it waited.** #26's acceptance criteria kept this file unedited, so #26's entry listed the
  stale comment under Not done.
- **Records.** No ADR section: a comment meets none of the three triggers. No expected value, no
  test and no code line changed: the comment-only grep below prints nothing.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`. Every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. `make` ran as `make -C /home/onur/git/swing-trade
UV=/home/onur/git/swing-trade/.tools/bootstrap/bin/uv …` under `ulimit -u` (the measured thread
count, 1,236, plus 500) and `timeout`.

| Command | Exit | Result |
|---|---|---|
| `git diff -U0 -- tests/reference/test_daily_funnel_boundaries.py \| grep -E '^[-+][^-+]' \| grep -vE '^[-+][[:space:]]*#'` | 1 | nothing printed: the two removed and the two added lines are comment lines |
| `uv run … ruff format --check tests/reference/test_daily_funnel_boundaries.py` | 0 | `1 file already formatted` |
| `make … LOAD_ENV=: test`, `timeout 600` | 0 | `863 passed, 103 skipped in 31.23s` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.49ms` |
| after this entry's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; a trailing-space grep over the three changed files; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 1; 1 | `All checks passed!`, `190 files already formatted` (ruff's count includes this entry), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); no match; `0` |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`:** not run. The change is two comment lines in a test
  file that uses no database, and the same test code passed with the database earlier today in
  #26's Review 2 (`966 passed`).
- **`make web-build`, `make web-test`, `make compose-check`:** not run. No web or Compose file
  changed; they ran earlier today in #26's Review 2.
- **A code review:** none on a two-line comment.
- **The other set assertions and the comment at `:874-875`** ("no design or ADR text fixes its
  order") stay as they are. The owner answered on 2026-10-03 that the recording order of
  `missing` becomes a contract; that decision, its ADR section and the rewording belong to an
  issue that is drafted and not filed.
- **Part C2's four issue drafts** are outside the repository and are filed only on the owner's
  ask.
- **The push and CI run of this entry's commit:** not recorded here, as in the entries before it.
- **`ponytail:` markers:** none added.
