# 2026-09-14: Issue #5: review of the uncommitted tree, the accepted fixes and the walkthrough

## Work

The #5 tree of the 2026-09-13 entry was verified first, on HEAD `c8d0ed8` with the #5 changes
only (that entry's Verification table: `make check` 0, `make test` 678 passed, lock, diff,
untracked-file scan and compose checks 0). Then it was reviewed, and the owner-accepted findings
were fixed test first.

Review (workflow `wf_e2d5fa4a-fd9`, read-only). Nine area finders produced 33 findings (30
after merging duplicates), and a completeness critic added 4. One or two adversarial refuters
per finding refuted 6:

- A2-1: the raw inputs per row carry no readiness filter; that is the documented meaning.
- A8-1: the repository-root output test is guarded twice, not once.
- R4-5: an incompatible replay is a data failure, as the approved plan says.
- A7-1: a duplicate data-only ref is still declared, and its failure path is safe.
- A9-5: the `.env.example` comments are accurate.
- C-1: design 06 criterion 7 asks for reachable raw identifiers, and the run section lists them.

The lead reproduced the other 28 on this tree: 20 with scratchpad probes, 8 test and doc gaps by
grep and reading. Probe results that the fixes rely on (CPython 3.14.7 in `.venv`):

- `json.loads` accepts the escape `"\ud800"`; `canonical_json_bytes` writes it back
  byte-identical, and printing it to a UTF-8 stdout raises `UnicodeEncodeError`.
- `json.loads("[" * 100_000 + "]" * 100_000)` raises
  `RecursionError("Stack overflow (used 8152 kB) ...")`, a `RuntimeError`, not a `ValueError`.
- With `core.quotePath=false` (repository or user configuration; only `GIT_*` is scrubbed),
  `git status --porcelain` prints an untracked name raw, e.g. `b'?? caf\xe9.txt\n'`; a strict
  UTF-8 decode of it raises `UnicodeDecodeError`.
- `os.open` of a FIFO member without `O_NONBLOCK` blocks: `read_complete_set` did not return
  within 5 s.
- `os.rename` of a mode-0555 directory to another parent fails with `EACCES`; the old
  `commit_output` then left an empty `.demo.*.old` sibling.
- argparse exits 2 on a usage error (`swing verify --left x`).
- The persistent database `swing_trade` held migrations 0001–0004 only (read-only
  `schema_migration` query), so re-pinning 0005 breaks no applied migration.

