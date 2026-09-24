# Independent numeric references

Create small hand-checked inputs and expected results while the MVP is being
implemented. Cover price bases, information cutoffs, sessions, unknown data,
the distinction between first breakout and reclaim, immutable revisions,
ranking, and canonical replay hashes.

Do not generate expected results with the same implementation under test. This
rule also applies to the existing files: the expected values are derived by
hand from the half-even rounding rule, UTC offset arithmetic, and ISO 8601 text
rules; only a single test pins `datetime.fromisoformat` behaviour for CPython
itself.

This directory pins the contract policies and the #1 contracts:

- `test_decimal_v1_contract.py` verifies the `decimal-v1` context, the
  eight-digit quantize limit, canonical text, `NaN`/infinity rejection, and
  signed zero.
- `test_utc_v1_contract.py` verifies `utc-v1` naive rejection, UTC
  normalisation, canonical time text, unknown time staying `None`, the
  fraction/offset/grammar rejections and canonical text round-trip for
  `parse_instant_text`, and that an offset exceeding the `datetime` range is a
  `TimePolicyError`.
- `test_core_contracts.py` and `test_manifest_contract.py` verify the #1
  contracts in `src/swing/calculation/contracts.py`: policy binding at the
  input boundary (naive and offset-less rejection, equivalent offsets, a DST
  wall clock, float/bool/NaN rejection, unquantized OHLCV), the bar logical
  key versus the revision content hash, session and manifest shapes, and the
  two manifest hashes. Expected hashes are `sha256sum` over hand-written
  canonical bytes, recorded in the 2026-09-10 worklog entry; the dataset
  manifest literal was re-derived on 2026-09-13 for #11 (the `feed` key) and
  again for #12 (the input kind became the vocabulary value `bar_file`), and
  since #12 `make_bar_revision` refuses more than eight decimals or a value
  too wide to render, since #15 `make_corporate_action_revision` refuses the
  same for a dividend amount, and a `|` in an instrument id or feed is refused
  as the logical-key separator by every constructor that names one; since #5 a
  manifest nested too deeply to decode is an `IngestionError` naming the file;
  since #14 a manifest input and an ingestion attempt carry the `InputKind`
  member, and `bar_files` is refused by both constructors.
- `test_database_settings.py`, `test_migrations.py`, `test_core_storage.py`
  and `test_cli.py` verify the environment-only settings, the migration
  runner, the schema's round trips and constraints, and the `swing` entry
  point. Tests marked `postgres` need `POSTGRES_*` for a local PostgreSQL and
  create one throwaway database per test; without the variables they are
  reported as skipped with a reason, and `SWING_REQUIRE_DATABASE=1` turns that
  skip into a failure. A skip is never evidence of a working database. Every
  run uses `--tb=short` (`addopts`), because a failed connection's long
  traceback printed the connection parameters; a subprocess test proves a fake
  password is absent from the output.
- Issue #2: `test_raw_archive.py` (content-addressed store, `sha256sum`
  values), `test_bar_csv_grammar.py` (the `fixture-csv-v1` grammar, reordered
  columns, every rejection, the #1 bar hash), `test_text_fixture.py` (the
  shipped note and claim, every out-of-schema or unverifiable payload, the
  import scan of the ingestion path), `test_demo_fixture_manifest.py` (the
  manifest against its schema and the #1 contract, file hashes, the session
  window, row counts, price bases, minute/daily consistency, universe
  thresholds and the two traps), `test_fixture_reference_examples.py` (the
  hand-derived closed-form values for #3 and #4, checked by plain `Decimal`
  arithmetic over the fixture rows, never by the engine),
  `test_demo_fixture_generator.py` (the drift check that the checked-in tree
  equals the generator's output) and the `postgres` suite
  `test_fixture_ingestion.py` (identical bytes twice, changed bytes as a second
  revision, archive-to-row links, a rejected file, the open-bar snapshot loaded
  in receipt order, symbol and offset round trips, no network or process call
  during ingestion, and since issue #11 the refused feed change and re-hashed
  identity, metadata and rights faults refused before any write, NUL, oversized
  and backdated files as single rejected attempts, a role-named schema and a
  backwards clock step).

- Issue #3: `test_daily_features.py` (six hand-written bars: true range, ATR
  and its warm-up, returns, SMA, even/odd median, base width, ratios, the
  accumulation proxy with a flat day and a zero denominator),
  `test_setup_definition.py` (`setups/base_reclaim_v1.json` against its schema,
  the `sha256sum` definition hash, every threshold as a Decimal, rejections of
  a float, a malformed decimal, a zero window, an unknown key, a wrong hash,
  since #5 a file nested too deeply to decode and, since #15, a threshold with
  more than eight decimals or too wide to render, the latter also through the
  loader, with the shipped decimal texts checked by hand)
  and `test_daily_funnel.py` (the fixture dataset at the documented cutoff:
  universe statuses and values, sector RS20 and breadth, the leader ranking on
  the total-return basis with its tie, stage 3-5 values, the watchlist order
  and the frozen pivot/boundary/epsilon/expiry, the canonical document's
  independence from run id and clock, the future-bar and later-correction
  invariance, the leaked cutoff that flips SYN-B1, the cutoff before readiness
  as a valid empty result, and hand-built cases for the sector cap, the
  20-row display limit and split resolution). Expected values are hand
  arithmetic recorded in the 2026-09-11 worklog.
  `test_daily_funnel_robustness.py` adds the #10 review follow-up: the funnel
  under data the fixture never exercises (a missing benchmark, one missing
  historical bar, two splits, non-integer split ratios, a second feed, equal
  windows, malformed session rows, a sector without a proxy) and the
  single-rounding rule for derived values.

