# Fuat's setup `leader_reclaim`

*New on 2026-10-07 from Fuat's written answer
([verbatim, clauses F1–F19](../meetings/2026-10-07-fuat-answer.md)) to the
2026-10-06 questionnaire. Target design, not implementation status: the
decisions are in the
[ADR](../architecture-decisions.md#fuats-setup-leader_reclaim-gates-zero-weight-context-and-stop-reference-levels-2026-10-07)
and the issues in the [work order](06-mvp-scope.md#work-order) (milestone M3).*

Read this for the main setup `leader_reclaim`: its gates and each number's
source, the zero-weight context, the stop reference levels, which v1 rules it
keeps, the contracts every M3 issue keeps, and what waits on Fuat.

## Status and source

- `leader_reclaim` is the project's main setup; `base_reclaim_v1`
  ([03](03-funnel-and-reclaim.md)) stays byte-identical for the demo and the
  golden master. `setups/leader_reclaim_v1.json` arrives with M3-09 at status
  `hypothesis`, `approved_by` null until the owner's review.
- Number sources: **F** Fuat's (clause F*n*), **E** an engine hypothesis,
  **B** blocked on Fuat or on data. Nothing here is a verified edge.
- Gates and context. Fuat asked for rules fifty percent firm and fifty
  percent personal preference (F7), so only his clear numeric rules gate
  (PASS/FAIL/UNKNOWN). Everything else is context: computed in code where a
  definition exists, never by an LLM; zero weight, never filtering or
  ranking; missing shown as missing. An E number gates only where a gate Fuat
  named cannot be computed without it, or as a kept v1 integrity check.
- **Assumption:** measuring this setup tests only its mechanical half, not
  the setup as Fuat trades it.

## Notation

`d`, `Rn`, `ATRn` and the price bases are as in
[03 "Notation"](03-funnel-and-reclaim.md#notation); `P` and `ε` as in its
stage-5 and stage-6 sections.

- `EMAn` at `d` reads the last `5n` split-adjusted closes ending at `d`. It
  is seeded with the SMA of the first `n`; each of the remaining `4n` closes
  applies `E_t = (2·C_t + (n−1)·E_{t−1}) / (n+1)`, unquantised under one
  decimal-v1 context; the result is quantised once, at the contract boundary.
  A missing session in the window, or fewer than `5n` sessions, gives UNKNOWN.
  A linear series lags by exactly `(n−1)/2`: EMA50 of `100 + i` over 250
  sessions is 324.5. **Assumption:** the seed still weighs
  `(49/51)^200 ≈ 3.4e-4` in EMA50, so a close within cents of the line may
  disagree with Fuat's chart.
- `ADR%n` = the mean over n sessions of `H/L − 1`; `ATR%n` = `ATRn / C_d`;
  `RVOLn` = `V_d` over the mean `V` of the n sessions before `d`, in
  split-adjusted shares.
- Session VWAP to the signal = `Σ((H+L+C)/3 × V) / Σ V` over the raw minutes
  from the open through the triggering interval. It is an approximation, not
  a traded VWAP.
- Fuat's "üzerinde" and "altında" are read as strict (`>`, `<`); the $5 floor
  keeps v1's inclusive edge. **Assumption:** that edge never binds in the
  Nasdaq-100 (item 7 asks about the exact edges).

## Gates

| Gate | Stage | Definition and edge | Source | Issue |
|---|---|---|---|---|
| Common stock | universe | `instrument_type` in `["common_stock"]`; keeps index, volatility and fund instruments out | E | M3-09 |
| Price | universe | raw `C_d < 5` fails | F2 | M3-09 |
| History | universe | at least 250 sessions on all three bases (the EMA50 window) | E | M3-09 |
| Nasdaq-100 member | universe | no binding valid and known at `as_of` fails; no membership source makes every stock UNKNOWN | F1 | M3-07 |
| Leader | 2 | top 3 per sector by `R60(stock) − R60(sector proxy)`, three-way cut | F9, F10; R60 E | M3-01 |
| Trend | 2 | `C_d > EMA50_d`, strict; no SMA200 leg | F5, F10, F11 | M3-01 |
| Market: index | 5 | index (QQQ) `C_d > EMA50_d`, strict | F4, F8, F11 | M3-02 |
| Market: volatility | 5 | VIX `C_d < 17`, strict | F8, F11 | M3-02 |
| Reclaim | 6 | 30-minute lose-and-retake of `P`, as in 03 | F15, F16 | – |
| Invalidation | 6 | a 30-minute close below the base low, as in 03 | E | – |
| Data integrity | 5 | the split and next-session checks, as in 03 | E | – |

Answered on 2026-10-10 (ADR 2026-10-10): the market cap above USD 300M (F3,
F20) is not a gate, since the Nasdaq-100 membership implies it in practice;
"2 kez" (F16) is not encoded (F21): the reclaim event fires as in 03 and the
trader follows it by hand.

## Universe

- **Membership.** The universe is the Nasdaq-100 at the cutoff, read from a
  dated index-membership input (M3-07). A historical run therefore carries no
  survivorship bias from today's list.
- **Predicate.** The input uses the sector-membership predicate:
  `known_at ≤ as_of` and `valid_from ≤ as_of < valid_to`
  ([ADR](../architecture-decisions.md#revision-tie-refused-and-the-membership-valid_to-pin-2026-09-30-issue-20)).
- **Liquidity.** The $20M median dollar-volume floor is set to `0`. The median
  is still computed and recorded but never filters. It is not Fuat's number,
  and it is inert inside the Nasdaq-100.
- **Growth and technology.** **Assumption:** F1 adds no rule; the index is the
  growth and technology universe (item 11). Each row shows its sector.
- **ADS listings.** **Assumption:** members typed other than `common_stock`
  (ADS rows, if typed so) fail the common-stock gate until Fuat answers.

## Leaders and trend (stage 2)

- **Count.** A fixed 3 per sector ("lider 3 hisse", F9), cut by the existing
  three-way rule. With position `p` and `u` members whose relative return is
  unknown: PASS when `p + u ≤ 3`, UNKNOWN `leader_cut_unknown` when
  `p ≤ 3 < p + u`, FAIL beyond. A sector with fewer than 3 members passes all
  of them.
- **Ranking before the trend check.** Members are ranked before the trend
  check, as in v1, so a top-3 member that fails the trend is not replaced by
  the fourth. **Assumption:** this is asked of Fuat.
- **Trend.** The only trend leg is `C_d > EMA50_d`; Fuat names no 200-day
  average.
- **Reference.** Within a sector the order is the same against the sector
  proxy or QQQ (one constant is subtracted from every member), so the
  reference stays the proxy; strength against the market is context.

## Market gate

- **When.** It is evaluated once per run on session `d` and applied at stage 5
  to every stock, right after the prior-stage check.
- **Which bar.** Only `d`'s bar with `ready_at ≤ as_of` counts, never `d − 1`.
- **Missing data.** A missing bar, or a gap in the index's 250-session window,
  makes every stock UNKNOWN. A known failure wins over an unknown.
- **No new `Stage` member.** `_counts` walks every member, so a new one would
  enter v1's stage counts.
- **Instrument ids.** The index and volatility ids are hashed run-configuration
  values, like the benchmark, and are masked in fixtures.
- **Unverified**: the VIX close is published about 16:15 ET, so a real scan's
  cutoff must come after it.

## Context (zero weight)

Context is shown per watchlist row; a context status never decides stage 5,
never ranks and is never frozen. Its windows are E.

- **Stages 1, 3 and 4 and the pivot distance,** computed as in 03 with v1's
  thresholds as references and labelled context: sector RS20 and breadth; base
  width, ATR5/ATR20 and V5/V20 (F14); the up-volume share; `(P − C_d)/P`.
- **Distance to EMA9 and EMA21:** `C_d / EMAn − 1` (F6).
- **RVOL50** (F10), and **ADR%20 and ATR%20** (F11).
- **`R60(stock) − R60(index)`** (F10 "piyasaya göre göreceli güç").
- **The largest one-session return in 60 sessions,** with its date and that
  day's RVOL. It is a price proxy for F11's jump after good news; whether news
  caused it is the trader's call.
- **The sector proxy's up-volume share over 20 sessions** (F11 "sektör ETF'ine
  para girişi"). It is shown only as an up-volume share, never as "money
  flow".
- **Session VWAP to the signal** (F6), shown beside each reclaim event.
- **Not computed yet:** Brent and the US10Y/US2Y yields (L-MACRO); patterns,
  higher highs and higher lows, base length (F13) and EMA/VWAP "respect"
  (L-PATTERN).

## Stage 5, ranking and stage 6

- **Stage 5** requires stage 2 PASS and the market gate, plus the split,
  next-session and feature checks. Stages 1, 3 and 4 do not gate.
- **Ranking:** `R60(stock) − R60(sector proxy)` descending, then
  `instrument_id`. `max_rows` is 33 (3 leaders × 11 sector groups, E).
- **Stage 6** is 03's state machine, unchanged: 30-minute closes (F15's lead
  sentence), `P = max H20`, `ε = 0.1 × ATR20` and a one-session expiry (E).
  The first close above the band is not a buy, which matches F16's "açtıysa
  hemen almayız". Two gaps are known, and both are asked (L-ENTRY): a gap open
  whose first bar closes back inside the band never reaches ABOVE, and a
  pullback that only touches the pivot never reaches LOST.

## Stop reference levels

Beside each reclaim event, two values are shown (F18): the lowest raw minute
low from the session open through the triggering interval, and `d`'s
split-adjusted low, frozen at stage 5 (equal to the raw low at `d`: the basis
is in the cutoff day's share unit, and a split due by the next session fails
stage 5). They are reference levels for the stop: no entry, stop, exit or P&L
is simulated, 03's "Exit and position rules are out of scope" stands, and
exits and stops stay manual: Fuat left them blank (F19), and #16 was closed
without a decision (ADR 2026-10-10).

## Output and data contracts

- **Output version.** `leader_reclaim` results are `canonical-output-v2`:
  v1's document plus nullable watchlist values, a per-row context block and
  the values beside each event. `base_reclaim_v1` results stay
  `canonical-output-v1`.
- **Unchanged:** `setups/base_reclaim_v1.json` (definition hash
  `ffaaf7a9…ca61`), `BASELINE_RESULT_HASH` (`aafd5feb…eaca5`),
  `DEMO_MANIFEST_HASH` (`de0b542f…50b8`), the 406-byte v1 run-configuration
  document (`b8f4452e…c156`) and the fixture event key (`1aa36508…4a59`).
- **Data.** The synthetic data for `leader_reclaim` is its own dataset with
  its own generator, and `fixtures/demo` is untouched. Real data stays
  file-only and with the owner. There is no live feed (ADR "Deferred").

## Rules of `base_reclaim_v1`: kept, changed, dropped

| v1 rule | `leader_reclaim` | Why |
|---|---|---|
| common stock, $5, 200 sessions | kept; 250 sessions | the EMA50 window |
| $20M median dollar volume | `0` (context) | no number from Fuat |
| sector selection, breadth | context | no lookback or count from Fuat |
| leader share 0.20, ceil | fixed 3 | F9 |
| `C > SMA50 > SMA200` | `C > EMA50` | F5, F11 "üssel" |
| stage 3 width, ATR and volume ratios | context | F14 names them without numbers |
| stage 4 accumulation | context | not named |
| pivot distance ≤ 3% | context | no number |
| `P`, `ε`, base low, one-session expiry | kept | the reclaim needs them; expiry asked |
| ranking by four keys | relative return, then id; 33 rows | context never ranks |
| stage 5 needs stages 1–4 | stage 2 and the market gate | F8 |

## Waiting on Fuat or on data

**Decision needed:** most blocking first; each becomes an issue once answered.
Items 1 and 2 were answered on 2026-10-10; the owner does not send items 3–11
for now, so the readings under "Clarifications" stand.

1. L-CAP (F3): "300bin dolar": thousand, million or billion; market cap or
   volume? Answered: market cap, USD 300 million (F20); not a gate.
2. L-ENTRY (F16): what "2 kez" means (the second close above the pivot, two
   confirming closes, two cycles, a retry after a failed reclaim, or "come
   back twice"); "açtıysa": the opening print or the first close; a pullback
   that closes below the pivot or only touches it; a breakout without a gap.
   Answered: not encoded (F21); the trader follows the event by hand.
3. L-BREAK (F17): before or after entry; a touch or a close; the daily or the
   intraday EMA50; when the stop is the LOD and when the previous day's.
4. L-TF15 (F15): 15 or 30 minutes; what makes a stock "volatile", or 15 for
   all?
5. Leaders: 3 per sector or in total; ranked before or after the trend check;
   strength over which period, against the sector ETF or QQQ; "düşüşlerde"
   (F5): own pullbacks or market declines, closes or lows, one session or more.
6. Sectors and themes (F9): the period, the count, the benchmark (QQQ or SPY)
   and which ETFs.
7. L-MACRO (F2, F11): the Brent quote and its edge; numbers for "dengeli"
   yields; which VIX value (`d`'s close, `d − 1`'s or the live value); are
   exactly 5.00 and 17.00 a pass or a fail?
8. The setup's validity in days, and the pivot: the base high, the last swing
   high, or the high after the post-news pullback.
9. Numbers for tightening, dry-up and relative volume (F10, F14); the
   numbers, formula and role of ADR and ATR (F11): filter, timeframe choice,
   extension or stop size.
10. L-PATTERN (F12, F13): 5–10 labelled charts per pattern, for higher highs
    and higher lows and for EMA/VWAP "respect"; does "geniş" mean longer or
    deeper; any minimum or maximum base length or depth (Q9)?
11. Q1 reached him garbled in the PDF, so: the setup's name; whether ETFs or
    ADS-listed members count; what "büyüme" (F1) means (the index itself, a
    growth style index, earnings or sales growth (Q7), or momentum). Also Q25
    (before earnings), Q28 (several same-day signals), Q32 (programs and data;
    split-adjusted charts?), Q29 (signals per month, holding days); 5–10 recent
    real trades, kept outside the repository (#16).

## Clarifications

- Glossary: geri alım = reclaim; silkeleme = shakeout; kırılım = breakout;
  baba hisse = a large, less volatile heavyweight; "üssel" = exponential
  (EMA); çıkış trendi = uptrend (F10); para girişi = money coming in (F11),
  shown only as an up-volume share. "Sıkışma" is both one of Fuat's pattern
  names and the meeting document's name for the consolidation step, whose
  step n is the engine's stage n − 1 for steps 2–6.
- "2 KEZ" is the quantity "twice", not an item number; its trading reading is
  left to the trader (F21). The answer's "1-" and "2-" follow the questionnaire blocks,
  and the "Trend şartımız" list answers the trend-condition question.
- Readings taken until Fuat answers: the 30-minute lead sentence of F15; 3
  per sector; `d`'s VIX close; "düşüşlerde" (F5) as the trend leg at the
  cutoff session only (items 4, 5 and 7).
- Brent (F11) has a clear number but no defined series, so it waits as
  context (L-MACRO): the lead's choice on 2026-10-07, after the owner left it
  open.