Owner decisions of this review, each the recommended option (ADR #5 section, "Review follow-up
(2026-09-14)"):

1. 0005 gains `reclaim_evaluation_complete` (a stage-6 pass misses nothing).
2. `swing replay` without `--setup` reads the `setup.json` beside the given `run.json`.
3. Stage-6 rows carry provenance, and replay rows add `computed_by`.
4. `read_side` refuses a replay status that contradicts its hashes.
5. Every no-decision fix group is applied, and the argparse usage error is documented as exit 2.

Fixes (workflow `wf_4cd8045e-540`): eight agents, one after another, each owning its files and
writing the failing test first, then an independent review of the fix diff against a backup of
the pre-fix tree. Red and then green per slice:

| Slice | Findings | Red | Green |
|---|---|---|---|
| persistence | A1-2, A1-1, A8-4 | 6 failed, 29 passed; then the pin: 3 failed, 84 passed | 87 passed |
| provenance | A6-1 | 1 failed, 7 passed | 8 passed |
| loaders | A2-2 | 2 failed, 41 passed | 43 passed |
| artifacts | A3-1, C-4, A1-3, A2-3, C-3 | 12 failed, 24 passed | 36 passed; `test_replay.py` 32 passed |
| preview | A5-1, A5-2, A5-3 | 5 failed, 5 passed | 10 passed |
| reporting | R4-1, R4-3, R4-6, A9-2, R4-2, A8-2, A8-5 | 6 failed, 15 passed | 21 passed |
| runs and CLI | A9-1, A3-2 (with the `UnicodeError` backstop), A8-3, A8-6, C-2, A2-4 | 6 failed, 18 passed | 40 passed (`test_cli_demo.py`, `test_cli.py`) |
| docs | A9-4, A9-6, A2-4, and the doc side of every decision | stale sentences quoted | code names confirmed by grep |

The coverage-only tests passed on the red run: A8-2, A8-3, A8-4, A8-5 (moved trigger), A8-6 and
C-2 found no defect behind the gap. The review of the fixes confirmed every finding fixed,
every new expected value derived by hand, and the fixture's canonical result hash `aafd5feb…`
unchanged. It raised three low items:

- C-4 left a `diverged` set with the recorded hash and an `unverified` set with a recorded hash
  open. That became decision 4 above, which the lead implemented. First the diverged test
  builder was changed: 36 passed on the unchanged code. Then 3 new cases failed, and after the
  change 39 passed.
- `docs/development.md` overstated the cleanup; it is now corrected to name the kept raw
  archive and an unremovable `.old` set.
- The missing 2026-09-14 entry is this file.

Changed expectations and inputs of existing tests, each its own edit:

- `test_migrations.py` `RUN_RESULTS_CHECKSUM`: `2905e676…` became
  `b896bd467e71cdfb65a2e2db9a0ef8ff0d46b75c87b45467ab5adc4a19d8e2e6`, taken from `sha256sum`
  after the A1-2 CHECK, with the pin failure observed first.
- `test_cli_demo.py` `REPORT_KEYS` gains `beyond_limit` (R4-3).
- `test_cli_demo.py` loses `test_a_run_record_naming_an_unsafe_setup_needs_an_explicit_setup`.
  Its traversal guard is gone because the record's setup id no longer names a path (decision
  2). Two tests of the new default replace it.
- Inputs only, with every assertion unchanged:
  - the `unverified` builder of `test_artifacts.py` now has a result (C-4);
  - the placeholder `run.json` and `replay.json` builders of `test_preview.py` are now valid
    sets (A5-2);
  - the `diverged` builder of `test_artifacts.py` records a hash other than its result's
    (decision 4).

New code names:

- `swing.runs.printable_text`;
- `StagedOutput.created_parents`;
- `RowProvenance.computed_by`;
- `RunSection.setup_matches_record`;
- report-v1 `beyond_limit`.

Removed: `swing.runs.default_setup_path`.

Walkthrough (owner decision 10) against the persistent Compose database `swing_trade`, after
the review settled 0005.

- **First attempt.** `make db-upgrade` skipped 0001–0004 and applied 0005. `make demo` was then
  refused before any write: `dataset demo 1 is registered under manifest_hash b0a59cd6…; this
  manifest hashes to de0b542f…; bump dataset_version; nothing was written`. The database still
  held the ingestion of 2026-09-10, made before #11 put `feed` into the manifest hash:
  - 15 instruments, 12,613 bar revisions and 58 raw objects;
  - one `dataset_manifest` and 116 ingestion attempts;
  - no calculation run.

  The refused demo left no `artifacts/` directory behind, which is C-3 on the real path.
- **Owner decision.** Recreate the database. As the Compose user, `DROP DATABASE swing_trade
  WITH (FORCE)` and `CREATE DATABASE swing_trade OWNER swing` (UTF8, en_US.utf8, as before;
  no session was connected); the container, its volume and `.env` were not touched.
- **Second attempt,** end to end:
  - `make db-upgrade` applied 0001–0005.
  - `make demo` stored run `run-85a3e1d8e0e64e10bc9813d6f44029cb` in 3.16 s.
  - `swing replay --run-manifest artifacts/demo/run.json --output artifacts/replay --raw-dir
    .local/raw` reproduced it as replay run `run-ce9e3e55f3c7452192e0424b15209b3c` in 2.01 s,
    with no `--setup`.
  - Its `setup.json` is the demo set's, sha256 `1c08062f…`, the same bytes as
    `setups/base_reclaim_v1.json`.
  - `code_revision_matches` is false: both runs came from the dirty #5 tree, and a dirty tree
    on either side matches nothing (`replay/original.py`).
  - The replay report's rows keep the recorded run id and name the replay run in
    `computed_by`, stage-6 rows included.