- Issue #4: `test_sessions.py` (13 / 7 / 0 closed 30-minute intervals from the
  fixture's session bounds and from hand-built `MarketSession` values, the
  four DST-boundary rows with the local 09:30 open recovered by hand from the
  listed offset, a five-interval session and a span that is not a whole
  number of intervals), `test_aggregation.py` (the thirteen and seven
  30-minute bars of both minute stocks against the generator's script table,
  the session bar against the shipped daily rows, readiness at the cutoff, a
  dropped minute, the open snapshot, another feed, a `suspect` revision, the
  shell-hashed lineage of the triggering bar, the generalised selection
  against the shipped row counts and, since #12, no bar for an interval that
  has not ended at the cutoff),
  `test_reclaim.py` (the documented above / neutral / lost / neutral /
  reclaimed sequence with one event, its full document and `sha256sum`
  idempotency key, SYN-A2's first breakout only and expiry, delayed and absent
  data, the last interval pending after the close, execution ids changing
  nothing, no corporate-action source, late-known splits, no session at the
  expiry, and hand-built cases for the first breakout, the boundary, a gap,
  the band edges and the terminal reclaim; since #12 the validated session
  list, a delayed minute pending until the session is complete and a gap
  after it across two cutoffs, minutes usable before their own end, a hole
  pending while the last interval is unavailable and every hole a gap once the
  session is complete (since #13 its close plus the completion wait, not its
  last bar), the `EventKind` vocabulary with a key the document refuses
  when the fields do not reproduce it, availability reported on rows a
  split or a missing source stopped, and the `raw` basis refused by the engine)
  and `test_replay.py` (a temporary
  raw archive of the retained inputs, the hand-hashed configuration document,
  the record round trip and its tampering rejections, replay under another
  run id reproducing the hash, a later correction changing nothing, missing
  and damaged evidence, an incompatible setup or contract version, a diverged
  and an unverified record, code identity reported beside the result, a
  contract violation as an explicit failure, the comparator's paths, and the
  import scan of the new modules; since #12 two objects under one ref both
  parsed under their own hash, a run identity naming another dataset as
  `incompatible`, a dirty record matching no revision, an unparsable retained
  object, an unknown input kind refused on load, the daily-only and `raw`
  basis record rules, a deeply nested and a non-UTF-8 record file, a dirty
  current checkout matching nothing; since #5 the resolved inputs handed back
  for the report, a run id holding the setup-instance separator and a record
  holding a text that is not valid Unicode). Expected values are the fixture's
  definition, shell `sha256sum` results and hand instants recorded in the
  2026-09-13 worklog.

- The #11 review of #1/#2: `test_revision_selection.py` (the SYN-A2
  2026-08-28T19:59:00Z pair, whose open snapshot carries the higher
  `bar_revision_id` than the closed bar). It pins that `series.select_bars`
  never reads an id, an insertion or a list position as recency: both list
  orders, four cutoffs around the two readiness instants, the derived last
  half hour with its closing revision hash, and stage 6 pending and then
  expired. Expected values are the fixture's CSV texts, the generator's last
  half hour and shell `sha256sum` results recorded in the 2026-09-13 worklog.

