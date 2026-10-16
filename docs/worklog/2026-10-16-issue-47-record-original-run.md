# 2026-10-16: Issue #47: the original run in one call, `record_original_run`; `RunContext` flattened

## Work

- **Trigger.** `/work-issue 47` in prose: on the owner's yes, M2-21 before M4-01 (waiting on #46);
  worktree `swing-trade-issue-47`, branch `issue-47` from `8ca1271`, own `.venv` and `node_modules`;
  the issue's decisions as written; fast-forwarded onto `cf8a1c7` in review (#46 landed first).
- **Measured before writing code.** A fresh `python -I` per module keeps the editable install; none
  of the eleven guarded modules loads a forbidden name, `swing.runs` and `swing.cli` load six.
- **Built.** `RunContext` (clock, minter, `code_revision`, `code_revision_dirty`, lock hash) and
  `record_original_run` in `replay/original.py`, which imports nothing from `provenance`; `_demo`
  makes one guarded call, `_evaluate` is gone; `cli._context` and `run_replay` read the two fields.
  Beside the issue's side effect, a naive clock reading is translated too (never the CLI's clock).
- **Tests.** The fixed context clean and dirty in `test_replay.py` (hand `run-fixed-1`, 09:00:00Z,
  09:00:01Z, `CODE_REVISION`, `EMPTY_SHA256`, `BASELINE_RESULT_HASH`); leader_reclaim's golden
  master through the call; a fresh interpreter per module of both guards (`test_reporting.py`).
- **Red first.** Test 1: `ImportError` at collection; test 2 under "dirty dropped": `assert False is
  True`; the import test under a temporary `CodeIdentity` import in `original.py`: 3 failed
  (`replay.original`, `reporting.model`, `reporting.render`) while the direct guard passed.
- **Review** (issue and standards agents), taken: the guard in the Runs line, 02's pointer, two
  docstrings, a helper's name, a README row. **Review 2** (built-in, high; no bug): 02 names
  `start_run_record` as mode 1's writer, the design README's runs row names `replay/original.py`;
  both `cli._context` mutants survive both suites (C1). **Records.** The Runs line (493 lines,
  42,204 characters, merged); the docstrings; 02 "Run modes"; the design README; three README rows.

## Verification (with exit codes)

| Command (worktree; `UV=` the main checkout's uv, its uv cache) | Exit | Result |
|---|---|---|
| offline suite, in-memory hook: HEAD's `_demo` tripwire, its first-line control; after: the tripwire at `record_original_run`, finish = start, dirty dropped; review 2: one "other side" mutant per wired value (7), `cli._context`'s two fields offline and database | 0, 2; 2, 2, 2; 2 ×7, 0 ×4 | 1118 passed, 1 failed; 3 failed and 7 errors (leader_reclaim's golden master among them), test 1 alone (`finished_at` 09:00:00), test 2 alone; each of the 7 killed (contract v1 by leader_reclaim alone), the two `cli` mutants survive 1180 and 1293 |
| `make check`; `make LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `129 files already formatted`, mypy 92 files; `1180 passed, 113 skipped` |
| `SWING_REQUIRE_DATABASE=1 make -C <main> UV=<script: uv in this worktree> test` | 0 | `1293 passed`; `.env` stays in the main recipe |
| `uv lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 1 | `Resolved 34 packages`; no output; no output |
| commits ec3954c, ed316e3 on cf8a1c7 (fast-forwarded in review); `git push origin issue-47:main`; CI run 38928270260 (`gh run watch --exit-status`); `gh issue close 47` (comment 6219509204); the M2-21 row to the closed list | 0, 0; 0; 0; 0; 0 | pushed `cf8a1c7..ed316e3`; CI success (`make check`, `1180 passed, 113 skipped`); CLOSED COMPLETED 16:04Z, #48's `blocked_by` reads `47 closed`; 06 at 234 lines, 12,966 characters |

## Not done

- **Not taken** (owner): `AttachedRun.result_hash` for the `assert` (C2), one source of forbidden
  names (C3), the fresh-interpreter test's `stderr` clause and placement, #48/#49 notes (C4), the
  worktrees (C5); `web-build`, `web-test`, `compose-check`: no such file; no `ponytail:` marker.
