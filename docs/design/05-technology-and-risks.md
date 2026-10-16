# Technology choices and risks

*Formerly sections 5 and 7 of the Turkish design document (git history
`7f767f1:swingtrade-system-design.md`); translated and condensed 2026-09-09.
Target design, not implementation status — see
[current decisions](../current-decisions.md) and the
[worklog](../worklog.md).*

Read this for: one database and no vector database; the provider-neutral
adapter; abstaining under ambiguity and repeats that are not votes;
full-market volume and list flipping; the stale trigger and no notification
without data; the 2-vCPU/4-GB timing target; calendar-based checks.

## Technology choices

Each row records the design's choice, its rationale and the condition under
which the project switches away from it. Pinned versions live in the
[tool choices](../current-decisions.md#tool-choices-left-open-by-the-design)
table of the ADR and are not repeated here. A cited price, tier or model id
records what was true on its access date, not today: re-verify it before
acting on it.

| Area | Choice and rationale | Alternative and switching condition |
|---|---|---|
| Market | **Assumption:** NYSE + NASDAQ, liquid US common stocks, so that sector comparison is not compressed into a technology-heavy universe. | NASDAQ only, if studying that universe alone is a deliberate strategy decision. Taken for the main setup `leader_reclaim`, as the Nasdaq-100 ([07](07-leader-reclaim.md)); `base_reclaim_v1` keeps NYSE + NASDAQ. |
| Application | Python + FastAPI + React/TypeScript; one numeric package serves live evaluation and historical replay. | Full TypeScript only if team skill requires it AND equivalent independent numeric reference checks can be built; TypeScript is not the engine language (ADR). |
| Database | PostgreSQL, with time partitioning on the large bar tables (not built at fixture scale). Relations, revisions and run provenance in one database; raw objects on disk, referenced by hash. | A separate time-series/analytics database, if measured query and storage limits require it. |
| Historical files | Design recommendation: compressed raw responses + Parquet, DuckDB for research; the run manifest carries the file hashes ([02](02-data-model.md)). The MVP starts with the local raw-file archive (`SWING_RAW_DIR`) plus PostgreSQL and defers the recommendation. | PostgreSQL only, enough for the fixture slice; Parquet, DuckDB and object storage wait for real data volume (ADR). |
| Job execution | Python worker + PostgreSQL job table + systemd timer; lock lease, retry and idempotency implemented explicitly, not through a framework. Signal events carry idempotency keys; the leased lock and the worker are deferred (ADR). | Celery/Redis, only if independent queue load or worker management genuinely requires it. |
| Market-data provider | Alpaca for the personal pilot (#44): the owner-run evening fetch takes SIP daily bars, splits and dividends from its historical API on the free plan and VIX from Cboe's daily file; `swing ingest` stays a file-only boundary. Real-time data for the live pilot waits for its own issue and a suitable licence. | Databento if the historical/point-in-time requirement is not met; Massive, the design's first choice, for one full-market feed with reference data. On any switch the same data contract and cross-validation are mandatory. |
| Hosting | **Assumption:** before the live pilot, a 24/7 VPS with Docker Compose; first server a 2-vCPU/4-GB environment. `compose.yaml` runs only the database; the ≤ 10 s demo target was met under emulation only and is unverified on a real 2-vCPU/4-GB VM (ADR). | Managed container and PostgreSQL, if backup and maintenance load slows the developer. |
| Users | **Assumption:** a private team of 2–5 people; single user first. Multi-user access is deferred (ADR). | A public product is a separate product and licensing project, not a small adjustment of this architecture. |
| Data budget | **Assumption:** $200–500/month for a personal pilot. The same budget is not assumed for shared real-time team use. | Team use only after written pricing and usage rights; open decisions are in [06](06-mvp-scope.md). |
| LLM | OpenAI Responses API with the pinned model snapshot `gpt-5.4-mini-2026-03-17` and Structured Outputs; a small extraction task. No model is called: the text slice is a fixture (`extractor_type=fixture`). | A cheaper or stronger model, only if quality and cost both improve on a held-out Turkish/English evaluation set. |
| Automation | Signal + automatic watchlist. Signal delivery is deferred (ADR): replay emits no live notification, and no live entry notification is produced for a trigger older than two minutes ([03](03-funnel-and-reclaim.md)). | Broker orders are outside the scope; no broker secret or adapter is added. |
| Timeline | **Assumption:** the design's duration estimates for the fixture slice and the pilot are development estimates, not scope, and are not carried. The issues define scope. | Shorter, if source integrations or interface scope are reduced. |

### Notes

- `SKIP LOCKED` may serve concurrent consumers of the job queue. It must never
  replace a consistent data view when a market snapshot is read: it silently
  skips locked rows, which breaks point-in-time correctness.
  [PostgreSQL SELECT](https://www.postgresql.org/docs/17/sql-select.html),
  accessed 2026-09-07.
- Alpaca's free real-time stock data covers IEX only; it is not equivalent for
  indicators built on total market volume, such as the raw dollar-volume and
  volume-ratio rules of [03](03-funnel-and-reclaim.md). Its SIP history at least
  15 minutes old is what the evening fetch reads (#44); whether a paper-only
  account receives it is **Unverified** until the owner's first fetch. The
  individual Algo Trader Plus tier is $99/month and cannot be assumed to be a
  team licence.
  [Alpaca Market Data](https://docs.alpaca.markets/us/docs/about-market-data-api),
  accessed 2026-09-07 and 2026-10-15.
- Vercel is not chosen for the worker. Functions is an execution model with
  time limits; for a continuous data process plus replay a VPS needs fewer
  moving parts.
  [Vercel Functions limitations](https://vercel.com/docs/functions/limitations),
  accessed 2026-09-07.
- The vendor documents the model snapshot and its Structured Outputs support.
  That is not evidence of financial-extraction quality; evaluate on the
  project's own examples before use.
  [GPT-5.4 Mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini),
  accessed 2026-09-07.
- Do not set up a vector database in the first version. Start with stage,
  horizon, market, date and approval-status filters. Only `claim.review_status`
  holds an approval status (not `schemas/extraction.schema.json`), `pending`
  until the [04](04-source-ingestion.md) review queue exists. Embeddings may be
  added next to PostgreSQL only if the need for semantic search is measured,
  and filters are applied before search.
- **Archive decision.** Once live collection starts, accumulate 30-minute
  history for the entire defined universe, not only the day's candidates;
  otherwise stage 6 cannot be re-run when a new rule selects different stocks
  in the past. Sizing: 3,000 stocks × 252 full sessions × 13 closed 30-minute
  intervals ≈ 9.8 million bars per year, which is why bar tables stay in
  PostgreSQL. Raw minute data is far larger: once live collection starts it
  belongs in object storage, and the full historical minute archive is never
  loaded into PostgreSQL. No module builds an object-store adapter.

## Risks and weak points

**The three most fragile points, in order, are the correctness of data time,
usage and retention rights, and the economic meaning of the strategy
indicators.** The scores below are an initial architectural judgement on a 1–5
scale, not measured probabilities. Read likelihood and impact separately: 2 × 5
(rare, severe) calls for a recovery path, 4 × 3 (frequent, moderate) for a
detector.

| Risk | L × I | Early warning | Mitigation and owner |
|---|---:|---|---|
| **1. Leakage of future data, revisions or the wrong price basis** | 5 × 5 | An old result changes when data is added later; prices jump on split days | Versioned run manifest, information cutoff, independent reference examples ([tests/reference](../../tests/reference/README.md)), future-data and correction tests. Landed: #1/#3/#6, decimal-v1 and utc-v1 (ADR). |
| **2. Licensing and retention requirements not met** | 4 × 5 | A missing entitlement record; delayed deletion; a quote exceeding the budget | Per-source entitlement gate (text sources only: [04](04-source-ingestion.md) step 1) and original notes first; deletion service (not implemented, deferred until real licensed data); team rollout tied to a written licence ([06](06-mvp-scope.md)). |
| **3. Weak indicators and overfitting** | 4 × 4 | Degradation outside the test window; the whole list flips under a small threshold change | Walk-forward (time-ordered) validation and few parameters ([03](03-funnel-and-reclaim.md)), stage-ablation experiments, forward (out-of-sample) observation. Post-MVP. |
| 4. Prompt injection and secret leakage | 3 × 5 | A tool instruction inside a source; an unexpected network or tool request (already tested by #2 and #6) | Tool-free inference and a narrow MCP tool surface on the production extraction path ([04](04-source-ingestion.md); the coding agent's own MCP rule is in the root `CLAUDE.md`); external authority boundaries (loopback, no broad CORS, no secret in the browser: ADR); secretless runner, landed for CI only ([Tooling and CI](../current-decisions.md#agent-tooling-docs-ci-and-checks)), today's only runner; the future worker path has no secretless rule. |
| 5. Missing or late bars and the wrong session | 3 × 4 | Expected range versus real coverage; a stale trigger (60-second completion wait, two-minute cutoff: [03](03-funnel-and-reclaim.md)) | Calendar-based checks (landed with #7: the versioned calendar and the packaged tzdata release), backfill, no notification when data is insufficient (#4). |
| 6. Wrong symbol or time horizon | 3 × 4 | Unresolvable or wrong market symbols; a rise in review rejections (presupposes the human-review queue of [04](04-source-ingestion.md)) | Dated instrument dictionary and market/horizon filter ([04](04-source-ingestion.md)); abstain under ambiguity. |
| 7. Sources echoing one another | 4 × 3 | The same claim arriving from many accounts | Keep provenance/lineage relationships (deduplication step in [04](04-source-ingestion.md)); do not count repeats as independent confirmation or as votes. |
| 8. Operations and backup failure | 2 × 5 | A failed restore; queue growth | Off-host backup and a restore drill; leased job locks and retry (job-execution row above). |

### Observability (post-MVP)

Observability is stood up with real data. Since the evening fetch (#44) each
fetch reports its absent symbols and sessions per basis and stops on any
provider error; the rest waits for live data, beside the per-stage counts:

- Live bar age, close-to-evaluation latency and notification latency; initial
  target p95 ≤ 120 s. This is the live-pipeline target, distinct from the
  ≤ 10 s local demo target.
- Data-quality counters: missing ranges, bars corrected after the fact,
  provider errors, queue wait time.
- Per-stage `PASS/FAIL/UNKNOWN` counts; a data shortage is never hidden as
  "no eligible stock".
- Ingestion-quality counters: symbol-resolution success, schema rejection,
  human-review rejection, per-language extraction quality.
- Token and cost per source and per model; warn at 80% of budget, controlled
  stop at the limit.
- Retention and deletion job latency; display of expired content is switched
  off.

### Measurement, gap risk and recovery (post-MVP)

- The model's self-reported confidence is not a calibrated probability. Measure
  symbol precision and classification quality on human-labelled held-out
  samples.
- Earnings- and news-driven gap risk is not solved by these indicators. Show it
  as an open field requiring user review; never emit "no risk" when calendar
  data is absent.
- Production recovery objectives: `RPO ≤ 15 minutes` and `RTO ≤ 4 hours`,
  measured by a monthly restore drill. These are operating targets, not
  provider guarantees.

Observability, cost guards, off-host backup and restore drills, leased job
locks and the human-review queue are on the ADR
[Deferred](../current-decisions.md#deferred) list.

## Clarifications added in the English edition

- The State column, the owner annotations (#1/#3/#6, #2, #4, #7) and the
  "landed" marks are additions; the Turkish table had three columns.
- The Turkish table offered a TypeScript engine as an alternative; the
  English row keeps its switching condition and adds that the ADR has since
  settled it.
- Historical files: the Turkish choice was compressed raw responses + Parquet
  with DuckDB for research, "PostgreSQL only" the alternative. The English
  row keeps it as the design's recommendation, deferred (ADR), and records
  the MVP start on the local archive plus PostgreSQL: the two swap places.
- The Timeline row's week numbers are dropped like other estimates.
- "2-vCPU/4-GB" follows #6's rendering; section 5 wrote "2 vCPU/4 GB" and
  section 6 "4 GiB". GB is used throughout.
- The PostgreSQL citation is retargeted from `/docs/current/` to `/docs/17/`
  to match the pinned server; the access date is that of the original page.
- 9.8 million bars per year is spelled out as 3,000 × 252 × 13 closed
  intervals; the Turkish stated the product without the interval count.
- Object storage for minute data is tagged "once live collection starts"; the
  Turkish sentence was a present-tense imperative.
- The approval-status filter is flagged as having no contract yet.
- Job execution is split: idempotency keys are MVP scope (#4, #6), the leased
  lock and worker are post-MVP.
- Rows 4–6: the "already tested by #2 and #6" note, the CI-only scope of the
  secretless runner, the 03 cross-reference and the "no issue owns the
  human-review queue" note are annotations.
- "Read likelihood and impact separately" and the recovery-path/detector
  reading are additions; the digits are the Turkish values.
- The "no owning issue" notes on model-confidence measurement and the gap-risk
  field, and the closing Deferred pointer, are additions.
- The Alpaca price, tier and caveat are the Turkish values.
- Access dates are ISO (`2026-09-07`).
