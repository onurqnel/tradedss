-- Issue #19: stage 1 leaves a passing sector's cut UNKNOWN (`sector_cut_unknown`) when an UNKNOWN
-- sector could still outrank it (ADR "Stage-1 sector cut UNKNOWN (2026-09-30, issue #19)"). The
-- funnel_evaluation reason vocabulary is the 0005 column CHECK, which that file left unnamed, so
-- PostgreSQL named it funnel_evaluation_reason_code_check (measured 2026-09-30); 0005 is applied
-- and immutable, so this replaces the CHECK under the same name, as 0006 replaced the finality
-- CHECK. The new list contains the old one, so validating the stored rows cannot fail.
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
            'base_too_wide',
            'atr_ratio_above_max',
            'volume_ratio_above_max',
            'accumulation_below_min',
            'accumulation_no_directional_volume',
            'prior_stage_failed',
            'prior_stage_unknown',
            'close_too_far_below_pivot',
            'split_unresolved',
            'split_pending',
            'corporate_actions_unknown',
            'next_session_unknown',
            'rank_beyond_limit'
        )
    );
