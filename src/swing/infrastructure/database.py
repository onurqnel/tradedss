"""Plain psycopg adapter: one connection contract (UTC session) and the #1 write adapters.

No connection is opened at import time. Every instant passes `to_utc_instant` before it is
bound, because psycopg dumps a naive datetime as `timestamp` and the server would complete
it with the session zone silently (measured 2026-09-10).
"""

from typing import Any

import psycopg
from psycopg import Connection

from swing.calculation.timebase import to_optional_utc_instant, to_utc_instant
from swing.calculation.types import BarRevision, Instrument, RawObjectRef
from swing.infrastructure.settings import ConfigurationError, DatabaseSettings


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
        raise ConfigurationError("the database session did not accept TimeZone=UTC")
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
