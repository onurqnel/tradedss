# 2026-09-27: Comparison edges pinned by hand-computed equality tests; the SQL vocabularies pinned without a database

## Work

- **Trigger.** The owner's message was "go ahead do whatever you want". The work-order table
  has no open row and #16 waits on its input, so the lead took the first of the three work
  items of the 2026-09-27 assessment
  ([section 8](../reviews/2026-09-27-project-assessment.md#8-three-next-work-items), findings
  1 and 9): test-only, no decision, no ADR trigger. Not issue work. `main` was at `3d8de6d`
  with the uncommitted documents of the
  [reassessment entry](2026-09-27-project-reassessment.md). No file under `src/`,
  `migrations/`, `setups/`, `schemas/` or `scripts/` changed.
- **Measured before writing code.**
  - Baseline: `make LOAD_ENV=: test` gave `727 passed, 102 skipped`.
  - The assessment sampled 17 edges by hand. This run swept all of them: a scratch script
    lists every ordering comparison (`<`, `<=`, `>`, `>=`) of `src/swing/calculation/*.py`
    and `src/swing/replay/*.py` from the syntax tree, 107 operators, and the harness flips
    the inclusivity of one operator per run, in memory, and runs the whole database-free
    suite against it.
  - The harness is a `-p mutant_hook` pytest plugin. It registers an import hook when the
    plugin is imported, before any conftest imports `swing`, and compiles the target module
    with one operator replaced at its character offset. Liveness is a marker file the loader
    writes, because pytest captures stderr while conftest files load. Control: the leader
    cut `position > count` is KILLED by `test_leader_statuses_and_trend`; `strength <=
    rule.min_relative_strength` SURVIVED.
  - Result: 54 of 107 KILLED, 53 SURVIVED. The assessment's text mutant (the `expected` and
    `available` keys of the `intervals` block swapped) SURVIVED `727 passed, 102 skipped`.

    | Module | Comparisons | Survived |
    |---|---|---|
    | `funnel.py` | 30 | 23 |
    | `contracts.py` | 21 | 6 |
    | `reclaim.py` | 12 | 6 |
    | `session_calendar.py` | 12 | 3 |
    | `sessions.py` | 11 | 3 |
    | `series.py` | 8 | 6 |
    | `setup.py` | 4 | 2 |
    | `features.py` | 3 | 1 |
    | `replay/comparison.py` | 2 | 2 |
    | `replay/record.py` | 2 | 1 |
    | `aggregation.py`, `timebase.py` | 1 each | 0 |

  - Stdlib probes without a `swing` import: under a 28-digit context 11.70/97.50 = 0.12,
    8.10/10.80 = 0.75, 750000/937500 = 0.8, 11/20 = 0.55 and 3/100 = 0.03 are exact; one
    regex pass over the migration files reads all 17 `column IN (...)` lists with their
    tables. Each writer recorded its own probes (date and `timedelta` arithmetic, tuple
    slicing, the README not being pinned by any test or manifest).
- **Workflow** `wf_63d14396-9ea`: five writers, each the single owner of a disjoint set of
  test files, each followed by one independent verifier. 10 of 10 agents finished with 0
  errors, 0 skipped, 0 empty results: 1,160,680 subagent tokens, 244 tool calls, 16 min 31 s.
  - Writers ran on `claude-fable-5-1`, verifiers on `claude-opus-5-5`; the `"model"` field
    of each transcript names one model only (writers 44, 57, 41, 29, 44; verifiers 40, 46,
    33, 28, 40).
  - Each writer derived its expected values by hand from the quoted words before running
    the engine, and reported no disagreement with it. Each verifier re-derived the values
    without the writer's derivation, re-ran the harness and tried to find a public input
    for every mutant left unpinned.
  - All five verdicts were `accept` with no must-fix or should-fix defect, so the fix round
    of the script did not run.
