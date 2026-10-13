# 2026-10-13: #37 follow-up C2: a stored run whose rows carry a context block

## Work

- **Trigger.** Part C item C2 of the #37 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-13-issue-37-context-values.md`): the block lives in the stored canonical
  document and #37 added no migration, but no database test stored a row with a block; Review 2
  probed it once (`store37.py`).
- **The change.** In `tests/reference/test_results_persistence.py`, `_gated_run(dataset, run_id,
  setup=None)` takes an optional definition with the gates key (the switch definition by
  default, so test_0010 is unchanged), and one `postgres` case beside test_0010,
  `test_a_gated_run_whose_rows_carry_a_context_block_is_stored_whole`: X1's run under the switch
  definition plus the context section (`test_setup_definition`'s `GATED` and `CONTEXT` through
  `_with_definition_keys`, so the record's definition hash follows the definition) stores whole
  at the current migrations: 60 funnel evaluations, the rows reading back as test_0010's (SYN-A1
  and SYN-A2, a NULL sector relative strength beside 0.03012048 and 0.03571429), the stored
  document carrying the ten-entry block on both rows under design 07's names and re-hashing with
  the plain `json` module to the recorded result hash, and the run naming `canonical-output-v2`
  and the definition's hash. A clause in `tests/reference/README.md`. No `src/` change.
- **Red, then green, by a mutant** (`mutant37`'s import hook on `swing.infrastructure.results`,
  through `make … test` with `PYTEST_ADDOPTS` so `.env` stays inside make, the hook live in both
  runs): the stored document's `"context"` key renamed before the insert survived the
  persistence file before the case (`39 passed`) and fails it alone after (`1 failed, 39 passed`,
  `StoredRecordConflict: the stored result document of run run-context does not re-hash`).

## Verification (with exit codes)

Machine-local overrides as in the #37 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000). The Compose
database was up since the #37 review (C9); output of every database run passed through
`grep -iv password`.

| Command | Exit | Result |
|---|---|---|
| the storage mutant over `test_results_persistence.py` (`SWING_REQUIRE_DATABASE=1`, through make) before the case; `swing_test_%` counted | 0; 0 | `39 passed`, the hook live; `0` |
| the new case alone (`-k context_block`, through make); the storage mutant after it; `swing_test_%` counted | 0; 2; 0 | `1 passed, 39 deselected`; `1 failed, 39 passed` (pytest 1, make 2), the hook live; `0` |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines; `1023 passed, 103 skipped in 40.36s`; `Resolved 34 packages`; no output |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1200`); `swing_test_%` counted | 0; 0 | `1126 passed in 139.22s (0:02:19)`; `0` |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines; no output; nothing printed |

## Not done

- **Commit, push and CI of this change**: made after this entry's last edit; the C3 entry or the
  session report names its run. The C1 commit `607a419` ran as CI 38423994619, `completed`,
  `success` (`1023 passed, 102 skipped` on the runner).
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
