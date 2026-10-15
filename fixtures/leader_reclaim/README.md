# `leader_reclaim` fixtures

The synthetic dataset of `setups/leader_reclaim_v1.json` (issue #42, design
[07](../../docs/design/07-leader-reclaim.md)): six stocks in one sector `T`, its
proxy, the benchmark and the two market instruments, 250 daily sessions up to the
cutoff `d` = 2026-08-13, and the minutes of the reclaim session 2026-08-14 for the
two watchlist rows. Every value below was derived by hand before
`scripts/generate_leader_reclaim_fixtures.py` existed; the generator writes the
tree from these parameters (`test_leader_reclaim_fixture.py` is its drift check,
and the expected values are pinned there and in `test_cli_demo.py`). The ids are
masked: none is a real ticker. `fixtures/demo` is a different dataset and stays
untouched.

## Expected values (hand table)

A daily bar not given in full is O = C, H = C + 1, L = C − 1 on 1,000,000
shares; the raw, split-adjusted and total-return files are equal (no split, no
dividend on any instrument here). Sessions 1–250 are i = 0…249; `d` is i = 249.
Every value is eight-decimal text at the contract boundary (decimal-v1).

| Id | Series | Expected at `d` (2026-08-13) |
|---|---|---|
| `MKT-IDX` | C = 400 + i | close 649.00000000; EMA50 649 − (50 − 1)/2 = 624.50000000 (a linear series lags (n − 1)/2 steps); 649 > 624.50: the index leg passes |
| `MKT-VOL` | C = 15.50 on every session, volume 0 | close 15.50000000 < 17.00000000: the volatility leg passes |
| `BENCH`, `PROXY-T` | C = 100 | R20 0 for both, so sector `T`'s RS20 is 0.00000000, not above the reference 0.00000000: FAIL `sector_rs_not_positive`, and each member's stage 1 is context FAIL `sector_not_selected`; breadth 4/5 = 0.80000000 (only `LR-2` closes at or below its SMA50) |
| `LR-1` | 249 × 100, then O 128.50 H 131 L 128 C 130 on 3,000,000 | R60 130/100 − 1 = 0.30000000; EMA50 (2·130 + 49·100)/51 = 5160/51 = 101.17647059 < 130: stage 2 PASS; P = max H20 = 131.00000000, boundary = min L20 = 99.00000000, ATR20 = (19·2 + 31)/20 = 69/20 = 3.45000000, ε = 0.1·3.45 = 0.34500000; context: pivot distance (131 − 130)/131 = 0.00763359, base width (131 − 99)/130 = 32/130 = 0.24615385 > 0.12 (stage 3 context FAIL `base_too_wide`), EMA9 (2·130 + 8·100)/10 = 106, distance 130/106 − 1 = 24/106 = 0.22641509, RVOL50 3,000,000/1,000,000 = 3.00000000 |
| `LR-2` | C = 100 + i for i = 0…248, then 317.90 | R60 317.90/289 − 1 = 0.10000000; EMA50 (2·317.90 + 49·323.50)/51 = 16487.3/51 = 323.28039216 ≥ 317.90: stage 2 FAIL `trend_close_not_above_ema`, stage 5 FAIL `prior_stage_failed`; SMA50 (300 + … + 348 + 317.90)/50 = 16193.9/50 = 323.87800000 |
| `LR-3` | 249 × 100, then O 101 H 106 L 100.50 C 105 | R60 0.05000000; EMA50 (2·105 + 49·100)/51 = 5110/51 = 100.19607843 < 105: stage 2 PASS; P 106.00000000, boundary 99.00000000, ATR20 (19·2 + 6)/20 = 44/20 = 2.20000000, ε 0.22000000 |
| `LR-4` | 249 × 100, then 104 | R60 0.04000000, EMA50 5108/51 = 100.15686275: position 4 of a cut of 3, FAIL `leader_below_cut`, not promoted over `LR-2` (members are ranked before the trend leg) |
| `LR-5` | 249 × 100, then 102 | R60 0.02000000: position 5, FAIL `leader_below_cut` |
| `LR-X` | 249 × 100, then 150; sector `T`, no `nasdaq-100` binding | R60 0.50000000 would rank first; universe FAIL `universe_not_index_member`, never ranked |

- **Universe.** `LR-1` to `LR-5` pass (`common_stock`, a `nasdaq-100` binding
  valid and known at the cutoff, raw close ≥ 5, median dollar volume ≥ 0, 250
  sessions on all three bases). `BENCH`, `PROXY-T`, `MKT-IDX` and `MKT-VOL` are
  `etf` rows: FAIL `universe_instrument_type_excluded`, never ranked.
- **Leaders.** `PROXY-T`'s R60 is 0, so each relative return is the stock's
  own R60; the order is `LR-1`, `LR-2`, `LR-3`, `LR-4`, `LR-5` and the cut is 3.
- **Watchlist** (`canonical-output-v2`, relative return descending): 1. `LR-1`
  0.30000000, pivot 131.00000000, boundary 99.00000000, ε 0.34500000; 2. `LR-3`
  0.05000000, pivot 106.00000000, boundary 99.00000000, ε 0.22000000; both
  expire at the next close, 2026-08-14T20:00:00.000000Z. `LR-1` is listed
  although its stages 1 and 3 are context FAIL.
