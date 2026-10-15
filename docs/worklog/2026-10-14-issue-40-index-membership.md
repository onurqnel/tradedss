# 2026-10-14: Issue #40: the dated index-membership input kind and the universe gate

## Work

- **Trigger.** M3-07 (#40), the first open work-order row, with no blocker (#39, its file sequence,
  closed); worked as `/work-issue 40`. Read first: the root `CLAUDE.md` and the `calculation`,
  `ingestion`, `replay` and `reporting` directory files, the issue and its one comment (#39's note:
  the optional fixture block, the two dispatches, the 406-byte document, the tests that extend the
  demo dataset), `docs/current-decisions.md` (Deferred and the touched areas), the ADR `decimal-v1`,
  `utc-v1`, #14, #19, #20 and 2026-10-07 sections, the per-area rows and design 07, and the last two
  entries (#39 C1 and C6). The issue's line references, written at `8c2b648`, have drifted (at
  `be0f971`: `_evaluate_universe` at `funnel.py:519`, `_membership_at` at `:1523`, `_status` at
  `:1579`, the vocabulary test at `test_manifest_contract.py:161`, the CLI's last-file pin at
  `test_cli.py:153`), and the next free migration number is 0011. No conflict between the issue and
  the design was found. A planning-with-files plan (`.planning/2026-10-14-issue-40/`) carried the
  issue; it was deleted after this entry.
- **Owner decisions (2026-10-14, one AskUserQuestion round, the grilling skill loaded; each the
  recommended option; recorded in the ADR section of this date).**
  1. Open point 1: the membership check comes right after the instrument type: the failing checks
     run type, membership, price, dollar volume, history, and the unknown ones
     `index_membership_unknown` before `bars_missing`.
  2. Open points 2 and 4: the issue's names (`index_membership_file`, `IndexMembership`,
     `universe.index_ids`, `universe_not_index_member`, `index_membership_unknown`,
     `index_membership` and the two sentences) and no new recorded value or threshold.
  3. Open points 3 and 5: of a binding's rows (`instrument_id`, `index_id`, `valid_from`,
     `source`) known at `as_of` only the one with the greatest `known_at` counts;
     `index_membership` keys on those four plus `known_at` and compares `valid_to`; two rows of one
     binding learned by the cutoff at one instant with different ends are refused with a
     `ContractError`, as #20 refuses a revision tie.
  4. The test seams below, and the agent starts the Compose database for the PostgreSQL runs and
     stops it after.
- **Measured before writing code.** P1, `uv run --frozen --offline python` on a scratch
  `StrEnum` with the seventh member: `json.dumps` gives `"index_membership_file"` (alone and
  inside a dict), `str()` and an f-string give the value, `==` and `hash` match the text's, and
  the text maps back to the member. P2, a `git worktree` of `be0f971` with only the member added
  and `.venv/bin/mypy` (1.20.2) run from it: 4 errors, `_loader_for` (`dataset.py:616`) and
  `resolve_recorded_inputs` (`original.py:218`) each `Argument 1 to "assert_never" has
  incompatible type "Literal[InputKind.INDEX_MEMBERSHIP_FILE]"; expected "Never"  [arg-type]`, and
  a probe `match` without a wildcard, `Match statement has unhandled case for values of type
  "Literal[InputKind.INDEX_MEMBERSHIP_FILE]"  [exhaustive-match]`, beside that probe's own
  `Missing return statement  [return]`. `tests/typecheck/input_kind.py`
  reported nothing new with a second kind missing (its ignored `[arg-type]` still fires), so its
  rule "omits exactly one kind" is kept by hand: the static case names the new kind beside the
  sector memberships and still omits `claim` alone. The worktree was removed.
