"""Independent references for the storage adapters against a real, isolated PostgreSQL.

Expected instants are plain offset arithmetic; expected decimals are the source text.
"""

import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import pytest
from conftest import MIGRATIONS_DIR, fail_a_waiting_lock, hand_bar_revision
from psycopg import Connection, errors

from swing.calculation.contracts import (
    make_content_revision,
    make_dataset_manifest,
    make_dataset_manifest_input,
    make_extraction_run,
    make_identifier_history,
    make_index_membership,
    make_instrument,
    make_raw_object_ref,
    make_sector_membership,
    make_source_record,
)
from swing.calculation.types import PriceBasis, QualityStatus, Timeframe
from swing.infrastructure.database import (
    ENSURED,
    DatabaseSessionError,
    StoredRecordConflict,
    connect,
    ensure_content_revision,
    ensure_extraction_run,
    ensure_instrument,
    ensure_source,
    insert_bar_revision,
    insert_bar_revisions,
    insert_dataset_manifest,
    insert_identifier_history,
    insert_index_membership,
    insert_raw_object,
    insert_sector_membership,
    registered_manifest_hash,
    try_session_lock,
)
from swing.infrastructure.migrations import apply_migrations, discover_migrations
from swing.infrastructure.settings import DatabaseSettings

pytestmark = pytest.mark.postgres

MINUS_FOUR = timezone(timedelta(hours=-4))
RAW_HASH = "0" * 64


