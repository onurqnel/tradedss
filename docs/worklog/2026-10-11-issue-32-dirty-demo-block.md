# 2026-10-11: #32 follow-up C2: the dirty demo's execution block pinned

## Work

- **Trigger.** Part C2 of the #32 review prompt, chosen by the owner in the Review 2 round
  (worklog entry `2026-10-11-issue-32-fixed-run-context.md`, "Review 2"): the CLI case
  asserted the dirty demo's flag and its stored row, not its `run.json` execution block (the
  review against the issue's Spec point (c)2, left under that entry's Not done). Read first:
  that entry's Review 2, the "CLI, runs and result persistence" row of the per-area table and
  `tests/reference/test_cli_demo.py` around the #32 case. Tests only, no `src/` change.
- **Measured before writing the test.** The Review 2 probe of the shared `sets` database (the
  #32 entry's Review 2 rows) read the stored row of `run-fixed-3`: `started_at`
  `2026-09-01 09:00:04+00:00`, `finished_at` `2026-09-01 09:00:05+00:00`, the fourth and fifth
  readings of the adapter's clock after the demo's two and the replay's two; the #32 probe of
  `dataclasses.replace` ("Measured before writing code") shows the replaced context sharing the
  clock and minter counters, and `canonical_instant_text` writing six microsecond digits. The
  hand values are those two readings in that form.
- **The change.** In `test_the_commands_take_their_execution_identity_from_the_cli_context`,
  one `assert record["execution"] == {"calculation_run_id": "run-fixed-3", "started_at":
  "2026-09-01T09:00:04.000000Z", "finished_at": "2026-09-01T09:00:05.000000Z"}` beside the dirty
  flag, in the shape of the first demo's block; the docstring names the readings "(4 and
  5 s)". It pins the adapter's clock half of "a context made with `dataclasses.replace` shares
  them" (the minter half was already pinned by `run-fixed-3`'s stored row) and the dirty demo's
  own execution block; `_demo` has no dirty-specific wiring, so no further production line is
  pinned. A pin of current behaviour: green from the start.
- **Falsification.** `falsify32.py` replaced `"calculation_run_id": "run-fixed-3",` (one
  occurrence) with `"run-fixed-2"` and ran the case through `make test` with the database:
  `1 failed` (make exit 2; `{'calculation_run_id': 'run-fixed-3'} != {'calculation_run_id':
  'run-fixed-2'}`); the file restored byte for byte (sha256 `20daa0474ff8…`); the rerun
  `1 passed, 26 deselected in 10.72s`.
- **The C1 commit's CI run** (recorded here, as the C1 entry says): `dfb4965` ("Name
  test_replay in the design index's CLI and runs row (#32 follow-up C1)") was pushed as
  `8eb51d9..dfb4965`; CI run 38180724767 finished `completed`, `success`, `headSha`
  `dfb4965…`: `All checks passed!`, `213 files already formatted`, `Success: no issues found in
  87 source files`, `All matched files use Prettier code style!`, `948 passed, 100 skipped in
  64.57s`.
- **A record correction in this commit.** The C1 entry's last verification row said "the same
  four lines" for the `make check` after its last edit; that run printed `213 files already
  formatted` (the new entry included), so the row now quotes the four lines.
- **Records.** This entry and its row. No ADR section: no trigger applies;
  `docs/current-decisions.md` and `tests/reference/README.md` unchanged (the README's
  `test_cli_demo.py` passage already names the dirty demo).

## Verification (with exit codes)

Machine-local overrides as in the #32 entry: `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…`, `UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u 2300`; `.env` sourced only inside make's recipe,
no `POSTGRES_*` variable in the shell. The Compose database was up from the #32 review and is
stopped after the last database run below.

| Command | Exit | Result |
|---|---|---|
| `gh run watch 38180724767 --exit-status`; `gh run view 38180724767 --json status,conclusion,headSha`; `gh run view 38180724767 --log` | 0; 0; 0 | `completed`, `success`, `dfb4965…`; the four check lines and `948 passed, 100 skipped in 64.57s` |
| `python <scratch>/falsify32.py C2 tests/reference/test_cli_demo.py '"calculation_run_id": "run-fixed-3",' '"calculation_run_id": "run-fixed-2",' -- make … test`, with `PYTEST_ADDOPTS="-p no:cacheprovider -q -k test_the_commands_take_their_execution_identity_from_the_cli_context tests/reference/test_cli_demo.py"` and `SWING_REQUIRE_DATABASE=1` | 0 | red: make exit 2, `1 failed, 26 deselected`, `{'calculation_run_id': 'run-fixed-3'} != {'calculation_run_id': 'run-fixed-2'}`; restored sha256 `20daa0474ff8…`; green: exit 0, `1 passed, 26 deselected in 10.72s` |
| `uv … lock --check --offline` | 0 | `Resolved 34 packages in 0.72ms` |
| `make … check` | 0 | `All checks passed!`, `213 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` (the CI form; the CLI case is a `postgres` test, so the count is unchanged) | 0 | `948 passed, 100 skipped in 40.70s` |
| `git diff --check`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 1 | no output; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted | 0; 0 | `1048 passed in 121.48s (0:02:01)`; `0` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `214 files already formatted` (this entry included), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ) |

## Not done

- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **This change's commit, push and CI run**: recorded in the project-state memory and the
  session report; no later entry follows in this session.
- **C3** (the four refusals reachable through the adapter), **C4** (`tzdata_version` on the
  context) and **C5** (the collision comment): not chosen; on the table for a later issue, as
  the #32 entry's Not done lists them.
- **`ponytail:` markers**: none added.
