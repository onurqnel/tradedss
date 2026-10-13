# 2026-10-13: Issue #37: zero-weight context values on each `leader_reclaim` watchlist row

## Work

- **Trigger.** M3-04 (#37), the first open work-order row; worked as `/work-issue 37`. Read first:
  the root `CLAUDE.md` and the `calculation`, `replay`, `reporting`, `ingestion` and `api`
  directory files, the issue (no comments), `docs/current-decisions.md` (Deferred and the touched
  areas), the ADR `decimal-v1`, `utc-v1`, 2026-10-07 and 2026-10-10 sections, the per-area table,
  design 07, design 03's notation and stage 4, the last two entries (#36 C2 and C4), and the bodies
  of #41 and #42 for what they take from this issue. The issue's line references, written at
  `8c2b648`, have drifted: the ADR's "Gates and context" bullet is now
  `docs/architecture-decisions.md:2117-2140`, design 07's "Context (zero weight)" `:123-143`, and
  at HEAD the row building in `funnel.py` is `:433-448` and `candidate_snapshot_document` `:1293`.
  No conflict between the issue and the design was found. One session, so no planning-with-files
  plan.
- **Owner decisions (2026-10-13, one AskUserQuestion round, the grilling skill loaded; each the
  recommended option, the issue's proposal).** (1) The windows: an optional `context` section of
  the hashed definition with eight integer windows (`ema_fast`, `ema_slow`,
  `relative_volume_window`, `adr_window`, `atr_window`, `return_window`, `jump_window`,
  `up_volume_window`), `ema_fast` shorter than `ema_slow`, requiring the `gates` key; the gates key
  alone keeps #36's rows without a block; names follow the windows; a dated ADR section. (2) A tie
  for the largest jump takes the later session, compared at eight decimals. (3) A flat block, one
  entry per value `{value, unit, missing}`, the jump's date its own entry with unit `date`, the jump
  day's RVOL its own entry, a null naming itself in `missing`. (4) The seams: value level, engine
  level with one standing zero-weight test, builder level. A second question: the Compose database
  started for the database run and stopped after it (yes).
- **Measured before writing code** (`UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv
  run --frozen --offline python <scratch>/probe37.py`, exit 0, under decimal-v1 through
  `numeric_localcontext` and `quantize_contract_value` only, the EMA by an independent loop, no
  engine code): EMA9 and EMA21 of `100 + i` are 345 and 339, `349/EMA − 1` quantizes to 0.01159420
  and 0.02949853 as 4/345 and 10/339 do; after the step EMA9 = 50.20 and EMA21 =
  50.09090909090909090909090909, distances 0.01593625 and 0.01814882 (0.8/50.2, 20/1102); the
  C3 mean 1,200,000, 1.50000000 and 0.83333333; 3/97 = 0.03092784, 98.5/95.5 − 1 = 0.03141361, 2/99
  = 0.02020202, ten 1.04 and ten 1.06 = 0.05000000; 1/9 − 0.05 = 0.06111111; 112/100 − 1 =
  0.12000000, 100/112 − 1 = −0.10714286, 4/1 = 4.00000000; 130/172 = 0.75581395 with 13 up and 7
  down days in the 21 closes; the U1 values 1/349 = 0.00286533, 60/289 − 0.01 = 0.19761246, 1/289 =
  0.00346021, 0.05/51 = 0.00098039; each trend premise (EMA50 93.97836486 of 229 × 90 + 21 × 97,
  90.39215686 of 249 × 90 + 100). `max(range(n), key=lambda i: (q(r[i]), i))` takes the later of
  0.120000004 and 0.120000001, the raw key the earlier; a generator summed inside
  `numeric_localcontext` under a caller's `prec=3, ROUND_UP` context still gives
  0.031413612565445026178010471. `EMA_SESSIONS` 238, 239, 288, 298 and 299 fall on 2026-05-27,
  05-28, 07-16, 07-26 and 07-27. `json.dumps(..., sort_keys=True, separators=(",", ":"))` writes a
  null entry as `{"missing":["b"],"unit":"ratio","value":null}`. jsonschema 4.26.0 with the context
  section and `dependentRequired` patched into the setup schema in memory: the shipped and the full
  document pass; the section without the gates key gives `'gates' is a dependency of 'context'`, a
  missing key `'jump_window' is a required property`, an unknown one `Additional properties are not
  allowed ('extra' was unexpected)`, a window of 0 `0 is less than the minimum of 1`, `"21"` `'21'
  is not of type 'integer'`, and equal EMA windows nothing (the schema cannot compare two keys).
  `canonical_numeric_text` quantizes again, so only the engine's own value shows an unquantized
  context value. After the first mutant sweep (below), by an inline probe that `probe37.py` and
  the table below do not hold (Review 2 recomputed each): L-2's total return of 50.75 gives R60
  0.01500000 and 0.00500000 against the index; EMA9 read from it would be 50.15 (51/50.15 − 1 =
  0.01694915); 4855/51 = 95.19607843 and 100/95 − 1 − 0.05 = 0.00263158.
- **The change.**
  - `src/swing/calculation/features.py`: `average_daily_range(bars)` (the mean of `H/L − 1`; an
    empty window or a zero low None) and `largest_return(closes)` (the largest `C_t/C_(t−1) − 1`
    with the index of its session, compared at eight decimals with a tie to the later session,
    returned unquantized; fewer than two closes or a zero previous close None); the module
    docstring.
  - `src/swing/calculation/setup.py`: `ContextRule` (eight windows, no threshold) and
    `SetupDefinition.context: ContextRule | None = None`. The builder accepts the optional section,
    reads each window by name, checks `ema_fast < ema_slow` with the other fast and slow pairs,
    refuses the section without the gates key ("context names the windows of values only
    canonical-output-v2 rows carry, but the definition has no gates key") and puts it into the
    canonical definition only when present, so `base_reclaim_v1`'s bytes and `definition_hash`
    `ffaaf7a9…ca61` hold. `schemas/setup.schema.json`: the optional `definition.context` and the
    `dependentRequired` `context` → `gates`; `$id` unchanged.
  - `src/swing/calculation/types.py`: `UNIT_DATE`, `ContextValue(name, value, unit)` with `value`
    a quantized `Decimal`, a session `date` or None, and `WatchlistRow.context: tuple[ContextValue,
    ...] | None = None` (the two hand-built rows of `test_reclaim.py` and `test_reporting.py` stay
    unedited).
  - `src/swing/calculation/funnel.py`: `evaluate_daily` refuses a definition with the section and
    no gates key in the builder's words (the review's a1); after `rank_candidates`, under the
    section and for the displayed rows only, `_row_context` computes the ten entries from the row's
    split-adjusted bars (the distances through `n_session_return(EMA, C_d)`, RVOL, ADR%, ATR%, the
    jump day's RVOL), its total-return bars and the market index's (`R(stock) − R(index)`, the
    jump) and its sector proxy's split-adjusted and raw bars (`accumulation_ratio`, stage 4's
    formula), each quantized once; `_relative_volume(series, n)`; `candidate_snapshot_document`
    writes `context` only for a row that has one (`_context_document`: text or null, unit, the
    entry's own name in `missing` beside a null; a duplicate name refused; `_context_text`); the
    module docstring. `src/swing/calculation/result.py`: one docstring clause.
  - Tests (21 new items): `test_daily_features.py` 2 (ADR% on three windows with a zero low and an
    empty window; the largest return with the falling sessions, the exact and the eight-decimal
    tie, short and zero inputs); `test_setup_definition.py` 7 (the section built and hashed beside
    the gates key; six refusals by the schema and by name, equal EMA windows by the builder alone);
    `test_daily_funnel.py` 12 (`_leader_reclaim_definition`, design 07's setup built in code, and
    one-sector universes on `EMA_SESSIONS`: the distances, RVOL ×3, ADR% and ATR%, the return
    against the index, the jump ×2, the proxy's share, the whole block of U1 by hand, zero weight
    with and without the section, the invariants with the v1 refusal).
  - Docs: `setups/README.md` (the section in "File format", a rules bullet with the block's names,
    formulas and units, the context EMA pair among the fast and slow pairs), `schemas/README.md`,
    the three passages of `tests/reference/README.md`, the ADR section "The context section and
    block (2026-10-13, issue #37)", `docs/current-decisions.md` (two lines folded in place and one
    link line: 450 lines, 34,640 characters, 34,671 bytes) and the Daily funnel row of
    `docs/design/README.md`.
- **Red, then green** (`… uv run --frozen --offline python -m pytest -q <file> [-k <selector>]`,
  each slice's test before its code; the `-k` selectors are the first names `test_c1_c2` …
  `test_c7`, renamed after the review): ADR% exit 2 (`ImportError: cannot import name
  'average_daily_range'`), then `16 passed`; the largest return exit 2 (`… 'largest_return'`), then
  `17 passed`; the builder exit 2 (`… 'ContextRule'`), then `50 passed`; C1 and C2 exit 1
  (`KeyError: 'context'`, the ranks already as derived), then `1 passed`; C3 exit 1 (`KeyError:
  'relative_volume_50'`, 3 failed), then `4 passed`; C4 exit 1 (`'adr_pct_20'`), then `5 passed`;
  C5 exit 1 (`'relative_return_vs_market_60'`), then `6 passed`; C6 exit 1 (`'largest_jump_60'`, 2
  failed), then `8 passed`; C7 exit 1 (`'sector_proxy_up_volume_share_20'`), then `9 passed`; the
  review's v1 refusal exit 1 (`DID NOT RAISE`), then `1 passed`. The block, zero-weight and
  invariant tests were written after the code and are falsified by the mutants below.
- **Mutants** (an import-hook pytest plugin, `-p mutant37`, replacing one anchor of one module and
  writing a liveness marker, over the three touched test files; the sweep and hook are in the
  session scratchpad). First sweep, 25 mutants: 18 killed; 5 survived, the distance's EMA and close
  read from the total-return bars, ADR% from them, the jump day's RVOL from the raw bars, and the
  values held unquantized; 2 were dead hooks (ATR% and the stock's return, whose anchors also occur
  in stages 5 and 2), and both survived once re-anchored. The universes gave those bases identical
  bars, so the tests were tightened: L-2's total-return close ends at 50.75 (D's L-2 values become
  0.00500000 and 0.01500000), C4's raw and total-return bars carry the closes with high = low =
  close, C5's split-adjusted and raw closes run 95.00 to 100.00 beside total-return 90.00 to
  100.00, C6's raw volumes stay 1,000,000, and the block test pins the engine's eight decimals.
  Second sweep: 25 of 25 killed. After the review: a mutant comparing the returns by size survived,
  then the spec review's case killed it, and a mutant dropping the v1 refusal joined. Final sweep:
  27 of 27 killed, the hook live in every run.
- **Zero weight** (the issue's mutant, in memory: `context=context_of.get(...)` replaced by the
  same entries with `value=None`): the canonical result documents of 12 hand universes (U1; U1
  with C4's L-3 under `max_rows` 2; C3 ×3; C4; C5 ×2; C6 ×2; C7 ×2), dumped plainly and under the
  mutant with the hook live, differ in 16 to 36 leaves each and in 0 outside a row's context block;
  every mutated entry is null and names itself. So every status, reason, stage value, threshold,
  missing name, stage count, rank, `beyond_limit` entry and frozen setup value is identical.
- **Review** (`mattpocock-skills:code-review`, two read-only agents on `git diff HEAD`; spec the
  issue and the owner's decisions; standards the root and `calculation` `CLAUDE.md` and the ADR
  `decimal-v1` and `utc-v1` sections). Spec: (a1) only the builder kept a context block out of v1
  rows; `evaluate_daily` now refuses it (red, then green). (a2) No case told the largest return from
  the largest move; `largest_return([100, 112, 90])` now does. (b) The duplicate-name refusal in the
  document, unasked, is kept: with (a1) both definitions built past the builder are refused. (c) The
  `setups/README.md` intro claimed context windows for `base_reclaim_v1.json`: the sentence is back
  as before, and "File format" carries the section. Standards: the same README sentence (hard); the
  per-return quantize in `largest_return` against the module docstring's "once per window" (soft):
  the docstring now says so, and the agreed value-level seam stays. Smells taken: `contexts` →
  `context_of`, `ContextRule` built with explicit keywords, the fast and slow skip named per case,
  descriptive test names in place of `test_c<N>_`. The others are under Not done.
  `docs/agents/issue-tracker.md`, which the skill expects, is missing; `/work-issue` names the
  tracker.
- **Review 2** (2026-10-13, the owner's review prompt; the built-in `/code-review max` read as
  lead: ten finder angles, 24 verifiers and a gap sweep returned 15 findings, cut 9 more at its
  cap and refuted 2, the version-blind document writer, which only `evaluate_daily` feeds, and
  "unasked" for the duplicate-name refusal, which applies the ADR 2026-09-11 rule). No value is
  wrong under a definition the builder accepts. The lead's evidence, by the prompt's items:
  (1) the `evaluate_daily` dump diff (#36's `dump36` adapted: every snapshot of the
  non-database suite walked field by field, `context` only when set, every canonical result
  document hashed, and a sweep of dropped bars, missing proxy and benchmark, splits and setup and
  market variants on the first v1 and the first gates-only call of each funnel file) at a
  detached worktree of HEAD and on this tree: 1,868 HEAD records (85 results and 5 errors of the
  suite's calls, 1,728 variants, 418 of them under the gates key, 46 result documents and 4 sweep
  markers), 0 differing and 0 missing on the tree, before and after Review 2's changes; the tree-only records (17, then 29) all come from
  #37's tests. (2) The nulls a displayed row reaches under design 07's windows, by probe: a gap
  in any of the row's own windows drops the row before stage 5 (EMA50's 250 split-adjusted and
  R60's 61 total-return closes hold every own window), a sector without a proxy never reaches
  the watchlist, and with ingested prices (no sign) `C_d` > EMA50 ≥ 0, so the distances and ATR%
  are never null; RVOL50 is null on a zero mean, ADR% on a zero low, the jump, its date and its
  RVOL together on a zero total-return close among `d − 59 … d − 1`, the jump day's RVOL alone on
  a zero mean before it, the index's return without total-return bars, on a gap or on a zero
  close at `d − 60`, the proxy's share without split-adjusted or raw bars, when flat or when U + D
  = 0; each null names itself. The prompt's C1 recipe (L-1's total-return bar at `d − 80` dropped
  under a jump window of 100) loses L-1 at the universe gate (`universe_history_short`, 249
  sessions: the history counts sessions with all three bases); with one older session (251) the
  three jump entries are null and name themselves, the others and both ranks are U1's.
  (3) The fixture under design 07's setup (`_passing_market`, `_leader_reclaim_definition()`):
  rows SYN-A1, SYN-A2 and SYN-A4, ten entries each under decision 3's names,
  `relative_return_vs_market_60` null and naming itself (no IDX total-return bars), every known
  value at eight decimals, and without the blocks the document equals the `context=False` run
  apart from `setup_definition_hash`. Seven of SYN-A1's values, re-derived by hand from
  `fixtures/demo/README.md`'s closed forms, equal the engine's (0.00447586, 0.00931399,
  0.71721311, 0.01739997, 0.01706827, 0.01020408, 1.00000000; the proxy's share of 1.00000000 not
  re-derived), and its jump date 2026-08-20 is the later of seven exact 1/98 ties. (4) The section through `load_setup_file` on temporary files
  and through the builder, 16 cases: the schema refuses first by JSON path (`'gates' is a
  dependency of 'context'` among them), the builder by name; the full definition's bytes are the
  gates-only bytes plus one `"context":{…},` member; a window written `1.0` passes the schema and
  the builder refuses it, as for every window. (5) A v2 hand snapshot with a block renders the
  same `report.json` and `report.html` bytes as without, through both builders, no block name in
  them, and #36's null-row refusal fires beside a block; on the Compose database `persist_run` of
  #36's X1 run under the switch definition plus the section stores whole (60 evaluations, the
  rows of test_0010), its stored document carries a ten-entry block on both rows and re-hashes
  with the plain `json` module to the recorded hash. (6) The interim end to end (`swing demo
  --setup` a gated file with the section, a throwaway database): run.json names
  `canonical-output-v1` and result.json `canonical-output-v2`; with no market ids in the run
  configuration every candidate's stage 5 is UNKNOWN `bars_missing`, the watchlist is empty and
  no block appears; `swing replay` `reproduced`, `swing verify` `equal: canonical-output-v1
  62c0e698…`. That is what #39 inherits. (7) Mutants (the building session's harness and a
  schema plugin beside it): the prompt's six (the schema's `dependentRequired` among them), 19
  for the review's test-gap findings and three of the lead's, with a live control, over the three
  test files: 9 killed; 18 of the review's survived, and survived `tests/` whole too (`1015
  passed, 102 skipped` each): an EMA or close read from the raw bars, the
  relative return, EMA and ATR rounded before the last step, RVOL's mean taken as a median,
  ADR% as a ratio of sums or a median, the index's window ±1, ADR's window ±1, the share's
  window +1, the jump day's RVOL over 60 or 20 sessions, and three window swaps (the builder's
  ADR from the ATR key, ADR over the up-volume window, the index over the jump window).
  `_context_text` writing `str(value)` survives as an equivalent (`str` of a `date` is its ISO
  text); the duplicate-name guard dropped (L9) fails the block test. (8) `make web-build`,
  `make web-test` and `make compose-check` exit 0. The entry's claims hold (the counts, every
  probe value recomputed independently, the red reasons in the logs, the three sweeps, the
  zero-weight dump, no `ponytail:`) but three: the view was 34,640 characters, 34,671 being its
  bytes; the table credited `probe37.py` with the values measured after the first sweep, which it
  never prints; and the block, zero-weight and invariant tests came after the code (said above),
  so mutants stand for their red: L9 fails the block test, E14 and E19 the invariant tests, and
  the null mutant changes nothing outside a block.
- **Owner decisions of Review 2 (2026-10-13, one AskUserQuestion round):** apply the nine test
  gaps, the doc and record points, the shared context check and the `contracts.py` docstring
  (which takes `contracts.py` off the prompt's unchanged list); part B with the Compose database;
  part C's C1 (with the corrected recipe), C2, C3, C4 (as offered in the round: the jump and
  outcome unpacking, one read of the section in the builder, the dead proxy and close branches,
  the test-helper folds), C7 and C8, each in its own change.
- **Review 2's changes.** `setup.check_context(context, gates)` holds the section's rules (the
  gates key, windows of at least 1, `ema_fast` shorter than `ema_slow`); the builder calls it in
  place of its own gates check and of the context pair of its fast-and-slow loop, and
  `evaluate_daily` in place of the guard that copied the builder's words, so a definition built
  in code with a window of 0 (which wrote `relative_return_vs_market_0` as 0.00000000) or with
  equal EMA windows is refused by name before any row exists: red first (`2 failed, 207 passed`,
  `DID NOT RAISE` twice), then `209 passed`. The block test now pins the document's
  duplicate-name refusal on a row built by hand. New cases, each a hand value from an
  independent oracle (`oracle2.py`, plain `decimal`): C1/C2 with L-1's raw closes twice its
  line (the distances unchanged); C3 with one session of 10,000,000 among 49 (1.52542373); C4 with
  the window's edges (0.03125654); C5 with an index rounded once (70/873 = 0.08018328) and one
  rising 100 + i (−0.09650135); C6 with the jump day's volumes varied (3.33333333); C7 with the
  session before the window an up day (0.75581395); EMA21 after 5.73 (0.13098870) and ATR%20 on
  eight-decimal ranges (0.16666667) quantized once; a whole block under eight distinct windows;
  ADR% against a ratio of sums (0.05) and a median (0.06); the builder's eight distinct windows.
  No expected value of HEAD's tests changed. Docs: the view's Pending line folded in place (450
  lines, 34,664 characters), the `DailyInputs`, `features.py`, `setup.py` and `contracts.py`
  docstrings, `setups/README.md` ("an eight-decimal number" for "a fraction") and the three
  passages of `tests/reference/README.md`. The final sweep over the three test files, 58 mutants
  (the building session's 27 with three re-anchored onto `check_context`, the 28 above, L9 and
  the two `check_context` call sites): 56 killed, each by the case written for it; the control and
  the `str(value)` equivalent survive.

## Verification (with exit codes)

Machine-local overrides as in the #36 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000: 1,179 to 1,197).

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python <scratch>/probe37.py` | 0 | the values above, except those measured after the first sweep |
| the red, then green runs above | 2, 1; 0 | as listed |
| the mutant sweeps (`<scratch>/harness/sweep37.py`) | 0; 0; 0 | 18 of 25 killed; 25 of 25; 27 of 27 |
| `dump37.py` plain and under the null mutant; `diff37.py` | 0; 0; 0 | 12 documents; `outside a block in total: 0` |
| `make … check` (before the review) | 0 | the four check lines |
| `make … LOAD_ENV=: test` (before the review) | 0 | `1015 passed, 102 skipped in 39.13s` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0 | `Container swing-trade-db-1 Healthy`; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1200`, before the review); `swing_test_%` counted | 0; 0 | `1117 passed in 127.49s (0:02:07)`; `0` |
| `uv … lock --check --offline`; `git diff --check` (before the review) | 0; 0 | `Resolved 34 packages in 6ms`; no output |
| after the review's changes: `make … check`; `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`); `swing_test_%` counted; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0; 0 | the four check lines; `1015 passed, 102 skipped in 39.30s`; `1117 passed in 125.75s (0:02:05)`; `0`; `Resolved 34 packages in 0.42ms`; no output |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0) Less than a second ago` |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines; no output; nothing printed |
| Review 2: the dump diff, `python -m pytest -q -p dump37a -p no:cacheprovider tests` at a worktree of HEAD and on this tree, then `compare37.py`; after Review 2's changes the tree side and the compare again | 0; 0; 0; 0; 0 | `994 passed, 102 skipped`; `1015 passed, 102 skipped`; 1,868 common records, 0 differing, 17 tree-only; `1022 passed, 102 skipped`; 0 differing, 29 tree-only |
| Review 2: `make … web-build`; `make … web-test`; `make … compose-check` | 0; 0; 0 | built; `12 passed`; no output |
| Review 2: the probes of items 2 to 5 and the code-built windows (`.venv/bin/python <scratch>/{item2,item2b,item3,item4,item5_report,codebuilt}.py`; `python3 item3_hand.py`, `oracle2.py`, no swing import) | 0 each | as above |
| Review 2: `sweep37x.py` (28 mutants, the three test files); the schema plugin over three files; `suite37x.py` (L9; then the 19 survivors over `tests/`, four at a time) | 0; 1; 0; 0 | 8 killed, 20 survived (18 of the review's, the equivalent, the control); `1 failed, 198 passed`, the hook live; L9 killed; each of the 19 `1015 passed, 102 skipped` |
| Review 2, the shared check: the three touched test files before and after `check_context` | 1; 0 | `2 failed, 207 passed` (`DID NOT RAISE` twice); `209 passed` |
| Review 2: `make … check` after the edits | 2; 0 | E501 on one new line; the four check lines once wrapped |
| Review 2: the final sweep, `sweep37r2.py` (58 mutants, the three test files) | 0 | 56 killed; the control and the `str(value)` equivalent survive |
| Review 2 (C9): `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0 | `Container swing-trade-db-1 Healthy`; `0` |
| Review 2: `store37.py` and `e2e37.py` through `make … test` with `PYTEST_ADDOPTS` and `SWING_REQUIRE_DATABASE=1`; `swing_test_%` counted after each | 0; 0; 0; 0 | `1 passed` each; `0`; `0` |
| Review 2: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1200`); `swing_test_%` counted | 0; 0; 0; 0; 0; 0 | the four check lines; `1022 passed, 102 skipped in 42.18s`; `Resolved 34 packages in 0.48ms`; no output; `1124 passed in 127.71s (0:02:07)`; `0` |
| after Review 2's last edit of this entry: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines; no output; nothing printed |
| part B gate: `git diff --stat --` the prompt's unchanged list; `git status --porcelain`; the step-0 hashes retaken | 0; 0; – | `src/swing/calculation/contracts.py` alone, its docstring (the owner's choice); 18 lines; `git diff HEAD` `ac82278b…`, `-- src tests schemas` `ef850b20…`, this entry `da46e020…` (292 lines) |
| part B: `git fetch origin`; `git rev-parse HEAD origin/main`; `git commit` (the code, contracts, tests and their docs, 13 files: d497c48); `git commit` (the records, 5 files: 51ffcd2) | 0; 0; 0; 0 | both `7959002`; `git status --porcelain` empty after the two commits |
| part B: `git push origin main`; `gh run watch 38420809361 --exit-status`; `gh run view 38420809361 --json status,conclusion,headSha` | 0; 0; 0 | `7959002..51ffcd2`; `completed`, `success`, `51ffcd2…`; the log's `1022 passed, 102 skipped in 46.77s` |
| part B: the closing comment checked against this entry by a read-only agent (12 precision points taken) and the hygiene grep; `gh repo view --json visibility`; `gh issue close 37 --reason completed --comment …`; `gh issue view 37 --json state,stateReason,closedAt,comments` | 1; 0; 0; 0 | the grep found nothing; `PRIVATE`; `Closed issue onurqnel/swing-trade#37`; `CLOSED`, `COMPLETED`, `2026-10-13T15:33:10Z`, comment `issuecomment-6149169651` |
| part B: the M3-04 row of `docs/design/06-mvp-scope.md` set to `closed`, `–` | – | 14,517 characters, 240 lines (within 15,000) |
| after this entry's last edit, this row included: `make … check`; `git diff --check` | 0; 0 | the four check lines; no output |

