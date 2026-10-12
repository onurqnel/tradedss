# 2026-10-12: #36 follow-up C4: the #36 test helpers folded

## Work

- **Trigger.** Part C item C4 of the #36 review prompt (entry
  `2026-10-12-issue-36-leader-and-market-gates.md`), chosen by the owner in the Review 2 round
  with the reuse points its finders raised; tests only, no behaviour change.
- **The change.** `tests/reference/test_setup_definition.py`: `_with_market_section` delegates to
  `_with_definition_keys` (the general copy-set-rehash helper #36 added), whose docstring now
  cites `_with_leader_section`. `tests/reference/test_daily_funnel.py`: `market_setup` and
  `_switch_definition` build from one `_market_definition(*, gates)` helper (the market section
  literal spelled once; `_switch_definition` stays a plain function, imported by
  `test_results_persistence.py`); `_record` takes an unknown sector relative strength
  (`rs: str | None`), and the R test of issue #36 uses it in place of its nested builder.
  `tests/reference/test_results_persistence.py`: `_gated_run` derives its configuration from
  `_record`'s with `replace` (benchmark `NOPE`, no stage 6); its manifest stays hand-built, since
  `start_run_record` names v1 and the manifest hash is stored. Not taken: the `F, P, U` aliases of
  the S1 table spelled out, since its rows no longer fit the line limit (the prompt's condition);
  `_thresholds_of` and the two inline #35 sites left as they are.
- **Liveness.** The folded definitions hash as before: `_market_definition(gates=False)`
  `8405c028…`, `_switch_definition()` `3e96eebe…` (the review's builder probe measured both on the
  earlier helpers); `_record("K3", None, …)` carries `None`. Every test of the three files passes
  unchanged (`183 passed, 22 skipped` offline, the database ones with the suite below).
- **Records.** This entry and its row. The C2 commit `c0c249b` ran as CI 38299230514,
  `completed`, `success` (`994 passed, 102 skipped` on the runner); the C1 commit `d7e6e32` as
  CI 38298993925, `completed`, `success` (`992 passed, 102 skipped`). The Compose database,
  started for the review's database runs on the owner's yes, is stopped after this entry's
  database run (C8).

## Verification (with exit codes)

Machine-local overrides as in the #36 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000).

| Command | Exit | Result |
|---|---|---|
| `python -m pytest -q test_setup_definition.py test_daily_funnel.py test_results_persistence.py` (no database) | 0 | `183 passed, 22 skipped` |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines; `994 passed, 102 skipped in 36.66s`; `Resolved 34 packages`; no output |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1200`); `swing_test_%` counted | 0; 0 | `1096 passed in 122.16s (0:02:02)`; `0` |
| `swing_test_%` counted; `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0; 0 | `0`; `Container swing-trade-db-1 Stopped`; `Exited (0) Less than a second ago` |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines; no output; nothing printed |

## Not done

- **Commit, push and CI of this change**: made after this entry's last edit; the session report
  names its run.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **The `F, P, U` aliases** (above): kept.
