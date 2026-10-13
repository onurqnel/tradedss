# 2026-10-13: #38 follow-up C2: a stored v2 run whose event carries the reference levels

## Work

- **Trigger.** Part C item C2 of the #38 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-13-issue-38-reference-levels.md`): no database test stored a v2 run with
  stage 6, since `_gated_run` is daily-only, so a stored event with `reference_levels` had no pin;
  Review 2's part A item 6 left this probe to C2 because it needs the database.
- **The change.** `_gated_run` in `tests/reference/test_results_persistence.py` takes a
  keyword-only `stage_6`: the record then keeps the v1 record's stage-6 configuration and names
  the stage-6 cutoff, and the result adds `evaluate_reclaim` on the fixture's minutes
  (`_minute_bars`, imported from test_reclaim) beside the daily bars, as an original run passes
  them; without it the run is the daily-only X1 as before (its snapshot is equal, probed). One
  postgres case beside #37's C2,
  `test_a_gated_run_whose_event_carries_the_reference_levels_is_stored_whole`: the run stores
  whole with no migration beyond 0010; SYN-A1 is RECLAIMED and SYN-A2 EXPIRED, both final; one
  `signal_event` row under `GATED_EVENT_KEY`, its run, instance, the triggering 15:59Z raw minute
  (an independent lookup), kind and times as a v1 run's; the two `setup_instance` rows with the
  frozen pivots, boundaries and epsilons (100.00000000, 97.00000000, 0.17000000 and
  109.70000000, 105.80000000, 0.20500000), no level among the columns; the stored document's
  event carrying `reference_levels` with 99.50000000, 99.20000000 and 100.03088889 (C1's values
  by hand from the CSVs) and SYN-A2 none; and the document re-hashing with the plain `json` module
  to the recorded result hash. `GATED_EVENT_KEY` is `d7756941…0df8`, the `sha256sum` of SYN-A1's
  329-byte key document with the switch definition's hash `3e96eebe…58b5` in place of v1's
  (measured with `printf '%s' … | sha256sum`). A clause in `tests/reference/README.md`. No `src/`
  change and no migration.
- **Red, then green, by a mutant** (Review 2's import hook, live in both runs, run through `make`
  so that `.env` stays inside it): a mutant of `infrastructure/results.py` that renames the stored
  document's `reference_levels` key and skips the re-hash guard survived the persistence file's
  database tests without the new case (`23 passed`) and fails the new case alone (`KeyError:
  'reference_levels'`).

## Verification (with exit codes)

Machine-local overrides as in the #38 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000: 1,235 to 1,243).
The database output passed through `grep -iv password`; the Compose database had been started for
the #38 review's database runs (its entry's Review 2 rows).

| Command | Exit | Result |
|---|---|---|
| `printf '%s' <SYN-A1's key document under the switch definition> \| sha256sum` | 0 | 329 bytes; `d77569416d6c…0df8` |
| `swing_test_%` counted; `PYTEST_ADDOPTS="-p no:cacheprovider -m postgres tests/reference/test_results_persistence.py" SWING_REQUIRE_DATABASE=1 make … test` | 0; 0 | `0`; `24 passed, 17 deselected` |
| the mutant, the same with `-k 'not reference_levels_is_stored_whole'`; with `-k reference_levels_is_stored_whole`; `swing_test_%` counted | 0; 2; 0 | `23 passed, 18 deselected`, the hook live; `1 failed` (`KeyError: 'reference_levels'`), make's 2 for pytest's 1; `0` |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines and the web check; `1037 passed, 104 skipped in 39.99s`; `Resolved 34 packages in 0.41ms`; no output |
| `swing_test_%` counted; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1200`); counted after | 0; 0; 0 | `0`; `1141 passed in 141.93s (0:02:21)`, no skip; `0` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0) Less than a second ago` |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines and the web check; no output; nothing printed |

## Not done

- **Commit, push and CI of this change**: made after this entry's last edit; the session report
  names its run. The C3 commit `1b00d8e` ran as CI 38469370855, `completed`, `success` (`1037
  passed, 103 skipped` on the runner; two watch attempts hit the API's 5xx first).
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
