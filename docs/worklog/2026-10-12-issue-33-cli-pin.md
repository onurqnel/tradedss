# 2026-10-12: #33 follow-up C1: the note-projection path pinned through the CLI

## Work

- **Trigger.** Part C item C1 of the #33 review prompt, chosen by the owner in the Review 2
  round (entry `2026-10-11-schema-loader-error.md`, "Review 2", decision 7): the line-by-line
  finder noted that N1's docstring claims the `run_demo` and exit-1 path while the change
  pinned it only at the `note_input` seam, and the review's item 1 had run that path by hand
  from a worktree copy. Read first: that entry's Review 2, the "CLI, runs and result
  persistence" row of the per-area table and `tests/reference/test_cli_demo.py` around the
  write-failure case (`:680`). Tests only, no `src/` change.
- **Measured before writing the test** (the Review 2 rows of the #33 entry, item 1, on the
  final loader): against the changed code the note-projection run printed one line, `swing:
  run <id> is stored, but its artifacts could not be written to <dir>: the source note cannot
  be rendered: <dir>/broken.schema.json: cannot load the JSON schema: $.type: 12 is not valid
  under any of the given schemas`, stored the run once and left no output directory; against
  HEAD's code the same run stored the run and let a raw `jsonschema.exceptions.SchemaError`
  out of `swing.cli.main`. The knob: `swing.runs` binds `CLAIM_SCHEMA_FILE_NAME` by name from
  `swing.ingestion.text`, so `monkeypatch.setattr(swing.runs, "CLAIM_SCHEMA_FILE_NAME", …)`
  changes what the projection reads and not what ingestion reads
  (`dataset.CLAIM_SCHEMA_FILE_NAME`); both otherwise read the same path, which is why the
  issue called this path reachable only when the file changes between the two reads.
- **The change.** One `postgres` case in `test_cli_demo.py`,
  `test_a_claim_schema_that_breaks_before_the_note_projection_is_exit_one_naming_it`, beside
  the write-failure case: a copy of `schemas/` with `broken.schema.json` holding
  `{"type": 12}`, the module attribute of `swing.runs` pointed at it, `swing demo` through
  `swing.cli.main` with `--schema-dir` at the copy. It asserts exit 1; stderr one line starting
  `swing: run run-` and ending with the loader's text for the file (a hand literal built from
  `tmp_path`); no `Traceback`; the run stored once (`_stored_runs`); no output directory. Its
  docstring says the attribute is a test knob, not a seam. One clause in the
  `test_cli_demo.py` passage of `tests/reference/README.md`. A pin of current behaviour: green
  from the start.
- **Falsification.** The expected file name `broken.schema.json` flipped to
  `broken2.schema.json` (one occurrence) and the case run through `make test` with the
  database: `1 failed` (make exit 2, the `endswith` assertion); the file restored byte for
  byte (sha256 `7cdd9d85fba80dff…` before and after); the rerun `1 passed, 27 deselected`.
- **The #33 close-out commit's CI run** (recorded here, as the #33 entry says): `8c3c5ed`
  ("Record the push, CI run and close of issue #33") was pushed as `3545955..8c3c5ed`; CI run
  38268408257 finished `completed`, `success`, `headSha` `8c3c5ed…`: `All checks passed!`,
  `216 files already formatted`, `Success: no issues found in 88 source files`, `All matched
  files use Prettier code style!`, `965 passed, 100 skipped in 50.39s`.
- **Records.** This entry and its row. No ADR section: no trigger applies;
  `docs/current-decisions.md` is unchanged.

## Verification (with exit codes)

Machine-local overrides as in the #33 entry: `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…`, `UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u 2300`; `.env` sourced only inside make's recipe,
no `POSTGRES_*` variable in the shell. The Compose database was up from the #33 review and stays
up for the import-guard change that follows.

| Command | Exit | Result |
|---|---|---|
| `gh run watch 38268408257 --exit-status`; `gh run view 38268408257 --json status,conclusion,headSha`; `gh run view 38268408257 --log` | 0; 0; 0 | `completed`, `success`, `8c3c5ed…`; the four check lines and `965 passed, 100 skipped in 50.39s` |
| the new case through `make … test` with `PYTEST_ADDOPTS="-p no:cacheprovider -q -rA -k <its name> tests/reference/test_cli_demo.py"` and `SWING_REQUIRE_DATABASE=1` | 0 | `1 passed, 27 deselected in 9.75s` |
| the falsification: the expected file name flipped, the same run; the file restored, `sha256sum` before and after; the same run again | 2; 0; 0 | `1 failed` (`endswith` of `…/schemas/broken2.schema.json: cannot load …` false); `7cdd9d85fba80dff…` both times; `1 passed, 27 deselected in 6.53s` |
| `make … check` | 0 | `All checks passed!`, `216 files already formatted`, `Success: no issues found in 88 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` (the CI form; the new case is a `postgres` test, so it is the one new skip) | 0 | `965 passed, 101 skipped in 40.43s` |
| `uv … lock --check --offline`; `git diff --check`; `git diff HEAD \| grep -c 'ponytail:'`; `git diff --stat HEAD`; `git status --porcelain` | 0; 0; 1; 0; 0 | `Resolved 34 packages`; no output; `0`; `2 files changed, 34 insertions(+), 1 deletion(-)`; `tests/reference/README.md` and `tests/reference/test_cli_demo.py` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted | 0; 0 | `1066 passed in 130.96s (0:02:10)`, no skip; `0` |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `git diff HEAD \| grep -c 'ponytail:'`; `git status --porcelain` | 0; 0; 1; 1; 0 | `All checks passed!`, `217 files already formatted` (this entry included), `Success: no issues found in 88 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); `0`; the three modified files and this entry |

## Not done

- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **This change's commit, push and CI run**: recorded in the import-guard entry that follows,
  as the #33 close-out run is recorded here.
- **`ponytail:` markers**: none; `git diff HEAD | grep -c 'ponytail:'` prints `0`, and in this
  untracked entry the string appears only in this bullet and in the Verification row that
  records the search.