- Issue #5: `test_run_defaults.py` (the typed run defaults of the manifest's
  fixture block and their refusals), `test_provenance.py` (the code revision and
  dirty flag from git in a throwaway repository with an isolated environment, a
  file name git prints raw and not as UTF-8, the lock hash against the FIPS
  sha256 vectors, the run-id pattern), `test_results_persistence.py`
  (`postgres`: the eleven stage-6 finality triples in code and in the 0005
  CHECK, the reason vocabularies, the status rules of both evaluation tables,
  the fixture run stored whole and re-hashing to the baseline hash measured
  before #5, one event per key with both triggers reported, a failure leaving
  no row, the approval rule, and a result of another run, setup, daily cutoff
  or stage-6 cutoff refused before any write), `test_reporting.py` (hand-built
  snapshots: byte-identical renders, escaping, a claim that never reaches a
  computed cell, the four outcome headlines and the undecided instruments
  behind them, the instruments beyond the row limit, provenance on every
  candidate, instrument, sector and stage-6 row with `computed_by` naming the
  replay beside the recorded ids, event lineage, the replay label, a setup
  file that is not the recorded one, the display and claim-time gates, reason
  templates, import scans), `test_artifacts.py` (one set of one kind per
  directory, the atomic swap and its failure paths, no parent left by a
  discarded output, the verify reader's guards, the `replay-v1` status and
  result rule, a text that is not valid Unicode, and its difference listing),
  `test_preview.py` (the loopback server serves complete sets only, never a
  symlink or a FIFO, a result only when the checked record names it, 404
  elsewhere, a port in use as one line on stderr) and `test_cli_demo.py`
  (`postgres`: demo, replay and verify end to end against the baseline hash,
  the replay reading the `setup.json` the run froze and refusing a record
  without one, refusals before any database work, missing evidence, a
  mid-session stage-6 cutoff, untrusted text printed escaped, no traceback, the
  runtime-import allowlist). Expected values are hand literals,
  `hashlib`/`sha256sum` values and the baseline hash recorded in the 2026-09-13
  worklog; the 2026-09-14 review additions are derived in that day's entry.

- Issue #6: `test_mvp_acceptance.py`, a `postgres` suite, covers:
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

  Also added:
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

- Issue #7: `test_session_calendar_v1_contract.py` covers:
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

  `test_replay.py` adds the sessions re-derived from the recorded calendar, a
  missing calendar and unavailable versions as `non_reproducible`, and the
  `run-record-v1` refusal; its configuration literal is a new hand document.
  `test_cli_demo.py` checks the versions and the calendar hash in `run.json`
  and a calendar file that does not load. Expected values are derived in the
  2026-09-15 worklog entry.

  The review follow-up (2026-09-15) adds a refusal case for every calendar rule
  (repeats, early-close order, a date after the coverage, early and regular
  closes at the open, sources, top-level keys, date text; the reversed coverage
  now reaches its own check), the inclusive coverage end, a reversed range and
  a range ending on `date.max`, a decoy on `America/Chicago` that no earlier
  lookup can have cached, a repeated key refused by the loader, and a tzdata
  without a release. `test_replay.py` adds a retained object that is no
  calendar, a calendar shorter than the dataset, both versions unavailable, a
  repeated key and a byte-order mark, and the tzdata cases. `test_cli_demo.py`
  reads both versions back from the stored `calculation_run` row;
  `test_reporting.py` pins `report-v2`; `test_artifacts.py` and
  `test_preview.py` name the refused `run.json`. Each was red before its fix,
  or, for a test that only closes a gap, fails under the mutant it was written
  for.

- Issue #13, the completeness instant (the session's close plus the 60 s
  completion wait): `test_reclaim.py` covers a last interval absent before and
  at the instant, every bar but the last, a middle hole with an early last bar,
  a split learned after the instant, the fixture's 14:03 minute ready at the
  instant and one microsecond after it, and a print after the close learned
  later, each at two cutoffs (either side of the instant, or two at or after it
  that must agree). `test_results_persistence.py` holds `interval_missing`
  final in code and in the 0006 CHECK; `test_replay.py` pins the wait in the
  configuration literal (406 bytes) and refuses another wait and a
  `run-record-v2` file; `test_migrations.py` and `test_cli.py` pin 0006.
  Expected values are hand instants and `sha256sum` results derived in the
  2026-09-15 worklog entry.

  The review follow-up (2026-09-15) adds an after-close minute ready exactly at
  the instant, which the session guard sees, and a row expiring by the daily
  cutoff, which stage 6 refuses (`test_reclaim.py`); a wait no `timedelta`
  holds and a `run-record-v3` file without the wait, both refused as records
  (`test_replay.py`); and the 0006 refusal pinned to PostgreSQL's row
  validation (`test_results_persistence.py`). Each was red before its fix, or,
  for a test that only closes a gap, fails under the mutant it was written for.

