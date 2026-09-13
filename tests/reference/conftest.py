"""Shared fixtures: the environment-only settings and one throwaway database per test.

A missing configuration skips the `postgres`-marked tests with a reason that names the
variables; `SWING_REQUIRE_DATABASE=1` turns that skip into a failure so a recorded
verification run cannot pass by skipping. `module_database` serves the read-only tests of one
module from a single throwaway database.
"""

import itertools
import os
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest
from psycopg import Connection, sql

from swing.infrastructure.database import connect
from swing.infrastructure.settings import ConfigurationError, DatabaseSettings

_counter = itertools.count(1)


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
    """One fresh database for the read-only tests of a module; dropped after the module."""
    yield from _throwaway_database(database_settings)


@pytest.fixture
def db_connection(isolated_database: DatabaseSettings) -> Iterator[Connection[tuple[Any, ...]]]:
    with connect(isolated_database) as connection:
        yield connection
