# 2026-09-13: Issue #5: the offline demo CLI, run persistence and provenance-linked reports

## Work

Plan approved by the owner on 2026-09-13 after an independent Plan-agent review and a refute
workflow (five lenses, each finding adversarially verified, then a completeness critic: 41
findings survived, 6 were refuted, 5 came from the critic; all folded into the plan). Ten owner
decisions, each the recommended option, are recorded in the ADR section of this issue.

Measured before writing code (CPython 3.14 in `.venv`, git on this host, 2026-09-13):

- Baseline, unchanged tree `c8d0ed8`: the fixture's canonical result on the `test_replay.py`
  original path (daily cutoff 2026-08-27T20:05:00Z, stage-6 cutoff 2026-08-28T20:05:00Z) is
  37,439 canonical bytes with sha256 `aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5`;
  60 retained objects resolved; `SYN-A1` RECLAIMED with one event, `SYN-A2` EXPIRED
  `session_ended`.
- The 0001 `feature_value` table cannot hold the engine output: at the fixture daily cutoff the
  60 funnel evaluations carry 287 computed values, 18 (instrument, feature) pairs repeat across
  stages (`feature_value_identity` would collide), and the one UNKNOWN evaluation carries
  computed values (`feature_value_unknown` would refuse them).
- Engine invariants the 0005 CHECKs assume, recorded by a probe plugin over the daily funnel,
  robustness, reclaim, replay and revision-selection tests (104 tests): funnel evaluations are
  `(pass, no reason, nothing missing)` 756 times, `(fail, reason)` 654 times (11 with missing
  names), `(unknown, reason, missing)` 56 times; no PASS carries a reason or a missing name.
  Stage 6 reaches all eleven (state, status, reason) triples of the finality table; a missing
  name appears exactly for `interval_missing` and the UNKNOWN states. `RANK_BEYOND_LIMIT` is
  never emitted.
- `html.escape(..., quote=True)` renders `<script>"'&` as `&lt;script&gt;&quot;&#x27;&amp;`.
- `json.loads` with refusing `parse_float`/`parse_constant` hooks refuses `1.5`, `1e5`, `NaN`
  and `-Infinity`; a 5,000-digit integer is a `ValueError` (the 4,300-digit limit); 200,000
  nested brackets are a `RecursionError`.
- `os.rename` of a directory onto a non-empty directory fails with `OSError` errno 39
  (`Directory not empty`); onto an empty one it succeeds, hence the aside-and-swap writer.
- `uuid.uuid4().hex` is 32 lowercase hex digits.
- git (explicit environment, `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`):
  `rev-parse --verify HEAD` exits 128 in an empty repository and outside any repository;
  `status --porcelain --untracked-files=normal --ignore-submodules=none` prints nothing for a
  clean tree and for an ignored file only, `?? untracked.txt` for an untracked file even with
  `status.showUntrackedFiles=no` in the repository config, and ` M tracked.txt` for a
  modified one.

Implementation, by step of the approved plan, each failing test first:

0. Baseline recorded above on the unchanged tree.
1. Run ids: `contracts.require_run_id` refuses an empty run id or one containing `:`;
   `RunIdentity`, `make_setup_instance` and `make_run_record` apply it, so
   `setup_instance_id = f"{calculation_run_id}:{instrument_id}"` is injective
   (`("run-a:b", "c")` against `("run-a", "b:c")` is refused).
2. Fixture fields: the fixture block gains `cutoff.suggested_reclaim_as_of` and
   `corporate_actions_file` through the generator, the schema, the manifest and the fixture
   README; the manifest hash `de0b542f…` is unchanged.
3. Run defaults: `FixtureRunDefaults` on `LoadedManifest`.
4. Provenance: `swing.infrastructure.provenance` reads git in the package checkout with the
   `GIT_*` environment scrubbed, hashes `uv.lock` with sha256, and mints run ids as `run-` +
   `uuid4().hex`.
5. Expected values, each a concern of its own: `test_cli.py` expects the last migration line
   `0005 run_results applied`; `test_migrations.py` gains `RUN_RESULTS_TABLES` and pins the
   0005 checksum `2905e676…` (re-pinned to `b896bd46…` by the 2026-09-14 review, which added
   `reclaim_evaluation_complete`); `test_core_storage.py`'s ENSURED spec gains `setup_version`.
6. Migration `0005_run_results.sql` (tables `calculation_result`, `funnel_evaluation`,
   `watchlist_row`, `reclaim_evaluation`; `is_final` with a CHECK that a NULL reason cannot
   satisfy; the CHECKs `calculation_run_id_plain` and `setup_instance_join`) and
   `swing.infrastructure.finality` (the eleven-triple table) with
   `swing.infrastructure.results.persist_run`: `setup_version` goes through ENSURED and
   compares `definition_hash` only; a `signal_event` is key-only and a second observation
   reports both triggers.