- **Market**, on every stage-5 evaluation: `market_index_close` 649.00000000,
  `market_index_ema_50` 624.50000000, `volatility_close` 15.50000000, the
  threshold `max_volatility_close` 17.00000000.

### Stage 6 on 2026-08-14 (raw minutes, every minute of an interval alike)

`LR-1`'s band is P ± ε = 131.345 / 130.655. Each minute's open equals its close.

| Interval | Every minute | 30-minute close | State |
|---|---|---|---|
| 1, 13:30–14:00Z | H 131.70, L 131.30, C 131.50, 1,000 shares | 131.50 > 131.345 | above |
| 2, 14:00–14:30Z | H 130.80, L 130.20, C 130.50, 2,000 shares | 130.50 < 130.655 | lost |
| 3, 14:30–15:00Z | H 131.60, L 131.20, C 131.40, 1,000 shares | 131.40 > 131.345 | reclaimed: the one event |
| 4–13, 15:00–20:00Z | as interval 3; the 15:00Z minute's low is 129.00 | not read: the walk ends at reclaimed | |

- **`LR-1`'s event** at the end of interval 3: `event_time`
  2026-08-14T15:00:00.000000Z, close 131.40000000. Beside it: session low
  130.20000000 (the 129.00 of interval 4 comes after the trigger), `d`'s low
  128.00000000, and the session VWAP (131.50 × 30,000 + 130.50 × 60,000 +
  131.40 × 30,000) / 120,000 = 15,717,000 / 120,000 = 130.97500000 (each
  minute's (H + L + C)/3 equals its close).
- **`LR-3`**: every minute H 105.20, L 104.80, C 105.00 on 1,000 shares, below
  P + ε = 106.22, so no interval goes above: 13 bars, no event, EXPIRED
  `session_ended`.

## Sessions, cutoffs and receipt

`sessions.csv` lists the 251 NYSE sessions from 2025-08-15 to 2026-08-14, the
first 251 of the demo fixture's hand list (the same holidays and the 13:00 early
closes 2025-11-28 and 2025-12-24); `calendars/nyse-v1.json` reproduces them
(measured 2026-10-15: session 250 is 2026-08-13, session 251 is 2026-08-14, both
13:30–20:00Z). A daily bar spans its session's open to close.

- Daily cutoff `suggested_as_of` 2026-08-13T20:20:00.000000Z; stage-6 cutoff
  `suggested_reclaim_as_of` 2026-08-14T20:05:00.000000Z (`fixture.cutoff`).
- Every bar is received 5 s and ready 60 s after its interval end, except
  `MKT-VOL`'s daily bars: received 15 min 5 s and ready 16 min after the close
  (20:16Z on `d`), as a VIX close is published about 16:15 ET. A raw object is
  received and ready when its last row is ready; the reference files on
  2025-08-14 12:00Z. Nothing is backdated, and nothing is ready after the
  cutoffs that read it.

## Instruments, memberships and files

Exchange `SYNX`, feed and source `fixture`, mapping version `fixture-v1`, as in
the demo. `BENCH` keeps the demo's instrument and identifier rows (`etf`,
`Synthetic Benchmark Trust`, symbol `BNCH`), so one database can hold both
datasets; its bars differ from the demo's (100 against 400 + 0.20 i) at the
same receipt instants, so such a database stores two revisions of each `BENCH`
bar, and a run reads the objects its own manifest names from the archive by
hash. Every other symbol is its id.

| Id | Type | Role |
|---|---|---|
| `BENCH` | `etf` | benchmark |
| `PROXY-T` | `etf` | proxy of sector `T` |
| `MKT-IDX` | `etf` | the market gate's index (`fixture.market_instruments.index`) |
| `MKT-VOL` | `etf` | the market gate's volatility index (`fixture.market_instruments.volatility`) |
| `LR-1` … `LR-5`, `LR-X` | `common_stock` | sector `T` from 2025-01-01, open |

- `instruments/index_membership.csv` binds `LR-1` to `LR-5` to `nasdaq-100`
  from 2025-01-01T00:00:00Z, open, known since then; `LR-X` has no binding.
- `bars/daily/<id>.<basis>.csv`: 250 rows each; `bars/minute/LR-1.2026-08-14.csv`
  and `bars/minute/LR-3.2026-08-14.csv`: 390 raw minutes each, 13:30–20:00Z.
- `corporate_actions.csv` (data-only, hashed into the run configuration): one
  0.25 cash dividend of `LR-Z`, an id outside the dataset, ex 2026-07-30, known
  2026-07-15T21:00:00Z. It moves no series here: `funnel.corporate_action_status`
  reads only the splits of the instrument it evaluates, so an id outside the
  dataset, and a dividend, change no status; a header-only file is refused, and
  without a corporate-action source stage 5 is UNKNOWN for every stock.
- `text/note-0001.md` and `text/note-0001.claim.json`: one owner note about
  `LR-1`, published 2026-08-14T01:10:00Z and received at 01:12Z, and its
  prepared claim `about three times` (evidence offsets 84 to 101), received at
  01:13Z; source `lr-owner-notes`, display permitted, no model transmission.
  The manifest requires a text slice; the note has zero weight.
