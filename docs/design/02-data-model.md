# Data model

## Decision

**Do not update a record to its "latest value"; store every observed revision
and the runs that used it.** Relations, revisions and run provenance live in
one PostgreSQL database; raw bytes live in the content-addressed raw archive
and are referenced by URI plus content hash. The whole historical minute
archive is never loaded into PostgreSQL. An instrument's identity is its
stable `instrument_id`, never its symbol. The schema is the numbered files
under [`migrations/`](../../migrations/README.md).

## Target tables

No migration creates these yet; they are
[Deferred](../current-decisions.md#deferred).

- `universe_snapshot`: session, members, universe rule version, coverage
  manifest.
- `corporate_action_revision`: split or dividend type, announcement and
  effective dates, ratio or amount, `known_at`, revision, source; an
  adjustment uses only the actions known at that moment.
- `job`, `outbox`, `audit_event`, `deletion_tombstone`: idempotent jobs with a
  lock lease, deduplicated notifications, auditable deletion.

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

`calculation_run.run_mode` is a target-state enumeration; the code writes only
mode 1, and original replay refuses any other mode.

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
  labelled `total_return`, except Alpaca's `split,dividend` series, matched by
  the owner's check of 332 dividends.

## Provider notes (Alpaca and Cboe)

The owner's fetch reads Alpaca's SIP daily bars (`raw`, `split`,
`split,dividend`), splits and dividends, and Cboe's `VIX_History.csv`. A bar's
New York midnight `t` maps to its nyse-v1 session's UTC bounds, fetched once
final (20:15 ET); a row is received and ready when its response was read, under
the feed `owner-evening-v1`. Prices keep the provider's decimals, beyond eight
rounded half-even; VIX rows carry three equal bases and volume 0. An action is
known at receipt, announced by the earlier of its ex-date and the fetch date, in
USD when unnamed; a split's two rates become their exact ratio, and a rate beyond
eight decimals stops the fetch. A dividend's amount is its rate, beyond eight
decimals rounded half-even; its `special` and `foreign` flags are not read.
Alpaca's actions window selects by processing or payable date, not ex-date, so a
split processed after `next_day` can be absent from that fetch. A volume that is
no JSON integer, a price that is no JSON number and a bar served twice each stop
the fetch. Cboe's byte-order mark and blank lines are skipped, and a row dated
outside the sessions is read no further than its date. Missing data stays
absent.