- **Code.**
  - The kind: `types.InputKind.INDEX_MEMBERSHIP_FILE`, the schema enum, `INPUT_KINDS` (after the
    instruments its rows reference) and the static case.
  - The contract and the file: `types.IndexMembership`, `contracts.make_index_membership`
    (`_validity_window`, `to_utc_instant`, no mapping version), and
    `market_data.INDEX_MEMBERSHIP_COLUMNS` with `parse_index_membership_file`.
  - The key: `setup.UniverseRule.index_ids` (None without the key, no threshold), the builder's
    optional `universe.index_ids` (`_text_tuple`, file order) and the schema property.
  - The reasons: `UNIVERSE_NOT_INDEX_MEMBER` and `INDEX_MEMBERSHIP_UNKNOWN`, with their
    `REASON_TEXT` sentences.
  - The engine: `DailyInputs.index_memberships` (default None, no source),
    `MISSING_INDEX_MEMBERSHIP`, `_index_members_at` (decision 3, the rows kept per binding under
    the alias `_Binding`) and the check in `_evaluate_universe` (decision 1).
  - Replay: the kind's arm in `resolve_recorded_inputs`, None until the record lists the kind.
  - Storage and ingestion: `ENSURED["index_membership"]`, `insert_index_membership`, the arm of
    `_loader_for`, and `migrations/0011_index_membership.sql` (the table and the replaced reason
    CHECK; sha256 `03b2704b0719143d3b5b4eb1e10792e5a87a47bf8054752c3bd311ddda8171d9`).
