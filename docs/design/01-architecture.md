# System architecture

## Scope assumptions

**Assumption:** the universe is liquid US common stocks listed on NYSE and
NASDAQ; only long-only setups; only the regular session (RTH). The main setup
`leader_reclaim` narrows the universe to the Nasdaq-100
([07](07-leader-reclaim.md)). The trade decision stays with the human user.
The first pilot runs with a single user; multi-user access is
[Deferred](../current-decisions.md#deferred).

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

## Deterministic ranking

Rank the instruments that clear the first five stages deterministically by,
in this order: sector relative strength, stock relative strength,
consolidation width and liquidity. Higher strength and higher liquidity rank
first; a narrower consolidation width (a tighter base) ranks first. Break ties
with the stable `instrument_id`. Show at most 20 rows initially; when the
conditions are not met the list stays empty, and an empty list is a valid
result, not a failure. This is the order of `base_reclaim_v1`;
`leader_reclaim` ranks as [07](07-leader-reclaim.md) states.

## Terminology

Each term names a different thing.

| Term | Meaning | Where |
|---|---|---|
| universe snapshot | The instruments eligible for evaluation on a session date, with the universe rule version and coverage manifest. | `universe_snapshot`, a [target table](02-data-model.md#target-tables) |
| candidate snapshot | The immutable result the daily scan publishes after close and data checks: ranked candidates with frozen setups, run/dataset identity, `as_of`. The next session's 30-minute engine binds to it, never to the day's still-open daily bar. | `CandidateSnapshot` in `src/swing/calculation/types.py`: `evaluate_daily` returns it, `evaluate_reclaim` binds to it, `swing.reporting` renders it |
| frozen setup | One instrument's immutable setup instance: pivot `P`, invalidation boundary, epsilon, creation/cutoff, next-session expiry. Distinct from `setup_version`, the rule definition. | `setup_instance`; [03 "The frozen setup"](03-funnel-and-reclaim.md#the-frozen-setup) |
| watchlist / candidate | The watchlist is the ranked daily output as a whole, one `watchlist_row` per candidate; a candidate is one instrument in it. | `snapshot.watchlist` in `result.json`, `candidates` in `report.json` |
| dataset directory | A `manifest.json` and the files it names by relative path: what `load_manifest` reads and the dataset writer writes. | `fixtures/demo/`, `fixtures/leader_reclaim/`, a fetched dataset under `.local/` |
| signal | What a setup version says about one candidate on one evening beyond pass or fail: its entry trigger, its stop and its exit rule, with no target where the method has none. Kept in the track record; not shown while output stays at fact level. | a `canonical-output-v3` row's trigger (`setup.pivot`) and `setup.stop` under the `gates` `move_and_base` ([design 08](08-momentum-breakout.md)), read as a `Signal` by `signals_from_document` in `src/swing/calculation/trade.py`; the exit rule, the setup section's `sale_session`, `sale_fraction` and `trail_window` |
| signal event | Stage 6's record that the reclaim condition was observed on a frozen setup; the code's and the table's name. It carries no entry, stop or exit: it is not a signal. | `SignalEvent` in `src/swing/calculation/types.py`; the `signal_event` table |
| stop | The price whose breach closes a simulated trade or the rest of it. Distinct from the [stop reference levels](07-leader-reclaim.md#stop-reference-levels) of design 07, which are shown and never compared. | `move_and_base`'s `d`'s low: stage 5's `stop` and `stop_width`, the row's `setup.stop`; `entry_sessions` in `src/swing/calculation/trade.py` simulates it on the session after `d`, `trade_outcomes` on the sessions after it, moved to the entry price after the sale |
| target | A fixed price at which a method takes profit. `momentum_breakout` has none. | no field: no form computes one |
| simulated trade | One entry and its exits as a setup's rules give them on stored bars. No order, fill or account stands behind it; a trade record is a person's real trades and never enters the repository. | `src/swing/calculation/trade.py`: the session after `d` as an `EntrySession`, the sessions after it as a `TradeOutcome` |
| outcome | What happened to a signal after its evening: not triggered, open, or closed with its result in multiples of the initial risk; unknown or pending where bars are missing or not yet final. | a `TradeOutcome`'s `TradeStatus` (`not_triggered`, `open`, `closed` with its `result`, `pending`, `unknown`) in `src/swing/calculation/trade.py`, after an `EntrySession`'s `EntryStatus` on the entry session |
| exit | A rule-driven close of a simulated trade or of a part of it: the stop, the partial sale by session count, the first close below the trailing average. | a `TradeExit` (session, fraction of the whole, price) of a `TradeOutcome`, `trade_outcomes` in `src/swing/calculation/trade.py` |
| position size | The share count of a simulated trade under a stated account size, risk fraction and stop distance, at most the largest position. | the definition's `sizing` section (`account_size`, `risk_per_trade`, `max_position`), `SizingRule` in `src/swing/calculation/setup.py`; stamped by the definition hash, computed by nothing yet |
| track record | The dated, append-only history of one setup, every version in one chain: each evening's signals and each later outcome, losers and empty evenings included, kept so that a later change shows. Not a run record, which is one run's manifest. | a `track-record-v1` entry per evening and setup version, chained by the sha256 of the entry before it: `build_entry` and `verify_chain` in `src/swing/calculation/track.py`; the table `track_record_entry` and the bucket `track` (`src/swing/infrastructure/track.py`); `swing track verify` |
| time stamp | An RFC 3161 authority's signed statement that a digest existed at a time; here the digest of one track record entry. | the token FreeTSA grants for an entry's sha256, kept beside the entry: `request_time_stamp` in `src/swing/infrastructure/track.py`, `read_token` in `src/swing/calculation/timestamp.py`; the table `track_record_time_stamp`, `<setup>/<d>.<version>.tst` in the bucket `track`; checked by `swing track verify` and the owner's `openssl ts -verify` |
