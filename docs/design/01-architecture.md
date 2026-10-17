# System architecture

*Formerly section 1 and the implementation-status preamble (lines 1–23) of the
Turkish design document (git history `7f767f1:swingtrade-system-design.md`);
translated and condensed 2026-09-09. Target design, not implementation status
— see [current decisions](../current-decisions.md) and the
[worklog](../worklog.md).*

Read this for: the funnel, deterministic ranking and the candidate snapshot
with its intraday hand-off (the 30-minute engine binds to the snapshot); the
"why here" text and the evidence surface; identity and snapshot contracts;
universe scope (RTH only); component boundaries and their code homes; and the
rule that the API and browser serve stored results and never recompute.

## System proposal

The system is a modular Python application with PostgreSQL, a versioned
raw-data archive and a thin React interface; the fixed choices are recorded in
the [ADR](../current-decisions.md#fixed-by-the-design). The rules that
section 1 adds:

- The daily calculation prepares the watchlist of instruments that clear the
  first five funnel stages. The same calculation package,
  `src/swing/calculation/`, then watches the entry condition on the next
  session's closed 30-minute bars. This is the daily/intraday split: stages
  1–5 in `funnel.py` (`evaluate_daily`), stage 6 in `reclaim.py`
  (`evaluate_reclaim`, on 30-minute bars from `aggregation.py`); there is one
  engine, not two ([03-funnel-and-reclaim.md](03-funnel-and-reclaim.md)).
- The LLM only extracts structured claims from licensed text. It never
  computes an indicator, threshold, ranking or state transition.
- Bar fetching, the calendar, price adjustments, calculation, the funnel,
  retry, cost limits and notification belong to plain code, never to a model.
- The trade decision and order routing stay with the human user. Broker orders
  are outside the product scope.

## Scope assumptions

**Assumption:** the universe is liquid US common stocks listed on NYSE and
NASDAQ; only long-only setups; only the regular session (RTH). The main setup
`leader_reclaim` narrows the universe to the Nasdaq-100
([07](07-leader-reclaim.md)). The first pilot runs with a single user; the
target is a private team of 2–5 people, and multi-user access is deferred
([ADR](../current-decisions.md#deferred)).
The fixture-backed MVP slice (12 synthetic stocks, two sector proxies, one
benchmark) is defined in [06-mvp-scope.md](06-mvp-scope.md#deliverable).

## Two corrected strategy statements

Two claims of the original strategy are replaced by rules:

- Real money flow cannot be measured from price and volume. Stage 1 therefore
  measures the sector's relative strength and breadth (the share of stocks
  participating in the advance). Reason codes and report text must not say
  "money flow".
- The buyer's institutional identity cannot be confirmed from the same data.
  Stage 4 is named after price/volume accumulation — the price/volume
  accumulation proxy — and never after institutional buying.

Both quantities are researchable hypotheses; their economic edge is not
proven. Thresholds and calibration rules are in
[03-funnel-and-reclaim.md](03-funnel-and-reclaim.md).

## Data flow

```mermaid
flowchart TD
    M["Official market data (provider; post-MVP)"] --> R["Raw archive and data revisions"]
    F["Synthetic fixtures (demo)"] --> R
    R --> K["Python: features and the six-stage funnel"]
    S["Licensed content and original notes (post-MVP)"] --> X["Tool-free LLM extraction (post-MVP)"]
    X --> V["Schema, symbol and evidence validation"]
    V --> E["Dated source context"]
    V --> H["Human review: rule proposal"]
    H --> C["Versioned setup definition"]
    C --> K
    K --> W["PostgreSQL: watchlist and signal events"]
    E --> W
    W --> G["Tool-free LLM grade of the watchlist (post-MVP)"]
    G --> W
    W --> P["Static HTML/JSON report"]
    W --> A["FastAPI: serve stored results (post-MVP)"]
    A --> U["React: reasons, data cutoff, human decision (post-MVP)"]
```

The demo path (`swing demo`) is fixtures → raw archive → calculation →
PostgreSQL → static HTML/JSON report. Only the owner-run fetch calls a
provider and no module calls a model; the text slice is a prepared fixture
payload recorded with `extractor_type=fixture` on its extraction run, not an
LLM run ([04-source-ingestion.md](04-source-ingestion.md)).
Three edges carry information found nowhere else: validation forks into a
dated source context (kept as a source note beside the computed result) and
human review (a rule proposal), the versioned setup definition feeds back into
the calculation, and the watchlist grade loops from the stored watchlist back
into storage without ever reaching the calculation. The remaining nodes map
one-to-one onto the ADR
[directory mapping](../current-decisions.md#directory-mapping).

## Component boundaries

| Component | Responsibility (target) | Code home and boundary |
|---|---|---|
| Collector | API access, pagination, retry, recording raw responses, backfilling missing ranges. | `src/swing/ingestion/alpaca.py` (#44), the one ingestion module with a network client, run only by the owner's `scripts/fetch_alpaca.py` under the owner's account, the key pair set for that one command and no agent session running meanwhile (a separate Unix user is the stricter option). Its responses reach `ingest_dataset` as archived bytes (`swing.infrastructure.archive`) plus a dataset directory from `write_dataset`; `swing ingest` loads local files only. It needs 02 "Point-in-time rules", "Price bases" and "Provider notes", 03 "Sessions and bars" and 05 "Market-data provider"; data-quality checks: the quality status of `bar_revision` (02) and the counters of 05 "Observability (post-MVP)". Live feeds and provider SDKs stay [Deferred](../current-decisions.md#deferred), and the licence **Decision needed** in 06 "Open decisions" holds. |
| Normalisation and calculation | Calendar, price adjustments, bar production, indicators, ranking and state transitions in one pure calculation package that needs no network access. | `src/swing/calculation/` ([directory mapping](../current-decisions.md#directory-mapping)). The split-adjusted and total-return series are read as delivered; `corporate_action_status` in `funnel.py` checks every split known at `as_of` against the split-adjusted series. |
| Text extractor | Education/signal split, horizon, symbol candidates and evidence-linked claims (fields in [02-data-model.md](02-data-model.md)) and, post-MVP, the watchlist grade (ADR 2026-09-09). Has no access to SQL, shell, broker or data-provider tools. | No module calls a model; calling one takes "LLM calls" off the ADR [Deferred](../current-decisions.md#deferred) list. `swing.ingestion.text.validate_claim_payload` checks a prepared claim payload against `schemas/extraction.schema.json` and returns `LLMExtractedRawData`; `extraction_run.extractor_type` admits `fixture` and `llm`. **Decision needed:** the module that holds the extractor; the directory mapping names text collection only (`src/swing/ingestion/`). It runs as its own process with its own identity ([Processes and permissions](#processes-and-permissions)). |
| Rule review workflow | A human evaluates the LLM proposal and turns it into a versioned setup (`setup_version`). This is the only path from an extracted claim to a setup definition. | The human-review queue is on the ADR [Deferred](../current-decisions.md#deferred) list. A setup is a versioned file under `setups/` carrying the approval metadata [setups/README.md](../../setups/README.md) requires. |
| API and UI | `src/swing/api/` and `web/` serve stored results and hold user notes and review records (where the rule review above is captured); they never recompute indicators. Evidence display here is post-MVP. | `/api/health`, and since #52 the read-only `/api/evenings` and `/api/evenings/{id}`, which serve the evening artifact sets' reports through the adapter `swing.infrastructure.evenings` to three Turkish views; the static HTML/JSON report (`swing.reporting`) stays the evidence surface. Other result APIs are on the ADR [Deferred](../current-decisions.md#deferred) list. `swing.infrastructure.results` is a write adapter and there is no database read adapter; routes read stored results only through `swing.infrastructure` adapters (`src/swing/api/CLAUDE.md`). The browser tests cover the evening views and the health badge; every digit on screen must come from the served data ([Web app](../current-decisions.md#web-app)). |
| Job scheduler and notification | Start jobs by the exchange calendar; deliver a deduplicated notification only when the data is sufficient. | Deferred ([ADR](../current-decisions.md#deferred): queue workers, notifications, leased job locks); `job`/`outbox` in 02; the worker design is the 05 "Job execution" row with its `SKIP LOCKED` note. The deduplication key survives as the stable `signal_event.idempotency_key` (`idempotency_key` in `reclaim.py`), "only when the data is sufficient" as the stage-6 no-trigger rules ([03](03-funnel-and-reclaim.md#stage-6-the-30-minute-reclaim-state-machine)). A live observer extends `evaluate_reclaim`, whose `as_of` is an explicit cutoff (one engine for live and replay); **Decision needed:** the module that runs it (the directory mapping gives `src/swing/runs.py` demo, replay and verify only). Live-path rules: [03 "Sessions and bars"](03-funnel-and-reclaim.md#sessions-and-bars). |

## Candidate snapshot and the intraday hand-off

After the session closes and the data checks finish, the daily scan publishes
a candidate snapshot. The next session's 30-minute engine binds to that
snapshot and never to the day's still-open daily bar. The snapshot carries the
ranked candidates, each with its frozen setup (pivot, invalidation boundary,
epsilon, expiry — [03-funnel-and-reclaim.md](03-funnel-and-reclaim.md)), the
run and dataset identity and `as_of`. In code it is `CandidateSnapshot`
(`src/swing/calculation/types.py`): `evaluate_daily` returns it,
`evaluate_reclaim` binds to it and `swing.reporting` renders it. Only the
displayed rows (at most `max_rows`) carry a frozen setup; survivors beyond are
listed in `beyond_limit` without one
([current decisions](../current-decisions.md#daily-funnel-and-versioned-setups)).

## Deterministic ranking

Rank the instruments that clear the first five stages deterministically by,
in this order: sector relative strength, stock relative strength,
consolidation width and liquidity. Higher strength and higher liquidity rank
first; a narrower consolidation width (a tighter base) ranks first. Break ties
with the stable `instrument_id`. Show at most 20 rows initially; when the
conditions are not met the list stays empty, and an empty list is a valid
result, not a failure. This is the order of `base_reclaim_v1`;
`leader_reclaim` ranks as [07](07-leader-reclaim.md) states.

## The "why here" explanation and social content

Generate the "why here" explanation from the computed values through a
template: the machine side is the reason-code vocabulary
`swing.calculation.reasons.ReasonCode`; the human-readable side is one fixed
sentence per code (`swing.reporting.templates`), shown with the computed
values and the applied thresholds beside it. Social commentary is a separate
source note, rendered apart from the computed reasons. In the first version
social content has exactly zero elimination and ranking weight. It may be
added later only through a versioned rule, and only after its contribution
has been measured.

After the ranking, a tool-free LLM call may grade each watchlist row. The
grade is its own displayed column beside the deterministic rank, stored on an
extraction run and replayed from storage like every other extraction, with
the same zero elimination and ranking weight as social content; the human
user takes the decision
([current decisions](../current-decisions.md#untrusted-text-and-claims)).

## Processes and permissions

Microservices are not chosen at this scale: the operating cost of a
distributed system exceeds its benefit. The collector, the extractor and the
calculator nevertheless run as separate processes built from the same
repository, each with its own identity and permission set. This complements
the loopback-only, no-permissive-CORS rules of the presentation skeleton.

## Terminology

Four snapshot-like nouns and one on-disk noun occur in the design; each names a different thing.

| Term | Meaning | Where |
|---|---|---|
| universe snapshot | The instruments eligible for evaluation on a session date, with the universe rule version and coverage manifest. | `universe_snapshot`, [02-data-model.md](02-data-model.md) |
| candidate snapshot | The immutable result the daily scan publishes after close and data checks: ranked candidates with frozen setups, run/dataset identity, `as_of`. The object stage 6 binds to: `CandidateSnapshot` in `src/swing/calculation/types.py`, the "snapshot contract" of the ADR. | this file; the frozen setups it carries are specified in [03-funnel-and-reclaim.md](03-funnel-and-reclaim.md) |
| frozen setup | One instrument's immutable setup instance: pivot `P`, invalidation boundary, epsilon, creation/cutoff, next-session expiry. Distinct from `setup_version`, the rule definition. | `setup_instance`, 02; state machine in 03 |
| watchlist / candidate | The watchlist is the ranked daily output as a whole, one `watchlist_row` per candidate; a candidate is one instrument in it. `result.json` serialises it under `snapshot.watchlist`, `report.json` under `candidates`. The web app (`web/src/App.tsx`) uses the same reading. | `watchlist_row`, 02; [06-mvp-scope.md](06-mvp-scope.md) |
| dataset directory | A `manifest.json` and the files it names by relative path: what `load_manifest` reads and the dataset writer writes. | `fixtures/demo/`, `fixtures/leader_reclaim/`, a fetched dataset under `.local/` |

## Clarifications added in the English edition

- Ranking sort directions (strength and liquidity descending, consolidation
  width ascending, i.e. tighter first); the Turkish gives the key order only.
- The 20-row limit is read as a display limit on the watchlist; whether the
  candidate snapshot stores survivors beyond the displayed rows is left to #3.
- The contents of the candidate snapshot (ranked candidates, frozen setups,
  run/dataset identity, `as_of`), its naming as the referent of #3's "snapshot
  contract", and the four-noun terminology table.
- The "MVP subset and status" column, the post-MVP markers and the fixture and
  static-report nodes in the diagram come from issues #1–#8 and the ADR.
- The plain-code rule (bar fetching … notification) is imported from the
  dropped section 8, line 392.
- "Why here": reason codes (#3) versus the templated human-readable string
  (#5) is the issues' split, not the design's.
- The duration estimates of line 28 and the dated document map are omitted.
- The scope assumption is stated here only; 06-mvp-scope.md is expected to
  link here rather than restate it.
