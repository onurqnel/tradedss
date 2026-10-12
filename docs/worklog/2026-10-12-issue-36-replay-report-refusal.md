# 2026-10-12: #36 follow-up C2: the v2 null-row refusal through the replay report

## Work

- **Trigger.** Part C item C2 of the #36 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-12-issue-36-leader-and-market-gates.md`): the refusal of a `canonical-output-v2`
  row with a null value was tested through `build_original_report` only, while
  `build_replay_report` shares `_result_parts`' check; the review probed the replay side by hand
  and this pins it.
- **The change.** `tests/reference/test_reporting.py`: the `_replay` helper takes an optional
  `snapshot` (the hand snapshot by default), and
  `test_a_replay_report_refuses_a_v2_row_with_a_null_value_too`, parametrised over the two
  fields beside `test_a_v2_row_with_a_null_value_is_refused_naming_the_version`: a reproduced
  replay whose result carries the v2 row with a null sector relative strength or base width is
  refused with the same `ContractError` (`the canonical-output-v2 row HAND-A has no <field>`), and
  the same row with both values known renders a `replay` report with the value as before
  (`0.05000000`, `0.03000000`). No `src/` change; no expected value changed elsewhere.
- **Falsified once.** Under the review's `row_value` mutant (`computed_text(Decimal(0))` for a
  None value, an in-memory import hook) both parametrisations fail with `DID NOT RAISE`;
  unmutated, `test_reporting.py` passes (`26 passed`).
- **Records.** This entry and its row. The C1 commit `d7e6e32` ran as CI 38298993925; its result
  is in the C4 entry or the session report.

## Verification (with exit codes)

Machine-local overrides as in the #36 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000). No database
test changed, so the database run was not repeated.

| Command | Exit | Result |
|---|---|---|
| the new test under the `row_value` mutant (`-p mutant_hook`); `python -m pytest -q test_reporting.py` | 1; 0 | `2 failed` (`DID NOT RAISE`); `26 passed` |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines; `994 passed, 102 skipped in 35.50s`; `Resolved 34 packages`; no output |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines; no output; nothing printed |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: not repeated; no database test changed (the #36 entry's
  Review 2 rows record 1093 passed on the same `src`).
- **Commit, push and CI of this change**: made after this entry's last edit; the C4 entry or the
  session report names its run.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
