-- The gates `move_and_base` (design 08): its six reasons join the funnel_evaluation reason
-- vocabulary, the CHECK PostgreSQL named funnel_evaluation_reason_code_check; 0011 is applied and
-- immutable, so this replaces the CHECK under the same name. Under the form a watchlist row ranks
-- by the ranking window's total return and reads the sector as context, so its relative return
-- and sector may be unknown, stored as NULL. Each new rule contains the old one, so validating
-- the stored rows cannot fail.
ALTER TABLE funnel_evaluation
    DROP CONSTRAINT funnel_evaluation_reason_code_check,
    ADD CONSTRAINT funnel_evaluation_reason_code_check CHECK (
        reason_code IN (
            'bars_missing',
            'universe_instrument_type_excluded',
            'universe_not_index_member',
            'index_membership_unknown',
            'universe_price_below_min',
            'universe_dollar_volume_below_min',
            'universe_history_short',
            'sector_rs_not_positive',
            'sector_breadth_below_min',
            'sector_breadth_unknown',
            'sector_beyond_cap',
            'sector_cut_unknown',
            'sector_not_selected',
            'sector_membership_unknown',
            'sector_proxy_missing',
            'benchmark_missing',
            'leader_below_cut',
            'leader_cut_unknown',
            'trend_close_not_above_sma50',
            'trend_sma50_not_above_sma200',
            'trend_close_not_above_ema',
            'move_below_min',
            'base_too_wide',
            'atr_ratio_above_max',
            'volume_ratio_above_max',
            'lows_not_higher',
            'close_not_above_average',
            'average_not_rising',
            'accumulation_below_min',
            'accumulation_no_directional_volume',
            'prior_stage_failed',
            'prior_stage_unknown',
            'market_index_not_above_ema',
            'market_volatility_not_below_max',
            'close_too_far_below_pivot',
            'stop_width_not_positive',
            'stop_wider_than_adr',
            'split_unresolved',
            'split_pending',
            'corporate_actions_unknown',
            'next_session_unknown',
            'rank_beyond_limit'
        )
    );

ALTER TABLE watchlist_row
    ALTER COLUMN sector DROP NOT NULL,
    ALTER COLUMN relative_return DROP NOT NULL;
