# 2026-10-13: #37 follow-up C3: the report ignores the context block until #41

## Work

- **Trigger.** Part C item C3 of the #37 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-13-issue-37-context-values.md`): `report-v2` reads no `row.context` until #41
  renders the block, which Review 2 probed once (`item5_report.py`) and no test pinned.
- **The change.** One test in `tests/reference/test_reporting.py`,
  `test_a_v2_row_context_block_changes_no_byte_of_either_report`: a `canonical-output-v2` hand
  snapshot whose row carries a three-entry block (a ratio, a null and the jump's date, unit
  `date`) renders the same `report.json` and `report.html` bytes as the same snapshot without
  one, through `build_original_report` and `build_replay_report` (a reproduced replay); #36's
  refusal of a null base width still fires beside a block (`ContractError` naming the version).
  `ContextValue`, `UNIT_DATE` and `UNIT_RATIO` join the test's imports; a clause in
  `tests/reference/README.md`. No `src/` change.
- **Red, then green, by a mutant** (`mutant37`'s import hook on `swing.reporting.model` over
  `test_reporting.py`, the hook live in both runs): a candidate whose sector cell also shows its
  block (`sector=row.sector if row.context is None else f"{row.sector} {row.context}"`) survived
  before the test (`26 passed`) and fails it alone after (`1 failed, 26 passed`).

## Verification (with exit codes)

Machine-local overrides as in the #37 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000). No database
test changed, so the database run was not repeated (the C2 entry holds it).

| Command | Exit | Result |
|---|---|---|
| `c3mutants.py` (the report mutant) before the test; after it | 0; 0 | `SURVIVED`, `26 passed`; `KILLED`, `1 failed, 26 passed` by the new test |
| `python -m pytest -q test_reporting.py` with the test | 0 | `27 passed` |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines; `1024 passed, 103 skipped in 38.69s`; `Resolved 34 packages in 0.40ms`; no output |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines; no output; nothing printed |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: not repeated; no database test changed (the C2 entry
  records 1126 passed).
- **Commit, push and CI of this change**: made after this entry's last edit; the C4 entry or the
  session report names its run. The C2 commit `ba68465` ran as CI 38425225254, `completed`,
  `success` (`1023 passed, 103 skipped` on the runner).
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
