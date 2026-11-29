# `momentum_breakout` fixtures

The synthetic dataset of `setups/momentum_breakout_v1.json` (design
[08](../../docs/design/08-momentum-breakout.md)): eight stocks in one sector `T`,
its proxy and the benchmark, 260 daily sessions up to the cutoff `d` =
2026-08-27, and the next session 2026-08-28 listed for the expiry. Every value
below was derived by hand before `scripts/generate_momentum_breakout_fixtures.py`
existed; the generator writes the tree from these parameters
(`test_momentum_breakout_fixture.py` is its drift check, and the expected values
are pinned there and in `test_cli_demo.py`). The ids are masked: none is a real
ticker. `fixtures/demo` and `fixtures/leader_reclaim` are other datasets and
stay untouched.

## Expected values (hand table)

`k` counts sessions back from `d` (`k` 0 is `d`, session 260; `k` 259 is
2025-08-15). Every bar has O = C on 1,000,000 shares, and the raw,
split-adjusted and total-return files are equal (no split, no dividend on any
instrument here). Every value is eight-decimal text at the contract boundary
(decimal-v1).

The series `S(X)`, flat between few changes so that each window's value is a
short formula; part 4 closes at 137.20, so no close or average a report shows
equals the trigger 137.50 or the stop 136.50:

| `k` | Sessions | C | H | L |
|---|---|---|---|---|
| 50 … 259 | 2025-08-15 … 2026-06-16 | X | X + 1 | X − 1 |
| 20 … 49 | 2026-06-17 … 2026-07-30 | 130 | 131 | 129 |
| 15 … 19, base part 1 | 2026-07-31 … 2026-08-06 | 134 | 136 | 132 |
| 10 … 14, base part 2 | 2026-08-07 … 2026-08-13 | 135 | 136.50 | 133.50 |
| 5 … 9, base part 3 | 2026-08-14 … 2026-08-20 | 136 | 137 | 135 |
| 0 … 4, base part 4 | 2026-08-21 … 2026-08-27 | 137.20 | 137.50 | 136.50 |

| Id | Series | Ends at |
|---|---|---|
| `BENCH`, `PROXY-T` | C = 100, H 101, L 99 on every session | `etf`: universe FAIL `universe_instrument_type_excluded` |
| `MB-1` | `S(100)` | every step PASS; the watchlist's second row |
| `MB-2` | `S(95)` | every step PASS; the watchlist's first row |
| `MB-3` | `S(110)` | move FAIL `move_below_min` |
| `MB-4` | `S(100)`, part 3's L 133 | base FAIL `lows_not_higher` |
| `MB-5` | `S(100)`, part 4 C 136, H 136.50, L 135.50 | base FAIL `close_not_above_average` |
| `MB-6` | `S(100)`, `k` 19's H 145 (2026-07-31) | stage 5 FAIL `stop_wider_than_adr` |
| `MB-7` | `S(100)`, no bar at `k` 30 (2026-07-16) on any basis | move UNKNOWN `bars_missing` |
| `MB-X` | `S(100)`, sector `T`, no `nasdaq-100` binding | universe FAIL `universe_not_index_member` |

### `MB-1`, the reference

- **Universe.** Raw close 137.20 ≥ 5; median dollar volume over 20 sessions:
  five closes each of 134, 135, 136, 137.20, so (135 + 136) / 2 × 1,000,000 =
  135500000.00000000 ≥ 0; 260 sessions on all three bases ≥ 250.
- **Move** (`largest_rise_60`, `k` 0 … 59). The lowest low is 99 (`k` 50 … 59)
  and the highest later high 137.50: 137.5 / 99 − 1 = 38.5 / 99 = 0.38888889
  ≥ 0.30. PASS.
- **Base** (`k` 0 … 19). Width (137.50 − 132) / 137.20 = 5.5 / 137.2 =
  0.04008746 ≤ 0.12. True ranges, `k` 19 down to 0 (the close before `k` 19 is 130):
  `k` 19 max(4, |136 − 130|, |132 − 130|) = 6; `k` 18 … 15 4 each; `k` 14
  max(3, |136.5 − 134|, |133.5 − 134|) = 3; `k` 13 … 10 3 each; `k` 9
  max(2, |137 − 135|, 0) = 2; `k` 8 … 5 2 each; `k` 4 max(1, |137.5 − 136|,
  |136.5 − 136|) = 1.5; `k` 3 … 0 max(1, |137.5 − 137.2|, |136.5 − 137.2|) = 1
  each. ATR20 = (6 + 16 + 3 + 12 + 2 + 8 +
  1.5 + 4) / 20 = 52.5 / 20 = 2.62500000; ATR5 = (1.5 + 4) / 5 = 1.10000000;
  ratio 1.1 / 2.625 = 0.41904762 ≤ 0.75. The parts' lowest lows 132 < 133.50
  < 135 < 136.50: `higher_lows_4` 1. SMA10 = (5 · 136 + 5 · 137.20) / 10 =
  136.60000000 and SMA20 = (134 + 135 + 136 + 137.20) / 4 = 135.55000000,
  both below the close 137.20; SMA10 rises as 137.20 > 135, the close 10
  sessions earlier, and SMA20 as 137.20 > 130 (`k = 1`, design 08). The volume ratio 5 / 20 is
  1.00000000, recorded, never compared. PASS.