7. Reporting: `src/swing/reporting/{templates,model,render,artifacts,preview}.py` and
   `src/swing/reporting/CLAUDE.md`; `ReplayOutcome.inputs` is added to the replay contract.
8. Orchestration and CLI: `src/swing/runs.py`; `swing demo`, `swing replay` and
   `swing verify`; `setups.py` wraps schema-load errors.
9. Preview and Makefile: `make demo` (sources `.env` through `LOAD_ENV`) and
   `make report-preview`; the placeholder page reads "No report generated".
10. Measurement, below: no `instrument_ids` filter was added.
11. Documents: root `CLAUDE.md`, the Makefile header comment, `.env.example`, both READMEs,
    design 06, the design README, `docs/development.md` (walkthrough and artifact contract),
    `tests/reference/README.md`, `migrations/README.md`, and the ADR (the #5 section, Deferred,
    the directory-mapping row and paragraph).

Measurement (folded #12 item), in process on the fixture, median of 5 runs:

| Step | Median |
|---|---|
| `resolve_recorded_inputs` (12,613 bars) | 1000 ms |
| `evaluate_daily` | 10.4 ms |
| `select_bars` over all 1,201 minute bars | 0.9 ms |
| `evaluate_reclaim` | 2.2 ms |
| `canonical_result_hash` | 3.1 ms |

The CLI walkthrough, timed in process against a throwaway database, every step exit 0:

| Step | Time |
|---|---|
| `db upgrade` | 0.04 s |
| `demo`, empty database | 3.42 s |
| `demo`, dataset already ingested | 5.24 s (the idempotent ingest compares every row) |
| `replay` | 1.55 s |
| `verify` | 0.01 s |

`select_bars` over every instrument is under 1 ms of a run of a few seconds, so the optional
`instrument_ids` filter of the #12 comment was not added. #6 still verifies the ≤ 10 s target on
its 2 vCPU / 4 GB environment.

Files. New: `migrations/0005_run_results.sql`;
`src/swing/infrastructure/{finality,provenance,results}.py`; `src/swing/reporting/{CLAUDE.md,
artifacts,model,preview,render,templates}.py`; `src/swing/runs.py`;
`tests/reference/test_{artifacts,cli_demo,preview,provenance,reporting,results_persistence,
run_defaults}.py`; this entry. Modified: `.env.example`, `CLAUDE.md`, `Makefile`, `README.md`,
`docs/architecture-decisions.md`, `docs/design/{06-mvp-scope,README}.md`, `docs/development.md`,
`docs/worklog.md`, `fixtures/demo/{README.md,manifest.json}`, `migrations/README.md`,
`schemas/dataset-manifest.schema.json`, `scripts/generate_demo_fixtures.py`,
`src/swing/calculation/{contracts,funnel}.py`, `src/swing/cli.py`,
`src/swing/infrastructure/{database,setups}.py`, `src/swing/ingestion/dataset.py`,
`src/swing/replay/{original,record}.py`, `src/swing/reporting/static/index.html`,
`tests/reference/README.md`, `tests/reference/test_{cli,core_contracts,core_storage,
demo_fixture_manifest,migrations,replay}.py`, `tests/typecheck/trust_boundary.py`.

## Verification (with exit codes)

Tree state for every row below: HEAD `c8d0ed8` plus the #5 changes only (31 modified, 19
untracked files; `git status --short` identical before and after the test run), 2026-09-14,
Compose database `swing-trade-db-1` healthy.

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` | 0 | Ruff "All checks passed!", "141 files already formatted"; mypy "Success: no issues found in 80 source files"; config check "Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s)."; web "All matched files use Prettier code style!" |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` (under `ulimit -u` and `timeout 1200`) | 0 | "678 passed in 80.23s", none skipped |
| `uv lock --check --offline` | 0 | "Resolved 34 packages in 5ms" |
| `git diff --check` | 0 | no output |
| untracked-file scan (trailing whitespace, final newline, blank line at end) over the 19 untracked files | 0 | no hit |
| `make compose-check` | 0 | no output |

`make web-build` and `make web-test` were not run: `web/` is unchanged.

## Not done

- The code review, its fixes and the persistent-DB walkthrough (owner decision 10): done
  on 2026-09-14, recorded in [that day's entry](2026-09-14-issue-5-review-and-fixes.md).
- Commit, push and closing the issue: each waits for the owner.
- #6's ≤ 10 s timing on its 2 vCPU / 4 GB target environment.
