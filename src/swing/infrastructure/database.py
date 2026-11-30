"""Plain psycopg adapter: one connection contract (UTC session) and the write adapters.

No connection is opened at import time. Every instant passes `to_utc_instant` before it is
bound, because psycopg dumps a naive datetime as `timestamp` and the server would complete
it with the session zone silently (measured).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Final, final

import psycopg
from psycopg import Connection, sql
from psycopg.types.json import Jsonb

from swing.calculation.contracts import bar_logical_key_text, dataset_manifest_document
from swing.calculation.timebase import to_optional_utc_instant, to_utc_instant
from swing.calculation.types import (
    BarRevision,
    ContentRevision,
    DatasetManifest,
    ExtractionRun,
    IdentifierHistory,
    IndexMembership,
    IngestionAttempt,
    Instrument,
    LLMExtractedRawData,
    RawObjectRef,
    SectorMembership,
    SetupVersion,
    SourceRecord,
)
from swing.infrastructure.settings import DatabaseSettings


class DatabaseSessionError(Exception):
    """The server accepted the connection but refused a session setting the adapters need."""


def connect(settings: DatabaseSettings, *, autocommit: bool = False) -> Connection[tuple[Any, ...]]:
    """Open a connection with the session time zone fixed to UTC, the server verified against
    the settings' root certificate when they name one (libpq's default never checks it).

    A failed connection is a `DatabaseSessionError` with psycopg's message and no chained
    cause: psycopg's own frames carry the connection parameters, password included, and
    a traceback printer must never see them.
    """
    tls: dict[str, Any] = (
        {}
        if settings.sslrootcert is None
        else {"sslmode": "verify-full", "sslrootcert": settings.sslrootcert}
    )
    try:
        connection = psycopg.connect(
            host=settings.host,
            port=settings.port,
            dbname=settings.dbname,
            user=settings.user,
            password=settings.password,
            options="-c TimeZone=UTC",
            autocommit=autocommit,
            **tls,
        )
    except psycopg.OperationalError as error:
        raise DatabaseSessionError(f"database connection failed: {error}") from None
    if connection.info.parameter_status("TimeZone") != "UTC":
        connection.close()
        raise DatabaseSessionError("the database session did not accept TimeZone=UTC")
    return connection


def try_session_lock(connection: Connection[tuple[Any, ...]], key: int) -> bool:
    """Take the session advisory lock `key` without waiting: True when this session holds it
    now, until the session ends; False when another session holds it."""
    with connection.transaction():
        row = connection.execute("SELECT pg_try_advisory_lock(%s)", (key,)).fetchone()
    return row is not None and row[0] is True


class StoredRecordConflict(Exception):
    """A record with this identity exists with different content; nothing is overwritten."""


@final
@dataclass(frozen=True, slots=True)
class EnsuredTable:
    """The idempotency policy of one table.

    `key` selects the stored row, `compared` must be equal on conflict, `extra` is inserted
    with the row but never compared (first-observation metadata), `conflict` is the
    `ON CONFLICT` target.
    """

    table: str
    key: tuple[str, ...]
    compared: tuple[str, ...]
    conflict: str
    extra: tuple[str, ...] = ()


_ENSURED_TABLES: Final = (
    EnsuredTable(
        "raw_object",
        ("content_hash",),
        ("byte_length", "media_type"),
        "(content_hash)",
        extra=("uri", "provider", "received_at", "ready_at"),
    ),
    EnsuredTable(
        "instrument",
        ("instrument_id",),
        ("instrument_type", "currency", "issuer_name"),
        "(instrument_id)",
    ),
    EnsuredTable(
        "identifier_history",
        ("instrument_id", "symbol", "exchange", "valid_from", "mapping_version"),
        ("valid_to", "known_at", "source"),
        "ON CONSTRAINT identifier_history_binding",
    ),
    EnsuredTable(
        "sector_membership",
        ("instrument_id", "sector", "valid_from", "mapping_version"),
        ("valid_to", "known_at", "source"),
        "ON CONSTRAINT sector_membership_binding",
    ),
    # a binding's row learned later is another row, so `known_at` is part of the identity and
    # only the end is compared; the source names the list
    EnsuredTable(
        "index_membership",
        ("instrument_id", "index_id", "valid_from", "source", "known_at"),
        ("valid_to",),
        "ON CONSTRAINT index_membership_binding",
    ),
    EnsuredTable(
        "source",
        ("source_id",),
        (
            "platform",
            "platform_user_id",
            "display_name",
            "rights_collection",
            "rights_model_transmission",
            "rights_storage",
            "rights_display",
            "rights_note",
            "rights_decided_at",
        ),
        "(source_id)",
    ),
    EnsuredTable(
        "content_revision",
        ("content_revision_id",),
        (
            "source_id",
            "platform_content_id",
            "language",
            "published_at",
            "edited_at",
            "received_at",
            "ready_at",
            "raw_object_hash",
            "content_hash",
            "retention_until",
        ),
        "(content_revision_id)",
    ),
    EnsuredTable(
        "extraction_run",
        ("extraction_run_id",),
        (
            "extractor_type",
            "model_identity",
            "prompt_version",
            "schema_version",
            "input_hash",
            "output_hash",
            "started_at",
            "finished_at",
        ),
        "(extraction_run_id)",
    ),
    # a version is its definition hash; the approval and the validity lie outside the hashed
    # definition and are set in place, so they are metadata
    EnsuredTable(
        "setup_version",
        ("setup_id", "setup_version"),
        ("definition_hash",),
        "(setup_id, setup_version)",
        extra=("approved_by", "effective_from"),
    ),
    # an entry's exact bytes, whose hash the next entry holds
    EnsuredTable(
        "track_record_entry",
        ("setup_id", "session_date", "setup_version"),
        ("entry",),
        "(setup_id, session_date, setup_version)",
    ),
    EnsuredTable(
        "track_record_time_stamp",
        ("setup_id", "session_date", "setup_version"),
        ("token",),
        "(setup_id, session_date, setup_version)",
    ),
)
ENSURED: Final[Mapping[str, EnsuredTable]] = {spec.table: spec for spec in _ENSURED_TABLES}


def _differing_columns(
    names: Sequence[str], mine: Sequence[Any], stored: Sequence[Any]
) -> list[str]:
    """The compared columns whose stored value differs, in the spec's order."""
    return [
        name for name, value, theirs in zip(names, mine, stored, strict=True) if value != theirs
    ]


