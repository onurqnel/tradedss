"""Independent references for migration discovery and the psycopg migration runner.

The checksum expectations are `sha256sum` over the literal file bytes (worklogs 2026-09-10
and 2026-09-13); the table list is the DDL of `migrations/0001_core.sql` read as a
specification. The transaction-control words are the runner's documented rule
(`migrations/README.md`), written here again as the specification.
"""

import re
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from conftest import MIGRATIONS_DIR
from psycopg import Connection

from swing.infrastructure.database import connect
from swing.infrastructure.migrations import (
    ADVISORY_LOCK_KEY,
    SCHEMA_MIGRATION_DDL,
    Migration,
    MigrationChecksumError,
    MigrationDiscoveryError,
    MigrationError,
    MigrationOutcome,
    apply_migrations,
    discover_migrations,
)
from swing.infrastructure.settings import DatabaseSettings

PROBE_SQL = "CREATE TABLE probe (id integer PRIMARY KEY);\n"
PROBE_CHECKSUM = "dd7a46da58364dabfdb9d26645e7a8369d6f7c8df5fd61cd369257952d050f54"
# `sha256sum migrations/0001_core.sql`, worklog 2026-09-10 and 2026-09-13.
CORE_CHECKSUM = "1bf63f7fb898a28236f401bec96ce8aa0bf1be36afb661df37543b0e7f9185ca"
# `sha256sum migrations/0002_ingestion_text.sql`, worklog 2026-09-13.
INGESTION_TEXT_CHECKSUM = "a21f00c202e2cd5815529ccc2a4e607f1e223e407938b1bde05d6d630363ef7b"
# `sha256sum migrations/0003_constraint_shapes.sql`, worklog 2026-09-13.
CONSTRAINT_SHAPES_CHECKSUM = "80b5f2fe7a6ccf5f0c04ae6b4e9c401c6d773497bebd0a7889035429f6aea7fe"
# `sha256sum migrations/0004_closed_bar_readiness.sql`, worklog 2026-09-13.
CLOSED_BAR_READINESS_CHECKSUM = "6374616b9f6a6184b82555d7f4e51c795d23bc9cebfe062b1b6e56811c4b3707"
# `sha256sum migrations/0005_run_results.sql`, worklog 2026-09-14.
RUN_RESULTS_CHECKSUM = "b896bd467e71cdfb65a2e2db9a0ef8ff0d46b75c87b45467ab5adc4a19d8e2e6"
# `sha256sum migrations/0006_stage6_completeness.sql`, worklog 2026-09-15.
STAGE6_COMPLETENESS_CHECKSUM = "d03fb1b50108eee26e1944752c753272db473f79de3759af0303e08babb933de"
# `sha256sum migrations/0007_sector_cut_unknown.sql`, worklog 2026-09-30.
SECTOR_CUT_UNKNOWN_CHECKSUM = "31a0af3b70406479660fb32b38a87a837f46d58113cfd3b142a01193bdd6b62e"
# `sha256sum migrations/0008_trend_close_not_above_ema.sql`, worklog 2026-10-09.
TREND_CLOSE_NOT_ABOVE_EMA_CHECKSUM = (
    "68dad8cb27ac7110a8bf06daf8f5d9d559020f62446d8c601c5e8c2b98ceb23e"
)
# `sha256sum migrations/0009_market_gate.sql`, worklog 2026-10-09.
MARKET_GATE_CHECKSUM = "0a62550a34a25da76866d39f3a9a9967c9e4dd91a14d9ae13cf7bb3c83f02c11"
# `sha256sum migrations/0010_nullable_watchlist_values.sql`, worklog 2026-10-12.
NULLABLE_WATCHLIST_VALUES_CHECKSUM = (
    "e8010cf14c665dc7e1e6c6d4bf21d29a3f2c89e34debb7d2900a332757bd99ea"
)
# `sha256sum migrations/0011_index_membership.sql`, worklog 2026-10-14.
INDEX_MEMBERSHIP_CHECKSUM = "03b2704b0719143d3b5b4eb1e10792e5a87a47bf8054752c3bd311ddda8171d9"
# `sha256sum migrations/0012_move_and_base.sql`.
MOVE_AND_BASE_CHECKSUM = "e61d925d6f921da681adbc2df196e1626d2e6f9e430aca45d40f4cbb6a3e571d"
# `sha256sum migrations/0013_track_record.sql`.
TRACK_RECORD_CHECKSUM = "badde44c83ed7df08aec5ac31691584f8ec267a71920425f16ef93adf59bd395"
# `sha256sum migrations/0014_track_record_time_stamp.sql`.
TRACK_RECORD_TIME_STAMP_CHECKSUM = (
    "7dc225dcc06cde415c278c072fc2f041a75c185fb2108ab983d95fc99b637514"
)
REPOSITORY_MIGRATIONS = [
    (1, "core", CORE_CHECKSUM),
    (2, "ingestion_text", INGESTION_TEXT_CHECKSUM),
    (3, "constraint_shapes", CONSTRAINT_SHAPES_CHECKSUM),
    (4, "closed_bar_readiness", CLOSED_BAR_READINESS_CHECKSUM),
    (5, "run_results", RUN_RESULTS_CHECKSUM),
    (6, "stage6_completeness", STAGE6_COMPLETENESS_CHECKSUM),
    (7, "sector_cut_unknown", SECTOR_CUT_UNKNOWN_CHECKSUM),
    (8, "trend_close_not_above_ema", TREND_CLOSE_NOT_ABOVE_EMA_CHECKSUM),
    (9, "market_gate", MARKET_GATE_CHECKSUM),
    (10, "nullable_watchlist_values", NULLABLE_WATCHLIST_VALUES_CHECKSUM),
    (11, "index_membership", INDEX_MEMBERSHIP_CHECKSUM),
    (12, "move_and_base", MOVE_AND_BASE_CHECKSUM),
    (13, "track_record", TRACK_RECORD_CHECKSUM),
    (14, "track_record_time_stamp", TRACK_RECORD_TIME_STAMP_CHECKSUM),
]
# The specification of "files contain no transaction control": a transaction-control
# statement at statement position (the file start or after a `;`), with `--` and `/* */`
# comments and quoted literals removed in one left-to-right pass, is refused at discovery;
# dollar quoting and escape-string literals are outside what the guard reads and are refused.
TRANSACTION_CONTROL = re.compile(
    r"(?:^|;)\s*(?:BEGIN|COMMIT|END|ROLLBACK|ABORT|START\s+TRANSACTION|SET\s+TRANSACTION"
    r"|PREPARE\s+TRANSACTION)\b",
    re.IGNORECASE,
)
DOLLAR_QUOTE = re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*\$|\$\$")
ESCAPE_STRING = re.compile(r"\b[EeUu]&?'")