- **Stage 5.** Trigger `P` = the base's highest high 137.50000000; stop `S` =
  `d`'s low 136.50000000; stop width (137.5 − 136.5) / 137.5 = 0.00727273.
  ADR20 = (5 · 4/132 + 5 · 3/133.5 + 5 · 2/135 + 5 · 1/136.5) / 20 = (1/33 +
  2/89 + 2/135 + 2/273) / 4 = 0.01872894; 0 < 0.00727273 ≤ 0.01872894. The
  ranking return over 60 sessions 137.20 / 100 − 1 = 0.37200000. Beside them: the
  boundary 132.00000000, ATR20 2.62500000, ε 0.1 · 2.625 = 0.26250000, the
  pivot distance (137.5 − 137.2) / 137.5 = 0.00218182 (recorded, never
  compared), the split check resolved with 0 splits. PASS.

### The others, by difference from `MB-1`

- **`MB-2`.** Move 137.5 / 94 − 1 = 43.5 / 94 = 0.46276596; ranking return
  137.2 / 95 − 1 = 42.2 / 95 = 0.44421053; every other value as `MB-1`'s.
- **`MB-3`.** Move 137.5 / 109 − 1 = 28.5 / 109 = 0.26146789 < 0.30: FAIL
  `move_below_min`. The base as `MB-1`'s (PASS); stage 5 FAIL
  `prior_stage_failed`.
- **`MB-4`.** Part 3's true ranges: `k` 9 max(4, 2, 2) = 4, `k` 8 … 5 max(4,
  1, 3) = 4, so ATR20 (52.5 − 10 + 20) / 20 = 3.12500000 and the ratio
  1.1 / 3.125 = 0.35200000; the width as `MB-1`'s (the lowest low stays 132).
  The parts' lows 132, 133.50, 133, 136.50: 133 is not above 133.50, FAIL
  `lows_not_higher`; stage 5 FAIL `prior_stage_failed`.
