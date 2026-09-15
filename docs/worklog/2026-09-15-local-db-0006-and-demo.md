# 2026-09-15: Local database to 0006 and the demo set rewritten as `run-record-v3`

## Work

- **Trigger.** The owner asked for maintenance after #13 closed: bring the local Compose
  database and the demo artifacts up to date. It is not issue work. No code, migration or
  test changed. `main` was at `813da0c`, equal to `origin/main`.
- **State before.**
  - The local database was at migration 0005 (versions 1–5, applied 2026-09-14 13:58Z).
  - `artifacts/demo/run.json` was `run-record-v1`, written 2026-09-14 before #7, so
    `swing verify` and `make report-preview` refused it.
  - `artifacts/replay` held a `replay-v1` `reproduced` set from 2026-09-14.
  - `artifacts/` and `.local/` are git-ignored.
- **Database.** `db` was stopped (`Exited (0)`). The owner allowed starting it, and it was
  stopped again at the end.
- **Pre-check** (read-only, `PGOPTIONS='-c default_transaction_read_only=on'`). There were 0
  `reclaim_evaluation` rows with `reason_code = 'interval_missing' AND NOT is_final`, so
  0006's replacement finality CHECK could validate the stored rows.
- **Upgrade.** `make db-upgrade` skipped 0001–0005 and applied 0006 (`applied_at`
  2026-09-15 20:12:41Z).
- **Demo.** `make demo` stored run `run-f7f4bba5c412432888ed56b4d3b84f24`.
  - The result hash is `aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5`,
    the same one the `run-record-v1` set recorded: the record format changed, the canonical
    output did not.
  - `candidates=2`; `events recorded by this run=0 already recorded=1`: the 2026-09-14 run
    recorded the event first. The database now holds 2 calculation runs; nothing was
    deleted.
  - The raw archive is `.local/raw`.
  - `run.json` is `run-record-v3`, with `completion_wait_seconds` 60.
- **Replay and verify** (the `docs/development.md` walkthrough).
  - The replay `run-a8fac7d32bac472b966051c3a72e2f97` is `reproduced`, with the code
    revision and the dependency lock both matching.
  - `swing verify` found the two `canonical-output-v1` results equal.
- **Preview.** `make report-preview` served `artifacts/demo`.
  - One fetch of `/report.html` returned HTTP 200, 99 797 bytes, byte-identical to
    `artifacts/demo/report.html` (sha256 `42943bd6…fb33`).
  - The title names the demo run, and the placeholder's "No report generated" is absent.
  - The server was then stopped.
- **How the commands ran.**
  - Every `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`.
  - Direct uv commands ran as `uv --directory <repo>` with `UV_CACHE_DIR=<repo>/.cache/uv`.
  - The output of every database command went through `grep -iv password`.
  - Exit codes were captured by redirecting to a file, because the Bash tool is zsh.
  - `.env` was not read; the `db-upgrade` and `demo` recipes sourced it.
  - uv warned that the shell's active pyenv `VIRTUAL_ENV` does not match `.venv` and ignored
    it.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `docker compose -f compose.yaml -f compose.local.yaml ps` | 0 | no running service |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a` | 0 | `swing-trade-db-1` `Exited (0) 14 minutes ago` |
| `git status --porcelain` | 0 | empty: clean |
| `git fetch origin`; `git rev-parse HEAD origin/main` | 0; not echoed | both `813da0c9b14580efc5052e5b929048abb9145a3f` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait db` (owner allowed) | 0 | `Healthy` |
| read-only `docker exec … psql`: `SHOW default_transaction_read_only`; `schema_migration`; the open `interval_missing` count | 0 | `on`; versions 1–5; `0` |
| `make db-upgrade` | 0 | `0001 core skipped` … `0005 run_results skipped`, `0006 stage6_completeness applied` |
| grep of the old `artifacts/demo/run.json` (before the demo) | 0 | `run-record-v1`, `result_hash` `aafd5feb…eaca5` |
| `make demo` | 0 | `demo run run-f7f4bba5c412432888ed56b4d3b84f24 stored, result_hash=aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5`; `candidates=2 events recorded by this run=0 already recorded=1`; `raw archive .local/raw`; `artifacts artifacts/demo` |
| grep of the new `artifacts/demo/run.json` | 0 | `record_version` `run-record-v3`, `calculation_run_id` `run-f7f4…4f24`, `completion_wait_seconds` 60, `result_hash` `aafd5feb…eaca5` |
| `uv run --frozen --offline swing replay --run-manifest artifacts/demo/run.json --output artifacts/replay --raw-dir .local/raw` | 0 | `replay run-a8fac7d32bac472b966051c3a72e2f97: reproduced` |
| `uv run --frozen --offline swing verify --left artifacts/demo --right artifacts/replay` | 0 | `equal: canonical-output-v1 aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5` |
| grep of `artifacts/replay/replay.json` | 0 | `replay-v1`, `reproduced`, recorded run `run-f7f4…4f24`, both `result_hash` values `aafd5feb…eaca5`, `code_revision_matches` and `dependency_lock_matches` `true` |
| `make report-preview` (background) | stopped | `serving the artifact set artifacts/demo at http://127.0.0.1:8000/report.html`; stopped as a background task, so it has no exit code of its own |
| `curl http://127.0.0.1:8000/report.html` | 0 | HTTP 200, 99 797 bytes; sha256 equals `artifacts/demo/report.html`; title `Swing Trade report — run run-f7f4bba5c412432888ed56b4d3b84f24`; `No report generated` 0 matches (grep exit 1) |
| read-only `docker exec … psql` after the demo | 0 | versions 1–6, 6 `stage6_completeness` at 2026-09-15 20:12:41.146566+00; `calculation_run` count 2 |
| `docker compose -f compose.yaml -f compose.local.yaml stop db` | 0 | `Stopped` |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a` | 0 | `Exited (0)`, the state it was found in |
| after stopping the preview: `pgrep -af swing.reporting.preview`; `ss -ltn 'sport = :8000'`; `curl` | 0, 0, 7 | `pgrep` matched only its own shell; no listener; `Failed to connect` |
| `git status --porcelain` after the walkthrough | 0 | empty: `artifacts/` and `.local/` are ignored |
| after this entry and its index row: `make check` | 0 | Ruff `All checks passed!`, `156 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated … 4 JSON schema(s), and 4 payload(s)`, `All matched files use Prettier code style!`; npm warned that npm v12.0.2 does not support Node.js v20.20.2 |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check`; trailing-space grep over this entry and `docs/worklog.md` | 0, 1 | no whitespace error; none |
| `git status --porcelain` | 0 | `docs/worklog.md` modified, `docs/worklog/2026-09-15-local-db-0006-and-demo.md` untracked |

## Not done

- **`make test`:** no code, migration or test changed. The evidence for this maintenance is
  the walkthrough and the read-only checks above, and `db` is stopped again.
- **`make web-build`, `make web-test`, `make compose-check`:** nothing under `web/` or Compose
  changed.
- **Old runs and raw objects:** the 2026-09-14 demo run stays in the database, and the raw
  archive was not pruned (it is content addressed). Neither was asked for.
- **ADR:** no section added; none of the three triggers applies.
- **Commit and push:** not asked for. This entry and its index row are uncommitted.
- **`ponytail:` markers:** none added.