def _ensure(
    connection: Connection[tuple[Any, ...]],
    spec: EnsuredTable,
    *,
    key: tuple[Any, ...],
    content: tuple[Any, ...],
    extra: tuple[Any, ...] = (),
) -> bool:
    """Insert once; an identical existing row returns False, a differing one is a conflict."""
    columns = (*spec.key, *spec.compared, *spec.extra)
    insert = sql.SQL(
        "INSERT INTO {table} ({columns}) VALUES ({values}) "
        "ON CONFLICT {conflict} DO NOTHING RETURNING 1"
    ).format(
        table=sql.Identifier(spec.table),
        columns=sql.SQL(", ").join(sql.Identifier(name) for name in columns),
        values=sql.SQL(", ").join(sql.Placeholder() for _ in columns),
        conflict=sql.SQL(spec.conflict),
    )
    if connection.execute(insert, (*key, *content, *extra)).fetchone() is not None:
        return True
    select = sql.SQL("SELECT {columns} FROM {table} WHERE {where}").format(
        columns=sql.SQL(", ").join(sql.Identifier(name) for name in spec.compared),
        table=sql.Identifier(spec.table),
        where=sql.SQL(" AND ").join(
            sql.SQL("{} = {}").format(sql.Identifier(name), sql.Placeholder()) for name in spec.key
        ),
    )
    stored = connection.execute(select, key).fetchone()
    identity = ", ".join(f"{name}={value!r}" for name, value in zip(spec.key, key, strict=True))
    if stored is None:
        raise StoredRecordConflict(
            f"{spec.table} ({identity}) conflicted with a row outside its identity columns"
        )
    differing = _differing_columns(spec.compared, content, stored)
    if differing:
        raise StoredRecordConflict(
            f"{spec.table} ({identity}) exists with different {', '.join(differing)}"
        )
    return False


def ensure_instrument(connection: Connection[tuple[Any, ...]], instrument: Instrument) -> bool:
    return _ensure(
        connection,
        ENSURED["instrument"],
        key=(instrument.instrument_id,),
        content=(instrument.instrument_type, instrument.currency, instrument.issuer_name),
    )


