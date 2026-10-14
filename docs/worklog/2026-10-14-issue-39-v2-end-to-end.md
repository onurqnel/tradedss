# 2026-10-14: #39 follow-up C1: a gated run with market ids from demo to verify

## Work

- **Trigger.** Part C item C1 of the #39 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-14-issue-39-market-ids-and-v2-replay.md`): Review 2's item 2 ran the first
  `canonical-output-v2` run through the commands as a scratch probe, and this change pins it.
- **The case** (`test_cli_demo.py`, `postgres`, beside #32's): `_market_fixture()` copies the
  demo fixture under `tmp_path` with test_replay's two hand market files (`_market_files()`:
  SECT-A's split-adjusted file as MKT-IDX, a one-row MKT-VOL closing at 16.99), MKT-IDX and
  MKT-VOL as `etf` rows of the instrument file (a stored bar's instrument must exist:
  `bar_revision.instrument_id` references `instrument`), in `instrument_ids` and
  `fixture.instruments`, the bar files' receipts copied from SECT-A's, `inputs` sorted by (kind,
  ref, hash), the market block and the manifest hash recomputed with
  `conftest.plain_manifest_hash`. The setup file is the shipped document with
  `test_setup_definition.GATED` added and its hash recomputed. On its own `isolated_database`
  (the gated file keeps the shipped setup id and version, which `sets`'s database stores under
  base_reclaim_v1's definition hash), `swing db upgrade`, `swing demo`, `swing replay` (the
  frozen `setup.json`) and `swing verify` run through `swing.cli.main` with `_context` replaced by
  the fixed run context. Asserted: `run.json` and `result.json` name `canonical-output-v2`; the
  configuration names both ids and hashes to test_replay's hand `MARKET_CONFIGURATION_HASH`; the
  watchlist is SYN-A1 and SYN-A2, each stage-5 evaluation with 75.90000000, 73.45000000 and
  16.99000000; the recorded result hash is `result.json`'s sha256; the one stored
  `calculation_run` row names v2 and that hash; `report.json`'s run header names v2 and its
  candidates are the watchlist; the replay is `reproduced` with the recorded hash; verify exits
  0 with `equal: canonical-output-v2 <the recorded hash>`. Expected values are hand ones: the
  watchlist and market values of test_replay's case 7 (design 07's EMA50 on SECT-A's linear
  closes, 1469/20), the issue's version and the hand configuration hash; the result hash is a
  relation between the sets, so no new golden master.
- **Measured before writing code.** Review 2's item 2 ran the same recipe through a scratch test
  (both runs exit 0, the watchlist, the versions, the stored row, `reproduced`, the verify line);
  the case's draft then passed from a scratch file against the database.
- **Falsified** by a mutant that writes `canonical-output-v1` into the report's run header
  whatever the run manifest names (`reporting/model.py`, the run section's
  `canonical_output_contract_version`): before the case it survived the whole suite with the
  database (`1156 passed`), and the draft failed under it; with the case in place the suite
  under it fails the new case alone (`1 failed, 1156 passed`). No other test runs a gated demo
  through the report, and `test_reporting.py`'s hand record names v1.
- `tests/reference/README.md`: the `test_cli_demo.py` passage names the case (re-wrapped; a
  word-sequence diff against HEAD shows only the two insertions). The two `equal:
  canonical-output-v1` lines of `test_cli_demo.py` moved from 294 and 752 to 302 and 886,
  unedited. No `src/` change.

## Verification (with exit codes)

Machine-local overrides as in the #39 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000: 1,632 to
1,793). The database output passed through `grep -iv password`; `swing_test_%` was counted after
each database run.

| Command | Exit | Result |
|---|---|---|
| the draft from a scratch file: `PYTEST_ADDOPTS="--rootdir <scratch> -c /dev/null … <file>" SWING_REQUIRE_DATABASE=1 make … test` | 0 | `1 passed in 4.16s`; `swing_test_%` 0 |
| before the case, under the report-header mutant: the whole suite with the database; the draft | 0; 2 | `1156 passed in 164.40s`; `1 failed` |
| `PYTEST_ADDOPTS="-p no:cacheprovider -q tests/reference/test_cli_demo.py" SWING_REQUIRE_DATABASE=1 make … test` | 0 | `29 passed in 35.20s`; `swing_test_%` 0 |
| with the case, under the mutant: the whole suite with the database | 2 | `1 failed, 1156 passed in 161.26s`, the new case; `swing_test_%` 0 |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines and the web check; `1049 passed, 108 skipped in 52.64s`; `Resolved 34 packages in 0.49ms`; no output |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1500`) | 0 | `1157 passed in 164.71s (0:02:44)`, no skip; `swing_test_%` 0 before and after |
| C7: `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0) Less than a second ago`; `swing_test_%` 0 before the stop |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines and the web check; no output; nothing printed |

## Not done

- **Commit, push and CI of this change**: made after this entry's last edit; the session report
  names its run. #39's close-out `b36d944` ran as CI 38588840022, `completed`, `success` (`1049
  passed, 107 skipped` on the runner).
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed (they ran in #39's Review 2).
- **C6** (the notes on #40 and #42) follows as its own change, with no database run: the
  Compose database was stopped after this change's database run (C7; the row above).
- **`ponytail:` markers**: none added.
