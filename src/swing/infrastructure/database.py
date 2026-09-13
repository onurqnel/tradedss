"""Plain psycopg adapter: one connection contract (UTC session) and the #1 write adapters.

No connection is opened at import time. Every instant passes `to_utc_instant` before it is
bound, because psycopg dumps a naive datetime as `timestamp` and the server would complete
it with the session zone silently (measured 2026-09-10).
"""

from collections.abc import Sequence
from typing import Any, Final

import psycopg
from psycopg import Connection
from psycopg.types.json import Jsonb

from swing.calculation.contracts import dataset_manifest_document
from swing.calculation.timebase import to_optional_utc_instant, to_utc_instant
from swing.calculation.types import (
    BarRevision,
    ContentRevision,
    DatasetManifest,
    ExtractionRun,
    IdentifierHistory,
    IngestionAttempt,
    Instrument,
    LLMExtractedRawData,
    RawObjectRef,
    SectorMembership,
    SourceRecord,
)
from swing.infrastructure.settings import DatabaseSettings


class DatabaseSessionError(Exception):
    """The server accepted the connection but refused a session setting the adapters need."""


def connect(settings: DatabaseSettings, *, autocommit: bool = False) -> Connection[tuple[Any, ...]]:
    """Open a loopback connection with the session time zone fixed to UTC."""
    connection = psycopg.connect(
        host=settings.host,
        port=settings.port,
        dbname=settings.dbname,
        user=settings.user,
        password=settings.password,
        options="-c TimeZone=UTC",
        autocommit=autocommit,
    )
    if connection.info.parameter_status("TimeZone") != "UTC":
        connection.close()
        raise DatabaseSessionError("the database session did not accept TimeZone=UTC")
    return connection


def insert_instrument(connection: Connection[tuple[Any, ...]], instrument: Instrument) -> None:
    connection.execute(
        "INSERT INTO instrument (instrument_id, instrument_type, currency, issuer_name) "
        "VALUES (%s, %s, %s, %s)",
        (
            instrument.instrument_id,
            instrument.instrument_type,
            instrument.currency,
            instrument.issuer_name,
        ),
    )


def insert_raw_object(connection: Connection[tuple[Any, ...]], ref: RawObjectRef) -> bool:
    """Store a content-addressed raw object; identical bytes already stored return False."""
    row = connection.execute(
        "INSERT INTO raw_object (content_hash, uri, provider, media_type, byte_length, "
        "received_at, ready_at) VALUES (%s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (content_hash) DO NOTHING RETURNING content_hash",
        (
            ref.content_hash,
            ref.uri,
            ref.provider,
            ref.media_type,
            ref.byte_length,
            to_utc_instant(ref.received_at),
            to_utc_instant(ref.ready_at),
        ),
    ).fetchone()
    return row is not None


def insert_bar_revision(
    connection: Connection[tuple[Any, ...]], revision: BarRevision
) -> int | None:
    """Insert one observed revision; the same content under the same key returns None."""
    key = revision.key
    row = connection.execute(
        "INSERT INTO bar_revision (instrument_id, feed, timeframe, interval_start, "
        "price_basis, interval_end, open, high, low, close, volume, is_closed, "
        "quality_status, provider_available_at, received_at, ready_at, raw_object_hash, "
        "content_hash) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
        "%s, %s, %s) ON CONFLICT ON CONSTRAINT bar_revision_observation DO NOTHING "
        "RETURNING bar_revision_id",
        (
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
        ),
    ).fetchone()
    return None if row is None else int(row[0])


class StoredRecordConflict(Exception):
    """A record with this identity exists with different content; nothing is overwritten."""


def ensure_instrument(connection: Connection[tuple[Any, ...]], instrument: Instrument) -> bool:
    """Insert once; an identical existing row returns False, a differing one is a conflict."""
    row = connection.execute(
        "INSERT INTO instrument (instrument_id, instrument_type, currency, issuer_name) "
        "VALUES (%s, %s, %s, %s) ON CONFLICT (instrument_id) DO NOTHING RETURNING instrument_id",
        (
            instrument.instrument_id,
            instrument.instrument_type,
            instrument.currency,
            instrument.issuer_name,
        ),
    ).fetchone()
    if row is not None:
        return True
    stored = connection.execute(
        "SELECT instrument_type, currency, issuer_name FROM instrument WHERE instrument_id = %s",
        (instrument.instrument_id,),
    ).fetchone()
    if stored != (instrument.instrument_type, instrument.currency, instrument.issuer_name):
        raise StoredRecordConflict(
            f"instrument {instrument.instrument_id} exists with different content"
        )
    return False


def insert_identifier_history(
    connection: Connection[tuple[Any, ...]], history: IdentifierHistory
) -> bool:
    row = connection.execute(
        "INSERT INTO identifier_history (instrument_id, symbol, exchange, valid_from, valid_to, "
        "known_at, source, mapping_version) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT ON CONSTRAINT identifier_history_binding DO NOTHING "
        "RETURNING identifier_history_id",
        (
            history.instrument_id,
            history.symbol,
            history.exchange,
            to_utc_instant(history.valid_from),
            to_optional_utc_instant(history.valid_to),
            to_utc_instant(history.known_at),
            history.source,
            history.mapping_version,
        ),
    ).fetchone()
    return row is not None