CORE_TABLES = {
    "instrument",
    "identifier_history",
    "sector_membership",
    "market_session",
    "raw_object",
    "bar_revision",
    "setup_version",
    "dataset_manifest",
    "dataset_manifest_input",
    "calculation_run",
    "setup_instance",
    "feature_value",
    "signal_event",
}

# migrations/0002_ingestion_text.sql
INGESTION_TEXT_TABLES = {
    "ingestion_attempt",
    "source",
    "content_revision",
    "extraction_run",
    "claim",
}

# migrations/0005_run_results.sql: the stored run results beside the 0001 tables.
RUN_RESULTS_TABLES = {
    "calculation_result",
    "funnel_evaluation",
    "watchlist_row",
    "reclaim_evaluation",
}

# migrations/0011_index_membership.sql: the dated index bindings.
INDEX_MEMBERSHIP_TABLES = {"index_membership"}

# migrations/0013_track_record.sql: the track record's entries.
TRACK_RECORD_TABLES = {"track_record_entry"}

# migrations/0014_track_record_time_stamp.sql: each entry's time stamp token.
TRACK_RECORD_TIME_STAMP_TABLES = {"track_record_time_stamp"}


def _without_comments_and_literals(sql: str) -> str:
    return re.sub(
        r"'(?:[^']|'')*'|--[^\n]*|/\*.*?\*/",
        lambda m: "''" if m.group(0).startswith("'") else " ",
        sql,
        flags=re.DOTALL,
    )


def _tables(connection: Connection[tuple[Any, ...]]) -> set[str]:
    rows = connection.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
    ).fetchall()
    connection.commit()
    return {str(row[0]) for row in rows}


def _columns(connection: Connection[tuple[Any, ...]]) -> list[tuple[Any, ...]]:
    rows = connection.execute(
        "SELECT table_name, column_name, data_type, is_nullable, column_default "
        "FROM information_schema.columns WHERE table_schema = 'public' "
        "ORDER BY table_name, ordinal_position"
    ).fetchall()
    connection.commit()
    return rows


