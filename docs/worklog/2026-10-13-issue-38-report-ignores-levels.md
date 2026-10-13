# 2026-10-13: #38 follow-up C3: the report ignores the reference levels until #41

## Work

- **Trigger.** Part C item C3 of the #38 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-13-issue-38-reference-levels.md`): `reporting/model.py`'s `_event_cell` reads
  the event's named fields only, so `report-v2` shows no reference level until #41 (M3-08)
  renders them with their labels, but no test held it; Review 2's part A item 6 probed it.
- **The change.** One test in `tests/reference/test_reporting.py`, parametrized over a known and
  a null VWAP, `test_the_reference_levels_beside_a_v2_event_change_no_byte_of_either_report`: a
  `canonical-output-v2` hand result whose event (in the snapshot's events and in its row's) carries
  `reference_levels` (the session low 99.10, `d`'s low 99.35 and the VWAP) renders the same
  `report.json` and `report.html` bytes as the same result without them, through
  `build_original_report` and `build_replay_report`, as #37's C3 pinned for the row's context
  block. `_replay` takes an optional `reclaim`, as `_original` does. A clause in
  `tests/reference/README.md`. No `src/` change and no other expected value.
- **Red, then green, by a mutant** (Review 2's import hook, live in both runs): a mutant that shows
  the session low in the event's close cell whenever the event carries levels survived the report
  tests before the test (`78 passed`) and fails the new test's two cases alone after (`2 failed,
  78 passed`).

## Verification (with exit codes)

Machine-local overrides as in the #38 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000: 1,257). No
database test changed, so the database run was not repeated (the #38 entry's Review 2 rows hold
it).

| Command | Exit | Result |
|---|---|---|
| the mutant over `test_reporting.py`, `test_artifacts.py` and `test_preview.py` before the test; after it | 0; 1 | `78 passed`, the hook live; `2 failed, 78 passed`, both the new test's cases |
| the three files unmutated (`uv … run --frozen --offline python -m pytest …`) | 0 | `80 passed` |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines and the web check; `1037 passed, 103 skipped in 42.46s`; `Resolved 34 packages in 0.47ms`; no output |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines and the web check; no output; nothing printed |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: not repeated; no database test changed (the #38
  entry's Review 2 rows record 1137 passed on the same `src`).
- **Commit, push and CI of this change**: made after this entry's last edit; the C2 entry or the
  session report names its run. The C1 commit `8d02eec` ran as CI 38468911835, `completed`,
  `success` (`1035 passed, 103 skipped` on the runner).
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
