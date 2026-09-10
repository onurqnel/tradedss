-- 0002_ingestion_text.sql: ingestion attempts and the text slice of issue #2
-- (docs/design/02-data-model.md rows raw_object/ingestion_attempt, source/content_revision,
-- extraction_run/claim). Same rules as 0001: no transaction control here, every instant is
-- timestamptz under TimeZone=UTC, vocabularies are CHECK constraints.

-- One row per attempt to load one raw object; a rejected file keeps its raw object and its
-- error text, so reprocessing has the evidence and never a silently shifted row.
CREATE TABLE ingestion_attempt (
    ingestion_attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    raw_object_hash text NOT NULL REFERENCES raw_object (content_hash),
    input_kind text NOT NULL,
    feed text,
    grammar_version text NOT NULL,
    started_at timestamptz NOT NULL,
    finished_at timestamptz NOT NULL,
    status text NOT NULL CHECK (status IN ('succeeded', 'rejected')),
    rows_read integer NOT NULL CHECK (rows_read >= 0),
    revisions_inserted integer NOT NULL CHECK (revisions_inserted >= 0),
    revisions_existing integer NOT NULL CHECK (revisions_existing >= 0),
    error text,
    CONSTRAINT ingestion_attempt_duration CHECK (finished_at >= started_at),
    CONSTRAINT ingestion_attempt_error CHECK ((status = 'rejected') = (error IS NOT NULL))
);

-- The four rights of design 04 step 1 are recorded decisions, never runtime checks;
-- rights_model_transmission is false for every source while no model is called.
CREATE TABLE source (
    source_id text PRIMARY KEY,
    platform text NOT NULL,
    platform_user_id text NOT NULL,
    display_name text,
    rights_collection boolean NOT NULL,
    rights_model_transmission boolean NOT NULL,
    rights_storage boolean NOT NULL,
    rights_display boolean NOT NULL,
    rights_note text NOT NULL,
    rights_decided_at timestamptz NOT NULL
);

-- One observed revision of one piece of content; the bytes live in raw_object.
CREATE TABLE content_revision (
    content_revision_id text PRIMARY KEY,
    source_id text NOT NULL REFERENCES source (source_id),
    platform_content_id text NOT NULL,
    language text NOT NULL,
    published_at timestamptz,
    edited_at timestamptz,
    received_at timestamptz NOT NULL,
    ready_at timestamptz NOT NULL,
    raw_object_hash text NOT NULL REFERENCES raw_object (content_hash),
    content_hash text NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
    retention_until timestamptz,
    CONSTRAINT content_revision_readiness CHECK (ready_at >= received_at),
    CONSTRAINT content_revision_identity UNIQUE (source_id, platform_content_id, content_hash)
);

-- extractor_type=fixture is the only value #1-#8 write; a fixture run never names a model.
CREATE TABLE extraction_run (
    extraction_run_id text PRIMARY KEY,
    extractor_type text NOT NULL CHECK (extractor_type IN ('fixture', 'llm')),
    model_identity text,
    prompt_version text,
    schema_version text NOT NULL,
    input_hash text NOT NULL CHECK (input_hash ~ '^[0-9a-f]{64}$'),
    output_hash text NOT NULL CHECK (output_hash ~ '^[0-9a-f]{64}$'),
    started_at timestamptz NOT NULL,
    finished_at timestamptz NOT NULL,
    CONSTRAINT extraction_run_duration CHECK (finished_at >= started_at),
    CONSTRAINT extraction_run_fixture_has_no_model CHECK (
        (extractor_type = 'fixture') = (model_identity IS NULL AND prompt_version IS NULL)
    )
);

-- The seven-field envelope of schemas/extraction.schema.json plus review state; the value
-- stays text (a number in a claim is never a computed result).
CREATE TABLE claim (
    claim_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    extraction_run_id text NOT NULL REFERENCES extraction_run (extraction_run_id),
    source_revision_id text NOT NULL REFERENCES content_revision (content_revision_id),
    raw_value_text text NOT NULL,
    evidence_start integer NOT NULL CHECK (evidence_start >= 0),
    evidence_end integer NOT NULL,
    published_at timestamptz,
    received_at timestamptz NOT NULL,
    payload_hash text NOT NULL CHECK (payload_hash ~ '^[0-9a-f]{64}$'),
    review_status text NOT NULL CHECK (review_status IN ('pending', 'approved', 'rejected')),
    CONSTRAINT claim_evidence_range CHECK (evidence_end > evidence_start),
    CONSTRAINT claim_identity UNIQUE (extraction_run_id, payload_hash)
);
