# Database migrations

Numbered SQL files applied by `src/swing/infrastructure/migrations.py`; `swing db upgrade`
(`make db-upgrade`) and the evening job, before each fire's decision, are its callers. Nothing
applies a migration at import, on connection, when Compose starts or from the API.

- File names are `NNNN_name.sql`, numbered contiguously from `0001`; a gap, a duplicate number,
  another file ending in `.sql` (any spelling of the suffix), an unreadable or non-UTF-8 file or an
  empty directory is a discovery error.
- A file holds at least one statement and no transaction control (`BEGIN`, `COMMIT`, `END`,
  `ROLLBACK`, `ABORT`, `START TRANSACTION`, `SET TRANSACTION`, `PREPARE TRANSACTION` at statement
  position, after literals and comments are removed in one pass). The guard reads plain
  single-quoted literals only: a dollar-quoted body (`$$ … $$`, so every plpgsql function) or an
  `E'…'`/`U&'…'` literal is refused and would need the guard extended first. A file that still ends
  the runner's transaction is rolled back and refused.
- The checksum is the sha256 of the file bytes, kept in `schema_migration`. An applied file is
  immutable: a recorded version the checkout lacks, a renamed file or a changed checksum is refused
  before anything runs, so a change ships as a new file.
- The run holds the advisory lock `7233001`; each file is applied with its version record in one
  transaction. The connection must be idle. Every failure is a `MigrationError` naming the file;
  `swing db upgrade` prints it as `swing: …` and exits 1.
- The evaluation tables hold the status rules as CHECKs: a pass and only a pass carries no reason, a
  pass misses nothing, an unknown names what is missing. Add a table only when an issue's work
  requires it, as a new numbered file.
