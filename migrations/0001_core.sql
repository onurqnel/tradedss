-- 0001_core.sql: the first-migration subset of docs/design/02-data-model.md (issue #1).
--
-- No transaction control in this file: the runner (src/swing/infrastructure/migrations.py)
-- applies it and records its version in one transaction, and owns `schema_migration`.
-- Every instant is timestamptz (sessions run with TimeZone=UTC), every number an
-- unconstrained numeric (decimal-v1 values are quantized by the contracts, never here),
-- and the local session date is a date. No partitioning at fixture scale.

CREATE TABLE instrument (
    instrument_id text PRIMARY KEY,
    instrument_type text NOT NULL,
    currency text NOT NULL,
    issuer_name text
);

CREATE TABLE identifier_history (
    identifier_history_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    instrument_id text NOT NULL REFERENCES instrument (instrument_id),
    symbol text NOT NULL,
    exchange text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    known_at timestamptz NOT NULL,
    source text NOT NULL,
    mapping_version text NOT NULL,
    CONSTRAINT identifier_history_validity CHECK (valid_to IS NULL OR valid_to > valid_from),
    CONSTRAINT identifier_history_binding
        UNIQUE (instrument_id, symbol, exchange, valid_from, mapping_version)
);

CREATE TABLE sector_membership (
    sector_membership_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    instrument_id text NOT NULL REFERENCES instrument (instrument_id),
    sector text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    known_at timestamptz NOT NULL,
    source text NOT NULL,
    mapping_version text NOT NULL,
    CONSTRAINT sector_membership_validity CHECK (valid_to IS NULL OR valid_to > valid_from),
    CONSTRAINT sector_membership_binding
        UNIQUE (instrument_id, sector, valid_from, mapping_version)
);

-- #1 persists the shape; #7 supplies calendar_version and tzdata_version values.
CREATE TABLE market_session (
    exchange text NOT NULL,
    session_date date NOT NULL,
    session_kind text NOT NULL CHECK (session_kind IN ('regular', 'early_close', 'holiday')),
    open_at timestamptz,
    close_at timestamptz,
    calendar_version text NOT NULL,
    tzdata_version text NOT NULL,
    PRIMARY KEY (exchange, session_date, calendar_version),
    CONSTRAINT market_session_shape CHECK (
        (session_kind = 'holiday' AND open_at IS NULL AND close_at IS NULL)
        OR (session_kind <> 'holiday' AND open_at IS NOT NULL AND close_at > open_at)
    )
);

-- Content-addressed: the hash is over the unmodified bytes and is the identity (#2 loads).
CREATE TABLE raw_object (
    content_hash text PRIMARY KEY CHECK (content_hash ~ '^[0-9a-f]{64}$'),
    uri text NOT NULL,
    provider text NOT NULL,
    media_type text NOT NULL,
    byte_length bigint NOT NULL CHECK (byte_length >= 0),
    received_at timestamptz NOT NULL,
    ready_at timestamptz NOT NULL,
    CONSTRAINT raw_object_readiness CHECK (ready_at >= received_at)
);

-- Logical key (instrument_id, feed, timeframe, interval_start, price_basis); the revision
-- identity is bar_revision_id and its content hash. The same content is one observation,
-- a corrected value is a second row under the same logical key.
CREATE TABLE bar_revision (
    bar_revision_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    instrument_id text NOT NULL REFERENCES instrument (instrument_id),
    feed text NOT NULL,
    timeframe text NOT NULL CHECK (timeframe IN ('1m', '30m', '1d')),
    interval_start timestamptz NOT NULL,
    price_basis text NOT NULL CHECK (price_basis IN ('split_adjusted', 'total_return', 'raw')),
    interval_end timestamptz NOT NULL,
    open numeric NOT NULL,
    high numeric NOT NULL,
    low numeric NOT NULL,
    close numeric NOT NULL,
    volume numeric NOT NULL,
    is_closed boolean NOT NULL,
    quality_status text NOT NULL CHECK (quality_status IN ('ok', 'suspect', 'rejected')),
    provider_available_at timestamptz,
    received_at timestamptz NOT NULL,
    ready_at timestamptz NOT NULL,
    raw_object_hash text NOT NULL REFERENCES raw_object (content_hash),
    content_hash text NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
    CONSTRAINT bar_revision_interval CHECK (interval_end > interval_start),
    CONSTRAINT bar_revision_range CHECK (volume >= 0 AND low <= high),
    CONSTRAINT bar_revision_readiness CHECK (ready_at >= received_at),
    CONSTRAINT bar_revision_observation
        UNIQUE (instrument_id, feed, timeframe, interval_start, price_basis, content_hash)
);

CREATE INDEX bar_revision_logical_key
    ON bar_revision (instrument_id, feed, timeframe, interval_start, price_basis);

CREATE TABLE setup_version (
    setup_id text NOT NULL,
    setup_version text NOT NULL,
    definition_hash text NOT NULL CHECK (definition_hash ~ '^[0-9a-f]{64}$'),
    approved_by text,
    effective_from timestamptz NOT NULL,
    PRIMARY KEY (setup_id, setup_version)
);

CREATE TABLE dataset_manifest (
    manifest_hash text PRIMARY KEY CHECK (manifest_hash ~ '^[0-9a-f]{64}$'),
    dataset_id text NOT NULL,
    dataset_version text NOT NULL,
    coverage_start date NOT NULL,
    coverage_end date NOT NULL,
    numeric_policy_version text NOT NULL,
    time_policy_version text NOT NULL,
    canonical_document jsonb NOT NULL,
    CONSTRAINT dataset_manifest_coverage CHECK (coverage_end >= coverage_start),
    CONSTRAINT dataset_manifest_identity UNIQUE (dataset_id, dataset_version)
);

CREATE TABLE dataset_manifest_input (
    manifest_hash text NOT NULL REFERENCES dataset_manifest (manifest_hash),
    input_kind text NOT NULL,
    input_ref text NOT NULL,
    content_hash text NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY (manifest_hash, input_kind, input_ref, content_hash)
);

-- manifest_hash covers the hashed manifest document; calculation_run_id, started_at,
-- finished_at and canonical_result_hash stay outside it (ADR utc-v1).
CREATE TABLE calculation_run (
    calculation_run_id text PRIMARY KEY,
    manifest_hash text NOT NULL CHECK (manifest_hash ~ '^[0-9a-f]{64}$'),
    run_mode smallint NOT NULL CHECK (run_mode IN (1, 2, 3)),
    as_of timestamptz NOT NULL,
    dataset_manifest_hash text NOT NULL REFERENCES dataset_manifest (manifest_hash),
    setup_id text NOT NULL,
    setup_version text NOT NULL,
    setup_definition_hash text NOT NULL CHECK (setup_definition_hash ~ '^[0-9a-f]{64}$'),
    code_revision text NOT NULL CHECK (code_revision ~ '^[0-9a-f]{40}$'),
    code_revision_dirty boolean NOT NULL,
    dependency_lock_hash text NOT NULL CHECK (dependency_lock_hash ~ '^[0-9a-f]{64}$'),
    configuration_hash text NOT NULL CHECK (configuration_hash ~ '^[0-9a-f]{64}$'),
    numeric_policy_version text NOT NULL,
    time_policy_version text NOT NULL,
    calendar_version text,
    tzdata_version text,
    canonical_output_contract_version text NOT NULL,
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    canonical_result_hash text CHECK (
        canonical_result_hash IS NULL OR canonical_result_hash ~ '^[0-9a-f]{64}$'
    ),
    canonical_document jsonb NOT NULL,
    FOREIGN KEY (setup_id, setup_version) REFERENCES setup_version (setup_id, setup_version),
    CONSTRAINT calculation_run_duration CHECK (finished_at IS NULL OR finished_at >= started_at)
);

CREATE TABLE setup_instance (
    setup_instance_id text PRIMARY KEY,
    setup_id text NOT NULL,
    setup_version text NOT NULL,
    instrument_id text NOT NULL REFERENCES instrument (instrument_id),
    calculation_run_id text NOT NULL REFERENCES calculation_run (calculation_run_id),
    pivot numeric NOT NULL,
    invalidation_boundary numeric NOT NULL,
    epsilon numeric NOT NULL,
    as_of timestamptz NOT NULL,
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    FOREIGN KEY (setup_id, setup_version) REFERENCES setup_version (setup_id, setup_version),
    CONSTRAINT setup_instance_expiry CHECK (expires_at > as_of)
);

-- A NULL value is UNKNOWN and is never zero; an unknown status carries no value.
CREATE TABLE feature_value (
    feature_value_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    calculation_run_id text NOT NULL REFERENCES calculation_run (calculation_run_id),
    dataset_manifest_hash text NOT NULL REFERENCES dataset_manifest (manifest_hash),
    setup_id text NOT NULL,
    setup_version text NOT NULL,
    instrument_id text NOT NULL REFERENCES instrument (instrument_id),
    feature_name text NOT NULL,
    value numeric,
    unit text NOT NULL,
    threshold numeric,
    status text NOT NULL CHECK (status IN ('pass', 'fail', 'unknown')),
    reason_code text,
    as_of timestamptz NOT NULL,
    FOREIGN KEY (setup_id, setup_version) REFERENCES setup_version (setup_id, setup_version),
    CONSTRAINT feature_value_unknown CHECK (status <> 'unknown' OR value IS NULL),
    CONSTRAINT feature_value_identity UNIQUE (calculation_run_id, instrument_id, feature_name)
);

CREATE TABLE signal_event (
    signal_event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    idempotency_key text NOT NULL UNIQUE,
    calculation_run_id text NOT NULL REFERENCES calculation_run (calculation_run_id),
    setup_instance_id text NOT NULL REFERENCES setup_instance (setup_instance_id),
    instrument_id text NOT NULL REFERENCES instrument (instrument_id),
    triggering_bar_revision_id bigint NOT NULL REFERENCES bar_revision (bar_revision_id),
    event_kind text NOT NULL,
    event_time timestamptz NOT NULL,
    created_at timestamptz NOT NULL
);
