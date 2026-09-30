# Local demo fixtures

The fixed-scope synthetic dataset of
[`docs/design/06-mvp-scope.md`](../../docs/design/06-mvp-scope.md): 12
synthetic stocks, two sector proxies, one benchmark, 260 daily sessions up to
the demo cutoff plus the following session, minute bars for one regular and one
13:00 early-close session, one original note and one prepared raw claim.
Everything is written by `scripts/generate_demo_fixtures.py` from the
parameters below, with `Decimal` and `int` arithmetic only;
`tests/reference/test_demo_fixture_generator.py` is the drift check that the
checked-in tree equals the generator's output (the values themselves are pinned
by hand in the reference tests). No provider, model or network is involved; the
data is synthetic and every time in it is explicitly simulated. Load it after
`swing db upgrade` as
[Loading the demo dataset](../../docs/development.md#loading-the-demo-dataset)
shows.

## Sessions

`sessions.csv` lists the 261 sessions the data covers: the NYSE trading days
from 2025-08-15 to 2026-08-27 (260 sessions, index 0 to 259; the cutoff `d` is
index 259) and the following session 2026-08-28 (index 260). Holidays inside
the window: 2025-09-01, 2025-11-27, 2025-12-25, 2026-01-01, 2026-01-19,
2026-02-16, 2026-04-03, 2026-05-25, 2026-06-19 and 2026-07-03; 13:00 early
closes: 2025-11-28 and 2025-12-24 (the 2026 dates from
[NYSE hours and calendars](https://www.nyse.com/trade/hours-calendars),
accessed 2026-09-10, which lists 2026–2028 only; the 2025 dates from that year's
published schedule). UTC offsets are written by hand from the US daylight-saving
rule: −04:00 up to 2025-10-31, −05:00 from 2025-11-03 to 2026-03-06, −04:00
from 2026-03-09. A regular session is 13:30–20:00Z in EDT and 14:30–21:00Z in
EST; an early close ends at 18:00Z. This list is the fixture's own and is not
loaded into `market_session`. `parse_session_file` reads it into
`SessionWindow` values for the engine tests. A run takes its sessions from
`calendars/nyse-v1.json` over the dataset's coverage, which reproduces this
list row for row (`test_session_calendar_v1_contract.py`); the replay record
pins the calendar and `corporate_actions.csv` by content hash, and the demo
archives both, not this file.

Suggested demo cutoff: `as_of = 2026-08-27T20:05:00Z` (five minutes after the
close of `d`), recorded under `fixture.cutoff` in the manifest. The same block
records the stage-6 cutoff `suggested_reclaim_as_of = 2026-08-28T20:05:00Z`
(five minutes after the close of the following session), and
`fixture.corporate_actions_file` names `corporate_actions.csv` the way
`fixture.sessions_file` names the session list; `swing demo` reads both cutoffs
from there and does not read the session list. The `fixture` block is outside
the hashed fields, so neither changes the manifest hash.

## Simulated receipt and readiness

Every bar row carries `received_at = interval_end + 5 s` and
`ready_at = interval_end + 60 s` (the 60-second completion wait of design 03).
The 2026-08-28 session closes at 20:00:00Z, so stage 6 treats its data as
complete at 20:01:00Z, the instant its last minutes are ready.
A raw object is received and ready when its last row is ready; reference files
on 2025-08-14 12:00Z; the note on 2026-08-28 01:12Z and the claim one minute
later. Nothing is backdated: the rows of the following session are ready only on
2026-08-28, after the cutoff, and the correction file is received at
2026-08-28 06:00Z. Ingestion enforces the relation the generator keeps: a row
received or ready after the raw object that carries it rejects the file, and a
closed bar is never ready before its interval ends.

## Instruments

Sector `SYN-A` has ten stocks and proxy `SECT-A`; sector `SYN-B` two stocks and
proxy `SECT-B`; `BENCH` is the benchmark. Symbols and issuers are synthetic
(`instruments/`, exchange `SYNX`, mapping version `fixture-v1`). "Arithmetic"
means `close_n = close_0 + n·step`, `open_n = close_n − step`,
`high = close + a`, `low = close − a`, constant volume: every return, moving
average, ATR and dollar volume then has an exact closed form, and
`tests/reference/test_fixture_reference_examples.py` records those values.

| Instrument | Symbol | Role | Series |
|---|---|---|---|
| `BENCH` | `BNCH` | benchmark | arithmetic 400.00, +0.20, a 2.00, V 10,000,000 |
| `SECT-A` | `XSA` | proxy of `SYN-A` (RS20 > 0) | arithmetic 50.00, +0.10, a 0.50, V 5,000,000 |
| `SECT-B` | `XSB` | proxy of `SYN-B` (RS20 < 0) | arithmetic 80.00, −0.05, a 0.40, V 5,000,000 |
| `SYN-A1` | `ALFA` | reclaim candidate: passes stages 1–5; above → lost → reclaimed on 2026-08-28 | arithmetic 40.00, +0.25, a 1.00 to index 239; base 99.00/98.00 alternating (a 1.00, V 1,000,000) then 99.20, 99.30, 99.40, 99.50, 99.60 (a 0.40, V 700,000) |
| `SYN-A2` | `BRVO` | second candidate: passes stages 1–5; first breakout only, no event | arithmetic 60.00, +0.20, a 1.20 to 239; base 108.00/107.00 (a 1.20) then 108.40 … 109.20 (a 0.50, V 600,000) |
| `SYN-A3` | `CHAR` | closed form; fails stage 3 (ATR5/ATR20 = 1) | arithmetic 100.00, +0.10, a 1.00, V 1,000,000 |
| `SYN-A4` | `DELT` | passes stage 3, fails stage 4 | arithmetic 50.00, +0.10, a 1.00 to 239; then up +0.30 at V 600,000 / down −0.10 at V 1,800,000 alternating (a 1.00), then D, U, D, U, D at V 400,000 (a 0.40) |
| `SYN-A5` | `ECHO` | closed form, declining; fails stage 2 | arithmetic 90.00, −0.10, a 0.60, V 1,000,000 |
| `SYN-A6` | `FOXT` | 2-for-1 split effective 2026-03-23 (index 150) | split-adjusted arithmetic 30.00, +0.05, a 0.30, V 1,000,000; raw before the split = prices × 2, volume 500,000 |
| `SYN-A7` | `GOLF` | cash dividend 0.50, ex-date 2026-06-04 (index 201), prior close 50.00 | split-adjusted arithmetic 40.00, +0.05, a 0.40, V 1,000,000; total return before the ex-date = prices × 0.99 (four decimals) |
| `SYN-A8` | `HOTL` | data gap: 2026-08-14 (index 250) absent | arithmetic 40.00, +0.05, a 0.40, V 1,000,000, 259 rows |
| `SYN-A9` | `INDI` | closed form; fails stage 3 | arithmetic 80.00, +0.10, a 0.80, V 1,000,000 |
| `SYN-A10` | `JULI` | closed form; fails stage 3 | arithmetic 120.00, +0.15, a 1.20, V 1,000,000 |
| `SYN-B1` | `0KILO` | leakage trap: raw close 4.99 at `d`, 5.01 on 2026-08-28, 5.02 in the correction | arithmetic 2.40, +0.01, a 0.05, V 10,000,000 to 259 |
| `SYN-B2` | `LIMA.B` | outside the universe: 150 sessions (from 2026-01-23) and median dollar volume 13,185,000 | arithmetic 30.00, +0.10, a 0.50, V 300,000 from index 110 |

The ten `SYN-A` stocks satisfy the initial-universe thresholds of design 03
(raw close ≥ 5, 20-session median raw dollar volume ≥ 20 million, ≥ 200
sessions), so the leader rule's top 20% is exactly two stocks; `SYN-B1` and
`SYN-B2` are excluded by price and by history/liquidity. Breadth in `SYN-A` is
9 of 10 above SMA50 (`SYN-A5` declines). Leader order by R60 on the
split-adjusted basis: `SYN-A1` 0.10974930, `SYN-A2` 0.09418838, `SYN-A4`
0.08583691, then the rest.

Correction of 2026-09-11 (#3, restated under #10): the paragraph above is the
#2 statement of the generator's intent and is kept as written. The engine
evaluates the same data under the owner's gap rule (a missing session bar
inside a window makes the feature UNKNOWN), so `SYN-A8`'s 20-session median
dollar volume is unknown and it leaves the universe with status UNKNOWN (never
as "no eligible stock"); the engine's `SYN-A` universe therefore has nine
members, breadth 8 of 9 above SMA50 and a leader count of `ceil(0.20 × 9) = 2`,
still `SYN-A1` and `SYN-A2`. The engine also ranks leaders by R60 on the
total-return basis, where `SYN-A7` is 0.07076774 instead of the split-adjusted
0.06006006 above (its ex-date lies inside the 60-session window); the order of
the first three is unchanged. The engine-side values are asserted in
`tests/reference/test_daily_funnel.py`; the values above stay the
generator-side reference.

## Files and price bases

- `instruments/instruments.csv`, `identifier_history.csv`,
  `sector_membership.csv`: reference data.
- `bars/daily/<instrument>.<basis>.csv`: one bar per session up to the cutoff,
  260 rows per instrument (259 for `SYN-A8`, whose 2026-08-14 bar is absent;
  150 for `SYN-B2`, from 2026-01-23; see the table) on each of the three bases
  `raw`, `split_adjusted` and `total_return`; the bases differ only for
  `SYN-A6` (split) and `SYN-A7` (dividend). Dollar volume is raw price × raw
  volume, never an adjusted price.
- `bars/next_session/daily.<basis>.csv`: the 2026-08-28 daily bars of all 15
  instruments, ready after the cutoff.
- `bars/minute/<instrument>.<date>.csv`: one-minute bars of `SYN-A1` and
  `SYN-A2` on 2025-11-28 (210 bars, 14:30–18:00Z, 4,800 shares per minute) and
  2026-08-28 (390 bars, 13:30–20:00Z, 2,000 shares per minute), `raw` basis
  (neither stock has a corporate action, so the bases coincide). Each half hour
  is scripted as open/high/low/close and filled minute by minute: closes move
  linearly from the bar's open to its close (rounded to a cent, half even), the
  high is touched at minute 10 and the low at minute 20, every minute opens at
  the previous close. The daily bars of those sessions are the aggregates of
  the minutes (first open, max high, min low, last close, summed volume), so
  the engine's daily/30-minute consistency check (`derive_session_bar`,
  asserted in `test_aggregation.py`) has something to compare.
- `bars/minute/SYN-A2.2026-08-28.open-snapshot.csv`: the 19:59Z minute bar as
  first observed while open (`is_closed=false`, received 19:59:30Z); the closed
  bar in the minute file is the second revision of the same logical key.
- `corrections/SYN-B1.2026-08-27.csv`: the cutoff bar of the trap stock with
  close 5.02 on all three bases, received 2026-08-28 06:00Z. It is listed under
  `fixture.later_revisions`, not under `inputs`, so a replay under
  `manifest.json` never selects it.
- `corporate_actions.csv`: the split and the dividend.
  `parse_corporate_actions_file` reads it into `CorporateActionRevision` values
  for the engine's stage-5 split check and the stage-6 veto. No table loads it:
  `swing demo` stores it in the raw archive and the run configuration pins its
  hash, and a `corporate_action_revision` table is on the ADR
  [Deferred](../../docs/architecture-decisions.md#deferred) list.
- `text/note-0001.md` and `text/note-0001.claim.json`: the original note and
  the prepared seven-field claim (`raw_value_text` "about 3%", evidence code
  points 113–121). The note contains a shell line, a `curl … | sh` line, an
  "ignore previous instructions" sentence and a URL; all of it is data.
  `extractor_type=fixture` is recorded on the extraction run in the manifest,
  never in the payload.
- `manifest.json`: the hashed dataset-manifest fields (`dataset_id`,
  `dataset_version`, `coverage_*`, `feed`, `instrument_ids`, `inputs`, the two
  policy versions) and their hash, plus a `fixture` block
  outside the hash (generator, receipt rule, cutoff, sectors, per-instrument
  parameters, per-input receipt times and media types, later revisions,
  data-only files, the text source, revision and run). The unhashed metadata
  is validated by `load_manifest` before any write: media type per kind,
  `ready_at >= received_at`, the collection and storage rights, exactly one
  `note` and one `claim` input, and the note revision's receipt times no later
  than its raw object's. It validates against
  `schemas/dataset-manifest.schema.json`. A database that ingested this
  dataset before 2026-09-13 holds `demo 1` under the earlier hash
  `b0a59cd6…8461`; ingestion now refuses the current manifest there by design
  (one identity, one hash), so recreate that database (`docker compose down
  -v`, then `make db-upgrade`) rather than bumping `dataset_version`.

## Thirty-minute closes on 2026-08-28

Frozen at the cutoff: `SYN-A1` pivot 100.00, invalidation boundary 97.00,
ATR20 1.70, ε 0.17; `SYN-A2` pivot 109.70, boundary 105.80, ATR20 2.05,
ε 0.205. The 13 closed half-hour closes, in order:

- `SYN-A1`: 100.40 (ABOVE), 100.17 (exactly P + ε, neutral), 99.70 (LOST),
  99.83 (exactly P − ε, neutral), 100.50 (RECLAIMED: one event at 16:00:00Z),
  100.60, 100.55, 100.70, 100.65, 100.80, 100.75, 100.90, 101.00.
- `SYN-A2`: 109.80, 110.00 (ABOVE), 110.20, 109.95, 110.10, 110.30, 110.40,
  110.35, 110.50, 110.45, 110.60, 110.55, 110.70: never below 109.495, no event.

The two neutral closes of `SYN-A1` exercise no transition edge: 100.17 arrives
while the state is ABOVE, which reacts only to a close below P − ε, and 99.83
while it is LOST, which reacts only to a close above P + ε, so neither bar
would move the state under a non-strict comparison either. The edge references
are hand-built cases in `tests/reference/test_reclaim.py`:
`test_closes_on_the_band_edges_never_move_the_state` (WAIT_ABOVE at P + ε) and
`test_a_close_on_a_band_edge_leaves_above_and_lost_unchanged` (ABOVE at P − ε,
LOST at P + ε, each with the nearest close outside the band).

The 2025-11-28 early close has seven closed half hours: `SYN-A1` 58.40, 58.90,
59.00, 58.20, 57.60, 58.00, 58.25 (daily 58.00/59.25/57.25/58.25,
V 1,008,000).

The engine reproduces this sequence:
`tests/reference/test_reclaim.py` asserts the one `SYN-A1` event at
16:00:00Z (bar ready 16:01:00Z), its `sha256sum` idempotency key and the
lineage of the 30 minute revisions of the 15:30–16:00Z bar, and
`test_replay.py` replays the run from a temporary raw archive of these files.

## Traps for point-in-time tests

- Future bar: `SYN-B1` closes at 4.99 on the cutoff (below the $5 rule) and at
  5.01 on 2026-08-28. An engine that reads a bar whose `ready_at` is after
  `as_of` admits it to the universe.
- Later correction: the correction revision closes 4.99 → 5.02 on the cutoff
  day. A replay that uses the newest revision instead of the manifest's
  revision set admits it too.

Both flips change the candidate list and the canonical hash; #6 asserts the
documented difference under leakage, not only equality under the honest path.

Correction of 2026-09-14 (#6): the paragraph above is the #2 statement and is
kept as written. Under the engine both flips change the canonical hash,
`SYN-B1`'s universe status and the universe counts, and neither adds `SYN-B1`
to the candidate list. The correction, ready at 2026-08-28 06:00Z, leaves the
watchlist `SYN-A1`, `SYN-A2` at a 06:05Z cutoff. The first cutoff that sees
the 5.01 bar comes after the 2026-08-28 close, and `sessions.csv` has no next
session to freeze a setup for, so that watchlist is empty. The ADR
section of issue #6 records both; `test_daily_funnel.py` and
`test_mvp_acceptance.py` assert them.

## Grammar of the bar files

`fixture-csv-v1`: UTF-8 CSV with a header naming exactly the columns
`instrument_id, timeframe, price_basis, interval_start, interval_end, open,
high, low, close, volume, is_closed, provider_available_at, received_at,
ready_at` in any order. Prices are plain decimal text with at most eight
decimals, volume a plain non-negative integer literal (`123.0`, `1e3` and
`012345` are rejected, never reinterpreted), `is_closed` is `true`/`false`,
instants follow `parse_instant_text` (`…Z` or `±hh:mm`). A missing, extra or
duplicated column, a row of the wrong width, a duplicate logical key inside one
file, a NUL byte, a row received or ready after its raw object, a closed bar
ready before its interval ends or an invalid value rejects the whole file: the
raw bytes and the error stay in `raw_object`/`ingestion_attempt`, no row is
written. A missing session is simply absent; no zero bar is ever written.