- **Applied**, 42 test functions, 71 pytest items:
  - [`test_daily_funnel_boundaries.py`](../../tests/reference/test_daily_funnel_boundaries.py)
    (new, 11 functions): a hand universe of 200 daily bars per instrument under the shipped
    setup file. It pins the universe minimums, breadth's "above SMA50", the sector rule,
    the trend chain, the three consolidation maximums, the accumulation minimum, the pivot
    distance, the setup's validity bounds, a membership known or valid from exactly
    `as_of`, and the cutoff session.
  - `test_daily_funnel_robustness.py` (4) and `test_daily_funnel.py` (1): the four split
    edges of `corporate_action_status` and a display limit of 0.
  - `test_reclaim.py` (3, and four rows in the existing split parametrization) and
    `test_sessions.py` (3): ABOVE at `P − ε` and LOST at `P + ε`, a cutoff equal to the
    snapshot's `as_of`, the split window, the `intervals` block with 5 expected and 4
    available, a zero interval length, a zero-span session, `interval_ended` at its end.
  - `test_core_contracts.py` (5), `test_setup_definition.py` (2),
    `test_daily_features.py` (1): six constructor edges, a window of 1, a validity ending at
    its start, an ATR over two bars.
  - `test_session_calendar_v1_contract.py` (2), `test_revision_selection.py` (4),
    `test_replay.py` (2): the coverage bounds, the session-list and window edges of
    `series.py`, lists of different length in `compare_documents`, a run record finishing at
    its start.
  - `test_results_persistence.py` (4, database-free): every `IN (...)` vocabulary of the
    migrations against the code vocabulary it mirrors, the finality CHECK of 0006 and the
    superseded one of 0005 against `stage6_finality`, and the two hand-listed 0002
    vocabularies against their constructors. Red was shown on scratch copies of the
    migration text.
- **Green.** The same sweep on the changed tree: 105 of 108 KILLED, each former survivor by
  the test that names its edge. With `-x` the raw-close and dollar-volume mutants stop at
  the guard test first; without it their own parametrize rows fail too.
- **Three edges are not pinned**, each confirmed by its verifier:
  - `funnel.py:1140`, `as_of < m.valid_to`: no text says whether a sector binding is still
    valid at the instant `valid_to`. The only `[valid_from, valid_to)` in the repository
    describes the setup's validity. A public input distinguishes the mutant.
  - `series.py:65`, `_revision_order(bar) > _revision_order(current)`: the lead's belief
    that the mutant is equivalent was refuted. Two revisions of one logical key can tie on
    `ready_at`, `received_at` and `content_hash` and differ in `interval_end`, which
    `aggregate_interval` reads; the selection then follows list order in the original and
    in the mutant. No text names a fourth key.
  - `funnel.py:990`, the expiry guard of `_freeze`: unreachable. `cutoff_index` returns the
    last session whose close is not after the cutoff, so the next session's close is always
    after it.
