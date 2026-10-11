"""Shared fixtures and hand-built inputs for the reference tests.

Database: a missing configuration skips the `postgres`-marked tests with a reason that names
the variables; `SWING_REQUIRE_DATABASE=1` turns that skip into a failure so a recorded
verification run cannot pass by skipping. `module_database` serves the tests of one module
that share one setup from a single throwaway database. The helpers below are shared inputs,
never expected values: `NoOffset`, the fixture CSV reader, the hand-written bar revision of
the #1 tests and `fixed_run_context`, the second `RunContext` adapter (#32), with its hand code
identity `CODE_REVISION` and lock hash `EMPTY_SHA256`.
"""

import csv
import hashlib
import io
import itertools
import json
import os
import threading
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta, tzinfo
from pathlib import Path
from typing import Any

import pytest
from psycopg import Connection, sql

from swing.calculation.contracts import make_bar_key, make_bar_revision
from swing.calculation.numeric import MarketDecimalText
from swing.calculation.types import BarKey, BarRevision, PriceBasis, QualityStatus, Timeframe
from swing.infrastructure.database import connect
from swing.infrastructure.provenance import CodeIdentity
from swing.infrastructure.settings import ConfigurationError, DatabaseSettings
from swing.runs import RunContext

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "demo"
MIGRATIONS_DIR = ROOT / "migrations"
HEX64_ZERO = "0" * 64
# The demo manifest's hash: sha256sum over the 9,368 sorted-keys canonical bytes of its
# hashed fields, produced in the shell with the plain json module (2026-09-13, issue #11:
# `feed` is hashed; the 2026-09-10 value b0a59cd6…8461 had no feed key).
DEMO_MANIFEST_HASH = "de0b542f00f2d0ea42ec6346fd326275ec3f3814c6606fc177d8731fa80650b8"
DEMO_MANIFEST_BYTES = 9368
HASHED_MANIFEST_FIELDS = (
    "coverage_end",
    "coverage_start",
    "dataset_id",
    "dataset_version",
    "feed",
    "inputs",
    "instrument_ids",
    "numeric_policy_version",
    "time_policy_version",
)
# The hand-written bar of the #1 tests: sha256sum of
# {"close":"101.50","high":"102.00","is_closed":true,"low":"99.25","open":"100.00","volume":"12345"}
# is CLOSED_BAR_HASH (worklog 2026-09-10).
BAR_START = datetime(2026, 9, 8, 13, 30, tzinfo=UTC)
BAR_END = datetime(2026, 9, 8, 20, 0, tzinfo=UTC)
BAR_RECEIVED = datetime(2026, 9, 8, 20, 0, 5, tzinfo=UTC)
BAR_READY = datetime(2026, 9, 8, 20, 0, 6, tzinfo=UTC)
# The hand code identity of `fixed_run_context` and of the records the replay tests build, moved
# here unchanged from test_replay.py (#32): a full 40-hex revision written by hand, and the
# sha256 of empty bytes as the lock hash.
CODE_REVISION = "0123456789abcdef0123456789abcdef01234567"
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

_counter = itertools.count(1)


class NoOffset(tzinfo):
    """Aware by attribute but not by contract: tzinfo is set while utcoffset is None."""

    def utcoffset(self, dt: datetime | None) -> timedelta | None:
        return None

    def dst(self, dt: datetime | None) -> timedelta | None:
        return None

    def tzname(self, dt: datetime | None) -> str | None:
        return None


