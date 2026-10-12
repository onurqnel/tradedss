# 2026-10-12: #36 follow-up C1: the cut under the `gates` key through the engine

## Work

- **Trigger.** Part C item C1 of the #36 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-12-issue-36-leader-and-market-gates.md`): R pinned the cut at `rank_candidates`
  on values only, and through the engine the fixture has two survivors, so `beyond_limit` under
  the key had no engine pin.
- **The change.** One test in `tests/reference/test_daily_funnel.py`,
  `test_the_cut_under_the_gates_key_leaves_the_rest_beyond_the_limit_in_relative_return_order`:
  X1's inputs (`_missing_benchmark`) under the switch definition with `max_rows` 1 leave the
  watchlist [SYN-A1] at rank 1 and `beyond_limit == ("SYN-A2",)`, and with `max_rows` 0 an empty
  watchlist and both beyond, in the relative-return order SYN-A1 (0.02391239) then SYN-A2
  (0.00835147) that X1 pins; `candidate_snapshot_document`'s `beyond_limit` lists the same ids in
  the same order. A clause in `tests/reference/README.md`. No `src/` change; no expected value
  changed elsewhere.
- **Falsified once.** Under the review's ranking-sign mutant (`-r.relative_return` →
  `r.relative_return` in the key's sort, an in-memory import hook) the test fails at its
  `max_rows` 1 case (`1 failed`); unmutated, `test_daily_funnel.py` passes (`123 passed`).
- **Records.** This entry and its row. The #36 close-out commit `968bc45` ran as CI 38298501602,
  `completed`, `success` (`991 passed, 102 skipped` on the runner).

## Verification (with exit codes)

Machine-local overrides as in the #36 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000). No database
test changed, so the database run was not repeated (the #36 entry's Review 2 rows hold it).

| Command | Exit | Result |
|---|---|---|
| the new test under the ranking-sign mutant (`-p mutant_hook`); `python -m pytest -q test_daily_funnel.py` | 1; 0 | `1 failed` (`AssertionError: 1`); `123 passed` |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines; `992 passed, 102 skipped in 34.35s`; `Resolved 34 packages`; no output |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines; no output; nothing printed |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: not repeated; no database test changed (the #36 entry's
  Review 2 rows record 1093 passed on the same `src`).
- **Commit, push and CI of this change**: made after this entry's last edit; the C2 entry or the
  session report names its run.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