- **Documents.**
  - [`tests/reference/README.md`](../../tests/reference/README.md): one bullet "Comparison
    edges" naming each file's new pins and the three unpinned edges; the
    `test_results_persistence.py` clause says which of its tests need no database.
  - [`docs/design/README.md`](../design/README.md#which-files-to-read-per-area): the new
    file in the funnel row.
  - [`fixtures/demo/README.md`](../../fixtures/demo/README.md): one paragraph saying the
    two neutral closes of `SYN-A1` exercise no transition edge, and where the edges are
    pinned. The comment in `test_syn_a1_reclaims_once_with_the_documented_sequence` says
    the same; no assertion changed.
- **The lead's review** read every diff. Three comments that named the owner or the
  uncommitted assessment as the source now cite this entry. The two mutant groups of the
  edited files were re-run afterwards.
- **ADR:** no section; none of the three triggers applies. **Issues:** none filed or edited.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. Heavy commands ran under `ulimit -u` and `timeout`.

| Command | Exit | Result |
|---|---|---|
| `git rev-parse HEAD`; `git status --short` before the work | 0; 0 | `3d8de6df9beff0d132890dff1398d101e3744cc1`; `docs/worklog.md` modified and the three untracked documents of the reassessment |
| `make -C <repo> LOAD_ENV=: UV=… test` under `ulimit -u 1800` | not captured | `fork failed: resource temporarily unavailable`: the session held 1,902 threads |
| the same under `ulimit -u 4000`, `timeout 600` | 0 | `727 passed, 102 skipped in 53.24s` |
| `uv run --frozen --offline python find_comparisons.py src/swing/calculation/*.py src/swing/replay/*.py src/swing/infrastructure/finality.py` | 0 | 107 specs; `finality.py` has none |
| `run_sweep.py specs_control.json … 2 stop-first test_daily_funnel.py test_daily_funnel_robustness.py` | 0 | `funnel:476 SURVIVED 41 passed`; `funnel:644 KILLED 1 failed, 7 passed` |
| `run_sweep.py specs_all.json sweep_before.jsonl 8 stop-first tests`, `timeout 3000` | 0 | 107 results: 54 KILLED, 53 SURVIVED |
| `run_sweep.py specs_d1.json d1_before.jsonl 1 all tests` | 0 | `result:intervals-swap SURVIVED 727 passed, 102 skipped` |
| `uv run --frozen --offline python decimal_edges.py`; `python3 sql_in_lists.py` | 0; 0 | the five edge quotients exact; 17 lists read |
| Workflow `wf_63d14396-9ea` (task notification); `"model"` counts per transcript | completed; 0 | 10 agents done, 0 errors; one model id per agent |
| `run_sweep.py specs_all_ids.json sweep_after.jsonl 8 stop-first tests`, `timeout 3000` | 0 | 108 results: 105 KILLED, 3 SURVIVED (`funnel:990`, `funnel:1140`, `series:65`, each `798 passed, 102 skipped`) |
| after the comment edits: `run_sweep.py groups/funnel-boundaries.json … 4 all test_daily_funnel_boundaries.py` | 0 | 17 KILLED, `funnel:1140 SURVIVED 25 passed` |
| after the comment edits: `run_sweep.py groups/contracts-setup-features.json … 4 all` on its three files | 0 | 9 of 9 KILLED |
| `make -C <repo> UV=… check`, `timeout 900` | 0 | Ruff `All checks passed!`, `176 files already formatted`, mypy `Success: no issues found in 87 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `make -C <repo> LOAD_ENV=: UV=… test` (no `POSTGRES_*`, the CI form), `timeout 600` | 0 | `798 passed, 102 skipped in 30.37s` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 7ms` |
| `git diff --check`; `git diff --no-index --check /dev/null tests/reference/test_daily_funnel_boundaries.py` | 0; 1 | no whitespace error; nothing printed, exit 1 only because the sides differ |
| trailing-space grep over the new file and the three changed documents | 1 | no match |
| `git diff -- src migrations setups schemas scripts \| wc -l` | 0 | `0` |
| `git diff HEAD \| grep -c 'ponytail:'`; the same count in the new file | 1 (count 0); 1 (count 0) | no marker |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a` | 0 | `db Exited (0) 20 hours ago` |
| `docker compose … up -d --wait --wait-timeout 60 db`; `… ps db` | 0; 0 | `Healthy`; `Up 5 seconds (healthy)` |
| `SWING_REQUIRE_DATABASE=1 make -C <repo> UV=… test`, `timeout 900` | 0 | `900 passed in 116.32s (0:01:56)` |
| `docker exec swing-trade-db-1 psql -U swing -d swing_trade -Atc "select count(*) from pg_database where datname like 'swing_test_%'"` | 0 | `0` |
| `docker compose … stop db`; `… ps -a` | 0; 0 | `db Exited (0) Less than a second ago` |
| After this entry and its row: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; trailing-space grep on this entry and `docs/worklog.md`; the relative-link check (`check_links.py` in the scratchpad) over this entry, `docs/worklog.md`, the two READMEs and `docs/design/README.md` | 0; 0; 1; 1; 0 | the same five lines with `177 files already formatted`; no whitespace error; nothing printed (the sides differ); no match; `97 relative links checked, 0 missing` |

## Not done

- **The three unpinned edges** need words before a test can be written. The membership's
  `valid_to` and the full tie of two revisions are the owner's decisions; the `_freeze`
  guard needs none.
- **The revision tie is a finding, not only a test gap.** With equal order keys and a
  different `interval_end`, `select_bars` follows list order, which the reference of
  `series.py` forbids as a recency rule. The database refuses such a pair
  (`StoredRecordConflict`); the bar-file loader and replay from archived files do not. No
  code changed; a fix is calculation behaviour and needs its own issue.
- **Three error texts understate their check** and were left alone because they are in
  `src/`: "closes before it opens" (`sessions.py:50`, `series.py:31`) and "a setup cannot
  expire before its cutoff" (`funnel.py:991`) are also raised on equality.
- **`claim.review_status`** has no code vocabulary and no contract constructor, so the new
  test pins that its list exists, not its values. `ingestion_attempt.status` and
  `extraction_run.extractor_type` are tied to hand lists and the hand lists to their
  constructors; a third value newly accepted by a constructor would not be detected.
- **The sweep covers inclusivity flips only**, in `calculation/` and `replay/`. Equality
  operators, arithmetic, `min`/`max`, constants, and the modules `runs.py`, `cli.py`,
  `infrastructure/`, `ingestion/`, `reporting/` and `api/` were not mutated.
- **The harness is not versioned**: `mutant_hook.py`, `find_comparisons.py`,
  `run_sweep.py`, the specs and both result files sit in the session scratchpad, as in
  earlier entries.
- **`make web-build`, `make web-test`, `make compose-check`:** not run; no web or Compose
  change.
- **The assessment's other candidate items** (the golden-master re-pin protocol, the #16
  preparation, the pre-feed engine decisions, the small fixes) were not touched.
- **No issue was filed** for this work or for the findings above; each is the owner's call.
- **Commit and push:** on the owner's ask. The tree also holds the uncommitted documents
  of the reassessment entry, which this entry links to.
- **`ponytail:` markers:** none added.
