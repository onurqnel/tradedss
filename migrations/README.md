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
constraints matching the enums in `src/swing/calculation/types.py`
(`status`: `StageStatus` in `src/swing/calculation/reasons.py`).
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
than its interval ends, the rule `make_bar_revision` enforces since #11).
`0005_run_results.sql` (issue #5) adds the stored results of a run:
`calculation_result` (the run's canonical-output-v1 document and its run record,
`run-record-v1` under #5, `run-record-v2` since #7 and `run-record-v3` since #13,
while the immutable file's
comment keeps the #5 name; the result hash stays in
`calculation_run.canonical_result_hash`),
`funnel_evaluation` (status, reason and missing names per instrument and
stage), `watchlist_row` and `reclaim_evaluation` (stage 6 per watchlist row,
with an `is_final` whose CHECK mirrors `swing.infrastructure.finality`), plus
`calculation_run_id_plain` (no `:` in a run id) and `setup_instance_join` (an
instance id is the run id, `:` and the instrument id). NOT NULL holds on every
new column except `reason_code`. Both evaluation tables hold the status rules
as CHECKs: a pass and only a pass carries no reason (`funnel_evaluation_reason`,
`reclaim_evaluation_reason`), a pass misses nothing (`funnel_evaluation_pass`,
`reclaim_evaluation_complete`), an unknown names what is missing
(`funnel_evaluation_unknown`, `reclaim_evaluation_unknown`), and in stage 6
reclaimed is exactly a pass (`reclaim_evaluation_pass`). `feature_value` stays
unwritten: values and thresholds live in the stored canonical document (ADR
"[Demo CLI, run persistence and reports](../docs/architecture-decisions.md#demo-cli-run-persistence-and-reports-2026-09-13-issue-5)").
The comment in `0002` that
calls the four rights "never runtime checks" predates the 2026-09-13 decision:
collection and storage are checked at ingestion, display gates the reports,
model transmission stays a recorded decision (ADR "Review follow-up of #1 and
#2"). `0006_stage6_completeness.sql` (issue #13) replaces
`reclaim_evaluation_finality`: INVALID `interval_missing` is final, because stage 6
produces it only from the session's completeness instant on, as
`swing.infrastructure.finality` says. It validates the rows already stored, so a
stored open `interval_missing` row stops it. `0007_sector_cut_unknown.sql`
(issue #19) replaces the `funnel_evaluation` reason vocabulary CHECK, which 0005
left unnamed and PostgreSQL named `funnel_evaluation_reason_code_check`, under
that name with the stage-1 reason `sector_cut_unknown` added; the new list
contains the old one, so its validation of the stored rows cannot fail.
`0008_trend_close_not_above_ema.sql` (issue #34) replaces that CHECK again under
the same name with the stage-2 reason `trend_close_not_above_ema` of the count
form's EMA trend leg added; the new list contains 0007's, so its validation of
the stored rows cannot fail either. `0009_market_gate.sql` (issue #35) replaces
it once more under the same name with the two stage-5 reasons of the market
gate added, `market_index_not_above_ema` and `market_volatility_not_below_max`;
the new list contains 0008's. `0010_nullable_watchlist_values.sql` (issue #36)
drops the NOT NULL that 0005 put on `watchlist_row.sector_relative_strength`
and `base_width`: under a setup's `gates` key both are context that may be
unknown, stored as NULL; every stored row satisfies the weaker rule.
`0011_index_membership.sql` (issue #40) adds `index_membership`, the dated
index bindings of the `index_membership_file` input kind, keyed on
(`instrument_id`, `index_id`, `valid_from`, `source`, `known_at`) with
`index_membership_validity` (`valid_to` after `valid_from`): a binding's row
learned later is a second row, never a change of the first, and `valid_to`
is the compared column (`database.ENSURED`). It replaces the reason CHECK once
more under the same name with the universe reasons `universe_not_index_member`
and `index_membership_unknown` added; the new list contains 0009's. Add
another table of the data model only
when an issue's work requires it, as a new numbered file.

Local setup commands are in [docs/development.md](../docs/development.md); the
`tests/reference/test_migrations.py`, `test_core_storage.py`,
`test_fixture_ingestion.py` and `test_results_persistence.py` suites exercise
the runner and the schema against an isolated database.
