"""Explicit psycopg migration runner: numbered SQL files, sha256 checksums, one transaction each.

Nothing here runs at import time or on connection; `swing db upgrade` and the evening job, before
each fire's decision, are the callers.
Every failure the runner owns is a `MigrationError` naming the file; `main` prints it.
"""

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal, final

import psycopg
from psycopg import Connection
from psycopg.pq import TransactionStatus

from swing.calculation.contracts import sha256_hex

MIGRATION_FILE_NAME: Final = re.compile(r"^(?P<version>[0-9]{4})_(?P<name>[a-z0-9_]+)\.sql$")
ADVISORY_LOCK_KEY: Final = 7_233_001
"""Session-independent key for `pg_advisory_lock`, held for one whole run so runners serialise."""

SCHEMA_MIGRATION_DDL: Final = (
    "CREATE TABLE IF NOT EXISTS schema_migration ("
    "version integer PRIMARY KEY, "
    "name text NOT NULL, "
    "checksum text NOT NULL, "
    "applied_at timestamptz NOT NULL)"
)

# The lexical guard is deliberately conservative. One left-to-right pass removes quoted
# literals and `--` / `/* */` comments (so a `--` inside a literal cannot hide what follows),
# then a transaction-control statement at statement position (the file start or after a
# `;`) is refused. Dollar quoting and escape-string literals are outside what the pass
# reads, so a file using them is refused as well, never silently accepted; a migration that
# needs them must extend the guard first. The post-execution INTRANS check is the backstop.
_SQL_TOKEN: Final = re.compile(r"'(?:[^']|'')*'|--[^\n]*|/\*.*?\*/", re.DOTALL)
_TRANSACTION_CONTROL: Final = re.compile(
    r"(?:^|;)\s*(BEGIN|COMMIT|END|ROLLBACK|ABORT|START\s+TRANSACTION|SET\s+TRANSACTION"
    r"|PREPARE\s+TRANSACTION)\b",
    re.IGNORECASE,
)
_DOLLAR_QUOTE: Final = re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*\$|\$\$")
_ESCAPE_STRING: Final = re.compile(r"\b[EeUu]&?'")


class MigrationError(Exception):
    """Base class of the runner's failures; the message names the migration file."""


class MigrationDiscoveryError(MigrationError):
    """The directory or a file cannot be read, or the files are not contiguous 0001_name.sql."""


class MigrationChecksumError(MigrationError):
    """An applied migration file has changed or been renamed; applied files are immutable."""


class MigrationHistoryError(MigrationError):
    """`schema_migration` records a version the checkout does not have."""


class MigrationApplyError(MigrationError):
    """A file failed or changed the runner's transaction state; it was rolled back."""


@final
@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    name: str
    path: Path
    sql: str
    checksum: str


@final
@dataclass(frozen=True, slots=True)
class MigrationOutcome:
    version: int
    name: str
    status: Literal["applied", "skipped"]


def _statement_text(sql: str) -> str:
    """The file without comments and quoted literals, the text the content guard inspects."""
    return _SQL_TOKEN.sub(lambda match: "''" if match[0].startswith("'") else " ", sql)


def discover_migrations(directory: Path) -> tuple[Migration, ...]:
    """Read `NNNN_name.sql` files; versions must be exactly 1..n with no gap or duplicate.

    A file that holds no statement or that contains transaction control is refused here,
    before any connection is opened.
    """
    if not directory.is_dir():
        raise MigrationDiscoveryError(f"migration directory {directory} does not exist")
    try:
        entries = sorted(directory.iterdir())
    except OSError as error:
        raise MigrationDiscoveryError(f"cannot list {directory}: {error}") from error
    found: dict[int, Migration] = {}
    for path in entries:
        if path.suffix != ".sql":
            if path.suffix.lower() == ".sql":
                raise MigrationDiscoveryError(
                    f"{path.name} has the suffix {path.suffix!r}; migration files end in .sql"
                )
            continue
        match = MIGRATION_FILE_NAME.fullmatch(path.name)
        if match is None:
            raise MigrationDiscoveryError(
                f"{path.name} is not a migration file name of the form 0001_name.sql"
            )
        version = int(match["version"])
        if version in found:
            raise MigrationDiscoveryError(
                f"version {version:04d} appears twice: {found[version].path.name} and {path.name}"
            )
        data = _read_migration_bytes(path)
        found[version] = Migration(
            version=version,
            name=match["name"],
            path=path,
            sql=_migration_text(path, data),
            checksum=sha256_hex(data),
        )
    if not found:
        raise MigrationDiscoveryError(f"no migration file in {directory}")
    expected = list(range(1, len(found) + 1))
    if sorted(found) != expected:
        raise MigrationDiscoveryError(
            f"migration versions must be contiguous from 0001; found {sorted(found)}"
        )
    return tuple(found[version] for version in expected)


def _read_migration_bytes(path: Path) -> bytes:
    """One read: the checksum and the executed text come from the same bytes."""
    try:
        return path.read_bytes()
    except OSError as error:
        raise MigrationDiscoveryError(f"cannot read {path.name}: {error}") from error


