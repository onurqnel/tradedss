-- Issue #35: the market gate of stage 5 (design 07 "Market gate": the index closes above its
-- EMA_n and the volatility index closes below the setup's maximum, both strict, once per run on
-- the cutoff session) fails a stock with `market_index_not_above_ema` or
-- `market_volatility_not_below_max` (ADR "Fuat's setup `leader_reclaim`: gates, zero-weight
-- context and stop reference levels (2026-10-07)", "Market gate"). The funnel_evaluation reason
-- vocabulary is the CHECK that 0005 left unnamed, PostgreSQL named
-- funnel_evaluation_reason_code_check and 0008 last replaced; 0008 is applied and immutable, so
-- this replaces the CHECK under the same name, as 0007 and 0008 did. The new list contains the
-- old one, so validating the stored rows cannot fail.
ALTER TABLE funnel_evaluation
    DROP CONSTRAINT funnel_evaluation_reason_code_check,
    ADD CONSTRAINT funnel_evaluation_reason_code_check CHECK (
        reason_code IN (
            'bars_missing',
            'universe_instrument_type_excluded',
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
            'base_too_wide',
            'atr_ratio_above_max',
            'volume_ratio_above_max',
            'accumulation_below_min',
            'accumulation_no_directional_volume',
            'prior_stage_failed',
            'prior_stage_unknown',
            'market_index_not_above_ema',
            'market_volatility_not_below_max',
            'close_too_far_below_pivot',
            'split_unresolved',
            'split_pending',
            'corporate_actions_unknown',
            'next_session_unknown',
            'rank_beyond_limit'
        )
    );
