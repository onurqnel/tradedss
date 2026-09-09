# Data model

*Formerly section 2 of the Turkish design document (git history
`7f767f1:swingtrade-system-design.md`); translated and condensed 2026-09-09.
Target design, not implementation status — see
[architecture decisions](../architecture-decisions.md) and the
[worklog](../worklog.md).*

Read this for [#1](https://github.com/onurqnel/swing-trade/issues/1) (schema, bar key, time kinds, manifest),
[#2](https://github.com/onurqnel/swing-trade/issues/2) (raw archive, revisions, receipt/readiness),
[#3](https://github.com/onurqnel/swing-trade/issues/3) (universe, sectors, setups, values, price bases), [#4](https://github.com/onurqnel/swing-trade/issues/4)
(sessions, closed bars, events, run mode 1), [#5](https://github.com/onurqnel/swing-trade/issues/5) and [#6](https://github.com/onurqnel/swing-trade/issues/6) (provenance, hashes, idempotency), [#7](https://github.com/onurqnel/swing-trade/issues/7) (`market_session` versions).

## Decision

**Do not update a record to its "latest value"; store every observed revision
and the runs that used it.** Relations, the current queries, revisions and run
provenance live in one PostgreSQL database; raw bytes live in the
content-addressed raw archive on disk and are referenced by URI plus content
hash. The whole historical minute archive is never loaded into PostgreSQL
(design §5, line 233 of the Turkish original, carried in
[05-technology-and-risks.md](05-technology-and-risks.md)). For the MVP the
archive is the local filesystem under `SWING_RAW_DIR`; object storage remains
the target at real data volume and is deferred (ADR: tool choices table and
Deferred list).

Scope of the first migration, as
[migrations/README.md](../../migrations/README.md) states: the
subset needed by the fixture MVP — instruments and dated sector membership,
sessions, raw objects, immutable bar revisions, setup versions, dataset/run
manifests, result/event provenance. The other tables are added only when the
related MVP work needs them.

## Tables and record groups

| Table / record group | Key fields and keys | Purpose | MVP subset and notes |
|---|---|---|---|
| `instrument` | Stable `instrument_id`, type, currency, issuer identity | Never use the symbol as identity. | #1. `ComputedNumericResult.instrument_id` refers to this row. |
| `identifier_history`, `sector_membership` | Instrument FK, symbol/exchange/sector, `valid_from/to`, `known_at`, source, mapping version | Symbol changes, recycled symbols, historical sector membership. | #1. `instrument` + `identifier_history` are the dated instrument dictionary that symbol resolution binds to ([04-source-ingestion.md](04-source-ingestion.md)); #3 reads dated sector membership. |
| `universe_snapshot` | Snapshot ID, session, members, universe rule version, coverage manifest | Freeze which stocks were evaluable on that date. | #3 (initial-universe thresholds in [03-funnel-and-reclaim.md](03-funnel-and-reclaim.md)). |
| `market_session` | Exchange, local session `date`, UTC open/close, `calendar_version`, `tzdata_version` | Holidays, early closes, DST. | #1 persists the shape; #7 supplies the version values (the IANA release cannot be read from the current environment until `tzdata` is a locked dependency). The 13 / 7 / 0 closed 30-minute intervals come from the session contract, not a hard-coded loop. |
| `raw_object`, `ingestion_attempt` | Object URI, content hash, provider, secret-scrubbed request metadata, `received_at`, `ready_at`, licence/retention policy, error | Data provenance and reprocessing. | #2. The hash is over the unmodified bytes; the MVP URI is a local file under `SWING_RAW_DIR`; fixtures record explicitly simulated receipt/readiness times. |
| `bar_revision` | `instrument_id`, feed, timeframe, interval start/end, `price_basis`, OHLCV, `received_at`, `ready_at`, closed/open marker, revision content hash, raw-record FK, quality status | A corrected bar must not erase the earlier observation. | #1 defines, #2 loads idempotently, #3 reads daily bars, #4 aggregates minutes. Only closed, ready bars are evaluated; an open bar cannot trigger. |
| `corporate_action_revision` | Split/dividend type, announcement/effective dates, ratio/amount, `known_at`, revision, source | Adjust using only the corporate actions known at that moment. | #4: an unresolved split cannot trigger. Fixture data only in the MVP. |
| `source`, `content_revision` | Platform user/channel ID, content ID, publication/edit/receipt time, language, rights record, retention end, raw-record FK | Separate source defaults from message-level facts. | #2 (one original note). `source_revision_id` in [schemas/extraction.schema.json](../../schemas/extraction.schema.json) points here. |
| `extraction_run`, `claim` | Run level: model identity, prompt/schema version, input/output hash, `extractor_type`, cost. Claim level: education or signal, horizon, related funnel stage(s), symbol candidates, evidence ranges (`evidence_start`/`evidence_end`), review status | Keep LLM output as auditable proposal data. | Target record. The shipped envelope is the seven-field claim payload in `schemas/extraction.schema.json`; `extractor_type=fixture` is run-level (#2). Reproduction uses the stored verified extraction, never a new model call: model and prompt version alone do not reproduce an output. `entity_resolution` results and per-run cost are deferred until real extraction runs exist. The post-MVP watchlist grade is a claim on an extraction run keyed by `watchlist_row` (ADR 2026-09-09); its scale and fields are a **Decision needed**. |
| `setup_version`, `setup_instance` | Definition hash, feature versions, approver, effective time; per instance the pivot, invalidation boundary, creation and expiry time | Separate the rule definition from the setup on a specific stock. | #3 (`setups/base_reclaim_v1.json`, frozen pivot and epsilon); #4 (invalidation, `EXPIRED`). |
| `dataset_manifest`, `calculation_run` | Exact input revisions/hashes, coverage, `as_of`, run mode, Git commit with a dirty-working-tree marker, dependency lock, configuration hash, `numeric_policy_version`, `time_policy_version`, `calendar_version`, `tzdata_version`, start/end, canonical result hash | Reproducible calculation. | #1 defines; #4 replay resolves it; #5 and #6 compare the canonical hash. The run's own clock time and UUID never enter the hash (ADR utc-v1). |
| `feature_value`, `funnel_evaluation` | Run/instrument/stage, `feature_name`, value, `unit`, threshold, `PASS`/`FAIL`/`UNKNOWN`, reason code, `as_of`, `calculation_run_id`, `dataset_manifest_id`, `setup_version` | Explain elimination and missing data as fully as success. | #3. Fields match `ComputedNumericResult` in `src/swing/calculation/types.py`; values follow decimal-v1. `UNKNOWN` is never zero. |
| `watchlist_row`, `signal_event` | Candidate/run/setup FKs, rank, state, evidence references, triggering bar revision, event time, idempotency key | Reach full provenance from every row. | #4: a stable idempotency key, so reprocessing cannot duplicate an event; #5 renders row-to-source links from these fields. |
| `job`, `outbox`, `audit_event`, `deletion_tombstone` | Job key, attempt/lock lease, delivery state, deduplication key; actor, action, deletion reason and scope | Idempotent jobs, notifications (deferred), auditable deletion. | Post-MVP operational tables, in no issue #1–#8. Notifications and queue workers are on the ADR Deferred list; replay never emits a live notification (`src/swing/replay/CLAUDE.md`). |

## Bar identity and content hashes

- The logical key of a bar is `(instrument_id, feed, timeframe, interval_start,
  price_basis)`; the revision carries its own identity. Re-receiving the same
  content hash creates no new bar or revision; different content is added as a
  new revision and the earlier observation stays reachable (#2: identical
  bytes create no duplicate, changed bytes create a new revision).
- Two hash families, never mixed. `feature_value`, threshold and setup values
  and the canonical result hash follow
  [decimal-v1](../architecture-decisions.md#decimal-v1-decimal-context-and-quantize-policy-2026-09-08).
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
[utc-v1](../architecture-decisions.md#utc-v1-time-zone-policy-2026-09-08),
parsed from text only through `parse_instant_text`; the local session date is
a separate `date` field. An extraction that requires human approval is
unusable before that approval (`claim.review_status`).

## Run modes

`calculation_run.run_mode` is a target-state enumeration; mode 1 is the only
value the MVP writes. `src/swing/replay/CLAUDE.md` restates the three.

1. **Replay of the original run:** the same data revisions, rules and stored
   LLM extractions.
2. **Historical experiment with a new rule:** a new setup version applied to
   past information cutoffs; a legitimate counterfactual. Outside #1–#6 (#4
   excludes counterfactual runners).
3. **Research on history acquired later:** data downloaded today; never
   presented as a real-time replay when the original publication/revision
   history is missing. Outside #1–#6 (#2 excludes network downloads).

## Point-in-time rules

- Writing today's download time into the past does not produce point-in-time
  data. Fixtures record explicitly simulated receipt/readiness times (#2),
  never backdated ones.
- A provider's historical symbol query alone does not prove how every field
  was known in the past.

## Price bases

- Technical prices are **split-adjusted** to the evaluation day's share unit
  and never dividend-back-adjusted.
- Relative returns use total-return series on the same basis.
- Dollar volume is raw price × raw volume; never adjusted price × raw volume.
- Massive's `adjusted` parameter means split adjustment only; it does not
  produce a total-return series
  ([Custom Bars](https://massive.com/docs/rest/stocks/aggregates/custom-bars),
  accessed 2026-09-07; no provider is called in #1–#6). This is why #3 keeps
  the split-adjusted and total-return bases distinct and why a fixture built
  from adjusted bars must not be labelled total-return. `price_basis` names
  which basis a bar carries.

## Provider notes (no provider is called in #1–#6)

Massive's `date` and `active` fields help build a historical universe;
coverage and revision guarantees must be tested separately
([All Tickers](https://massive.com/docs/rest/stocks/tickers/all-tickers),
accessed 2026-09-07).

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
- The Massive `date`/`active` note moved under a provider heading; the
  `adjusted` caveat stays with the price-basis rules it justifies.
