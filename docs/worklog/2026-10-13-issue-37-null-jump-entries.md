# 2026-10-13: #37 follow-up C1: the null jump entries under a jump window of 100

## Work

- **Trigger.** Part C item C1 of the #37 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-13-issue-37-context-values.md`): no test had a null jump, so the three jump
  entries' null path, the date entry's unit `date` beside a null included, had no pin.
- **The recipe, corrected.** The prompt's recipe (U1 with L-1's total-return bar at `d − 80`
  dropped under a jump window of 100) loses L-1 at the universe gate: the history counts
  sessions with all three bases, 249 of the 250 (`universe_history_short`, Review 2's probe).
  L-1's line therefore starts one session earlier, 99.00 on every basis, so that 250 sessions
  still carry all three bases; its R60 and every other window end within the last 250 sessions.
- **The change.** One test in `tests/reference/test_daily_funnel.py`,
  `test_the_jump_its_date_and_its_relative_volume_are_null_together_on_a_gap`: under
  `replace(leader_reclaim.context, jump_window=100)`, `largest_jump_100`,
  `largest_jump_100_date` (`{"value": null, "unit": "date", "missing":
  ["largest_jump_100_date"]}`) and `largest_jump_100_relative_volume_50` are null, each naming
  itself; the other seven entries equal U1's block under design 07's windows and the ranks stay
  L-1, L-2. A clause in `tests/reference/README.md`. No `src/` change; no expected value changed
  elsewhere.
- **Red, then green, by mutants** (`sweep37`'s import hook over the three #37 test files, the
  hook live in every run): three that write a value where the jump is unknown, a zero for the
  jump (`Decimal(0) if jump is None`), `d`'s date for its date and RVOL50 at `d` for its RVOL,
  each survived before the test (`209 passed`) and failed it alone after (`1 failed, 209
  passed`).

## Verification (with exit codes)

Machine-local overrides as in the #37 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000). No database
test changed, so the database run was not repeated (the #37 entry's Review 2 rows hold it).

| Command | Exit | Result |
|---|---|---|
| `c1mutants.py` (three mutants) before the test; after it | 0; 0 | each `SURVIVED`, `209 passed`; each `KILLED`, `1 failed, 209 passed` by the new test |
| the new test alone (`-k null_together_on_a_gap`) | 0 | `1 passed, 140 deselected` |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines; `1023 passed, 102 skipped in 40.42s`; `Resolved 34 packages in 0.41ms`; no output |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines; no output; nothing printed |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: not repeated; no database test changed (the #37
  entry's Review 2 rows record 1124 passed on the same `src`).
- **Commit, push and CI of this change**: made after this entry's last edit; the C2 entry or the
  session report names its run.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