def plain_manifest_bytes(document: dict[str, Any]) -> bytes:
    """The hashed fields of a manifest document as canonical bytes, with the plain json module."""
    hashed = {name: document[name] for name in HASHED_MANIFEST_FIELDS}
    hashed["inputs"] = [
        {key: item[key] for key in ("content_hash", "input_kind", "input_ref")}
        for item in document["inputs"]
    ]
    return json.dumps(hashed, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def plain_manifest_hash(document: dict[str, Any]) -> str:
    return hashlib.sha256(plain_manifest_bytes(document)).hexdigest()


def fixture_rows(relative: str) -> list[dict[str, str]]:
    """The rows of one fixture CSV file, read with the plain csv module."""
    return list(
        csv.DictReader(
            io.StringIO((FIXTURE_DIR / relative).read_text(encoding="utf-8"), newline="")
        )
    )


def in_a_small_stack(call: Callable[[], object]) -> BaseException | None:
    """Run `call` on a thread with a fixed 1 MiB stack; return what it raised, else None.

    The C JSON decoder raises RecursionError when it runs out of C stack, so the nesting that
    overflows depends on the process stack limit: 100 000 levels overflow under
    `ulimit -s 8192` but parse under `ulimit -s unlimited`, as on the CI runner (measured
    2026-09-14). A thread's stack size is fixed when it starts, so the overflow is the same on
    every machine.
    """
    raised: list[BaseException | None] = [None]

    def run() -> None:
        try:
            call()
        except BaseException as error:
            raised[0] = error

    previous = threading.stack_size(1024 * 1024)
    try:
        thread = threading.Thread(target=run)
        thread.start()
    finally:
        threading.stack_size(previous)
    thread.join()
    return raised[0]


def hand_bar_key(interval_start: datetime = BAR_START) -> BarKey:
    return make_bar_key(
        instrument_id="AAPL-SYN",
        feed="fixture",
        timeframe=Timeframe.DAY,
        interval_start=interval_start,
        price_basis=PriceBasis.SPLIT_ADJUSTED,
    )


def hand_bar_revision(
    close_text: str = "101.50",
    *,
    is_closed: bool = True,
    open_text: str = "100.00",
    high_text: str = "102.00",
    low_text: str = "99.25",
    volume_text: str = "12345",
    interval_end: datetime = BAR_END,
    received_at: datetime = BAR_RECEIVED,
    ready_at: datetime = BAR_READY,
    raw_object_hash: str = HEX64_ZERO,
    quality_status: object = QualityStatus.OK,
) -> BarRevision:
    return make_bar_revision(
        hand_bar_key(),
        interval_end=interval_end,
        open_text=MarketDecimalText(open_text),
        high_text=MarketDecimalText(high_text),
        low_text=MarketDecimalText(low_text),
        close_text=MarketDecimalText(close_text),
        volume_text=MarketDecimalText(volume_text),
        is_closed=is_closed,
        quality_status=quality_status,  # type: ignore[arg-type]
        provider_available_at=None,
        received_at=received_at,
        ready_at=ready_at,
        raw_object_hash=raw_object_hash,
    )


def fixed_run_context(
    *,
    revision: str = CODE_REVISION,
    dirty: bool = False,
    dependency_lock_hash: str = EMPTY_SHA256,
) -> RunContext:
    """The `RunContext` the `swing.runs` docstring promises tests, from hand inputs only (#32).

    The clock reads 2026-09-01T09:00:00Z, then one second later at each further reading; the
    minter answers `run-fixed-1`, `run-fixed-2`, … in minting order; the code identity is the
    given revision and dirty flag. Each call starts both counts afresh; a context made with
    `dataclasses.replace` shares them.
    """
    readings = itertools.count()
    run_ids = itertools.count(1)
    return RunContext(
        clock=lambda: datetime(2026, 9, 1, 9, 0, tzinfo=UTC) + timedelta(seconds=next(readings)),
        mint_run_id=lambda: f"run-fixed-{next(run_ids)}",
        code_identity=CodeIdentity(revision=revision, dirty=dirty),
        dependency_lock_hash=dependency_lock_hash,
    )


@pytest.fixture(scope="session")
def database_settings() -> DatabaseSettings:
    try:
        return DatabaseSettings.from_environment(os.environ)
    except ConfigurationError as error:
        if os.environ.get("SWING_REQUIRE_DATABASE") == "1":
            pytest.fail(f"SWING_REQUIRE_DATABASE=1 but the database is not configured: {error}")
        pytest.skip(f"PostgreSQL tests skipped, not passed: {error}")


def _throwaway_database(settings: DatabaseSettings) -> Iterator[DatabaseSettings]:
    name = f"swing_test_{os.getpid()}_{next(_counter)}"
    with connect(settings, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
        try:
            yield replace(settings, dbname=name)
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


@pytest.fixture
def isolated_database(database_settings: DatabaseSettings) -> Iterator[DatabaseSettings]:
    """Create a fresh database for one test and drop it afterwards, sessions included."""
    yield from _throwaway_database(database_settings)


@pytest.fixture(scope="module")
def module_database(database_settings: DatabaseSettings) -> Iterator[DatabaseSettings]:
    """One fresh database for the tests of a module that share one setup; dropped after the
    module. A test that writes to it must leave nothing the module's other tests read."""
    yield from _throwaway_database(database_settings)


@pytest.fixture
def db_connection(isolated_database: DatabaseSettings) -> Iterator[Connection[tuple[Any, ...]]]:
    with connect(isolated_database) as connection:
        yield connection
