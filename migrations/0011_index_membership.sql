-- Issue #40: the dated index membership of the universe (design 07 "Universe"; ADR "The dated
-- index membership and the universe gate (2026-10-14, issue #40)"). `index_membership` stores the
-- bindings of the `index_membership_file` input kind as `sector_membership` stores its own, keyed
-- on (instrument_id, index_id, valid_from, source, known_at): the source names the list, so no
-- mapping version, and a binding's row learned later is a second row, never a change of the
-- first (owner decision 3 of 2026-10-14). The universe's two reasons `universe_not_index_member`
-- and `index_membership_unknown` join the funnel_evaluation reason vocabulary, the CHECK that 0005
-- left unnamed, PostgreSQL named funnel_evaluation_reason_code_check and 0009 last replaced; 0009
-- is applied and immutable, so this replaces the CHECK under the same name, as 0007 to 0009 did.
-- The new list contains the old one, so validating the stored rows cannot fail.
CREATE TABLE index_membership (
    index_membership_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    instrument_id text NOT NULL REFERENCES instrument (instrument_id),
    index_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    known_at timestamptz NOT NULL,
    source text NOT NULL,
    CONSTRAINT index_membership_validity CHECK (valid_to IS NULL OR valid_to > valid_from),
    CONSTRAINT index_membership_binding
        UNIQUE (instrument_id, index_id, valid_from, source, known_at)
);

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