def _applied(connection: Connection[tuple[Any, ...]]) -> list[tuple[Any, ...]]:
    rows = connection.execute(
        "SELECT version, name, checksum FROM schema_migration ORDER BY version"
    ).fetchall()
    connection.commit()
    return rows


def _copy_repository_migrations(directory: Path, *names: str) -> None:
    for name in names:
        (directory / name).write_bytes((MIGRATIONS_DIR / name).read_bytes())


def test_discovery_reads_the_repository_migrations() -> None:
    migrations = discover_migrations(MIGRATIONS_DIR)
    assert [(m.version, m.name, m.checksum) for m in migrations] == REPOSITORY_MIGRATIONS
    for migration in migrations:
        text = _without_comments_and_literals(migration.sql)
        assert TRANSACTION_CONTROL.search(text) is None
        assert DOLLAR_QUOTE.search(text) is None and ESCAPE_STRING.search(text) is None
        assert text.strip(" ;\n\t") != ""


def test_checksum_is_the_sha256_of_the_file_bytes(tmp_path: Path) -> None:
    (tmp_path / "0001_probe.sql").write_text(PROBE_SQL, encoding="utf-8", newline="\n")
    (migration,) = discover_migrations(tmp_path)
    assert migration.checksum == PROBE_CHECKSUM
    assert migration.version == 1
    assert migration.name == "probe"


@pytest.mark.parametrize(
    "names",
    [
        (),
        ("0001_a.sql", "0003_b.sql"),
        ("0002_a.sql",),
        ("0001_a.sql", "0001_b.sql"),
        ("01_a.sql",),
        ("0001-a.sql",),
        ("0001_A.sql",),
        ("0001_a.sql", "0002_b.SQL"),
        ("0001_a.sql", "0002_b.Sql"),
    ],
)
def test_discovery_rejects_gaps_duplicates_and_bad_names(
    tmp_path: Path, names: tuple[str, ...]
) -> None:
    for name in names:
        (tmp_path / name).write_text(PROBE_SQL, encoding="utf-8")
    with pytest.raises(MigrationDiscoveryError):
        discover_migrations(tmp_path)


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"", "no SQL statement"),
        (b"\n\n", "no SQL statement"),
        (b"-- todo\n", "no SQL statement"),
        (b"/* later */\n", "no SQL statement"),
        (b";\n", "no SQL statement"),
        (b"CREATE TABLE a (id int);\nCOMMIT;\nINSERT INTO nowhere VALUES (1);\n", "COMMIT"),
        (b"begin;\nCREATE TABLE a (id int);\n", "begin"),
        (b"CREATE TABLE a (id int);\nROLLBACK;\n", "ROLLBACK"),
        (b"START TRANSACTION;\nCREATE TABLE a (id int);\n", "START TRANSACTION"),
        (b"SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\n", "SET TRANSACTION"),
        (b"CREATE TABLE a (id int);\nEND;\n", "END"),
        (b"CREATE TABLE a (id int);\n/* commit */ Commit;\n", "Commit"),
        (b"\xff\xfe CREATE TABLE a (id int);\n", "UTF-8"),
        (b"CREATE TABLE a (id int);\nABORT;\n", "ABORT"),
        (b"CREATE TABLE a (id int);\nPREPARE TRANSACTION 'x';\n", "PREPARE TRANSACTION"),
        (
            b"CREATE TABLE t (x text CHECK (x ~ '^--'));\nINSERT INTO t VALUES ('a');\n"
            b"COMMIT;\nINSERT INTO t VALUES ('b');\n",
            "COMMIT",
        ),
        (b"INSERT INTO t VALUES ('/*');\nCOMMIT;\nINSERT INTO t VALUES ('c');\n", "COMMIT"),
        (b"INSERT INTO t VALUES (E'it\\'s');\nCOMMIT;\n", "COMMIT"),
        (b"INSERT INTO t VALUES (E'plain');\n", "escape"),
        (
            b"CREATE FUNCTION f() RETURNS int AS $$ SELECT 1 $$ LANGUAGE sql;\n",
            "dollar",
        ),
        (b"SELECT $body$ x $body$;\n", "dollar"),
    ],
)
def test_discovery_rejects_empty_and_transaction_controlling_files(
    tmp_path: Path, content: bytes, reason: str
) -> None:
    (tmp_path / "0001_a.sql").write_text(PROBE_SQL, encoding="utf-8")
    (tmp_path / "0002_b.sql").write_bytes(content)
    with pytest.raises(MigrationDiscoveryError, match="0002_b.sql") as excinfo:
        discover_migrations(tmp_path)
    assert reason in str(excinfo.value)


