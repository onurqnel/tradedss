# 2026-10-15: #40 follow-up C1: a definition naming an index from demo to verify

## Work

- **Trigger.** Part C item C1 of the #40 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-14-issue-40-index-membership.md`): Review 2's end-to-end run (its item 2) as a
  committed test in `test_cli_demo.py`, as #39's C1 was (`0dff4d5`). The case was written and
  falsified on 2026-10-14, before #40's close; it was verified and committed on 2026-10-15, after
  the close-out. A reboot in between stopped the Compose database, which was started again for
  this change's runs and stopped after them.
- **The case.** `test_a_definition_naming_an_index_runs_from_demo_to_verify`, one `postgres` test
  parametrized `membership-file` and `no-membership-file`, each on its own throwaway database (the
  definition keeps the shipped setup id and version): `swing db upgrade`, `swing demo`, `swing
  replay` and `swing verify` through `swing.cli.main` with `fixed_run_context`, under the shipped
  definition plus `universe.index_ids` `["IDX-NDX"]`, its hash recomputed (`_with_definition_keys`).
  With the file, a copy of the demo fixture with `test_replay._index_membership_file()`
  (`_index_fixture`: its entry sorted into `inputs`, the sector file's receipt, the manifest hash
  recomputed with the plain json module): SYN-B1 and SYN-B2 stored as universe FAIL
  `universe_not_index_member` with nothing missing, 10 `index_membership` rows, the watchlist
  SYN-A1 and SYN-A2 and the `candidates` headline. Without it: each SYN-A stock stored as UNKNOWN
  `index_membership_unknown` naming `index_membership` (SYN-A8 naming `median_dollar_volume_20`
  after it), no `index_membership` row, no watchlist row and the `insufficient_data` headline.
  Both: the replay `reproduced` with the recorded hash, verify's last line `equal:
  canonical-output-v1 <hash>`, and the issue's sentence in the demo's and the replay's
  `report.json` and `report.html`.
- **Expected values** are hand ones: the issue's rule and its two sentences (written out in the
  test, not read from `REASON_TEXT`); the file's bindings (SYN-A1 to SYN-A10, SYN-B1 and SYN-B2
  in none); the fixture's documented SYN-A8 gap (`fixtures/demo/README.md`: its 2026-08-14 bar is
  absent inside the 20-session window) with decision 1's order (the membership first); and the
  fixture's watchlist SYN-A1 and SYN-A2, since base_reclaim_v1's universe already excludes SYN-B1
  on price and SYN-B2 on dollar volume, so the sector populations do not move. The result hash is
  a relation between `run.json`, `replay.json` and verify's line.
- **Falsified.** A mutant rewording both sentences in `src/swing/reporting/templates.py` (an import
  hook with two anchors) survived the whole suite with the database before the case (`1196
  passed`, live) and fails exactly the case's two parameters after (`2 failed, 29 passed` over
  `test_cli_demo.py`).
- Review 2's third end-to-end case (a binding of an instrument the dataset does not list, exit 1 on
  the foreign key) stays a review probe: the owner chose cases 1 and 2.
- `tests/reference/README.md`: the `test_cli_demo.py` passage gains the #40 clause. No `src/`
  change.

## Verification (with exit codes)

Machine-local overrides as in the #40 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the thread count measured inline plus 1,000; the
counts printed were 1,207 to 1,606). The database output passed through `grep -iv password`;
`swing_test_%` was counted before and after each database run.

| Command | Exit | Result |
|---|---|---|
| 2026-10-14: the sentence mutant (an import hook rewording both sentences in `reporting/templates.py`) over the whole suite with the database, before the case (`PYTEST_ADDOPTS="-p mutant_hook2 -p no:cacheprovider"`, `SWING_REQUIRE_DATABASE=1 make … test`) | 0 | `1196 passed in 163.36s (0:02:43)`, the mutant live; `swing_test_%` 0 before and after |
| `ruff format tests/reference/test_cli_demo.py`; `ruff check` on it | 0; – | `1 file reformatted`; `All checks passed!` (exit not captured) |
| the case alone with the database (`PYTEST_ADDOPTS="… -k test_a_definition_naming_an_index"`) | 0 | `2 passed, 29 deselected in 7.64s`; `swing_test_%` 0 |
| the sentence mutant over `test_cli_demo.py` with the database, after the case | 2 | `2 failed, 29 passed in 48.49s`, the case's two parameters; the mutant live; `swing_test_%` 0 |
| 2026-10-15, after a reboot: `docker compose … up -d --wait --wait-timeout 60 db`; `swing_test_%` | 0; 0 | `Healthy`; 0 |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1500`) | 0 | `1198 passed in 168.40s (0:02:48)`, no skip; `swing_test_%` 0 after |
| `docker exec … psql` (`swing_test_%`); `docker compose … stop db`; `… ps -a db` | 0; 0; 0 | 0; `Stopped`; `Exited (0) Less than a second ago` |
| `make … check` on the tree also holding #40's close-out files, then again after annotating `expected` in the case | 2; 0 | mypy's `Need type annotation for "expected"  [var-annotated]` at the case; `All checks passed!`, `238 files already formatted`, `Success: no issues found in 88 source files` and the web check. The annotation came after the database run and changes no behaviour (a local annotation is not evaluated) |
| `make … LOAD_ENV=: test`; `uv … lock --check --offline` | 0; 0 | `1086 passed, 112 skipped in 57.71s` (the case's two parameters skip without a database); `Resolved 34 packages in 6ms` |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `239 files already formatted` (this entry the 239th), `Success: no issues found in 88 source files` and the web check; no output; nothing printed |

## Not done

- **This change's commit, push and CI**: made after this entry's last edit; C2's entry names its
  run.
- **Review 2's third end-to-end case** (a binding of an instrument the dataset does not list) as a
  test: not chosen.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **`ponytail:` markers**: none added.