def insert_sector_membership(
    connection: Connection[tuple[Any, ...]], membership: SectorMembership
) -> bool:
    row = connection.execute(
        "INSERT INTO sector_membership (instrument_id, sector, valid_from, valid_to, known_at, "
        "source, mapping_version) VALUES (%s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT ON CONSTRAINT sector_membership_binding DO NOTHING "
        "RETURNING sector_membership_id",
        (
            membership.instrument_id,
            membership.sector,
            to_utc_instant(membership.valid_from),
            to_optional_utc_instant(membership.valid_to),
            to_utc_instant(membership.known_at),
            membership.source,
            membership.mapping_version,
        ),
    ).fetchone()
    return row is not None


_BAR_REVISION_INSERT: Final = (
    "INSERT INTO bar_revision (instrument_id, feed, timeframe, interval_start, price_basis, "
    "interval_end, open, high, low, close, volume, is_closed, quality_status, "
    "provider_available_at, received_at, ready_at, raw_object_hash, content_hash) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
    "ON CONFLICT ON CONSTRAINT bar_revision_observation DO NOTHING RETURNING bar_revision_id"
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


def insert_bar_revisions(
    connection: Connection[tuple[Any, ...]], revisions: Sequence[BarRevision]
) -> tuple[int, int]:
    """Insert many observations in one round trip; returns (inserted, already existing)."""
    if not revisions:
        return (0, 0)
    parameters = [_bar_revision_parameters(revision) for revision in revisions]
    inserted = 0
    with connection.cursor() as cursor:
        cursor.executemany(_BAR_REVISION_INSERT, parameters, returning=True)
        while True:
            if cursor.fetchone() is not None:
                inserted += 1
            if not cursor.nextset():
                break
    return (inserted, len(revisions) - inserted)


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
    if row is None:
        raise StoredRecordConflict("ingestion_attempt insert returned no id")
    return int(row[0])


def ensure_source(connection: Connection[tuple[Any, ...]], source: SourceRecord) -> bool:
    values = (
        source.platform,
        source.platform_user_id,
        source.display_name,
        source.rights_collection,
        source.rights_model_transmission,
        source.rights_storage,
        source.rights_display,
        source.rights_note,
        to_utc_instant(source.rights_decided_at),
    )
    row = connection.execute(
        "INSERT INTO source (source_id, platform, platform_user_id, display_name, "
        "rights_collection, rights_model_transmission, rights_storage, rights_display, "
        "rights_note, rights_decided_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (source_id) DO NOTHING RETURNING source_id",
        (source.source_id, *values),
    ).fetchone()
    if row is not None:
        return True
    stored = connection.execute(
        "SELECT platform, platform_user_id, display_name, rights_collection, "
        "rights_model_transmission, rights_storage, rights_display, rights_note, "
        "rights_decided_at FROM source WHERE source_id = %s",
        (source.source_id,),
    ).fetchone()
    if stored != values:
        raise StoredRecordConflict(f"source {source.source_id} exists with different content")
    return False


def ensure_content_revision(
    connection: Connection[tuple[Any, ...]], revision: ContentRevision
) -> bool:
    """A revision id names one content hash forever; a different hash under it is a conflict."""
    row = connection.execute(
        "INSERT INTO content_revision (content_revision_id, source_id, platform_content_id, "
        "language, published_at, edited_at, received_at, ready_at, raw_object_hash, "
        "content_hash, retention_until) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (content_revision_id) DO NOTHING RETURNING content_revision_id",
        (
            revision.content_revision_id,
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
    ).fetchone()
    if row is not None:
        return True
    stored = connection.execute(
        "SELECT source_id, platform_content_id, content_hash FROM content_revision "
        "WHERE content_revision_id = %s",
        (revision.content_revision_id,),
    ).fetchone()
    if stored != (revision.source_id, revision.platform_content_id, revision.content_hash):
        raise StoredRecordConflict(
            f"content revision {revision.content_revision_id} exists with different content"
        )
    return False


def ensure_extraction_run(connection: Connection[tuple[Any, ...]], run: ExtractionRun) -> bool:
    values = (
        run.extractor_type,
        run.model_identity,
        run.prompt_version,
        run.schema_version,
        run.input_hash,
        run.output_hash,
    )
    row = connection.execute(
        "INSERT INTO extraction_run (extraction_run_id, extractor_type, model_identity, "
        "prompt_version, schema_version, input_hash, output_hash, started_at, finished_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (extraction_run_id) DO NOTHING RETURNING extraction_run_id",
        (
            run.extraction_run_id,
            *values,
            to_utc_instant(run.started_at),
            to_utc_instant(run.finished_at),
        ),
    ).fetchone()
    if row is not None:
        return True
    stored = connection.execute(
        "SELECT extractor_type, model_identity, prompt_version, schema_version, input_hash, "
        "output_hash FROM extraction_run WHERE extraction_run_id = %s",
        (run.extraction_run_id,),
    ).fetchone()
    if stored != values:
        raise StoredRecordConflict(
            f"extraction run {run.extraction_run_id} exists with different content"
        )
    return False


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
