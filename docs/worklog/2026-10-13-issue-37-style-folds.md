# 2026-10-13: #37 follow-up C4: the review's style points and the test-helper folds

## Work

- **Trigger.** Part C item C4 of the #37 review prompt, chosen by the owner in the Review 2 round
  as offered there (entry `2026-10-13-issue-37-context-values.md`): unpack the largest return's
  pair and the up-volume share's triple, read the context section once in the builder, drop the
  context path's dead proxy and close branches, and fold the test helpers. No behaviour change.
- **`src/swing/calculation/funnel.py`.** The jump: one `if found is not None` unpacks
  `largest_return`'s `(offset, jump)` and sets the date and the jump day's RVOL, in place of four
  conditional expressions on `jump[0]`, `jump[1]` and `position`; the share: `_, _, share =
  outcome` in place of `outcome[2]`. A ranked row's proxy and its split-adjusted close on `d` are
  `_known(...)`: stage 2 needs the proxy (else UNKNOWN `sector_proxy_missing`) and its trend leg
  reads the close in both leader forms, so the `() if proxy is None` and `close is None` branches
  could not be reached (Review 2's probe and verifier).
- **`src/swing/calculation/setup.py`.** The builder reads `"context" in definition` once: the
  `ContextRule` and its canonical member are built where the windows are parsed, at the same
  point of the parse, and `check_context` stays after the gates key. The definition hash sorts
  its keys, so the member's insertion point changes no byte; every refusal keeps its order.
- **`tests/reference/test_daily_funnel.py`.** `_count_form`, `_market_definition` and
  `_leader_reclaim_definition` are built by `_shipped_with` from test_setup_definition's
  hand-read `COUNT_FORM`, `MARKET`, `GATED` and `CONTEXT` through `_with_definition_keys` (the
  window literals were the same eight numbers in two files); `_ema_bars` and `_context_bars`
  share one `_hand_bar`; `_gates_inputs` and `_context_inputs` share `_one_sector_inputs`.
  Every helper other tests import keeps its name and signature. 128 lines in, 196 out.
- **No behaviour moved.** The suite's `evaluate_daily` dump (`dump37a`: every snapshot walked,
  every canonical result document hashed, the variant sweeps) before and after the change:
  byte-identical files, 1,899 records (112 calls, 8 errors, 1,728 variants, 47 result documents,
  4 sweep markers), the test ids the same.

## Verification (with exit codes)

Machine-local overrides as in the #37 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000). The database
suite ran because `test_results_persistence.py` builds its runs with the folded helpers; output
passed through `grep -iv password`.

| Command | Exit | Result |
|---|---|---|
| the dump before the change (`python -m pytest -q -p dump37a -p no:cacheprovider tests` at `0e68a1e`); after it; `compare37.py`; `cmp` | 0; 0; 0; 0 | `1024 passed, 103 skipped` each; 1,899 common records, 0 differing, 0 on one side only; the two files identical |
| `ruff check .` after the folds; `make … check` | 1; 0 | `sha256_hex` unused in the funnel tests, removed; the four check lines |
| `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0 | `1024 passed, 103 skipped in 38.60s`; `Resolved 34 packages in 0.48ms`; no output |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1200`); `swing_test_%` counted | 0; 0 | `1127 passed in 135.27s (0:02:15)`; `0` |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines; no output; nothing printed |

## Not done

- **A new mutant sweep over the refactored lines**: not run; the tests and every snapshot they
  produce are byte-identical before and after, so each mutant the final sweep of Review 2 killed
  has an equal twin the same tests kill.
- **The review's other smells**, as the #37 entry lists them (the proxy's share sharing stage 4's
  steps, the `() if x is None else series(x, basis)` shape, `proxy_levels` and `proxy_dollar`
  together, the series built per row, `_context_text`): judgement calls left as they are.
- **Commit, push and CI of this change**: made after this entry's last edit; the next entry or
  the session report names its run. The C3 commit `0e68a1e` ran as CI 38425516222, `completed`,
  `success` (`1024 passed, 103 skipped` on the runner).
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
