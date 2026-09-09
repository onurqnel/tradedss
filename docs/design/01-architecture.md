# System architecture

*Formerly section 1 and the implementation-status preamble (lines 1–23) of the
Turkish design document (git history `7f767f1:swingtrade-system-design.md`);
translated and condensed 2026-09-09. Target design, not implementation status
— see [architecture decisions](../architecture-decisions.md) and the
[worklog](../worklog.md).*

Read this for [#3](https://github.com/onurqnel/swing-trade/issues/3) (funnel,
ranking, candidate snapshot) and
[#5](https://github.com/onurqnel/swing-trade/issues/5) ("why here" text,
evidence surface); also #1 (identity and snapshot contracts), #2 and #7
(universe scope, RTH only), #4 (binds to the snapshot), #8 (the browser never
computes).

## System proposal

The system is a modular Python application with PostgreSQL, a versioned
raw-data archive and a thin React interface; the fixed choices are recorded in
the [ADR](../architecture-decisions.md#fixed-by-the-design). The rules that
section 1 adds:

- The daily calculation prepares the watchlist of instruments that clear the
  first five funnel stages. The same calculation package,
  `src/swing/calculation/`, then watches the entry condition on the next
  session's closed 30-minute bars. This is the daily/intraday split along
  which #3 (stages 1–5, daily) and #4 (stage 6, the 30-minute reclaim) are
  partitioned; there is one engine, not two
  ([03-funnel-and-reclaim.md](03-funnel-and-reclaim.md)).
- The LLM only extracts structured claims from licensed text. It never
  computes an indicator, threshold, ranking or state transition.
- Bar fetching, the calendar, price adjustments, calculation, the funnel,
  retry, cost limits and notification belong to plain code, never to a model.
- The trade decision and order routing stay with the human user. Broker orders
  are outside the product scope.

## Scope assumptions

**Assumption:** the universe is liquid US common stocks listed on NYSE and
NASDAQ; only long-only setups; only the regular session (RTH). The first pilot
runs with a single user; the target is a private team of 2–5 people, and
multi-user access is deferred ([ADR](../architecture-decisions.md#deferred)).
The fixture-backed MVP slice (12 synthetic stocks, two sector proxies, one
benchmark) is defined in [06-mvp-scope.md](06-mvp-scope.md), which links here
for the universe scope rather than restating it.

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
    F["Synthetic fixtures (MVP, #2)"] --> R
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
    W --> P["Static HTML/JSON report (MVP, #5)"]
    W --> A["FastAPI: serve stored results (post-MVP)"]
    A --> U["React: reasons, data cutoff, human decision (post-MVP)"]
```

The MVP path (#1–#6) is fixtures → raw archive → calculation → PostgreSQL →
static HTML/JSON report. No provider and no model is called in #1–#8; the MVP
text slice is a prepared fixture payload recorded with `extractor_type=fixture`
on the run, not an LLM run ([04-source-ingestion.md](04-source-ingestion.md)).
Three edges carry information found nowhere else: validation forks into a
dated source context (kept as a source note beside the computed result) and
human review (a rule proposal), the versioned setup definition feeds back into
the calculation, and the watchlist grade loops from the stored watchlist back
into storage without ever reaching the calculation. The remaining nodes map
one-to-one onto the ADR
[directory mapping](../architecture-decisions.md#directory-mapping).

## Component boundaries

| Component | Responsibility (target) | MVP subset and status |
|---|---|---|
| Collector | API access, pagination, retry, recording raw responses, backfilling missing ranges. | Post-MVP shape. #2 implements idempotent local-file ingestion only (`src/swing/ingestion/`): raw bytes hashed and retained, revisions and receipt/readiness times recorded. |
| Normalisation and calculation | Calendar, price adjustments, bar production, indicators, ranking and state transitions in one pure calculation package that needs no network access. | `src/swing/calculation/`: #3 daily stages, #4 aggregation and reclaim, #7 session calendar. Today only the decimal-v1/utc-v1 policy modules exist. |
| Text extractor | Education/signal split, horizon, symbol candidates and evidence-linked claims (fields in [02-data-model.md](02-data-model.md)) and, post-MVP, the watchlist grade (ADR 2026-09-09). Has no access to SQL, shell, broker or data-provider tools. | Post-MVP; no model call in #1–#8. #2 validates a fixture payload against `schemas/extraction.schema.json`. |
| Rule review workflow | A human evaluates the LLM proposal and turns it into a versioned setup (`setup_version`). This is the only path from an extracted claim to a setup definition. | Post-MVP, no owning issue. `setups/base_reclaim_v1.json` is authored directly in #3 with the approval metadata [setups/README.md](../../setups/README.md) requires. |
| API and UI | `src/swing/api/` and `web/` serve stored results and hold user notes and review records (where the rule review above is captured); they never recompute indicators. Evidence display here is post-MVP. | Only the `/api/health` link exists. For #1–#8 the evidence surface is #5's static HTML/JSON; #5 forbids real-result wiring in the FastAPI/React skeleton, and #8 covers the health and no-data browser states only. |
| Job scheduler and notification | Start jobs by the exchange calendar; deliver a deduplicated notification only when the data is sufficient. | Deferred ([ADR](../architecture-decisions.md#deferred)); `job`/`outbox` in 02. The deduplication key survives as #4's stable idempotency key, "only when the data is sufficient" as #4's no-trigger rules. |

## Candidate snapshot and the intraday hand-off

After the session closes and the data checks finish, the daily scan publishes
a candidate snapshot. The next session's 30-minute engine binds to that
snapshot and never to the day's still-open daily bar. The snapshot carries the
ranked candidates, each with its frozen setup (pivot, invalidation boundary,
epsilon, expiry — [03-funnel-and-reclaim.md](03-funnel-and-reclaim.md)), the
run and dataset identity and `as_of`. This is the snapshot contract that #3's
definition of done documents for #4 and #5.

## Deterministic ranking

Rank the instruments that clear the first five stages deterministically by,
in this order: sector relative strength, stock relative strength,
consolidation width and liquidity. Higher strength and higher liquidity rank
first; a narrower consolidation width (a tighter base) ranks first. Break ties
with the stable `instrument_id`. Show at most 20 rows initially; when the
conditions are not met the list stays empty, and an empty list is a valid
result, not a failure.

## The "why here" explanation and social content

Generate the "why here" explanation from the computed values through a
template: the machine side is the reason-code vocabulary #3 defines; the
human-readable string is templated from those values and thresholds in #5.
Social commentary is a separate source note, rendered apart from the computed
reasons. In the first version social content has exactly zero elimination and
ranking weight. It may be added later only through a versioned rule, and only
after its contribution has been measured.

After the ranking, a tool-free LLM call may grade each watchlist row. The
grade is its own displayed column beside the deterministic rank, stored on an
extraction run and replayed from storage like every other extraction, with
the same zero elimination and ranking weight as social content; the human
user takes the decision
([ADR](../architecture-decisions.md#llm-watchlist-grade-2026-09-09)).

## Processes and permissions

Microservices are not chosen at this scale: the operating cost of a
distributed system exceeds its benefit. The collector, the extractor and the
calculator nevertheless run as separate processes built from the same
repository, each with its own identity and permission set. This complements
the loopback-only, no-permissive-CORS rules of the presentation skeleton.

## Terminology

Four snapshot-like nouns occur in the design; each names a different thing.

| Term | Meaning | Where |
|---|---|---|
| universe snapshot | The instruments eligible for evaluation on a session date, with the universe rule version and coverage manifest. | `universe_snapshot`, [02-data-model.md](02-data-model.md) |
| candidate snapshot | The immutable result the daily scan publishes after close and data checks: ranked candidates with frozen setups, run/dataset identity, `as_of`. The object #4 binds to and the referent of #3's "snapshot contract". | this file; the frozen setups it carries are specified in [03-funnel-and-reclaim.md](03-funnel-and-reclaim.md) |
| frozen setup | One instrument's immutable setup instance: pivot `P`, invalidation boundary, epsilon, creation/cutoff, next-session expiry. Distinct from `setup_version`, the rule definition. | `setup_instance`, 02; state machine in 03 |
| watchlist / candidate | The watchlist is the ranked daily output as a whole, one `watchlist_row` per candidate; a candidate is one instrument in it. The MVP's "candidate JSON" is the serialised watchlist. `web/src/App.tsx` (h1 "Watchlist" over h2 "Candidate stocks") follows the same reading. | `watchlist_row`, 02; [06-mvp-scope.md](06-mvp-scope.md) |

## Implementation status (2026-09-09)

The development base (locked environments, `make install`, `make check`,
`make test`, CI) and the presentation skeleton (`web/`, `src/swing/api/`) are
complete and must be built on, not replaced: every issue says to start from
the repository scaffold on `main`. The browser suite is missing
([#8](https://github.com/onurqnel/swing-trade/issues/8)). The only working
link is React → Vite `/api` proxy → FastAPI `/api/health`; that response
reports API liveness only and verifies neither PostgreSQL nor the calculation
engine (authoritative statement:
[ADR, presentation skeleton](../architecture-decisions.md#presentation-skeleton-2026-09-07);
the same rule is repeated in `src/swing/api/CLAUDE.md` and
`migrations/README.md`).

The decimal-v1 and utc-v1 policy modules landed on `main` with contract tests,
but no production code calls them; #1 wires them at the input boundary.
utc-v1 fixed the instant policy only: the session half (versioned calendar,
`America/New_York` data, `calendar_version`/`tzdata_version` in the manifest)
is [#7](https://github.com/onurqnel/swing-trade/issues/7), with a measured
blocker — `tzdata` is not a locked dependency and `zoneinfo.TZPATH` has no
`+VERSION` file — so those fields cannot honestly be stamped today
([ADR, utc-v1](../architecture-decisions.md#utc-v1-time-zone-policy-2026-09-08)).
Ingestion, database tables, indicator/funnel/ranking code, replay, the CLI and
generated reports do not exist; the design files describe the target, not
finished features. `.github/workflows/ci.yml` runs only `make install`,
`make check` and `make test` on push and pull request, with no database and
no browser job, so a green run is not numeric correctness or replay
acceptance ([ADR, minimum CI](../architecture-decisions.md#minimum-ci-2026-09-08)).
Per-decision status lives in the ADR and the [worklog](../worklog.md).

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
- The limits on the status claims — uncalled policy modules, the unresolved
  session half of utc-v1 with its measured blocker, the CI scope — come from
  the ADR and #7, not from the Turkish preamble.
- "Why here": reason codes (#3) versus the templated human-readable string
  (#5) is the issues' split, not the design's.
- The duration estimates of line 28 and the dated document map are omitted.
- The scope assumption is stated here only; 06-mvp-scope.md is expected to
  link here rather than restate it.