def insert_raw_object(connection: Connection[tuple[Any, ...]], ref: RawObjectRef) -> bool:
    """Store a content-addressed raw object; identical bytes already stored return False.

    The uri, provider and receipt times of the first observation stay; a later delivery of
    the same bytes under another name is the same object.
    """
    return _ensure(
        connection,
        ENSURED["raw_object"],
        key=(ref.content_hash,),
        content=(ref.byte_length, ref.media_type),
        extra=(
            ref.uri,
            ref.provider,
            to_utc_instant(ref.received_at),
            to_utc_instant(ref.ready_at),
        ),
    )


def insert_identifier_history(
    connection: Connection[tuple[Any, ...]], history: IdentifierHistory
) -> bool:
    return _ensure(
        connection,
        ENSURED["identifier_history"],
        key=(
            history.instrument_id,
            history.symbol,
            history.exchange,
            to_utc_instant(history.valid_from),
            history.mapping_version,
        ),
        content=(
            to_optional_utc_instant(history.valid_to),
            to_utc_instant(history.known_at),
            history.source,
        ),
    )


def insert_sector_membership(
    connection: Connection[tuple[Any, ...]], membership: SectorMembership
) -> bool:
    return _ensure(
        connection,
        ENSURED["sector_membership"],
        key=(
            membership.instrument_id,
            membership.sector,
            to_utc_instant(membership.valid_from),
            membership.mapping_version,
        ),
        content=(
            to_optional_utc_instant(membership.valid_to),
            to_utc_instant(membership.known_at),
            membership.source,
        ),
    )


def insert_index_membership(
    connection: Connection[tuple[Any, ...]], membership: IndexMembership
) -> bool:
    return _ensure(
        connection,
        ENSURED["index_membership"],
        key=(
            membership.instrument_id,
            membership.index_id,
            to_utc_instant(membership.valid_from),
            membership.source,
            to_utc_instant(membership.known_at),
        ),
        content=(to_optional_utc_instant(membership.valid_to),),
    )


_BAR_REVISION_INSERT: Final = (
    "INSERT INTO bar_revision (instrument_id, feed, timeframe, interval_start, price_basis, "
    "interval_end, open, high, low, close, volume, is_closed, quality_status, "
    "provider_available_at, received_at, ready_at, raw_object_hash, content_hash) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
    "ON CONFLICT ON CONSTRAINT bar_revision_observation DO NOTHING RETURNING bar_revision_id"
)
# The content of an observation is the hashed OHLCV text and `is_closed`; `interval_end` and
# `quality_status` must agree on a re-delivery, and the stored values are compared too so a
# caller that kept a stale hash is caught. Receipt times, the provider availability and the raw
# object are first-observation metadata. The compared columns are positions 5..12 of
# `_BAR_REVISION_INSERT`'s column list, in that order, so one parameter tuple serves the insert,
# the key and the comparison.
_BAR_REVISION_COMPARED: Final = (
    "interval_end",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "is_closed",
    "quality_status",
)
_BAR_REVISION_KEY_SLICE: Final = slice(0, 5)
_BAR_REVISION_COMPARED_SLICE: Final = slice(5, 13)
_BAR_REVISION_STORED: Final = (
    "SELECT k.ordinality, b.interval_end, b.open, b.high, b.low, b.close, b.volume, "
    "b.is_closed, b.quality_status FROM unnest(%s::text[], %s::text[], %s::text[], "
    "%s::timestamptz[], %s::text[], %s::text[]) WITH ORDINALITY AS k(instrument_id, feed, "
    "timeframe, interval_start, price_basis, content_hash, ordinality) JOIN bar_revision b ON "
    "(b.instrument_id, b.feed, b.timeframe, b.interval_start, b.price_basis, b.content_hash) "
    "= (k.instrument_id, k.feed, k.timeframe, k.interval_start, k.price_basis, k.content_hash)"
)


def _bar_revision_parameters(revision: BarRevision) -> tuple[Any, ...]:
    key = revision.key
    return (
        key.instrument_id,
        key.feed,
        key.timeframe.value,
        to_utc_instant(key.interval_start),
        key.price_basis.value,
        to_utc_instant(revision.interval_end),
        revision.open,
        revision.high,
        revision.low,
        revision.close,
        revision.volume,
        revision.is_closed,
        revision.quality_status.value,
        to_optional_utc_instant(revision.provider_available_at),
        to_utc_instant(revision.received_at),
        to_utc_instant(revision.ready_at),
        revision.raw_object_hash,
        revision.content_hash,
    )


