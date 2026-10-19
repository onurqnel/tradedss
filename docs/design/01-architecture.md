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