- **`MB-5`.** Move 137 / 99 − 1 = 38 / 99 = 0.38383838 (the highest high is
  part 3's 137). Width (137 − 132) / 136 = 0.03676471; `k` 4 … 0 true range 1
  each, so ATR5 1.00000000, ATR20 (47 + 5) / 20 = 2.60000000, ratio
  0.38461538; lows 132 < 133.50 < 135 < 135.50. SMA10 = (5 · 136 + 5 · 136) /
  10 = 136.00000000: the close 136 is not strictly above it, FAIL
  `close_not_above_average` (SMA20 135.25000000; both averages rise). Stage 5
  FAIL `prior_stage_failed`.
- **`MB-6`.** Move 145 / 99 − 1 = 46 / 99 = 0.46464646. Width (145 − 132) /
  137.20 = 0.09475219; `k` 19's true range max(13, 15, 2) = 15, so ATR20 (52.5 + 9) /
  20 = 3.07500000 and the ratio 1.1 / 3.075 = 0.35772358; lows and averages as
  `MB-1`'s: PASS. Stage 5: `P` 145.00000000, `S` 136.50000000, stop width
  8.5 / 145 = 0.05862069; ADR20 = (13/132 + 4 · 4/132 + 10/89 + 10/135 +
  10/273) / 20 = (29/132 + 10/89 + 10/135 + 10/273) / 20 = 0.02213803;
  0.05862069 > 0.02213803: FAIL `stop_wider_than_adr`.
- **`MB-7`.** 259 sessions on all three bases ≥ 250, and no gap in the last 20:
  the universe passes. The move's 60 sessions hold the gap: UNKNOWN
  `bars_missing`, `largest_rise_60` missing. The base's windows reach `k` 20 at
  most: PASS as `MB-1`'s. Stage 5 UNKNOWN `prior_stage_unknown`; its 60-session
  return is missing too.
- **`MB-X`.** Universe FAIL `universe_not_index_member`; no other stage.
- **Context.** `BENCH` and `PROXY-T` are flat, so sector `T`'s RS20 is
  0.00000000, not above 0: FAIL `sector_rs_not_positive`, and each member's
  stage 1 is context FAIL `sector_not_selected`. Stage 4 is recorded as context
  and not derived here.

### The run

- **Gate funnel** (`move_and_base`; the two `etf` rows reach no step):

| Step | Reached | Passed | Failed | Unknown |
|---|---|---|---|---|
| universe | 8 | 7 | 1 (`MB-X`) | 0 |
| move | 7 | 5 | 1 (`MB-3`) | 1 (`MB-7`) |
| base | 5 | 3 | 2 (`MB-4`, `MB-5`) | 0 |
| stage 5 | 3 | 2 | 1 (`MB-6`) | 0 |

  The stages it names as context: sector, accumulation.
- **Watchlist** (`canonical-output-v3`, the 60-session return descending,
  then id): 1. `MB-2` 0.44421053; 2. `MB-1` 0.37200000; each with trigger
  137.50000000 and stop 136.50000000, expiring at the next close,
  2026-08-28T20:00:00.000000Z. Nothing beyond the limit of 20.
- **Gain ranks** over the seven universe members (total return over each
  window, highest first, then id):
  - 20 sessions (the close at `k` 20 is 130): 7.2/130 = 0.05538462 for `MB-1`,
    `MB-2`, `MB-3`, `MB-4`, `MB-6`, `MB-7`, ranked 1 to 6 in that order;
    `MB-5` 6/130 = 0.04615385, rank 7.
  - 60 and 120 sessions (the close at `k` 60 and `k` 120 is X): `MB-2`
    0.44421053 (1), `MB-1` 0.37200000 (2), `MB-4` 0.37200000 (3), `MB-6`
    0.37200000 (4), `MB-5` 0.36000000 (5), `MB-3` 27.2/110 = 0.24727273 (6);
    `MB-7`'s window holds its gap: unknown, counted, not ranked.

## Sessions, cutoffs and receipt

`sessions.csv` lists the 261 NYSE sessions from 2025-08-15 to 2026-08-28, the
demo fixture's whole hand list (the same holidays and the 13:00 early closes
2025-11-28 and 2025-12-24); `calendars/nyse-v1.json` reproduces them.
`d` 2026-08-27 and the next session 2026-08-28 are both
13:30–20:00Z. A daily bar spans its session's open to close; no bar exists for
2026-08-28.

- Daily cutoff `suggested_as_of` 2026-08-27T20:05:00.000000Z. The setup has no
  stage 6, so a run is daily-only and reads no `suggested_reclaim_as_of`; the
  manifest requires one, 2026-08-28T20:05:00.000000Z.
- Every bar is received 5 s and ready 60 s after its interval end; a raw object
  is received and ready when its last row is ready; the reference files on
  2025-08-14 12:00Z. Nothing is backdated, and nothing is ready after the
  cutoff that reads it.

## Instruments, memberships and files

Exchange `SYNX`, feed and source `fixture`, mapping version `fixture-v1`, as in
the demo. `BENCH` keeps the demo's instrument and identifier rows (`etf`,
`Synthetic Benchmark Trust`, symbol `BNCH`) and `PROXY-T` the leader_reclaim
dataset's. Both carry the leader_reclaim dataset's bars at the same receipt
instants on their 250 shared sessions, so one database can hold all three
datasets, with two revisions of each `BENCH` bar against the demo's. Every
other symbol is its id.

| Id | Type | Role |
|---|---|---|
| `BENCH` | `etf` | benchmark |
| `PROXY-T` | `etf` | proxy of sector `T` |
| `MB-1` … `MB-7`, `MB-X` | `common_stock` | sector `T` from 2025-01-01, open |

- `instruments/index_membership.csv` binds `MB-1` to `MB-7` to `nasdaq-100`
  from 2025-01-01T00:00:00Z, open, known since then; `MB-X` has no binding.
- `bars/daily/<id>.<basis>.csv`: 260 rows each, `MB-7`'s 259.
- `corporate_actions.csv` (data-only, hashed into the run configuration): one
  0.25 cash dividend of `MB-Z`, an id outside the dataset, ex 2026-08-13, known
  2026-07-29T21:00:00Z. It moves no series here; a header-only file is refused,
  and without a corporate-action source stage 5 is UNKNOWN for every stock.
- `text/note-0001.md` and `text/note-0001.claim.json`: one owner note about
  `MB-1`, published 2026-08-27T12:00:00Z and received at 12:02Z, and its
  prepared claim `about four weeks`, received at 12:03Z, both before the
  cutoff; source `mb-owner-notes`, display permitted, no model transmission.
  The manifest requires a text slice; the note has zero weight and names no
  level.
