# 2026-10-11: #32 follow-up C1: the design index names `test_replay` for the CLI and runs row

## Work

- **Trigger.** Part C1 of the #32 review prompt, chosen by the owner in the Review 2 round
  (worklog entry `2026-10-11-issue-32-fixed-run-context.md`, "Review 2"): the "CLI, runs and
  result persistence" row of the per-area table in `docs/design/README.md` did not name
  `test_replay`, which since #32 pins `swing.runs.run_replay` and the `RunContext` seam through
  `fixed_run_context`; the "Replay and verify" row already named it. Read first: both rows and
  the root `CLAUDE.md`. Docs only, no test.
- **The change.** One word: `test_replay` appended to the Reference tests column of that row
  (`docs/design/README.md:62`), now `test_cli, test_cli_demo, test_results_persistence,
  test_provenance, test_mvp_acceptance, test_run_defaults, test_replay`. The line stays one
  table line of seven columns; `make check` runs Prettier over `web/` only, so the table line
  was read once after the edit. No other file changed.
- **The #32 close-out commit's CI run** (recorded here, as the #32 entry says): `8eb51d9`
  ("Record the push, CI run and close of issue #32") was pushed as `6d29c88..8eb51d9`; CI run
  38180442000 finished `completed`, `success`, `headSha` `8eb51d9…`: `All checks passed!`,
  `212 files already formatted`, `Success: no issues found in 87 source files`, `All matched
  files use Prettier code style!`, `948 passed, 100 skipped in 61.36s`.
- **Records.** This entry and its row. No ADR section: no trigger applies;
  `docs/current-decisions.md` is unchanged.

## Verification (with exit codes)

Machine-local overrides as in the #32 entry: `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…`, `UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u 2300` (1,261 threads measured plus about 1,000);
no `POSTGRES_*` variable in the shell.

| Command | Exit | Result |
|---|---|---|
| `gh run watch 38180442000 --exit-status`; `gh run view 38180442000 --json status,conclusion,headSha`; `gh run view 38180442000 --log` | 0; 0; 0 | `completed`, `success`, `8eb51d9…`; the four check lines and `948 passed, 100 skipped in 61.36s` |
| `git status --porcelain`; `git diff --stat` after the edit | 0; 0 | `docs/design/README.md` only; `1 insertion(+), 1 deletion(-)` |
| the edited table line read once (its column count and Reference tests cell) | 0 | 7 columns; `test_cli, test_cli_demo, test_results_persistence, test_provenance, test_mvp_acceptance, test_run_defaults, test_replay` |
| `make … check` | 0 | `All checks passed!`, `212 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` | 0 | `948 passed, 100 skipped in 35.38s` |
| `uv … lock --check --offline` | 0 | `Resolved 34 packages in 0.41ms` |
| `git diff --check` | 0 | no output |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `213 files already formatted` (this entry included), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ) |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: not run; no `postgres` test and no `conftest.py`
  changed (a docs-only change).
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **This change's commit, push and CI run**: recorded in the C2 entry that follows and in the
  project-state memory, as the #32 close-out run is recorded here.
- **`ponytail:` markers**: none; no code changed.
