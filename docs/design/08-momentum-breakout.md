# `momentum_breakout`

## Status and source

- The second setup: a momentum breakout as Kristjan Kullamägi (Qullamaggie)
  describes it on his own site. `setups/momentum_breakout_v1.json` (dataset
  `fixtures/momentum_breakout/`) is at status `hypothesis`; nothing here is a
  verified edge.
- Sources, his own pages only, read 2026-11-15 and 2026-11-16: **S2**
  <https://qullamaggie.com/my-3-timeless-setups-that-have-made-me-tens-of-millions/>
  (posted 2021-01-08, its "Breakouts" section and his replies under it) and
  **S3** <https://qullamaggie.com/faq/>. His videos, his X posts and
  third-party summaries are no source here.
- **Ours** marks a rule or number not on his pages. Not on them: a minimum
  ADR, a dollar-volume or price floor, the type of average, a market filter
  with a number; each is ours or absent, tagged in the setup file's approval note.

## Rules

Each M9 issue updates the rows it computes.

| Rule | His words | What `calculation/` and `setups/` compute today | Verdict |
|---|---|---|---|
| R1 gain rank | "Scan for the 1 or 2% of stocks that are up the most over these 3 timeframes": 1, 3 and 6 months (S2) | under `move_and_base`, the gain rank over each of `ranking.gain_rank_windows` on every universe member, gating nothing; the ranking window's total return orders the rows | partial: no gate on the rank |
| R2 prior move | "A big move higher sometime in the past 1-3 months." "This move can be anywhere from 30-100%+ and usually lasts a few days to a few weeks." (S2) | stage 2 under `move_and_base`: `largest_rise` over `leader.move_window` sessions at least `leader.min_move` | present; the minimum his (0.30), the window ours (60) |
| R7 liquidity | dollar volume is his measure; no number (S2, a reply) | the 20-session median raw dollar volume against the setup's floor | present; the floor is ours |
| R8 ADR | the mean of `H/L` over 20 sessions, minus 1, in percent (S3) | `average_daily_range`, the same formula as a fraction | present |
| R11 shape | "An orderly pullback and consolidation with higher lows and tightening range in the consolidation phase." (S2) | stage 3 under `move_and_base`: the width and the ATR ratio against the maxima, then `higher_lows` in `consolidation.higher_low_parts` parts; the volume ratio recorded, never compared | present; "tightening" read as the ATR ratio (ours) |
| R12 length | "The consolidation phase is usually 2 weeks to 2 months." (S2) | one fixed window (20) | partial |
| R13 averages | "During the consolidation the stock price "surfs" the rising 10- and 20-day." (S2); the type is not stated | stage 3 under `move_and_base`: `d`'s close above each SMA of `consolidation.trend_windows`, each rising over `consolidation.trend_lag` sessions | present; simple averages ours |
| R19 daily entry | "You don't even have to use any intraday chart, just look at the daily chart" "and enter when the stock is starting to break out." (S2) | the trigger: the base's highest high `P`, frozen at stage 5 (ours); `calculation/trade.py` enters on the session after `d` when its high is above `P`, at `P` or at the open above it | present; one session and the open above `P` ours |
| R24, R25 stop | "Stop is always lows of the day and stop should not be wider than the ATR or ADR of the stock" (S2) | the stop `S`, `d`'s low, frozen at stage 5; a width `(P − S) / P` at or below 0 or above the ADR over `setup.adr_window` gives no signal; `calculation/trade.py` stops the entry session at `S` when its low is at or below `S`, and each later session at the open when it opens at or below the stop, else at the stop; after the sale the stop is the entry price | present |
| R26, R29 partial sale | "You should sell 1/3 to 1/2 of the position after 3-5 days, and then move the stop to break even." (S2) | `trade_outcomes`: `setup.sale_fraction` sold at the close of session `setup.sale_session`, the entry session the first, then the stop at the entry price | present; the count from the entry session and one fraction ours |
| R30, R31 trail | "The rest of the position should be trailed with the 10- or the 20-day moving average." "You wait for the first CLOSE below the 10- day." (S2) | `trade_outcomes`: from the sale's close on, the first close strictly below the simple average of `setup.trail_window` raw closes takes the rest out at the next session's open | present; the simple average and the next open ours |
| R34 target | none; moves of "10-20x+ your initial risk" are a description (S2) | none | nothing to add |
| R35 to R39 size | at most 30% of the account in one stock overnight, most positions 10-20% (S2); risk "usually 0.25-1%" (S2), "Most of the time 0.3-0.5%" (S3) | the setup file's `sizing` section: a nominal account of 100,000 USD, a risk of 0.005 per trade, at most 0.2 in one position; read by no stage | numbers present; the computation later |
| R44 to R46 market | breakouts "in bullish markets", "Fewer or no trades" otherwise (S2, replies); no number | `leader_reclaim`'s market gate, Fuat's numbers | no rule of his to code |

## The owner's method (2026-11-16)

- Entry on daily bars: the evening names a trigger, and the next session
  that trades through it is the entry.
- The stop is the low of the session before the entry; there is no target.
- At the third session's close half is sold and the stop moves to the entry
  price; the rest leaves at the first close below the 10-session average.

Working assumptions told to the owner: a stop wider than the ADR gives no
signal; a session that shows both the entry and the stop counts as stopped;
the average is simple.

## Features

Pure functions in `calculation/features.py` under decimal-v1, unquantized as
their neighbours are, `None` where a value is undefined.

- **Largest rise** (`largest_rise`, R2): over a window's bars, oldest first,
  the largest `H_j / L_i − 1` whose low's session `i` comes strictly before
  the high's session `j`, with both sessions. Rises compare at their
  eight-decimal values; a tie goes to the later high, then the later low.
  Fewer than two bars, or a zero low a rise divides by, give `None`.
- **Rising average** (`rising_average`, R13): `SMA_n` at `d` strictly above
  `SMA_n` `k` sessions earlier, at eight decimals, from exactly `n + k`
  closes. `k = 1` (ours): `SMA_n` then rises when `C_d` is above the close
  `n` sessions earlier, unless the two averages meet at eight decimals.
- **Higher lows** (`higher_lows`, R11, ours): a window cut into `m ≥ 2`
  consecutive parts of equal length, each part's lowest low strictly above
  the part's before it.
- **Gain rank** (`gain_ranks`, R1): each universe member with a known return
  ranked from 1, highest first, then instrument id, at eight decimals; a
  member whose return is unknown is counted, never ranked (ours).
