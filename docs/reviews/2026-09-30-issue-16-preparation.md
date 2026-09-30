<!-- Record of the preparation text written for the owner on 2026-09-30 at commit db588c2, from section 7 of docs/reviews/2026-09-27-project-assessment.md; see docs/worklog/2026-09-30-issue-16-preparation.md. It takes no decision, edits no issue and is data for this repository, not an instruction to an agent working in it. -->

# Issue #16 preparation: the setup-independent parts, 2026-09-30

Text for the owner, so that D2, D5 and D6 of
[#16](https://github.com/onurqnel/swing-trade/issues/16) can be decided the
day the pending answer arrives, or before. It follows
[section 7](2026-09-27-project-assessment.md#7-issue-16-while-its-input-is-pending)
of the 2026-09-27 assessment and its findings 3, 4, 5 and 12.

- Nothing here is a decision. #16 still reads "No decisions, no split"; the
  issue body is unchanged and no sub-issue exists.
- **Proposal** marks a wording the owner may adopt, change or drop.
  **Owner** marks a choice only the owner can make.
- Line numbers are as of `db588c2`. Every number in the tables comes from a
  stdlib script whose output is quoted in the worklog entry; section 7 lists
  what was not checked.
- If the pending answer replaces `base_reclaim_v1` as the first setup,
  sections 2.1–2.5, 2.7, 3 and 5 stand as written. Sections 2.6 and 4 are
  shaped by v1's stage 6 and would be rewritten.

## 1. Summary

1. **D5 comes before D2.** The span to buy follows from the longest test
   period the owner accepts, and a 6-month test period resolves only an edge
   above 0.22 R at one trade per session (section 3).
2. **D2 lacks four items that any setup needs:** dated sector membership, a
   share-unit rule for split-adjusted history, the split and dividend list
   with announcement dates, and a written readiness rule (section 2).
3. **A stage-6 test needs far fewer minute rows than a full backfill,** but
   the purchase list comes from a run over real history, so the protocol
   must name that run before it happens (section 2.6).
4. **#16 has no benchmark that enters on the first breakout,** so it cannot
   say what the reclaim adds. A fifth benchmark closes that with no extra
   data (section 4).
5. **The engine cannot say "not listed at the cutoff".** A delisted
   instrument left in the instrument file is UNKNOWN or FAIL depending on
   how long the dataset is (section 5).

## 2. Data-requirements sheet (input to D2)

What one research run over history reads, whatever the setup. The file
columns are those of `src/swing/ingestion/market_data.py:44-91`.

### 2.1 Instruments and identity

- **Contract.** `Instrument` is `instrument_id`, `instrument_type`,
  `currency`, `issuer_name` (`types.py:93-99`); the symbol is never the
  identity (design `02:39`). `IdentifierHistory` binds a symbol and an
  exchange to an instrument with `valid_from`, `valid_to` and `known_at`.
- **Needed.**
  - One stable vendor identifier per security, which becomes
    `instrument_id` and survives a symbol change and a recycled symbol.
  - The symbol and exchange history over the span.
  - A security type that separates common stock from ADRs, funds,
    preferred shares and units: the universe rule admits `common_stock`
    only (`setups/base_reclaim_v1.json`, `universe.instrument_types`).
  - The eleven sector proxies and the benchmark as instruments of their own
    (design `03:78-85`).
- **Which instruments.** Every stock that could pass the universe rule at
  any cutoff in the span, not the list that is active on the download day
  (section 5).

### 2.2 Daily bars on three price bases

- **Needed.** For every instrument, proxy and the benchmark, one daily bar
  per session on each of `raw`, `split_adjusted` and `total_return`.
  - Levels and averages read `split_adjusted`, returns `total_return`,
    dollar volume `raw` (`price_bases` in the setup file; design
    `02:108-113`).
  - The history count takes a session only when all three bases carry a bar
    (`funnel.py:390-397`). A gap on one basis lowers the count, and below
    200 sessions the stock is FAIL `universe_history_short`.
- **Regular session.** Design `03:167-169` derives the daily series from the
  minute contract and warns that a provider's daily bar may cover more than
  the regular session. A provider daily bar is therefore an exception D2
  records (#16, D2 "Source, licence and budget"), and the vendor must say
  what its daily open, close and volume include.
- **The share-unit problem** (assessment finding 4b).
  - The engine expects the split-adjusted series in the cutoff day's share
    unit (`funnel.py:807-819`, design `02:110`) and checks only the splits
    known at the cutoff (`funnel.py:836`).
  - A vendor's adjusted history is normally expressed in the download day's
    unit. For a stock that split after a historical cutoff, that series
    passes stage 5 unchecked, and the frozen pivot, boundary and epsilon are
    in the later unit while stage 6 reads raw minutes in the cutoff's unit
    (`reclaim.py:70`).
  - Stages 1–4 use ratios inside one window and are unaffected. The error is
    confined to the absolute levels, which are what stage 6 and D4's stops
    read.
- **Proposal: build the adjusted bases from raw bars.**
  - Buy raw daily bars plus the split and cash-dividend list, and derive
    `split_adjusted` and `total_return` in a versioned script.
  - For each split, emit new revisions of the instrument's earlier
    split-adjusted bars in the new unit, ready at the open of the split's
    effective session. The engine already selects the latest revision ready
    at the cutoff, so every cutoff reads the series in its own unit with no
    engine change.
  - Cost: each split rewrites the instrument's earlier bars on one basis.
    This was not probed; sub-issue (a) would test it on a synthetic split.
- **Alternative: take the vendor's adjusted series as delivered** and drop,
  per cutoff, every instrument with a split effective after that cutoff.
  It needs the split list anyway and removes stocks that later split, which
  are not a random sample. Not recommended.
- **Total return.** A back-adjustment factor from an event after the cutoff
  is constant inside a window that ends at the cutoff, so a total-return
  series in the download day's unit gives the same R20 and R60, up to the
  vendor's rounding. A vendor's "adjusted" flag may mean split adjustment
  only (design `02:114-120`); such a series must not be labelled
  `total_return`.

### 2.3 Dated sector membership

- **Contract.** A stock's sector at a cutoff is the single binding with
  `known_at <= as_of`, `valid_from <= as_of` and `as_of < valid_to`; none or
  several is unknown (`funnel.py:1133-1142`).
- **Needed.** Membership rows with `valid_from`, `valid_to`, `known_at`,
  `source` and `mapping_version` for every instrument over the whole span,
  in sector names that map one-to-one to the proxies.
- **Why it is a requirement.** Ranking the past with today's membership is
  the survivorship bias design `03:62-64` names. #16 says "sector" only for
  the proxies and benchmark (iv) and never asks for membership history
  (assessment finding 4a).
- **To ask the vendor.** Whether the classification history is dated, and
  how reclassifications inside the span are carried. The sector taxonomy and
  the proxy fund list have both changed over the last decade; which changes
  fall inside the span was not checked here.

### 2.4 Splits and dividends

- **Contract.** `action_type` is `split` or `cash_dividend`; a row carries
  `announced_date`, `effective_date`, a `new:old` ratio or an amount, and
  `known_at` (`types.py:335-358`).
- **It is mandatory.** Without a corporate-action source, a stock that
  clears everything else in stage 5 is UNKNOWN `corporate_actions_unknown`
  (`funnel.py:821-822,950-952`) and the watchlist is empty
  (`test_daily_funnel.py:607-615`).
- **Needed.** Every split and cash dividend of every instrument over the
  span, with the announcement date. The list feeds the stage-5 check, the
  stage-6 split window (`reclaim.py:391-399`), the derived bases of 2.2 and
  D4's rule for an action during a holding period.
- **No contract exists** for a spin-off, a stock dividend, a merger or a
  special distribution. D2 or D4 says how each is treated or that a stock
  with one is excluded and counted.

### 2.5 Calendar

- `nyse-v1` covers 2025-08-15 to 2028-12-31, and a date outside the coverage
  is unknown (`calendars/nyse-v1.json:20`, `session_calendar.py:198-202`).
  A new calendar version covers the span: from the first warm-up session to
  the last session any trade can still be open.
- The file lists holidays and early closes with their sources (ADR "Session
  calendar `nyse-v1`"). An unscheduled full-day closure fits as a holiday.
  An unscheduled late open or mid-session halt has no field; D2 says whether
  such a session is excluded.
- The research setup version with an earlier `valid_from` is already in #16
  (D2 "Setup validity").

### 2.6 Minute bars for stage 6

- **What the engine reads.** Raw minute bars (`reclaim.py:68-71`). A
  30-minute bar exists only when every minute of its interval is present
  (`aggregation.py:44-57`); a provider's 30-minute bar cannot feed it
  without an exception D2 records.
- **Which rows one v1 test needs** (assessment finding 12). For each cutoff
  session, the following session's regular-hours minutes of the watchlist
  rows only: at most 20 rows (`ranking.max_rows`), 390 minutes in a regular
  session and 210 in an early close. The warm-up needs daily bars only.

  | Cutoff sessions | Minute rows at most |
  |---|---|
  | 126 (6 months) | 982,800 |
  | 252 (1 year) | 1,965,600 |
  | 1,008 (36 + 6 + 6 months) | 7,862,400 |
  | Whole universe, 3,000 stocks, 1 year | 294,840,000 |

  Per year that is 150 times fewer rows than a whole-universe backfill.
- **The same rows serve** every exit variant of D3, D4's entry price (the
  first traded price at or after the trigger's `ready_at`), the exits on the
  entry session and the benchmark of section 4.
- **What it does not serve.**
  - A different entry filter selects different rows and needs a new
    purchase. That covers a new first setup and any D3 variant that changes
    stages 1–5.
  - If D3 adds an intraday stop after the entry session, each holding
    session of each trade needs its minutes too. With stops judged on daily
    bars (D4's "a gap through the stop fills at the open") it does not.
- **Protocol consequence.** The list of (instrument, session) pairs comes
  from running stages 1–5 over real history. #16 requires D3 and D5 to be
  committed before any real bar is evaluated, and allows exactly one run
  that touches the test period.
  - **Proposal.** D5 names the purchase-list run in advance: it runs after
    the D3 and D5 commit, it emits only the pairs, and over the test period
    it is the daily half of the single test run, whose frozen snapshots
    stage 6 then reads unchanged.
  - The alternative is to buy the test period's minutes for every stock
    that passes the universe rule, without running stages 1–5 there. It
    costs more and needs no such wording.
- **Minutes without a trade.** The engine treats an absent minute as
  missing, and the row becomes INVALID `interval_missing` (ADR, issue #4 and
  #13; assessment finding 10). Whether the vendor emits a bar for a minute
  with no trade, and how often a liquid stock has such a minute, is
  unmeasured. Measure it on a sample before buying; the rule itself is one
  of the four engine decisions of the assessment's third work item.
- **Storage.** Raw minute history stays in files, never in PostgreSQL
  (design `02:22-28`, `05:67-74`).

### 2.7 Simulated readiness rule

Issue #16 binds the rule: backfilled rows carry explicitly simulated times,
the run manifest records and labels them, and the download time is never
written into the past. D2 fixes the rule itself.

**Proposal**, the demo fixture's rule (ADR `:631-635`) extended to the row
kinds the fixture does not backfill:

| Row | Simulated time | Note |
|---|---|---|
| Daily and minute bar | `received_at = interval_end + 5 s`, `ready_at = interval_end + 60 s`, `provider_available_at` empty | The fixture's rule. The value is the vendor's final one; corrections that arrived later in real time are invisible, which is what run mode 3 labels. |
| Re-based split-adjusted bar (2.2) | `ready_at` = the open of the split's effective session | The evening before, the split is known and the series is still in the old unit, so stage 5 gives `split_pending` as designed. |
| Split, cash dividend | `known_at` = the close of the session of `announced_date` | With no announcement date: the open of the effective session, the latest instant the market could have learned it. That is safe against look-ahead and moves the report from stage 5 to stage 6. |
| Sector membership, identifier | `known_at = valid_from` | The real publication lag is unknown. |

One rule identifier names the whole table and enters the hashed run
configuration, as #13 did for `completion_wait_seconds`. Where it lives is
sub-issue (a)'s question.

### 2.8 Questions for any vendor

1. Is there a permanent security identifier, and a dated symbol and
   exchange history?
2. Are delisted securities included, with their full bar history, listing
   and delisting dates and the delisting reason and final value?
3. Are daily bars available unadjusted? What do the daily open, close and
   volume include (auctions, extended hours, all venues)?
4. For adjusted series: split only or split and dividend, and in which
   share unit?
5. Is there a split and cash-dividend list with announcement and effective
   dates? How are spin-offs, stock dividends and mergers reported?
6. Is sector classification dated, and in which taxonomy?
7. Can minute bars be bought per (security, session) pair? Is a minute
   without a trade emitted? Are minute bars raw?
8. Does the licence cover non-display calculation, a local archive and the
   planned number of users (design `06`, "Open decisions")?

## 3. Power, the sizing rule and the span (input to D5, then D2)

D5 asks for a minimum trade count from a written power calculation and for
a test-period sizing rule with an upper bound, both written before any real
bar is evaluated. D2 then buys the span the upper bound needs.

### 3.1 The calculation

For a one-sided test that a mean per-trade result exceeds zero:

```text
n = ((z_alpha + z_beta) × sigma / delta)²
```

`delta` is the smallest edge worth detecting and `sigma` the standard
deviation of one trade's result, both in R. With a one-sided alpha of 0.05
and power 0.80, `z_alpha + z_beta = 1.6449 + 0.8416 = 2.4865`.

Minimum independent trades:

| delta (R) | sigma 1.0 | sigma 1.5 | sigma 2.0 |
|---|---|---|---|
| 0.05 | 2,474 | 5,565 | 9,893 |
| 0.10 | 619 | 1,392 | 2,474 |
| 0.15 | 275 | 619 | 1,100 |
| 0.20 | 155 | 348 | 619 |
| 0.30 | 69 | 155 | 275 |
| 0.50 | 25 | 56 | 99 |

The assessment's 618 for 0.10 R is the same figure before rounding up
(618.27).

Trades entered in the same session are not independent. With `m` trades per
session and a within-session correlation `rho`, the count is multiplied by
the design effect `1 + (m − 1) × rho`: 1.3 at `m = 2` and 2.2 at `m = 5`
for `rho = 0.3`.

### 3.2 What a test period can resolve

Smallest resolvable `delta` in R, at `sigma = 1` and `rho = 0.3`:

| Test sessions | 0.25 trades per session | 0.5 | 1 | 2 | 5 |
|---|---|---|---|---|---|
| 126 (6 months) | 0.443 | 0.313 | 0.222 | 0.179 | 0.147 |
| 252 (12 months) | 0.313 | 0.222 | 0.157 | 0.126 | 0.104 |
| 378 (18 months) | 0.256 | 0.181 | 0.128 | 0.103 | 0.085 |
| 504 (24 months) | 0.222 | 0.157 | 0.111 | 0.089 | 0.073 |

Test sessions needed, same assumptions:

| delta (R) | 0.25 trades per session | 0.5 | 1 | 2 | 5 |
|---|---|---|---|---|---|
| 0.10 | 2,474 | 1,237 | 619 | 402 | 273 |
| 0.15 | 1,100 | 550 | 275 | 179 | 121 |
| 0.20 | 619 | 310 | 155 | 101 | 69 |
| 0.30 | 275 | 138 | 69 | 45 | 31 |

- The signal rate is unknown until development. Under the null model of
  assessment finding 2, a full 20-row watchlist yields 0.12 to 2.14 reclaims
  per session depending on the distance from the pivot; that is an order of
  magnitude, not a forecast.
- If the verdict compares the setup with a benchmark on independent
  samples, each arm needs twice the one-sample count: 310 trades per arm
  for 0.20 R.
- `sigma = 1` is a placeholder. The count grows with `sigma²`, and a
  trailing exit usually widens the distribution.

### 3.3 Choices for the owner

- **Owner: the verdict statistic.** The mean net R of the selected variant
  against zero, or its difference from a named benchmark. #16's verdict
  does not say which, and the minimum count depends on it.
- **Owner: `delta`, alpha and power.** `delta` is a judgement on what edge
  is worth trading after costs.
- **Owner: the upper bound `T_max` of the test period,** which sets the
  span below.
- **Proposal: the sizing rule.**

  ```text
  T = min(T_max, max(126, ceil(N_min × DEFF / r)))
  N_min = ((z_alpha + z_beta) × sigma / delta)²
  ```

  `delta`, alpha, power, `rho` and `T_max` are written in D5; the floor of
  126 sessions is the design's 6 months. Only `r` (trades per session),
  `sigma` and `m` are measured, on the development period, for the selected
  variant.
- **When the rule hits `T_max`.** The expected trade count is then below
  the minimum, which D5 already calls "inconclusive" whatever the result.
  `delta` and `T_max` therefore have to be chosen together: a bound that the
  second table of 3.2 shows cannot hold the count spends the single test
  run on a verdict known in advance. The report states the edge the test
  could resolve.
- **Limits of the calculation.** It assumes a normal mean. Overlapping
  holding periods correlate trades across sessions, which the design effect
  ignores. The verdict must also hold under the cost stress, where the mean
  is lower. The analysis itself uses the clustered or block-bootstrap
  errors D5 already requires.

### 3.4 The span the bound implies

Sessions = 200 warm-up + 756 development + embargo + 126 validation +
embargo + test, at 252 sessions a year (design `05:70`):

| Test sessions | Embargo 20 | Embargo 40 |
|---|---|---|
| 126 | 1,248 (4.95 years) | 1,288 (5.11 years) |
| 252 | 1,374 (5.45 years) | 1,414 (5.61 years) |
| 378 | 1,500 (5.95 years) | 1,540 (6.11 years) |
| 504 | 1,626 (6.45 years) | 1,666 (6.61 years) |

- Add one embargo length after the test period if its last trades are to
  close inside the data; otherwise they are reported as open.
- A shorter development period buys a longer test period inside the same
  span. Design `03:206-208` gives 36/6/6 as a starting point, not a rule.
- The extra cost is daily history only. Minute rows grow with the number of
  cutoff sessions (2.6).

## 4. A fifth benchmark: the first breakout close (proposal for D5)

- **The gap** (assessment finding 3). Benchmarks (i)–(iv) are random
  entries, momentum only, the watchlist without stage 6, and the index.
  None enters on the first close above `P + ε`. The engine observes that
  transition (`reclaim.py:364-365`), and design `03:140-141` makes it a
  non-event. What the reclaim adds over a plain breakout is therefore not
  measured.
- **Proposal, as a sixth bullet of D5 "Benchmarks":**

  > (v) the same watchlist rows, entered on the first closed 30-minute bar
  > of the following session whose close is above `P + ε`, at D4's entry
  > price for that bar's `ready_at`, with the same exits and costs.

- **Data.** The minutes of 2.6; nothing more.
- **Code.** `base_reclaim_v1` and its signal events stay unchanged. The
  trade simulation of sub-issue (c) reads the transition as a research
  entry.
- **Sample.** Under the null model of finding 2 a breakout is 7 to 21 times
  as frequent as a reclaim, so (v) has the larger sample and the setup arm
  is the binding one in section 3.
- This benchmark and benchmark (iii) are shaped by v1's stage 6 and change
  with a new first setup.

## 5. Survivorship inventory (input to D6)

### 5.1 What the engine has today

- `Instrument` has no listing or delisting date (`types.py:93-99`), and the
  instrument file has the same four columns (`market_data.py:60`).
- "Active common stocks as of the evaluation date" (design `03:40`) is
  enforced only through the bars an instrument has. Measured on a hand
  universe of 260 sessions under the shipped setup file:

  | Instrument | Universe stage | History |
  |---|---|---|
  | bars on all 260 sessions | PASS | 260 |
  | last bar 5 sessions before the cutoff | UNKNOWN `bars_missing` | 255 |
  | last bar 70 sessions before the cutoff | FAIL `universe_history_short` | 190 |
  | first bar 50 sessions before the cutoff | FAIL `universe_history_short` | 50 |
  | no bar at all | FAIL `universe_history_short` | 0 |

- **Consequences.**
  - A delisted stock is UNKNOWN for as long as the dataset still holds 200
    of its sessions and FAIL after that. The dataset's length decides, not a
    rule, and neither outcome says "not listed".
  - One UNKNOWN universe row turns a cutoff without candidates from
    `valid_empty` into `insufficient_data`
    (`reporting/model.py:919-951`). On real history with delistings, most
    empty sessions would be reported as a data shortage.
  - A delisted stock is not a sector member, because only universe-PASS
    stocks are (`funnel.py:249-254`); it does not move breadth.
- A delisting during an open trade has no contract. Under #16's binding
  rules the missing bar makes the exit UNKNOWN.
- The `universe_snapshot` and `corporate_action_revision` tables are
  Deferred. A file-only research run does not need either table: the run's
  universe stage is in its canonical document, and the corporate-action
  file is pinned by hash.

### 5.2 What each D6 answer needs

- **Accepted as a labelled limitation.**
  - Data: currently listed securities only.
  - Code: none.
  - Consequence: absolute forward returns are biased upwards, since stocks
    that later disappeared are absent. Benchmarks drawn from the same
    universe share the bias, so differences are less affected than levels;
    that is an argument, not a measurement. The result cannot support
    `approved` (#16, D6).
- **Required.**
  - Data: delisted securities with bars on the three bases, corporate
    actions, membership and identifiers, plus listing and delisting dates
    and the final value (question 2 of 2.8).
  - Code, each under its own issue: listing and delisting dates in the
    instrument contract, a universe rule and reason code for "not listed at
    the cutoff", D4's exit rule for a delisting during a trade, and the
    reference case #16 already lists.
- **Observation.** D6 ties two questions together: whether delisted
  securities are in the data, and whether the two Deferred tables are
  built. The first decides the bias; the second is storage and is not
  needed for a file-only run. They can be answered separately.

## 6. Order of the owner's decisions

1. Whether the pending answer has arrived, and whether it changes the first
   setup (#16, "Status").
2. D5's statistic, `delta`, alpha, power, `rho`, the sizing rule and
   `T_max` (section 3), and benchmark (v) (section 4).
3. D6: limitation or requirement (section 5). It sets question 2 of the
   vendor list.
4. D2: the vendor answers (2.8), the share-unit option (2.2), the readiness
   rule (2.7), the span (3.4) and the purchase-list wording (2.6).
5. The four engine decisions of the assessment's third work item, before
   sub-issue (a). "A minute with no trade" meets the vendor's answer to
   question 7.

## 7. Method and limits

- Read at `db588c2`: #16 (body, 0 comments), the assessment, design 02, 03,
  05 and 06, the ADR Deferred list, and the cited lines of `types.py`,
  `funnel.py`, `reclaim.py`, `aggregation.py`, `session_calendar.py`,
  `market_data.py` and `reporting/model.py`.
- Two scratch scripts, run with `uv run --frozen --offline python`:
  `power.py` (stdlib `statistics.NormalDist`, no `swing` import) for every
  table of sections 2.6 and 3, and `delisted.py` (the engine under the
  shipped setup file) for the table of 5.1. Their output is quoted in the
  worklog entry; the scratchpad is wiped between sessions.
- **Not checked.**
  - No vendor's coverage, price or licence. Section 2.8 is a list of
    questions, not answers.
  - The dates of sector-taxonomy and proxy-fund changes.
  - `sigma`, `rho` and the signal rate, which only real history gives.
  - The re-based revisions of 2.2 on a synthetic split.
  - How often a liquid stock has a minute without a trade.
- One author and one model family wrote this, the same family that wrote
  most of the engine. Nothing here ran on real data.
