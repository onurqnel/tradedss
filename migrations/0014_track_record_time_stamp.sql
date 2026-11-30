-- An RFC 3161 authority's token for a track record entry, beside the entry and written once. The
-- token is kept as the authority's exact DER bytes, which its signature covers.
CREATE TABLE track_record_time_stamp (
    setup_id text NOT NULL,
    session_date date NOT NULL,
    setup_version text NOT NULL,
    token bytea NOT NULL,
    PRIMARY KEY (setup_id, session_date, setup_version),
    FOREIGN KEY (setup_id, session_date, setup_version) REFERENCES track_record_entry
);
