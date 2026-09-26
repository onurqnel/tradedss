# 2026-09-26: Issue #17: the golden-master result hash asserted without a database

## Work

- **Trigger.** M2-04 of the [work order](../design/06-mvp-scope.md#work-order), issue #17, run as
  `/work-issue 17` in plan mode. The issue has no comments. Its dependencies were met: the
  post-MVP documentation refresh is committed and #18 is closed. No `.planning/` plan: one
  session. No directory `CLAUDE.md` covers `tests/` or `docs/`.
- **Owner decisions**, one `AskUserQuestion` round, each answer the recommended option:
  - the literal lives in a new `tests/reference/golden_master.py`, so no test module gains an
    import from another test module (assessment C4);
  - the seam is a new named test in `test_replay.py`, and the `len(...) == 64` line it makes
    redundant is removed;
  - the agent may start the Compose `db` for the recorded run and stop it again.
- **Measured before writing code**, at `474914d` (the issue measured `c42de7d`), with no
  repository edit:
  - A scratch probe builds the `original` fixture of `test_replay.py` from its plain helpers
    (`_fill`, `_record`, `_run`, `resolve_recorded_inputs`, `evaluate_recorded_inputs`). Its
    `canonical_result_hash` equals `BASELINE_RESULT_HASH`.
  - The in-memory mutant harness was rebuilt in the scratchpad. It is a `-p mutant_plugin`
    that re-executes `swing.calculation.result` with one anchor replaced, asserting that the
    anchor occurs once. It then sets the fresh module on the parent package and re-points
    every imported reference to the old module's objects.
  - Liveness, the same probe under the harness: the identity mutant keeps `aafd5feb…eaca5`;
    the `price_basis` mutant (`"price_basis": reclaim.price_basis.value,` →
    `reclaim.timeframe.value,`) gives `b8360ad1…3d56`, as the issue measured.
- **Red**, the database-free suite (`uv run --frozen --offline pytest tests`, no `POSTGRES_*`):
  - identity: `726 passed, 102 skipped`, exit 0;
  - control, the stage-6 `instrument_id` lower-cased: killed by
    `test_reclaim.py::test_the_canonical_result_wraps_the_snapshot_and_the_reclaim`, exit 1;
  - `price_basis`: survives, `726 passed, 102 skipped`, exit 0.
- **Applied:**
  - `tests/reference/golden_master.py`: the literal, written once, and its provenance
    (the `test_replay.py` original path of tree `c8d0ed8`, 37,439 canonical bytes, worklog
    2026-09-13).
  - `test_replay.py`: `test_the_original_evaluation_hashes_to_the_golden_master` asserts
    `canonical_result_hash(original) == BASELINE_RESULT_HASH`. The module docstring names the
    golden master as its one expected value that is a regression pin, not an independent
    derivation.
  - `test_cli_demo.py`, `test_results_persistence.py`, `test_mvp_acceptance.py`: each literal
    and its comment removed. All three import the name from `golden_master`, where
    `test_mvp_acceptance.py` took it from `test_cli_demo.py` before.
- **Green**, the same three runs:
  - identity: `727 passed, 102 skipped`, exit 0;
  - control: still killed, now by the new test too (`2 failed`), exit 1;
  - `price_basis`: killed by the new test alone (`1 failed, 726 passed`), exit 1.
- **Documents**, the sentences the issue names:
  - `tests/reference/README.md`: the `test_replay.py` bullet names the baseline-hash pin of
    `golden_master.py` as the one that needs no database. The `test_results_persistence.py`
    note says "through the database". The `test_cli_demo.py` expected-values sentence names
    `golden_master.py`.
  - `docs/development.md` "What a passing run does not prove": the golden-master hash is
    pinned with or without a database, and the walkthrough with one.
- **The database-free command.** `make test` sources `.env`, and on this machine `.env` sets
  `POSTGRES_*`. So the run the first acceptance criterion names ("plain `make test` without
  `POSTGRES_*`") was recorded as the command that target runs, `uv run --frozen --offline
  pytest` (`testpaths = ["tests"]`), without `.env`. That is what CI's `make test` runs. On the
  owner's ask after the review, the literal target ran too: `LOAD_ENV` is a make variable, so
  `make LOAD_ENV=: test` runs the same recipe with `:` in place of the `.env` sourcing.
- **Review** (`mattpocock-skills:code-review`, two read-only subagents over `git diff HEAD` plus
  `golden_master.py`):
  - Spec: nothing missing, no scope creep, nothing wrong. It asked that this entry explain the
    database-free command (above) and pointed at two over-long reflowed lines.
  - Standards:
    - the worklog was missing at review time (written after);
    - `golden_master.py` overclaimed the hash's independence. The 2026-09-13 entry measured it
      on the `test_replay.py` original path, so for that path it is a regression pin. The
      same reading applied to the `test_replay.py` docstring;
    - the consumer list in `golden_master.py`'s docstring would go stale (Shotgun Surgery);
    - the two over-long lines;
    - two names for one concept (`golden_master`, `BASELINE_RESULT_HASH`);
    - the `test_cli_demo.py` and `test_results_persistence.py` docstrings still cite
      `c8d0ed8` without naming the file (accurate).
  - Acted on: both docstrings now say where the hash was measured and that it is a regression
    pin for the engine; the consumer list is gone; the lines are rewrapped. The rest is under
    Not done.
- **Commit, push and close (on the owner's ask).**
  - Committed as `a147e68` (the test, the literal and the two documents) and `a860ae8` (this
    entry and its row), and pushed as `474914d..a860ae8`.
  - CI run 36267272769 finished success: `make check` clean with `172 files already formatted`,
    and `make test` `727 passed, 102 skipped`, one more pass than the 726 of the #18 run.
  - Issue #17 was closed with a summary comment, and work-order row M2-04 now reads `closed`.
- **No ADR section** (the definition of done): the new test needs no service, so the Minimum CI
  decision stands. No expected value changed. No per-area table change: `golden_master.py`
  holds a value, not tests.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python <scratchpad>/probe_hash.py` at `474914d` | 0 | `HASH aafd5feb…eaca5`, `EQUAL True` |
| the probe under the harness: identity; `price_basis` | 0; 0 | `EQUAL True`; `HASH b8360ad1a9e87c46ca9f27e50060c2dab680297c814d5c38bce05a10d0373d56`, `EQUAL False` |
| before: `uv run --frozen --offline pytest -p mutant_plugin tests` under `ulimit -u 1800`, `timeout 600`: identity; control; `price_basis` | 0; 1; 0 | `726 passed, 102 skipped`; `1 failed, 725 passed, 102 skipped`; `726 passed, 102 skipped` |
| `uv run --frozen --offline pytest tests/reference/test_replay.py -k golden_master` | 0 | `1 passed, 50 deselected` |
| after: the same three mutant runs | 0; 1; 1 | `727 passed, 102 skipped`; `2 failed, 725 passed, 102 skipped`; `1 failed, 726 passed, 102 skipped`, the failure `test_the_original_evaluation_hashes_to_the_golden_master` |
| `git grep` for the full hash | 0 | one hit in code, `tests/reference/golden_master.py`; the others are worklog records |
| `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv check` | 0 | Ruff `All checks passed!`, `171 files already formatted`, mypy `Success: no issues found in 86 source files`, the config line, Prettier clean |
| `uv run --frozen --offline pytest -rA tests` (no `POSTGRES_*`, the CI form), under `ulimit -u 1800`, `timeout 600` | 0 | `727 passed, 102 skipped`; `PASSED tests/reference/test_replay.py::test_the_original_evaluation_hashes_to_the_golden_master` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db` (found `Exited (0) 4 hours ago`); `… ps db` | not captured (piped through `tail`); 0 | `Started`, `Waiting`, `Healthy`; `Up 5 seconds (healthy)` |
| `SWING_REQUIRE_DATABASE=1 make -C <repo> UV=… test` under `ulimit -u 1800`, `timeout 900` | 0 | `829 passed in 111.96s (0:01:51)` |
| `docker exec swing-trade-db-1 psql -U swing -d swing_trade -Atc "select count(*) from pg_database where datname like 'swing_test_%'"` | 0 | `0` |
| `docker compose … stop db`; `… ps -a` | 0; 0 | `db Exited (0) Less than a second ago` |
| `UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 0.80ms` |
| `git diff --check`; `git diff --no-index --check /dev/null tests/reference/golden_master.py` | 0; 1 | no whitespace error; exit 1 only because the sides differ, no error printed |
| after the review edits: `make … check` | 0 | the same five lines with `172 files already formatted` (this entry added) |
| after the review edits: `uv run --frozen --offline pytest -rA tests` (no `POSTGRES_*`) | 0 | `727 passed, 102 skipped`; the new test `PASSED` |
| after the review edits: `docker compose … up -d --wait … db` (found `Exited (0) 4 minutes ago`); `SWING_REQUIRE_DATABASE=1 make … test`; the `swing_test_%` count; `docker compose … stop db` | 0; 0; 0; 0 | `Healthy`; `829 passed in 117.69s (0:01:57)`; `0`; `db Exited (0) Less than a second ago` |
| after the review edits: `uv lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on `golden_master.py` and on this entry; trailing-space grep on both | 0; 0; 1, 1; 1 | `Resolved 34 packages in 0.84ms`; no whitespace error; exit 1 only because the sides differ; no match |
| `git diff HEAD \| grep -c 'ponytail:'`; relative-link check (inline Python) over this entry, `docs/worklog.md`, `docs/development.md`, `tests/reference/README.md` | 1 (count 0); 0 | no marker; 86 links, 0 missing |
| (owner's ask) `make -C <repo> LOAD_ENV=: UV=… test` (no `POSTGRES_*` in the shell), under `ulimit -u 1800`, `timeout 600` | 0 | recipe line `:; …/uv run --frozen --offline pytest`; `727 passed, 102 skipped in 30.28s` |
| (owner's ask) the same with `PYTEST_ADDOPTS=-rA` | 0 | `PASSED tests/reference/test_replay.py::test_the_original_evaluation_hashes_to_the_golden_master`; `727 passed, 102 skipped`; every `SKIPPED` line the PostgreSQL skip |
| (owner's ask) the three mutant runs on the final tree: identity; control; `price_basis` | 0; 1; 1 | `727 passed, 102 skipped`; `2 failed, 725 passed, 102 skipped`; `1 failed, 726 passed, 102 skipped`, the failure the new test |
| (owner's ask) `git fetch origin`; `git commit` (the change); `git commit` (records); `git push origin main` | 0; 0; 0; 0 | 0 ahead, 0 behind before the commits; `a147e68`; `a860ae8`; `474914d..a860ae8  main -> main` |
| (owner's ask) `gh run watch 36267272769 --exit-status`; `gh run view 36267272769 --log` | 0; 0 | `All checks passed!`, `172 files already formatted`, `Success: no issues found in 86 source files`, Prettier clean; `727 passed, 102 skipped in 48.93s` |
| (owner's ask) `gh issue close 17 --comment …`; `gh issue view 17 --json state,closedAt` | 0; 0 | `Closed issue onurqnel/swing-trade#17`; `CLOSED 2026-09-26T19:49:22Z` |

`uv` is not on this machine's `PATH`; each command used `.tools/bootstrap/bin/uv`.

## Not done

- **`make web-build`, `make web-test`, `make compose-check`:** not run; no web or Compose change.
- **The other cross-module test imports** (assessment C4): `test_mvp_acceptance.py` still takes
  its helpers from `test_cli_demo.py`. Out of scope by the issue.
- **Review judgement calls not acted on:**
  - Two names for one concept. The issue uses both, and renaming the constant would touch
    every assertion.
  - The older docstrings of `test_cli_demo.py` and `test_results_persistence.py` do not name
    `golden_master.py`. They are accurate as they stand.
- **The mutant harness is not versioned**: it stays in the session scratchpad, as in earlier
  reviews.
- **`ponytail:` markers:** none added.
- **The push and CI run of the commit that records the close:** not recorded here; recording
  them would need another commit.