Commits and CI:

- **Commits.** The tree was committed as the ten planned commits `e3b3fe1..5cccf7e`. The
  files that span commits were staged as intermediate blobs, cut from the final files by exact
  blocks.
- **Per-commit check.** A scratch worktree ran Ruff, the format check, strict mypy and the
  tests that need no database on each commit. All were green except `3dff99d`, the
  expected-value commit: its one failure is the planned `test_core_storage.py` ENSURED spec,
  which stays red until `224eeb3`.
- **First CI run.** The commits were pushed as `c8d0ed8..5cccf7e`. CI run 34853149887 failed.
  The two A2-2 loader tests got the schema's "not of type 'object'" error instead of the
  nesting error.
- **Measured cause** (CPython 3.14.7). The C JSON decoder raises `RecursionError` when it runs
  out of C stack, so the depth that overflows depends on the process stack limit:
  - under `ulimit -s 8192`, 100 000 nested arrays overflow ("used 8148 kB");
  - under `ulimit -s unlimited`, as on the runner, they parse;
  - on a thread with a fixed 256 KiB, 1 MiB or 4 MiB stack, they overflow under both limits.
- **Why the older tests pass on the runner.** The deep tests of `test_replay.py` (#12) and
  `test_artifacts.py` pass there because their loaders then walk the document in Python and
  hit the interpreter's recursion limit.
- **Fix.** `conftest.in_a_small_stack` runs the two loaders on a thread with a fixed 1 MiB
  stack. Before the fix, under `ulimit -s unlimited`, the two tests failed (2 failed, 41
  passed), which reproduces CI. After it they pass under both limits.
- **Tree state.** The checkout then also held another session's uncommitted edits to
  `.claude/settings.json`, `.gitignore`, `CLAUDE.md` and `docs/worklog.md`. The fix commit
  leaves them out.

## Verification (with exit codes)

Tree state: HEAD `c8d0ed8` plus the #5 changes and the fixes above. `git status --short` lists
the 2026-09-13 paths plus `tests/reference/test_manifest_contract.py`,
`tests/reference/test_setup_definition.py` and this entry, and no other session's change.
Compose database `swing-trade-db-1` healthy.

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` | 0 | Ruff "All checks passed!", "141 files already formatted"; mypy "Success: no issues found in 80 source files"; config check "Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s)."; web "All matched files use Prettier code style!" |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` (under `ulimit -u` and `timeout 1200`) | 0 | "725 passed in 89.62s", none skipped |
| `uv lock --check --offline` | 0 | "Resolved 34 packages in 0.39ms" |
| `make compose-check` | 0 | no output |
| `git diff --check` (after the last document edit) | 0 | no output |
| untracked-file scan (trailing whitespace, final newline, blank line at end) over the 20 untracked files | 0 | no hit |

Walkthrough on the persistent database, the same tree:

| Command | Exit | Result |
|---|---|---|
| `make db-upgrade` (first attempt) | 0 | `0001`–`0004 … skipped`, `0005 run_results applied` |
| `make demo` (first attempt) | 2 (swing 1) | refused: dataset `demo 1` registered under `b0a59cd6…`; nothing written, no `artifacts/` left |
| `docker exec swing-trade-db-1 psql -U swing -d postgres -c "DROP DATABASE swing_trade WITH (FORCE)" -c "CREATE DATABASE swing_trade OWNER swing"` | 0 | `DROP DATABASE`, `CREATE DATABASE` |
| `make db-upgrade` | 0 | `0001 core applied` … `0005 run_results applied` |
| `make demo` | 0 | `demo run run-85a3e1d8e0e64e10bc9813d6f44029cb stored, result_hash=aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5`; `candidates=2 events recorded by this run=1 already recorded=0`; `raw archive .local/raw`; 3.16 s |
| `uv run --frozen --offline swing replay --run-manifest artifacts/demo/run.json --output artifacts/replay --raw-dir .local/raw` | 0 | `replay run-ce9e3e55f3c7452192e0424b15209b3c: reproduced`; 2.01 s |
| `swing verify --left artifacts/demo --right artifacts/replay` | 0 | `equal: canonical-output-v1 aafd5feb…` |
| `swing verify` against a copy with one value changed and `replay.json` re-hashed (status `diverged`) | 1 | `different: 1 difference(s)`; `reclaim.evaluations[0].events[0].close: left="100.50000000" right="100.50000001"` |
| `swing verify` against a copy with one byte of `result.json` changed | 1 | `swing: …/result.json hashes to 9cfe2b36…; the record names aafd5feb…` |
| `make report-preview`, `curl /report.html` | 200 | contains the run id `run-85a3e1d8…` and `#1 SYN-A1: reclaimed (pass)`; no "No report generated"; headers `nosniff`, `default-src 'none'`, `no-store` |
| `curl --path-as-is` of `/.env`, `/../Makefile`, `/%2e%2e/Makefile` | 404 ×3 | server stopped afterwards, no listener on port 8000 |
| read-only SQL, `docker exec swing-trade-db-1 psql -U swing -d swing_trade` | 0 | one `signal_event`: SYN-A1 `reclaim_observed` at 2026-08-28T16:00Z, triggering `bar_revision` 11938, `created_at` = the run's `started_at`. `reclaim_evaluation`: SYN-A1 `reclaimed`/`pass`/null, 13 of 13, `is_final` true, and SYN-A2 `expired`/`fail`/`session_ended`, 13 of 13, `is_final` true, both as `finality.py` says. 60 `funnel_evaluation`, 2 `watchlist_row`, 2 `setup_instance`, 1 `calculation_result`. `calculation_run.canonical_result_hash` = `aafd5feb…`. The four 0005 constraints are present, and `schema_migration` 5 has checksum `b896bd46…` |
| `sha256sum artifacts/demo/result.json` | 0 | `aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5`, the baseline |

After the first CI run (fix of the deep-nesting tests; the tree also holds the other
session's edits named above):

| Command | Exit | Result |
|---|---|---|
| per-commit worktree check of `e3b3fe1..5cccf7e` (Ruff, format, mypy, non-database pytest) | 0 each | except `3dff99d`: pytest 1, "1 failed, 536 passed, 55 skipped", the planned ENSURED spec |
| `gh run watch 34853149887 --exit-status` | 1 | two tests failed on the runner; Ruff, format and mypy passed |
| `ulimit -s unlimited`, pytest `test_setup_definition.py` and `test_manifest_contract.py`, before the fix | 1 | "2 failed, 41 passed", the CI failure reproduced |
| the same two files after the fix, under `ulimit -s 8192` and under `unlimited` | 0, 0 | "43 passed" each |
| `ulimit -s unlimited`, the whole suite without a database | 0 | "630 passed, 95 skipped", the counts CI runs |
| `make UV=.tools/bootstrap/bin/uv check` | 0 | "All checks passed!", "142 files already formatted", mypy "Success: no issues found in 80 source files", config and Prettier clean |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` | 0 | "725 passed in 96.59s", none skipped |
| `git push origin main` (the fix commit `eec0c59`) | 0 | `5cccf7e..eec0c59  main -> main`; only `eec0c59` was unpushed, and the other session's edits stayed unstaged |
| `gh run watch 34854133369 --exit-status` | 0 | `success`; log: "All checks passed!", "142 files already formatted", mypy "Success: no issues found in 80 source files", "630 passed, 95 skipped" (the `postgres` tests; no database service in CI) |
| `gh issue comment 5` then `gh issue close 5 --reason completed` | 0, 0 | summary comment `issuecomment-5665395479`; state `CLOSED`, reason `COMPLETED`, 2026-09-14T14:15:19Z |

## Not done

- #6's ≤ 10 s timing on its 2 vCPU / 4 GB target environment.
- The non-ASCII `rev-parse` branch of `provenance._git` has no test, because a real git never
  prints HEAD that way and faking git was not wanted.
