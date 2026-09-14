-- 0005_run_results.sql: the stored results of a calculation run (issue #5; ADR "Demo CLI, run
-- persistence and reports (2026-09-13, issue #5)"). Same rules as 0001: no transaction control
-- here, every instant is timestamptz under TimeZone=UTC, vocabularies are CHECK constraints.
-- The schema owns NULL-ness, the vocabularies, the status rules and the stage-6 finality rule;
-- the stored canonical document keeps every value and threshold, so no feature_value row is
-- written (its per-instrument feature identity and per-value status do not fit the per-stage
-- engine output: the same feature name recurs across stages and an UNKNOWN stage carries
-- computed values).

-- A run id never holds ':', so setup_instance_id = run id || ':' || instrument id is injective.
ALTER TABLE calculation_run ADD CONSTRAINT calculation_run_id_plain CHECK (
    strpos(calculation_run_id, ':') = 0
);
ALTER TABLE setup_instance ADD CONSTRAINT setup_instance_join CHECK (
    setup_instance_id = calculation_run_id || ':' || instrument_id
);

-- The run's canonical-output-v1 document (hashed as calculation_run.canonical_result_hash) and
-- its run-record-v1 document, whose configuration (proxies, session-list and corporate-action
-- hashes) has no other place in the database.
CREATE TABLE calculation_result (
    calculation_run_id text PRIMARY KEY REFERENCES calculation_run (calculation_run_id),
    result_document jsonb NOT NULL,
    run_record_document jsonb NOT NULL
);

-- One row per instrument and funnel stage: status, reason and the names of what is missing.
CREATE TABLE funnel_evaluation (
    calculation_run_id text NOT NULL REFERENCES calculation_run (calculation_run_id),
    instrument_id text NOT NULL REFERENCES instrument (instrument_id),
    stage text NOT NULL CHECK (
        stage IN ('universe', 'sector', 'leader', 'consolidation', 'accumulation', 'setup')
    ),
    status text NOT NULL CHECK (status IN ('pass', 'fail', 'unknown')),
    reason_code text CHECK (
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
    ),
    missing text[] NOT NULL,
    PRIMARY KEY (calculation_run_id, instrument_id, stage),
    CONSTRAINT funnel_evaluation_reason CHECK ((status = 'pass') = (reason_code IS NULL)),
    CONSTRAINT funnel_evaluation_unknown CHECK (status <> 'unknown' OR cardinality(missing) > 0),
    CONSTRAINT funnel_evaluation_pass CHECK (status <> 'pass' OR cardinality(missing) = 0)
);

-- The displayed watchlist: rank, the four ranking keys and the frozen setup instance.
CREATE TABLE watchlist_row (
    calculation_run_id text NOT NULL REFERENCES calculation_run (calculation_run_id),
    rank integer NOT NULL CHECK (rank >= 1),
    instrument_id text NOT NULL REFERENCES instrument (instrument_id),
    sector text NOT NULL,
    sector_relative_strength numeric NOT NULL,
    relative_return numeric NOT NULL,
    base_width numeric NOT NULL,
    median_dollar_volume numeric NOT NULL,
    setup_instance_id text NOT NULL UNIQUE REFERENCES setup_instance (setup_instance_id),
    PRIMARY KEY (calculation_run_id, rank),
    CONSTRAINT watchlist_row_instrument UNIQUE (calculation_run_id, instrument_id)
);

-- Stage 6 of one watchlist row. is_final is derived here, never in the canonical document:
-- RECLAIMED, INVALID base_broken/split_pending/split_unresolved and EXPIRED session_ended are
-- final; INVALID interval_missing and every UNKNOWN state stay open until #13 supplies the
-- completeness rule (ADR, issues #12 and #5). A NULL reason cannot satisfy a final branch.
CREATE TABLE reclaim_evaluation (
    calculation_run_id text NOT NULL REFERENCES calculation_run (calculation_run_id),
    instrument_id text NOT NULL REFERENCES instrument (instrument_id),
    setup_instance_id text NOT NULL UNIQUE REFERENCES setup_instance (setup_instance_id),
    rank integer NOT NULL CHECK (rank >= 1),
    as_of timestamptz NOT NULL,
    state text NOT NULL CHECK (
        state IN ('wait_above', 'above', 'lost', 'reclaimed', 'invalid', 'expired')
    ),
    status text NOT NULL CHECK (status IN ('pass', 'fail', 'unknown')),
    reason_code text CHECK (
        reason_code IN (
            'base_broken',
            'split_pending',
            'split_unresolved',
            'interval_missing',
            'interval_pending',
            'session_ended',
            'session_unknown',
            'corporate_actions_unknown'
        )
    ),
    missing text[] NOT NULL,
    intervals_expected integer NOT NULL,
    intervals_available integer NOT NULL,
    is_final boolean NOT NULL,
    PRIMARY KEY (calculation_run_id, instrument_id),
    CONSTRAINT reclaim_evaluation_intervals CHECK (
        intervals_available >= 0 AND intervals_available <= intervals_expected
    ),
    CONSTRAINT reclaim_evaluation_reason CHECK ((status = 'pass') = (reason_code IS NULL)),
    CONSTRAINT reclaim_evaluation_pass CHECK ((state = 'reclaimed') = (status = 'pass')),
    CONSTRAINT reclaim_evaluation_unknown CHECK (status <> 'unknown' OR cardinality(missing) > 0),
    CONSTRAINT reclaim_evaluation_complete CHECK (status <> 'pass' OR cardinality(missing) = 0),
    CONSTRAINT reclaim_evaluation_finality CHECK (
        is_final = (
            state = 'reclaimed'
            OR (
                state = 'invalid'
                AND reason_code IS NOT NULL
                AND reason_code IN ('base_broken', 'split_pending', 'split_unresolved')
            )
            OR (state = 'expired' AND reason_code IS NOT NULL AND reason_code = 'session_ended')
        )
    )
);
