# 2026-10-15: #42 follow-up C1: `LEADER_RECLAIM_RESULT_HASH`, the second golden master

## Work

- **Trigger.** Part C item C1 of the #42 review prompt, chosen by the owner in the review's round
  (entry `2026-10-15-issue-42-leader-reclaim-v1.md`, Review 2), after #42's close-out (`008605a`):
  #42's open point 1, deferred by its D1 to its own change under the ADR's golden-master re-pin
  rule (2026-09-30).
- **Owner review.** One AskUserQuestion round on the result document's shape against the README
  (canonical-output-v2; 35 evaluations; one sector row; the watchlist LR-1 then LR-3 with their
  frozen levels; LR-1 reclaimed with one event and its three levels, LR-3 expired): the pin, with
  a view link.
- **The pin.** `LEADER_RECLAIM_RESULT_HASH` `7a16b632…0c3b` in `tests/reference/golden_master.py`
  beside `BASELINE_RESULT_HASH`: the sha256 of case 5's `result.json` (26,497 canonical bytes),
  measured by `sha256sum` on the file the database suite wrote at `851a433` and equal to the
  review probe's two runs; the offline original run of `test_leader_reclaim_fixture.py` writes the
  same bytes. An engine-produced regression pin, never an independent derivation, as its docstring
  says. Asserted in `test_cli_demo.py`'s #42 case and in a new offline test of the fixture file.
- **Red, then green.** The pin test alone (`-k`) on the review's plain-receipt-rule copy of the
  dataset (mutant f, redirect plugin): `1 failed, 10 deselected` on the hash; the tree `11 passed`.
- **Records.** ADR section "The second golden master (2026-10-15, issue #42 follow-up C1)"; the
  view's Golden master bullet names both pins with the `[lrh]` link (450 lines, 34,987
  characters). No `src/` change; no migration.

## Verification (with exit codes)

Overrides as in the #42 entry; `swing_test_%` 0 around the database run.

| Command | Exit | Result |
|---|---|---|
| `make … check`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0 | `All checks passed!`, `249 files already formatted`, mypy, 7 payloads; `Resolved 34 packages`; no output |
| `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` | 0; 0 | `1118 passed, 113 skipped`; `1231 passed` |
| after this entry's last edit: `make … check`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 1 | as above; no output; nothing printed |

## Not done

- **This change's own commit, push and CI run**: made right after this entry; their ids are in the
  session's report and the project memory, as the earlier follow-ups' are.
- **`make web-build`, `web-test`, `compose-check`**: no web or Compose file changed; the Compose db
  stays up for C6 and C7 and its `stop` is recorded in C7's entry.
