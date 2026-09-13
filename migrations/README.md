# Database migrations

Numbered, reviewed SQL files applied by the explicit psycopg runner in
`src/swing/infrastructure/migrations.py`; `swing db upgrade` (`make db-upgrade`)
is its only caller. Nothing applies a migration at import time, on connection,
when Compose starts, or from the API.

Rules of the runner:

- File names are `NNNN_name.sql` (`0001_core.sql`), numbered contiguously from
  `0001`; a gap, a duplicate number, another file name ending in `.sql` (any
  spelling of the suffix), an unreadable or non-UTF-8 file, or an empty
  directory is a discovery error, never "nothing to do".
- A file must hold at least one statement: an empty or comment-only file is
  refused at discovery. Files contain no transaction control: `BEGIN`,
  `COMMIT`, `END`, `ROLLBACK`, `ABORT`, `START TRANSACTION`, `SET TRANSACTION`
  or `PREPARE TRANSACTION` at statement position (the file start or after a
  `;`) is refused at discovery, after quoted literals and `--` / `/* */`
  comments are removed in one left-to-right pass (so a `--` inside a literal
  hides nothing). The guard reads plain single-quoted literals only: a
  dollar-quoted body (`$$ … $$`, so every plpgsql function) or an
  escape-string literal (`E'…'`, `U&'…'`) is refused as well and would need
  the guard extended first; `CASE … END` in an expression is fine. A file that
  still ends the runner's transaction is rolled back and refused. A file is
  sent as one plain string, so several statements and literal `%` characters
  are fine.
- The checksum is the sha256 of the file bytes. The runner keeps
  `schema_migration(version, name, checksum, applied_at)` itself, and an
  applied file is immutable: before any file runs, a recorded version the
  checkout lacks, a recorded name that differs from the file, or a changed
  checksum is refused and nothing is applied.
- The whole run holds the session advisory lock `7233001`, taken before the
  `schema_migration` bootstrap, so two runners on an empty database both
  complete (one applies, one skips). Each file is applied together with its
  version record in one transaction, so a failing file leaves neither a
  partial table nor a version marked as applied; the outcomes committed before
  a failure are still reported.
- The connection must be idle; the runner refuses to work inside a caller's
  open transaction. Every failure is a `MigrationError` naming the file;
  `swing db upgrade` prints it as `swing: …` and exits 1.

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
row per run and payload hash). `0003_constraint_shapes.sql` (issue #11)
replaces `market_session_shape` (a non-holiday session needs a non-NULL close
after its open) and `bar_revision_range` (open and close within
`[low, high]`), because applied files are immutable: the schema enforces
NULL-ness, vocabularies, ordering and ranges; non-empty text, the decimal-v1
quantum and the hash texts are the constructors'. `0004_closed_bar_readiness.sql`
adds `bar_revision_closed_readiness` (a closed revision is ready no earlier
than its interval ends, the rule `make_bar_revision` enforces since #11). The
comment in `0002` that
calls the four rights "never runtime checks" predates the 2026-09-13 decision:
collection and storage are checked at ingestion, display gates the reports,
model transmission stays a recorded decision (ADR "Review follow-up of #1 and
#2"). Add the other tables only when the related MVP work requires them, as a
new numbered file.

Local setup commands are in the [main README](../README.md); the
`tests/reference/test_migrations.py`, `test_core_storage.py` and
`test_fixture_ingestion.py` suites exercise the runner and the schema against
an isolated database.
