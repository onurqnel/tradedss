# 2026-10-13: #38 follow-up C1: the fixture's reference levels end to end

## Work

- **Trigger.** Part C item C1 of the #38 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-13-issue-38-reference-levels.md`): no test ran the demo fixture under design
  07's setup through stage 6, so the levels beside a real fixture event had no pin; Review 2's
  part A item 2 probed it.
- **The expected values, by hand** (Review 2's derivation from `fixtures/demo/README.md` and the
  CSVs, a plain `csv` and `decimal` read with no `swing` import, at the daily cutoff 2026-08-27
  20:05Z and the stage-6 instant 2026-08-28 20:01Z): `d`'s split-adjusted bar on 2026-08-27 is
  (99.50, 100.00, 99.20, 99.60), so `d`'s low is 99.20; the 150 minutes from 13:30Z to 16:00Z
  have their lowest low 99.50 at 13:49Z (the first half hour's low, which the README places at
  its minute 20); every minute trades 2,000 shares, so the VWAP is the mean typical price: the
  minutes' H + L + C sum to 45,013.90, and 45,013.90 / 450 = 100.0308888… = 100.03088889
  (`Σ((H+L+C)·V)` = 90,027,800.00 over 3 × 300,000 shares, the exact quotient 450139/4500).
- **The change.** One test in `tests/reference/test_reclaim.py`,
  `test_the_fixture_under_design_07s_setup_carries_the_levels_beside_syn_a1s_event`: the
  fixture's daily inputs with #35's passing market bars (`_passing_market`, imported from
  test_daily_funnel) under `_leader_reclaim_definition()` watch SYN-A1, SYN-A2 and SYN-A4;
  stage 6 at the suggested cutoff walks SYN-A1's documented sequence to the one event at 16:00Z
  with 99.50000000, 99.20000000 and 100.03088889; SYN-A2 ends EXPIRED `session_ended` and SYN-A4
  INVALID `interval_missing`, and neither row's document names `reference_levels`. The daily
  inputs the `snapshot` fixture built inline are now `_daily_inputs()`, which both use; the
  fixture's snapshot is the same. A clause in `tests/reference/README.md`. No `src/` change and
  no other expected value.
- **Liveness, by mutants** (Review 2's 29 mutants over `test_reclaim.py`, each live): the new
  test fails under 14 of them (the low from the closes, a skipped first interval, the trigger
  alone, one interval past it, close weights, the low or the VWAP unquantized, the frozen low
  unquantized or taken from the boundary, the low as a maximum, Σ V from 1, the frozen low from
  the pivot or the boundary in the levels, the trigger interval left out); each of them already
  failed another test, so it adds no kill: it pins the fixture's own values.

## Verification (with exit codes)

Machine-local overrides as in the #38 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000: 1,238). No
database test changed, so the database run was not repeated (the #38 entry's Review 2 rows hold
it).

| Command | Exit | Result |
|---|---|---|
| `uv … run --frozen --offline python -m pytest -q -p no:cacheprovider tests/reference/test_reclaim.py` | 0 | `73 passed` |
| `.venv/bin/python <scratch>/harness/which_kill.py <the new test>` (the 29 mutants and the control) | 0 | the new test fails under 14, the control passes |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines and the web check; `1035 passed, 103 skipped in 41.97s`; `Resolved 34 packages in 0.45ms`; no output |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines and the web check; no output; nothing printed |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: not repeated; no database test changed (the #38
  entry's Review 2 rows record 1137 passed on the same `src`).
- **Commit, push and CI of this change**: made after this entry's last edit; the next entry or
  the session report names its run.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
