# Independent numeric references

Create small hand-checked inputs and expected results here. Cover price bases,
information cutoffs, sessions, unknown data, the distinction between first
breakout and reclaim, immutable revisions, ranking, and canonical replay
hashes.

Expected values follow the root
[`CLAUDE.md`](../../CLAUDE.md#tests-and-evidence) "Tests and evidence" rule:
never produced by the implementation under test.

The files and what each pins (a file can appear under more than one bullet):

- `test_decimal_v1_contract.py` verifies the `decimal-v1` context, the
  eight-digit quantize limit, canonical text, `NaN`/infinity rejection, and
  signed zero. Expected values are written by hand from the `ROUND_HALF_EVEN`
  rule.
- `test_utc_v1_contract.py` verifies `utc-v1` naive rejection, UTC
  normalisation, canonical time text, unknown time staying `None`, the
  fraction/offset/grammar rejections and canonical text round-trip for
  `parse_instant_text`, and that an offset exceeding the `datetime` range is a
  `TimePolicyError`. Expected instants are hand UTC offset arithmetic over
  literal ISO 8601 text; the one test that calls `datetime.fromisoformat`
  directly pins CPython's behaviour, not the module's.
- `test_core_contracts.py` and `test_manifest_contract.py` verify the core
  contracts in `src/swing/calculation/contracts.py`: policy binding at the
  input boundary (naive and offset-less rejection, equivalent offsets, a DST
  wall clock, float/bool/NaN rejection, unquantized OHLCV), the bar logical
  key versus the revision content hash, session and manifest shapes, and the
  two manifest hashes. Expected hashes are `sha256sum` over hand-written
  canonical bytes, recorded in the 2026-09-10 worklog entry; the dataset
  manifest literal was re-derived on 2026-09-13 for the `feed` key and again
  when the input kind became the vocabulary value `bar_file`. They also pin
  that `make_bar_revision` refuses more than eight decimals or a value too
  wide to render, `make_corporate_action_revision` refuses the same for a
  dividend amount, and a `|` in an instrument id or feed is refused as the
  logical-key separator by every constructor that names one; that a manifest
  nested too deeply to decode is an `IngestionError` naming the file; and that
  a manifest input and an ingestion attempt carry the `InputKind` member, with
  `bar_files` refused by both constructors. Since #40 the vocabulary's hand
  literal names a seventh kind, `index_membership_file`, changed before the
  code.
- `test_database_settings.py`, `test_migrations.py`, `test_core_storage.py`
  and `test_cli.py` verify the environment-only settings, the migration
  runner, the schema's round trips and constraints, and the `swing` entry
  point; since #29 `test_cli.py` also pins, without a database, that `swing
  ingest` reads the settings first and refuses a faulty manifest before any
  database connection. Tests marked `postgres` need `POSTGRES_*` for a local
  PostgreSQL. How
  they skip, fail, print and use throwaway databases is described in
  [`docs/development.md`](../../docs/development.md), "[What a passing run
  does not prove](../../docs/development.md#what-a-passing-run-does-not-prove)"
  and "[Local database](../../docs/development.md#local-database)".
  `test_database_settings.py` runs pytest in a subprocess with a fake password
  and proves the password is absent from its output.
- The one JSON-schema loader, `swing.infrastructure.schemas` (#33):
  `test_schema_loader.py` pins that the four shipped schemas load, and checks
  that a missing file, bytes that are not UTF-8, text that is not JSON, JSON
  that is no Draft 2020-12 schema (worded on one line at its path in the
  schema, even where jsonschema's own dump of the refusal could not print), a
  `pattern` whose repetition count overflows the regex compiler, and a file
  nested too deeply to decode all raise one `SchemaFileError`. That error
  names the file, keeps the original error as its cause and is a `ValueError`,
  so the note projection `swing.runs.note_input` reports a broken claim schema
  as a `CommandError` naming it. The callers' cases sit with their own tests:
  `test_setup_definition.py`, `test_session_calendar_v1_contract.py` and
  `test_manifest_contract.py` each turn the loader's error into their own,
  caused by it and naming the schema once; `test_text_fixture.py` covers the
  claim schema. A standing guard scans the package's source and pins that
  jsonschema's `SchemaError` is named by no module but the loader, the
  issue's outcome check kept as a test. Expected messages are literals built
  from the test's `tmp_path` and the texts of the standard library and
  jsonschema, measured in the 2026-10-11 worklog entry.
- Fixtures, raw archive and ingestion: `test_raw_archive.py`
  (content-addressed store, `sha256sum` values), `test_bar_csv_grammar.py`
  (the `fixture-csv-v1` grammar, reordered columns, every rejection, the core
  contracts' reference bar hash; since #40 an index-membership row read by
  header and the file's six rejections), `test_text_fixture.py` (the shipped
  note and claim, every out-of-schema or unverifiable payload, the import scan
  of the ingestion path), `test_demo_fixture_manifest.py` (the manifest against
  its schema and the core manifest contract, file hashes, the session window,
  row counts, price bases, minute/daily consistency, universe thresholds and the
  two traps), `test_fixture_reference_examples.py` (the hand-derived closed-form
  values for the daily funnel and stage 6, checked by plain `Decimal` arithmetic
  over the fixture rows, never by the engine), `test_demo_fixture_generator.py`
  (the drift check that the checked-in tree equals the generator's output),
  `test_leader_reclaim_fixture.py` (#42: the same drift check for
  `fixtures/leader_reclaim/`, its manifest, file hashes, masked ids and market
  ids, and the README's hand table for the daily funnel and stage 6 under
  `setups/leader_reclaim_v1.json`, through the replay's two calls, offline) and
  the `postgres` suite `test_fixture_ingestion.py` (identical bytes twice,
  changed bytes as a second revision, archive-to-row links, a rejected file, the
  open-bar snapshot loaded in receipt order, symbol and offset round trips, no
  network or process call during ingestion, the refused feed change and
  re-hashed identity, metadata and rights faults refused before any write, NUL,
  oversized and backdated files as single rejected attempts, a role-named schema
  and a backwards clock step; since #40 an index-membership file stored once
  over two loads and the next dataset version adding one row, a closing row
  learned later stored beside the open one, each attempt naming the kind).

- Daily features, setup definition and funnel: `test_daily_features.py` (six
  hand-written bars: true range, ATR and its warm-up, returns, SMA, even/odd
  median, base width, ratios, the accumulation proxy with a flat day and a
  zero denominator; since #34 the EMA's seed and recursion, its once-only
  quantize against a per-step one, the linear lag, its exact `5n`-close
  contract and its own context under a hostile caller's; since #37 ADR% as the
  mean of `H/L − 1` on three hand windows, with a zero low and an empty window
  unknown, and on two that tell it from a ratio of sums and from a median, and
  the largest one-session return, a falling session after it
  counting for nothing even when the fall is larger than the rise, an exact tie
  and a tie at eight decimals both taken by the later session, too few closes
  and a zero previous close unknown),
  `test_setup_definition.py` (`setups/base_reclaim_v1.json`
  against its schema, the `sha256sum` definition hash, every threshold as a
  Decimal, rejections of a float, a malformed decimal, a zero window, an
  unknown key, a wrong hash, a file nested too deeply to decode and a
  threshold with more than eight decimals or too wide to render, the latter
  also through the loader, with the shipped decimal texts checked by hand;
  since #23 each stage rule's reported thresholds by canonical name,
  eight-decimal text (read by hand from the file) and unit in report order,
  and none for the ranking rule; since #34 the count form of the leader
  section, which builds to `LeaderCountRule` and reports `max_leaders`, the
  eight leader sections of mixed or no form, a count of 0 and a count or EMA
  window written as text, which the schema refuses with one message for the
  whole section and the builder refuses by name, and a count-form document
  whose ATR windows break the fast-before-slow rule; since #35 the optional
  market section, which builds to `MarketRule`, reports
  `max_volatility_close` and enters the definition hash while the shipped
  file keeps its own, and five malformed market sections (either key
  missing, an unknown key, an index EMA window of 0, the maximum written as
  a JSON number), which the schema refuses and the builder refuses by name;
  since #36 the optional `gates` key `leader_and_market` beside the market
  section, which builds to `Gates.LEADER_AND_MARKET` and enters the
  definition hash while a definition without it keeps its bytes, and the
  key without the market section or of another value, which the schema
  refuses (`dependentRequired`, the enum) and the builder refuses by name;
  since #37 the optional `context` section of eight windows beside the gates
  key, which builds to `ContextRule` and enters the definition hash while a
  definition without it keeps its bytes, eight distinct windows each in the
  field of its own name, the section without the gates key,
  with a missing or unknown key or a window of 0 or written as text, which the
  schema and the builder refuse, and equal EMA windows, which only the builder
  can refuse; since #40 the optional `universe.index_ids`, which enters the
  definition hash and reports no threshold, refused when empty, a text,
  repeated, holding an empty id or misspelled; since #42
  `setups/leader_reclaim_v1.json` under the `sha256sum` hash of its 1111
  hand-written canonical bytes, an unapproved `hypothesis`, the issue's values
  in each rule, a note naming a source for every number, and the sha256 of
  `base_reclaim_v1.json` itself)
  and `test_daily_funnel.py` (the fixture dataset at the documented cutoff:
  universe statuses and values, sector RS20 and breadth, the leader ranking on
  the total-return basis with its tie, stage 3-5 values, the watchlist order
  and the frozen pivot/boundary/epsilon/expiry, the canonical document's
  independence from run id and clock, the future-bar and later-correction
  invariance, the leaked cutoff that flips SYN-B1, the cutoff before readiness
  as a valid empty result, and hand-built cases for the sector cap, the
  20-row display limit and split resolution). Expected values are hand
  arithmetic recorded in the 2026-09-11 worklog. Since #19 the sector-cap cases
  pin the UNKNOWN cut (ADR "Stage-1 sector cut UNKNOWN"): an UNKNOWN sector
  whose RS20 is unknown, greater, or equal with a smaller sector id could
  outrank a passing one, so the third passing sector is UNKNOWN
  `sector_cut_unknown` (cases A, C, D of the issue), selected when the UNKNOWN
  sector could not outrank it (B, the tie's other side), and a selected sector
  keeps its position as rank (F); the hand values of the eight-sector test
  changed in their own change (E). Since #22 the file also holds the code-side
  control of migration 0005's two missing-name CHECKs (a PASS names nothing
  missing, an UNKNOWN names something) and SYN-A1's value insertion order in
  the universe and every stage with `missing` empty, the tuple order the report
  takes as it is while the canonical document sorts it; the order inside a
  multi-name `missing`, which the stored `funnel_evaluation.missing` rows keep,
  is asserted only as a set. Since #23 a characterisation pins every
  evaluation's threshold (name, unit) list on the fixture: its stage's list
  in report order, empty only at stages 1 and 2 with
  `sector_membership_unknown`, every stage carrying its list and every sector
  the stage-1 list; the canonical document sorts thresholds by name. A second
  case reaches that edge, which the fixture does not: without SYN-A1's one
  membership, its stages 1 and 2 are UNKNOWN `sector_membership_unknown` with
  no thresholds and its stage 5 is UNKNOWN `prior_stage_unknown`. Since #25
  the hand-built cases reach stage 2 on values alone (`evaluate_leaders` over
  `LeaderValues`, with no bars or sessions; L1 to L8 of the issue, the
  owner's L9 and the review's L10 and L11): the strict leader count, where
  the member at position `count` leads, under the shipped `ceil` and a
  `floor` variant; the undecided band with one and with two unknown relative
  returns; the instrument-id tie, with the verdicts in input order; a missing
  proxy against missing bars; the cut checked before the trend chain, with a
  known failure winning over an unknown; the trend-chain equalities; the
  eight-decimal quantize of the compared values; the count taken over every
  member, known or not; and a known relative return under a missing proxy
  return, never PASS. Their expected values are hand arithmetic from ADR
  "Leader cut" and "Status precedence", design 03 stage 2 (the strict
  `C > SMA50 > SMA200`) and decimal-v1 (the eight-decimal quantize) on the
  issue's cases, the owner's L9 and the review's L10 and L11. Since #34 they
  reach stage 2 under the count form too (`evaluate_leaders` under a
  count-form definition built from the shipped document; L1 to L4, T1 and T2
  of the issue): the fixed count of 3 leading the first three, the band at the
  fixed count, a sector smaller than the count, a leader failing the EMA leg
  not replaced by the fourth, the strict leg on the hand quotients 5104/51 and
  5096/51 and on an EMA of 99.999999996 that quantizes onto the close, an
  unknown EMA after the cut, an unknown close, and in the band a failing leg
  (FAIL) and an unknown EMA (`leader_cut_unknown`); and through
  `evaluate_daily` on a 300-session hand series (E4 and T2): the EMA50 read
  from the last 250 closes alone, 100.00000000, failing the strict leg with
  `ema_50` recorded and no SMA value, a 249-session stock and one with a gap
  in the window UNKNOWN `bars_missing` naming `ema_50`, close and EMA read
  from the split-adjusted bars while the raw and total-return bars differ,
  and `ema_20` recorded under an EMA20 file. Since #26 they
  reach stage 5 on values alone too (`setup_verdict` over the statuses of
  stages 1-4, the pivot distance, whether a feature was recorded missing, the
  `SplitCheck` and whether a next session is listed; S1 to S6 of the issue, the
  owner's S7 and S8 and the asserts its second review added to S1 to S6): pivot
  distance 0.03 passes and 0.03000001 fails, at the eight-decimal value, with
  the half-even tie 0.030000005 passing, 0.030000006 failing and a distance of
  0 passing; the maximum taken from the setup (0.04 passes under a maximum of
  0.05); the stage's check order, with each of stages 1 to 4 counting, a known
  failure winning over every unknown and a missing feature as the last unknown;
  a split check whose status and reason disagree refused; and an unknown
  distance never PASS. Four fixture cases pin stage 5 through `evaluate_daily`:
  SYN-A1 with a split pending for the next session is FAIL `split_pending` and
  off the watchlist; SYN-A1 under an ATR window of 249 with one old
  split-adjusted bar dropped is UNKNOWN `bars_missing` with only `atr_249` and
  `epsilon` missing; under a maximum pivot distance of 0.0045 SYN-A2 is FAIL
  `close_too_far_below_pivot` while SYN-A1 still qualifies; and under an
  accumulation minimum of 0.60 SYN-A1 fails stage 4 alone and is FAIL
  `prior_stage_failed`. Their expected values are hand arithmetic from ADR
  "Status precedence", "Split status", "Cutoff and expiry" and "Gap rule",
  design 03 stages 4 and 5 and decimal-v1, on the check order issue #26 states
  and the owner's decisions 1 and 3; the two variant-threshold cases start from
  the distances and accumulation ratios the fixture tests already pin by hand.
  Since #35 they reach the market gate (G1 to G5, P and X1 to X4 of the
  issue): on values alone at `market_verdict`, both legs passing on the EMA50
  5102/51, the strict index leg at an EMA equal to the close, on 5098/51, on
  an EMA of 99.999999996 that quantizes onto the close and on a close of
  100.000000004 that quantizes onto the EMA, the strict volatility leg at
  17.00 and at 16.999999996 and under a rule's maximum of 18, a known failure
  winning over an unknown value with the index code first, and an unknown EMA
  or close; at `setup_verdict`, the market's pair checked after the prior
  stages and before the pivot distance and the split check, and a pair whose
  status and reason disagree, or that is left out under a definition with the
  market section or passed under one without it, refused; and through
  `evaluate_daily` on the demo fixture with in-memory index and volatility
  bars under `base_reclaim_v1`'s rules plus a market section, the fixture's
  watchlist with the three market values and the maximum recorded first in
  every stage-5 evaluation, only `d`'s volatility bar ready at the cutoff
  counting, a failing market emptying the watchlist, no market ids leaving the
  two qualified stocks UNKNOWN, the values a missing bar, a gap or a short
  history leaves missing, an `index_ema_window` of 3 setting the EMA's window
  and its recorded name, and `base_reclaim_v1` ignoring the market inputs.
  Their expected values are hand arithmetic from design 07 "Gates", "Market
  gate" and "Notation", ADR "Status precedence" and decimal-v1.
  Since #36 they reach the `gates` key (S1, S2, X1 to X4, R and D of the
  issue): at `setup_verdict`, stage 5 reading only stage 2 of the four prior
  statuses beside the market and never comparing the pivot distance (0.25
  passes where v1 fails `close_too_far_below_pivot`; an unknown distance is
  still UNKNOWN `bars_missing`), and a prior of another count refused;
  through `evaluate_daily` on the demo fixture with the #35 market bars, a
  failed stage 4 and distances above a maximum of 0.001 left as context,
  stage 2 still gating, an unknown stage 2 beside a failed stage 4 naming
  `prior_stages`, and a missing benchmark leaving the rows
  ranked by relative return with a null sector relative strength (the cut
  at `max_rows` 1 and 0 leaving the rest in `beyond_limit` in that order),
  whose result document names `canonical-output-v2` and writes the nulls; a
  201-session consolidation window with one bar missing leaving a row's base
  width null in the document while v1 reports the prior stages; on a
  one-stock synthetic universe, a close 25% under the pivot reaching the
  watchlist while stages 1 and 3 fail as context; and at `rank_candidates`,
  relative return then id, design 01's order still refusing an unknown key.
  Their expected values are hand arithmetic from design 07 "Stage 5, ranking
  and stage 6" and "Context (zero weight)" and ADR "Status precedence", on
  values the fixture tests above pin.
  Since #37 they reach the context block (C1 to C7 of the issue) through
  `evaluate_daily` under design 07's `leader_reclaim` built in code (the count
  form, the market section, the gates key and the context section) on
  one-sector synthetic universes: the distances to EMA9 and EMA21 on a line
  (4/345, 10/339) and after one step (0.8/50.2, 20/1102); RVOL50 above and
  below a mean of 1,200,000 and a zero mean, null and named missing with the
  rank kept; ADR%20 and ATR%20 on 21 bars of one range; the return against the
  index (1/9 − 0.05) and an index without total-return bars, null, with
  nothing outside the block moving; the largest jump with its date and its
  RVOL50, alone and in a tie the later session takes; the proxy's up-volume
  share (130/172) and a flat proxy, null, its stage-2 return unchanged; the
  whole block of two rows by hand (units, the ISO date, nulls naming
  themselves, no money-flow or institution word, a name written twice refused
  by the document); zero weight, the same universe with and without the section
  differing only in the blocks and the definition hash, a row beyond the
  display limit included; and no block under `base_reclaim_v1` or the gates
  key alone. The 2026-10-13 review added cases that tell each value from a
  near miss: raw closes twice the line, the mean volume against the median, the
  window edges of ADR%20, an index rising 100 + i and one rounded (1/9 − 3/97),
  the jump day's RVOL and the proxy's share against longer windows, EMA21 and
  ATR%20 quantized once (5.73 after 5.00; ranges of eight decimals), eight
  distinct windows in one block, and a context section built in code past the
  builder (no gates key, a window of 0, equal EMA windows) refused by
  `evaluate_daily` in the builder's words; under a jump window of 100 a gap in
  the jump's closes nulls the jump, its date and its RVOL together, each naming
  itself (its follow-up C1). Their expected values are hand
  arithmetic from design 07
  "Notation" and "Context (zero weight)", design 03's stage-4 formula and
  decimal-v1 (the 2026-10-13 worklog's probes).
  `test_daily_funnel_robustness.py` covers the funnel under data the fixture
  never exercises (a missing benchmark, one missing historical bar, two
  splits, non-integer split ratios, a second feed, equal windows, malformed
  session rows, a sector without a proxy, three sectors whose proxies have no
  bars leaving SYN-A's cut and its members' stage 1 UNKNOWN with
  `sector_selection` missing, case G of #19) and the single-rounding rule for
  derived values; since #22, SYN-B1 typed as an ETF reports the excluded type
  before its failing price.

- Sessions, aggregation, reclaim and replay: `test_sessions.py` (13 / 7 / 0
  closed 30-minute intervals from the fixture's session windows, a holiday's
  0 being its absent window (#28), the four DST-boundary rows with the local
  09:30 open recovered by hand from the listed offset, a five-interval session
  and a span that is not a whole number of intervals), `test_aggregation.py`
  (the thirteen and seven 30-minute bars of both minute stocks against the
  generator's script table, the session bar against the shipped daily rows,
  readiness at the cutoff, a dropped minute, the open snapshot, another feed,
  a `suspect` revision, the shell-hashed lineage of the triggering bar, the
  generalised selection against the shipped row counts and no bar for an
  interval that has not ended at the cutoff),
  `test_reclaim.py` (the documented above / neutral / lost / neutral /
  reclaimed sequence with one event, its full document and `sha256sum`
  idempotency key, SYN-A2's first breakout only and expiry, delayed and absent
  data, the last interval pending after the close, execution ids changing
  nothing, no corporate-action source, late-known splits, no session at the
  expiry, and hand-built cases for the first breakout, the boundary, a gap,
  the band edges and the terminal reclaim; the validated session list, a
  delayed minute pending until the session is complete and a gap after it
  across two cutoffs, minutes usable before their own end, a hole pending
  while the last interval is unavailable and every hole a gap once the
  session is complete (its close plus the completion wait, not its last bar),
  the `EventKind` vocabulary with a key the document refuses when the fields
  do not reproduce it, availability reported on rows a split or a missing
  source stopped, and the `raw` basis refused by the engine; since #38, the
  `reference_levels` beside a v2 event: on the hand walk W, the session low
  and `d`'s frozen low, the minute VWAP told apart from the bars' 50.28, an
  earlier minute low and one inside the triggering interval, one silent
  interval leaving the VWAP over the traded minutes, zero volume naming the
  VWAP missing beside the event while the row stays PASS, a corrected minute
  moving the low under the `sha256sum` hand key and one after the
  completeness instant moving nothing, and byte-identical event documents
  under another run id; on other walks, no value without an event, the low
  frozen at stage 5 through `evaluate_daily` from the split-adjusted bar and
  kept against a later correction, and on the demo fixture under design 07's
  setup SYN-A1's three values by hand from its CSVs, none beside SYN-A2 or
  SYN-A4)
  and `test_replay.py` (a temporary
  raw archive of the retained inputs, the hand-hashed configuration document,
  the original evaluation's result hash against the baseline hash of
  `golden_master.py`, the one assertion of it that needs no database, so CI
  runs it, the record round trip and its tampering rejections, replay under
  another run id reproducing the hash, a later correction changing nothing,
  missing and damaged evidence, an incompatible setup or contract version, a diverged
  and an unverified record, code identity reported beside the result, a
  contract violation as an explicit failure, the comparator's paths, and the
  import scan of the stage-6 and replay modules; two objects under one ref
  both parsed under their own hash, a run identity naming another dataset as
  `incompatible`, a dirty record matching no revision, an unparsable retained
  object, an unknown input kind refused on load, the daily-only and `raw`
  basis record rules, a deeply nested and a non-UTF-8 record file, a dirty
  current checkout matching nothing; the resolved inputs handed back for the
  report, a run id holding the setup-instance separator and a record holding
  a text that is not valid Unicode; since #30, without a database, the result
  attached to its draft record by `attach_result`: the record finished with
  the baseline hash and the finish instant, a finish before the start refused
  and one at the start accepted, a finish with an offset normalised to UTC, a record
  of another run, another setup file, a result of another dataset, setup,
  daily cutoff or stage-6 cutoff, a stage-6 part missing from a stage-6 run or
  carried into a daily-only one, and a record naming another result hash, each
  refused before any storage; since #31, the draft record `start_run_record`
  starts from `_record`'s hand values, equal to that hand assembly and to its
  document, the daily-only rule and the manifest maker's `ContractError`
  reached through it unwrapped, and `ReclaimConfiguration()` equal to the
  30-minute `raw` basis; since #32, without git or a database, for a clean
  record and context, a dirty current checkout, another lock, a dirty record
  and another current revision, the replay command `swing.runs.run_replay`
  driven by `fixed_run_context`, the hand `RunContext` adapter of
  `conftest.py`, on a hand `run.json` with its frozen `setup.json` and the
  module archive: the whole `replay.json` against a hand `replay-v1`
  document, the report's replay execution block and match flags, and
  `result.json` at the baseline hash; since #39, the market ids of the run
  configuration: the hand 470-byte document, the round trips of the fixture
  and market records and of one naming the index alone, which writes that id
  only, a market key deleted or added and an empty index or volatility id
  refused, the ids filling the inputs' market roles, a v2 manifest under
  base_reclaim_v1 and a v1 manifest under #36's switch definition each
  `incompatible`, a result of another output version refused by
  `attach_result`, and an in-memory `leader_reclaim` run on two hand market
  files, its manifest naming `canonical-output-v2`, replayed `reproduced`
  with both ids and with a volatility id that has no bars; since #40 the demo
  dataset plus a hand index-membership file under base_reclaim_v1 and the
  universe key, resolved into its bindings and replayed `reproduced`, the
  dataset without it resolving to no source, its members UNKNOWN, and two
  such files resolving the rows of both). Expected
  values are the fixture's definition, shell `sha256sum` results and hand
  instants recorded in the 2026-09-13 worklog; for #30, the case literal each
  refusal must name, in the texts `persist_run` raised before (measured on the
  unchanged tree, worklog entry `2026-10-10-issue-30-attach-result.md`), and the
  two stage-6 texts the owner chose; for #31, `_record`'s hand assembly the
  draft is compared with, the module literal `CONFIGURATION_HASH` (the shell
  `sha256sum` of the hand-written `CONFIGURATION_BYTES`) and the hand-written
  run mode 1, three version texts and start-instant text; for #32, the fixed
  context's hand inputs (2026-09-01T09:00:00Z and one second more at each
  reading, the ids `run-fixed-1`, `run-fixed-2`, …, `CODE_REVISION`,
  `OTHER_REVISION`, `EMPTY_SHA256` and `"f" * 64`), which the documents must
  carry back unchanged, the recorded manifest hash read from the record the test
  wrote, the 60 resolved inputs (the manifest's 58, the calendar and the
  corporate actions), `replay_original_run`'s match rule; for #39, the shell
  `sha256sum` of the hand-written `MARKET_CONFIGURATION_BYTES`, the market
  values 75.90, 73.45 (design 07's EMA50 lag on SECT-A's linear closes) and
  16.99, and design 07's rule for the volatility id without bars (the two
  leaders UNKNOWN, the seven stage-2 failures FAIL); and the baseline hash. That
  hash is the one expected value the engine itself produced, a regression pin: a
  new `BASELINE_RESULT_HASH` literal is accepted only in its own change, apart
  from the code that moves it, and only after the owner has reviewed the
  `compare_documents` difference between the old and the new fixture document
  (ADR "Pre-feed decision round", 2026-09-30).

- Revision selection: `test_revision_selection.py` (the SYN-A2
  2026-08-28T19:59:00Z pair, whose open snapshot carries the higher
  `bar_revision_id` than the closed bar). It pins that `series.select_bars`
  never reads an id, an insertion or a list position as recency: both list
  orders, four cutoffs around the two readiness instants, the derived last
  half hour with its closing revision hash, and stage 6 pending and then
  expired. Expected values are the fixture's CSV texts, the generator's last
  half hour and shell `sha256sum` results recorded in the 2026-09-13 worklog.
  Since #20 it also pins the full tie of two revisions (ADR "Pre-feed decision
  round"): a pair equal on `ready_at`, `received_at` and `content_hash` that
  differs in `interval_end` is refused with a `ContractError` naming the key,
  in both list orders, on the daily timeframe and beside a third revision that
  wins or loses (R1, R5, R7 of the issue); an exact copy, a copy differing only
  in receipt metadata, a revision ready later and a pair that never competes
  are not refused, a copy never replaces the revision already selected
  (R2–R4, R6), and a revision of another key with the same order keys never
  ties. Expected values are hand instants and the shell `sha256sum` of
  the hand content document, recorded in the 2026-09-30 worklog entry of #20.

- Run inputs, persistence, reports, artifacts, preview and the demo CLI:
  `test_run_defaults.py` (the typed run defaults of the manifest's fixture
  block and their refusals; since #29, without a database, the source-note
  facts `swing.runs.note_input` builds from the loaded demo manifest and a
  temporary archive, each fact read from its own field on a copy whose
  instants differ, an archive without the note or with a note that is not
  UTF-8 refused as a command error, and the `fixture.text` bindings it
  looks up refused at load when they name no input of their kind or a
  second note is listed; since #39, the optional market block outside the
  hash, its ids in the run defaults where the demo has none, an empty id, an
  empty block or a misspelled role refused, and, `postgres`, `swing demo` on
  a copy carrying the block recording both ids with test_replay's hand
  configuration hash beside the baseline result hash, and on the demo
  manifest no market key, the 406-byte hash and the output version its setup
  produces in run.json as in result.json, v1, or v2 under #36's switch
  definition, each replayed `reproduced`),
  `test_provenance.py` (the code revision and dirty
  flag from git in a throwaway repository with an isolated environment, a file
  name git prints raw and not as UTF-8, the lock hash against the FIPS sha256
  vectors, the run-id pattern), `test_results_persistence.py` (`postgres`,
  except seven database-free tests of the finality table, the engine's
  declared triples, the 0002 constructors and the migration text: the
  eleven stage-6 finality triples in code and in the
  `reclaim_evaluation_finality` CHECK (created by 0005, replaced by 0006), the
  reason vocabularies (since #40 those of 0011, with 0009's, 0008's, 0007's and
  0005's funnel lists as the superseded ones), the status rules of both evaluation
  tables, the attached fixture run stored whole and re-hashing to the baseline
  hash through the database, one event per key with both triggers reported, a
  failure leaving no row and the approval rule; since #36 a run under the
  `gates` key whose rows have no sector relative strength, refused by 0005's
  NOT NULL at 0009 and stored and re-hashing after 0010, and since #37 the same
  run with the context section, its rows' blocks stored in the result document
  with no migration and re-hashing too; since #38 the same run with stage 6 on
  the fixture's minutes, SYN-A1's event storing its reference levels in the
  document only, under its `sha256sum` key, the outcome, event and instance
  rows as a v1 run's; since #30 a result
  of another run, setup, daily cutoff or stage-6 cutoff is refused by
  `attach_result`, before storage, in `test_replay.py`), `test_reporting.py`
  (hand-built
  snapshots: byte-identical renders, escaping, a claim that never reaches a
  computed cell, the four outcome headlines and the undecided instruments
  behind them, the instruments beyond the row limit, provenance on every
  candidate, instrument, sector and stage-6 row with `computed_by` naming the
  replay beside the recorded ids, event lineage, the replay label, a setup
  file that is not the recorded one, the display and claim-time gates, reason
  templates, import scans; since #36 a `canonical-output-v2` row with a null
  value refused naming the version; since #37 a v2 row's context block
  changing no byte of either report, the refusal of a null row value still
  firing beside one; since #38 an event's reference levels, with a known or a
  null VWAP, changing no byte of either report either (since #41 these three
  pin a v2 result under a run recorded as v1, which keeps `report-v2`); since
  #41 the `report-v3` of a run recorded as v2: the market section from stage
  5's recorded values and reason (a passing market, a failed leg, a missing
  leg, no stage-5 evaluation), the context and reference labels on stages 1,
  3 and 4 and on stage 5's pivot distance only, the row's block and null value
  as missing names, the values beside an event with a known and a null VWAP,
  the same in the replay report, every new label's wording and an escaped
  `<script>` name, and an instant refused in a context block; and the demo
  fixture's v1 `report.json` and `report.html` pinned by sha256, measured
  before #41, regression pins the renderer produced, which the root rule on
  independent expected values does not cover, like the baseline hash: a new
  value of either only in its own change, after the owner has reviewed the byte
  difference; and the review's five market-section cases: the volatility
  reason, `bars_missing` naming no market value, a reason recorded on a later
  stage-5 row alone, a missing index leg and the EMA reference by name),
  `test_artifacts.py` (one set of one
  kind per directory, the atomic swap and its failure paths, no parent left by a
  discarded output, the verify reader's guards, the `replay-v1` status and
  result rule, a text that is not valid Unicode, and its difference listing;
  since #39, the output version an equal pair names, `MISSING` when none),
  `test_preview.py` (the loopback server serves complete sets only, never a
  symlink or a FIFO, a result only when the checked record names it, 404
  elsewhere, a port in use as one line on stderr) and `test_cli_demo.py`
  (`postgres`: demo, replay and verify end to end against the baseline hash,
  the replay reading the `setup.json` the run froze and refusing a record
  without one, refusals before any database work, missing evidence, a
  mid-session stage-6 cutoff, untrusted text printed escaped, no traceback, the
  runtime-import allowlist; since #32, `swing.cli._context` replaced by the
  fixed run context: a demo and its replay whose execution blocks, code
  identity and match flags are hand values, and a dirty demo recording its
  flag; since #33 a claim schema that breaks before the note projection, which
  ends as the stored run's one-line error naming the file, exit 1; since #39,
  on its own database, a copy of the fixture with test_replay's market files
  and block under the gated definition: the watchlist SYN-A1 and SYN-A2 with
  the market values 75.90, 73.45 and 16.99, `canonical-output-v2` in
  `run.json`, `result.json`, the stored run and the report's run header, both
  ids and test_replay's hand configuration hash, the replay `reproduced` and
  `equal: canonical-output-v2` with the recorded hash; since #40, each on its
  own database, base_reclaim_v1 plus `universe.index_ids` on a copy of the
  fixture with test_replay's hand membership file, SYN-B1 and SYN-B2 stored as
  universe FAIL `universe_not_index_member` and the watchlist SYN-A1 and
  SYN-A2, and on the fixture without it, each SYN-A stock stored as UNKNOWN
  `index_membership_unknown` and the insufficient-data headline, both
  `reproduced`, `equal: canonical-output-v1` and the issue's sentence in both
  reports; since #41's follow-up C1, the gated run's `report-v3` pinned by
  hand: the version, the market section's six texts under the no-reason
  sentence, the context and reference labels on every instrument's stage 1,
  3 and 4 cells, on the two sector rows and the three stage counts, stage 5's
  `pivot_distance` and `max_pivot_distance` alone, `ranking.missing` empty,
  SYN-A1's event with #38's three levels, the market heading before the
  outcome's, and the replay's report the same under its observation label;
  since #42, on its own database, the shipped `leader_reclaim_v1.json` on
  `fixtures/leader_reclaim/`: a stored `canonical-output-v2` run, the watchlist
  LR-1 and LR-3, `report-v3` with 14 keys, the README's market values and
  LR-1's levels, `reproduced` and `equal: canonical-output-v2` with the
  result.json's sha256).
  Expected values are hand literals, `hashlib`/`sha256sum` values
  and the baseline hash of `golden_master.py`, measured before #5 existed and
  recorded in the 2026-09-13 worklog; the 2026-09-14 review additions are
  derived in that day's entry; the #32 fixed instants and ids are the
  adapter's hand inputs, in the 2026-10-11 entry; the #39 market values are
  test_replay's case 7 derivation (worklog 2026-10-14); the #40 rows follow
  from the issue's rule and the fixture's bindings and SYN-A8's gap; the #41
  pins are #39's market values, the texts of the ADR section "`report-v3`
  (2026-10-15, issue #41)" and #38's hand levels; the #42 values are the hand
  table of `fixtures/leader_reclaim/README.md`.

- End-to-end acceptance: `test_mvp_acceptance.py`, a `postgres` suite, covers:
  - the SYN-B1 correction appended to the database and the archive after the
    demo records its run: the original record still replays equal, and so
    does an archive without the correction
  - removing the original SYN-B1 daily object while the correction is present:
    `non_reproducible`, naming the ref and the hash
  - every candidate, instrument, sector and stage-6 row traced to the recorded
    run and to exactly the bar files of its own instrument under their manifest
    hashes, and the event to the stored triggering revision
  - a later daily cutoff through `swing demo`: it sees the 5.01 next-session
    bar and yields an empty `insufficient_data` watchlist

  Also covered:
  - `test_reclaim.py`: minutes outside the listed session (the row 30 minutes
    late, an hour late or an hour early, and minutes in New York time written
    as UTC), the guard's place before the corporate-action and split checks,
    and a holiday on the expiry date; none of them can trigger
  - `test_sessions.py`: the gaps `starts_between_sessions` flags, on both
    sides, next to a listed neighbour and with none
  - `test_daily_funnel.py`: the 5.01 flip at the later cutoff

  Expected values come from the fixture README's closes and file list, hand
  interval counts and bounds, the baseline hash and `hashlib` values, derived
  in the 2026-09-14 worklog entries.

- Session calendar: `test_session_calendar_v1_contract.py` covers:
  - tzdata as a locked direct dependency whose IANA release is the hand
    literal `2026c`, and the zone read from the package even under a decoy
    `TZPATH`
  - the local-time guard: a non-existent (2026-03-08 02:30) and an ambiguous
    (2025-11-02 01:30) New York time raise `TimePolicyError`, and a hand
    `Africa/Cairo` calendar whose session times fall in its weekday transitions
    is refused the same way
  - hand UTC bounds for a summer, a winter, an early-close, a holiday and a
    weekend date and both DST boundaries, with 13 / 7 / 0 intervals
  - the calendar reproducing `fixtures/demo/sessions.csv` row for row, every
    other weekday of the window a holiday, a date outside the coverage unknown
  - the file's rules, its definition hash (a `sha256sum` literal) and its
    schema and loader
  - the two versions as inputs of the run-manifest hash

  `test_replay.py` covers the sessions re-derived from the recorded calendar,
  a missing calendar and unavailable versions as `non_reproducible`, and the
  `run-record-v1` refusal; its configuration literal is a hand document.
  `test_cli_demo.py` checks the versions and the calendar hash in `run.json`
  and a calendar file that does not load.

  `test_session_calendar_v1_contract.py` also covers a refusal case for every
  calendar rule (repeats, early-close order, a date after the coverage, early
  and regular closes at the open, sources, top-level keys, date text; the
  reversed coverage reaches its own check), the inclusive coverage end, a
  reversed range and a range ending on `date.max`, a decoy on
  `America/Chicago` that no earlier lookup can have cached, a repeated key
  refused by the loader, and a tzdata without a release. `test_replay.py` also
  covers a retained object that is no calendar, a calendar shorter than the
  dataset, both versions unavailable, a repeated key and a byte-order mark,
  and the tzdata cases. `test_cli_demo.py` reads both versions back from the
  stored `calculation_run` row; `test_reporting.py` pins `report-v2`;
  `test_artifacts.py` and `test_preview.py` name the refused `run.json`.
  Expected values are derived in the 2026-09-15 worklog entries.

- Stage-6 completeness instant (the session's close plus the 60 s completion
  wait): `test_reclaim.py` covers a last interval absent before and at the
  instant, every bar but the last, a middle hole with an early last bar, a
  split learned after the instant, the fixture's 14:03 minute ready at the
  instant and one microsecond after it, and a print after the close learned
  later, each at two cutoffs (either side of the instant, or two at or after
  it that must agree). `test_results_persistence.py` holds `interval_missing`
  final in code and in the 0006 CHECK; `test_replay.py` pins the wait in the
  configuration literal (406 bytes) and refuses another wait and a
  `run-record-v2` file; `test_migrations.py` and `test_cli.py` pin 0006.

  The suites also cover an after-close minute ready exactly at the instant,
  which the session guard sees, and a row expiring by the daily cutoff, which
  stage 6 refuses (`test_reclaim.py`); a wait no `timedelta` holds and a
  `run-record-v3` file without the wait, both refused as records
  (`test_replay.py`); and the 0006 refusal pinned to PostgreSQL's row
  validation (`test_results_persistence.py`). Expected values are hand
  instants and `sha256sum` results derived in the 2026-09-15 worklog entries.

- Comparison edges: for every ordering comparison of `src/swing/calculation/`
  and `src/swing/replay/` whose direction the design, the ADR, a docstring or
  an error message fixes in words, one test puts a value exactly on the edge
  and, where cheap, the nearest value on the other side:
  - `test_daily_funnel_boundaries.py`, a hand universe of 200 daily bars per
    instrument under the shipped setup file: raw close 5, median dollar volume
    20,000,000 and 200 history sessions pass; a close equal to SMA50 is not
    above it for breadth; RS20 0 fails and breadth 0.55 passes; an equality in
    `C > SMA50 > SMA200` fails; width 0.12, ATR ratio 0.75, volume ratio 0.8,
    accumulation 0.55 and pivot distance 0.03 pass; the setup's validity is
    `[valid_from, valid_to)`; a membership known or valid from exactly `as_of`
    counts, one ending at `as_of` has ended and its successor starting there
    holds the sector (V1 and V2 of #20); a session closing exactly at `as_of`
    is the cutoff session; since #22 the file also pins the check order inside
    one stage (ADR "Status precedence"): price before dollar volume (U-BOTH,
    kept out of the member list), close before the SMA chain (T-FLAT, the only
    member of sector W), base width before both ratios and a failed prior
    stage before the pivot distance (S3-ALL), and the inherited and
    corporate-action unknowns before the missing next session (S5-PIVOT on a
    session list ending at the cutoff); since #26 pivot distance 0.03 and the
    stage-5 precedence are also pinned on values alone at `setup_verdict` in
    `test_daily_funnel.py`, with the nearest value on the other side (0.03000001
    fails); since #40, under base_reclaim_v1 plus `universe.index_ids` naming
    IDX-NDX, an index binding known, valid from or ending exactly at `as_of`
    and a microsecond the other side, a successor starting there, another
    index, two sources, no source and an empty one, a known failure and the
    type before the membership, a non-member in no sector, no value or
    threshold of its own (the member's hand values and thresholds), no byte
    moved without the key, a closing row learned before, at and after the
    cutoff, one of another source, a key naming two indexes, and a tie refused
    in every input order
  - `test_daily_funnel_robustness.py` and `test_daily_funnel.py`: a split
    known exactly at the cutoff, effective on the cutoff session or on the
    first listed session, a difference equal to the tolerance, and a display
    limit of 0; since #25, on values alone at `evaluate_leaders`, the leader
    count's edge (position `count` leads, `count + 1` does not) and the
    equalities `C = SMA50` and `SMA50 = SMA200`, which fail the trend chain
  - `test_reclaim.py` and `test_sessions.py`: ABOVE at `P − ε` and LOST at
    `P + ε` unchanged, a stage-6 cutoff equal to the snapshot's `as_of`, the
    split window's three edges, the `intervals` block rendered with 5 expected
    and 4 available, a zero interval length, a session closing at its open
    and an interval ending exactly at the cutoff
  - `test_core_contracts.py`, `test_setup_definition.py` and
    `test_daily_features.py`: a zero volume, an action effective on its
    announcement date, a zero dividend amount, a validity window ending at its
    start, a run finishing at its start instant, a window of 1, a setup
    validity ending at its start, and an ATR over two bars
  - `test_session_calendar_v1_contract.py`, `test_revision_selection.py` and
    `test_replay.py`: a one-day coverage, a listed day on either coverage
    bound, a repeated session date, a session opening at the previous close,
    a session closing at its open, a window of length 0, lists of different
    length in `compare_documents`, and a run record finishing at its start
  - `test_results_persistence.py`, without a database: every `IN (...)` CHECK
    vocabulary of the migration files against the code vocabulary it mirrors
    (since #19 the funnel reasons of 0007 with 0005's list as the superseded
    one, since #34 those of 0008 with 0007's superseded too, and since #35
    those of 0009 with 0008's superseded as well, and since #40 those of 0011
    with 0009's superseded too), the finality
    CHECK of 0006 (and the superseded one of 0005) against `stage6_finality`,
    and since #27 the stage-6 triples `reclaim.py` declares against the hand
    finality triples; with a database, the stage-1 row `sector_cut_unknown`
    refused at 0006 and stored after 0007, the stage-2 row
    `trend_close_not_above_ema` refused at 0007 and stored after 0008, the two
    stage-5 market rows refused at 0008 and stored after 0009, the two
    universe rows refused at 0010 and stored after 0011 (each test's second
    apply stops at the migration under test, the 0010 test's since #40), and
    the last file's pin (0011 since #40) in `test_migrations.py` and
    `test_cli.py`, where `test_core_storage.py` pins the `index_membership`
    identity with `known_at` and its compared `valid_to`

  Expected values are hand arithmetic and the quoted words, shown beside each
  test; the edges were found by flipping each comparison in memory (worklog
  2026-09-27, comparison edges). Of the three left unpinned there, the two that
  needed words, a membership's `valid_to` equal to `as_of` and a full tie of
  two revisions' order keys, were fixed by the owner on 2026-09-30 and are
  pinned since #20 (above); the expiry guard of `_freeze` stays unpinned,
  because no public input reaches it.

The daily stages and stage 6 are covered. The database-backed end-to-end
acceptance runs in `test_mvp_acceptance.py` beside `test_cli_demo.py`. The
tests above do not prove the economic value of any rule.

## Priority numeric checks

The six priority checks of the design (formerly section 8.7 of the Turkish
design document, lines 427–432; the acceptance criteria they feed are in
[`docs/design/06-mvp-scope.md`](../../docs/design/06-mvp-scope.md)) map to the
tests the table below names. A check's expected values are written by hand,
and an existing expected value never changes in the same change as the code
it checks.

| Check | Tests |
|---|---|
| Return, ATR and dollar volume against hand-computed OHLCV examples | `test_daily_features.py`, `test_daily_funnel.py`; the independently documented examples: `test_fixture_reference_examples.py` |
| Price-basis consistency on split and dividend examples: split-adjusted, total-return and raw dollar volume stay distinct, and an unresolved split cannot trigger | Daily rules: `test_daily_funnel.py` (total-return R60 of SYN-A7, the resolved SYN-A6 split, unresolved and pending split cases, and since #26 a split pending for the next session that keeps SYN-A1 off the watchlist through `evaluate_daily`) on the demo fixtures; intraday veto: `test_reclaim.py` (a split learned late invalidates the frozen setup, a dividend never gates) |
| Holiday, early close (13:00), DST and open-bar behaviour: 13 / 7 / 0 closed 30-minute intervals derived from the versioned calendar | The calendar, the DST boundaries and the rejected ambiguous and non-existent local times: `test_session_calendar_v1_contract.py`; the counts from the session bounds, the DST rows of the fixture list, the open snapshot and delayed data: `test_sessions.py`, `test_aggregation.py`, `test_reclaim.py`; a holiday on the expiry date and minutes outside the listed session, none of which triggers: `test_reclaim.py` |
| Appending future data never changes a past result | Pinned daily evaluation: `test_daily_funnel.py` (next-session bars and the SYN-B1 correction leave the canonical document byte-identical); end to end: `test_mvp_acceptance.py` (the correction appended after the record); the counter-check that only a later cutoff sees the 5.01 bar: `test_daily_funnel.py`, `test_mvp_acceptance.py` |
| A later correction never changes a replay under the old manifest | Replay contract: `test_replay.py` (the correction stored after the record is not in it); end to end: `test_mvp_acceptance.py` (the correction in the database and the archive; original evidence removed is `non_reproducible`) |
| Identical inputs give identical candidate order, events and canonical result hash | Identical bytes creating no duplicate revision: `test_fixture_ingestion.py`; the canonical comparison and idempotency key: `test_reclaim.py`, `test_replay.py`; end to end: `test_cli_demo.py` (a second demo run keeps the one event), `test_mvp_acceptance.py` (replay and verify after the correction) |

Verification responsibilities live in separate places:

- [`tests/typecheck/`](../typecheck/) verifies the raw/computed type boundary
  (`trust_boundary.py`) and that a `match` over `InputKind` must handle every
  kind (`input_kind.py`), with the strict mypy check inside `make check`.
- [`web/playwright.config.ts`](../../web/playwright.config.ts) defines the real
  FastAPI/proxy and desktop/mobile environment for `make web-test`;
  [`web/tests/health.spec.ts`](../../web/tests/health.spec.ts) runs the health
  view's states on both (#8). A browser pass is never evidence of numeric
  correctness.

These checks do not prove return, indicator, candidate ranking, or replay
correctness. The independent reference values stay in this directory.