## Not done

- **This record's own commit, push and CI** (`Record the push, CI run and close of issue #37`):
  made after this entry's last edit, so the next entry or the session report names its run.
- **A context value of 1e20 or more** aborts the run with decimal-v1's `NumericPolicyError` where
  the same inputs without the section return a result (the review's plausible finding): left
  as decimal-v1 rules a quantize error and as #36's zero-weight RS20 already does; real prices
  and volumes cannot reach it.
- **The review's other smells**, each a judgement call (C4 of the review prompt takes some in its
  own change): the proxy's share repeats stage 4's window
  and `accumulation_ratio` steps (sharing them would rework v1's stage 4, whose missing names and
  reason codes differ); `() if x is None else series(x, basis)` five times in `evaluate_daily`
  (the market lines of #35 use it too); `proxy_levels` and `proxy_dollar` travelling together;
  `jump[0]` and `outcome[2]`; `"context" in definition` read twice in the builder (the windows are
  checked before the gates key is read); and the test-helper folds (`_context_bars` beside
  `_ema_bars`, `_context_inputs` beside `_gates_inputs`, `_leader_reclaim_definition` beside
  `_count_form` and `_market_definition`, the window literals beside `CONTEXT` in
  `test_setup_definition.py`), which touch helpers other tests import, as #36's C4 did in its own
  change; Review 2's cut items too: the dead `proxy is None` and `close is None` branches of the
  context path, the four checks on the jump's position, the proxy's and index's series built per
  row, and `_context_text` (kept, as the module's helpers are).
- **`docs/agents/issue-tracker.md`**: not created; the code-review skill would have the owner run
  `/setup-matt-pocock-skills` (C8 of the review prompt, in its own change).
- **The block in the report**: `report-v2` ignores it until #41 (out of scope); Review 2's probe
  rendered the same bytes with and without a block, and C3 pins it in its own change.
- **A stored run whose rows carry a block**: no database test added; the block lives in the
  stored canonical document, which `persist_run` re-hashes, and the issue adds no migration.
  Review 2 stored one on the Compose database (above); C2 pins it in its own change.
- **The null jump entries under other windows** (a jump window of 100 with a gap): probed in
  Review 2, pinned by C1 in its own change.
- **`ponytail:` markers**: none added (`git diff HEAD | grep '^+.*ponytail:'` exit 1, no untracked
  file).
