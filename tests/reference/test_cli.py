"""References for the `swing` console entry point: help without a database, clear failures."""

import importlib
import os
import subprocess
import sys
from typing import Any

import psycopg
import pytest

import swing.cli
from swing.infrastructure.settings import DatabaseSettings


def _environment_without_database() -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if not name.startswith("POSTGRES_")}


def _run(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "swing.cli", *arguments],
        env=_environment_without_database(),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def test_help_runs_without_a_database() -> None:
    completed = _run("--help")
    assert completed.returncode == 0
    assert "db" in completed.stdout
    assert completed.stderr == ""
    upgrade_help = _run("db", "upgrade", "--help")
    assert upgrade_help.returncode == 0
    assert "--migrations-dir" in upgrade_help.stdout


def test_db_upgrade_without_configuration_exits_two_without_a_traceback() -> None:
    completed = _run("db", "upgrade")
    assert completed.returncode == 2
    assert "POSTGRES_PASSWORD" in completed.stderr
    assert "Traceback" not in completed.stderr
    assert completed.stdout == ""


def test_no_subcommand_is_a_usage_error_not_a_success() -> None:
    completed = _run()
    assert completed.returncode == 2
    assert completed.stdout == ""


def test_importing_and_helping_open_no_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("psycopg.connect was called")

    monkeypatch.setattr(psycopg, "connect", refuse)
    module = importlib.reload(swing.cli)
    with pytest.raises(SystemExit) as excinfo:
        module.main(["--help"])
    assert excinfo.value.code == 0


@pytest.mark.postgres
def test_db_upgrade_applies_to_the_isolated_database(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("POSTGRES_HOST", isolated_database.host)
    monkeypatch.setenv("POSTGRES_PORT", str(isolated_database.port))
    monkeypatch.setenv("POSTGRES_DB", isolated_database.dbname)
    monkeypatch.setenv("POSTGRES_USER", isolated_database.user)
    monkeypatch.setenv("POSTGRES_PASSWORD", isolated_database.password)
    assert swing.cli.main(["db", "upgrade"]) == 0
    assert "0001 core applied" in capsys.readouterr().out
    assert swing.cli.main(["db", "upgrade"]) == 0
    assert "0001 core skipped" in capsys.readouterr().out


def test_ingest_help_runs_without_a_database() -> None:
    completed = _run("ingest", "--help")
    assert completed.returncode == 0
    assert "--manifest" in completed.stdout
    assert "--raw-dir" in completed.stdout
    assert "--schema-dir" in completed.stdout
    assert completed.stderr == ""


def test_ingest_without_configuration_exits_two_without_a_traceback() -> None:
    completed = _run("ingest", "--manifest", "fixtures/demo/manifest.json")
    assert completed.returncode == 2
    assert "POSTGRES_PASSWORD" in completed.stderr
    assert "Traceback" not in completed.stderr
    assert completed.stdout == ""


@pytest.mark.postgres
def test_ingest_loads_the_demo_fixtures_and_reports_each_input(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Any,
) -> None:
    monkeypatch.setenv("POSTGRES_HOST", isolated_database.host)
    monkeypatch.setenv("POSTGRES_PORT", str(isolated_database.port))
    monkeypatch.setenv("POSTGRES_DB", isolated_database.dbname)
    monkeypatch.setenv("POSTGRES_USER", isolated_database.user)
    monkeypatch.setenv("POSTGRES_PASSWORD", isolated_database.password)
    assert swing.cli.main(["ingest", "--manifest", "fixtures/demo/manifest.json"]) == 1
    assert "swing db upgrade" in capsys.readouterr().err
    assert swing.cli.main(["db", "upgrade"]) == 0
    capsys.readouterr()
    raw_dir = str(tmp_path / "raw")
    assert (
        swing.cli.main(
            ["ingest", "--manifest", "fixtures/demo/manifest.json", "--raw-dir", raw_dir]
        )
        == 0
    )
    first = capsys.readouterr().out.splitlines()
    assert len(first) == 58 + 1
    assert first[0].startswith("bar_file bars/daily/BENCH.raw.csv rows=260 inserted=260 existing=0")
    assert first[-1].startswith("dataset demo 1 manifest_hash=")
    assert (
        swing.cli.main(
            ["ingest", "--manifest", "fixtures/demo/manifest.json", "--raw-dir", raw_dir]
        )
        == 0
    )
    second = capsys.readouterr().out.splitlines()
    assert "inserted=0 existing=260" in second[0]
    assert (
        swing.cli.main(
            ["ingest", "--manifest", "fixtures/absent/manifest.json", "--raw-dir", raw_dir]
        )
        == 1
    )
    assert "absent" in capsys.readouterr().err
