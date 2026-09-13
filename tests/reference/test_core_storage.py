"""Independent references for the storage adapters against a real, isolated PostgreSQL.

Expected instants are plain offset arithmetic; expected decimals are the source text.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
import pytest
from psycopg import Connection, errors

from swing.calculation.contracts import (
    make_bar_key,
    make_bar_revision,
    make_instrument,
    make_raw_object_ref,
)
from swing.calculation.numeric import MarketDecimalText
from swing.calculation.types import BarRevision, PriceBasis, QualityStatus, Timeframe
from swing.infrastructure.database import (
    connect,
    insert_bar_revision,
    insert_instrument,
    insert_raw_object,
)
from swing.infrastructure.migrations import apply_migrations, discover_migrations
from swing.infrastructure.settings import DatabaseSettings

pytestmark = pytest.mark.postgres

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"
MINUS_FOUR = timezone(timedelta(hours=-4))
RAW_HASH = "0" * 64


@pytest.fixture
def migrated(db_connection: Connection[tuple[Any, ...]]) -> Connection[tuple[Any, ...]]:
    apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    insert_instrument(
        db_connection,
        make_instrument(
            instrument_id="AAPL-SYN",
            instrument_type="common_stock",
            currency="USD",
            issuer_name=None,
        ),
    )
    insert_raw_object(
        db_connection,
        make_raw_object_ref(
            content_hash=RAW_HASH,
            uri="file:///raw/example.json",
            provider="fixture",
            media_type="application/json",
            byte_length=0,
            received_at=datetime(2026, 9, 8, 20, 0, 5, tzinfo=UTC),
            ready_at=datetime(2026, 9, 8, 20, 0, 6, tzinfo=UTC),
        ),
    )
    db_connection.commit()
    return db_connection


def _revision(close_text: str = "101.50") -> BarRevision:
    key = make_bar_key(
        instrument_id="AAPL-SYN",
        feed="fixture",
        timeframe=Timeframe.DAY,
        interval_start=datetime(2026, 9, 8, 13, 30, tzinfo=UTC),
        price_basis=PriceBasis.SPLIT_ADJUSTED,
    )
    return make_bar_revision(
        key,
        interval_end=datetime(2026, 9, 8, 20, 0, tzinfo=UTC),
        open_text=MarketDecimalText("100.00"),
        high_text=MarketDecimalText("102.00"),
        low_text=MarketDecimalText("99.25"),
        close_text=MarketDecimalText(close_text),
        volume_text=MarketDecimalText("12345"),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=datetime(2026, 9, 8, 16, 0, 5, tzinfo=MINUS_FOUR),
        ready_at=datetime(2026, 9, 8, 20, 0, 6, tzinfo=UTC),
        raw_object_hash=RAW_HASH,
    )


def test_duplicate_observation_is_ignored_and_a_correction_coexists(
    migrated: Connection[tuple[Any, ...]],
) -> None:
    first = insert_bar_revision(migrated, _revision("101.50"))
    assert first is not None
    assert insert_bar_revision(migrated, _revision("101.50")) is None
    assert migrated.execute("SELECT count(*) FROM bar_revision").fetchone() == (1,)
    corrected = insert_bar_revision(migrated, _revision("101.55"))
    assert corrected is not None and corrected != first
    rows = migrated.execute(
        "SELECT instrument_id, feed, timeframe, interval_start, price_basis, close "
        "FROM bar_revision ORDER BY bar_revision_id"
    ).fetchall()
    assert len(rows) == 2
    assert rows[0][:5] == rows[1][:5]
    assert [row[5] for row in rows] == [Decimal("101.50"), Decimal("101.55")]


def test_timestamptz_round_trip_is_utc_aware(migrated: Connection[tuple[Any, ...]]) -> None:
    assert migrated.execute("SHOW TimeZone").fetchone() == ("UTC",)
    insert_bar_revision(migrated, _revision())
    (received_at,) = migrated.execute("SELECT received_at FROM bar_revision").fetchone() or (None,)
    assert received_at == datetime(2026, 9, 8, 20, 0, 5, tzinfo=UTC)
    assert received_at.tzinfo is UTC


def test_numeric_round_trip_is_exact(migrated: Connection[tuple[Any, ...]]) -> None:
    insert_bar_revision(migrated, _revision("100.12345678"))
    (close,) = migrated.execute("SELECT close FROM bar_revision").fetchone() or (None,)
    assert close == Decimal("100.12345678")
    assert str(close) == "100.12345678"
    (as_text,) = migrated.execute("SELECT close::text FROM bar_revision").fetchone() or (None,)
    assert as_text == "100.12345678"
    (open_text,) = migrated.execute("SELECT open::text FROM bar_revision").fetchone() or (None,)
    assert open_text == "100.00"


def test_check_constraints_pin_the_vocabularies(migrated: Connection[tuple[Any, ...]]) -> None:
    for basis in PriceBasis:
        for timeframe in Timeframe:
            revision = _revision()
            revision = replace(
                revision, key=replace(revision.key, price_basis=basis, timeframe=timeframe)
            )
            assert insert_bar_revision(migrated, revision) is not None
    for column, value in (
        ("price_basis", "adjusted"),
        ("timeframe", "2h"),
        ("quality_status", "fine"),
    ):
        with pytest.raises(errors.CheckViolation), migrated.transaction():
            migrated.execute(
                f"UPDATE bar_revision SET {column} = %s WHERE bar_revision_id = 1", (value,)
            )
    migrated.execute(
        "INSERT INTO dataset_manifest (manifest_hash, dataset_id, dataset_version, "
        "coverage_start, coverage_end, numeric_policy_version, time_policy_version, "
        "canonical_document) VALUES (%s, 'demo', '1', '2026-09-08', '2026-09-08', "
        "'decimal-v1', 'utc-v1', '{}')",
        (RAW_HASH,),
    )
    migrated.execute(
        "INSERT INTO setup_version (setup_id, setup_version, definition_hash, approved_by, "
        "effective_from) VALUES ('base_reclaim_v1', '1', %s, NULL, now())",
        (RAW_HASH,),
    )
    run_insert = (
        "INSERT INTO calculation_run (calculation_run_id, manifest_hash, run_mode, as_of, "
        "dataset_manifest_hash, setup_id, setup_version, setup_definition_hash, "
        "code_revision, code_revision_dirty, dependency_lock_hash, configuration_hash, "
        "numeric_policy_version, time_policy_version, calendar_version, tzdata_version, "
        "canonical_output_contract_version, started_at, canonical_document) "
        "VALUES (%s, %s, %s, now(), %s, 'base_reclaim_v1', '1', %s, %s, false, %s, %s, "
        "'decimal-v1', 'utc-v1', NULL, NULL, 'canonical-output-v1', now(), '{}')"
    )
    hashes = (RAW_HASH, RAW_HASH, RAW_HASH, "0" * 40, RAW_HASH, RAW_HASH)
    for mode in (1, 2, 3):
        migrated.execute(run_insert, (f"run-{mode}", hashes[0], mode, *hashes[1:]))
    with pytest.raises(errors.CheckViolation), migrated.transaction():
        migrated.execute(run_insert, ("run-4", hashes[0], 4, *hashes[1:]))


def test_the_schema_mirrors_the_constructor_range_rules(
    migrated: Connection[tuple[Any, ...]],
) -> None:
    """0003 (issue #11 item 9): a regular session needs a close and OHLC stays in [low, high].

    Both rows are the review's reproductions, which 0001's CHECKs accepted: `close_at > open_at`
    is NULL for a NULL close and `FALSE OR NULL` passes; `bar_revision_range` checked only the
    volume and `low <= high`.
    """
    session_insert = (
        "INSERT INTO market_session (exchange, session_date, session_kind, open_at, close_at, "
        "calendar_version, tzdata_version) VALUES ('XNYS', '2026-09-08', 'regular', "
        "'2026-09-08T13:30:00Z', %s, 'test-calendar-v0', 'test-tzdata-v0')"
    )
    with pytest.raises(errors.CheckViolation, match="market_session_shape"), migrated.transaction():
        migrated.execute(session_insert, (None,))
    with migrated.transaction():
        migrated.execute(session_insert, ("2026-09-08T20:00:00Z",))
    bar_insert = (
        "INSERT INTO bar_revision (instrument_id, feed, timeframe, interval_start, price_basis, "
        "interval_end, open, high, low, close, volume, is_closed, quality_status, "
        "provider_available_at, received_at, ready_at, raw_object_hash, content_hash) VALUES "
        "('AAPL-SYN', 'fixture', '1d', '2026-09-08T13:30:00Z', 'split_adjusted', "
        "'2026-09-08T20:00:00Z', %s, 102.00, 99.25, %s, 12345, true, 'ok', NULL, "
        "'2026-09-08T20:00:05Z', '2026-09-08T20:01:00Z', %s, %s)"
    )
    for open_value, close_value in (("98.00", "101.50"), ("100.00", "102.50"), ("100.00", "99.00")):
        with (
            pytest.raises(errors.CheckViolation, match="bar_revision_range"),
            migrated.transaction(),
        ):
            migrated.execute(bar_insert, (open_value, close_value, RAW_HASH, "1" * 64))
    with migrated.transaction():
        migrated.execute(bar_insert, ("99.25", "102.00", RAW_HASH, "2" * 64))
    assert migrated.execute("SELECT count(*) FROM bar_revision").fetchone() == (1,)


def test_a_naive_instant_never_reaches_the_database(
    migrated: Connection[tuple[Any, ...]],
) -> None:
    from swing.calculation.timebase import TimePolicyError

    revision = _revision()
    naive = replace(revision, received_at=datetime(2026, 9, 8, 16, 0, 5))  # noqa: DTZ001
    with pytest.raises(TimePolicyError):
        insert_bar_revision(migrated, naive)
    assert migrated.execute("SELECT count(*) FROM bar_revision").fetchone() == (0,)


def test_the_documented_connection_reads_the_same_settings(
    database_settings: DatabaseSettings,
) -> None:
    with connect(database_settings) as connection:
        assert connection.info.parameter_status("TimeZone") == "UTC"
        assert connection.execute("SELECT current_database()").fetchone() == (
            database_settings.dbname,
        )


def test_a_wrong_password_error_omits_the_password(database_settings: DatabaseSettings) -> None:
    wrong = replace(database_settings, password="wrong-password-probe")
    with pytest.raises(psycopg.OperationalError) as excinfo:
        connect(wrong)
    assert "wrong-password-probe" not in str(excinfo.value)
    assert "wrong-password-probe" not in repr(excinfo.value)
    assert database_settings.password not in str(excinfo.value)
