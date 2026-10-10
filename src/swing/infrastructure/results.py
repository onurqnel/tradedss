"""Write adapter for the results of one calculation run (issue #5): one transaction per run.

`persist_run` stores what an original run produced, all or nothing: the setup version (its
definition hash compared, the approval and validity first-observation metadata, owner decision
7), the `calculation_run` row with the hashed manifest document and the canonical result hash,
the frozen setup instances, the displayed watchlist, one `funnel_evaluation` per instrument and
stage, one `reclaim_evaluation` per watchlist row with its finality from
`finality.stage6_finality`, the signal events, and the canonical result and run-record documents.
Values and thresholds live in the stored canonical document; no `feature_value` row is written.

The run arrives as `swing.replay.original.attach_result` returns it (#30): the record, the
result and the setup were checked there to describe one run, and the record was finished. The
refusals left here are storage's own: a setup version known under another definition hash, a
stage-6 triple outside the finality table, a closing revision that is not exactly one stored
row, an event row gone between its insert and its read-back (a concurrent delete), and a
stored document that does not re-hash.

A signal event is content addressed by its idempotency key (#4): a key already stored keeps its
first run and trigger, nothing is compared, and both the stored triggering revision and this
run's observation are reported, because a corrected revision may move the trigger under the
same key. The triggering revision is the stored `bar_revision` whose logical key and content
hash name the event's closing minute; anything but exactly one row is a `StoredRecordConflict`.
The stored result document is read back and must re-hash to the recorded result hash. Every
instant passes `to_utc_instant` before it is bound (#1).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, final

from psycopg import Connection
from psycopg.types.json import Jsonb

from swing.calculation.contracts import (
    bar_logical_key_text,
    calculation_run_manifest_document,
    canonical_json_bytes,
    make_setup_version,
    sha256_hex,
)
from swing.calculation.result import canonical_result_document
from swing.calculation.timebase import to_optional_utc_instant, to_utc_instant
from swing.calculation.types import SignalEvent
from swing.infrastructure.database import StoredRecordConflict, ensure_setup_version
from swing.infrastructure.finality import stage6_finality
from swing.replay.original import AttachedRun
from swing.replay.record import RunRecord, run_record_document


@final
@dataclass(frozen=True, slots=True)
class StoredEvent:
    """A signal event as the database holds it after this run, beside this run's observation."""

    idempotency_key: str
    signal_event_id: int
    recorded_by_run: str
    recorded_here: bool
    triggering_bar_revision_id: int
    event_time: datetime
    observed_bar_revision_id: int


@final
@dataclass(frozen=True, slots=True)
class StoredRun:
    """What `persist_run` wrote: the run id, the stage-6 finality per row and the events."""

    calculation_run_id: str
    finality: Mapping[str, bool]
    events: tuple[StoredEvent, ...]


def persist_run(connection: Connection[tuple[Any, ...]], *, attached: AttachedRun) -> StoredRun:
    """Store one attached run in one transaction; a refused or failed write leaves no row."""
    record, result, setup = attached.record, attached.result, attached.setup
    result_hash = record.result_hash
    assert result_hash is not None  # attach_result finished the record
    run_id = record.execution.calculation_run_id
    snapshot = result.snapshot
    reclaim = result.reclaim
    finality = (
        {}
        if reclaim is None
        else {
            evaluation.instrument_id: stage6_finality(
                evaluation.state, evaluation.status, evaluation.reason_code
            )
            for evaluation in reclaim.evaluations
        }
    )
    instance_of = {row.instrument_id: row.setup_instance for row in snapshot.watchlist}
    with connection.transaction():
        ensure_setup_version(
            connection,
            make_setup_version(
                setup_id=setup.setup_id,
                setup_version=setup.setup_version,
                definition_hash=setup.definition_hash,
                approved_by=setup.approved_by,
                effective_from=setup.valid_from,
            ),
        )
        _insert_run(connection, record, result_hash)
        for row in snapshot.watchlist:
            instance = row.setup_instance
            connection.execute(
                "INSERT INTO setup_instance (setup_instance_id, setup_id, setup_version, "
                "instrument_id, calculation_run_id, pivot, invalidation_boundary, epsilon, as_of, "
                "created_at, expires_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    instance.setup_instance_id,
                    instance.setup_id,
                    instance.setup_version,
                    instance.instrument_id,
                    instance.calculation_run_id,
                    instance.pivot,
                    instance.invalidation_boundary,
                    instance.epsilon,
                    to_utc_instant(instance.as_of),
                    to_utc_instant(instance.created_at),
                    to_utc_instant(instance.expires_at),
                ),
            )
            connection.execute(
                "INSERT INTO watchlist_row (calculation_run_id, rank, instrument_id, sector, "
                "sector_relative_strength, relative_return, base_width, median_dollar_volume, "
                "setup_instance_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    run_id,
                    row.rank,
                    row.instrument_id,
                    row.sector,
                    row.sector_relative_strength,
                    row.relative_return,
                    row.base_width,
                    row.median_dollar_volume,
                    instance.setup_instance_id,
                ),
            )
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO funnel_evaluation (calculation_run_id, instrument_id, stage, status, "
                "reason_code, missing) VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (
                        run_id,
                        evaluation.instrument_id,
                        evaluation.stage.value,
                        evaluation.status.value,
                        None if evaluation.reason_code is None else evaluation.reason_code.value,
                        list(evaluation.missing),
                    )
                    for evaluation in snapshot.evaluations
                ],
            )
        events: tuple[StoredEvent, ...] = ()
        if reclaim is not None:
            with connection.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO reclaim_evaluation (calculation_run_id, instrument_id, "
                    "setup_instance_id, rank, as_of, state, status, reason_code, missing, "
                    "intervals_expected, intervals_available, is_final) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    [
                        (
                            run_id,
                            evaluation.instrument_id,
                            instance_of[evaluation.instrument_id].setup_instance_id,
                            evaluation.rank,
                            to_utc_instant(reclaim.as_of),
                            evaluation.state.value,
                            evaluation.status.value,
                            None
                            if evaluation.reason_code is None
                            else evaluation.reason_code.value,
                            list(evaluation.missing),
                            evaluation.intervals_expected,
                            evaluation.intervals_available,
                            finality[evaluation.instrument_id],
                        )
                        for evaluation in reclaim.evaluations
                    ],
                )
            created_at = to_utc_instant(snapshot.created_at)
            events = tuple(
                _store_event(connection, event, run_id=run_id, created_at=created_at)
                for event in reclaim.events
            )
        connection.execute(
            "INSERT INTO calculation_result (calculation_run_id, result_document, "
            "run_record_document) VALUES (%s, %s, %s)",
            (run_id, Jsonb(canonical_result_document(result)), Jsonb(run_record_document(record))),
        )
        stored = connection.execute(
            "SELECT result_document FROM calculation_result WHERE calculation_run_id = %s",
            (run_id,),
        ).fetchone()
        if stored is None or sha256_hex(canonical_json_bytes(stored[0])) != result_hash:
            raise StoredRecordConflict(
                f"the stored result document of run {run_id} does not re-hash to {result_hash}"
            )
    return StoredRun(calculation_run_id=run_id, finality=finality, events=events)


