# Independent numeric references

Create small hand-checked inputs and expected results here. Cover price bases,
information cutoffs, sessions, unknown data, the distinction between first
breakout and reclaim, immutable revisions, ranking, and canonical replay
hashes.

Expected values follow the root
[`CLAUDE.md`](../../CLAUDE.md#tests-and-evidence) "Tests and evidence" rule:
never produced by the implementation under test. The regression pins the engine
or the renderer produced (`golden_master.py`, the demo report bytes in
`test_reporting.py`) change only in their own change, after the owner has
reviewed the difference.

One line per file below; each file's docstrings say what it pins and where its
hand values come from, and a worklog date resolves through
[`docs/worklog.md`](../../docs/worklog.md). Tests marked `postgres` need
`POSTGRES_*` for a local PostgreSQL; how they skip, fail, print and use
throwaway databases: [`docs/development.md`](../../docs/development.md),
"[What a passing run does not
prove](../../docs/development.md#what-a-passing-run-does-not-prove)" and
"[Local database](../../docs/development.md#local-database)".

| File | What it pins |
|---|---|
| `test_decimal_v1_contract.py` | The `decimal-v1` context, the eight-digit quantize limit, canonical text, NaN and infinity refused, signed zero; hand values from the `ROUND_HALF_EVEN` rule. |
| `test_utc_v1_contract.py` | `utc-v1`: naive values refused, UTC normalisation, canonical text, an unknown time staying `None`, the `parse_instant_text` grammar with its rejections and round trip, an offset past the `datetime` range as `TimePolicyError`; one test pins CPython's own `fromisoformat`. |
| `test_core_contracts.py` | The input-boundary policy (naive and offset-less refused, equivalent offsets, a DST wall clock, float, bool and NaN refused, unquantized OHLCV), the bar logical key against the revision content hash, the constructors' refusals (more than eight decimals, too wide, a `\|` in an instrument id or feed), the `InputKind` members; hand `sha256sum` hashes, the dataset manifest literal re-derived on 2026-09-13 for the `feed` key. |
| `test_manifest_contract.py` | Session and manifest shapes and the two manifest hashes over hand bytes; a manifest nested too deeply as an `IngestionError`; `bar_files` refused; the seventh kind `index_membership_file` (#40); the manifest schema's loader error as its own. |
| `test_database_settings.py` | The environment-only `POSTGRES_*` settings; a subprocess pytest run with a fake password whose output never holds it. |
| `test_migrations.py` | Discovery, checksums and the runner's history check; the `sha256sum` of every migration file; 0006 and the last file's pin (0011 since #40). |
| `test_core_storage.py` | (`postgres`) The schema's round trips and constraints; the `index_membership` identity with `known_at` and its compared `valid_to`. |
| `test_cli.py` | The `swing` entry point, help without a database, exit codes; `swing ingest` reading the settings first and refusing a faulty manifest before any connection (#29); 0006; `_context` passing the git identity and the lock hash it reads, unchanged (#47 follow-up C1). |
| `test_schema_loader.py` | The one JSON-schema loader (#33): the four shipped schemas load; a missing file, bytes not UTF-8, text not JSON, no Draft 2020-12 schema, an overflowing `pattern` and a file nested too deep are each one `SchemaFileError` naming the file; no module but the loader names `SchemaError`. |
| `test_raw_archive.py` | The content-addressed store and its `sha256sum` values. |
| `test_bar_csv_grammar.py` | The `fixture-csv-v1` grammar, reordered columns, every rejection, the core contracts' reference bar hash; an index-membership row read by header and the file's six rejections (#40). |
| `test_dataset_writer.py` | The dataset writer (#46): bar-row text, derived manifest fields, the write-time check and placement; expected values by hand. |
| `test_alpaca_fetch.py` | The owner-run fetch (#44) through a fake transport under the production opener, on hand-written Alpaca and Cboe responses for synthetic symbols: pages joined, New York midnight to the nyse-v1 session, no bar before its 20:15 ET, eight decimals half-even, the corporate-action rules, the host allowlist, a redirect, a 403 and a missing key writing nothing, no key byte in any output, the printed `next:` line naming `make evening` (#56); (`postgres`) two fetches loaded and `swing demo` with `leader_reclaim_v1`. |
| `test_text_fixture.py` | The shipped note and claim, every out-of-schema or unverifiable payload, the import scan of every ingestion module (only `alpaca.py` imports a network module, #44); the claim schema. |
| `test_demo_fixture_manifest.py` | The demo manifest against its schema and the core contract: file hashes, the session window, row counts, price bases, minute/daily consistency, universe thresholds, the two traps. |
| `test_demo_fixture_generator.py` | Drift: the checked-in `fixtures/demo/` is the generator's output. |
| `test_fixture_reference_examples.py` | Hand closed-form values for the daily funnel and stage 6, by plain `Decimal` arithmetic over the fixture rows, never by the engine. |
| `test_leader_reclaim_fixture.py` | `fixtures/leader_reclaim/` (#42): drift, manifest, file hashes, masked and market ids, and the README's hand table under `setups/leader_reclaim_v1.json` through `record_original_run` on the fixed context (#47), offline; that run's report through the report builder, report-v4 since #54, its market section and labels against `test_cli_demo.py`'s hand values (#48); its gate funnel by the README's table, without the four etf rows since #58, and with the market unknown one second before `MKT-VOL`'s bar is ready, each with no stage-5 row carrying a market reason, as many as the market step failed (#54); report-v5 since #55, each market leg's verdict on the browser tests' three evening sets, in report.json and the page's legs table. |
| `test_fixture_ingestion.py` | (`postgres`) Identical bytes twice, changed bytes as a second revision, archive-to-row links, rejected files, receipt order, symbol and offset round trips, no network or process call, the refused feed change, faults refused before any write, NUL, oversized and backdated files; index-membership files over two loads (#40). |
| `test_daily_features.py` | Six hand bars: true range, ATR and its warm-up, returns, SMA, median, base width, ratios, the accumulation proxy; the EMA's seed, recursion and once-only quantize (#34); ADR% and the largest one-session return (#37). |
| `test_setup_definition.py` | `setups/base_reclaim_v1.json`: its schema, `sha256sum` definition hash, every threshold as a `Decimal`, the refusals; reported thresholds (#23); the count form (#34), market section (#35), `gates` key (#36), `context` section (#37) and `universe.index_ids` (#40); `setups/leader_reclaim_v1.json` (#42) under the hash of its 1111 hand-written canonical bytes, and the sha256 of `base_reclaim_v1.json` itself. |
| `test_daily_funnel.py` | The demo fixture at the documented cutoff: universe, sector RS20 and breadth, the leader ranking, stage 3-5 values, the watchlist and frozen setup, the 20-row display limit, future bars and corrections changing nothing, the 5.01 flip at a later cutoff; the Stage-1 sector cut UNKNOWN (#19), every evaluation's thresholds with the stage-1 list on every sector (#23), migration 0005's missing-name CHECKs (#22); leaders on values alone (#25) and under the count form on a 300-session series beside a 249-session stock (#34); stage 5 on values alone, 0.0045 and `atr_249` (#26); the market gate (#35) and each leg's own verdict beside it, VIX at exactly 17 failing (#55); the run's market gate the snapshot carries on an evening with no universe member, its values stamped IDX and VOL or named missing (#57); the `gates` key with a 201-session window and design 01's order (#36); the context block, the proxy's share 130/172 (#37). |
| `test_daily_funnel_robustness.py` | Data the fixture never exercises: a missing benchmark, a missing historical bar, two splits, non-integer ratios, a second feed, equal windows, malformed sessions, a sector without a proxy (case G of #19), single rounding; an ETF's type reported before its price (#22). |
| `test_daily_funnel_boundaries.py` | Comparison edges (worklog 2026-09-27) on a hand universe of 200 daily bars per instrument: raw close 5, median dollar volume 20,000,000, 200 history sessions, breadth 0.55, width 0.12, ATR ratio 0.75, volume ratio 0.8, accumulation 0.55 and pivot distance 0.03 pass, RS20 0 fails; `[valid_from, valid_to)` and V1, V2 of #20; the check order inside a stage (U-BOTH, T-FLAT, S3-ALL, S5-PIVOT; #22); the index-binding edges (#40). |
| `test_gate_funnel.py` | The gate funnel (#54) on six hand instruments under `leader_reclaim_v1.json`, failing and unknown at the universe and the leader stage, two leaders: the market at FAIL (Evren 6/4/1/1, Lider 4/2/1/1, the market 2/0/2/0, Kurulum 0/0/0/0) and at PASS with one stage-5 PASS and one `bars_missing` (the market 2/2/0/0, Kurulum 2/1/0/1); context stages that would stop every member if they gated. The fixture's ten by hand (#58): the four etf rows, failing the universe on their type, reach no step (Evren 6/5/1/0, Lider 5/2/3/0). |
| `test_sessions.py` | 13 / 7 / 0 closed 30-minute intervals from the session windows, a holiday's absent window (#28), the DST rows with the local 09:30 open, a span that is not a whole number of intervals; the gaps `starts_between_sessions` flags. |
| `test_aggregation.py` | The thirteen and seven 30-minute bars against the generator's script, the session bar against the daily rows, readiness at the cutoff, a dropped minute, the open snapshot, another feed, a `suspect` revision, the triggering bar's lineage, no bar for an interval not ended by the cutoff. |
| `test_reclaim.py` | The stage-6 walk with one event, its document and `sha256sum` key, SYN-A2's first breakout and expiry, delayed and absent data, the band edges, late splits, no session at the expiry, minutes outside the session; Stage-6 completeness (#13, hand instants of 2026-09-15), the 14:03 minute ready at the instant; the reference levels (#38), the minute VWAP against the bars' 50.28. |
| `test_revision_selection.py` | `series.select_bars` on the SYN-A2 2026-08-28T19:59:00Z pair: no id, insertion or position as recency, both list orders, four cutoffs, stage 6 pending then expired; the full tie refused (R1, R5, R7 of #20) and copies or later revisions not (R2–R4, R6). |
| `test_replay.py` | Replay: the hand configuration document (406 bytes), the baseline hash, tampering, missing and damaged evidence, incompatible versions, `run-record-v1` and `run-record-v2` refused, a non-UTF-8 record, code identity beside the result; `attach_result` (#30, refusal texts measured in `2026-10-10-issue-30-attach-result.md`), `start_run_record` (#31), `run_replay` on the fixed context (#32, `"f" * 64`), the market ids (#39, design 07's EMA50 lag), the index membership (#40), `record_original_run` on the fixed context, clean and dirty (#47); the golden-master rule of 2026-09-30. |
| `test_run_defaults.py` | The manifest's fixture block as typed run defaults and their refusals; the source-note facts (#29); the market block (#39) and `swing demo` recording both ids beside the 406-byte configuration hash. |
| `test_provenance.py` | The code revision and dirty flag from git in a throwaway repository, a raw file name, the lock hash against the FIPS sha256 vectors, the run-id pattern. |
| `test_results_persistence.py` | (`postgres`, seven tests without a database) The eleven finality triples in code and CHECK (0005, 0006), the 0002 constructors, every reason vocabulary against its migration, the run stored whole and re-hashing, one event per key; the stage-1 and later rows refused before and stored after their migration (#19 to #40); the `gates`, context and reference-level runs (#36 to #38). |
| `test_reporting.py` | Hand snapshots: byte-identical renders, escaping, a claim never in a computed cell, the four headlines, provenance on every row, the replay label, display and claim-time gates, reason templates, import scans, and the modules of both import guards (this file's and `test_replay.py`'s) loaded in a fresh interpreter (#47); `report-v3` (#41), report-v4 since #54, and its `funnel` in the JSON alone, null without one (#54); report-v5 since #55, each market leg's verdict copied from the snapshot, never compared; the market section built from the gate the snapshot carries, never a stage-5 row, with no stage-5 row and with every row hiding the reason, and no leg without a gate (#57); the demo's v1 `report.json` and `report.html` pinned by sha256 under the pin rule above. |
| `test_artifacts.py` | One set of one kind per directory, the atomic swap and its failures, the verify reader's guards, the `replay-v1` rule, text that is not valid Unicode, the difference listing; the output version an equal pair names (#39); the typed writers' complete sets, their result and `replay-v1` checks, the other kind refused, and the members a complete set requires (#49). |
| `test_preview.py` | The loopback preview serves complete sets only, never a symlink or a FIFO, a result only when the checked record names it, 404 elsewhere, a port in use as one stderr line. |
| `test_evenings_api.py` | The evening routes and their reader (#52) on the four sets `scripts/make_evening_test_sets.py` writes from `fixtures/leader_reclaim` with no database: real subdirectories only, names descending (a staging directory, a file and a symlink left out), a refused set with `read_side`'s reason cut to the set's name, each listing entry's report head by hand, report.json served byte for byte, 404 and 409, a report without its head refused alone, a null stage-6 session listed, the absent and the default root, no write route (through included routers), the direct imports and a fresh interpreter loading no database module; every code a report holds has a Turkish label in `web/src/labels.ts`, the funnel's steps included (#54) and a sentence per leg status for the index and the VIX leg (#55), none with a digit; the listing's cache (#56), a second listing reading no unchanged set, a report rewritten after a listing listed with its new head, and a set moved aside and back during a listing's read (a failed swap's restore) listed as it is on the next listing; `make evening` and `make evenings` read through `make -n` at the repository root (the newest fetch, `EVENING` naming the set, every fetch oldest first, no fetch exit 2) and a real `make evenings` going on past failing demos to make's exit 2. |
| `test_cli_demo.py` | (`postgres`) Demo, replay and verify end to end against the baseline hash, refusals before database work, untrusted text escaped, no traceback; review additions of 2026-09-14; the fixed run context (#32, 2026-10-11 entry), the gated run (#39), the universe key (#40), `report-v3` by hand (#41), the shipped `leader_reclaim_v1.json` with `report-v3`'s 14 keys (#42), report-v4's 15 with `funnel` since #54, report-v5's legs each with their status since #55. |
| `test_mvp_acceptance.py` | (`postgres`) The SYN-B1 correction after the record replaying equal, the removed original `non_reproducible`, every candidate, instrument, sector and stage-6 row traced to its bar files, a later cutoff seeing the 5.01 bar. |
| `test_session_calendar_v1_contract.py` | `calendars/nyse-v1.json` and tzdata `2026c` from the package under a decoy `TZPATH`; the non-existent 2026-03-08 02:30 and ambiguous 2025-11-02 01:30; hand UTC bounds with 13 / 7 / 0 intervals; `sessions.csv` row for row; every rule's refusal; the definition hash; both versions in the manifest hash. |
| `conftest.py` | Shared fixtures: the `postgres` skip naming the variables (`SWING_REQUIRE_DATABASE=1` fails it), throwaway databases, the hand `RunContext` `fixed_run_context`. |
| `golden_master.py` | `BASELINE_RESULT_HASH` and `LEADER_RECLAIM_RESULT_HASH`, the engine-produced result hashes under the pin rule above, reviewed through `compare_documents`. |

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
  [`web/tests/evenings.spec.ts`](../../web/tests/evenings.spec.ts) runs the
  evening views on the synthetic sets (#52) on both. A browser pass is never
  evidence of numeric correctness.

These checks do not prove return, indicator, candidate ranking, or replay
correctness. The independent reference values stay in this directory.
