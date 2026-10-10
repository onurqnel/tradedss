# 2026-10-10: Issue #29: `ingest_dataset` takes the loaded manifest, `swing ingest` refuses a faulty manifest before connecting, the note projection is public

## Work

- **Trigger.** M2-14 (#29), the first open work-order row once #28 closed; worked as
  `/work-issue 29`. Read first: the root `CLAUDE.md` and the directory files of `ingestion`
  (the one touched directory that has one), `reporting`, `replay`, `calculation` and `api`; the
  issue (no comments); `docs/current-decisions.md` (Deferred, Market-data ingestion, Untrusted
  text and claims, Synthetic demo dataset, Replay and verify, CLI, runs and result persistence,
  Reporting and artifacts); the ADR `decimal-v1` and `utc-v1` sections; the "Market-data
  ingestion" and "CLI, runs and result persistence" rows of the per-area table; the last two
  entries (#35, #28). No plan file: the issue fit one session. The issue's code and test line
  references, written at `dad6c8b`, still hold at `167c376` except in
  `test_results_persistence.py` (`fixture_database` is now `:705`, `_record`'s load `:719`) and
  the README "Run inputs" bullet (now `:275`); its ADR references have moved by 94 lines since the
  standing sections went to the view on 2026-10-09 ("#5 reuses `ingest_dataset`" is
  `docs/architecture-decisions.md:507`, "One error boundary per command" `:902-905`, the
  run-defaults sentence `:1155`). No conflict between the issue and the design was found.
- **Owner decisions (2026-10-10, one AskUserQuestion round, the grilling skill loaded; each the
  recommended option).** (1) Open point 1: N1 and N2 go into `tests/reference/test_run_defaults.py`,
  which joins the "CLI, runs and result persistence" row. (2) Open point 2: a manifest refused
  before connecting prints the existing single `swing:` line; `main` gets no new handler. (3) The
  seams as the issue directs: C1 at `swing.cli.main` with probe settings and `psycopg.connect`
  replaced by a function raising `AssertionError`; N1 and N2 at the public `swing.runs.note_input`,
  renamed from `_note_input` before the tests were written, so both are pins; the 20
  `ingest_dataset` calls of `test_fixture_ingestion.py` through one module helper `_ingest` that
  loads inside each `pytest.raises` block; `fixture_database` loads once.
- **Measured before writing code** (`uv run --frozen --offline python <scratch>/probe29.py`, exit
  0, at `167c376` with the unchanged tree): with every `io.open` logged, `load_manifest` opens
  exactly `fixtures/demo/manifest.json` and `schemas/dataset-manifest.schema.json`; its one
  `read_bytes` is on `path` (`dataset.py:225`), and the inputs are read later by
  `_read_and_check_inputs` (`:698`). A directory holding only a copy of the manifest loads
  (`de0b542f…50b8`); with `feed` set to `other-feed` and the shipped hash kept, the load refuses
  with "manifest `<tmp>/manifest.json` declares manifest_hash de0b542f… but its hashed fields
  give a0f31bf1…". `RawArchive(root)` creates no directory. `sha256sum fixtures/demo/text/note-0001.md`
  prints `8c203c156360b5dc78712f81b4e8f3e19ee28160c0bc9f22ad5d9d8fdf59d1dd`; read as UTF-8 the
  note has `len(text) == 759` and `text[113:121] == 'about 3%'`.
  `datetime.fromisoformat("2026-08-27T21:10:00-04:00") == datetime(2026, 8, 28, 1, 10,
  tzinfo=UTC)` is `True`, and so is the 21:12 to 01:12 pair. `git log --oneline -S "_note_input"
  -- src/swing/runs.py` prints only `b304e57`. N1's other values, read with the plain `json`
  module: `owner-notes`, `Owner notes`, display `true`, `note-0001-r1`, published 01:10Z and
  ready 01:12Z (`fixture.text`), the claim input ready 01:13Z (`fixture.inputs`), the run
  finished 01:13Z by extractor `fixture`, and the claim file's literal.
- **The change.**
  - `src/swing/ingestion/dataset.py`: `ingest_dataset(connection, archive, loaded:
    LoadedManifest, *, schema_dir)` takes the loaded manifest where it took `manifest_path`, and
    its own `load_manifest` call is gone. The database-schema check, the registered-identity
    check, the claim-schema load (still through `schema_dir`) and the byte checks run as before,
    ahead of any write. A one-line docstring states the precondition. The module docstring names
    `load_manifest` as where the manifest is validated (it reads none of the inputs) and says that
    `ingest_dataset` takes the loaded manifest; the paragraph was refilled.
  - `src/swing/cli.py`: `_ingest` reads the settings, then loads the manifest, then builds the
    archive and connects. A missing `POSTGRES_*` variable still exits 2 first; a manifest fault is
    the same `IngestionError`, exit 1, one `swing:` line.
  - `src/swing/runs.py`: `_demo` hands `loaded` to `ingest_dataset`, so a demo loads the manifest
    once. `_note_input` became the public `note_input(loaded, archive, *, schema_dir) -> NoteInput`.
    It indexes the note and claim inputs directly by `loaded.text.note_ref` and `claim_ref` and
    reads `claim_ready_at` from `loaded.receipts[text.claim_ref].ready_at`; the `refs.get` and
    `None` branches are gone. Its docstring names the invariant it relies on (`load_manifest` binds
    exactly one note and one claim) and leaves the revision-id and run-id cross-checks to
    ingestion. The `CommandError` boundary, both archive reads, the claim validation and every
    `NoteInput` field value are unchanged.
  - Tests: `test_cli.py` gains C1, `test_ingest_refuses_a_faulty_manifest_before_connecting`
    (with a module-level `import json`). `test_run_defaults.py` gains N1,
    `test_the_note_facts_come_from_the_loaded_manifest_and_the_archive`, and N2,
    `test_a_note_missing_from_the_archive_cannot_be_rendered`, plus a docstring paragraph and the
    `NOTE_SHA256` literal. In `test_fixture_ingestion.py` the 20 `ingest_dataset` calls became
    `_ingest` calls, a module helper that loads and then ingests; no assertion was edited.
    `fixture_database` in `test_results_persistence.py` loads once and passes the loaded manifest.
  - Docs: `tests/reference/README.md` (the `test_cli.py` bullet; the `test_run_defaults.py` entry
    of the "Run inputs" bullet) and `docs/design/README.md` (`test_run_defaults` in the CLI row).
- **Red, then green; the pins.** C1 ran first, against the unchanged tree: exit 1, `AssertionError:
  psycopg.connect was called`, raised under `cli._ingest`'s `with connect(settings)` (`cli.py:289`
  at HEAD) and escaping `main`. After the `dataset`, `cli` and `runs` change it passed. N1 and N2
  were written after the rename of `_note_input` (two lines: the definition and the call), so
  they ran against the old body: green, `2 passed`. They were green again after the body edits,
  with no assertion changed. The review then moved `schema_dir` to keyword-only, which changed
  the two calls, not the assertions. C1's last assertion, that `<tmp>/raw` does not exist,
  holds in either order, because the archive creates its root only on a store (measured
  above); the patched `psycopg.connect` decides red and green.
- **The acceptance criteria, read against the result.**
  - `grep -n "load_manifest(" src/swing/ingestion/dataset.py` prints only the definition;
    `src/swing/runs.py` prints one call.
  - The four `ingest_dataset` calls in `src` and `tests` (cli, runs, `_ingest`,
    `fixture_database`) all pass `loaded`.
  - The dead-branch grep, `grep -rn "_note_input[(]" src tests docs` (the issue's pattern,
    written so that it does not match its own quote here; see Review 2) and
    `grep -rn "import _" tests --include='*.py'` print nothing.
  - Which of `test_fixture_ingestion.py`'s eight refusals the load raises
    (`<scratch>/probe29b.py`): the stale hash and the six metadata faults are refused by
    `load_manifest`. The bytes mismatch, both registered-identity copies, the non-UTF-8 note and
    the schema directory holding only the manifest schema all load cleanly, so they still fail
    inside `ingest_dataset`. The two-note copy is refused by the load, but on its hash; see
    Not done.
  - The tests the issue names as unedited are unedited and green, among them
    `test_cli.py::test_a_manifest_or_schema_fault_exits_one_naming_it`, whose storage-right case
    is now refused before the connection and whose local `import json` stays beside the new
    module-level one.
  - `test_cli_demo.py::test_demo_replay_and_verify_reproduce_the_fixture_end_to_end` still
    asserts `equal: canonical-output-v1 aafd5feb…eaca5` and the shown source note.
    `golden_master.py`, `fixtures/`, `migrations/`, `schemas/`, `reporting/`, `calculation/` and
    `replay/` have no diff.
  - The ADR sentences "#5 reuses `swing.ingestion.dataset.ingest_dataset`" and "`load_manifest`
    and `ingest_dataset` turn … failures into an `IngestionError`" stay true, and so does
    `docs/development.md:118`.
- **Review against the issue** (`mattpocock-skills:code-review`, two read-only subagents; the issue
  body as the spec; the root and `ingestion` `CLAUDE.md` files and decimal-v1 and utc-v1 as the
  standards; the diff `git diff HEAD`, with no untracked file then).
  - Spec: nothing missing and no scope creep.
  - Standards: no hard violation; N1's literals were re-checked by hand.
  - Taken: "checks the schema" in the module docstring now reads "checks the database schema", so
    it cannot be taken for a second manifest-schema check. `note_input`'s docstring leaves the
    claim's revision-id and run-id cross-checks to ingestion. `note_input` takes `schema_dir`
    keyword-only, as `load_manifest`, `ingest_dataset`, `load_setup_file` and `load_calendar_file`
    do. C1's probe password is `not-a-real-secret`, the file's spelling for tests that do not
    assert the secret's absence.
  - The rest is under Not done.
- **Records.** No dated ADR section: no trigger applies, as the issue's definition of done
  states. So `docs/current-decisions.md` is unchanged; its "File-only" and "Errors" bullets stay
  true. `docs/design/06-mvp-scope.md`'s M2-14 row stays `open` until the owner closes #29. This
  entry and its row.
- **Review 2 (2026-10-10, the owner's review prompt).** Another session ran
  `~/.claude/plans/issue-29-review-prompt.md` on this tree. The prompt's step-0 hashes held at its
  start, at `f9c635c`; seconds later another session pushed `370b7c6` (the #16 entry's push and
  CI record, touching only that entry), and the same hashes, retaken against it, held. With
  6.4 GB of memory available it ran the built-in `/code-review max` (ten finder angles, six
  verifiers, one gap sweep), which finished and reported 13 findings. Its own evidence, one heavy
  run at a time, HEAD's code from `git show HEAD:` or a detached worktree, all before the fixes:
  - **The projection is unchanged on every admitted state.** HEAD's `runs.py`, loaded under
    another module name beside the tree's, against `note_input` on 901 states: four manifests
    `load_manifest` admits (the demo; one input dropped; the version bumped; a non-UTF-8 note;
    each rehashed), each with 13 note or claim contents (as shipped; a claim that is not JSON,
    outside the schema, with an extra field, with its span moved inside the note, past its end
    or reversed, with another revision or run id, not UTF-8, an array; a non-UTF-8 or an empty
    note), six archives (complete; without the note; without the claim; empty; the note or the
    claim rewritten under its name) and three schema directories (the shipped one; without the
    claim schema; a claim schema `{"type": 5}`), plus a claim nested 100,000 deep. There are 0
    differences of value or of exception type and text: 12 `NoteInput`s, 828 `CommandError`s, 30
    `FileNotFoundError`s, 30 `SchemaError`s and one `RecursionError` on both sides. A claim with
    another revision or run id gives the same `NoteInput` on both sides, as the docstring says.
    Outside the contract, a hand-built `LoadedManifest` whose note or claim ref is no input now
    gets `KeyError` (HEAD: `None`, or a note without its claim), as the issue intends; the
    docstring names the invariant, so no sentence was added for it.
  - **What the new tests pin.** 16 in-memory mutants of `note_input` and `cli._ingest`, each run
    over C1, N1 and N2, every liveness marker written. N1 kills the claim readiness read from
    `text.ready_at`, the swapped note and claim refs, `published_at` from `received_at` and
    `extractor_type` from `schema_version`; N2 kills the dropped `CommandError` boundary; C1
    kills the load moved inside `with connect(...)`. Ten survive C1, N1, N2 and the whole
    non-database suite (`919 passed, 105 skipped` each): the archive built above the load
    (harmless: `RawArchive` writes nothing before a store); the manifest loaded before the
    settings; a missing note read as empty text; the note decoded with replacement characters;
    and six field swaps the fixture cannot tell apart because its instants coincide
    (`note_ready_at` from the revision's `received_at`, `rights_display` from `rights_storage`,
    `extraction_finished_at` from `started_at`, `claim_ready_at` from the claim input's
    `received_at` or from the run's `finished_at`, `published_at` from the claim's). Every
    survivor but the archive swap fails its own scratch hand case, green unmutated.
  - **The order of `swing ingest`.** Offline, with probe settings and `swing.cli.connect`
    patched: an absent manifest and a schema directory without the manifest schema exit 1
    naming the file and never connect; a directory holding only the manifest schema reaches the
    connection; a refused storage right exits 1 before it; unconfigured, an absent manifest
    exits 2.
  - **The report bytes.** One demo set at HEAD (the worktree's `src`) and one on the tree, each on
    a throwaway database: `result.json` and `setup.json` byte-identical, `result.json` hashing to
    `BASELINE_RESULT_HASH` `aafd5feb…eaca5`; `report.json`'s `source_note` identical and shown;
    `report.json`, `run.json` and `report.html` identical once the run id, the clock, the run
    manifest hash and the working-tree-dirty flag (22 cells; the worktree is clean) are masked.
  - **The record.** C1 fails on HEAD's code (`psycopg.connect` from `cli.py:289`); N1 and N2 pass
    on HEAD's body with only the rename (`2 passed`); both probes, the two-note probe,
    `git log -S`, the counts (`919 passed, 105 skipped`; `1024 passed`; `124 passed, 4 skipped`;
    `2 passed`), both README edits, the design row, the ADR sentences and
    `docs/development.md:118` reproduce or hold. One point failed: the issue's grep for the old
    private name, quoted in this entry, matched this entry itself on the delivered tree (exit 0,
    two lines). The pattern is now written `_note_input[(]`, which matches the same code and not
    its own quote.
  - **Findings and choices.** The owner left the fixes and the follow-ups to this session ("You
    choose") and said yes to the close-out. Taken here: the grep form above; a third case of
    `test_a_command_without_configuration_exits_two_naming_the_variables`, an absent manifest
    that must still exit 2 unconfigured, which kills the settings-after-load mutant; N2 stores
    only the claim and matches the note's hash, which kills the empty-note mutant; the
    `test_run_defaults.py` docstring scopes "Every refusal" to the run defaults and names N2's
    refusal; the README's `test_cli.py` bullet names the settings-first order. The other
    survivors, the two-note test and offline pins of the text-binding refusals follow as their
    own changes after #29's commits; the rest is under Not done.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`, and `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…` under `timeout` and `ulimit -u` set to the measured thread count (1,589 to 1,603) plus 1,000.
The Compose database was stopped at the start; it was started for the database runs and stopped
again after the last one. Scratch paths are `<scratch>`. Review 2's rows ran the same way, the
scratch scripts with the repo's `.venv/bin/python` and no `POSTGRES_*` or `PYTEST_ADDOPTS`
unless a row says so, at thread counts of 1,609 to 1,958.

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python <scratch>/probe29.py` | 0 | as listed under "Measured before writing code" |
| `sha256sum fixtures/demo/text/note-0001.md` | 0 | `8c203c156360b5dc78712f81b4e8f3e19ee28160c0bc9f22ad5d9d8fdf59d1dd  fixtures/demo/text/note-0001.md` |
| `git log --oneline -S "_note_input" -- src/swing/runs.py` | 0 | `b304e57 Add swing demo, replay and verify with atomic artifact sets` |
| C1 alone, before the code change (`pytest tests/reference/test_cli.py::test_ingest_refuses_a_faulty_manifest_before_connecting`) | 1 | `1 failed in 0.26s`: `AssertionError: psycopg.connect was called`, from `src/swing/cli.py:289` (`with connect(settings)`) |
| C1 alone, after the `dataset`, `cli` and `runs` change | 0 | `1 passed in 0.25s` |
| `ruff format --check` on the six touched Python files; `ruff check src/swing tests/reference`; `mypy` | 1; 1; 0 | the new `_ingest` signature was over 100 columns (`1 file would be reformatted`, one E501); `Success: no issues found in 87 source files` |
| `ruff format` of `test_fixture_ingestion.py`; `ruff check src/swing tests/reference` | 0; 0 | `1 file reformatted` (only the helper's signature); `All checks passed!` |
| N1 and N2 after the rename, before the body edits (`pytest tests/reference/test_run_defaults.py -k note`) | 0 | `2 passed, 5 deselected in 0.37s` |
| N1 and N2 after the body edits | 0 | `2 passed, 5 deselected in 0.30s` |
| `test_cli.py`, `test_run_defaults.py`, `test_reporting.py`, `test_text_fixture.py`, `test_replay.py` with no `POSTGRES_*` variable | 0 | `124 passed, 4 skipped in 22.01s` (the skips are `test_cli.py`'s four `postgres` tests) |
| `ruff format --check src tests`; `ruff check src tests`; `mypy` | 0; 0; 0 | `91 files already formatted`; `All checks passed!`; `Success: no issues found in 87 source files` |
| the grep criteria: `load_manifest(` in `dataset.py`, in `runs.py`; `ingest_dataset(` in `src tests`; the dead branches; `_note_input[(]` in `src tests docs`; `import _` in `tests` | 0; 0; 0; 1; 1; 1 | the definition only; one call; the definition and four calls passing `loaded`; no output; no output; no output |
| `make … check` | 0 | `All checks passed!`, `202 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` (the CI form) | 0 | `919 passed, 105 skipped in 32.19s` (HEAD: 916 passed, 105 skipped) |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0; 0 | `Exited (0) 13 hours ago`; `Container swing-trade-db-1 Healthy`; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted after | 0; 0 | `1024 passed in 113.50s` (HEAD: 1021); `0` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 6ms` |
| `git diff --check` | 0 | no output |
| `uv run --frozen --offline python <scratch>/probe29b.py` | 0 | as listed under "The acceptance criteria" |
| `uv run --frozen --offline pytest -c /dev/null --rootdir <scratch>/twonote <scratch>/twonote/test_twonote.py` | 0 | `2 passed`; the copy built as the test builds it: `declares manifest_hash e85f174a…`, with `note` found at offset 63, inside `test_a_manifest_with_two_note_0`; the same copy with its inputs sorted before the rehash: `lists more than one note input (text/note-0000.md); fixture.text binds exactly one …` |
| after the review's edits: `make … check`; `make … LOAD_ENV=: test` | 0; 0 | the same four lines; `919 passed, 105 skipped in 31.43s` |
| after them: `swing_test_%` counted; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted after | 0; 0; 0 | `0`; `1024 passed in 118.17s`; `0` |
| after them: `uv … lock --check --offline`; `git diff --check`; the six grep criteria | 0; 0; 0, 0, 0, 1, 1, 1 | `Resolved 34 packages in 0.51ms`; no output; as above |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 1 | `All checks passed!`, `203 files already formatted` (ruff's count includes this entry), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); `0` |
| Review 2: the built-in `/code-review max` on the tree | – | finished; ten finder angles, six verifiers, one gap sweep; 13 findings |
| Review 2: `.venv/bin/python <scratch>/diff29.py <scratch>/work` (HEAD's `runs.py` from `git show HEAD:`) | 0 | 901 states, 901 equal |
| Review 2: `<scratch>/run_mutants29.py pins` (16 mutants over C1, N1, N2, through a `-p` import hook) | 0 | unmutated `3 passed`; six killed (pytest exit 1), ten survive (exit 0); every marker written |
| Review 2: `run_mutants29.py live` (the ten survivors over nine scratch hand cases) | 0 | unmutated `9 passed`; each survivor but the archive swap exits 1 with its own case failing |
| Review 2: `run_mutants29.py suite` (unmutated, then the ten survivors, over the non-database suite) | 0 | each exits 0 with `919 passed, 105 skipped` |
| Review 2: the CLI-order probe (`pytest -c /dev/null --rootdir <scratch>/cliorder …`); the same under the settings-after-load mutant | 0; 1 | `5 passed`; `1 failed, 4 passed`, the unconfigured absent manifest exiting 1 |
| Review 2: the kept probes `issue-29-probe29.py`, `issue-29-probe29b.py` and the two-note probe; `git log --oneline -S "_note_input" -- src/swing/runs.py` | 0; 0; 0; 0 | the values recorded above; `2 passed`; `b304e57` only |
| Review 2: `<scratch>/dupref.py`; `<scratch>/r2.py` | 0; 0 | a second note input under `text/note-0001.md` with another hash loads, both projections take the same blob, `_read_and_check_inputs` refuses it; `instrument_ids` nested 340 or 400 deep raises `RecursionError` out of `load_manifest` (100 and 300: an `IngestionError`) |
| Review 2: the six grep criteria before its edits | 0; 0; 0; 1; 0; 1 | as above, except the old-name grep: two lines, this entry's own quotes of the pattern |
| Review 2: `git worktree add --detach <scratch>/wt-head HEAD` | 0 | at `370b7c6` |
| Review 2: C1 with `PYTHONPATH=<scratch>/wt-head/src`; N1 and N2 there with only the `def _note_input` line renamed by the import hook | 1; 0 | `AssertionError: psycopg.connect was called` from the worktree's `cli.py:289`; `2 passed, 5 deselected` |
| Review 2: `docker compose … ps -a db`; `… up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0; 0 | `Exited (0) 5 hours ago`; `Container swing-trade-db-1 Healthy`; `0` |
| Review 2: one demo set on the tree, one with `PYTHONPATH=<scratch>/wt-head/src` (`SWING_REQUIRE_DATABASE=1 make … test`, `PYTEST_ADDOPTS` naming a scratch test); `<scratch>/compare29.py`; the masked comparisons | 0; 0; 0; – | `1 passed` each, `swing` from the repo and from the worktree; as listed under Review 2 |
| Review 2: `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`); `swing_test_%` counted after | 0; 0 | `1024 passed in 120.97s`; `0` |
| Review 2: the five files with no `POSTGRES_*`; `test_run_defaults.py -k note` | 0; 0 | `124 passed, 4 skipped in 20.90s`; `2 passed, 5 deselected in 0.15s` |
| Review 2: `docker compose … stop db`; `… ps -a db`; `git worktree remove --force <scratch>/wt-head` | 0; 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)`; one worktree left, the repo's |
| after Review 2's fixes: `run_mutants29.py pins` with the exit-2 test added | 0 | unmutated `6 passed`; the settings-after-load mutant killed by the new exit-2 case, the empty-note mutant by N2, the first six still killed; eight survive |
| after them: `make … check`; `make … LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `204 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `920 passed, 105 skipped in 29.27s` |
| after them: `… up -d --wait --wait-timeout 60 db`; `swing_test_%` counted; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`); counted after | 0; 0; 0; 0 | `Healthy`; `0`; `1025 passed in 116.72s`; `0` |
| after them: `uv … lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 0.77ms`; no output |
| after Review 2's last edit of this entry, this row included: the six grep criteria, the old-name one both as the issue writes it and as `_note_input[(]`; `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `git diff HEAD -- <the nine files> \| grep -c 'ponytail:'` | 0; 0; 0; 1; 1 and 1; 1; 0; 0; 1; 1 | the definition only; one call; the definition and four calls passing `loaded`; no output; no output either way; no output; `All checks passed!`, `204 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); `0` |

The close-out (part B of the review prompt, on the owner's yes):

| Command | Exit | Result |
|---|---|---|
| `git fetch origin`; `git rev-parse HEAD origin/main`; `gh repo view onurqnel/swing-trade --json visibility` | 0; –; 0 | both `370b7c6`, the #16 record pushed during Review 2; `PRIVATE` |
| `git add` of the eight files; `git commit -F …` | 0; 0 | `7281abf` the code, the tests and the test README (8 files, 177 insertions, 63 deletions) |
| `git add` of the three record files; `git commit -F …` | 0; 0 | `387f8e5` the per-area row, this entry and its row (3 files, 304 insertions, 1 deletion) |
| `git push origin main` | 0 | `370b7c6..387f8e5` |
| `gh run list --branch main` until the run for `387f8e5` appeared; `gh run watch 38073086331 --exit-status`; `gh run view 38073086331 --json status,conclusion,headSha`; `gh run view 38073086331 --log` | 0; 0; 0; 0 | run `38073086331`; `completed`, `success`, `387f8e5a…`; its log: `All checks passed!`, `204 files already formatted`, `Success: no issues found in 87 source files`, `Found 0 warnings and 0 errors.`, `All matched files use Prettier code style!`, `920 passed, 105 skipped in 42.06s` |
| the closing comment checked against this entry; its hygiene grep (`passw`, `secret`, `token`, `api key`, `private`, local paths, the database port, `.env`, `scratchpad`, agent ids); `gh repo view … --json visibility`; `gh issue close 29 --reason completed --comment …`; `gh issue view 29 --json state,stateReason,closedAt,comments` | –; 1; –; 0; 0 | nothing found; `PRIVATE`; `CLOSED`, `COMPLETED`, `2026-10-10T17:47:45Z`, `issuecomment-6100424361`, the posted body equal to the checked draft |
| `gh issue view 33`; the GraphQL `blockedBy` and `issueDependenciesSummary` of #33 | 0; – | (the query's own exit was not captured, its output piped; corrected from `0` in the follow-ups' record commit) the header still lists #29 under `blocked-by`, because GitHub keeps the link to a closed blocker; `blockedBy` holds #29 as `CLOSED`, and the summary counts 0 open blockers of 1 |
| `docs/design/06-mvp-scope.md`: M2-14 `open` → `closed`, its Blocked-by cell `–` | – | the next open row is M2-15 (#30); M2-18 keeps `#29` in its Blocked-by cell, as M3-03 keeps the closed `#35`; 14,553 characters |
| after this entry's last edit, this row included: `make … check`; `git diff --check` | 0; 0 | `All checks passed!`, `204 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output |

## Not done

- **Test gaps left for their own changes after #29's commits** (chosen in Review 2's round; each
  lands with its own entry):
  - `test_a_manifest_with_two_note_inputs_is_refused_before_any_write` does not reach the
    one-note check (pre-existing; found while measuring; not changed here, because the issue
    keeps that test's match). `conftest.plain_manifest_bytes` hashes the inputs in listed order,
    while `make_dataset_manifest` sorts them, so the appended second note makes the rehashed copy
    fail the `manifest_hash` check first. The test's `match="note"` then matches pytest's
    temporary path (`test_a_manifest_with_two_note_0`), not the refusal. With the inputs sorted
    before the rehash, the same copy reaches "lists more than one note input". The fix taken:
    `add_note` lists the second note in sorted position and the test matches that phrase.
  - No test asserts the "names … in fixture.text but not as a … input" refusals, nor the
    one-note refusal offline, so the invariant `note_input` now relies on is enforced in code but
    pinned by no test that CI runs. Offline pins in `test_run_defaults.py` follow.
  - N1 cannot tell the six field swaps of Review 2 apart, and no test pins `note_input`'s own
    refusal of a non-UTF-8 note. An edited copy of the manifest beside N1 follows.
- **Pre-existing, outside #29, not filed** (Review 2; each the same on HEAD; for the owner):
  - a claim nested deeply enough makes `json.loads` raise `RecursionError`, which
    `_claim_loader` (`except ValueError`) and `note_input` do not translate; the review's
    verifier saw `swing ingest` commit the other 57 inputs, write no `rejected` attempt and end
    in a traceback;
  - a manifest whose `instrument_ids` holds two equal arrays nested 340 deep makes the schema
    check (`uniqueItems`) raise `RecursionError` out of `load_manifest`; since #29 `swing
    ingest` meets it before connecting;
  - `load_manifest` admits two note inputs under one `input_ref` with different hashes, because
    the one-note check runs over a dict keyed by the ref; `note_input` and HEAD's projection take
    the same blob, and `_read_and_check_inputs` refuses that manifest before any write, so the
    docstring's "exactly one" holds for every manifest ingestion accepts;
  - `note_input` leaves the claim's revision-id and run-id cross-checks to ingestion, as its
    docstring says, so a direct caller gets the `NoteInput` of a claim with foreign ids;
  - a schema directory without the claim schema, or with an invalid one, makes `note_input` raise
    a bare `FileNotFoundError` or `SchemaError`; in `swing demo` the same claim schema has just
    loaded inside `ingest_dataset`.
- **Review suggestions not taken (judgement calls):**
  - a shared `_no_connection` helper for C1's `refuse` closure, which would edit the unrelated
    `test_importing_and_helping_open_no_connection`; Review 2 found that `test_cli_demo.py`
    already has one, imported by `test_mvp_acceptance.py`, and left the reuse out as a cleanup
    with no behaviour change;
  - shared note literals across `test_text_fixture.py`, `test_fixture_ingestion.py` and
    `test_run_defaults.py`, where the repo keeps hand literals per file and the issue spells N1's
    out;
  - matching `declares manifest_hash` in C1, where the criterion asks that stderr name
    `manifest_hash`, and offline no other refusal can name it;
  - `LoadedManifest` proving at the type level that `load_manifest` built it; the gate holds by
    convention, as the issue's direction accepts (Review 2's verifier showed that
    `dataclasses.replace` can hand `ingest_dataset` a refused storage right or another feed; no
    caller does);
  - a default `schema_dir` in the `_ingest` test helper (Review 2): the explicit keyword keeps
    every call as it read before.
- **The CI run of the commit recording the close-out** (this entry's last rows and the M2-14
  row): it starts after this edit, so it is reported in the session's report, not here.
- **`make web-build`, `make web-test`, `make compose-check`:** not run; no web or Compose file
  changed.
- **`ponytail:` markers:** none added. `git diff HEAD | grep -c 'ponytail:'` prints `0`; in the
  one untracked file, this entry, the string appears only in this bullet and the Verification rows
  that record the search.
- **`docs/agents/issue-tracker.md`**, which the code-review skill looks for, does not exist; the
  tracker is GitHub through `gh`, as `/work-issue` says (unchanged practice).
