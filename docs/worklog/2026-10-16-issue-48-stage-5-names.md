# 2026-10-16: Issue #48: stage 5's value names beside the setup rules; report-v3 checked offline

## Work

- **Trigger.** `/work-issue 48` in prose while #44 ran in the main checkout: worktree
  `swing-trade-issue-48`, branch `issue-48` from `2d29db2`, fast-forwarded onto `681a97d` after
  #44 landed (both `docs/worklog.md` rows kept, #44's first). Owner round: the shared label
  helper; value and threshold names only (setup-file keys stay literal); the database suite runs.
- **Measured before writing code.** HEAD `1181 passed, 113 skipped`. The issue's mutant (the funnel
  records the volatility close as `volatility_close_renamed`) fails 13 offline tests, not the golden
  master alone: 8 market cases of `test_daily_funnel.py`, 3 leader_reclaim fixture cases (the golden
  master among them), 2 leader_reclaim replays; no report test.
- **Built.** `calculation/setup.py` names beside each rule `PIVOT_DISTANCE`, `MAX_PIVOT_DISTANCE`;
  `MARKET_INDEX_CLOSE`, `MARKET_INDEX_EMA_PREFIX`, `VOLATILITY_CLOSE`, `MAX_VOLATILITY_CLOSE`,
  `MARKET_REASONS` (it imports the leaf `reasons`); `PROXY_SHARE_PREFIX`. The funnel's five names
  and both rules' `thresholds()` use them, `reporting/model.py` imports them; no string changed.
- **Tests.** `test_the_offline_report_v3_shows_the_readme_s_market_section_and_labels`: the module's
  one run (fixture `attached`) through `build_original_report`, no stored event view, finality from
  `stage6_finality` as `swing replay` derives it; report-v3, LR-1 then LR-3, the market section
  `== LEADER_RECLAIM_MARKET_SECTION`, `_assert_report_v3_labels` on every row (`test_cli_demo.py`).
- **Red first.** Green at once on HEAD's source (it pins current behaviour); under the mutant it
  fails on the volatility leg `"value": None` with `"missing": []`.
- **Reviews.** Agents (standards, issue): the shared helper now checks stage 5's label texts (a
  swap survived it), fixture `attached`, four comments, the tests README row. Built-in review at
  `high` on `681a97d`: no code defect; raw inputs, exact EMA names, pair asserts left as notes.

## Verification (with exit codes)

| Command (worktree; `UV=` the main checkout's uv and cache) | Exit | Result |
|---|---|---|
| mutants, offline suite under an import hook: the issue's on HEAD; on the final tree the same name, the constant renamed, the label swap (on the fixture file before the helper fix); on `681a97d` the six other constants renamed | 2; 2, 2, 2 (0); 2 ×6 | 13 failed; 14 (the 13 and the new test), 18 (and 4 report-v3 hand snapshots), 2 (the new test, one synthetic report case) (12 passed); 17, 18, 8, 22, 21, 5 failed, each by tests spelling the literal |
| `make check`; `make LOAD_ENV=: test` (on `681a97d`) | 0; 0 | `All checks passed!`, `135 files already formatted`, mypy 95 files; `1205 passed, 114 skipped` |
| `SWING_REQUIRE_DATABASE=1 make -C <main> UV=<script: uv in this worktree> test` (on `681a97d`) | 0 | `1319 passed`; Compose db started and stopped on the owner's yes, no `swing_test_*` left |
| `uv lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 1 | `Resolved 34 packages`; no output; no output |
| commits `320a2c1`, `63ba797` on `681a97d`; `git push origin issue-48:main`; CI run 38948921630 (`gh run watch --exit-status`); `gh issue comment` and `close 48 --reason completed`; the M2-22 row closed in design 06 (`wc -lm`) | 0, 0; 0; 0; 0, 0; — | pushed `681a97d..63ba797`; `success` (1205 passed, 114 skipped); comment 6222429136, CLOSED/COMPLETED; 234 lines, 12,913 characters |

## Not done

- **A shared finality helper** (the test's derivation is a third copy): outside #48, an issue draft.
- `make web-build`, `web-test`, `compose-check`: no web or Compose file. No `ponytail:` marker.