def _check_existing_bar_revisions(
    connection: Connection[tuple[Any, ...]],
    revisions: Sequence[BarRevision],
    parameters: Sequence[tuple[Any, ...]],
    existing: Sequence[int],
) -> None:
    """Compare every revision the insert skipped with the stored row under its observation key."""
    columns: list[list[Any]] = [[], [], [], [], [], []]
    for index in existing:
        key_values = (*parameters[index][_BAR_REVISION_KEY_SLICE], parameters[index][-1])
        for column, value in zip(columns, key_values, strict=True):
            column.append(value)
    stored = {
        int(row[0]): tuple(row[1:])
        for row in connection.execute(_BAR_REVISION_STORED, tuple(columns)).fetchall()
    }
    for position, index in enumerate(existing, start=1):
        revision = revisions[index]
        label = f"bar {bar_logical_key_text(revision.key)} content {revision.content_hash[:12]}"
        if position not in stored:
            raise StoredRecordConflict(f"{label} conflicted but no stored observation was found")
        differing = _differing_columns(
            _BAR_REVISION_COMPARED,
            parameters[index][_BAR_REVISION_COMPARED_SLICE],
            stored[position],
        )
        if differing:
            raise StoredRecordConflict(f"{label} exists with different {', '.join(differing)}")


def insert_bar_revision(
    connection: Connection[tuple[Any, ...]], revision: BarRevision
) -> int | None:
    """Insert one observed revision; the same content under the same key returns None."""
    parameters = _bar_revision_parameters(revision)
    row = connection.execute(_BAR_REVISION_INSERT, parameters).fetchone()
    if row is None:
        _check_existing_bar_revisions(connection, (revision,), (parameters,), (0,))
        return None
    return int(row[0])


def insert_bar_revisions(
    connection: Connection[tuple[Any, ...]], revisions: Sequence[BarRevision]
) -> tuple[int, int]:
    """Insert many observations in one round trip; returns (inserted, already existing)."""
    if not revisions:
        return (0, 0)
    parameters = [_bar_revision_parameters(revision) for revision in revisions]
    existing: list[int] = []
    with connection.cursor() as cursor:
        cursor.executemany(_BAR_REVISION_INSERT, parameters, returning=True)
        index = 0
        while True:
            if cursor.fetchone() is None:
                existing.append(index)
            index += 1
            if not cursor.nextset():
                break
    if existing:
        _check_existing_bar_revisions(connection, revisions, parameters, existing)
    return (len(revisions) - len(existing), len(existing))


def registered_manifest_hash(
    connection: Connection[tuple[Any, ...]], dataset_id: str, dataset_version: str
) -> str | None:
    """The manifest hash registered under a dataset identity, or None when it is free."""
    row = connection.execute(
        "SELECT manifest_hash FROM dataset_manifest WHERE dataset_id = %s AND dataset_version = %s",
        (dataset_id, dataset_version),
    ).fetchone()
    return None if row is None else str(row[0])


def insert_dataset_manifest(
    connection: Connection[tuple[Any, ...]], manifest: DatasetManifest
) -> bool:
    """Register a dataset by its manifest hash; the same hash is one dataset."""
    document = dataset_manifest_document(manifest)
    row = connection.execute(
        "INSERT INTO dataset_manifest (manifest_hash, dataset_id, dataset_version, "
        "coverage_start, coverage_end, numeric_policy_version, time_policy_version, "
        "canonical_document) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (manifest_hash) DO NOTHING RETURNING manifest_hash",
        (
            manifest.manifest_hash,
            manifest.dataset_id,
            manifest.dataset_version,
            manifest.coverage_start,
            manifest.coverage_end,
            manifest.numeric_policy_version,
            manifest.time_policy_version,
            Jsonb(document),
        ),
    ).fetchone()
    if row is None:
        return False
    with connection.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO dataset_manifest_input (manifest_hash, input_kind, input_ref, "
            "content_hash) VALUES (%s, %s, %s, %s)",
            [
                (manifest.manifest_hash, item.input_kind, item.input_ref, item.content_hash)
                for item in manifest.inputs
            ],
        )
    return True


