# 2026-10-12: Issue #36: stage 5 under the `gates` key, ranking by relative return, nullable row values and `canonical-output-v2`

## Work

- **Trigger.** M3-03 (#36), the first open work-order row; worked as `/work-issue 36`. Read first:
  the root `CLAUDE.md` and the `calculation`, `reporting`, `replay`, `ingestion`, `api` and `web`
  directory files, the issue (no comments), `docs/current-decisions.md` (Deferred and the touched
  areas), the ADR `decimal-v1`, `utc-v1`, 2026-10-07 and 2026-10-10 sections, the per-area table,
  design 03's stage table, design 01 "Deterministic ranking", design 07, the last two entries (#33
  C1 and C2). The issue's line references have drifted since it was filed: the ADR's "Output
  contract" bullet is now `docs/architecture-decisions.md:2160-2162`, its replaced sentences
  `:2179-2202`, "Status precedence" `:625-630`, and the stage-4 case
  `tests/reference/test_daily_funnel.py:912-940` at HEAD; no conflict between the issue and the
  design was found. A planning-with-files plan (`.planning/2026-10-12-issue-36/`) carried the work;
  its probes, decisions and open items are in this entry, and it is deleted with it.
- **Owner decisions (2026-10-12, one AskUserQuestion round, the grilling skill loaded; each the
  recommended option, the issue's proposal).** (1) The switch: one optional definition key `gates`
  whose only value `leader_and_market` names the leader stage and the market as the gates of stage
  5, refused in a definition without the market section by the schema's `dependentRequired` and
  by the builder naming `gates`. `setup_verdict` keeps taking the four prior statuses, reads stage
  2's alone under the key and refuses another count (the class of #26 decision 3 and #35 decision
  4: a shorter sequence would leave stage 2 unread); an unknown pivot distance still makes stage 5
  UNKNOWN `bars_missing`, because a PASS names nothing missing (#22) and the distance alone is
  unknown only beside a zero pivot. (2) The version path: a snapshot field
  `CandidateSnapshot.canonical_output_contract_version`, set by `evaluate_daily` from the definition
  and written by `canonical_result_document`, never by the snapshot's own document; its default
  `canonical-output-v1` leaves the hand-built snapshots of `test_reclaim.py` and `test_reporting.py`
  unedited. (3) The report until #41: a v2 row with a null value is refused with a `ContractError`
  naming the version, so `report-v2` keeps its shape. (4) The seams of step 3 (the slices below).
  Before the round the agent stated its default of no dated ADR section, as #35 recorded its round:
  the decisions implement the 2026-10-07 sentences ("Status precedence", "Ranking", "Output
  contract") and are recorded here; the owner raised no objection.
- **Measured before writing code** (`UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv
  run --frozen --offline python <scratch>/probe36.py`, exit 0, under decimal-v1 through
  `numeric_localcontext` and `quantize_contract_value` only, no engine code): `(Decimal(100) -
  Decimal(75)) / Decimal(100)` is `Decimal('0.25')`, quantized `0.25000000`; `json.dumps({"b":
  None, "a": "1"}, sort_keys=True, separators=(",", ":"))` gives `{"a":"1","b":null}`. jsonschema
  4.26.0, the setup schema with `definition.properties.gates` (`{"type": "string", "enum":
  ["leader_and_market"]}`) and `definition.dependentRequired` (`{"gates": ["market"]}`): the
  shipped file, a market-only definition and the key beside the market pass; the key alone gives
  `'market' is a dependency of 'gates'`, `"all_stages"` gives `'all_stages' is not one of
  ['leader_and_market']`, `true` the type and the enum messages. The S2 universe and the #35
  EMA50, below.
- **The change.**
  - `src/swing/calculation/setup.py`: `Gates` (one member, `LEADER_AND_MARKET`) and
    `SetupDefinition.gates: Gates | None = None`; the builder accepts `gates` beside the eight
    sections and the optional market section, refuses another value ("gates must be
    'leader_and_market', not 'all_stages'", read as `count_rounding` is) and the key without the
    market section ("gates 'leader_and_market' names the market as a gate of stage 5, but the
    definition has no market section"), and puts it in the canonical definition only when
    present, so `base_reclaim_v1`'s canonical bytes and `definition_hash` `ffaaf7a9…ca61` hold
    unedited. `schemas/setup.schema.json`: the optional `definition.gates` and the
    `dependentRequired`; `$id` unchanged.
  - `src/swing/calculation/funnel.py`: `setup_verdict` refuses a `prior` that is not four
    statuses, reads `_gating_statuses(prior, setup)` (stages 1-4, or stage 2's alone under the
    key) and compares the distance only without the key, an unknown one still counting as a
    missing feature; `_evaluate_setup` names `prior_stages` from the same statuses;
    `RankingRecord`'s sector relative strength and base width are optional, so `evaluate_daily`
    no longer forces them known (`_known` stays on the sector and the relative return);
    `rank_candidates(..., gates=None)` orders by relative return, then id, under the key, else by
    design 01's four keys, refusing an unknown one there ("a ranked value cannot be unknown", the
    text the record raised before); `candidate_snapshot_document` writes the two row values
    through `_optional_text`; `evaluate_daily` names the version on the snapshot; the module,
    `MISSING_PRIOR_STAGES`, `RankingRecord`, `setup_verdict` and `rank_candidates` docstrings.
  - `src/swing/calculation/types.py`: `WatchlistRow`'s two values `Decimal | None`;
    `CandidateSnapshot.canonical_output_contract_version: str = "canonical-output-v1"` (the text of
    `contracts.CANONICAL_OUTPUT_CONTRACT_VERSION`; `types.py` cannot import `contracts`, which
    imports it). `contracts.py`: `CANONICAL_OUTPUT_V2_CONTRACT_VERSION`. `result.py`:
    `canonical_result_document` writes the snapshot's version.
  - `src/swing/reporting/model.py`: `_result_parts`' local `row_value` refuses a null row value
    ("the canonical-output-v2 row HAND-A has no base_width; report-v2 renders no null watchlist
    value"); both builders share it. `artifacts.py`: one docstring clause.
  - `migrations/0010_nullable_watchlist_values.sql` (10 lines; sha256 `e8010cf1…99ea`): `ALTER
    TABLE watchlist_row ALTER COLUMN sector_relative_strength DROP NOT NULL, ALTER COLUMN
    base_width DROP NOT NULL`, with 0009's header style; no literal outside its comment.
  - Tests (24 new items without a database and 1 with it, plus one engine case from Review 2:
    966 → 991 passed and 101 → 102 skipped in the CI form, 1067 → 1093 with the database):
    `test_setup_definition.py` B (the key built and
    hashed beside the market section, a definition without it unchanged; three refusals by the
    schema and by name); `test_daily_funnel.py` S1 and S2 on values (a six-row table under the
    switch definition beside `market_setup`), the count refusal (1, 3, 5), X2, X3, X4, S2 through
    the engine, R, X1, D and, from the review, the unknown distance and the `prior_stages`
    positive side; `test_reporting.py` the refusal (both fields) beside a known v2 row;
    `test_results_persistence.py` DB (`_gated_run`, X1 daily-only under a record built by hand
    naming `canonical-output-v2`, since the version `swing demo` writes comes with #39);
    `test_migrations.py` the 0010 pin; `test_cli.py` the last applied file. One existing test,
    `test_ranking_keys_of_the_watchlist`, gained one narrowing line (`assert
    a1.sector_relative_strength is not None and a1.base_width is not None`, with a comment) for
    mypy: its values became `Decimal | None`; no expected value of `test_daily_funnel*.py`,
    `test_reporting.py` or `test_cli_demo.py` changed (no line of them removed; `test_cli_demo.py`
    untouched).
  - Docs: `setups/README.md` (the key in "File format", its rule, "without `gates`" on the v1
    ranking), `schemas/README.md`, `migrations/README.md` (the 0010 sentence),
    `tests/reference/README.md` (five places), `docs/current-decisions.md` (below). Beyond the
    issue's list of sentences, noted for the owner as #35 noted its view edit: the
    `docs/development.md` artifact row and the `artifacts.py` docstring say `result.json` names
    `canonical-output-v2` under the key, which the code now does (the run record's version is
    #39's).
- **Red before green, six vertical slices** (each run `.venv/bin/python -m pytest -p
  no:cacheprovider -q <files>` under `timeout` and `ulimit -u` of the measured thread count plus
  1,000; the database runs through `make … test` with `PYTEST_ADDOPTS` and
  `SWING_REQUIRE_DATABASE=1`, `.env` inside make). (1) B: `ImportError: cannot import name 'Gates'`
  at collection (exit 2), then `43 passed`. (2) The gates (S1, the count refusal, X2, X3, X4, S2
  through the engine): `11 failed, 2 passed`, the two being the stage-2 row and X4, which stage 2
  already gates under v1; then the three funnel files `177 passed`; X4 falsified by a scratch edit
  `else prior[0:0]` (`2 failed`) and restored (sha256 `7d75620f…` before and after). (3) R and X1:
  `TypeError: rank_candidates() got an unexpected keyword argument 'gates'` and `ContractError:
  setup of SYN-A1 is PASS with a missing feature: prior_stages`, then `179 passed`. (4) D:
  `AttributeError: 'NoneType' object has no attribute 'is_finite'`, then eight files `431 passed`.
  (5) DB, the Compose database started for it (`up -d --wait`, `Healthy`): `1 failed` ("Right
  contains one more item: (10, 'nullable_watchlist_values', 'applied')"), its `NotNullViolation`
  half already passing at 0009; after the file the two pins went red ("Left contains one more
  item: (10, 'nullable_watchlist_values', 'e8010cf1…')"; `'0010 nullable_watchlist_values applied'
  == '0009 market_gate applied'`), then the three database files `109 passed`. (6) The report:
  `AttributeError: 'NoneType' object has no attribute 'value'` (2), then `75 passed`; the first
  version of the test read `candidate["sector_relative_strength"]` (`KeyError`: the values sit
  under `ranking`) and was fixed. `make check` then failed on three long lines of the new tests
  (`ruff format`, which moved only new code) and on six mypy errors (the narrowing line above; the
  report test's `replace(row, **{field: None})` split into two named calls).
- **Hand values.** S1 applies ADR "Status precedence" to the statuses read: under the key
  (FAIL, PASS, FAIL, UNKNOWN) and (UNKNOWN, PASS, UNKNOWN, UNKNOWN) pass, (FAIL, UNKNOWN, FAIL,
  FAIL) is UNKNOWN `prior_stage_unknown`, (FAIL, PASS, FAIL, FAIL) with the market failing on the
  index is FAIL on the index code; v1 reports the prior stages first. S2's one-stock universe
  (`_ema_bars` on EMA_SESSIONS, the cutoff after session 298): closes 60.00 except 100.00 at
  session 289 and 75.00 at the cutoff session; SMA50 `(48 × 60 + 100 + 75) / 50` = 61.1, SMA200
  `(198 × 60 + 175) / 200` = 60.275, R60 `75 / 60 - 1` = 0.25 against a flat proxy, pivot 100.00,
  boundary 60.00, ATR20 `(40 + 40 + 15) / 20` = 4.75, epsilon 0.475, distance 0.25, width `40 /
  75` = 0.53333333 (stage 3 FAIL `base_too_wide`, context), RS20 0 (stage 1 FAIL
  `sector_not_selected`, context); IDX 100.00 then 101.00 (EMA50 5102/51 = 100.03921569) and VOL
  16.99 pass the market. X1-X4 read the values the funnel tests pin: relative returns 0.02391239
  and 0.00835147, widths 0.03012048 and 0.03571429, distances 0.00400000 and 0.00455789,
  accumulation ratios 0.57007503 and 0.61379808, SYN-A4 at position 3 of a count of 2. R: K2 and
  K3 tie on 0.10 and K2 leads by id, then K1; v1 with K3's RS at 0.01 gives K1, then K3 before K2
  (equal RS and relative return, the tighter base). DB: 60 funnel evaluations, as the v1 run.
- **Invariants.** `setups/base_reclaim_v1.json` unchanged (sha256 `1c08062f…9e81`, `definition_hash`
  `ffaaf7a9…ca61`); `migrations/0005_run_results.sql` and its pin `b896bd46…` unchanged;
  `reasons.py` (`Stage`) unchanged; `BASELINE_RESULT_HASH` `aafd5feb…eaca5` held by
  `test_replay.py`, `test_results_persistence.py`, `test_cli_demo.py` and `test_mvp_acceptance.py`.
  The demo's artifact bytes, measured with a scratch probe (`fixed_run_context`, a fresh database,
  `swing db upgrade` and `swing demo` through `swing.cli.main`, run through `make … test` with
  `PYTEST_ADDOPTS` and `-c /dev/null`) on a detached worktree of `ad0e887` (migrations to 0009) and
  on this tree, `swing` imported from each tree's `src`: the same sha256 on both, `report.html`
  `e4e3b14b…`, `report.json` `c124b183…`, `result.json` `aafd5feb…eaca5`, `run.json` `20c9556e…`,
  `setup.json` `1c08062f…`.
- **Review against the issue** (`mattpocock-skills:code-review`, two read-only subagents in
  parallel; the issue body as the spec; the root, `calculation` and `reporting` `CLAUDE.md` files
  and decimal-v1/utc-v1 as the standards; the diff `git diff HEAD` plus the untracked 0010).
  Standards: no hard violation; six judgement calls. Taken: one predicate for the key at every
  site (`rank_candidates` had tested `gates is Gates.LEADER_AND_MARKET` where the others test
  `setup.gates is None`); `_gating` renamed `_gating_statuses`, which names what it returns; the
  key read as `count_rounding` is (`named not in Gates`, then `Gates(named)`; the B regexes
  follow). Spec: every hand value re-derived and no wrong behaviour; three partial items, all
  taken: an unknown distance under the key had no test (a mutant `quantized is None and
  setup.gates is None` survived), now one; the `prior_stages` name had only its negative side
  under the key, now an engine case (SYN-A2's R60 gap and an accumulation minimum of 0.62: UNKNOWN
  `prior_stage_unknown` naming `prior_stages` under the key, FAIL `prior_stage_failed` under v1);
  the DB test now counts the 60 funnel evaluations. Each new pin falsified by a scratch edit of
  `funnel.py`, restored with its sha256 `1564774a…` compared: the distance mutant `1 failed, 1
  passed`; `gating = statuses` `2 failed` (X1 and the new case, "setup of SYN-A2 is UNKNOWN without
  a missing feature"); the mixed `FAIL not in statuses`, the reviewer's case, `1 failed, 147
  passed`, only the new case. The view's Result line was reordered so "v1 results stay
  byte-identical" no longer reads as pending. Not taken, under Not done.
- **Review 2 (2026-10-12, the owner's review prompt, the reviewing session as lead).** The
  built-in `/code-review max`: its fork returned before its lead phase, so its ten finders'
  reports were read as lead (no high finding; their candidates are the items below). The lead's
  evidence, each command in the Verification table: the `evaluate_daily` dump diff of #24's recipe
  (a `-p` plugin dumping every call of the non-database suite as a generic walk of the snapshot,
  1,310 variants on the first v1 call of each funnel file: bar drops at nine offsets per
  instrument and basis, no benchmark, no proxy, no actions, no next session, six setup variants,
  the ATR-249 fallback, two splits, five market configurations; and every
  `canonical_result_document`) at the `ad0e887` worktree and on this tree: 1,430 records
  byte-identical, every one naming `canonical-output-v1`, the 12 tree-only records from the seven
  new tests; the gated path on the same kinds of variant under `_switch_definition()` beside the
  same rules without the key (1,346 engine runs, 4,805 stage-5 evaluations): every stage-5 verdict
  equal to a hand rule on the statuses read (v1's rule checked on the twin run), the sectors,
  stages 1-4 and the stage-5 values and thresholds identical between the two runs, the distance
  recorded whenever pivot and close are and never gating, `max_pivot_distance` reported, a PASS
  naming nothing, `prior_stages` named exactly when stage 2 is UNKNOWN, the watchlist the PASS set
  by relative return then id cut at `max_rows`, a row value None exactly when its stage's key is,
  the version v2 and absent from the snapshot document: 0 violations; `rank_candidates` on ties
  (id order), `max_rows` 0 (everything beyond, ranked) and an unknown relative return
  (`TypeError: bad operand type for unary -: 'NoneType'` on both paths, HEAD's v1 key alike);
  the builder on the shipped, a market and a gated document (the canonical bytes equal the raw
  definition's; the gated bytes are the market bytes plus the 28-byte
  `"gates":"leader_and_market",` member) and the key's error paths through `load_setup_file` and
  the builder (`null`, `[]`, `1`, `""`, the upper-case and the trailing-space spellings refused
  by the schema's type or enum and by name; beside `market: null` or `[]` the market section's
  own refusal comes first, the right order); the report refusal through `build_replay_report` for
  both fields, and a known v2 result rendering byte-identical `report.json` and `report.html` (the
  run section names the record's version); 0010 on a database holding the fixture's v1 rows
  stored at 0009 (applied, the rows and the run row unchanged, a second apply `skipped`, the two
  columns `YES` beside the other two `NO`, `swing db upgrade` printing `0010
  nullable_watchlist_values skipped` last) and the 0010 test red against HEAD's migration files
  (`Right contains one more item`, its NotNullViolation half passing first); the interim end to
  end on a throwaway database (`swing demo --setup` a gated file: exit 0, `run.json` naming v1
  beside `result.json` naming v2, the stored `calculation_run` v1 beside the stored document v2,
  stage 5 UNKNOWN `bars_missing` for SYN-A1 and SYN-A2 and FAIL `prior_stage_failed` for the
  other seven members, an empty watchlist, the report `insufficient_data`; `swing replay`
  `reproduced` with the recomputed document naming v2; `swing verify` `equal: canonical-output-v1
  58dfc016…`); 20 in-memory mutants (an import hook; the prompt's list plus call-site ones) and
  two file mutants (the schema's `dependentRequired` removed, 0010 dropping one column), each run
  over the touched files and a survivor over the suite: 18 and 2 killed by exactly the issue's
  tests; `make web-build`, `make web-test` (12 passed) and `make compose-check`.
  - Two mutants survived the whole suite, both test gaps: the row's `base_width` written through
    `canonical_numeric_text` (no test wrote a null base width through the document) and the
    snapshot's default version literal swapped (`test_reclaim.py`'s pin reads an engine snapshot,
    whose version `evaluate_daily` sets). The owner chose both fixes:
    `test_an_unknown_base_width_is_context_and_written_as_null_under_the_gates_key` (a 201-session
    consolidation window and SYN-A1's split-adjusted bar 200 sessions back dropped: stage 3 alone
    UNKNOWN `bars_missing` naming `base_width_201`, since stage 2's SMA200 reads 199 sessions back
    and stage 5's base and ATR20 at most 20; stage 5 PASS; the row's width None and
    `"base_width":null` once in the document beside SYN-A2's known width, equal to its stage-3
    value; under v1 UNKNOWN `prior_stage_unknown` and an empty watchlist) and one assert in
    `test_a_v2_row_with_a_null_value_is_refused_naming_the_version` pinning the hand snapshot's
    default to `CANONICAL_OUTPUT_CONTRACT_VERSION`; a clause in `tests/reference/README.md`.
    Rerun, each mutant fails exactly its new test. Counts 991 passed, 102 skipped; 1093 with the
    database.
  - The owner's round (one AskUserQuestion): the version pair (the manifest names v1 and the
    snapshot v2, with no comparison in `attach_result`, the finders' main candidate, confirmed by
    the end-to-end probe) deferred to #39 as Not done already names it, no cross-check now and no
    comment on #39; a v1-labelled hand-built snapshot with a null row value noted under Not done;
    part B; part C's C1, C2 and C4. Not taken, under Not done: the style suggestions. The review
    prompt's Scope sentence "no line of any test file was removed except the two #36 import lines
    reflowed and the `_statements` docstring" omitted `test_cli.py`'s replaced 0009 pin line; this
    entry's own claim (the three files above) holds.
- **Records.** This entry and its row. `docs/current-decisions.md`: the four Pending (M3-03)
  passages now say what is in code (the stage-5 gates, the ranking, the v2 result with replay and
  verify still Pending for M3-06, and the `leader_reclaim` bullet), in place: 449 lines, 34,460
  characters. No ADR section (above). `docs/design/06-mvp-scope.md`'s M3-03 row stays `open` until
  the owner closes #36.
- **The #33 C2 commit's CI run** (the C2 entry left it to the session report): `ad0e887` ran as CI
  38270153966, `completed`, `success`, `headSha` `ad0e887f…` (`gh run view 38270153966 --json
  status,conclusion,headSha,displayTitle`, exit 0).

## Verification (with exit codes)

Machine-local overrides as in the #33 entries: `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…`, `UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000 (1,228 to
1,616 threads); `.env` sourced only inside make's recipe, no `POSTGRES_*` variable in the shell.
The Compose database was started for the database slices (`docker compose -f compose.yaml -f
compose.local.yaml up -d --wait --wait-timeout 60 db`, exit 0, `Healthy`) and is stopped at the end.

| Command | Exit | Result |
|---|---|---|
| `uv … run --frozen --offline python <scratch>/probe36.py` | 0 | the probes above |
| first pass: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | `All checks passed!`, `218 files already formatted`, `Success: no issues found in 88 source files`, `All matched files use Prettier code style!`; `988 passed, 102 skipped in 38.73s`; `Resolved 34 packages`; no output |
| first pass: `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted | 0; 0 | `1090 passed in 136.01s (0:02:16)`, no skip; `0` |
| the artifact-bytes probe on the `ad0e887` worktree and on this tree (`make … test`, `PYTEST_ADDOPTS`) | 0; 0 | `1 passed` each, the five sha256 above equal |
| after the review: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null migrations/0010_nullable_watchlist_values.sql` | 0; 0; 0; 0; 1 | the four check lines; `990 passed, 102 skipped in 36.20s`; `Resolved 34 packages`; no output; nothing printed (the two sides differ) |
| after the review: `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted | 0; 0 | `1092 passed in 126.67s (0:02:06)`, no skip; `0` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after the entry's first version, that row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry and on 0010; `git diff HEAD \| grep -c 'ponytail:'`; `git status --porcelain` | 0; 0; 1, 1; 1; 0 | the four check lines, `219 files already formatted`; no output; nothing printed (the two sides differ); `0`; the 21 modified files, 0010 and this entry |
| Review 2: `make … web-build`; `make … web-test`; `make … compose-check` | 0; 0; 0 | `✓ built in 339ms`; `12 passed (17.3s)`; no output |
| Review 2: the dump diff, `python -m pytest -q -p dump36 -p no:cacheprovider tests` at the `ad0e887` worktree and on this tree, then `compare36.py` | 0; 0; 0 | `966 passed, 101 skipped`; `990 passed, 102 skipped`; 1,430 common records, 0 differing, 12 tree-only from the seven new tests |
| Review 2: `gated36.py` (the gated path under variants); `probe_rank36.py`; `probe_builder36.py`; `probe_report36.py` | 0; 0; 0; 0 | 1,346 engine runs, 4,805 stage-5 evaluations, 0 violations; the outputs above |
| Review 2: `probe_db36.py` and `e2e36.py` through `make … test` with `PYTEST_ADDOPTS` and `SWING_REQUIRE_DATABASE=1`; `swing_test_%` counted | 0; 0; 0 | `1 passed` each; `0` |
| Review 2: the 0010 test against HEAD's migration files (`-p migdir36`, `MIGDIR=<worktree>/migrations`, through make) | 2 | `1 failed`: `Right contains one more item: (10, 'nullable_watchlist_values', 'applied')` |
| Review 2: the new test files collected at the `ad0e887` worktree (slice 1's red) | 2 | `ImportError: cannot import name 'Gates'` |
| Review 2: `run_mutants36.py` (20 in-memory mutants); the schema file mutant (`test_setup_definition.py`); the 0010 file mutant (`test_migrations.py`; the 0010 test through make) | 0; 1; 1, 2 | 18 killed, `M6b` and `M18` survived the suite; `1 failed, 42 passed`; `1 failed, 40 passed, 11 skipped`, `1 failed` (`('base_width', 'NO')`); both files restored, sha256 equal |
| Review 2, after the two tests: `run_mutants36.py M18_default_v2 M6b_width_text_not_optional`; `python -m pytest -q test_reporting.py test_daily_funnel.py` | 0; 0 | both killed, each by its new test only; `146 passed` |
| Review 2, after the two tests: `make … check` (the first run: mypy on the new test's document read, fixed with `json.loads`); `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 2, then 0; 0; 0; 0 | the four check lines; `991 passed, 102 skipped in 34.29s`; `Resolved 34 packages`; no output |
| Review 2, after the two tests: `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1200`); `swing_test_%` counted | 0; 0 | `1093 passed in 129.50s (0:02:09)`; `0` |
| after the Review 2 edits, that row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry and on 0010; `git diff HEAD \| grep -c 'ponytail:'`; `git status --porcelain` | 0; 0; 1, 1; 1; 0 | the four check lines, `219 files already formatted`; no output; nothing printed (the two sides differ); `0`; the 21 modified files, 0010 and this entry |
| part B: `git fetch origin`; `git rev-parse HEAD origin/main`; `git commit` (the code, contracts, tests and their docs, 20 files: 1338fac); `git commit` (the records, 3 files: bb90cf0) | 0; 0; 0; 0 | both `ad0e887`; `git status --porcelain` empty after the two commits |
| part B: `git push origin main`; `gh run watch 38298163592 --exit-status`; `gh run view 38298163592 --json status,conclusion,headSha` | 0; 0; 0 | `ad0e887..bb90cf0`; `completed`, `success`, `bb90cf0…`; the log's `991 passed, 102 skipped in 63.79s` |
| part B: `gh repo view --json visibility`; `gh issue close 36 --reason completed --comment …`; `gh issue view 36 --json state,stateReason,closedAt,comments` | 0; 0; 0 | `PRIVATE`; `Closed issue onurqnel/swing-trade#36`; `CLOSED`, `COMPLETED`, `2026-10-12T19:33:09Z`, comment `issuecomment-6131230347` (hygiene grep clean) |
| part B: the M3-03 row of `docs/design/06-mvp-scope.md` set to `closed`, `–` | – | 14,527 characters, 240 lines (within 15,000) |
| after this entry's last edit, this row included: `make … check`; `git diff --check` | 0; 0 | the four check lines; no output |

## Not done

- **This record's own commit, push and CI** (`Record the push, CI run and close of issue #36`):
  made after this entry's last edit, so the next entry or the session report names its run, as
  this entry names the #33 C2 commit's.
- **The run record's version, replay and verify (#39, M3-06; Out of scope)**: `start_run_record`
  names `canonical-output-v1` for every run, so a `swing demo --setup <file with gates>` writes a
  v1 `run.json` beside a v2 `result.json`; `swing verify` prints `canonical-output-v1` for any
  equal pair; replay refuses a record that names v2. The market ids are not in the run
  configuration either, so through the CLI a run under the key has an empty watchlist (the market
  is UNKNOWN), and the report refusal is reached only through `build_original_report` and
  `build_replay_report` called directly until then.
- **#37, #38, #41, #42 (Out of scope)**: the per-row context block, the values beside each event,
  the report for v2 results (the refusal is the interim), the setup file and `max_rows` 33.
- **The refusal through `build_replay_report`**: not tested apart; it shares `_result_parts`'s
  check with `build_original_report`, which the test reaches.
- **Review suggestions not taken.** Standards: the v2 constant's name beside the unnumbered v1
  one (the v1 docstring's "pinned in every run manifest" is still true until #39); the `F, P, U`
  aliases of the S1 table (they keep its six rows readable); the duplicated shapes of #35's test
  helpers (`market_setup`, `_with_market_section`: folding them would edit #35's tests for no
  behaviour); `RankingRecord` and `WatchlistRow` carrying the same keys (the shape predates #36);
  the version held by both the snapshot and the manifest (#39). Spec: dropping the
  `development.md` and `artifacts.py` clauses until #39 (kept: they describe what `result.json`
  names now). Review 2's, not taken: `rank_candidates`' defaulted `gates` (its six v1 call
  sites stay unedited); the `RankingRecord` summary line beside its two optional fields;
  `row_value` taking the row for its id; the S2 engine test building its universe twice
  (175 ms each); the 0010 test ingesting the fixture for the foreign keys (the criterion says
  through `persist_run`); the thirteen prose copies of the gates rule; the v1 literal default's
  home in `types.py` (pinned to the constant by the new assert instead); the `_record` and
  `_gated_run` reuse points and the nested `record` builder (C4's).
- **The version carried twice (#39)**: `attach_result` compares the run id, the setup triple,
  the dataset hash, the cutoffs, the stage-6 presence and the result hash, never the manifest's
  version with the snapshot's, so a gated `swing demo` stores a v1 `calculation_run` beside a
  v2 result document (Review 2's end-to-end probe); the owner deferred the cross-check to #39.
  Once #39 adds the market ids, a gated run with a null row value would be stored and then
  refused by the report after the commit (`run … is stored, but its artifacts could not be
  written`), the cost of the #41 interim.
- **A v1-labelled null row value**: `candidate_snapshot_document` writes null under any version
  and `canonical_result_document` names what the snapshot carries, so a hand-built snapshot at
  the default version with a None row value gives a v1-named document holding a null (HEAD
  raised `AttributeError` by accident), and the report refusal then names v1; unreachable from
  `evaluate_daily` (v1's `_known` in `rank_candidates`); no check added (Review 2).
- **An unknown relative return at `rank_candidates`**: `TypeError: bad operand type for unary
  -: 'NoneType'` on both paths, unchanged from HEAD's v1 key and unreachable from the engine
  (stage 2 PASS needs the value); the class of the unfiled setup-verdict-inputs draft; the
  `_known` wrap not taken (Review 2, C3).
- **C5, C6 and C7 not chosen (Review 2)**: the design README's Storage row (0010 has no ADR
  section; `migrations/README.md` is its record), the Turkish page's two #35 sentences, and a
  dated comment on #39 (the facts above travel in #36's close comment).
- **`ponytail:` markers**: none; `git diff HEAD | grep -c 'ponytail:'` prints `0`, and in this
  untracked entry the string appears only in this bullet and in the Verification rows that record
  the search.