@pytest.mark.parametrize(
    "content",
    [
        b"CREATE TABLE a (id int); -- COMMIT\n",
        b"/* BEGIN\nCOMMIT */\nCREATE TABLE a (id int);\n",
        b"CREATE TABLE a (t text CHECK (t <> 'COMMIT'));\n",
        b"CREATE TABLE a (t text CHECK (t <> 'it''s the end'));\n",
        b"CREATE TABLE commits (ending int, beginning int);\n",
        b"CREATE TABLE a (x int, y int GENERATED ALWAYS AS (CASE WHEN x > 0 THEN 1 ELSE 0 END) "
        b"STORED);\n",
        b"CREATE TABLE a (t text CHECK (t ~ '^--' AND t <> '/*'));\nCREATE TABLE b (id int);\n",
    ],
)
def test_discovery_accepts_the_words_in_comments_literals_and_identifiers(
    tmp_path: Path, content: bytes
) -> None:
    (tmp_path / "0001_a.sql").write_bytes(content)
    (migration,) = discover_migrations(tmp_path)
    assert migration.sql == content.decode("utf-8")


def test_a_missing_directory_is_a_discovery_error(tmp_path: Path) -> None:
    with pytest.raises(MigrationDiscoveryError):
        discover_migrations(tmp_path / "absent")


def test_an_unreadable_entry_is_a_discovery_error_naming_it(tmp_path: Path) -> None:
    (tmp_path / "0001_a.sql").mkdir()
    with pytest.raises(MigrationDiscoveryError, match="0001_a.sql"):
        discover_migrations(tmp_path)


@pytest.mark.postgres
def test_upgrade_creates_the_core_tables(db_connection: Connection[tuple[Any, ...]]) -> None:
    assert _tables(db_connection) == set()
    outcomes = apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    assert [(o.version, o.name, o.status) for o in outcomes] == [
        (version, name, "applied") for version, name, _ in REPOSITORY_MIGRATIONS
    ]
    assert _tables(db_connection) == (
        CORE_TABLES
        | INGESTION_TEXT_TABLES
        | RUN_RESULTS_TABLES
        | INDEX_MEMBERSHIP_TABLES
        | TRACK_RECORD_TABLES
        | TRACK_RECORD_TIME_STAMP_TABLES
        | {"schema_migration"}
    )
    assert _applied(db_connection) == REPOSITORY_MIGRATIONS


