# 2026-10-09: Issue #35: the market gate at stage 5, the index above its EMA50 and the volatility index below 17

## Work

- **Trigger.** M3-02 (#35), the first open work-order row once #34 closed; worked as
  `/work-issue 35`. Read first: the root `CLAUDE.md` and the `calculation`, `reporting`,
  `replay`, `ingestion` and `api` directory files, the issue (no comments), `docs/current-decisions.md`
  (Deferred and the touched areas), the ADR `decimal-v1` and `utc-v1` sections, the 2026-10-07
  section's "Market gate" and "EMA" bullets and "Status precedence", the "Daily funnel and versioned
  setups" and "Storage" rows of the per-area table, design 07, the last two entries. The issue's line
  references into the ADR have drifted since it was filed ("Market gate" is now
  `docs/architecture-decisions.md:2147-2155`, "Status precedence" `:625-630`); no conflict between
  the issue and the design was found. No plan file: the issue fit one session.
- **Owner decisions (2026-10-09, one AskUserQuestion round, the grilling skill loaded; each the
  recommended option).** (1) Names, the issue's proposal: the section `market` with
  `index_ema_window` (an integer) and `max_volatility_close` (decimal text); `DailyInputs`
  `index_instrument_id` and `volatility_instrument_id`, None by default; the stage-5 values
  `market_index_close`, `market_index_ema_<n>` and `volatility_close` and the threshold
  `max_volatility_close`, all in unit `price`, recorded and reported first in stage 5 because the
  market is checked first. (2) One FAIL code per leg: `market_index_not_above_ema` ("The market index
  does not close above its exponential moving average.") and `market_volatility_not_below_max` ("The
  volatility index does not close below the setup's maximum."); both legs failing report the index
  code (design 07's table order). (3) `bars_missing` when a market value cannot be determined, the
  missing values named in `missing`; a definition with the section and no id supplied is UNKNOWN for
  every stock, as `corporate_actions=None` is, not a `ContractError`. (4) The seams: a public
  `funnel.MarketValues` and `market_verdict(values, rule)` beside `setup_verdict` (G1-G5 on values);
  `setup_verdict(..., market=None)` taking that pair and refusing a pair whose status and reason
  disagree, as #26 decision 3 refuses such a split check (P); `setup.MarketRule` and
  `SetupDefinition.market` with the schema (B); `evaluate_daily` on the demo fixture with in-memory
  index and volatility bars (X1-X4 and G4/G5's missing names); migration `0009_market_gate.sql` (V).
  The names are output vocabulary, recorded here; no dated ADR section (the issue's DoD default: the
  work implements the 2026-10-07 "Market gate" bullet, and decision 3 follows its "a missing value
  makes every stock UNKNOWN").
- **Measured before writing code** (`uv run --frozen --offline python <scratch>/probe35.py`, exit
  0, under decimal-v1 through `numeric_localcontext` and `quantize_contract_value`): `Decimal(5102) /
  51` renders `100.0392156862745098039215686` and quantizes to `100.03921569`; `Decimal(5098) / 51`
  renders `99.96078431372549019607843137` and quantizes to `99.96078431`; a flat step
  `(2 × 100.00 + 49 × 100) / 51` is `100.00`; `Decimal("17.00") < Decimal("17")` is False and
  `Decimal("16.99") < Decimal("17")` is True; `"17"` quantizes to `17.00000000`. Draft 2020-12 with
  the schema's `$defs` on an optional object property: absent, no error; present, no error; each
  missing key, an unknown key, a window of 0, a maximum of `17` or `17.0` refused with one message;
  `"index_ema_window": 50.0` accepted, because a float with no fraction is an integer to JSON
  Schema, so only the builder refuses it (as #34 found for `count: 3.0`).
- **The change.**
  - `src/swing/calculation/setup.py`: `MarketRule(index_ema_window, max_volatility_close)` with
    `thresholds()` → `max_volatility_close` (unit `price`); `SetupDefinition.market: MarketRule |
    None = None`; `_MARKET_KEYS`; the builder accepts `market` beside the eight required sections
    (required keys only when present), reads it by name (`_window` for the window; a maximum that is
    not text is refused as "market.max_volatility_close must be decimal text, never a JSON number",
    so `17` never passes as a window) and adds it to the canonical definition only when present, so
    `base_reclaim_v1`'s canonical bytes and `definition_hash` `ffaaf7a9…ca61` hold unedited.
  - `schemas/setup.schema.json`: the optional `definition.market` object (both keys required,
    `additionalProperties: false`, `$defs/window` and `$defs/decimal`); `$id` unchanged.
  - `src/swing/calculation/funnel.py`: `DailyInputs.index_instrument_id` and
    `volatility_instrument_id` (None by default, so the seven existing constructions stay as they
    are); the public `MarketValues` and `market_verdict` (index `close <= ema` →
    `MARKET_INDEX_NOT_ABOVE_EMA`, volatility `close >= max` → `MARKET_VOLATILITY_NOT_BELOW_MAX`, a None
    value → `BARS_MISSING`, through `_status`, on the eight-decimal values); `setup_verdict`'s
    `market` keyword with the pair check and the market's FAIL or UNKNOWN reason right after the
    prior stages; under a market section `evaluate_daily` computes the values once from `d`'s slot
    of the two split-adjusted series (`_last_close`, `_ema` over `5n`; an id left None is an empty
    series) and passes a private `_Market(rule, values, verdict)` to `_evaluate_setup`, which records
    the three values before its own features (so they never count as a missing stage-5 feature),
    passes the verdict on, and reports `max_volatility_close` before the setup rule's thresholds.
    The module and `setup_verdict` docstrings state the stage-5 order.
  - `src/swing/calculation/reasons.py` and `src/swing/reporting/templates.py`: the two codes after
    `prior_stage_unknown` and their sentences. `migrations/0009_market_gate.sql` (49 lines): 0008's
    shape, the CHECK replaced under the same name with 34 literals in `ReasonCode` order (0008's 32
    plus the two after `prior_stage_unknown`); `sha256sum` `0a62550a…2c11`.
  - Tests (24 new items without a database and 25 with it: 890 → 914 passed and 104 → 105 skipped
    in the CI form, 994 → 1019 with the database): `test_setup_definition.py` B (the section built,
    reported and hashed; the shipped file with `market` None under its pinned hash; five malformed
    sections refused by the schema and by name); `test_daily_funnel.py` G1-G5 on values, P (the
    order and the pair check, three refusals), X1-X4, the names G4 and G5 leave missing (three
    cases, and the review's short history) and the `base_reclaim_v1` invariant through
    `evaluate_daily`; `test_results_persistence.py`
    `ADDED_BY_0009`, the 0009 entry with 0008's list superseded, 20 lists in seven files, and the
    0009 database test (each code refused at 0008 naming `funnel_evaluation_reason_code_check`,
    stored after 0009; the two rows share the funnel key, so each is stored, read back and rolled
    back); `test_migrations.py` the 0009 pin; `test_cli.py` the last applied file.
    `test_reporting.py`'s loop asserts the sentence rule for every code.
  - Docs: `setups/README.md` (the section and the rule), `schemas/README.md`,
    `migrations/README.md` (the 0009 sentence), `tests/reference/README.md` (four places),
    `docs/current-decisions.md` (the `leader_reclaim` bullet's M3-02 item now "in code since M3-02",
    as #34 did for M3-01; 442 lines, 33,827 characters).
- **Red before green, five vertical slices** (each test run
  `uv run --frozen --offline pytest <files> -q -p no:cacheprovider` under `timeout 300` and
  `ulimit -u` of the measured thread count plus 1,000; the persistence runs with the five
  `POSTGRES_*` names unset): (1) B: `ImportError … MarketRule` at collection, then `38 passed`;
  (2) V: `assert set(expected) <= set(names)` failed on the missing 0009 file (`1 failed, 38 passed,
  27 skipped` over the persistence and reporting files), then with the codes, the sentences and
  the file `39 passed, 27 skipped`; the sentence loop of `test_reporting.py`, which passes once both
  sentences exist, was shown red with the two sentences deleted in memory by a scratch plugin ("Extra
  items in the right set: MARKET_INDEX_NOT_ABOVE_EMA, MARKET_VOLATILITY_NOT_BELOW_MAX");
  `test_migrations.py`: "Left contains one more item: (9, 'market_gate', '0a62550a…')", then with
  the pin `80 passed, 38 skipped` over the three files; (3) G: `ImportError … MarketValues`, then
  `87 passed` over the funnel file; (4) P: `TypeError: setup_verdict() got an unexpected keyword
  argument 'market'` (4), then `91 passed`; (5) X: `TypeError: DailyInputs.__init__() got an
  unexpected keyword argument 'index_instrument_id'` (7) and X4's assertion (SYN-A1 still PASS),
  then `99 passed`. V's database half and `test_cli.py`'s pin were observed red against HEAD's
  migrations: a detached worktree of `3bb6a3e` with the two new test files, run through `make test`
  and `PYTEST_ADDOPTS` (so `.env` stays inside make) with `SWING_REQUIRE_DATABASE=1`: `2 failed`
  ("Right contains one more item: (9, 'market_gate', 'applied')"; "'0008
  trend_close_not_above_ema applied' == '0009 market_gate applied'"), then on the tree `3 passed`
  (the 0008 test too).
- **Hand values.** EMA50 (design 07 "Notation"): the SMA of the first 50 of the 250 closes seeds
  it and each of the other 200 applies `E = (2·C + 49·E) / 51`; 249 closes of 100.00 keep 100, so
  101.00 on `d` gives `(202 + 4900) / 51 = 5102/51 = 100.03921569` (G1, X1), 100.00 gives
  `100.00000000` (G2, equal to the close: FAIL), 99.00 gives `5098/51 = 99.96078431` (G2). An EMA of
  99.999999996 is 100.00000000 at eight decimals and 16.999999996 is 17.00000000 (the ninth digit 6
  rounds up), so both strict legs fail where the unquantized values would pass. The stage-5 counts:
  the fixture's (2, 7, 0) with the market passing (X1); SYN-A1 and SYN-A2 UNKNOWN beside the seven
  `prior_stage_failed` (0, 7, 2) when `d`'s volatility bar is ready only at 20:16Z (X2); both FAIL
  (0, 9, 0) at 17.00 (X3). The EMA50 window is session indices 10 to 259 of
  `fixtures/demo/sessions.csv` (2026-08-27 is index 259).
- **Review against the issue** (`mattpocock-skills:code-review`, two read-only subagents; the
  issue body as the spec; the root, `calculation` and `reporting` `CLAUDE.md` files and
  decimal-v1/utc-v1 as the standards; the diff `git diff HEAD` plus the untracked 0009).
  Standards: no documented-standard breach; one hard item, this entry (then unwritten), which the
  code's "#35 decision" citations and the probes rely on. Taken: `setup_verdict` unpacks the market
  pair once, with no market read as a passing pair, so the block needs no None check and reads like
  the file's other pairs; `market_verdict`'s locals named `index_close`, `index_ema` and
  `volatility_close`; the new tests reuse #26's `PASSED` and `UNKNOWN_BARS` instead of copies. Spec:
  no missing acceptance criterion and no wrong behaviour in `src/`, every hand value re-derived.
  Taken: the `DailyInputs` docstring and `setups/README.md` said a missing id makes stage 5 UNKNOWN
  for every stock, which a known failure contradicts (G4, P): now "leaves that leg's values unknown,
  as a missing bar does" and "makes the market UNKNOWN `bars_missing`, and stage 5 reports it in its
  check order"; the README's "records" became "records …, or names in `missing` the ones that cannot
  be determined", and `tests/reference/README.md` says the same; the In-scope short history had no
  test: a fourth case of `test_the_market_names_what_it_could_not_determine` (IDX without session
  10, so 249 closes: UNKNOWN naming only the EMA), green from the start, since the window rule is
  the gap's. Noted: the `docs/current-decisions.md` edit goes beyond the issue's In scope (#34's
  precedent; the owner's call), and the quantize-edge and stale-hash asserts are tests only. The
  suggestions not taken are under Not done.
- **Records.** No ADR section (above). `docs/design/06-mvp-scope.md`'s M3-02 row stays `open` until
  the owner closes #35. This entry and its row.
- **Review 2 (2026-10-09, the owner's review prompt).** Another session ran
  `~/.claude/plans/issue-35-review-prompt.md` on this tree at `3bb6a3e`; the prompt's step-0
  hashes held, and held again at the start and end of its first background chain. It ran the
  built-in `/code-review max` (its own lead phase: ten finder angles, one verifier for each
  candidate but four small ones its lead checked itself, 15 findings, none of high severity) and
  read it as lead with its own evidence, one heavy run at a time, HEAD in a detached worktree. All
  before the fixes:
  - **Dump diff.** The #34 review's walk of every snapshot field over every `evaluate_daily` call
    of the non-database suite, with #25's and #26's variants and the stage-2 sweep on the first
    call of each of the three funnel files: 60 calls and 1,474 variants. HEAD (`890 passed, 104
    skipped`) and the tree (`914 passed, 105 skipped`, the ten lines of the six new tests that
    call the engine left out) are byte-identical: 1,534 lines, 16,173,388 bytes, sha256
    `3a751ae8…`.
  - **The market path.** Each of those calls that returns a snapshot (55; the five that raise were
    checked to raise the same) and each variant ran again under its own definition plus a market
    section (50, `"17"`) with in-memory `IDX` and `VOL` bars on its own sessions and feed: 31
    configurations per call (each leg passing and failing, each value missing, no id or one, `d`'s
    bar ready after `as_of`, of another feed, `suspect` or `rejected`, not closed or of another
    basis, a gap, 249 and 250 sessions, a later revision hidden and shown, eight random series; 30
    on the two calls whose cutoff comes less than two minutes after the close, where no later
    revision can be ready) and four per variant. In 7,604 runs and 65,794 stage-5 evaluations:
    every market value recorded or named in `missing`, never both, and equal to an exact
    `Fraction` oracle (157,261 values); sectors and stages 1 to 4 equal to the run without the
    section; values and thresholds that run's with the market's first, and `missing` that run's
    with the market's names after `prior_stages`; the pair as a prior FAIL, the market's FAIL,
    that run's FAIL, a prior UNKNOWN, the market's UNKNOWN, else that run's, and the same pair
    derived again from the evaluation's own values in the order prior, market, distance, split,
    next session, features; a PASS naming nothing missing; the watchlist that run's under a
    passing market and empty otherwise. 0 breaks. Under the control mutant `<=` → `<` on the index
    leg, the same checks on one call's 31 configurations (sweeps off) broke 9 times. A first pass
    broke 48 times and raised once, all on a harness fault (a negative session index on histories
    shorter than 250 sessions), fixed before the counted pass.
  - **Readiness of the index leg.** On each of those 55 calls, `d`'s index bar ready after `as_of`
    beside a ready `d − 1`, of another feed, `suspect`, not closed or raw left the close and its
    EMA50 named missing, never `d − 1`'s, and so did the volatility counterparts. No test added:
    both legs read through the same `series` closure over `select_daily_bars`, which X2 pins, and
    the mutant falling back to `d − 1` on the index leg dies on `g4-no-index-bar-at-d`.
  - **The builder.** For the shipped and the market document its canonical dict equals the raw
    `definition` (`ffaaf7a9…ca61` for the shipped one). Documents built in code and passed to
    `setup_definition_from_document` are refused by name for a window written as text, a bool,
    `50.0` or 0, a maximum written as a JSON number, negative or with nine decimals, and `market`
    null, `[]` or `{}`; through `load_setup_file` each gets the schema's first error by JSON path,
    except `50.0`, which the schema accepts and the builder then refuses by name (Not done). The
    builder accepts the maximum `"1e1"`, which the schema refuses, as it does every decimal
    threshold (`_decimal`, before #35).
  - **Migration.** 0009's list is 0008's 32 literals plus the two codes after
    `prior_stage_unknown`, in `ReasonCode` order, the five stage-6 codes outside it.
  - **Mutants** (an import hook replacing one string, two for the two moves of the market block;
    the funnel, setup, reporting and persistence test files, then the whole non-database suite for
    a survivor): 39. 33 killed; 6 survived (`914 passed, 105 skipped` each): the maximum fixed at
    17, the EMA window and its recorded name fixed at 50, the index close compared unquantized, an
    unknown close beside a known EMA passing, and the three market values recorded after
    `missing_before_features`, which is equivalent (a missing market value makes the market
    UNKNOWN or FAIL, and both come before the feature check). Four hand cases were written for the
    other five, the window and the name sharing one; each failed exactly its own case.
  - **The web and Compose checks:** `make web-build`, `make web-test` (`12 passed`) and
    `make compose-check`, exit 0 each.

  Findings and the owner's choices (one AskUserQuestion round: the three recommended fixes taken,
  the optional one declined; part B yes; part C: C3 only):

  | ID | Finding | Evidence | Action |
  |---|---|---|---|
  | R1 | `setup_verdict` read a left-out `market` as a passing market and never compared the pair with `setup.market`: under a definition with the section, stage 5 passed with the market unchecked; under one without it, a pair still applied | probe on #26's passing base: `(PASS, None)`; `(FAIL, market_index_not_above_ema)` | refused (owner): a `ContractError` naming the market section; `test_a_market_pair_that_disagrees_with_the_definition_is_refused`, two cases, red (`DID NOT RAISE` twice), then green; P's two tests moved to `market_setup`, their expected values unchanged |
  | T | Five behaviours had no test: the maximum read from the rule, the EMA window and its recorded name read from the section, the index close compared at eight decimals, an unknown close beside a known EMA | the five survivors above | asserts added to G2, G3 and G5 and `test_the_index_ema_window_and_its_name_follow_the_market_section` (window 3: `market_index_ema_3` 100.50000000); each former survivor now fails exactly its new check |
  | K1 | `docs/current-decisions.md` said a missing value makes every stock UNKNOWN, leaving out the 2026-10-07 section's "and a known failure wins"; Not done said the same of replay | X2's counts (0, 7, 2); G4 in the review's probe (0, 9, 0) | the view adds "and a known failure winning"; Not done reworded |
  | K2 | `DailyInputs`' docstring (HEAD's sentence) and X4's said `corporate_actions=None` makes stage 5 UNKNOWN for every stock, though a known failure wins there too | the review's probe: v1 without a source gives (0, 7, 2) at HEAD | both reworded |
  | K3 | "the six existing constructions": HEAD has seven, #34's EMA helper among them | `git grep -n 'DailyInputs(' HEAD -- src tests` | corrected |
  | K4 | G5's name `test_an_unknown_index_ema_leaves_the_UNKNOWN_BARS` | the file | `test_an_unknown_index_value_leaves_the_market_unknown` |
  | K5 | The view's Results line still names 0007 for the funnel reasons | the migrations | chosen, then left as it stands: the view cites only ADR records (Not done) |
  | N | Not taken: the same or swapped ids; no split check on the index leg; rules unvalidated when constructed in code; the schema's `50.0`; `_thresholds_document`'s duplicate guard; the builder's own market block; three `market is None` branches; `series` taking a None id (offered, declined); the copied test helpers | the review's probes | Not done |

  R1 is the owner's choice of that round, recorded here with no ADR section, as #26 decision 3
  was. Part C: C3 started the Compose database for the database runs and stopped it after the
  last; C1 and C2 were not chosen (Not done). After the fixes the dump is unchanged (its eleven
  new-test lines left out) and the market pass again found 0 breaks; of 40 mutants (the 39 and the
  new check dropped) 39 die, each former survivor on exactly its new check, and the equivalent one
  survives. Counts after the fixes: `917 passed, 105 skipped` in the CI form and `1022 passed` with
  the database (27 and 28 new items in all).

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`, and `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…` under `timeout` and `ulimit -u` of the measured thread count (1,625 to 1,714) plus 1,000. The
Compose database was stopped at the start; it was started for the database runs and stopped again
after the last one. Scratch paths are `<scratch>`.

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python <scratch>/probe35.py` (the measurements above) | 0 | as listed under "Measured before writing code" |
| the five red runs above (B, V, G, P, X) | 2, 1, 2, 1, 1 | the collection errors, assertion failures and `TypeError`s quoted above |
| the sentence loop with both sentences deleted in memory (`-p drop35`, a scratch plugin) | 1 | "Extra items in the right set: <ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA …>, <ReasonCode.MARKET_VOLATILITY_NOT_BELOW_MAX …>" |
| `test_migrations.py` before the pin | 1 | "Left contains one more item: (9, 'market_gate', '0a62550a…')", `1 failed, 40 passed, 11 skipped` |
| the five green runs above | 0 each | `38 passed`; `39 passed, 27 skipped`; `87 passed`; `91 passed`; `99 passed` |
| `test_migrations.py`, `test_reporting.py` and `test_results_persistence.py` with the pin | 0 | `80 passed, 38 skipped` |
| `sha256sum migrations/0009_market_gate.sql` | 0 | `0a62550a34a25da76866d39f3a9a9967c9e4dd91a14d9ae13cf7bb3c83f02c11` |
| `ruff format --check`; `ruff check` on the nine touched Python files, first run | 1; 1 | two files to reformat; eight E501, three of them prose left after `ruff format`, rewrapped; then 0 and 0, and `mypy` 0 (`Success: no issues found in 87 source files`) |
| `docker compose -f compose.yaml -f compose.local.yaml ps`; `… up -d --wait --wait-timeout 60 db` | 0; 0 | no container running; `Container swing-trade-db-1 Healthy` |
| `git worktree add --detach <scratch>/wt-head HEAD`; the new `test_results_persistence.py` and `test_cli.py` copied in; their two database tests through `make test` and `PYTEST_ADDOPTS`, `SWING_REQUIRE_DATABASE=1` | 0; 2 | a worktree of `3bb6a3e`; `2 failed`, quoted above |
| the 0009, 0008 and CLI database tests on the tree, the same way; `swing_test_%` counted | 0; 0 | `3 passed in 0.67s`; `0` |
| `make … check` before the review's edits; after them | 0; 0 | `All checks passed!`, `200 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` (the CI form; `run_in_background`), `timeout 600`: before the review's edits; after them | 0; 0 | `913 passed, 105 skipped in 34.43s`; `914 passed, 105 skipped in 32.23s` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`), `timeout 600`: before; after; `swing_test_%` counted after each | 0; 0; 0 | `1018 passed in 132.62s`; `1019 passed in 123.61s`; `0` each |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.54ms` |
| `git diff --check`; `git diff --no-index --check /dev/null migrations/0009_market_gate.sql` | 0; 1 | no output; nothing printed (the two sides differ) |
| `uv run --frozen --offline python artifacts/sunum/rapor_tr.py --kontrol` (gitignored) | 1 | `AssertionError: {'market_volatility_not_below_max', 'market_index_not_above_ema'}` (Not done) |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry and on 0009; `uv --directory <repo> lock --check --offline`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 1; 0; 1 | `All checks passed!`, `201 files already formatted` (ruff's count includes this entry), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed for either file (the two sides differ); `Resolved 34 packages in 0.54ms`; `0` |

Review 2 ran each heavy command alone, under `timeout` and `ulimit -u` of the measured thread
count (1,617 to 1,885) plus 1,000; scratch paths are `<scratch>`, and `make` ran as
`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`.

| Command | Exit | Result |
|---|---|---|
| the step-0 check (both diff hashes, the two untracked files' hashes, `git status --porcelain`) at the start and end of the first background chain | –; – | `tree_check OK` both times (the exits were not captured) |
| `git worktree add --detach <scratch>/wt-head HEAD`; `uv sync --frozen --offline` there | 0; 0 | a worktree of `3bb6a3e` |
| `DUMP_OUT=… PYTHONPATH=<scratch> uv run --frozen --offline pytest -q -p dump35 -p no:cacheprovider tests`: HEAD (worktree); the tree with the market checks (`DUMP_MARKET=…`) | 0; 0 | `890 passed, 104 skipped`, 1,534 lines; `914 passed, 105 skipped`, 1,544 lines, 48 breaks and 1 error, all the harness fault above |
| the tree again, the harness fixed | 0 | `914 passed, 105 skipped`, the same 1,544 lines; 7,604 market runs, 65,794 stage-5 evaluations, 157,261 values, 0 breaks, 0 errors |
| `compare35.py`; `cmp` of HEAD's dump and the tree's without the new tests | 0; 0 | byte-identical: 1,534 lines, 16,173,388 bytes, sha256 `3a751ae8…` |
| the market checks under the control mutant (index leg `<=` → `<`), one call's 31 configurations (`DUMP_NOSWEEP`, two tests selected with `-k`) | 0 | `7 passed`; 9 breaks (the pair both ways, the watchlist) |
| `run_mutants35.py` (39 mutants) | 0 | 33 killed (pytest 1, or 2 for a collection `SetupFileError` on the shipped file; no `SyntaxError`); 6 survived (`914 passed, 105 skipped`); every marker written |
| the scratch hand cases unmutated; under the five gap survivors, the equivalent one and the control | 0; 1 each, 0, 1 | `4 passed`; each gap survivor `1 failed, 3 passed`, its own case (the window and the name share one); `4 passed`; the control `1 failed, 3 passed` |
| `uv run --frozen --offline python <scratch>/probes/probe_lead.py` (R1, the hand values, the builder's paths, 0009's list) | 0 | as above |
| `make … web-build`; `make … web-test`; `make … compose-check` | 0; 0; 0 | `built in 321ms`; `12 passed (13.0s)`; no output |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db` (C3; it was `Exited`); `swing_test_%` counted | 0; 0 | `Container swing-trade-db-1 Healthy`; `0` |
| `test_daily_funnel.py` with R1's test, before the check | 1 | `2 failed, 100 passed`: `DID NOT RAISE` twice |
| after it: the three funnel files and `test_replay.py`; after T: `test_daily_funnel.py` | 0; 0 | `216 passed`; `103 passed` |
| `make … check` after the fixes | 0 | `All checks passed!`, `201 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!` |
| the dump on the fixed tree; `compare35.py`; `cmp` | 0; 0; 0 | `917 passed, 105 skipped`, 1,545 lines, the eleven new-test lines left out; byte-identical; 7,604 market runs, 0 breaks |
| `run_mutants35.py` on the fixed tests (40: the 39 and the new market-section check dropped) | 0 | 39 killed, each former survivor by exactly its new check and the dropped check by both refusal cases; the equivalent one survives (`917 passed, 105 skipped`) |
| `make … LOAD_ENV=: test` (the CI form) | 0 | `917 passed, 105 skipped in 58.88s` |
| `SWING_REQUIRE_DATABASE=1 make … test`; `swing_test_%` before and after | 0; –; – | `1022 passed in 227.43s`; `0`; `0` (the counts' exits were not captured) |
| the 0009 and 0008 database tests and `test_cli.py`'s pin by name, through `make test` and `PYTEST_ADDOPTS`; `swing_test_%` after | 0; – | `3 passed in 0.86s`; `0` (not captured) |
| `uv --directory <repo> lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 0.98ms`; no output |
| `swing_test_%` counted; `docker compose … stop db`; `… ps -a db` (C3) | 0; 0; 0 | `0`; `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after this entry's last edit before the commits, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry and on 0009; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 1; 1 | `All checks passed!`, `201 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed for either file (the two sides differ); `0` |

The close-out (part B of the review prompt, on the owner's yes):

| Command | Exit | Result |
|---|---|---|
| `git fetch origin`; `git rev-parse HEAD origin/main`; `git log --oneline origin/main..HEAD`; `gh repo view onurqnel/swing-trade --json visibility` | 0; 0; –; 0 | both `3bb6a3e`, nothing pending (the log's exit not captured); `PRIVATE` |
| `git add` of the fifteen files; `git commit -F …` | 0; 0 | `59a01c5` the code, contracts, tests and READMEs (15 files, 1,015 insertions, 37 deletions) |
| `git add` of the three record files; `git commit -F …` | 0; 0 | `3f1f24b` this entry, its row and `docs/current-decisions.md` |
| `git push origin main` | 0 | `3bb6a3e..3f1f24b` |
| `gh run list --branch main`; `gh run watch 37994754217 --exit-status`; `gh run view 37994754217 --json status,conclusion,headSha`; `gh run view 37994754217 --log` | 0; 0; 0; 0 | the run for `3f1f24b`; `completed`, `success`, `3f1f24bd…`; its log: `All checks passed!`, `201 files already formatted`, `Success: no issues found in 87 source files`, `Found 0 warnings and 0 errors.`, `All matched files use Prettier code style!`, `917 passed, 105 skipped in 52.66s` (no database in CI) |
| the closing comment checked against this entry (one point taken: three record points, not four); its hygiene grep (`passw`, `secret`, `token`, `api key`, `private`, local paths, the port, `.env`, `scratchpad`, agent ids); `gh repo view … --json visibility`; `gh issue close 35 --reason completed --comment …`; `gh issue view 35 --json state,stateReason,closedAt,comments` | –; 1 each; 0; 0; 0 | nothing found; `PRIVATE`; `CLOSED`, `COMPLETED`, `2026-10-09T21:41:19Z`, `issuecomment-6089727387`, the posted body equal to the checked draft |
| `docs/design/06-mvp-scope.md`: M3-02 `open` → `closed`, its Blocked-by cell `–` | – | the next open row is M2-13 (#28); 14,549 characters |
| after this entry's last edit, this row included: `make … check`; `git diff --check` | 0; 0 | `All checks passed!`, `201 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output |

## Not done

- **The CI run of the commit recording the close-out** (this entry's last rows and the M3-02
  row): it starts after this edit, so it is reported in the session's report, not here.
- **The market ids in the run configuration, the manifest, replay and `swing demo`** (#39, M3-06,
  out of scope): `replay/original.py` builds `DailyInputs` without them, so until #39 a run or a
  replay under a market section reaches the market check with neither id, and stage 5 is UNKNOWN
  for every stock no known failure decides. Review 2's N: #39 also decides whether the same id for
  both legs is refused (swapped ids no guard can see).
- **The index leg has no split check** (Review 2's N): a stock's split-adjusted window is checked
  against its corporate actions at stage 5, the index's is read as delivered; design 07 neither asks
  for nor excludes the check, so it waits on the owner.
- **The schema accepts `"index_ema_window": 50.0`** (measured above); only the builder refuses it
  by name (`_window`), the class of #34's `count: 3.0` (its D1); not tested.
- **`artifacts/sunum/rapor_tr.py`** (gitignored): `--kontrol` exits 1 on the two new codes until
  their plain-Turkish sentences are added, as #34's C2 added one on the owner's choice; not touched
  (Review 2's C2, not chosen).
- **`docs/design/README.md`'s Storage row** still names 0007 beside the #19 record; 0009 has no ADR
  section, as #34 left it for 0008 (its C1; Review 2's C1, not chosen: the ADR column indexes ADR
  sections only, and the row's README column names `migrations/README.md`).
- **Review 2's K5, the view's Results line naming 0007:** chosen with the record wording,
  then left as it stands: the view cites only ADR records, and #34's Review 2 (its K5) returned the
  same line to this wording for that reason.
- **Review suggestions not taken (judgement calls):** a `market` keyword on #26's `_verdict` helper
  (the issue keeps #26's cases unedited, so `_stage_5` sits beside it), the stage-5 name list shared
  with #22's pin (`SETUP_VALUE_NAMES` copies it; the pin stays unedited), a method on `_Market` for
  its three records and its thresholds (one call site), a local helper for the two
  `() if … is None else series(…)` expressions, and a map replacing the growing `ADDED_BY_*` chain
  (a pre-existing pattern; #34 declined the same map). Review 2's N, not taken: `MarketRule` and the
  other rules unvalidated when constructed in code without the builder (a maximum of nine decimals
  or NaN, a window of 0); the builder accepting exponent text such as `"1e1"`, which the schema
  refuses (every decimal threshold, before #35);
  `_thresholds_document`'s missing duplicate-name guard (no collision exists); the builder's own
  market block beside the section loop (reading by name was the decided seam); the three
  `market is None` branches of `_evaluate_setup`; `series` taking a None id in place of the two
  expressions (offered, declined); the copied test helpers.
- **`ponytail:` markers:** none added (`git diff HEAD` and the new migration hold none).
- **`docs/agents/issue-tracker.md`**, which the code-review skill looks for, does not exist; the
  tracker is GitHub through `gh`, as `/work-issue` says (unchanged practice).