@pytest.fixture
def migrated(db_connection: Connection[tuple[Any, ...]]) -> Connection[tuple[Any, ...]]:
    apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    ensure_instrument(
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


def test_duplicate_observation_is_ignored_and_a_correction_coexists(
    migrated: Connection[tuple[Any, ...]],
) -> None:
    first = insert_bar_revision(migrated, hand_bar_revision("101.50"))
    assert first is not None
    assert insert_bar_revision(migrated, hand_bar_revision("101.50")) is None
    assert migrated.execute("SELECT count(*) FROM bar_revision").fetchone() == (1,)
    corrected = insert_bar_revision(migrated, hand_bar_revision("101.55"))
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
    insert_bar_revision(migrated, hand_bar_revision())
    (received_at,) = migrated.execute("SELECT received_at FROM bar_revision").fetchone() or (None,)
    assert received_at == datetime(2026, 9, 8, 20, 0, 5, tzinfo=UTC)
    assert received_at.tzinfo is UTC


def test_numeric_round_trip_is_exact(migrated: Connection[tuple[Any, ...]]) -> None:
    insert_bar_revision(migrated, hand_bar_revision("100.12345678"))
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
            revision = hand_bar_revision()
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
    """Migration 0003: a regular session needs a close and OHLC stays in [low, high]; a CHECK
    passes NULL, so `close_at > open_at` alone would accept a NULL close."""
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
    # 0004: a closed bar is never ready before its interval ends; an open snapshot may be.
    early = bar_insert.replace("'2026-09-08T20:01:00Z'", "'2026-09-08T19:59:00Z'").replace(
        "'2026-09-08T20:00:05Z'", "'2026-09-08T19:58:00Z'"
    )
    assert early != bar_insert
    with (
        pytest.raises(errors.CheckViolation, match="bar_revision_closed_readiness"),
        migrated.transaction(),
    ):
        migrated.execute(early, ("100.00", "101.50", RAW_HASH, "3" * 64))
    with migrated.transaction():
        migrated.execute(
            early.replace("true, 'ok'", "false, 'ok'"), ("100.00", "101.50", RAW_HASH, "4" * 64)
        )
    assert migrated.execute("SELECT count(*) FROM bar_revision").fetchone() == (2,)


def test_a_naive_instant_never_reaches_the_database(
    migrated: Connection[tuple[Any, ...]],
) -> None:
    from swing.calculation.timebase import TimePolicyError

    revision = hand_bar_revision()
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


@pytest.mark.postgres
def test_a_session_lock_is_held_by_one_session_until_it_ends(
    isolated_database: DatabaseSettings,
) -> None:
    """The key is arbitrary; a second session's attempt answers at once instead of waiting."""
    fail_a_waiting_lock(isolated_database)
    with connect(isolated_database) as first, connect(isolated_database) as second:
        assert try_session_lock(first, 4242) is True
        assert try_session_lock(second, 4242) is False
        assert try_session_lock(second, 4343) is True
        first.close()
        # close() returns before the server has ended that session and released its lock
        deadline = time.monotonic() + 5
        while not (released := try_session_lock(second, 4242)) and time.monotonic() < deadline:
            time.sleep(0.01)
        assert released is True


def test_a_wrong_password_error_omits_the_password(database_settings: DatabaseSettings) -> None:
    wrong = replace(database_settings, password="wrong-password-probe")
    with pytest.raises(DatabaseSessionError) as excinfo:
        connect(wrong)
    assert excinfo.value.__cause__ is None  # no psycopg frame with the parameters is chained
    assert "wrong-password-probe" not in str(excinfo.value)
    assert "wrong-password-probe" not in repr(excinfo.value)
    # A masked boolean: the real password is never an assertion operand pytest could print.
    leaked = database_settings.password in str(excinfo.value)
    assert leaked is False


# The idempotency policy per table, written here as the specification: identity columns select
# the stored row, compared columns must be equal, everything else is first-observation metadata.
COMPARED_COLUMNS = {
    "raw_object": ("byte_length", "media_type"),
    "instrument": ("instrument_type", "currency", "issuer_name"),
    "identifier_history": ("valid_to", "known_at", "source"),
    "sector_membership": ("valid_to", "known_at", "source"),
    # a binding's row learned later is another row, so `known_at` joins the identity and only
    # the end is compared
    "index_membership": ("valid_to",),
    "source": (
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
    "content_revision": (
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
    "extraction_run": (
        "extractor_type",
        "model_identity",
        "prompt_version",
        "schema_version",
        "input_hash",
        "output_hash",
        "started_at",
        "finished_at",
    ),
    # the approval and the validity lie outside the hashed definition and the owner approves a
    # version in place, so only the hash is compared
    "setup_version": ("definition_hash",),
    # an entry is written once: other bytes under its setup, session and version are refused
    "track_record_entry": ("entry",),
    # a token is written once: another token for the same entry is refused
    "track_record_time_stamp": ("token",),
}
KEY_COLUMNS = {
    "raw_object": ("content_hash",),
    "instrument": ("instrument_id",),
    "identifier_history": ("instrument_id", "symbol", "exchange", "valid_from", "mapping_version"),
    "sector_membership": ("instrument_id", "sector", "valid_from", "mapping_version"),
    "index_membership": ("instrument_id", "index_id", "valid_from", "source", "known_at"),
    "source": ("source_id",),
    "content_revision": ("content_revision_id",),
    "extraction_run": ("extraction_run_id",),
    "setup_version": ("setup_id", "setup_version"),
    "track_record_entry": ("setup_id", "session_date", "setup_version"),
    "track_record_time_stamp": ("setup_id", "session_date", "setup_version"),
}
KNOWN_AT = datetime(2025, 1, 1, tzinfo=UTC)


def test_the_compared_columns_of_every_ensure_adapter_are_the_specification() -> None:
    assert {name: spec.compared for name, spec in ENSURED.items()} == COMPARED_COLUMNS
    assert {name: spec.key for name, spec in ENSURED.items()} == KEY_COLUMNS


def _history(**changes: Any) -> Any:
    fields: dict[str, Any] = {
        "instrument_id": "AAPL-SYN",
        "symbol": "AAPL",
        "exchange": "XNAS",
        "valid_from": KNOWN_AT,
        "valid_to": None,
        "known_at": KNOWN_AT,
        "source": "fixture",
        "mapping_version": "fixture-v1",
    }
    fields.update(changes)
    return make_identifier_history(**fields)


def _membership(**changes: Any) -> Any:
    fields: dict[str, Any] = {
        "instrument_id": "AAPL-SYN",
        "sector": "SYN-A",
        "valid_from": KNOWN_AT,
        "valid_to": None,
        "known_at": KNOWN_AT,
        "source": "fixture",
        "mapping_version": "fixture-v1",
    }
    fields.update(changes)
    return make_sector_membership(**fields)


def _index_membership(**changes: Any) -> Any:
    fields: dict[str, Any] = {
        "instrument_id": "AAPL-SYN",
        "index_id": "IDX-NDX",
        "valid_from": KNOWN_AT,
        "valid_to": None,
        "known_at": KNOWN_AT,
        "source": "fixture",
    }
    fields.update(changes)
    return make_index_membership(**fields)


def _source(**changes: Any) -> Any:
    fields: dict[str, Any] = {
        "source_id": "src-1",
        "platform": "fixture",
        "platform_user_id": "user-1",
        "display_name": None,
        "rights_collection": True,
        "rights_model_transmission": False,
        "rights_storage": True,
        "rights_display": True,
        "rights_note": "synthetic",
        "rights_decided_at": KNOWN_AT,
    }
    fields.update(changes)
    return make_source_record(**fields)


def _content_revision(**changes: Any) -> Any:
    fields: dict[str, Any] = {
        "content_revision_id": "note-1-r1",
        "source_id": "src-1",
        "platform_content_id": "note-1",
        "language": "en",
        "published_at": None,
        "edited_at": None,
        "received_at": KNOWN_AT,
        "ready_at": KNOWN_AT,
        "raw_object_hash": RAW_HASH,
        "content_hash": RAW_HASH,
        "retention_until": None,
    }
    fields.update(changes)
    return make_content_revision(**fields)


def _extraction_run(**changes: Any) -> Any:
    fields: dict[str, Any] = {
        "extraction_run_id": "run-1",
        "extractor_type": "fixture",
        "model_identity": None,
        "prompt_version": None,
        "schema_version": "extraction-v1",
        "input_hash": RAW_HASH,
        "output_hash": RAW_HASH,
        "started_at": KNOWN_AT,
        "finished_at": KNOWN_AT,
    }
    fields.update(changes)
    return make_extraction_run(**fields)


def _raw_object(**changes: Any) -> Any:
    fields: dict[str, Any] = {
        "content_hash": "1" * 64,
        "uri": "fixture://demo/1/a.csv",
        "provider": "fixture",
        "media_type": "text/csv",
        "byte_length": 10,
        "received_at": KNOWN_AT,
        "ready_at": KNOWN_AT,
    }
    fields.update(changes)
    return make_raw_object_ref(**fields)


def test_identity_addressed_rows_are_compared_on_conflict_column_by_column(
    migrated: Connection[tuple[Any, ...]],
) -> None:
    later = datetime(2026, 6, 1, tzinfo=UTC)
    baseline_instrument = make_instrument(
        instrument_id="AAPL-SYN", instrument_type="common_stock", currency="USD", issuer_name=None
    )
    cases: list[tuple[Any, Any, Any, str]] = [
        # The AAPL-SYN row of the fixture is the baseline: the first call already returns False.
        (ensure_instrument, None, replace(baseline_instrument, currency="EUR"), "currency"),
        (
            insert_identifier_history,
            _history(),
            _history(valid_to=later, known_at=later),
            "valid_to",
        ),
        (insert_sector_membership, _membership(), _membership(source="other"), "source"),
        (
            insert_index_membership,
            _index_membership(),
            _index_membership(valid_to=later),
            "valid_to",
        ),
        (ensure_source, _source(), _source(rights_storage=False), "rights_storage"),
        (
            ensure_content_revision,
            _content_revision(),
            _content_revision(language="de"),
            "language",
        ),
        (
            ensure_extraction_run,
            _extraction_run(),
            _extraction_run(finished_at=later),
            "finished_at",
        ),
    ]
    for adapter, record, changed, column in cases:
        if record is not None:
            assert adapter(migrated, record) is True
            assert adapter(migrated, record) is False
        else:
            assert adapter(migrated, baseline_instrument) is False
        with pytest.raises(StoredRecordConflict, match=column):
            adapter(migrated, changed)
    assert migrated.execute(
        "SELECT valid_to FROM identifier_history WHERE instrument_id = 'AAPL-SYN'"
    ).fetchone() == (None,)
    assert migrated.execute("SELECT currency FROM instrument").fetchone() == ("USD",)


def test_a_raw_object_compares_its_length_and_media_type_only(
    migrated: Connection[tuple[Any, ...]],
) -> None:
    assert insert_raw_object(migrated, _raw_object()) is True
    assert insert_raw_object(migrated, _raw_object()) is False
    later = datetime(2026, 6, 1, tzinfo=UTC)
    assert (
        insert_raw_object(
            migrated,
            _raw_object(
                uri="fixture://other/2/a.csv", provider="other", received_at=later, ready_at=later
            ),
        )
        is False
    )
    with pytest.raises(StoredRecordConflict, match="byte_length"):
        insert_raw_object(migrated, _raw_object(byte_length=999))
    with pytest.raises(StoredRecordConflict, match="media_type"):
        insert_raw_object(migrated, _raw_object(media_type="text/plain"))
    assert migrated.execute(
        "SELECT uri, provider, byte_length FROM raw_object WHERE content_hash = %s", ("1" * 64,)
    ).fetchone() == ("fixture://demo/1/a.csv", "fixture", 10)


def test_a_bar_re_delivery_must_agree_on_interval_end_and_status(
    migrated: Connection[tuple[Any, ...]],
) -> None:
    baseline = hand_bar_revision()
    assert insert_bar_revision(migrated, baseline) is not None
    later = datetime(2026, 9, 9, 6, 0, tzinfo=UTC)
    # Receipt times and provenance are first-observation metadata: not compared.
    assert (
        insert_bar_revision(migrated, replace(baseline, received_at=later, ready_at=later)) is None
    )
    with pytest.raises(StoredRecordConflict, match="quality_status"):
        insert_bar_revision(migrated, replace(baseline, quality_status=QualityStatus.SUSPECT))
    with pytest.raises(StoredRecordConflict, match="interval_end"):
        insert_bar_revision(
            migrated, replace(baseline, interval_end=datetime(2026, 9, 8, 19, 30, tzinfo=UTC))
        )
    # A caller that bypassed the constructor and kept a stale hash is caught by the values.
    with pytest.raises(StoredRecordConflict, match="close"):
        insert_bar_revision(migrated, replace(baseline, close=Decimal("101.55")))
    assert migrated.execute("SELECT count(*) FROM bar_revision").fetchone() == (1,)
    assert migrated.execute("SELECT ready_at FROM bar_revision").fetchone() == (
        datetime(2026, 9, 8, 20, 0, 6, tzinfo=UTC),
    )


def test_the_batch_path_reports_existing_rows_and_the_same_conflicts(
    migrated: Connection[tuple[Any, ...]],
) -> None:
    revisions = [
        hand_bar_revision("101.50"),
        hand_bar_revision("101.55"),
        hand_bar_revision("101.60"),
    ]
    assert insert_bar_revisions(migrated, revisions) == (3, 0)
    assert insert_bar_revisions(migrated, revisions) == (0, 3)
    assert insert_bar_revisions(migrated, [*revisions, hand_bar_revision("101.65")]) == (1, 3)
    with pytest.raises(StoredRecordConflict, match="quality_status"), migrated.transaction():
        insert_bar_revisions(
            migrated,
            [revisions[0], replace(revisions[1], quality_status=QualityStatus.SUSPECT)],
        )
    assert migrated.execute("SELECT count(*) FROM bar_revision").fetchone() == (4,)


def test_the_registered_hash_of_a_dataset_identity_is_readable(
    migrated: Connection[tuple[Any, ...]],
) -> None:
    manifest = make_dataset_manifest(
        dataset_id="demo",
        dataset_version="1",
        coverage_start=datetime(2026, 9, 8, tzinfo=UTC).date(),
        coverage_end=datetime(2026, 9, 8, tzinfo=UTC).date(),
        feed="fixture",
        instrument_ids=("AAPL-SYN",),
        inputs=(
            make_dataset_manifest_input(
                input_kind="bar_file", input_ref="a.csv", content_hash=RAW_HASH
            ),
        ),
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
    )
    assert registered_manifest_hash(migrated, "demo", "1") is None
    assert insert_dataset_manifest(migrated, manifest) is True
    assert registered_manifest_hash(migrated, "demo", "1") == manifest.manifest_hash
    assert registered_manifest_hash(migrated, "demo", "2") is None
    assert insert_dataset_manifest(migrated, manifest) is False