@pytest.mark.postgres
def test_the_track_record_table_is_applied_over_0012(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    applied = [f"{v:04d}_{name}.sql" for v, name, _ in REPOSITORY_MIGRATIONS[:12]]
    _copy_repository_migrations(tmp_path, *applied)
    apply_migrations(db_connection, discover_migrations(tmp_path))
    assert "track_record_entry" not in _tables(db_connection)
    outcomes = apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    assert [(o.version, o.status) for o in outcomes][-3:] == [
        (12, "skipped"),
        (13, "applied"),
        (14, "applied"),
    ]
    assert _applied(db_connection) == REPOSITORY_MIGRATIONS


@pytest.mark.postgres
def test_the_time_stamp_table_is_applied_over_0013(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    applied = [f"{v:04d}_{name}.sql" for v, name, _ in REPOSITORY_MIGRATIONS[:13]]
    _copy_repository_migrations(tmp_path, *applied)
    apply_migrations(db_connection, discover_migrations(tmp_path))
    assert "track_record_time_stamp" not in _tables(db_connection)
    outcomes = apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    assert [(o.version, o.status) for o in outcomes][-2:] == [(13, "skipped"), (14, "applied")]
    assert _applied(db_connection) == REPOSITORY_MIGRATIONS


@pytest.mark.postgres
def test_a_second_run_changes_nothing(db_connection: Connection[tuple[Any, ...]]) -> None:
    migrations = discover_migrations(MIGRATIONS_DIR)
    apply_migrations(db_connection, migrations)
    columns_before = _columns(db_connection)
    applied_before = _applied(db_connection)
    outcomes = apply_migrations(db_connection, migrations)
    assert [o.status for o in outcomes] == ["skipped"] * len(REPOSITORY_MIGRATIONS)
    assert _columns(db_connection) == columns_before
    assert _applied(db_connection) == applied_before
    assert len(columns_before) > 0


@pytest.mark.postgres
def test_a_changed_applied_migration_is_rejected(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    copy = tmp_path / "0001_core.sql"
    copy.write_bytes((MIGRATIONS_DIR / "0001_core.sql").read_bytes())
    apply_migrations(db_connection, discover_migrations(tmp_path))
    applied_before = _applied(db_connection)
    with copy.open("ab") as handle:
        handle.write(b"-- edited after it was applied\n")
    with pytest.raises(MigrationChecksumError, match="0001"):
        apply_migrations(db_connection, discover_migrations(tmp_path))
    assert _applied(db_connection) == applied_before
    assert _tables(db_connection) == CORE_TABLES | {"schema_migration"}


@pytest.mark.postgres
def test_a_database_ahead_of_the_checkout_is_reported_and_nothing_applied(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    ahead = tmp_path / "ahead"
    ahead.mkdir()
    _copy_repository_migrations(ahead, "0001_core.sql")
    (ahead / "0002_more.sql").write_text(PROBE_SQL, encoding="utf-8")
    apply_migrations(db_connection, discover_migrations(ahead))
    applied_before = _applied(db_connection)
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    _copy_repository_migrations(checkout, "0001_core.sql")
    with pytest.raises(MigrationError, match="0002_more") as excinfo:
        apply_migrations(db_connection, discover_migrations(checkout))
    assert "checkout" in str(excinfo.value)
    assert _applied(db_connection) == applied_before


@pytest.mark.postgres
def test_a_recorded_name_that_differs_from_the_file_is_rejected(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    first = tmp_path / "first"
    first.mkdir()
    _copy_repository_migrations(first, "0001_core.sql")
    apply_migrations(db_connection, discover_migrations(first))
    renamed = tmp_path / "renamed"
    renamed.mkdir()
    (renamed / "0001_base.sql").write_bytes((MIGRATIONS_DIR / "0001_core.sql").read_bytes())
    (renamed / "0002_probe.sql").write_text(PROBE_SQL, encoding="utf-8")
    with pytest.raises(MigrationChecksumError, match="0001_core") as excinfo:
        apply_migrations(db_connection, discover_migrations(renamed))
    assert "0001_base" in str(excinfo.value)
    assert _applied(db_connection) == [(1, "core", CORE_CHECKSUM)]
    assert "probe" not in _tables(db_connection)


@pytest.mark.postgres
def test_a_failing_migration_leaves_no_record_and_no_partial_table(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    (tmp_path / "0001_core.sql").write_bytes((MIGRATIONS_DIR / "0001_core.sql").read_bytes())
    (tmp_path / "0002_broken.sql").write_text(
        "CREATE TABLE partial_probe (id integer PRIMARY KEY);\nINSERT INTO nowhere VALUES (1);\n",
        encoding="utf-8",
    )
    committed: list[MigrationOutcome] = []
    with pytest.raises(MigrationError, match="0002_broken") as excinfo:
        apply_migrations(db_connection, discover_migrations(tmp_path), on_outcome=committed.append)
    assert "nowhere" in str(excinfo.value)
    assert committed == [MigrationOutcome(1, "core", "applied")]
    assert "partial_probe" not in _tables(db_connection)
    assert [row[0] for row in _applied(db_connection)] == [1]
    assert db_connection.execute("SELECT 1").fetchone() == (1,)
    db_connection.rollback()
    assert db_connection.execute(
        "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND pid = pg_backend_pid()"
    ).fetchone() == (0,)
    db_connection.rollback()


@pytest.mark.postgres
def test_a_file_that_ends_the_transaction_is_refused_by_the_runtime_guard(
    db_connection: Connection[tuple[Any, ...]],
) -> None:
    """Discovery would refuse this text, so the record is built by hand; the runner itself
    checks the transaction is still open."""
    sql = "CREATE TABLE guard_probe (id integer PRIMARY KEY);\nCOMMIT;\n"
    migration = Migration(1, "guard", Path("0001_guard.sql"), sql, "0" * 64)
    with pytest.raises(MigrationError, match="0001_guard"):
        apply_migrations(db_connection, (migration,))
    assert _applied(db_connection) == []


@pytest.mark.postgres
def test_an_open_transaction_is_refused(db_connection: Connection[tuple[Any, ...]]) -> None:
    db_connection.execute("SELECT 1")
    with pytest.raises(MigrationError):
        apply_migrations(db_connection, discover_migrations(MIGRATIONS_DIR))
    db_connection.rollback()
    assert _tables(db_connection) == set()


@pytest.mark.postgres
def test_percent_in_migration_text_is_literal(
    db_connection: Connection[tuple[Any, ...]], tmp_path: Path
) -> None:
    (tmp_path / "0001_pct.sql").write_text(
        "CREATE TABLE pct (t text CHECK (t LIKE '%x'));\nINSERT INTO pct VALUES ('100%x');\n",
        encoding="utf-8",
    )
    apply_migrations(db_connection, discover_migrations(tmp_path))
    assert db_connection.execute("SELECT t FROM pct").fetchone() == ("100%x",)


@pytest.mark.postgres
def test_two_runners_on_an_empty_database_both_complete(
    isolated_database: DatabaseSettings,
) -> None:
    """The bootstrap of `schema_migration` runs under the lock: no `UniqueViolation` race."""
    migrations = discover_migrations(MIGRATIONS_DIR)
    results: dict[str, tuple[MigrationOutcome, ...] | str] = {}
    barrier = threading.Barrier(2)

    def run(name: str) -> None:
        try:
            with connect(isolated_database) as connection:
                barrier.wait(timeout=10)
                results[name] = apply_migrations(connection, migrations)
        except Exception as error:
            results[name] = f"{type(error).__name__}: {error}"

    runners = [threading.Thread(target=run, args=(name,)) for name in ("a", "b")]
    for runner in runners:
        runner.start()
    for runner in runners:
        runner.join(timeout=30)
    statuses = sorted(
        (
            tuple(o.status for o in outcome) if not isinstance(outcome, str) else outcome
            for outcome in results.values()
        ),
        key=str,
    )
    count = len(REPOSITORY_MIGRATIONS)
    assert statuses == [("applied",) * count, ("skipped",) * count]
    with connect(isolated_database) as connection:
        assert _applied(connection) == REPOSITORY_MIGRATIONS


@pytest.mark.postgres
def test_a_second_runner_waits_for_the_lock_and_then_skips(
    isolated_database: DatabaseSettings,
) -> None:
    """The holder plays the first runner inside one open transaction; the real runner must wait
    as a `Lock` in `pg_stat_activity` and, once the holder commits, report `skipped`."""
    migration = discover_migrations(MIGRATIONS_DIR)[0]
    outcomes: list[tuple[MigrationOutcome, ...]] = []
    with connect(isolated_database) as holder, connect(isolated_database) as second:
        with holder.transaction():
            holder.execute(SCHEMA_MIGRATION_DDL)
        with holder.transaction():
            holder.execute("SELECT pg_advisory_xact_lock(%s)", (ADVISORY_LOCK_KEY,))
            holder.execute(migration.sql)
            holder.execute(
                "INSERT INTO schema_migration (version, name, checksum, applied_at) "
                "VALUES (1, 'core', %s, '2026-09-13T00:00:00Z')",
                (CORE_CHECKSUM,),
            )
            runner = threading.Thread(
                target=lambda: outcomes.append(apply_migrations(second, (migration,)))
            )
            runner.start()
            waited_on_lock = False
            for _ in range(200):
                row = holder.execute(
                    "SELECT wait_event_type FROM pg_stat_activity WHERE pid = %s",
                    (second.info.backend_pid,),
                ).fetchone()
                if row is not None and row[0] == "Lock":
                    waited_on_lock = True
                    break
                time.sleep(0.05)
            assert waited_on_lock, "the second runner did not block on the advisory lock"
            assert runner.is_alive()
            assert holder.execute("SELECT count(*) FROM schema_migration").fetchone() == (1,)
        runner.join(timeout=10)
        assert not runner.is_alive()
        assert outcomes == [(MigrationOutcome(1, "core", "skipped"),)]
        assert _applied(holder) == [(1, "core", CORE_CHECKSUM)]
        assert _tables(holder) == CORE_TABLES | {"schema_migration"}
