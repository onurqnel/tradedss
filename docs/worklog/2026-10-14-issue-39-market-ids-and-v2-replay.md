# 2026-10-14: Issue #39: market ids in the run configuration, the fixture block and replay; replay and verify accept canonical-output-v2

## Work

- **Trigger.** M3-06 (#39), the first open work-order row, its blockers #35 and #36 closed;
  worked as `/work-issue 39`. Read first: the root `CLAUDE.md` and the `replay`, `ingestion`,
  `calculation` and `reporting` directory files, the issue (no comments),
  `docs/current-decisions.md` (Deferred and the touched areas), the ADR `decimal-v1`, `utc-v1`
  and 2026-10-07 sections, the per-area table and design 07, the last two entries (#38 C2 and
  C6), and what earlier entries left for #39: #35's question whether one id for both legs is
  refused, #36's deferred cross-check of the manifest's version against the snapshot's, and
  #37's interim (a gated `swing demo` wrote a v1 `run.json` beside a v2 `result.json`). The
  issue's references, written at `8c2b648`, have drifted: the run manifest's version is filled
  in `start_run_record` (`replay/record.py`, since #31), not at `runs.py:252`, and the second
  `equal: canonical-output-v1` invariant of `test_cli_demo.py` sits at line 752, not 663. No
  conflict between the issue and the design was found. One session, so no planning-with-files
  plan.
- **Owner decisions (2026-10-14, one AskUserQuestion round, the grilling skill loaded; each the
  recommended option).**
  1. Open point 1: `market_instruments` with `index` and `volatility`, in the configuration
     document and in the fixture block alike; in code two flat optional fields,
     `index_instrument_id` and `volatility_instrument_id`, on `RunConfiguration` and
     `FixtureRunDefaults`, the names `DailyInputs` already uses.
  2. Open points 2 and 3, and #35's review note: ids are recorded as given (one id, ids a setup
     never reads, one id for both legs) and never checked against `instrument_ids`; a one-id
     record writes that id only (`{"index":…}`, no null); only an empty id (a `RecordError`, an
     `IngestionError` through the schema's text rule) and an empty block (`minProperties` 1, as
     `sectors` and `instruments` have) are refused.
  3. New, not in the issue: `start_run_record` takes a required `canonical_output_contract_version`
     (#31 decision 1 keeps `record.py` free of the setup module); `swing demo` passes the version
     its setup produces, `funnel.output_contract_version(setup)`, which the snapshot and
     `compatibility_problems` share; `attach_result` refuses a record naming another version
     than its result carries (#36's deferred cross-check). No dated ADR section: #30 and #31
     recorded their relations in the worklog only, and the issue's three decided points stand.
  4. The seams: the issue's three test files, case 6 through `run_demo` and `run_replay` with
     `fixed_run_context` on a throwaway database; case 7's second half asserts the measured split
     below rather than the issue's "every stock's stage 5 UNKNOWN".

  A second question took the owner's yes to start the Compose database for the database runs
  and stop it afterwards.
- **Measured before writing code** (the unchanged tree; `UV_CACHE_DIR=<repo>/.cache/uv
  <repo>/.tools/bootstrap/bin/uv run --frozen --offline python <scratch>/probe_*.py`, each exit 0):
  - The hand documents, written with `printf '%s'` and hashed with `sha256sum`: the 406-byte v1
    document gives `b8f4452e…c156` (the control) and the 470-byte document with
    `"market_instruments":{"index":"MKT-IDX","volatility":"MKT-VOL"},` between the feed and
    the reclaim block gives `c4aae56073a7…48b2`, as the issue states.
  - Stage 5 under #36's switch definition on the fixture inputs (test_daily_funnel's `_inputs`,
    `_passing_market` and `_switch_definition`): with the market passing, SYN-A1 and SYN-A2 PASS
    and the other seven members FAIL `prior_stage_failed`; with a volatility id naming no bars,
    SYN-A1 and SYN-A2 are UNKNOWN `bars_missing` naming `volatility_close` and the seven stay FAIL
    `prior_stage_failed`, since design 07 lets a known failure win. The issue's "every stock's
    stage 5 UNKNOWN" is therefore loose; case 7 asserts this split.
  - SECT-A's split-adjusted daily file holds 260 closes, 50.00 on 2025-08-15 rising by one
    constant step of 0.10 to 75.90 on 2026-08-27, ready 20:01Z; design 07's EMA50 recurrence over
    the last 250 in exact fractions gives 1469/20 = 73.45, a lag of 2.45 (24.5 steps). That file
    under the id MKT-IDX and a one-row MKT-VOL file closing at 16.99 both parse through
    `parse_bar_file`.
  - jsonschema 4.26.0: today the manifest schema refuses the block at `$.fixture` ("Additional
    properties are not allowed ('market_instruments' was unexpected)"); with the planned property
    it refuses an empty id ("'' should be non-empty"), an empty block ("{} should be
    non-empty") and another key, and accepts a one-id block and a manifest without the block.
- **The change.**
  - `src/swing/replay/record.py`: the two optional fields; `run_configuration_document` writes
    `market_instruments` with the set ids only and no key when neither is set, so the 406-byte
    document holds; `make_run_record` refuses an empty id through `contracts.optional_text`;
    `_from_document` reads the optional block into `market_block`, an absent role read back as
    None; `start_run_record` takes the version, so the module no longer imports the v1 constant;
    the docstrings.
  - `src/swing/calculation/funnel.py`: `output_contract_version`, v2 under the gates key, else
    v1, now also the snapshot's source; the module docstring. `contracts.py`: the v1 constant's
    docstring, whose "pinned in every run manifest" no longer holds.
  - `src/swing/replay/original.py`: `compatibility_problems` compares the manifest's version
    with the loaded setup's, one problem naming both; `resolve_recorded_inputs` passes the
    recorded ids into `DailyInputs`, so the original run and the replay read the same market
    instruments; `attach_result` refuses another output version; the docstrings.
  - `src/swing/ingestion/dataset.py` and `schemas/dataset-manifest.schema.json`: the optional
    `market_instruments` block (`index` and `volatility`, each the schema's non-empty text, at
    least one, no other key) read into `FixtureRunDefaults`, outside the hash; the schema's
    descriptions.
  - `src/swing/runs.py`: `_demo` puts the fixture's ids into the configuration and starts the
    draft under the setup's version; `run_verify` prints the version the equal documents name,
    escaped like their other texts, and `MISSING` when they name none.
  - Tests, 11 new items without a database and 3 with it: `test_replay.py` (cases 2, 3 and 4 in
    one test, the input roles, case 8, the attach check, case 7 twice), `test_run_defaults.py`
    (case 5 and its two refusal rows; `postgres`: case 6, and the demo's own run twice),
    `test_artifacts.py` (case 9). `_start` takes a definition hash and a version, and #31's E1
    docstring says the seam names the version its caller passes; `test_results_persistence`'s
    `_record` passes v1, and `_gated_run`'s comment no longer claims the seam names v1.
  - Docs: the module docstrings of the two test modules; `schemas/README.md`; the Market-data
    ingestion row of `docs/design/README.md`; in `docs/development.md` the cutoff passage, the
    replay and verify passage and the `run.json` and `result.json` rows; the three passages of
    `tests/reference/README.md`; `docs/current-decisions.md`, the three Pending (M3-06) lines
    folded (450 lines, 34,761 characters).
- **Red, then green** (`… uv run --frozen --offline pytest -p no:cacheprovider -q
  tests/reference/<file> -k <selector>`, each slice's test before its code). Case 2: `1 failed`,
  `TypeError: RunConfiguration.__init__() got an unexpected keyword argument
  'index_instrument_id'`, then cases 1 and 2 `2 passed`. Cases 3 and 4 at the record: `1
  failed`, the reader dropped the key, so the market record failed its round trip on the
  configuration hash (`c4aae560…` recorded, `b8f4452e…` recomputed), then the file `78 passed`.
  Case 8: `1 failed`, the v1 manifest under the switch definition replayed `unverified`, then
  `3 passed` with the old incompatibility test and the fixture's `reproduced`. The input roles,
  the attach check and case 7, written before their code: `6 failed, 1 passed`, the roles
  `(None, None)`, the attach `DID NOT RAISE` and four `TypeError`s for the missing keyword (case 7
  and #31's three seam tests, which share `_start`), then the file `82 passed`. Case 5: `3
  failed`, each the schema's refusal at `$.fixture`, then the file `15 passed`. Case 9: `1
  failed`, `equal: canonical-output-v1 0dabbf99…` for the v2 pair, then the file `41 passed`.
  Case 6, through `make` with the database: make's exit 2 for pytest's 1, `KeyError:
  'market_instruments'`, then `16 passed`. Case 8's v2 half passed on the unchanged tree (its
  record failed second); case 9's v1-against-v2 half, not run apart, would too, since the
  comparison already lists the key; each case as a whole was red.
- **Review** (`mattpocock-skills:code-review`, two read-only agents on `git diff HEAD`; spec the
  issue and the four decisions; standards the root and four directory `CLAUDE.md` files, the
  ADR `decimal-v1` and `utc-v1` sections and the skill's smell baseline). Spec: every in-scope
  item, case and invariant met (the reviewer re-hashed the 470 bytes in the shell); three
  points, under Not done (the strict reader, the `MISSING` form, the docs beyond the issue's
  list, which it found accurate) and one taken: the invariant "the demo `run.json` has no market
  key" held only by construction, so a new `postgres` test runs the demo's own manifest and
  pins it. Standards: no hard breach in the code (the worklog, then missing, is this entry);
  taken: case 2 through `_start`, the seam that fills the hash; case 7 parametrized on
  `_market_configuration()` with no branch per scenario; the two module docstrings; the name
  `market_block`; the test name "deleted or added" for "moved"; four paragraphs re-wrapped
  (`original.py` twice, `development.md`, `tests/reference/README.md`; a script asserted that
  each word sequence is unchanged). Not taken: two points under Not done.
- **Mutants** (`<scratch>/mut/mutant_hook.py`, #33's import hook, which compiles one module with
  one anchor replaced and writes a liveness marker; `run_mutants39.py` runs each over
  `test_replay.py`, `test_run_defaults.py` and `test_artifacts.py`, the funnel mutant over
  `test_daily_funnel.py` too; the two `runs._demo` mutants through `make` with the database).
  Before the review's fixes: 13 of 15 offline mutants killed, each live; two survived the whole
  offline suite too (`1047 passed, 105 skipped` each): a one-id record writing the other id as
  null, and no empty check on the index id. With the database, `_demo` naming the v1 constant
  survived (`1 passed`) and `_demo` dropping the index id was killed by case 6. The fixes: the
  round-trip test adds a record naming the index alone and an empty index id, and the new demo
  test runs under base_reclaim_v1 and #36's switch definition. The offline sweep after the fixes
  ran on that test's first form (skipped offline, as both forms are): 15 of 15 killed, each live
  (the control, the writer never writing the key, among them). The first form ran both demos in
  one database: under the `_demo` mutants, the v1 constant failed it on the attach refusal and
  the dropped id failed it with `StoredRecordConflict` on `setup_version`, which that mutant does
  not touch (both definitions keep the shipped setup id and version, which a database stores
  under one definition hash). Parametrized, each gets its own database; the file then passes
  unmutated with the database, and each `_demo` mutant fails exactly its own case: the v1
  constant the switch definition's (the attach refusal: "the record names the output contract
  canonical-output-v1, the result carries canonical-output-v2"), the dropped id case 6.
- **Review 2** (2026-10-14, the owner's review prompt; the built-in `/code-review max` read as
  lead: ten finder angles, 18 candidates with one verifier each and a gap sweep). No value is
  wrong and no `src/` defect was found: the review kept 15 low findings and refuted two (a gated
  set made before #39 now replays `incompatible`, which case 8 asks for; verify printing the
  version raw, which it escapes). The lead's evidence, by the prompt's items: (1) #38's dump
  plugin, which now also emits the run configuration, run manifest and run record documents in
  full, over the non-database suite at a detached worktree of HEAD (1037 passed, 104 skipped) and
  on this tree (1048 passed, 107 skipped): 4,897 HEAD records, 0 missing and 0 differing on the
  tree, the 146 tree-only records all from #39's new tests, none of the 2,919 shared documents
  naming a market key. (2) The first v2 run through `swing.cli.main` with `fixed_run_context` on
  throwaway databases: a copy of the demo fixture with `_market_files()`'s two files, MKT-IDX and
  MKT-VOL as etf rows and manifest entries, the receipts of SECT-A's file and the block (manifest
  hash `c64d7114…`), under the shipped setup with `GATED` added (`3e96eebe…`): `db upgrade`,
  `demo`, `replay` and `verify` each exit 0; the watchlist SYN-A1 and SYN-A2; `run.json`,
  `result.json` and the stored `calculation_run` row name `canonical-output-v2`; the
  configuration holds both ids and hashes to `c4aae560…48b2`; stage 5 reads 75.90000000,
  73.45000000 and 16.99000000; the replay is `reproduced`; verify prints `equal:
  canonical-output-v2 6ff7ce6e…`; both reports render. base_reclaim_v1 on the same copy in its
  own database reproduces too, and verify of its set against the v2 set exits 1 (41 differences,
  the version first). (3) The reader: every form that loads (a block `{}`, null, a null role or
  another key on a record naming fewer ids) equals the hashed record, so no loaded form can change
  a replay's result; a form parsing to fewer or swapped ids fails the configuration hash, a list
  or a string is not an object. (4) `attach_result` refuses another run id, setup or dataset
  before another version, and another version before the cutoffs, the stage-6 part and the
  result hash; the incompatible problem names the version the setup produces and its reason;
  verify escapes a control character or a line break in the version, prints a number, a list or
  null as JSON, and through the CLI exits 0 on an equal v2 pair and 1 on v1 against v2. (5) A
  one-id block and two equal ids load; every refusal of the block is the schema's own text; every
  copy's `plain_manifest_hash` is `DEMO_MANIFEST_HASH`. (6) Plain `csv` and `Fraction` give EMA50
  1469/20 = 73.45 over SECT-A's last 250 closes (one step of 1/10, lag 49/20); no numeric code
  changed. (7) Eight new mutants, each live: the reader taking the block from the manifest, the
  loader swapping the roles, `output_contract_version` inverted, the compatibility check against
  the manifest's own version, the attach check against the setup's version, the schema without
  `minProperties` and `_demo` swapping the ids (with the database) were killed; the schema with
  `additionalProperties` true survived the whole non-database suite (a misspelled `{"Index": …}`
  loaded as no id), so T1 below. The 17 earlier mutants were all killed again on this tree. (8)
  `make web-build`, `make web-test` and `make compose-check`. The entry's figures held: the shell
  re-hash of the 406 and 470 bytes, the view's 450 lines and 34,761 characters, the index's 15,651,
  the counts, the EMA, the 2/7 splits and the mutant results.
- **Owner decisions of Review 2 (2026-10-14, AskUserQuestion):** a first question took the
  owner's yes to start the Compose database for item 2; the round then chose T1, T2, R1 and R2,
  the close-out, C1 (the end-to-end v2 run as a test) and C6 (notes on #40 and #42), and kept the
  lenient reader (C2) and the `MISSING` form (C3). Not taken: a verify check of the record's
  version against the result's (D1), C4, C5 and the style points (Not done).
- **Review 2's changes.** T1: a refusal row in `test_run_defaults.py` for a misspelled role
  (`{"Index": "MKT-IDX", …}`), expecting the schema's "Additional properties are not allowed
  ('Index' was unexpected)"; red as the survivor, then that schema mutant fails exactly the new
  row. T2: `test_artifacts`' `_record_document` and `_demo_set` take the version the run manifest
  names, so case 9's v2 demo set holds a `run.json` naming v2, as a v2 run writes it (no expected
  value changes). R1: the view's Artifacts bullet names `canonical-output-v1` and `-v2` (450
  lines, 34,771 characters). R2: the manifest schema's description names the corporate-action
  file among the run parameters. The module docstring of `test_run_defaults.py` and its
  `tests/reference/README.md` passage name the new refusal (re-wrapped; a script asserted that
  only the inserted words changed). The dump rerun on this tree still shows 0 differences.

## Verification (with exit codes)

Machine-local overrides as in the #38 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000: 1,227 to 1,616).
The database output passed through `grep -iv password`; `swing_test_%` was counted before and
after each database run.

| Command | Exit | Result |
|---|---|---|
| `printf '%s' <document> > v1.bytes`, `market.bytes`; `wc -c`; `sha256sum` | 0 | 406 and 470 bytes; `b8f4452e…c156` and `c4aae56073a7…48b2` |
| `uv run … python <scratch>/probe_stage5.py`; `probe_inputs.py` (the unchanged tree) | 0; 0 | the 2 PASS / 7 FAIL and 2 UNKNOWN / 7 FAIL splits; 260 closes, step 1/10, EMA50 1469/20, both files parse, jsonschema 4.26.0's four messages |
| the red runs of cases 2, 3+4, 8, the roles with the attach check and case 7, 5 and 9 (`uv run … pytest … -k`) | 1 each | `1 failed`; `1 failed`; `1 failed`; `6 failed, 1 passed`; `3 failed`; `1 failed`, each failure as described above |
| the green runs after each slice's code | 0 each | `2 passed`; `78 passed`; `3 passed`; `82 passed`; `15 passed`; `41 passed` |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db` (on the owner's yes) | 0; 0 | `Exited (0) 15 hours ago`; `Healthy`; `swing_test_%` 0 |
| case 6 red, then green: `PYTEST_ADDOPTS="… tests/reference/test_run_defaults.py -k demo_records_the_market" SWING_REQUIRE_DATABASE=1 make … test`; then the file | 2; 0 | `1 failed` (`KeyError: 'market_instruments'`); `16 passed` |
| first verification set: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1500`) | 0; 0; 0; 0; 0 | the four check lines and the web check; `1047 passed, 105 skipped in 46.13s`; `Resolved 34 packages in 6ms`; no output; `1152 passed in 136.53s`, `swing_test_%` 0 before and after |
| `python <scratch>/mut/run_mutants39.py` (before the fixes); `--suite M2 M6` | 0; 0 | 13 of 15 killed, each live; both survivors `1047 passed, 105 skipped` |
| the two `_demo` mutants through `make` with the database (before the fixes) | 0; 2 | `1 passed` (survived); `1 failed` (case 6) |
| after the fixes, in this order: `run_mutants39.py` (the demo test's first form); the two `_demo` mutants on that form; `test_run_defaults.py` through `make` with the database, parametrized; the two `_demo` mutants again | 0; 2, 2; 0; 2, 2 | 15 of 15 killed, each live, `141` items with `2 skipped` each; `1 failed, 1 passed` (the attach refusal) and `2 failed` (case 6 and the `StoredRecordConflict`); `18 passed`; `1 failed, 2 passed` each, the switch definition's case and case 6 |
| final set: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines and the web check; `1048 passed, 107 skipped in 49.11s`; `Resolved 34 packages in 0.51ms`; no output |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1500`) | 0 | `1155 passed in 157.84s (0:02:37)`, no skip; `swing_test_%` 0 before and after |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0) Less than a second ago` |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines and the web check (`235 files already formatted`); no output; nothing printed |
| Review 2: `free -m`; the built-in `/code-review max` (a skill, no exit code) | 0; – | 8,149 MB available; 15 findings kept, 2 refuted; threads 1,212 to 1,578 in Review 2 |
| Review 2 (1): the dump plugin at a detached worktree of HEAD, on the tree, then the comparison | 0; 0; 0 | `1037 passed, 104 skipped in 103.46s`; `1048 passed, 107 skipped in 111.70s`; 4,897 HEAD records, 0 missing, 0 differing, 146 tree-only from #39's tests |
| Review 2 (3) to (6): `uv run … python <scratch>/item3.py`; `item4.py` (three runs); `item5.py`; `python3 <scratch>/item6.py`; `make … config-check` | 0; 1, 1, 0; 0; 0; 0 | the reader as above; the probe's own errors (a daily-only record needs its `as_of` at the snapshot cutoff; a lone surrogate raised in the probe), then the order and texts; the schema and loader edges; 1469/20; `Validated … 4 payload(s)` |
| Review 2 (8): `make … web-build`; `make … web-test`; `make … compose-check` | 0; 0; 0 | built; `12 passed (14.1s)`; no output |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db` (on the owner's yes) | 0; 0 | `Exited (0) 2 hours ago`; `Healthy`; `swing_test_%` 0 |
| Review 2 (2): `PYTEST_ADDOPTS="--rootdir <scratch> -c /dev/null … test_item2_e2e.py" SWING_REQUIRE_DATABASE=1 make … test` | 0 | `2 passed in 8.84s`, the v2 and the v1 run as above; `swing_test_%` 0 |
| Review 2 (7): `run_mutants39.py` with the five new in-memory mutants; the schema mutants in a worktree copy of the tree (identical diff `575b5858…`): the control, without `minProperties`, `additionalProperties` true | 0; 0, 1, 0 | 5 of 5 killed, each live; `1048 passed, 107 skipped`, the empty-block row, `1048 passed` (survived) |
| Review 2 (7): `_demo` swapping the ids, M13 and M14 through `make … test` with the database; the 15 offline mutants of the entry again | 2, 2, 2; 0 | `1 failed, 2 passed` each (case 6, the switch definition's case, case 6), `swing_test_%` 0; 15 of 15 killed, each live, 142 items with `3 skipped` |
| after Review 2's changes: the schema mutants (control, without `minProperties`, `additionalProperties` true); the dump on the tree and the comparison | 0, 1, 1; 0; 0 | `1049 passed, 107 skipped`, the empty-block row, the new misspelled-role row; `1049 passed, 107 skipped in 106.03s`; 0 missing, 0 differing |
| Review 2 verification set: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines and the web check; `1049 passed, 107 skipped in 48.37s`; `Resolved 34 packages in 1ms`; no output |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1500`) | 0 | `1156 passed in 153.47s (0:02:33)`, no skip; `swing_test_%` 0 before and after |
| after Review 2's last edit of this entry: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines and the web check; no output; nothing printed |
| part B: `git fetch origin`; `git rev-parse HEAD origin/main`; `gh repo view --json visibility`; `git commit` (the code, contracts, tests and `docs/development.md`, 14 files: b437580); `git commit` (the records, 4 files: 23594b1) | 0; 0; 0; 0; 0 | both `2847e03`; `PRIVATE`; `git status --porcelain` empty after the two commits |
| part B: `git push origin main`; `gh run watch 38587037175 --exit-status`; `gh run view 38587037175 --json status,conclusion,headSha`; `gh run view 38587037175 --log` | 0; 0; 0; 0 | `2847e03..23594b1`; green; `completed`, `success`, `23594b1…`; `All checks passed!`, `235 files already formatted`, `Success: no issues found in 88 source files` and `1049 passed, 107 skipped in 83.84s` |
| part B: the closing comment checked against this entry and the logs by a read-only agent (seven precision points taken), the hygiene grep before and after them; `gh repo view --json visibility`; `gh issue close 39 --reason completed --comment …`; `gh issue view 39 --json state,stateReason,closedAt,comments`; the posted body against the checked file | 1, 1; 0; 0; 0; 0 | the grep found nothing; `PRIVATE`; `Closed issue onurqnel/swing-trade#39`; `CLOSED`, `COMPLETED`, `2026-10-14T15:21:56Z`, comment `issuecomment-6171796062`; identical |
| part B: the work-order row M3-06 in `docs/design/06-mvp-scope.md` set to `closed`, blocked by `–` | – | 14,512 characters, within 15,000; the next open row is M3-07 (#40), with no blocker |
| part B, after this entry's last edit: `make … check`; `git diff --check` | 0; 0 | the four check lines and the web check; no output |

## Not done

- **This record's own commit, push and CI** (`Record the push, CI run and close of issue #39`):
  made after this entry's last edit, so the next entry or the session report names its run.
- **A strict reader of the market block** (Spec review): `_from_document` reads `{}`, null, a
  null role or an unknown role key as "no market id", as it ignores any unread configuration
  key; the configuration hash covers exactly what the engine reads, so such a block cannot
  change a replay's result (Review 2 probed it: every form that loads equals the hashed
  record). Refusing it would be a key-set check for the whole configuration block, its own
  change; the owner kept the lenient reader in Review 2 (C2).
- **`equal: MISSING <hash>`** (Spec review): verify's line for equal documents that name no
  version is an output form the issue does not state; it keeps a version the documents do not
  name off the line; the owner kept it in Review 2 (C3).
- **Docs beyond the issue's list** (Spec review, found accurate): the view's Pending lines, the
  `run.json` row and two passages of `docs/development.md`, the `funnel.py` and `contracts.py`
  docstrings.
- **`_gated_run` in `test_results_persistence.py`** (Standards review): its manifest is still
  built by hand; `start_run_record` could now start it under v2. Not changed: a #36 helper whose
  stored runs would stay byte-identical, so a refactor without a behaviour to pin (C4, not
  taken in Review 2). Its record also names no market id although its inputs name IDX and VOL
  (Review 2): naming them would change the stored documents, so it would be its own change.
- **Case 6's fixture copy** (Standards review): `test_cli_demo.py` holds the same demo-on-a-copy
  setup; the owner placed case 6 in `test_run_defaults.py` (decision 4).
- **A gated run with a null row value through `swing demo`**: with market ids and market bars a
  gated demo can now reach a v2 row with an unknown value, which the run stores and `report-v2`
  then refuses after the commit (#36's Not done, the #41 interim); no dataset here has market
  bars (#42). Review 2's end-to-end run on the fixture with market files does not reach it.
- **`docs/design/README.md`'s size**: 15,651 characters, above the 15,000 its head sets for the
  design files; 15,584 before this change, which adds the row's two citations (C5, not taken
  in Review 2).
- **A verify check of a set's record version against its result's** (Review 2, D1): `read_side`
  checks a demo set's result hash against its `run.json`, not the two versions, so a gated set
  made before #39 (a v1 `run.json` beside a v2 `result.json`) verifies as equal v2 while its
  replay is `incompatible`; since #39 `attach_result` refuses such a record. Not taken:
  `src/swing/reporting/` is outside this change.
- **Review 2's other points, not taken** (all rated low): `start_run_record` records any
  non-empty version text (`attach_result` refuses a wrong one before storage, and replay on
  load); a market id holding a lone surrogate passes the schema and `make_run_record` and fails
  late, as the benchmark and the proxies already do (a check for every id is its own change);
  the report's run section does not name the market ids (#41's run header); the base_reclaim_v1
  demo parameter repeats `test_cli_demo.py`'s run; case 7 counts stage-5 rows by distinct id;
  the two configuration hashes are imported from `test_replay` (moving them would edit
  `conftest.py` or `golden_master.py`); the two database tests share about 20 lines;
  `FixtureRunDefaults`' `None` defaults serve no constructor; the market-roles test resolves
  the archive twice; case 8's first pairing overlaps the older incompatibility test; case 5's
  copy could reuse `_manifest_copy`.
- **`ponytail:` markers**: none added; `git diff HEAD | grep -c 'ponytail:'` prints `0`.
