-- Issue #36: under a setup definition's `gates` "leader_and_market" stage 5 reads only the leader
-- stage and the market (design 07 "Stage 5, ranking and stage 6"), so a watchlist row's sector
-- relative strength and base width are zero-weight context that may be unknown, stored as NULL
-- (ADR "Fuat's setup `leader_reclaim`: gates, zero-weight context and stop reference levels
-- (2026-10-07)", "Output contract": nullable watchlist values). 0005 created both columns NOT
-- NULL and is applied and immutable, so this drops the two constraints and changes nothing else;
-- every stored row satisfies the weaker rule.
ALTER TABLE watchlist_row
    ALTER COLUMN sector_relative_strength DROP NOT NULL,
    ALTER COLUMN base_width DROP NOT NULL;
