-- The track record (`track-record-v1`): one entry per evening and setup version, written once.
-- The entry is kept as its exact bytes, never jsonb, which would re-encode them: its hash and the
-- link the next entry holds are taken over these bytes.
CREATE TABLE track_record_entry (
    setup_id text NOT NULL,
    session_date date NOT NULL,
    setup_version text NOT NULL,
    entry bytea NOT NULL,
    PRIMARY KEY (setup_id, session_date, setup_version)
);