def _migration_text(path: Path, data: bytes) -> str:
    try:
        sql = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise MigrationDiscoveryError(f"{path.name} is not UTF-8: {error}") from error
    text = _statement_text(sql)
    if text.strip(" ;\t\r\n") == "":
        raise MigrationDiscoveryError(f"{path.name} contains no SQL statement")
    control = _TRANSACTION_CONTROL.search(text)
    if control is not None:
        raise MigrationDiscoveryError(
            f"{path.name} contains transaction control ({control[1]!r}); the runner owns "
            "the transaction"
        )
    if _DOLLAR_QUOTE.search(text) is not None:
        raise MigrationDiscoveryError(
            f"{path.name} uses dollar quoting, which the transaction-control guard does not "
            "read; extend the guard before using it"
        )
    if _ESCAPE_STRING.search(text) is not None:
        raise MigrationDiscoveryError(
            f"{path.name} uses an escape-string literal (E'…' or U&'…'), which the "
            "transaction-control guard does not read; write a plain literal instead"
        )
    return sql


def apply_migrations(
    connection: Connection[tuple[Any, ...]],
    migrations: Sequence[Migration],
    *,
    on_outcome: Callable[[MigrationOutcome], None] | None = None,
) -> tuple[MigrationOutcome, ...]:
    """Apply each pending file and its version record together; skip identical applied ones.

    The connection must be idle (no open transaction) so that every file commits on its
    own. The whole run holds the advisory lock, so a second runner waits and then skips;
    the recorded history is checked against the checkout before any file runs; a failing
    file rolls back with its record and stops the run. `on_outcome` is called for each
    outcome after its transaction committed, so a caller can report progress before a
    later failure.
    """
    if not migrations:
        raise MigrationDiscoveryError("no migration to apply")
    if connection.info.transaction_status != TransactionStatus.IDLE:
        raise MigrationError("the migration connection must not have an open transaction")
    with connection.transaction():
        connection.execute("SELECT pg_advisory_lock(%s)", (ADVISORY_LOCK_KEY,))
    try:
        with connection.transaction():
            connection.execute(SCHEMA_MIGRATION_DDL)
        with connection.transaction():
            recorded = _recorded_history(connection)
        _check_history(recorded, migrations)
        outcomes: list[MigrationOutcome] = []
        for migration in migrations:
            outcome = _apply_one(connection, migration, applied=migration.version in recorded)
            outcomes.append(outcome)
            if on_outcome is not None:
                on_outcome(outcome)
        return tuple(outcomes)
    finally:
        if not connection.closed and not connection.broken:
            with connection.transaction():
                connection.execute("SELECT pg_advisory_unlock(%s)", (ADVISORY_LOCK_KEY,))


def _recorded_history(connection: Connection[tuple[Any, ...]]) -> dict[int, tuple[str, str]]:
    rows = connection.execute(
        "SELECT version, name, checksum FROM schema_migration ORDER BY version"
    ).fetchall()
    return {int(version): (str(name), str(checksum)) for version, name, checksum in rows}


def _check_history(
    recorded: Mapping[int, tuple[str, str]], migrations: Sequence[Migration]
) -> None:
    by_version = {migration.version: migration for migration in migrations}
    unknown = sorted(version for version in recorded if version not in by_version)
    if unknown:
        raise MigrationHistoryError(
            "the database records migrations the checkout lacks: "
            + ", ".join(f"{version:04d}_{recorded[version][0]}" for version in unknown)
            + "; update the checkout, nothing was applied"
        )
    for version, (name, checksum) in recorded.items():
        migration = by_version[version]
        if name != migration.name:
            raise MigrationChecksumError(
                f"version {version:04d} was applied as {version:04d}_{name} but the file is "
                f"{migration.path.name}; applied migrations are immutable"
            )
        if checksum != migration.checksum:
            raise MigrationChecksumError(
                f"migration {version:04d}_{name} was applied with checksum {checksum} but the "
                f"file now hashes to {migration.checksum}; applied migrations are immutable"
            )


def _apply_one(
    connection: Connection[tuple[Any, ...]], migration: Migration, *, applied: bool
) -> MigrationOutcome:
    if applied:
        return MigrationOutcome(migration.version, migration.name, "skipped")
    label = f"{migration.version:04d}_{migration.name}"
    try:
        with connection.transaction():
            # A plain str with no parameters goes through the simple query protocol, so the
            # file may hold many statements and '%' stays literal.
            connection.execute(migration.sql)
            if connection.info.transaction_status != TransactionStatus.INTRANS:
                raise MigrationApplyError(
                    f"migration {label} ended the runner's transaction; its statements are "
                    "not recorded as applied"
                )
            connection.execute(
                "INSERT INTO schema_migration (version, name, checksum, applied_at) "
                "VALUES (%s, %s, %s, now())",
                (migration.version, migration.name, migration.checksum),
            )
    except psycopg.Error as error:
        detail = error.diag.message_primary if error.diag.message_primary else str(error)
        raise MigrationApplyError(
            f"migration {label} failed and was rolled back: {detail}"
        ) from error
    return MigrationOutcome(migration.version, migration.name, "applied")