def _insert_run(
    connection: Connection[tuple[Any, ...]], record: RunRecord, result_hash: str
) -> None:
    manifest = record.manifest
    execution = record.execution
    connection.execute(
        "INSERT INTO calculation_run (calculation_run_id, manifest_hash, run_mode, as_of, "
        "dataset_manifest_hash, setup_id, setup_version, setup_definition_hash, code_revision, "
        "code_revision_dirty, dependency_lock_hash, configuration_hash, numeric_policy_version, "
        "time_policy_version, calendar_version, tzdata_version, "
        "canonical_output_contract_version, started_at, finished_at, canonical_result_hash, "
        "canonical_document) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
        "%s, %s, %s, %s, %s, %s, %s)",
        (
            execution.calculation_run_id,
            manifest.manifest_hash,
            int(manifest.run_mode),
            to_utc_instant(manifest.as_of),
            manifest.dataset_manifest_hash,
            manifest.setup_id,
            manifest.setup_version,
            manifest.setup_definition_hash,
            manifest.code_revision,
            manifest.code_revision_dirty,
            manifest.dependency_lock_hash,
            manifest.configuration_hash,
            manifest.numeric_policy_version,
            manifest.time_policy_version,
            manifest.calendar_version,
            manifest.tzdata_version,
            manifest.canonical_output_contract_version,
            to_utc_instant(execution.started_at),
            to_optional_utc_instant(execution.finished_at),
            result_hash,
            Jsonb(calculation_run_manifest_document(manifest)),
        ),
    )


def _triggering_revision(connection: Connection[tuple[Any, ...]], event: SignalEvent) -> int:
    key = event.closing_revision_key
    rows = connection.execute(
        "SELECT bar_revision_id FROM bar_revision WHERE instrument_id = %s AND feed = %s "
        "AND timeframe = %s AND interval_start = %s AND price_basis = %s AND content_hash = %s",
        (
            key.instrument_id,
            key.feed,
            key.timeframe.value,
            to_utc_instant(key.interval_start),
            key.price_basis.value,
            event.closing_revision_hash,
        ),
    ).fetchall()
    if len(rows) != 1:
        raise StoredRecordConflict(
            f"the closing revision {bar_logical_key_text(key)} {event.closing_revision_hash[:12]} "
            f"of the event {event.idempotency_key[:12]} matches {len(rows)} stored bar revisions; "
            "the archive and the database disagree"
        )
    return int(rows[0][0])


def _store_event(
    connection: Connection[tuple[Any, ...]],
    event: SignalEvent,
    *,
    run_id: str,
    created_at: datetime,
) -> StoredEvent:
    observed = _triggering_revision(connection, event)
    inserted = connection.execute(
        "INSERT INTO signal_event (idempotency_key, calculation_run_id, setup_instance_id, "
        "instrument_id, triggering_bar_revision_id, event_kind, event_time, created_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (idempotency_key) DO NOTHING RETURNING signal_event_id",
        (
            event.idempotency_key,
            run_id,
            event.setup_instance_id,
            event.instrument_id,
            observed,
            event.event_kind.value,
            to_utc_instant(event.event_time),
            created_at,
        ),
    ).fetchone()
    stored = connection.execute(
        "SELECT signal_event_id, calculation_run_id, triggering_bar_revision_id, event_time "
        "FROM signal_event WHERE idempotency_key = %s",
        (event.idempotency_key,),
    ).fetchone()
    if stored is None:  # only a concurrent delete could reach this
        raise StoredRecordConflict(f"the event {event.idempotency_key[:12]} was not stored")
    return StoredEvent(
        idempotency_key=event.idempotency_key,
        signal_event_id=int(stored[0]),
        recorded_by_run=str(stored[1]),
        recorded_here=inserted is not None,
        triggering_bar_revision_id=int(stored[2]),
        event_time=stored[3],
        observed_bar_revision_id=observed,
    )
