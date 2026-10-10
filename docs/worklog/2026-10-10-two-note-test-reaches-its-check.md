# 2026-10-10: The two-note ingestion test reaches the one-note check (#29 follow-up C1)

## Work

- **Trigger.** Part C1 of `~/.claude/plans/issue-29-review-prompt.md`, chosen in its review
  round (the owner left the choice to the reviewing session), after #29 closed at `95ace12`.
  The gap is the first Not done item of
  [the #29 entry](2026-10-10-issue-29-loaded-manifest.md):
  `test_a_manifest_with_two_note_inputs_is_refused_before_any_write`
  (`tests/reference/test_fixture_ingestion.py`, `postgres`) never reached the one-note check.
- **Measured before writing code** (the kept probe `issue-29-test-twonote.py`, offline, run
  during #29's Review 2). The copy the test builds, the second note appended and rehashed with
  `conftest.plain_manifest_hash`, which keeps the listed order, is refused with "declares
  manifest_hash e85f174a… but its hashed fields give 7d0ae8ea…": `make_dataset_manifest` hashes
  the inputs sorted by `(input_kind, input_ref, content_hash)`. The test's `match="note"` was met
  by pytest's temporary directory name. The same copy with its inputs sorted before the rehash
  reaches "lists more than one note input (text/note-0000.md); fixture.text binds exactly one to
  text/note-0001.md".
- **Option (a), red then green.** First the match became "lists more than one note input", and
  the test failed: `Regex pattern did not match`, on the hash refusal. Then `add_note` sorts
  `document["inputs"]` into the contract's order after appending, with a one-line comment, and
  the test passes. Its `raw_object` and `content_revision` counts (both 0) and its docstring are
  unchanged.
- **The pin.** An in-memory mutant that disables the one-note refusal in `load_manifest`
  (`if others:` made `if others and False:`) survives the old test, run from a detached worktree
  of `95ace12`, and fails the fixed one: the load goes through, the second note is stored as a
  `StoredRecordConflict` on `content_revision` `note-0001-r1`, and the match fails.
- **Records.** No dated ADR section: no trigger applies. No README names this test. This entry
  and its row.

## Verification (with exit codes)

`make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …` under `timeout` and
`ulimit -u` of the measured thread count (1,667) plus 1,000, with `.env` sourced inside the
recipe only. The Compose database was started for the database runs and stopped after the last
one. Scratch paths are `<scratch>`.

| Command | Exit | Result |
|---|---|---|
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0 | `Container swing-trade-db-1 Healthy`; `0` |
| the two-note test with the new match, before the `add_note` fix (`PYTEST_ADDOPTS="… tests/reference/test_fixture_ingestion.py::test_a_manifest_with_two_note_inputs_is_refused_before_any_write" SWING_REQUIRE_DATABASE=1 make … test`) | 2 | `1 failed`: `Regex pattern did not match`, its input "declares manifest_hash e85f174a… but its hashed fields give 7d0ae8ea…" |
| the same after the fix | 0 | `1 passed in 0.41s` |
| `git worktree add --detach <scratch>/wt-c1 HEAD`; the mutant over the old test there; over the fixed test; `swing_test_%` counted; `git worktree remove --force <scratch>/wt-c1` | 0; 0; 2; –; 0 | at `95ace12`; `1 passed`, marker written; `1 failed`, `Regex pattern did not match` on the `StoredRecordConflict`, marker written; `0` (the count's exit was not captured; corrected from `0` in the follow-ups' record commit); removed |
| `make … check`; `make … LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `204 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `920 passed, 105 skipped in 33.60s` |
| `swing_test_%` counted; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`); counted after | 0; 0; 0 | `0`; `1025 passed in 121.95s`; `0` |
| `docker compose … stop db`; `… ps -a db` | 0; 0 | `Exited (0)` |
| `uv … lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 0.66ms`; no output |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `205 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ) |
| `git commit -F …` (this entry, its row, the test); `gh repo view onurqnel/swing-trade --json visibility`; `git fetch origin`; `git push origin main` | 0; 0; 0; 0 | `52a7cfd`; `PRIVATE`; `origin/main` at `95ace12`; `95ace12..52a7cfd` |
| `gh run list --branch main` until the run for `52a7cfd` appeared; `gh run watch 38073739806 --exit-status`; `gh run view 38073739806 --json status,conclusion,headSha`; `gh run view 38073739806 --log` | –; 0; 0; 0 | run `38073739806` (the list loop's exit was not captured); `completed`, `success`, `52a7cfde…`; its log: `All checks passed!`, `205 files already formatted`, `Success: no issues found in 87 source files`, `Found 0 warnings and 0 errors.`, `All matched files use Prettier code style!`, `920 passed, 105 skipped in 29.10s` |
| after the follow-ups' record commit's last edit, this row included: `make … check`; `git diff --check` | 0; 0 | `All checks passed!`, `207 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output |

## Not done

- **The CI run of the commit recording the follow-ups' pushes**: it starts after that commit, so
  it is reported in the session's report, not here.
- **Option (b)**, `conftest.plain_manifest_bytes` sorting the inputs as the contract does: not
  taken; it changes the hashing recipe of every test that rehashes a copy, and (a) is the smaller
  change.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
