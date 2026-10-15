# 2026-10-15: #41 follow-up C1: the gated run's report-v3 pinned from demo to verify

## Work

- **Trigger.** Part C item C1 of the #41 review prompt, chosen by the owner in the review's round
  (entry `2026-10-15-issue-41-report-v3.md`, Review 2): the review's item 2, the first real
  `report-v3`, as typed assertions in the existing #39 C1 test of `test_cli_demo.py`
  (`test_a_gated_run_with_market_ids_names_canonical_output_v2_from_demo_to_verify`, `postgres`,
  its own throwaway database), after #41's close-out (`be73a05`).
- **The pins** (hand values, never read from the report): `report_version` `report-v3`; the market
  section as one typed document (`GATED_MARKET_SECTION`: 75.90000000 strictly above 73.45000000,
  16.99000000 strictly below 17.00000000, the ceiling 17 quantised once, each leg's `missing`
  empty, the no-reason sentence, no reason); on both watchlisted rows and on every instrument the
  context label on stages 1, 3 and 4 with the reference label on each of their thresholds, nothing
  on the universe and leader gates, in stage 5 `pivot_distance` (where computed) and
  `max_pivot_distance` alone (`_assert_report_v3_labels`); `ranking.missing` empty and no block on
  both rows (the definition has no `context` section); the three stage counts labelled; both sector
  rows; SYN-A1's one event with #38's levels (`SYN_A1_LEVELS`: 99.50000000, 99.20000000,
  100.03088889 and the two labels); in the page the market heading before the outcome's and
  SYN-A1's line `pivot_distance = 0.00400000 ratio — …` ((100.00 − 99.60) / 100.00); the replay's
  `report.json` `report-v3` of kind `replay` with the same market section and levels under its
  observation label.
- **Red, then green.** The edited file copied into a `git worktree` of `8777def` (before #41) and
  the case run there through `make test` with the worktree's `src` and tests: `1 failed` on
  `assert 'report-v2' == 'report-v3'`. On the tree: `1 passed`. The first green run failed in the
  helper itself (an instrument that fails the universe carries that stage alone), which was
  rewritten to check the stages present; no expected value changed.
- **Docs.** The `test_cli_demo.py` passage of `tests/reference/README.md`. No `src/` change; no
  migration.

## Verification (with exit codes)

Machine-local overrides as in the #41 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the thread count measured inline plus 1,000); the
database output passed through `grep -iv password`; `swing_test_%` counted around each database run.

| Command | Exit | Result |
|---|---|---|
| the case on the `8777def` worktree (`PYTEST_ADDOPTS="--rootdir <worktree> -c <worktree>/pyproject.toml … -k <the case> <worktree>/tests/reference/test_cli_demo.py"`, `PYTHONPATH=<worktree>/src`, `SWING_REQUIRE_DATABASE=1 make … test`); `swing_test_%` | 2; 0 | `1 failed, 30 deselected in 2.82s` (`assert 'report-v2' == 'report-v3'`); 0 |
| `ruff format` and `ruff check` on the file; the case on the tree (`-k <the case>`, `SWING_REQUIRE_DATABASE=1 make … test`), twice; `swing_test_%` | 0; 0; 2 then 0; 0 | `1 file reformatted`, `All checks passed!`; `1 failed` (`KeyError: 'sector'`, the helper), then `1 passed, 30 deselected in 5.03s`; 0 |
| `make … check`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0 | `All checks passed!`, `241 files already formatted`, `Success: no issues found in 88 source files` and the web check; `Resolved 34 packages`; no output |
| `make … LOAD_ENV=: test`; `swing_test_%`; `SWING_REQUIRE_DATABASE=1 make … test`; `swing_test_%` | 0; 0; 0; 0 | `1103 passed, 112 skipped in 48.80s`; 0; `1215 passed in 174.03s (0:02:54)`; 0 |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Stopped`; `Exited (0) Less than a second ago` |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `242 files already formatted` (this entry the 242nd; the row first said 241 and was corrected after the commit), mypy and the web check; no output; nothing printed |

## Not done

- **This change's own commit, push and CI run**: made right after this entry; their ids are in
  the session's report and the project memory, as the earlier follow-ups' are.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **A `bars_missing` market leg end to end**: the test has no volatility-without-bars parameter,
  so the leg's "missing: volatility_close" is pinned by hand in `test_reporting.py` only.
