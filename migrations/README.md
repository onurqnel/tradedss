# Database migrations

Numbered, reviewed SQL files applied by the explicit psycopg runner in
`src/swing/infrastructure/migrations.py`; `swing db upgrade` (`make db-upgrade`)
is its only caller. Nothing applies a migration at import time, on connection,
when Compose starts, or from the API.

Rules of the runner:

- File names are `NNNN_name.sql` (`0001_core.sql`), numbered contiguously from
  `0001`; a gap, a duplicate number, another file name ending in `.sql`, or an
  empty directory is a discovery error, never "nothing to do".
- The checksum is the sha256 of the file bytes. The runner keeps
  `schema_migration(version, name, checksum, applied_at)` itself, and an
  applied file is immutable: a changed checksum is rejected and nothing is
  re-run.
- Each file is applied together with its version record in one transaction
  under `pg_advisory_xact_lock`, so a failing file leaves neither a partial
  table nor a version marked as applied. Files contain no `BEGIN`, `COMMIT` or
  `SET TRANSACTION`; they are sent as one plain string, so several statements
  and literal `%` characters are fine.
- The connection must be idle; the runner refuses to work inside a caller's
  open transaction.

`0001_core.sql` holds the first-migration subset of the
[data model](../docs/design/02-data-model.md): `instrument`,
`identifier_history`, `sector_membership`, `market_session`, `raw_object`,
`bar_revision`, `setup_version`, `dataset_manifest`, `dataset_manifest_input`,
`calculation_run`, `setup_instance`, `feature_value` and `signal_event`. Every
instant is `timestamptz` and sessions run with `TimeZone=UTC`; every number is
an unconstrained `numeric`; vocabularies (`price_basis`, `timeframe`,
`quality_status`, `session_kind`, `run_mode`, `status`) are `CHECK`
constraints matching the enums in `src/swing/calculation/types.py`.
`0002_ingestion_text.sql` (issue #2) adds `ingestion_attempt` (one row per
attempt to load one raw object, with the error text of a rejected file),
`source` (the four recorded rights decisions), `content_revision`,
`extraction_run` (`extractor_type` `fixture` or `llm`; a fixture run names no
model or prompt) and `claim` (the seven-field envelope plus review status, one
row per run and payload hash). Add the other tables only when the related MVP
work requires them, as a new numbered file.

Local setup commands are in the [main README](../README.md); the
`tests/reference/test_migrations.py`, `test_core_storage.py` and
`test_fixture_ingestion.py` suites exercise the runner and the schema against
an isolated database.