def insert_ingestion_attempt(
    connection: Connection[tuple[Any, ...]], attempt: IngestionAttempt
) -> int:
    row = connection.execute(
        "INSERT INTO ingestion_attempt (raw_object_hash, input_kind, feed, grammar_version, "
        "started_at, finished_at, status, rows_read, revisions_inserted, revisions_existing, "
        "error) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "RETURNING ingestion_attempt_id",
        (
            attempt.raw_object_hash,
            attempt.input_kind,
            attempt.feed,
            attempt.grammar_version,
            to_utc_instant(attempt.started_at),
            to_utc_instant(attempt.finished_at),
            attempt.status,
            attempt.rows_read,
            attempt.revisions_inserted,
            attempt.revisions_existing,
            attempt.error,
        ),
    ).fetchone()
    if row is None:  # only a trigger suppressing the row could reach this
        raise psycopg.ProgrammingError("ingestion_attempt insert returned no row")
    return int(row[0])


def ensure_source(connection: Connection[tuple[Any, ...]], source: SourceRecord) -> bool:
    return _ensure(
        connection,
        ENSURED["source"],
        key=(source.source_id,),
        content=(
            source.platform,
            source.platform_user_id,
            source.display_name,
            source.rights_collection,
            source.rights_model_transmission,
            source.rights_storage,
            source.rights_display,
            source.rights_note,
            to_utc_instant(source.rights_decided_at),
        ),
    )


def ensure_content_revision(
    connection: Connection[tuple[Any, ...]], revision: ContentRevision
) -> bool:
    """A revision id names one content forever; a different value under it is a conflict."""
    return _ensure(
        connection,
        ENSURED["content_revision"],
        key=(revision.content_revision_id,),
        content=(
            revision.source_id,
            revision.platform_content_id,
            revision.language,
            to_optional_utc_instant(revision.published_at),
            to_optional_utc_instant(revision.edited_at),
            to_utc_instant(revision.received_at),
            to_utc_instant(revision.ready_at),
            revision.raw_object_hash,
            revision.content_hash,
            to_optional_utc_instant(revision.retention_until),
        ),
    )


def ensure_extraction_run(connection: Connection[tuple[Any, ...]], run: ExtractionRun) -> bool:
    return _ensure(
        connection,
        ENSURED["extraction_run"],
        key=(run.extraction_run_id,),
        content=(
            run.extractor_type,
            run.model_identity,
            run.prompt_version,
            run.schema_version,
            run.input_hash,
            run.output_hash,
            to_utc_instant(run.started_at),
            to_utc_instant(run.finished_at),
        ),
    )


def ensure_setup_version(connection: Connection[tuple[Any, ...]], version: SetupVersion) -> bool:
    """A different definition hash under the same id and version is a conflict; the approval
    and `effective_from` are first-observation metadata."""
    return _ensure(
        connection,
        ENSURED["setup_version"],
        key=(version.setup_id, version.setup_version),
        content=(version.definition_hash,),
        extra=(version.approved_by, to_utc_instant(version.effective_from)),
    )


def ensure_track_record_entry(
    connection: Connection[tuple[Any, ...]],
    *,
    setup_id: str,
    session_date: date,
    setup_version: str,
    entry: bytes,
) -> bool:
    """Other bytes under the same setup, session and version are a conflict."""
    return _ensure(
        connection,
        ENSURED["track_record_entry"],
        key=(setup_id, session_date, setup_version),
        content=(entry,),
    )


def ensure_track_record_time_stamp(
    connection: Connection[tuple[Any, ...]],
    *,
    setup_id: str,
    session_date: date,
    setup_version: str,
    token: bytes,
) -> bool:
    """Another token for the same entry is a conflict."""
    return _ensure(
        connection,
        ENSURED["track_record_time_stamp"],
        key=(setup_id, session_date, setup_version),
        content=(token,),
    )


def insert_claim(
    connection: Connection[tuple[Any, ...]],
    claim: LLMExtractedRawData,
    *,
    payload_hash: str,
    review_status: str = "pending",
) -> bool:
    """Store a validated raw claim once per run and payload; the value stays text."""
    row = connection.execute(
        "INSERT INTO claim (extraction_run_id, source_revision_id, raw_value_text, "
        "evidence_start, evidence_end, published_at, received_at, payload_hash, review_status) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT ON CONSTRAINT claim_identity DO NOTHING RETURNING claim_id",
        (
            claim.extraction_run_id,
            claim.source_revision_id,
            claim.raw_value_text,
            claim.evidence_start,
            claim.evidence_end,
            to_optional_utc_instant(claim.published_at),
            to_utc_instant(claim.received_at),
            payload_hash,
            review_status,
        ),
    ).fetchone()
    return row is not None
