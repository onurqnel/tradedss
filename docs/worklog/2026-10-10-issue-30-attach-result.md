# 2026-10-10: Issue #30: the result attached to its run record in `replay/original.py`, and `persist_run` takes the attached run

## Work

- **Trigger.** M2-15 (#30), the first open work-order row once #29 closed; worked as
  `/work-issue 30`. Read first: the root `CLAUDE.md` and `src/swing/replay/CLAUDE.md` (the one
  touched directory that has one; `src/swing/infrastructure/` has none, root "Instruction
  files"); the issue (no comments); `docs/current-decisions.md` (Deferred, Contracts, Storage,
  Replay and verify, CLI, runs and result persistence); the ADR `decimal-v1` and `utc-v1`
  sections; the "Replay and verify" and "CLI, runs and result persistence" rows of the per-area
  table with their design and README passages; the last two entries (#29 follow-ups C2 and C3).
  No plan file: the issue fit one session. The issue's references were written at `dad6c8b`.
  `results.py`, `original.py` and `record.py` had no diff against it, so today's refusal texts
  are its texts. In `test_results_persistence.py` at HEAD (the file has moved since `dad6c8b`,
  where the five sites were `:684`, `:757`, `:795`, `:823` and `:849`):
  - the five `persist_run` sites were at `:793`, `:866`, `:904`, `:932` and `:958`;
  - `_evaluate` was at `:762`, the stored-row assertion at `:813`;
  - the four mismatch tests were at `:979`–`:1062`.

  The README sentence was at `:300`. The cited ADR sentences have moved by about 94 lines since
  the 2026-10-09 view: `:1112` (`persist_run`), `:1158` (Orchestration), `:422` ("A skip is not
  evidence") and `:1080` (the rejected derivation). No conflict between the issue and the
  design was found.
- **Owner decisions** (2026-10-10, one AskUserQuestion round, the grilling skill loaded; each
  the recommended option):
  1. Open point 1: no `created_at` relation in this ticket; the gap is under Not done.
  2. Open point 2: "attached": `attach_result(record, result, setup, *, finished_at) ->
     AttachedRun`, and `persist_run(connection, *, run)`.
  3. Open point 3: the issue's two presence texts.
  4. The seams. The ten cases call `attach_result` in `test_replay.py`. In
     `test_results_persistence.py`, `_record()` becomes the draft and `_evaluate` returns
     (draft, result); the five sites attach at the hand finish 2026-09-13T12:00:02Z, and the
     stored-row test's comment gains "and the attach". The "Replay and verify" row adds
     `test_results_persistence` to its reference tests, since the issue names the row but not
     the edit.
- **Measured before writing code** (`uv run --frozen --offline python <scratch>/probe30.py`, exit
  0, on the unchanged tree):
  - The import graph. `swing.replay.original` loads 23 `swing` modules, and of `infrastructure`
    only the package and `archive`, never `results`. `archive.py` imports only the standard
    library. A new edge from `results` to `original` therefore closes no cycle.
  - Today's texts. Each case input went through the private check of `results.py`, with the
    record rebuilt around the result's hash as the removed postgres helper did:
    - case 3: "the record names run run-other, the result was evaluated as ['run-original']";
    - case 4: "the setup base_reclaim/v2 (ffaaf7a9…) is not the record's base_reclaim/v1
      (ffaaf7a9…)";
    - case 5: "the result was evaluated on the dataset 0000…, the record names de0b542f…";
    - case 6: "the result was evaluated under the setup other_setup/v1 (ffaaf7a9…), the
      record names base_reclaim/v1 (ffaaf7a9…)", and its `v2` and `"0" * 64` forms;
    - case 7: "the result's daily cutoff 2026-08-26T20:05:00.000000Z is not the record's
      snapshot_as_of 2026-08-27T20:05:00.000000Z";
    - case 8: "the result's stage-6 cutoff 2026-08-28T19:05:00.000000Z is not the record's
      as_of 2026-08-28T20:05:00.000000Z";
    - case 10: "the record's result_hash aaaa… is not the result's canonical hash
      aafd5feb…"; a record naming the baseline is accepted.
  - N1. The stage-6 record with the result stripped of its reclaim is accepted (hash
    `615cc2fc…`). The daily-only record with the stage-6 result is refused on the cutoff ("the
    result's stage-6 cutoff 2026-08-28T20:05:00.000000Z is not the record's as_of
    2026-08-27T20:05:00.000000Z"), so the presence relation must come first. A draft that names
    no hash is refused ("the record's result_hash None is not …").
  - Instants. The finish instant's canonical text is `2026-08-28T20:07:00.000000Z`, and the
    draft's execution document has `finished_at` `None`. `make_run_record` keeps the execution
    object as given: a +02:00 finish stays +02:00, as the same object. So the attach
    normalises with `to_utc_instant`, which gives 20:07 UTC. A naive instant raises
    `TimePolicyError`. A finish 1 µs before the start is a `RecordError` "finished_at must not
    precede started_at"; a finish at the start is accepted.
  - `dataclasses.replace` works on the frozen slotted `SetupDefinition`, `EvaluationResult`
    and `RunExecution`.
- **The change.**
  - `src/swing/replay/original.py`, beside `evaluate_recorded_inputs`:
    - `AttachedRun`, frozen, slotted and final, never serialised: the finished record, the
      result, the setup and the result hash.
    - `attach_result(record, result, setup, *, finished_at)`. Relations 1 to 5 come verbatim
      from the private check of `results.py`. Then the presence relation with the owner's two
      texts, then relation 6, reached only when both sides have a stage-6 part. Then the hash,
      and relation 7 only when the record already names a hash. Last, the record is finished
      through `make_run_record`, with `finished_at` passed through `to_utc_instant`.
    - The new imports (`replace`, `canonical_instant_text`, `to_utc_instant`,
      `make_run_record`) come from modules the file already imported; `datetime` is a new
      standard-library import. The module docstring names the seam.
  - `src/swing/infrastructure/results.py`:
    - `persist_run(connection, *, run: AttachedRun)`; the private check is gone.
    - The transaction, `ensure_setup_version`, the finality, `_triggering_revision`, the
      read-back re-hash and `_insert_run`'s binding are unchanged.
    - Five unused imports were dropped and `AttachedRun` added. A docstring paragraph names the
      refusals left: a setup version known under another definition hash, a stage-6 triple
      outside the finality table, a closing revision that is not exactly one stored row, and a
      stored document that does not re-hash.
  - `src/swing/runs.py`:
    - `_demo` builds the draft once and attaches once, with `attach_result(draft, result,
      setup, finished_at=context.clock())`; the second `make_run_record` is gone.
    - `_evaluate` keeps its `canonical_result_hash` call inside the `CommandError` boundary,
      and `DemoResult.result_hash` keeps that value. The clock is still read twice, for the
      start and the finish, in the same order.
    - The module docstring names the attach; the rest of that paragraph was refilled, with no
      word changed.
  - `src/swing/replay/__init__.py`: `original.py`'s sentence names `attach_result`.
  - `tests/reference/test_replay.py`:
    - the ten cases, twelve items with case 6's three rows;
    - `FINISHED_AT` (20:07Z);
    - `SETUP_DEFINITION_HASH`, the literal `_record` defaulted to, now named once;
    - a `calculation_run_id` parameter of `_record`, defaulting to `run-original`;
    - the `timezone` import.
  - `tests/reference/test_results_persistence.py`:
    - `FINISHED_AT` (12:00:02Z); `_record(run_id)` is the draft (`finished_at` and
      `result_hash` None), and `_evaluate` builds it once and returns (draft, result);
    - each of the five sites attaches and calls `persist_run(connection, run=attached)`,
      without the `moved_record` and `broken_record` rebuilds; the stored-row test's comment
      gains "and the attach";
    - the four mismatch functions and `_refused_before_any_write` are gone, and
      `canonical_result_hash` is no longer imported; `fixture_database` is unchanged.
  - Docs: `tests/reference/README.md`, in the `test_replay.py` passage (the attach cases and
    their expected values) and the `test_results_persistence.py` passage (the refusals moved);
    `docs/design/README.md`, the "Replay and verify" row.
- **Red, then green** (`pytest tests/reference/test_replay.py -q -k attach`, offline). The ten
  cases were written first, and then the seam in three vertical slices:
  - Before any code: exit 2, the collection error `ImportError: cannot import name
    'attach_result' from 'swing.replay.original'`. All ten are red because no public seam
    exists, as the issue states.
  - Slice 1, a seam that only finishes the record: `10 failed, 2 passed`. Cases 1 and 2 are
    green, and each refusal item fails with `DID NOT RAISE <class '…ContractError'>`.
  - Slice 2, relations 1 to 7 moved: `1 failed, 11 passed`. Case 9 still fails with `DID NOT
    RAISE`; that is N1.
  - Slice 3, the presence relation: `12 passed`.
- **The pins.** Cases 3, 6, 7 and 8 pin refusals that `persist_run` made behind PostgreSQL;
  cases 4, 5 and 10 pin relations that existed but were never exercised. A second probe,
  `<scratch>/probe30b.py`, ran the measuring probe's case inputs through `attach_result`.
  Eleven of its fourteen lines are byte-identical to the HEAD probe's: the original hash, cases
  3–8 and both halves of case 10. The other three differ by design: the N1 pair (two lines)
  now gives the owner's two texts, and the draft that names no hash now attaches and finishes
  (`aafd5feb…`).
- **Mutants** (`<scratch>/mutants30/run_mutants30.py cases`: an import hook compiles
  `swing.replay.original` with one anchor replaced; twelve mutants over the ten cases). Every
  pytest exit is 1, every liveness marker was written, and there was no `SyntaxError`.
  - Each of relations 1–7 and both N1 branches, disabled alone, fails exactly its own case:
    case 6's three items for relation 4, and case 9 for either N1 branch.
  - The control, relation 7 applied to every record, fails cases 1 and 2.
  - A finish not passed through `to_utc_instant` fails only case 2's UTC assertion.
  - A finished record without the hash fails case 1.

  The same twelve outcomes were seen again after the review's edits.
- **The acceptance criteria, read against the result.**
  - The ten cases pass in `make LOAD_ENV=: test` with no `POSTGRES_*` variable and none
    skipped: `937 passed, 99 skipped`, against HEAD's 925 and 105. The 99 are the `postgres`
    tests, six fewer.
  - The four mismatch functions and `_refused_before_any_write` are gone, and the issue's grep
    for the private check's name over `src tests` prints nothing (written here as
    `_checked_result_has[h]`, so that a grep over `docs` cannot match this quote).
  - `persist_run`'s only inputs are the connection and the attached value. The relation texts
    are those of HEAD, and so of `dad6c8b`, as the second probe shows.
  - `_demo` builds the record once and attaches once. One `make_run_record(` call remains in
    `runs.py` (`:263`, the draft) and one in the persistence tests (`:751`, `_record`);
    `canonical_result_hash` remains there only as the SQL column name. `fixture_database` is
    unchanged. `test_cli_demo.py` passes unedited with the database; it asserts `run.json`'s
    `run-record-v3` and `BASELINE_RESULT_HASH`.
  - With the Compose database, `SWING_REQUIRE_DATABASE=1 make test` gives `1036 passed`. The
    persistence assertions are unedited, among them the stored 12:00:00Z/12:00:02Z, one event
    per key, no row after the mid-way failure and the approval rule. `test_cli_demo.py` and
    `test_mvp_acceptance.py` pass unchanged.
  - These files have no diff: `golden_master.py` (`aafd5feb…eaca5`), `replay/record.py`
    (run-record-v3 and `make_run_record`), `calculation/` (`RunIdentity`, canonical-output-v1),
    `migrations/` and `reporting/`.
  - In `test_replay.py`, `CONFIGURATION_BYTES` and `CONFIGURATION_HASH` are untouched. No
    artifact gains a key.
  - The two import-scan tests pass unedited, `grep -rn 'import _' tests --include='*.py'`
    prints nothing, and `docs/architecture-decisions.md` is unchanged.
- **Review against the issue** (`mattpocock-skills:code-review`). Two read-only subagents ran it.
  Spec was the issue body (no comments) with the owner's round. Standards were the root and
  `replay` `CLAUDE.md` files with decimal-v1 and utc-v1. The diff was `git diff HEAD`, with no
  untracked file then.
  - Both found the worklog entry missing: this entry and its row.
  - Spec found nothing implemented wrong. It diffed the moved relations against `dad6c8b`:
    only the two presence raises and relation 7's `is not None` guard are new.
  - Taken:
    - The README sentence now names this entry. It says the cases match the case literal
      each refusal must name, where it had called the texts themselves the expected values.
    - Case 2's offset assertion also pins the instant (20:07Z), not only the zone.
    - The attached-run locals are named `attached`, in `runs.py` and the tests; the
      `persist_run` keyword stays `run`, the owner's choice.
    - Case 9's locals are `stripped` and `daily_record`, and case 10's is `draft`.
  - The rest is under Not done.
- **Records.**
  - No dated ADR section: no trigger applies, as the issue's definition of done states.
  - `docs/current-decisions.md` is unchanged; its "Results" and "Runs" bullets stay true.
  - `docs/design/06-mvp-scope.md`'s M2-15 row stayed `open` until the close-out (part B of
    Review 2), which set it to `closed`.
  - `docs/design/README.md` has 15,213 characters (15,187 at HEAD). The 15,000-character limit
    of its opening paragraph is the design files' (01–07), and no check enforces one for the
    index.
  - This entry and its row.

- **Review 2 (2026-10-10, the owner's review prompt).** Another session ran
  `~/.claude/plans/issue-30-review-prompt.md` on this tree. The prompt's step-0 hashes held at its
  start and before every recorded run, at `0c644f3`. With 7.7 GB of memory available it ran the
  built-in `/code-review max`; the skill's fork returned before its lead phase, so the session
  ran the lead phase itself over the ten finders' reports (eleven candidates after deduping,
  none a wrong result on the path `_demo`, `attach_result`, `persist_run`). Its own evidence, one
  heavy run at a time, HEAD's code from a detached worktree, all before the fixes:
  - **`attach_result` against HEAD's private check.** 277 hand-edited states built from
    `test_replay.py`'s fixtures (the run id changed on the snapshot, the reclaim, both, or the
    record; each field of the setup's triple and of the snapshot's; the record's setup hash; the
    snapshot's dataset hash; each cutoff moved by ±1 µs or rendered at +02:00, on the result
    and on the record; the reclaim stripped; the record made daily-only; and every pair of
    these), each under three record hashes (none, the result's own, another): 832 lines, 765
    identical in exception type and text or in the accepted hash. The 67 that differ are
    exactly the two expected classes: 51 lines where the tree gives one of the owner's two
    presence texts (both directions, before any cutoff text; HEAD accepts the stripped result,
    refuses it on the hash, or gives the stage-6 cutoff text) and 16 drafts naming no hash,
    which HEAD refuses and the tree attaches. On every accepted state HEAD's hash equals
    `AttachedRun.result_hash` and the finished record's `result_hash`, and the finished
    document differs from the draft's only in `execution.finished_at` and `result_hash`.
  - **The demo path.** One demo set at HEAD (the worktree's `src`) and one on the tree, each on
    a throwaway database: `result.json` (37,439 bytes) and `setup.json` byte-identical,
    `result.json` hashing to `aafd5feb…eaca5`; `run.json` differs only in the run id, the two
    clock fields, the manifest hash and the dirty flag; `report.json` and `report.html` only in
    the 22 `code_revision_dirty` cells once the run id, the clock and the manifest hash are
    masked; both `finished_at` set and not before `started_at`.
  - **The attach refusal inside the demo.** `run_demo` with a clock that runs backwards
    (12:00:00Z, then 11:59:59Z) raises `RecordError` "finished_at must not precede started_at"
    out of `run_demo`: no `--output` directory remains, `calculation_run` holds no row for the
    minted id, the ingested rows stay (`bar_revision` 0 before, 12,613 after), and both clock
    readings were consumed.
  - **Mutants at the call sites.** `finished_at=context.clock()` → `finished_at=started_at` in
    `_demo` survives the offline suite and the 100 postgres tests (the demo's finish instant is
    unpinned; for #32). `record = attached.record` → `record = draft` survives offline and is
    killed with the database: the demo fixture's replay of its set exits 1, 18 errors and 4
    failures. `run.result_hash` → `run.record.result_hash` in `persist_run` survives, equivalent
    after the attach. The presence pair moved below the relation-6 block is killed by case 9
    alone. The twelve kept mutants over the whole non-database suite each fail exactly their
    own case and nothing else.
  - **The record.** A fact-check agent over the logs found six precision points, all taken
    above: eleven probe lines identical and three differing (not twelve and two); `datetime` a
    new import; the persistence-test line numbers labelled as HEAD's; two Verification rows
    holding the `ponytail:` string; `None` for `null`; the worklog row's link text aligned with
    the title.
  - **The adapter's docstring and the import direction.** The refusals paragraph of `results.py`
    named four of its five refusal paths; `_store_event`'s concurrent-delete guard is now
    named. A fresh interpreter importing `swing.infrastructure.results` loads
    `swing.replay.original` (27 `swing` modules); importing the latter never loads the adapter
    (23 modules; of `infrastructure` only the package and `archive`).
  - **Findings and choices.** The owner's round took: the six record points; a clause in
    `attach_result`'s docstring (a naive `finished_at` is a `TimePolicyError`, utc-v1; the
    behaviour is pre-existing on the demo path and the issue's direction); the adapter's fifth
    refusal named; two Not done bullets (the silent re-finish, the untested finality refusal
    path); case 2's +02:00 assertion kept (C1); an issue draft for the `created_at` relation
    (C2, `~/.claude/plans/issue-draft-created-at-relation.md`, framed with the other fields the
    producer derives from the record and the seam never compares: the feed, the price basis,
    the policy versions); the close-out (part B); and the review cleanups after it as their own
    change (C4: a `STARTED_AT` constant, an `_attach` helper, another keyword than `run`,
    `AttachedRun.result_hash` dropped). Noted for #31: `make_run_record` keeps `started_at` as
    given while the attach normalises `finished_at`; for #32: the demo's `finished_at` and its
    refusal path are unpinned.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`. Every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…` under `timeout`, with `PYTEST_ADDOPTS` unset and `ulimit -u` set to the measured thread count
(1,526 to 1,638) plus 1,000. No `POSTGRES_*` variable was set in the shell, and `.env` was
sourced only inside make's recipe. The Compose database was found stopped; it was started for
the database runs and stopped again after the last one. Scratch paths are `<scratch>`.

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python <scratch>/probe30.py` | 0 | as listed under "Measured before writing code" |
| the ten cases before the seam (`pytest tests/reference/test_replay.py -q -k attach`) | 2 | `ERROR collecting tests/reference/test_replay.py`: `ImportError: cannot import name 'attach_result' from 'swing.replay.original'`; `1 error in 0.39s` |
| slice 1, the finishing-only seam | 1 | `10 failed, 2 passed, 53 deselected in 1.90s`; each refusal item `Failed: DID NOT RAISE <class 'swing.calculation.contracts.ContractError'>` |
| slice 2, relations 1 to 7 moved | 1 | `1 failed, 11 passed, 53 deselected in 1.02s` (case 9, `DID NOT RAISE`) |
| slice 3, the presence relation | 0 | `12 passed, 53 deselected in 1.81s` |
| `ruff format --check` on the six touched Python files; `ruff check src tests`; `mypy` | 0; 1; 0 | `6 files already formatted`; one E501 at `runs.py:15` (the docstring line, then refilled); `Success: no issues found in 87 source files` |
| `make … check` | 0 | `All checks passed!`, `207 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` (the CI form) | 0 | `937 passed, 99 skipped in 34.14s` (HEAD: 925 passed, 105 skipped) |
| the greps: the private check's name in `src tests`; `import _` in `tests`; `make_run_record(` in `runs.py`; `make_run_record(` and `canonical_result_hash` in the persistence tests | 1; 1; 0; 0 | no output; no output; `:263` only (the draft); `:751` (`_record`) and `:807` (the SQL column) only |
| `git diff --quiet HEAD --` the ADR, `current-decisions.md`, `golden_master.py`, `replay/record.py`, `calculation/`, `migrations/`, `reporting/`, `test_reporting.py`, `test_cli_demo.py`, `test_mvp_acceptance.py`, `conftest.py` | 0 | no diff |
| `uv run --frozen --offline python <scratch>/probe30b.py`; `diff` of its case lines against `probe30.py`'s | 0; 1 | eleven lines identical; three differ, the N1 pair and the no-hash draft, as listed under "The pins" |
| `python3 <scratch>/mutants30/run_mutants30.py cases` (twelve mutants) | 0 | each pytest exit 1, each marker written, no `SyntaxError`; the failing tests as listed under "Mutants" |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0; 0 | `Exited (0) 50 minutes ago`; `Container swing-trade-db-1 Healthy`; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted after | 0; 0 | `1036 passed in 118.18s (0:01:58)`, no skip; `0` |
| `uv … lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 0.48ms`; no output |
| the review (`mattpocock-skills:code-review`, two read-only subagents) | – | Standards: one hard finding (no worklog entry yet) and judgement calls; Spec: nothing implemented wrong, the worklog and the README citation missing |
| after the review's edits: `make … check`; `make … LOAD_ENV=: test` | 0; 0 | the same four lines; `937 passed, 99 skipped in 33.43s` |
| after them: `run_mutants30.py cases` | 0 | the same twelve outcomes |
| after them: `uv … lock --check --offline`; `git diff --check`; the two acceptance greps; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1 and 1; 1 | `Resolved 34 packages in 0.59ms`; no output; no output; `0` |
| after them: `swing_test_%` counted; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); counted after | 0; 0; 0 | `0`; `1036 passed in 115.08s (0:01:55)`; `0` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after the building session's last edit of this entry, that row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; the private check's name grepped as the issue writes it over `src tests` and as `_checked_result_has[h]` over `src tests docs`; `grep -rn 'import _' tests --include='*.py'`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 1 and 1; 1; 1 | `All checks passed!`, `208 files already formatted` (ruff's count includes this entry), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); no output either way; no output; `0` |
| Review 2: step 0 (`git rev-parse HEAD origin/main`, `git status --short`, the four hashes); `free -m`; `gh repo view --json visibility` | 0; 0; 0 | `0c644f3` both; the ten files; every hash as the prompt states; 7,681 MB available; `PRIVATE` |
| Review 2: the built-in `/code-review max` on the tree | – | the fork returned before its lead phase; ten finder angles reported; the lead phase run by the reviewing session; no correctness defect |
| Review 2: `MODE=head PYTHONPATH=<scratch>/wt-head/src .venv/bin/python <scratch>/diff30.py`; the same with `MODE=tree` from the repo; `python3 <scratch>/compare30.py` | 0; 0; 0 | `swing` from the worktree, then from the repo; 832 lines each; 765 identical, 51 N1 texts, 16 no-hash drafts, 0 check failures, 0 unexpected |
| Review 2: `<scratch>/test_demo30.py` through `SWING_REQUIRE_DATABASE=1 make … test` with `PYTEST_ADDOPTS` naming it (the tree: the demo set, then the backwards clock alone; HEAD: `PYTHONPATH=<scratch>/wt-head/src`, the demo set); `swing_test_%` counted after each | 2, then 0; 0; 0 | the first tree run failed on the scratch test's own shared-database count and was rerun with one database per test: `1 passed`; `1 passed` at HEAD, `swing` from the worktree; `0` |
| Review 2: `python3 <scratch>/compare_sets30.py <head> <tree>`; the substring-masked comparison | 1; 0 | `result.json` and `setup.json` identical, the baseline hash; the first mask was narrower than #29's (six cells embedding the run id), the second leaves the 22 `code_revision_dirty` cells and 22 `<td>` pairs |
| Review 2: the kept `issue-30-probe30.py` against the worktree and `issue-30-probe30b.py` on the tree; `diff` of their `[2]` lines | 0; 0; 1 | the values recorded above; 11 lines identical, 3 differ |
| Review 2, before the fixes: `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `make … check`; `uv … lock --check --offline`; `git diff --check`; `swing_test_%` counted | 0; 0; 0; 0; 0; 0 | `937 passed, 99 skipped in 35.24s`; `1036 passed in 118.50s`; the same four lines; `Resolved 34 packages in 0.46ms`; no output; `0` |
| Review 2: `run_mutants30.py cases`; `run_callsite30.py cases A_presence_after_cutoff`; `run_callsite30.py suite`; `run_callsite30.py db D_finish_is_start D_record_is_draft` (the postgres-marked tests through `make … test`); `run_mutants30.py suite`; `swing_test_%` counted | 0; 0; 0; 0; 0; 0 | the twelve outcomes as under "Mutants"; the reorder killed by case 9; pytest exits 0, 0, 0, 1 over the suite; 0 and 2 with the database; the twelve each fail their own case over the suite; every marker written, no `SyntaxError`; `0` |
| Review 2: `pytest … -k imports_no_network` over `test_reporting.py` and `test_replay.py` | 0 | `3 passed, 84 deselected` (the two tests and one more the `-k` selects) |
| Review 2: the fact-check agent over the logs | – | six precision points, all taken |
| Review 2, after the fixes (two docstring clauses, this entry): `make … check`; `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0; 0 | the same four lines; `937 passed, 99 skipped in 30.11s`; `1036 passed in 120.34s (0:02:00)`; `0`; `Resolved 34 packages in 0.60ms`; no output |
| Review 2, after its last edit of this entry before the commits, that row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; the private check's name grepped as the issue writes it over `src tests` and as `_checked_result_has[h]` over `src tests docs`; `grep -rn 'import _' tests --include='*.py'`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 1 and 1; 1; 1 | `All checks passed!`, `208 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); no output either way; no output; `0` |

| Part B, the close-out (the reviewing session, on the owner's yes): `git fetch origin`; `git rev-parse HEAD origin/main` | 0; 0 | nothing fetched; `0c644f3` both |
| `git commit` of the four `src/` files, the two test files and `tests/reference/README.md`; `git commit` of `docs/design/README.md`, this entry and `docs/worklog.md` | 0; 0 | `5f1121f` "Attach the result to its run record before persist_run stores it (issue #30)"; `fc266d8` "Record issue #30: the per-area row and the worklog entry" |
| `git push origin main`; `gh run watch 38082910253 --exit-status`; `gh run view 38082910253 --json status,conclusion,headSha`; `gh run view 38082910253 --log` | 0; 0; 0; 0 | `0c644f3..fc266d8`; `completed`, `success`, `fc266d8…`; `All checks passed!`, `937 passed, 99 skipped in 56.79s` |
| `gh repo view --json visibility`; the hygiene grep over the close comment; `gh issue close 30 --reason completed --comment …`; `gh issue view 30 --json state,stateReason,closedAt,comments`; `gh api graphql` (`issueDependenciesSummary` of #31) | 0; 1; 0; 0; 0 | `PRIVATE`; no output; closed; `CLOSED`, `COMPLETED`, `2026-10-10T20:15:46Z`, one comment (`issuecomment-6101747791`); `blockedBy` 0 of `totalBlockedBy` 1 (the header of `gh issue view 31` still lists `#30`) |
| `docs/design/06-mvp-scope.md`: the M2-15 row `open` → `closed`; characters counted | 0 | 14,521 characters; M2-16 (#31) is the next open row |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the same four lines; no output; nothing printed (the two sides differ) |

## Not done

- **The `created_at` relation** (open point 1, not in this ticket by the owner's decision).
  `persist_run` writes the snapshot's `created_at` as `signal_event.created_at` and each setup
  instance's own `created_at`, and `execution.started_at` as `calculation_run.started_at`;
  nothing compares them. `runs._demo` makes them equal by handing `started_at` to the
  `RunIdentity`. Whether that is a rule is the owner's; Review 2 found the same for the feed, the
  price basis and the policy versions, which the producer derives from the record and the seam
  never compares, and the owner chose an issue draft for all of them
  (`~/.claude/plans/issue-draft-created-at-relation.md`, unfiled).
- **Ticket 07b (#31)**, out of scope here: the draft constructor in `replay/record.py`, which
  rebases `runs._demo` and `test_results_persistence._record` onto the attach call. The
  fifteen-keyword `make_calculation_run_manifest` call stays in `_demo` until then.
- **A caller can build `AttachedRun` directly or `replace()` it past the check**; `RunRecord`
  has the same property. No test exercises that, as the issue directs.
- **A finished record re-attaches silently.** `attach_result` reads nothing from
  `execution.finished_at`, so a record that already carries a finish and the hash of the same
  result is finished again with the new instant and no refusal. The issue set an "already
  finished" refusal aside, and no production caller does this (`_demo` attaches a draft).
- **The finality refusal through `persist_run` has no test.** The six deleted postgres cases
  were the only tests of a `persist_run` refusal raised before its transaction;
  `stage6_finality`'s `ContractError` for a triple outside the finality table is reached
  through `persist_run` by no test, and the engine cannot produce such a triple since #27.
  Pre-existing for that refusal.
- **Case 2's +02:00 assertion goes beyond the issue's case list.** It follows the issue's
  direction (`finished_at` through `to_utc_instant`) and utc-v1, and by the mutants it is the
  only test that pins that call. The owner may drop it.
- **Review suggestions deferred to their own change** (judgement calls here; the owner's part-A
  round took them as C4, after #30's commits):
  - an `_attach` helper for the repeated `attach_result(…, finished_at=FINISHED_AT)` calls:
    the tests call the seam under test directly, as the file's other tests do;
  - another name for `persist_run`'s `run` keyword beside `RunIdentity`'s `run=`: the owner
    chose `persist_run(connection, *, run)`, so only the locals were renamed;
  - `AttachedRun.result_hash` beside `record.result_hash`: the issue's direction holds the
    hash, and it gives `persist_run` a `str`;
  - `original.py` holding a write-path seam, and `results.py` importing it: the issue chose
    this home and accepted the import direction (its N2); a guard test is out of scope.
- **Pre-existing, outside #30:** no test asserts the finish instant in the demo's `run.json`,
  which runs on the real clock, and none exercises the attach refusal inside the demo (Review 2
  did it once, as evidence); both for #32. `make_run_record` keeps `started_at` as the caller
  gave it while the attach normalises `finished_at`; `record.py` is frozen here, for #31.
- **The owner's steps** are done: `5f1121f` and `fc266d8` pushed, CI run 38082910253 green,
  #30 closed (`issuecomment-6101747791`), the M2-15 row closed. This entry's close-out rows
  and the row edit are committed after them as "Record the push, CI run and close of issue
  #30"; that commit's own push and CI run are recorded in the next entry, the C4 cleanups.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **`ponytail:` markers**: none added. `git diff HEAD | grep -c 'ponytail:'` prints `0`; in
  this untracked entry the string appears only in this bullet and the Verification rows that
  record the search.
- **`docs/agents/issue-tracker.md`**, which the code-review skill looks for, does not exist; the
  tracker is GitHub through `gh`, as `/work-issue` says (unchanged practice).
