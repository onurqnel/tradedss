# 2026-10-10: #30 follow-up C4: the review cleanups, and the close-out commit's CI run

## Work

- **Trigger.** The owner's part-A round of the #30 correctness review (Review 2 in
  `docs/worklog/2026-10-10-issue-30-attach-result.md`) took the four review suggestions the
  building session had left under "Review suggestions not taken", as their own change after
  #30's close (C4 of the review prompt). Read first: the root `CLAUDE.md`,
  `src/swing/replay/CLAUDE.md`, the #30 entry and its Not done list, the "Replay and verify"
  and "CLI, runs and result persistence" rows of the per-area table. No issue and no plan file:
  four renames and one dropped field, no behaviour, text or stored value changed.
- **The close-out commit's CI run.** `a106e96` ("Record the push, CI run and close of issue
  #30") was pushed alone; CI run 38083148209 finished `success`: `make check` clean,
  `937 passed, 99 skipped`. The #30 entry said this entry would record it.
- **Measured before writing code** (`grep -n` on the tree at `a106e96`):
  - `datetime(2026, 8, 28, 20, 6, tzinfo=UTC)` stood at five sites of `test_replay.py`:
    `_record` (`:253`), the `original` fixture (`:286`), the finish-at-start record test
    (`:382`), case 1's expected execution (`:741`) and case 2 (`:758`); `FINISHED_AT`'s comment
    pointed at the literal.
  - `finished_at=FINISHED_AT` stood on eleven `attach_result` calls of `test_replay.py`; case
    2's three calls pass their own instants and were left as they are. A first rewrite pattern
    matched across case 2's calls into the next site and then the helper's own call (twelve
    matches); the kept pattern stops at each call and runs before the helper is inserted.
  - `persist_run(connection, run=attached)` stood at `runs.py:284` and the five sites of
    `test_results_persistence.py`; no document names the keyword.
  - `attached.result_hash` was read by `persist_run` and by case 1's assertion only;
    `make_run_record` stores the hash object it is given (`record.py:238`), so the field and
    `record.result_hash` were the same object. `runs.py:536` narrows an `Optional` with
    `assert … is not None`, the one form `src/` uses.
- **The change**, one commit each:
  - `3a6676d`: `STARTED_AT` beside `FINISHED_AT` in `test_replay.py`, used at the five sites;
    the comment names the minute between them.
  - `2d84a5a`: `_attach(record, result, setup) -> AttachedRun` beside the #30 cases, holding
    `finished_at=FINISHED_AT` once; the eleven calls go through it; `AttachedRun` imported.
  - `61120a3`: `persist_run(connection, *, attached: AttachedRun)`; the one production call in
    `runs._demo` and the five persistence-test sites say `attached=attached`.
  - `ea893aa`: `AttachedRun` holds the finished record, the result and the setup; the
    result hash is the record's. `persist_run` reads `record.result_hash` and narrows it with
    the assert form; `attach_result` returns the three fields; case 1 asserts the record's hash
    alone; the dataclass docstring says where the hash lives.
- **What stays as it was.** The relation texts, the ten cases and their expected values,
  `BASELINE_RESULT_HASH`, run-record-v3, every stored value and every artifact byte; the
  persistence tests' five `attach_result(…, finished_at=FINISHED_AT)` calls (the helper was
  suggested for `test_replay.py`); `tests/reference/README.md` (it names no keyword and no
  field).
- **Verification.** After each cleanup: ruff format and check on the touched files, the
  replay file's 65 tests; for the two `src/` changes also mypy and the postgres-marked
  persistence and demo tests through `make … test` on the Compose database (40 tests). After
  the four: the verification set and the twelve kept mutants of #30 over the ten cases (the
  `F_hash_not_recorded` anchor still matches; the call-site mutant `P_hash_from_record` of
  Review 2 has no anchor any more and is retired), as the table records.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`, and `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…` under `timeout` and `ulimit -u` set to the measured thread count (about 1,600) plus 1,000. The
Compose database was running since the #30 review's database runs; it is stopped after this
entry's last database run (C5 of the review prompt). Scratch paths are `<scratch>`.

| Command | Exit | Result |
|---|---|---|
| `gh run watch 38083148209 --exit-status`; `gh run view 38083148209 --json status,conclusion,headSha`; `… --log` | 0; 0; 0 | `completed`, `success`, `a106e96…`; `All checks passed!`, `937 passed, 99 skipped in 45.98s` |
| C4a: `ruff format --check` and `ruff check` on `test_replay.py`; `pytest tests/reference/test_replay.py -q`; `git commit` | 0; 0; 0; 0 | `1 file already formatted`; `All checks passed!`; `65 passed in 19.79s`; `3a6676d` |
| C4b: `ruff format` and `ruff check` on `test_replay.py`; `pytest tests/reference/test_replay.py -q`; `mypy tests/reference/test_replay.py`; `git commit` | 0; 0; 0; 0; 0 | `1 file left unchanged`; `All checks passed!`; `65 passed in 25.33s`; `Success: no issues found in 1 source file`; `2d84a5a` |
| C4c: `ruff format` on the three files; `ruff check src tests`; `mypy`; `PYTEST_ADDOPTS="-q -p no:cacheprovider -m postgres tests/reference/test_results_persistence.py tests/reference/test_cli_demo.py" SWING_REQUIRE_DATABASE=1 make … test`; `swing_test_%` counted; `git commit` | 0; 0; 0; 0; 0; 0 | `1 file reformatted, 2 files left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files`; `40 passed, 24 deselected in 34.94s`; `0`; `61120a3` |
| C4d: `ruff format` on the three files; `ruff check src tests`; `mypy`; `pytest tests/reference/test_replay.py -q`; the same postgres-marked selection through `make … test`; `swing_test_%` counted; `git commit` | 0; 0; 0; 0; 0; 0; 0 | `3 files left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files`; `65 passed in 20.80s`; `40 passed, 24 deselected in 35.05s`; `0`; `ea893aa` |
| after the four: `make … check`; `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0; 0 | `All checks passed!`, `208 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `937 passed, 99 skipped in 34.26s`; `1036 passed in 106.38s`; `0`; `Resolved 34 packages in 0.45ms`; no output |
| after the four: `python3 <scratch>/mutants30/run_mutants30.py cases` (the twelve kept mutants of #30); `run_callsite30.py cases A_presence_after_cutoff` | 0; 0 | each pytest exit 1, every marker written, no `SyntaxError`, each failing exactly the tests the #30 entry lists under "Mutants"; the reorder killed by case 9 |
| C5: `swing_test_%` counted; `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0; 0 | `0`; `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `209 files already formatted` (this entry included), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ) |

## Not done

- **The persistence tests' five attach calls** keep `finished_at=FINISHED_AT`: the helper was
  suggested for `test_replay.py`, and three of the five sites attach a modified result or
  another setup.
- **`_record` of the persistence tests reloads the manifest per call** (about 36 ms each,
  five calls per database run) and **`SETUP_DEFINITION_HASH` is spelled in two test modules**
  (`conftest.py` would be its home): review observations, not taken; `conftest.py` is
  unchanged.
- **The review's remaining notes** stay where the #30 entry put them: the `created_at`
  relation and the other derived fields in the unfiled issue draft; the demo's `finished_at`
  and its refusal path for #32; `make_run_record` keeping `started_at` as given for #31.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **`ponytail:` markers**: none added.
