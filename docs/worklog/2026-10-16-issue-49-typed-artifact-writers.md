# 2026-10-16: Issue #49: typed writers for the demo and replay artifact sets

## Work

- **Trigger.** `/work-issue 49` in prose beside #44: worktree `swing-trade-issue-49` from `e8c19b7`,
  fast-forwarded onto `32d1c31`, `967c791` and `3aed9bc` (`docs/worklog.md` row conflicts, kept in
  order). Owner round, all recommended: `_setup_beside` keeps `SETUP_COPY`; the write-failure test
  patches `artifacts.commit_output`; these seams; the database suite runs.
- **Measured before writing code.** At `e8c19b7` a demo set without `report.json` passed `read_side`
  and the preview refused it; a patched `artifacts` global reaches its own calls. Baseline 1205/114.
- **Built.** `swing.reporting.artifacts` gains `commit_demo_set` and `commit_replay_set` (record
  document and both report files rendered inside; `result.json` exactly when the record names a
  result, with bytes hashing to it; a demo record without a result hash refused; a refusal discards
  the staging directory) and `required_names`, read by the preview. The commands call the writers.
- **Tests.** Eleven items in `test_artifacts.py` (the issue's five, test 4 as one case and three
  refusals, `required_names` by hand, review 2's `replay-v1` rule in two cases), reports from
  `test_reporting.py` for the written record. Red first: import errors, tests 3 and 2 and the rule
  cases ("DID NOT RAISE"), test 3's message; green at once: test 4's refusals, test 5 (name check).
- **Mutants.** Twelve, sources restored and re-hashed, all killed by `test_artifacts.py` and
  `test_preview.py`: every refusal branch, both discards, `required_names`, the preview's set,
  swapped report files, the replay result dropped or keyed on the recorded hash, the rule check off.
- **Reviews.** Standards and issue agents: taken the explicit no-hash check, hand member sets,
  reports for the written record, the docstring and `development.md` wording; not a writer shell,
  a members table, renames. Review 2 (built-in `high`, cross-tree bytes, error paths, imports):
  taken the `replay-v1` rule on write (red first, M12), checks before renders; not a kind guard.
- **Records.** Decisions "Artifacts" (496 lines, 42,705 characters), `development.md`, test README.

## Verification (with exit codes)

| Command (worktree; `UV=` the main checkout's uv and cache) | Exit | Result |
|---|---|---|
| `make check`; `make LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `140 files already formatted`, mypy 95 files; `1218 passed, 114 skipped` |
| `SWING_REQUIRE_DATABASE=1 make -C <main> UV=<script: uv in this worktree> test` | 0 | `1332 passed`; no `swing_test_*` left; the db, up from another session, left running |
| `uv lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 1 | `Resolved 34 packages`; no output; no output |
| mutant runner: the control; M1–M12; review 2: the fixed-context CLI test at `32d1c31` and here, a scratch db test of the writers' refusals through the commands | 0; 1 ×12; 0; 0; 0 | `63 passed`; 1–5 failed in each; `1 passed` twice, sets byte-identical once the fixture's run id is masked; `3 passed` |
| commits `da030d7` (code, tests) and `ed3e606` (records); `git push origin issue-49:main`; `gh run watch 38969640710`; the closing comment; `gh issue close 49` | 0; 0; – (ls-remote `ed3e606`); 0; 0; 0 | `3aed9bc..ed3e606`; CI success (`140 files`, mypy 95, `1218 passed, 114 skipped`); issuecomment-6225202492; closed `completed`; 06: M2-23 row out, `M2-23 #49` in |

## Not done

- `make web-build`, `web-test`, `compose-check`: no web or Compose file. No `ponytail:` marker.
