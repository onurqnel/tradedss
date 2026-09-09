# Funnel stages and the reclaim state machine

*Formerly section 3 of the Turkish design document (git history
`7f767f1:swingtrade-system-design.md`); translated and condensed 2026-09-09.
Target design, not implementation status — see
[architecture decisions](../architecture-decisions.md) and the
[worklog](../worklog.md).*

Read this for [#3](https://github.com/onurqnel/swing-trade/issues/3) (universe, stages 1–5,
frozen setup, reason codes), [#4](https://github.com/onurqnel/swing-trade/issues/4) (stage 6,
sessions, bars), [#7](https://github.com/onurqnel/swing-trade/issues/7) (sessions), [#2](https://github.com/onurqnel/swing-trade/issues/2)
(fixture thresholds, minute data), [#5](https://github.com/onurqnel/swing-trade/issues/5) and [#6](https://github.com/onurqnel/swing-trade/issues/6) (counts, metrics).

## Hypothesis warning

**The thresholds below are proposed starting hypotheses. They are not the
verified rules of the traders being followed and not a guarantee of profit.**
Every numeric bound in this file, the initial-universe limits included, is a
versioned parameter of the setup version. The file format, version/hash,
approval metadata, validity bounds and deterministic tie-breaking of that
setup are specified in [`setups/README.md`](../../setups/README.md), not here.

## Notation

- `d` is the last closed and data-ready session.
- `Rn` is the n-session total return on the same-basis total-return series;
  `SMAn` is the n-session simple moving average of the close.
- `ATRn` is the simple n-session average of true range, where true range is
  `max(H - L, |H - previous C|, |L - previous C|)`. Do not inherit the
  differing ATR defaults of libraries.
- ATR warm-up: the first bar of a series has no previous close and therefore
  no true range; with fewer than n true ranges available, `ATRn` is `UNKNOWN`,
  never zero, per decimal-v1 "missing stays UNKNOWN" in the
  [ADR](../architecture-decisions.md#decimal-v1-decimal-context-and-quantize-policy-2026-09-08).
- Price bases are defined in [02-data-model.md](02-data-model.md):
  split-adjusted technical prices in the evaluation day's share unit for
  levels and averages, same-basis total-return series for relative returns,
  and dollar volume as raw price × raw volume. Stages 3 and 4 depend on
  these distinctions.

## Initial universe

Active common stocks as of the evaluation date, raw close >= $5, 20-session
median dollar volume >= $20 million, and at least 200 sessions of the required
history. The dated `universe_snapshot` of [02-data-model.md](02-data-model.md)
fixes membership as of that date. These limits are also the constraints #2's
fixture generator must satisfy inside its 260 daily sessions.

## The six stages

Stages 1–5 are the daily funnel and one frozen next-session setup (#3); stage
6 is the intraday reclaim (#4). All six run in the single calculation package
`src/swing/calculation/`; the split is ownership of work, not a second
implementation unit.

| Stage | Required data | Deterministic starting rule | Output and failure mode |
|---|---|---|---|
| **1. Sector** | Sector proxies, SPY, point-in-time sector membership, daily prices | `RS20 = R20(sector) - R20(SPY)`. At most the top three sectors with positive RS20; at least 55% of that sector's universe must close above SMA50 (breadth). | Selected sectors and their component values. Wrong membership or a missing benchmark -> `UNKNOWN`. Effort: medium. |
| **2. Leader** | Stock and sector returns, liquidity, SMA50/200 | Within the sector, the top 20% by `R60(stock) - R60(sector)`, with `C > SMA50 > SMA200`. | Leader candidates: a narrow leader group rather than one forced pick. Effort: low–medium. |
| **3. Consolidation** | Daily OHLCV on one price basis | Over the last 20 sessions `(max H - min L)/C <= 12%`, `ATR5/ATR20 <= 0.75`, `mean V5/mean V20 <= 0.8`, all three from the same price basis. | Base range, width and contraction measures. Effort: medium. |
| **4. Accumulation proxy** | Split-consistent price direction, raw dollar volume | Over the last 20 sessions, up-day dollar volume `U` and down-day dollar volume `D`: `U/(U+D) >= 0.55`. Flat days excluded; zero denominator -> `UNKNOWN`. Raw dollar volume, never adjusted price. | "Accumulation proxy passed". Computation low, interpretation risk high. |
| **5. Setup** | Results of stages 1–4, the base, data quality, corporate-action status | The single `base_reclaim_v1`: stages 1–4 passed; close at most 3% below the top of the base; pivot `P = max(H20)`; invalidation boundary and next-session expiry frozen. | An immutable setup instance. An unresolved split, missing history or an ambiguous definition produces no candidate. Effort: medium. |
| **6. 30-minute reclaim** | The frozen setup and closed RTH bars | The frozen pivot is crossed above, then lost, then reclaimed (state machine below). | A "reclaim condition observed" event. An open or missing bar, delayed data or a first breakout is not a signal. Effort: medium–high. |

What these stages do not prove: stage 1 does not measure real fund inflow;
in stage 2, ranking the past with today's universe creates survivorship bias,
which is why membership is point-in-time; stage 3 can mistake illiquidity for
consolidation, and its window is never chosen against a later breakout; stage
4 proves neither buyer identity nor institutional intent — the arithmetic is
trivial while the interpretation is unsafe, which is why it is a proxy, not an
indicator.

Fewer than three sectors: every sector with positive RS20 that passes the
breadth gate is selected, up to three; ties at the cut are broken as the setup
definition fixes them. When no sector qualifies, stage 1 is `FAIL` for every
stock with a reason code and the watchlist may be empty — a valid empty
result, not a data failure. With #2's two synthetic proxies the cap of three
is never reached; the rule is still exercised.

## Sector proxies and 13F

Sector proxies are the 11 Select Sector SPDR funds. Make visible that they
represent S&P 500 sectors and are not a one-to-one map of the whole
NYSE/NASDAQ universe; the breadth ratio computed from the project's own dated
sector mapping partly offsets this limitation. Source:
[State Street sector funds](https://www.ssga.com/us/en/intermediary/capabilities/equities/sector-investing/select-sector-etfs),
accessed 2026-09-07. No provider is called in #1–#8: the MVP exercises the
stage-1 rule with the two synthetic sector proxies and one benchmark of #2.

Do not make 13F data a mandatory gate for stage 4. Filings may arrive up to 45
days after quarter end, and visible ownership does not show today's buying
support. If 13F data is added later, use the real publication time alongside
the report period. Source: [SEC Form 13F](https://www.sec.gov/pdf/form13f.pdf),
accessed 2026-09-07.

## The frozen setup

Stage 5 creates one immutable setup instance per candidate at the daily
cutoff. It carries, frozen at creation and never recalculated or moved by #4:

- the pivot `P = max(H20)`, the highest high of the 20-session base;
- the invalidation boundary, the lower bound of that base (min L over the
  same 20 sessions);
- `epsilon = 0.1 × ATR20`;
- the creation time and information cutoff `as_of`, and the next-session
  expiry time;
- the exact data-revision, setup-version and run identity.

Pivot, boundary and epsilon are contract-boundary values under decimal-v1
(quantised and rendered as canonical text; parameters in the
[ADR](../architecture-decisions.md#decimal-v1-decimal-context-and-quantize-policy-2026-09-08)).
An unquantised epsilon would make #4's replay hash unstable. The assumption
behind the setup: the daily base pivot is lost and reclaimed within the
following session.

Corporate-action status is a stage-5 input without a contract yet: the data
model names `corporate_action_revision`, but #1's in-scope list and #2's
fixture list carry no corporate-action or split-resolution payload, although
acceptance criterion 4 of [06-mvp-scope.md](06-mvp-scope.md) and #4's
"unresolved splits cannot trigger" both test it. #1 must supply the contract
and #2 a fixture that exercises it; until then the "unresolved split"
condition has no data source and must be reported as missing, never treated
as resolved.

## Stage 6: the 30-minute reclaim state machine

The state machine consumes the frozen setup and the closed 30-minute RTH bars
of the following session only:

```text
WAIT_ABOVE: closed-bar close > P + ε  → ABOVE
ABOVE:      a later close < P − ε     → LOST
LOST:       a later close > P + ε     → RECLAIMED and a single event

Neutral band: the state is unchanged.
Break below the base / data gap: the setup is invalid.
End of session: EXPIRED.
```

- Equality: the transitions use strict inequalities. A close exactly at
  `P + ε` or `P − ε` lies inside the neutral band `[P − ε, P + ε]` and leaves
  the state unchanged.
- The first breakout (`WAIT_ABOVE → ABOVE`) is not a reclaim and emits no
  event; repeated bars in one state emit no extra events. `RECLAIMED` emits
  exactly one event per setup instance, carrying the triggering bar revision,
  the event time and a stable idempotency key (#4).
- An open or missing bar, a missing required interval, delayed data, an
  unresolved split, expiry or an unavailable revision cannot trigger.
  Invalidation and `EXPIRED` are explicit states with reason codes, never
  fabricated values.
- If the intended pivot is a 30-minute local swing high instead, the pivot
  generator and the setup version change; the rest of the architecture is
  unchanged. An alternative pivot definition is a new setup version, not a
  code fork.
- No intraday volume condition is added in the first version: the
  correctness of the event sequence must be proven first.

## Sessions and bars

- Bars are produced against the `America/New_York` session and stored in UTC.
  A regular 09:30–16:00 session yields 13 closed 30-minute intervals, a 13:00
  early close yields 7 and a holiday yields none; the count is derived from
  the versioned session calendar of #7, never hard-coded. Calendar and
  time-zone data versioning follow utc-v1 in the
  [ADR](../architecture-decisions.md#utc-v1-time-zone-policy-2026-09-08).
  Source: [NYSE hours and calendars](https://www.nyse.com/trade/hours-calendars),
  accessed 2026-09-07.
- Derive the daily and the 30-minute RTH series from the same minute-data
  contract, and do not assume that a provider's daily bar covers only the
  regular session. MVP exception: #2 ships minute fixtures for one regular
  and one early-close session only, so #4 requires daily/30-minute
  consistency on those covered fixture sessions and does not require 260
  sessions of minute data.
- Completion wait: a bar is usable only after a completion wait past its
  interval end. The starting value is 60 seconds — an unmeasured value, to be
  updated once correction delays are measured. The readiness semantics behind
  it are needed now: #2 records simulated receipt/readiness times and #4
  tests cutoff availability against `ready_at`
  ([02-data-model.md](02-data-model.md)).
- Live path, post-MVP: no live entry notification for a trigger older than
  two minutes; record it as a delayed observation. Replay never emits a live
  notification.

## Evaluation output and ranking

- Every stage emits its value, threshold, `PASS`/`FAIL`/`UNKNOWN` status and
  reason code into the `funnel_evaluation` contract of
  [02-data-model.md](02-data-model.md), with run, input and setup provenance.
  #3 defines the reason-code vocabulary for stages 1–5 and the frozen setup;
  #4 extends it for invalidation and `EXPIRED`; #5 displays it. Neither
  missing data nor an unvalidated LLM claim can produce a passing result.
- Report the `PASS`/`FAIL`/`UNKNOWN` counts of every stage. A data shortage
  must never be presented as "no eligible stock" (from the former section 7);
  this is the rationale behind the empty-versus-failed distinction in #5's
  and #6's acceptance criteria.
- Survivors of stages 1–5 are ranked by the rule in
  [01-architecture.md](01-architecture.md): sector relative strength, stock
  relative strength, consolidation width (tighter first), liquidity; stable
  `instrument_id` tie-break; at most 20 rows; an empty list is valid.

## Calibration and measurement (post-MVP research)

Nothing here is implementable in #1–#8; #2's 260 synthetic sessions carry no
forward labels. The rules that bind now: every threshold is versioned, and no
threshold, window or pivot is ever re-derived from what price did afterwards.

- No random train/test split. With enough history, start with 36 months of
  development, 6 months of validation and 6 months of untouched test, leaving
  an embargo gap as long as the forward-label horizon. Try only a few
  pre-registered parameter combinations.
- Per stage: compare the 20/60-session behaviour and the breadth threshold
  across separate periods, and measure whether a few large stocks carry the
  result (1); test 10%/20%/30% sensitivity, list size and subsequent price
  behaviour, and do not re-pick the threshold on the final test (2); use a
  few pre-chosen windows and thresholds and review false positives against
  human-labelled chart examples (3); run a stage-ablation experiment with
  stage 4 on and off — if it adds no information, a later setup version may
  drop it from the mandatory filter; in #1–#8 it is mandatory (4); validate
  setup instances against a small human-labelled set before time-ordered
  research (5); examine the neutral band and false triggers (6).
- Exit and position rules are out of scope, so no strategy P&L or Sharpe is
  reported. Measurable quantities: signal count, price moves 5/10/20 sessions
  later, maximum favourable and adverse excursion, and human review time. The
  signal bar's close is not a realised entry price.

## Clarifications added in the English edition

- `SMAn` is defined as the n-session simple moving average of the close.
- ATR warm-up: fewer than n true ranges gives `UNKNOWN`, never zero.
- Stage 1 reads "at most the top three sectors"; the fewer-than-three and
  zero-sector behaviour (valid empty result) is added.
- The invalidation boundary is identified with the lower bound of the
  20-session base (min L).
- The frozen setup is stated once with #3's field list (creation/cutoff and
  identity added) and tied to decimal-v1 quantisation.
- Corporate-action status is named as an input with no contract yet.
- Equality at `P ± ε` is inside the neutral band (strict inequalities);
  repeated bars in one state emit no extra events (from #4).
- The holiday count of 0, the "covered fixture sessions" exception and the
  60-second wait as an unmeasured value come from #2, #4 and #7.
- The reason-code vocabulary is assigned to #3, its extension to #4.
- Stage 1's 55% breadth share and stage 4's 0.55 accumulation ratio are kept
  as distinct units (percentage versus ratio) so they are versioned apart.
- Calibration is marked post-MVP.
