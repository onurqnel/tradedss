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
- **Follow-up, on the owner's ask.**
  - The entry was committed as `60e3b0d`, then its follow-up rows as `a7c5560`. Both were
    pushed, and CI passed for each.
  - **Clock.** The local system clock was about ten minutes fast, with NTP inactive. A
    `date -u` pair around GitHub's `Date` header and the commit time against the CI run's
    creation both showed it.
    - The owner ran `sudo timedatectl set-ntp true`. `systemd-timesyncd` synchronized against
      `0.arch.pool.ntp.org` and stepped the clock by −9 min 43.79 s: the clock was that much
      fast.
    - The header had read about 9 min 52 s. It runs a few seconds behind NTP time: after the
      fix it read 5.1–5.8 s behind the synchronized clock.
    - Times this machine stamped before the fix, such as 0006's `applied_at` and the commit
      times of `60e3b0d` and `a7c5560`, are about 9 min 44 s ahead of real UTC. The result
      hash, the same on 2026-09-14 and 2026-09-15, does not depend on when the run happens.
  - **`make test`.** It ran against the local database at 0006: 821 passed, none skipped. The
    database kept its migration level and run count, and `db` was stopped again.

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
| `git add`; `git commit` (owner's ask) | 0, 0 | `60e3b0d Record the local database upgrade to 0006 and the run-record-v3 demo` |
| `git push origin main` | 0 | `813da0c..60e3b0d  main -> main` |
| `gh run watch 35017910343 --exit-status` | 0 | `success`; log: `All checks passed!`, `156 files already formatted`, mypy `Success: no issues found in 84 source files`, `719 passed, 102 skipped` (the `postgres` tests skip: CI has no database service) |
| clock: `date -u`, the `Date` header of `curl -I https://api.github.com`, `date -u` | 0 | local 20:25:45.141Z and 20:25:45.241Z around GitHub's `20:15:53 GMT`: the local clock read about 9 min 52 s ahead of the header. The header itself runs a few seconds behind (see the rows after the fix), so NTP's offset there is the measurement |
| `timedatectl status` | 0 | `System clock synchronized: no`, `NTP service: inactive` |
| `git log -1 --format=%cI 60e3b0d`; `gh run view 35017910343 --json createdAt,startedAt,updatedAt` | 0; 0 | commit `2026-09-15T16:19:10-04:00` (20:19:10Z) by the local clock, run `createdAt` 20:09:33Z by GitHub's, after the push: consistent with the skew |
| `docker compose … ps -a`; `up -d --wait db` (owner allowed) | 0; 0 | `Exited (0) 12 minutes ago`; `Healthy` |
| `free -m`; thread count | 0 | 5 311 MiB available; 1 743 threads, so `ulimit -u 1992` |
| `git status --short` before the tests | 0 | empty, HEAD `60e3b0d` |
| `PYTEST_ADDOPTS="-p no:cacheprovider" SWING_REQUIRE_DATABASE=1 timeout 570 make test` under `ulimit -u 1992` | 0 | `821 passed in 115.61s (0:01:55)`, none skipped |
| read-only `docker exec … psql` after the tests | 0 | `schema_migration` max 6, 6 rows; `calculation_run` count 2: the migration level and run count from before the tests |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `ps -a` | 0; 0 | `Stopped`; `Exited (0)` |
| `git diff --check`; trailing-space grep over this entry | 0, 1 | no whitespace error; none |
| `git add`; `git commit` (owner's ask) | 0, 0 | `a7c5560 Record the push, CI run, clock check and make test of the 0006 refresh` |
| `git push origin main` | 0 | `60e3b0d..a7c5560  main -> main` |
| `gh run watch 35019087112 --exit-status` | 0 | `success`; log: `All checks passed!`, `156 files already formatted`, mypy `Success: no issues found in 84 source files`, `719 passed, 102 skipped` |
| `sudo -n true` | 1 | `a password is required`: the agent cannot run `timedatectl set-ntp true` |
| `timedatectl show -p CanNTP -p NTP -p NTPSynchronized`; `systemctl list-unit-files` grep for NTP services | 0; 0 | `CanNTP=yes`, `NTP=no`, `NTPSynchronized=no`; `systemd-timesyncd.service disabled` |
| `systemctl is-active systemd-timesyncd chronyd` | 3 | `inactive`, `inactive` |
| `sudo timedatectl set-ntp true` (the owner, in a terminal) | not seen | the owner reported it done |
| `timedatectl show -p NTP -p NTPSynchronized`; `systemctl is-active systemd-timesyncd` | 0; 0 | `NTP=yes`, `NTPSynchronized=yes`; `active` |
| `timedatectl timesync-status` | 0 | server `0.arch.pool.ntp.org`, stratum 2, delay 11.548 ms, `Offset: -9min 43.794854s` (the step), packet count 1 |
| three `date -u` pairs around the `Date` header of `curl -I https://api.github.com` | 0 | local 20:24:54.821Z … 20:24:55.109Z, header `20:24:49 GMT` all three times: the header reads 5.1–5.8 s behind the synchronized clock |

## Not done

- **`make test`:** first held back (no code changed, `db` stopped); run afterwards on the
  owner's ask, see the table.
- **`make web-build`, `make web-test`, `make compose-check`:** nothing under `web/` or Compose
  changed.
- **Old runs and raw objects:** the 2026-09-14 demo run stays in the database, and the raw
  archive was not pruned (it is content addressed). Neither was asked for.
- **ADR:** no section added; none of the three triggers applies.
- **Clock:** the agent has no passwordless sudo, so the owner ran `timedatectl set-ntp true`;
  the agent verified the result (see the table). Earlier stamps are not rewritten.
- **Commit and push:** `60e3b0d` and `a7c5560` on the owner's ask (see the table). The commit
  that adds the clock fix and these last rows, and its CI run, are not recorded here: each
  record of a push would need another commit.
- **`ponytail:` markers:** none added.
