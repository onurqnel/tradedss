# Data model

*Formerly section 2 of the Turkish design document (git history
`7f767f1:swingtrade-system-design.md`); translated and condensed 2026-09-09.
Target design, not implementation status — see
[current decisions](../current-decisions.md) and the
[worklog](../worklog.md).*

Read this for: the schema and its tables (instruments, sectors, universe,
sessions and `market_session` versions, raw objects, bar revisions, setups,
manifests, results and events), revision and run provenance, the bar key, the
two hash families and idempotency, the three kinds of time (receipt and
readiness), run modes, point-in-time and price-basis rules, and manifest
fields.

## Decision

**Do not update a record to its "latest value"; store every observed revision
and the runs that used it.** Relations, the current queries, revisions and run
provenance live in one PostgreSQL database; raw bytes live in the
content-addressed raw archive on disk and are referenced by URI plus content
hash. The whole historical minute archive is never loaded into PostgreSQL
(design §5, line 233 of the Turkish original, carried in
[05-technology-and-risks.md](05-technology-and-risks.md)). The archive is the
local filesystem under `SWING_RAW_DIR`; object storage remains the target at
real data volume and is deferred (ADR
[tool choices](../current-decisions.md#tool-choices-left-open-by-the-design),
"Local raw files").

The schema is the numbered files under `migrations/`;
[migrations/README.md](../../migrations/README.md) lists what each file adds
and the rule for adding a table. A table below that no migration creates is a
target table.

## Tables and record groups

| Table / record group | Key fields and keys | Purpose | Notes |
|---|---|---|---|
| `instrument` | Stable `instrument_id`, type, currency, issuer identity | Never use the symbol as identity. | `ComputedNumericResult.instrument_id` refers to this row. |
| `identifier_history`, `sector_membership`, `index_membership` | Instrument FK, symbol/exchange/sector/index, `valid_from/to`, `known_at`, source, mapping version (none for an index) | Symbol changes, recycled symbols, historical sector and index membership. | `instrument` + `identifier_history` are the dated instrument dictionary that symbol resolution binds to ([04-source-ingestion.md](04-source-ingestion.md)); the daily funnel reads dated sector membership, each valid on `[valid_from, valid_to)`: at `valid_to` a membership has ended and a successor starting there holds alone (ADR 2026-09-30, #20). Under `universe.index_ids` the universe reads dated index membership, the row learned last per binding (ADR 2026-10-14, #40). |
| `universe_snapshot` | Snapshot ID, session, members, universe rule version, coverage manifest | Freeze which stocks were evaluable on that date. | No table: deferred ([ADR Deferred](../current-decisions.md#deferred)). A run's universe evaluations are its `universe`-stage `funnel_evaluation` rows and the stored canonical document. Initial-universe thresholds in [03-funnel-and-reclaim.md](03-funnel-and-reclaim.md). |
| `market_session` | Exchange, local session `date`, UTC open/close, `calendar_version`, `tzdata_version` | Holidays, early closes, DST. | The version values are the versioned calendar's `calendar_version` and the IANA release of the locked `tzdata` package. The 13 / 7 / 0 closed 30-minute intervals come from the session contract, not a hard-coded loop. |
| `raw_object`, `ingestion_attempt` | Object URI, content hash, provider, secret-scrubbed request metadata, `received_at`, `ready_at`, licence/retention policy, error | Data provenance and reprocessing. | The hash is over the unmodified bytes, stored once under that hash in the local archive (`SWING_RAW_DIR`); fixtures record explicitly simulated receipt/readiness times. |
| `bar_revision` | `instrument_id`, feed, timeframe, interval start/end, `price_basis`, OHLCV, `received_at`, `ready_at`, closed/open marker, revision content hash, raw-record FK, quality status | A corrected bar must not erase the earlier observation. | Only closed, ready bars are evaluated; an open bar cannot trigger. The bar-CSV loader (`swing.ingestion.market_data`) stores `ok` on every row. `swing.calculation.series.select_bars` evaluates only `ok` revisions, so it drops a non-`ok` revision before it chooses the one with the latest `ready_at` (ties by `received_at`, then content hash); two revisions tied on all three that differ in `interval_end` are refused as a contract violation, as the database refuses them on a re-delivery (ADR 2026-09-30, #20). A changed `quality_status` for the same observation is a `StoredRecordConflict` ([current decisions](../current-decisions.md#storage-settings-and-migrations)). What sets `suspect` or `rejected`, and where those checks run: **Decision needed**. |
| `corporate_action_revision` | Split/dividend type, announcement/effective dates, ratio/amount, `known_at`, revision, source | Adjust using only the corporate actions known at that moment. | No table: deferred ([ADR Deferred](../current-decisions.md#deferred)). The run reads `CorporateActionRevision` records from the corporate-actions file that its configuration pins by hash in the raw archive; the two such files are the demo fixture's and `fixtures/leader_reclaim/corporate_actions.csv`. An unresolved split cannot trigger ([03](03-funnel-and-reclaim.md) stages 5 and 6). |
| `source`, `content_revision` | Platform user/channel ID, content ID, publication/edit/receipt time, language, rights record, retention end, raw-record FK | Separate source defaults from message-level facts. | `source_revision_id` in [schemas/extraction.schema.json](../../schemas/extraction.schema.json) points here. |
| `extraction_run`, `claim` | Run level: model identity, prompt/schema version, input/output hash, `extractor_type`, cost. Claim level: education or signal, horizon, related funnel stage(s), symbol candidates, evidence ranges (`evidence_start`/`evidence_end`), review status | Keep LLM output as auditable proposal data. | Target record. The shipped envelope is the seven-field claim payload in `schemas/extraction.schema.json`; `extractor_type=fixture` is run-level. Reproduction uses the stored verified extraction, never a new model call: model and prompt version alone do not reproduce an output. `entity_resolution` results and per-run cost are deferred until real extraction runs exist. The post-MVP watchlist grade is a claim on an extraction run keyed by `watchlist_row` (ADR 2026-09-09); its scale and fields are a **Decision needed**. |
| `setup_version`, `setup_instance` | Definition hash, feature versions, approver, effective time; per instance the pivot, invalidation boundary, creation and expiry time | Separate the rule definition from the setup on a specific stock. | `setups/base_reclaim_v1.json`; frozen pivot and epsilon; invalidation, `EXPIRED`. |
| `dataset_manifest`, `dataset_manifest_input`, `calculation_run`, `calculation_result` | Exact input revisions/hashes, coverage, `as_of`, run mode, Git commit with a dirty-working-tree marker, dependency lock, configuration hash, `numeric_policy_version`, `time_policy_version`, `calendar_version`, `tzdata_version`, start/end, canonical result hash | Reproducible calculation. | Original replay resolves it and compares the canonical result hash. `calculation_result` stores the run's canonical result document (hashed as `canonical_result_hash`) and its run record. The run's own clock time and UUID never enter the hash (ADR utc-v1). |
| `feature_value`, `funnel_evaluation` | Run/instrument/stage, `feature_name`, value, `unit`, threshold, `PASS`/`FAIL`/`UNKNOWN`, reason code, `as_of`, `calculation_run_id`, `dataset_manifest_id`, `setup_version` | Explain elimination and missing data as fully as success. | `feature_value` is defined, but nothing writes it: values and thresholds live in the run's canonical document (`calculation_result`), and `funnel_evaluation` holds status, reason and missing names per instrument and stage ([migrations/README.md](../../migrations/README.md)). The per-feature fields come from `ComputedNumericResult` in `src/swing/calculation/types.py`; values follow decimal-v1. `UNKNOWN` is never zero. |
| `watchlist_row`, `signal_event`, `reclaim_evaluation` | Candidate/run/setup FKs, rank, state, evidence references, triggering bar revision, event time, idempotency key | Reach full provenance from every row. | A stable idempotency key, so reprocessing cannot duplicate an event; the reports render row-to-source links from these fields. `reclaim_evaluation` holds stage 6 per watchlist row (state, status, reason, missing names, interval counts, `is_final`). |
| `job`, `outbox`, `audit_event`, `deletion_tombstone` | Job key, attempt/lock lease, delivery state, deduplication key; actor, action, deletion reason and scope | Idempotent jobs, notifications (deferred), auditable deletion. | Post-MVP operational tables. Notifications, queue workers and the job table's leased locks are on the ADR Deferred list; replay never emits a live notification (`src/swing/replay/CLAUDE.md`). |

## Bar identity and content hashes

- The logical key of a bar is `(instrument_id, feed, timeframe, interval_start,
  price_basis)`; the revision carries its own identity. Re-receiving the same
  content hash creates no new bar or revision; different content is added as a
  new revision and the earlier observation stays reachable (identical bytes
  create no duplicate, changed bytes create a new revision).
- Two hash families, never mixed. `feature_value`, threshold and setup values
  and the canonical result hash follow
  [decimal-v1](../current-decisions.md#contracts-decimal-v1-and-utc-v1).
  The `raw_object` and `bar_revision` content hashes are taken over the
  unmodified bytes and are never quantized; the raw archive's text and hash
  never change. Quantizing OHLCV before hashing would break the byte-level
  idempotency above.

## Three kinds of time

- `event_time` / `published_at`: when the event or publication happened.
- `provider_available_at`: the provider-reported availability time; `None`
  when unknown.
- `received_at` / `ready_at`: when the system actually received the data and
  made it usable (a post published at 09:45 and received at 10:31 cannot
  explain a real 10:00 decision).

Every instant is a tz-aware UTC value under
[utc-v1](../current-decisions.md#contracts-decimal-v1-and-utc-v1),
parsed from text only through `parse_instant_text`; the local session date is
a separate `date` field. An extraction that requires human approval is
unusable before that approval (`claim.review_status`).

## Run modes

`calculation_run.run_mode` is a target-state enumeration; mode 1 is the only
value the code writes (`start_run_record`, called by `record_original_run`) and
original replay refuses any other mode (`src/swing/replay/`).
`src/swing/replay/CLAUDE.md` restates the three.

1. **Replay of the original run:** the same data revisions, rules and stored
   LLM extractions.
2. **Historical experiment with a new rule:** a new setup version applied to
   past information cutoffs; a legitimate counterfactual. No runner exists.
3. **Research on history acquired later:** data downloaded today; never
   presented as a real-time replay when the original publication/revision
   history is missing. No runner exists; how older data is labelled is the
   historical-evidence open decision in [06](06-mvp-scope.md#open-decisions).

## Point-in-time rules

- Writing today's download time into the past does not produce point-in-time
  data. Fixtures record explicitly simulated receipt/readiness times, never
  backdated ones.
- A provider's historical symbol query alone does not prove how every field
  was known in the past.

## Price bases

- Technical prices are **split-adjusted** to the evaluation day's share unit
  and never dividend-back-adjusted.
- Relative returns use total-return series on the same basis.
- Dollar volume is raw price × raw volume; never adjusted price × raw volume.
- Split adjustment alone is not total return: split-adjusted bars are never
  labelled `total_return`, except (2026-10-16, #44) Alpaca's `split,dividend`
  series, pending the owner's check of a dividend factor.

## Provider notes (Alpaca and Cboe)

The owner's fetch (#44) reads Alpaca's SIP daily bars (`raw`, `split`,
`split,dividend`), splits and dividends, and Cboe's `VIX_History.csv`. A bar's
New York midnight `t` maps to its nyse-v1 session's UTC bounds, fetched once
final (20:15 ET); a row is received and ready when its response was read, under
the feed `owner-evening-v1`. Prices keep the provider's decimals, beyond eight
rounded half-even; VIX rows carry three equal bases and volume 0. An action is
known at receipt, announced by the earlier of its ex-date and the fetch date, in
USD when unnamed; a split's two rates become their exact ratio. Missing data
stays absent.

## Clarifications added in the English edition

- Bar logical key starts with `instrument_id` (Turkish: `instrument`), matching
  #1's acceptance criterion and `src/swing/calculation/types.py`.
- `ready_at` and a closed/open marker on `bar_revision`, and `ready_at` on
  `raw_object`/`ingestion_attempt`, from #2 and #4 acceptance criteria.
- `feature_value` gains `feature_name`, `unit`, `as_of`, `calculation_run_id`,
  `dataset_manifest_id`, `setup_version` from `ComputedNumericResult`.
- `extraction_run`/`claim` split into run-level and claim-level fields;
  `extractor_type` and the seven-field shipped envelope are from #2.
- `entity_resolution` and per-run cost marked deferred until real extraction
  runs exist; the Turkish lists them as plain fields.
- Manifest fields `numeric_policy_version`, `time_policy_version`,
  `calendar_version`, `tzdata_version` and the dirty-working-tree marker; run
  clock time and UUID excluded from the hash (ADR, #1).
- `market_session` version columns named per #7, with the `tzdata` blocker and
  the 13 / 7 / 0 rule sourced from the session contract (#4, #7).
- MVP raw archive named as the local filesystem under `SWING_RAW_DIR`; object
  storage marked deferred, not dropped.
- The two hash families (decimal-v1 values versus raw content hashes) are
  stated separately; the Turkish did not distinguish them.
- Representation rule for instants (utc-v1, `parse_instant_text`, separate
  session date) added from the ADR.
- Run modes marked target-state with mode 1 as the only MVP value.
- `job`/`outbox`/`audit_event`/`deletion_tombstone` marked post-MVP with the
  notification purpose deferred.
- "The earlier observation stays reachable" and the identical-bytes wording
  are #2's precision.
- The first-migration subset is carried from `migrations/README.md`.
- The dated instrument dictionary (`instrument` + `identifier_history`) is
  named as the target of symbol resolution.
- The half-open membership validity and the refused revision tie are the
  2026-09-30 pre-feed decisions, implemented by #20.