- **Tests, each observed red first.**
  - Case 9: the hand literal of
    `test_the_input_kind_vocabulary_is_the_schema_enum_and_the_ingestion_table` gained the kind
    before any code changed: `1 failed, 7 passed` (`Extra items in the right set:
    'index_membership_file'`). It is a hunk of `test_manifest_contract.py` alone, kept for its own
    commit. With the enum, the schema enum and the table: `30 passed`, and mypy in the tree
    reported `dataset.py:617` and `original.py:218` until both arms existed.
  - Case 6, `test_bar_csv_grammar.py` (one binding read by header in both column orders; an empty
    validity window, a missing, unknown or duplicate column, a header without rows and an
    offset-less instant rejected): red at collection (`cannot import name
    'parse_index_membership_file'`), then `56 passed`.
  - Cases 1–5 and 10 and the cases of decisions 1–3, `test_daily_funnel_boundaries.py`, on the
    hand universe with base_reclaim_v1 plus the key naming `IDX-NDX` (built with `replace`): red at
    collection (no `ReasonCode` member); with the codes, the key and the field but no gate,
    `12 failed, 43 passed` (the cases whose outcome differs from no gate); with the gate
    `55 passed`. Case 3's report headline rests on the unchanged `reporting/model.py` `_outcome`
    and its pin, HAND-B of `test_reporting.py`'s headline test (an instrument whose last evaluation
    is a universe UNKNOWN reads as insufficient data).
  - The key, `test_setup_definition.py`: `5 failed, 51 passed` (the schema's `Additional
    properties are not allowed ('index_ids' was unexpected)`, the builder's `universe has unknown
    keys: index_ids`), then `56 passed`.
  - Case 8, `test_replay.py`: `Expected code to be unreachable, but got:
    <InputKind.INDEX_MEMBERSHIP_FILE: 'index_membership_file'>` from the resolver's
    `assert_never`, then `1 passed`.
  - Storage: without a database the vocabulary pin of `test_results_persistence.py` (`Extra items in
    the left set: '0011_index_membership.sql'`); with the Compose database `test_core_storage.py` at
    collection (`cannot import name 'insert_index_membership'`), the 0011 case (`Right contains one
    more item: (11, 'index_membership', 'applied')`), `test_cli.py` (`0010 nullable_watchlist_values
    applied`) and case 7 of `test_fixture_ingestion.py` (`Expected code to be unreachable` from
    `_loader_for`); with 0011, the adapter and the arm, `test_migrations.py`'s list (`Left contains
    one more item: (11, 'index_membership', …)`) before its checksum pin. Three pins followed beyond
    the issue's three: the 0010 case's second apply ran into 0011 and now stops at 0010 as the
    0007–0009 cases do, and `test_upgrade_creates_the_core_tables` lacked the table, both red first;
    the `ENSURED` specification of `test_core_storage.py` gained the table's key and compared
    column, written with the issue's pins and red only as the module's collection `ImportError`.
    Case 7's later file adds a closing row learned later, stored beside the open one (decision 3),
    which the issue's other key would have refused as a conflict.
- **Mutants** (scratch import hook, each over `test_daily_funnel_boundaries.py`,
  `test_replay.py`, `test_setup_definition.py` and `test_bar_csv_grammar.py`, no `POSTGRES_*`,
  four at a time, each with a marker file proving its module loaded with the anchor found once;
  every mutated text was compiled beforehand). Run 1, 17 mutants of the
  predicate, the check order, the source handling and the replay arm: 16 killed; M10 (the binding
  grouped without its source) survived with `251 passed`, so decision 3's per-source grouping was
  unpinned, and M09's kill was, by construction, a `TypeError` of the mutant itself (text in the
  `valid_from` slot compared with an instant; the error was not captured). Added
  `test_a_closing_row_of_one_source_leaves_another_sources_binding` (green unmutated) and rewrote
  M09 to group without `valid_from` while carrying it: M09 then fails the successor test alone and
  M10 the new test alone. Run 3, after the review's refactor of `_index_members_at` with the
  anchors moved: 17 of 17 killed, each live; the kill map is in the table below.
- **Review (step 5, `mattpocock-skills:code-review`, two read-only agents over `git diff HEAD`
  plus 0011).** Spec: every in-scope item, cases 1–10 and decisions 1–4 implemented, no code
  defect; taken: the ADR's pin count (three beyond the issue's three, not two) and the tie wording
  "by the cutoff" (ADR, `setups/README.md`). Standards: taken: `_index_members_at` keeps the rows
  per binding instead of anonymous tuples read by position, the `_Stock.index_member` comment, the
  resolver's arm `.extend`s like the others, the outcome annotations admit `None`, `_listed`
  became `_with_index_source`, and the two test helpers reuse `_with_definition_keys` and
  `test_daily_funnel._shipped_with`; the worklog and the vocabulary commit are this entry and the
  owner's commit (Not done). Not taken, under Not done: two smells.
- **Correction after the first record.** The comment of
  `test_the_index_membership_predicate_at_the_cutoff` gave S5-PIVOT's 20-session median dollar
  volume as 97 x 500,000 = 48,500,000; plain `Decimal` over the twenty close x volume values of
  index 180..199 (read by hand from the test's literal) gives 96 x 800,000 = 76,800,000, the 10th
  and 11th sorted values. Both clear 20,000,000, so no assertion changed; the comment now says
  76,800,000.
- **Documents.** The ADR section "The dated index membership and the universe gate (2026-10-14,
  issue #40)". `docs/current-decisions.md`: the seven kinds, the `index_membership` identity in the
  idempotency bullet (the ingestion area's Pending line folded into it), the gate under
  `universe.index_ids`, and the Nasdaq-100 item of `leader_reclaim` in code; 450 lines and 34,933
  characters, within the view's 450 and 35,000, and a word diff shows only those changes and the
  `[im]` link. Design 02's membership row (14,982 characters, within 15,000). The per-area table:
  the section cited in the Contracts, Storage, Market-data ingestion (with 07 "Universe"), Daily
  funnel and Replay rows. `setups/README.md`, `schemas/README.md`, `migrations/README.md` and
  `tests/reference/README.md`. `setups/base_reclaim_v1.json` stays `1c08062f…9e81`; `fixtures/` and
  `scripts/` are untouched.
- **Review 2** (2026-10-14, the owner's review prompt; the built-in `/code-review max` read as
  lead: ten finder angles, one verifier per candidate and a gap sweep). No value is wrong and no
  code defect was found: 14 low findings, 7 confirmed, 5 plausible and 2 from the sweep, none
  refuted. The lead's evidence, by the prompt's items:
  1. A dump plugin (#39's, with `index_ids` walked only when set) over the non-database suite at a
     detached worktree of HEAD (1049 passed, 108 skipped) and on this tree (1084 passed, 110
     skipped): 5,043 HEAD records (5,041 compared, the two bookkeeping records skipped), 0 missing
     and 0 differing on the tree, the 112 tree-only records all from 23 new test ids of #40. A quiet
     pass on the tree re-ran each of the 124 calls whose definition names no index under four
     sources (empty; every instrument bound to IDX-NDX; to IDX-OTHER; a tie and a closing row): 496
     of 496 identical, so base_reclaim_v1 and every definition built in code (count form, market,
     gates, context) keep their bytes.
  2. The kind end to end through `swing.cli.main` with `fixed_run_context`, each case on its own
     throwaway database: a copy of the demo fixture plus a hand file binding SYN-A1 to SYN-A10
     (its entry sorted into `inputs`, the sector file's receipt, the manifest hash recomputed:
     `0068e0fa…`) under base_reclaim_v1 plus `universe.index_ids` `["IDX-NDX"]` (`2117ead6…`):
     `db upgrade`, `demo`, `replay` and `verify` each exit 0; 10 `index_membership` rows and a
     `succeeded` attempt (10 read, 10 inserted); `persist_run` stored SYN-B1 and SYN-B2 as
     universe FAIL `universe_not_index_member`; the watchlist SYN-A1, SYN-A2; `reproduced`;
     `equal: canonical-output-v1 47a667b1…`; the sentence in the demo's and the replay's
     `report.json` and `report.html`. The demo dataset without the file: stored rows
     `index_membership_unknown` for SYN-A1 to SYN-A10 (SYN-A8 naming `median_dollar_volume_20`
     too: decision 1), known failures FAIL naming the membership (SYN-B1 price, SYN-B2 dollar
     volume, the three ETFs type), the insufficient-data headline ("10 instrument(s)"),
     `reproduced`, `equal: canonical-output-v1 a7c44af4…`, the other sentence in both reports. A
     binding of GHOST, which the dataset does not list: `swing demo` exits 1 on the foreign key
     (a `rejected` attempt, no run, no row).
  3. Every expected value and arithmetic claim of the new tests, re-derived with plain `Decimal`
     from rows typed by hand (35 checks): among them the median 96 x 800,000 = 76,800,000 (five
     values below it, eight above), RS20 0.01696353, case 7's counts, the 61 resolved inputs and
     0011's 36 codes, 0009's 34 plus the two.
  4. Decision 3's edges: 16 cases in every input order (812 orders) each give one outcome and one
     message; a tie in an index the key does not name, or learned after the cutoff, is never
     refused (one learned at the cutoff is); rows of an unlisted instrument move no byte (720
     orders), and a tie among them refuses the run, as #20 refuses tied bars of an unlisted
     instrument (probed). An oracle written from decision 3's wording agrees with
     `_index_members_at` on 3,000 random row sets in 37,676 orders, 300 of them through
     `evaluate_daily`.
  5. Storage mutants through `make … test` with the database: `ENSURED` without `known_at` (moved
     to the compared columns) is killed only by the `ENSURED` specification pin, since 0011's
     UNIQUE keeps the behaviour; the loader storing through the sector adapter (each row
     converted) and the kind loaded before the instruments are killed by case 7; a copy of 0011
     without `known_at` in its UNIQUE (a scratch migrations directory) by case 7 ("conflicted
     with a row outside its identity columns") and three checksum and list pins; a control too.
  6. The 17 mutants above killed again with the same counts, and a control. Of eleven more, the
     parser and validity-window mutants and an unknown without its missing name were killed;
     M18–M21 (a one-pass tie check, the first named index only, the binding without its index,
     the replay keeping the last file) and M22–M25 (an empty `index_id` or `source`, a `|` in
     the instrument id, a naive `known_at`, each let through by the contract) survived the whole
     non-database suite, as did the sector constructor's twins of M22–M25. Scratch hand cases,
     one per survivor, each failed under exactly its own mutant.
  7. A read-only agent checked this entry against the transcript: all 56 exit cells and about 50
     figures held; ten precision points, all taken below.
  8. `make web-build`, `make web-test` and `make compose-check` were not needed: no web or Compose
     file changed.
- **Owner decisions of Review 2 (2026-10-14, AskUserQuestion):** a first question took the
  owner's yes to start the Compose database for items 2 and 5; the round then chose T1 (the
  decision-3 and key pins), T2 (the gate's hand values), R1 (the view's and the ADR's wording), R2
  (this entry's and the test README's precision), the close-out, and C1 (the end-to-end run as a
  test) and C2 (notes on #42 and #41) after it. Not taken: T3 (the contract-boundary cases), T4
  (the test cleanups and a guard for the static case), C3–C10 (Not done).
- **Review 2's changes.**
  - T1: the tie test runs every input order; a new test under a key naming IDX-NDX and IDX-SPX (a
    binding to the second counts, IDX-SPX's closing row learned later ends no IDX-NDX binding,
    rows of the two indexes learned together are no tie); in `test_replay.py` a record with two
    membership files resolves the rows of both (`_index_membership_file` takes the stock
    numbers). Red: M18–M21 survived the suite; green: each now fails exactly its new test.
  - T2: the gate test asserts both evaluations' values and thresholds by hand (97, 76,800,000 and
    200 against 5, 20,000,000 and 200); a mutant adding 1 to every cutoff close left it green
    before and fails it after.
  - R1: the view's universe line names decision 3's last row and keeps "v1 … NYSE + NASDAQ" (the
    2026-10-07 decision the first record dropped); it takes two lines, so the Stage-6 "Bars"
    paragraph was re-wrapped, words unchanged, to stay at 450 lines (34,988 characters). The ADR
    section: without a source no stock FAILs `universe_not_index_member` (a known failure still
    FAILs), and the #14 sentences are superseded, not edited.
  - R2: the fact check's points (row labels and the missing row, "each red first", the thread
    counts, P2's fourth error, the marker, M09, `be0f971`, the `[im]` link); the test README's
    current vocabulary (0011) and its #40 sentences; the `setup.py` reason under Not done.
  - The final sweep of 30 mutants over the four touched files: 26 killed, each live; M22–M25
    survive (T3 not taken).

## Verification (with exit codes)

Machine-local overrides as in the #39 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the thread count measured inline plus 1,000; the
counts printed were 1,257 and 1,238, and 1,249 to 1,642 in Review 2). The database output passed
through `grep -iv password`; `swing_test_%` was counted before and after each database run.

| Command | Exit | Result |
|---|---|---|
| P1: `uv run --frozen --offline python <scratch>/p1_strenum.py` | 0 | the renderings above |
| P2: `git worktree add --detach <scratch>/wt-probe HEAD`; `.venv/bin/mypy` there; `git worktree remove --force <scratch>/wt-probe` | 0; 1; 0 | `be0f971`; `Found 4 errors in 3 files`; removed |
| case 9 red, then green: `uv run … pytest … test_manifest_contract.py -k vocabulary`; the file; `uv run … mypy` | 1; 0; 1 | `1 failed, 7 passed`; `30 passed`; `Found 2 errors in 2 files` |
| case 6: `uv run … pytest … test_bar_csv_grammar.py`, red then green | 2; 0 | `1 error` (the `ImportError`); `56 passed` |
| cases 1–5, 10, decisions 1–3: `uv run … pytest … test_daily_funnel_boundaries.py`: at collection, with the codes but no gate, with the gate | 2; 1; 0 | `1 error`; `12 failed, 43 passed`; `55 passed` |
| the key: `uv run … pytest … test_setup_definition.py`, red then green (with the boundaries file) | 1; 0 | `5 failed, 51 passed`; `111 passed` |
| case 8: `uv run … pytest … test_replay.py -k index_membership`, red then green | 1; 0 | `1 failed`; `1 passed` |
| storage without a database: `uv run … pytest … test_results_persistence.py`; after 0011, with `test_migrations.py` | 1; 1 | `1 failed, 16 passed, 25 skipped`; `1 failed, 57 passed, 36 skipped` (the list pin) |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db` (decision 4) | 0; 0 | `Exited (0) 47 minutes ago`; `Healthy`; `swing_test_%` 0 |
| storage with the database: `PYTEST_ADDOPTS="… <four modules> -k …" SWING_REQUIRE_DATABASE=1 make … test`; without `test_core_storage.py` | 2; 2 | `1 error` (collection); `3 failed` (the 0011 case, the CLI, case 7) |
| the five storage modules with the database after 0011, the adapter and the arm | 2 | `2 failed, 152 passed` (the 0010 case's apply, the table set) |
| `make … check` (first); after `ruff format` on the changed files | 2; 0 | `Found 4 errors` (E501 in tests); the checks and the web check |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1500`) | 0 | `1193 passed in 167.05s`; `swing_test_%` 0 |
| first verification set: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null migrations/0011_index_membership.sql` | 0; 0; 0; 0; 1 | the checks and the web check; `1083 passed, 110 skipped in 48.51s`; `Resolved 34 packages in 0.58ms`; no output; nothing printed |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1500`) | 0 | `1193 passed in 160.52s (0:02:40)`; `swing_test_%` 0 before and after |
| mutants run 1: `uv run … python <scratch>/mut/run_mutants.py` (17) | 0 | 16 killed, each live; M10 `251 passed` |
| after the new test and M09's rewrite: `run_mutants.py M09 M10` | – | each `1 failed, 251 passed` (exit not captured) |
| the review: two read-only agents (no exit code) | – | Spec: no code defect, three document points; Standards: two pending records, seven smells |
| after the review's changes: the four pure modules unmutated; mutants run 3 (17, anchors moved) | –; 0 | `252 passed` (exit not captured); 17 of 17 killed, each live: M01, M02, M04 the predicate edges; M03 the named index; M05 `valid_to`; M06, M07 the closing row and the per-source case; M08 the two ties; M09 the successor; M10 the per-source case; M11 the known failure; M12, M13 the check order; M14 no source (4 tests); M15 the key's absence (36 tests); M16, M17 case 8 |
| final set: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on 0011 | 2; 0; 0; 0; 1 | `Found 4 errors` (E501 after the rename); `1084 passed, 110 skipped in 47.56s`; `Resolved 34 packages in 0.55ms`; no output; nothing printed |
| after `ruff format` on the changed files: `make … check` | 0 | the checks and the web check (`237 files already formatted`, `Success: no issues found in 88 source files`) |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1500`) | 0 | `1194 passed in 168.61s (0:02:48)`, no skip; `swing_test_%` 0 before and after |
| `make … LOAD_ENV=: test` again, on the formatted tree | 0 | `1084 passed, 110 skipped in 48.22s` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0) Less than a second ago` |
| after the plan's deletion: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry and on 0011; `sha256sum` of 0011 and `setups/base_reclaim_v1.json` | 0; 0; 1; 1; 0 | the checks and the web check (`238 files already formatted`); no output; nothing printed, twice; `03b2704b…71d9`, `1c08062f…9e81` |
| the comment's correction: `python3` over the hand-read literal; `uv run … pytest … test_daily_funnel_boundaries.py`; `make … check`; `git diff --check` | –; 0; 0; 0 | median `76800000` (exit not captured); `56 passed`; the checks and the web check; no output |
| after the correction's edits to this entry: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry, then again after the last cell edit | 0; 0; 1; 1 | the exit lines only (the check log not shown); no output; nothing printed, twice |
| Review 2: `free -m`; `gh issue view 40 …`; `… --comments` | 0; 0; 0 | 8,283 MB available; the body; the one comment |
| Review 2: the built-in `/code-review max` (forked; the session as lead) | – | 14 findings (7 confirmed, 5 plausible, 2 from the gap sweep), none refuted |
| Review 2, item 1: `git worktree add --detach <scratch>/wt-head HEAD`; the dump plugin over the non-database suite in that worktree, then on this tree (`uv run … pytest -q -p dump40 … tests`); the comparison script | 0; 0; 0; 0 | `be0f971`; `1049 passed, 108 skipped in 113.80s`; `1084 passed, 110 skipped in 115.03s`; 0 missing, 0 differing, 112 tree-only records from 23 new test ids, 496 of 496 index-source variants identical |
| Review 2, items 2 and 5: `docker compose … ps -a db`; `… up -d --wait --wait-timeout 60 db`; the end-to-end scratch test through `make … test` (`PYTEST_ADDOPTS` with `-c /dev/null --tb=short`); `test_fixture_ingestion.py` and `test_core_storage.py` unmutated; D0, D1, D2, D4 (import hook); D3 (scratch migrations directory, `test_migrations.py` too) | 0; 0; 0; 0; 2, 2, 2, 2; 2 | `Exited (0) 2 hours ago`; `Healthy`; `3 passed`; `42 passed`; `2 failed` (case 7, the identity test), `1 failed` (the `ENSURED` pin), `1 failed` (case 7), `1 failed` (case 7); `4 failed` (case 7, three migration pins); `swing_test_%` 0 before and after each |
| Review 2, item 3: `uv run … python <scratch>/hand40.py` | 1 | 35 of 36: every value holds; the miss is the script's own over-strict check (an apostrophe in a 0011 comment, which `_statements` strips, as in 0009) |
| Review 2, item 4: `uv run … python <scratch>/edges40.py` | 0 | 0 mismatches (812 orders of 16 cases; 37,676 orders of 3,000 random sets, 300 through `evaluate_daily`) |
| Review 2, item 6: the mutant driver over the four touched files (29 mutants); the 8 survivors and 4 sector twins over the whole non-database suite; the scratch hand cases unmutated, then under those 12 | 0; 0; 0; 0 | 21 killed, each live; all 12 `1084 passed, 110 skipped`; `9 passed`; M18–M25 each `1 failed` on its own case, the twins none (each driver exit is its own; each mutant's pytest exit is in its results file) |
| Review 2, item 7: the read-only fact-check agent | – | 56 exit cells and about 50 figures hold; ten precision points |
| Review 2: `docker exec … psql` (`swing_test_%`); `docker compose … stop db`; `… ps -a db` | 0; 0; 0 | 0; `Stopped`; `Exited (0) Less than a second ago` |
| Review 2's changes: the +1 close mutant over the boundaries file before T2; the two changed test files after T1 and T2; M18–M21 and the +1 mutant over the four touched files | 0; 0; 0 | the gate test not among `13 failed`; `142 passed`; M18–M21 each `1 failed` on its new test, the +1 mutant `24 failed` with the gate test among them |
| Review 2: the final sweep, 30 mutants over the four touched files | 0 | 26 killed, each live; M22–M25 `254 passed` |
| Review 2 verification set: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on 0011 | 0; 0; 0; 0; 1 | `All checks passed!`, `238 files already formatted`, `Success: no issues found in 88 source files` and the web check; `1086 passed, 110 skipped in 49.87s`; `Resolved 34 packages in 0.49ms`; no output; nothing printed |
| `docker compose … up -d --wait --wait-timeout 60 db`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1500`) | 0; 0 | `Healthy`; `1196 passed in 166.54s (0:02:46)`, no skip; `swing_test_%` 0 before and after |
| after Review 2's last edit of this entry: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry and on 0011 | 0; 0; 1; 1 | `All checks passed!`, `238 files already formatted`, `Success: no issues found in 88 source files` and the web check; no output; nothing printed, twice |
| part B: `git fetch origin`; `git rev-parse HEAD origin/main`; `gh repo view --json visibility`; `git commit` (the vocabulary literal, 1 file: e6a6eef); `git commit` (the code, schemas, migration 0011 and tests, 23 files: 3c16640); `git commit` (the records, 10 files: 102aa79) | 0; 0; 0; 0; 0; 0 | both `be0f971`; `PRIVATE`; `git status --porcelain` empty after the three commits |
| part B: `git push origin main`; `gh run watch 38629957437 --exit-status`; `gh run view 38629957437 --json status,conclusion,headSha`; `gh run view 38629957437 --log` | 0; 0; 0; 0 | `be0f971..102aa79`; green; `completed`, `success`, `102aa799…`; `All checks passed!`, `238 files already formatted`, `Success: no issues found in 88 source files` and `1086 passed, 110 skipped in 44.41s` |
| part B: the closing comment checked against this entry, the code and the logs by a read-only agent (the first run ended at the account's weekly limit before reporting, and a reboot then wiped the scratchpad, so the draft was rewritten from the session's transcript; the second run found 13 precision points, all taken); the hygiene grep before, after the rewrite and after the points; `gh repo view --json visibility`; `gh issue close 40 --reason completed --comment …`; `gh issue view 40 --json state,stateReason,closedAt,comments`; the posted body against the checked file | 1, 1, 1; 0; 0; 0; 0 | the grep found nothing; `PRIVATE`; `Closed issue onurqnel/swing-trade#40`; `CLOSED`, `COMPLETED`, `2026-10-15T11:57:18Z`, comment `issuecomment-6191481445`; identical |
| part B: the work-order row M3-07 in `docs/design/06-mvp-scope.md` set to `closed`, blocked by `–` | – | 14,514 characters, within 15,000; the next open row is M3-08 (#41), its three blockers closed |
| part B, after this entry's last edit, on a tree also holding follow-up C1's uncommitted case: `make … check` (a first run exited 2 on mypy's `var-annotated` in that case, annotated there); `git diff --check` | 0; 0 | `All checks passed!`, `238 files already formatted`, `Success: no issues found in 88 source files` and the web check; no output |

## Not done

- **This record's own commit, push and CI** (`Record the push, CI run and close of issue #40`):
  made after this entry's last edit, so the next entry or the session report names its run.
- **The Compose database**: after Review 2's suite it stayed up for follow-up C1's run; a reboot
  stopped it first, and C1's entry records its restart and stop.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **Design 07**: not edited, since it is not in the issue's documentation list and already holds 255
  lines, above the 250 lines the design index sets for each file. Its "Universe" predicate bullet
  does not name decision 3's last-learned row, and its Gates row says no source makes every stock
  UNKNOWN where a known universe failure decides; the ADR section holds both, and the ADR wins.
- **Two review smells not taken**: the two three-line text-tuple branches of `setup.py` (one
  shared dict would make them one arm, four lines shorter as Review 2 measured, where the first
  record said it saved none; not taken, C9), and the subtraction chains of `_code_vocabularies` in
  `test_results_persistence.py` (the #19, #34 and #35 pattern; a map is a restructure of the pin,
  its own change, C8).
- **Decision 3's ceiling**: a corrected `valid_from` is another binding and cannot supersede the
  old start's row (recorded in the ADR section).
- **Out of scope** (the issue): `setups/leader_reclaim_v1.json`, its dataset and membership file
  (#42); report wording beyond the two sentences (#41); real constituent history, provider and
  licence (#16 D2, closed); the `universe_snapshot` table and any database read of memberships
  (Deferred).
- **The design index's size**: `docs/design/README.md` was 15,651 characters at HEAD and is 15,947,
  over the 15,000 that bounds each design file; the index was over it before this change.
- **The contract boundary (Review 2's T3, not taken)**: `make_index_membership` refuses an empty
  `index_id` or `source`, a `|` in the instrument id and a naive `known_at`, but no test pins
  those refusals (M22–M25 survive the suite); `make_sector_membership`'s same four refusals are
  unpinned too (their twins survive), a class older than #40.
- **Review 2's T4, not taken**: `_with_universe_key` repeats `_with_universe_threshold` and shares
  the module fixture's `instrument_types` list; the misspelled-key check runs four times under
  unrelated ids; one `assert_type` in the static case's wildcard arm would let mypy enforce "omits
  exactly one kind" (measured by the review's verifier), where this record keeps it by hand.
- **An index member the dataset does not list** (Review 2, a decision for the owner): ingestion's
  foreign key refuses its binding (Review 2's GHOST case) unless another dataset registered the
  instrument; then the stock is outside the run's universe without a row. Noted for #42 (C2).
- **The ingestion schema probe** (Review 2): `_require_schema` probes only 0002's
  `ingestion_attempt`, so a database at 0002–0010 ingests the earlier kinds and then fails on the
  index file with a raw `UndefinedTable` (exit 1); no probe guards the 0005+ tables either, and no
  test pins the refusal text: a class older than #40.
- **Review 2's part C items not taken** (each decision-class or its own change): C4, membership
  rows (sector and index) never checked against their file's receipt (case 7's closing row is
  learned 2026-03-03 in a file received 2025-08-14); C5, `universe.index_ids` in file order, so
  two orders give two definition hashes, as `instrument_types` does; C6, `evaluate_daily` does
  not re-check the `index_ids` of a definition built in code, where an empty tuple fails every
  stock (`instrument_types` has the same gap); C7, decision 3's ceiling above; C3 and C10, the
  design 07 and design index points above.
- **C1 and C2** (the end-to-end run as a test; notes on #42 and #41): taken in Review 2, each its
  own change after the close-out.
- **`ponytail:` markers**: none added.