The daily stages and stage 6 are covered. The database-backed end-to-end
acceptance runs in `test_mvp_acceptance.py` beside `test_cli_demo.py`. The
tests above do not prove the economic value of any rule.

## Priority numeric checks

The six priority checks of the design (formerly section 8.7 of the Turkish
design document, lines 427–432; the acceptance criteria they feed are in
[`docs/design/06-mvp-scope.md`](../../docs/design/06-mvp-scope.md)) are the
first business-behaviour tests this directory must gain. The table names the
tests that exist; the halves still missing belong to the open issues it names.
The owning issue writes the expected values by hand and never
changes an existing expected value in the same change as the code it checks.

| Check | Owning issue |
|---|---|
| Return, ATR and dollar volume against hand-computed OHLCV examples | [#3](https://github.com/onurqnel/swing-trade/issues/3) (`test_daily_features.py`, `test_daily_funnel.py`, since 2026-09-11); the independently documented examples come from [#2](https://github.com/onurqnel/swing-trade/issues/2) (`test_fixture_reference_examples.py`, since 2026-09-10) |
| Price-basis consistency on split and dividend examples: split-adjusted, total-return and raw dollar volume stay distinct, and an unresolved split cannot trigger | #3 for the daily rules (`test_daily_funnel.py`: total-return R60 of SYN-A7, the resolved SYN-A6 split, unresolved and pending split cases), with fixtures from #2; [#4](https://github.com/onurqnel/swing-trade/issues/4) for the intraday veto (`test_reclaim.py`, since 2026-09-13: a split learned late invalidates the frozen setup, a dividend never gates) |
| Holiday, early close (13:00), DST and open-bar behaviour: 13 / 7 / 0 closed 30-minute intervals derived from the versioned calendar | [#7](https://github.com/onurqnel/swing-trade/issues/7) for the calendar, the DST boundaries and the rejected ambiguous and non-existent local times (`test_session_calendar_v1_contract.py`, since 2026-09-15); #4 for the counts from the session bounds, the DST rows of the fixture list, the open snapshot and delayed data (`test_sessions.py`, `test_aggregation.py`, `test_reclaim.py`, since 2026-09-13); [#6](https://github.com/onurqnel/swing-trade/issues/6) for a holiday on the expiry date and minutes outside the listed session, none of which triggers (`test_reclaim.py`, since 2026-09-14) |
| Appending future data never changes a past result | #3 for the pinned daily evaluation (`test_daily_funnel.py`, next-session bars and the SYN-B1 correction leave the canonical document byte-identical); #6 end to end (`test_mvp_acceptance.py`: the correction appended after the record) and the counter-check that only a later cutoff sees the 5.01 bar (`test_daily_funnel.py`, `test_mvp_acceptance.py`) |
| A later correction never changes a replay under the old manifest | #4 for the replay contract (`test_replay.py`, since 2026-09-13: the correction stored after the record is not in it); #6 end to end (`test_mvp_acceptance.py`: the correction in the database and the archive; original evidence removed is `non_reproducible`) |
| Identical inputs give identical candidate order, events and canonical result hash | #2 for identical bytes creating no duplicate revision (`test_fixture_ingestion.py`, since 2026-09-10); #4 for the canonical comparison and idempotency key (`test_reclaim.py`, `test_replay.py`, since 2026-09-13); #5 and #6 end to end (`test_cli_demo.py`: a second demo run keeps the one event; `test_mvp_acceptance.py`: replay and verify after the correction) |

Verification responsibilities live in separate places:

- [`tests/typecheck/`](../typecheck/) verifies the raw/computed type boundary
  (`trust_boundary.py`) and, since #14, that a `match` over `InputKind` must
  handle every kind (`input_kind.py`), with the strict mypy check inside
  `make check`.
- [`web/playwright.config.ts`](../../web/playwright.config.ts) defines the real
  FastAPI/proxy and desktop/mobile environment for `make web-test`;
  [`web/tests/health.spec.ts`](../../web/tests/health.spec.ts) runs the health
  view's states on both (#8). A browser pass is never evidence of numeric
  correctness.

These checks do not prove return, indicator, candidate ranking, or replay
correctness. When the numeric implementation arrives, the independent reference
values are still kept in this directory.
