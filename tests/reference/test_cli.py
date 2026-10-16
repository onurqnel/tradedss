"""References for the `swing` console entry point: help without a database, clear failures.

Every command runs in-process through `swing.cli.main` with explicit paths, so the tests do
not depend on the working directory; one subprocess smoke test proves the module entry.
"""

import importlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import psycopg
import pytest
from conftest import MIGRATIONS_DIR
from psycopg import errors

import swing.cli
from swing.infrastructure.database import DatabaseSessionError
from swing.infrastructure.provenance import CodeIdentity
from swing.infrastructure.settings import REQUIRED_VARIABLES, DatabaseSettings

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "schemas"
MANIFEST = ROOT / "fixtures" / "demo" / "manifest.json"
DEMO_INPUTS = 58


def _environment_without_database() -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if not name.startswith("POSTGRES_")}


def _configure(monkeypatch: pytest.MonkeyPatch, settings: DatabaseSettings) -> None:
    monkeypatch.setenv("POSTGRES_HOST", settings.host)
    monkeypatch.setenv("POSTGRES_PORT", str(settings.port))
    monkeypatch.setenv("POSTGRES_DB", settings.dbname)
    monkeypatch.setenv("POSTGRES_USER", settings.user)
    monkeypatch.setenv("POSTGRES_PASSWORD", settings.password)


def _unconfigure(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("POSTGRES_HOST", *REQUIRED_VARIABLES):
        monkeypatch.delenv(name, raising=False)


def test_the_module_entry_prints_help_without_a_database() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "swing.cli", "--help"],
        env=_environment_without_database(),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert completed.returncode == 0
    assert "db" in completed.stdout
    assert "ingest" in completed.stdout
    assert completed.stderr == ""


def test_help_names_the_settings_and_flags(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        swing.cli.main(["db", "upgrade", "--help"])
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    assert "--migrations-dir" in out
    for name in ("POSTGRES_HOST", *REQUIRED_VARIABLES):
        assert name in out
    with pytest.raises(SystemExit) as excinfo:
        swing.cli.main(["ingest", "--help"])
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    for flag in ("--manifest", "--raw-dir", "--schema-dir"):
        assert flag in out


@pytest.mark.parametrize(
    "arguments",
    [
        ["db", "upgrade"],
        ["ingest", "--manifest", str(MANIFEST)],
        # issue #29: `swing ingest` reads the settings before the manifest
        ["ingest", "--manifest", str(MANIFEST.with_name("absent.json"))],
    ],
)
def test_a_command_without_configuration_exits_two_naming_the_variables(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], arguments: list[str]
) -> None:
    _unconfigure(monkeypatch)
    assert swing.cli.main(arguments) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("swing: ")
    assert "POSTGRES_PASSWORD" in captured.err


def test_no_subcommand_is_a_usage_error_not_a_success(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        swing.cli.main([])
    assert excinfo.value.code == 2
    assert capsys.readouterr().out == ""


def test_importing_and_helping_open_no_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("psycopg.connect was called")

    monkeypatch.setattr(psycopg, "connect", refuse)
    module = importlib.reload(swing.cli)
    with pytest.raises(SystemExit) as excinfo:
        module.main(["--help"])
    assert excinfo.value.code == 0


def test_a_refused_session_setting_exits_one_not_two(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Exit 2 is reserved for configuration; a session the server refuses is a database error."""
    _configure(monkeypatch, DatabaseSettings("127.0.0.1", 1, "probe", "probe", "not-a-real-secret"))

    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise DatabaseSessionError("the database session did not accept TimeZone=UTC")

    monkeypatch.setattr(swing.cli, "connect", refuse)
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ")
    assert "TimeZone" in captured.err


def test_a_closed_port_exits_one_without_a_traceback_or_the_password(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _configure(monkeypatch, DatabaseSettings("127.0.0.1", 1, "probe", "probe", "FAKE-SECRET-PROBE"))
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: database connection failed")
    assert "FAKE-SECRET-PROBE" not in captured.err
    assert "Traceback" not in captured.err


@pytest.mark.postgres
def test_db_upgrade_applies_to_the_isolated_database(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _configure(monkeypatch, isolated_database)
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    first = capsys.readouterr().out.splitlines()
    assert first[0] == "0001 core applied"
    assert first[-1] == "0011 index_membership applied"
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    assert "0001 core skipped" in capsys.readouterr().out


@pytest.mark.postgres
def test_a_failing_migration_prints_the_committed_outcomes_and_exits_one(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    _configure(monkeypatch, isolated_database)
    (tmp_path / "0001_core.sql").write_bytes((MIGRATIONS_DIR / "0001_core.sql").read_bytes())
    (tmp_path / "0002_bad.sql").write_text("INSERT INTO nowhere VALUES (1);\n", encoding="utf-8")
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(tmp_path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == "0001 core applied\n"
    assert captured.err.startswith("swing: ")
    assert "0002_bad" in captured.err
    assert "nowhere" in captured.err
    assert "Traceback" not in captured.err


@pytest.mark.parametrize(
    "content",
    [b"", b"-- todo\n", b"CREATE TABLE a (id int);\nCOMMIT;\n"],
)
def test_a_rejected_migration_file_exits_one_naming_it(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    content: bytes,
) -> None:
    _configure(monkeypatch, DatabaseSettings("127.0.0.1", 1, "probe", "probe", "not-a-real-secret"))
    (tmp_path / "0001_core.sql").write_bytes((MIGRATIONS_DIR / "0001_core.sql").read_bytes())
    (tmp_path / "0002_empty.sql").write_bytes(content)
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(tmp_path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("swing: ")
    assert "0002_empty.sql" in captured.err


@pytest.mark.postgres
def test_ingest_loads_the_demo_fixtures_and_reports_each_input(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    _configure(monkeypatch, isolated_database)
    raw_dir = str(tmp_path / "raw")
    ingest = [
        "ingest",
        "--manifest",
        str(MANIFEST),
        "--schema-dir",
        str(SCHEMA_DIR),
        "--raw-dir",
        raw_dir,
    ]
    assert swing.cli.main(ingest) == 1
    assert "swing db upgrade" in capsys.readouterr().err
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    capsys.readouterr()
    assert swing.cli.main(ingest) == 0
    first = capsys.readouterr().out.splitlines()
    assert len(first) == DEMO_INPUTS + 1
    assert first[0].startswith("bar_file bars/daily/BENCH.raw.csv rows=260 inserted=260 existing=0")
    assert first[-1].startswith("dataset demo 1 manifest_hash=")
    assert first[-1].endswith(" registered")
    assert swing.cli.main(ingest) == 0
    second = capsys.readouterr().out.splitlines()
    assert "inserted=0 existing=260" in second[0]
    assert second[-1].endswith(" already registered")
    absent = str(ROOT / "fixtures" / "absent" / "manifest.json")
    assert swing.cli.main(["ingest", "--manifest", absent, "--raw-dir", raw_dir]) == 1
    assert "absent" in capsys.readouterr().err


def test_a_database_error_during_a_command_exits_one_without_a_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _configure(monkeypatch, DatabaseSettings("127.0.0.1", 1, "probe", "probe", "not-a-real-secret"))

    class _Connection:
        def __enter__(self) -> _Connection:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    monkeypatch.setattr(swing.cli, "connect", lambda settings: _Connection())

    def cancelled(*args: Any, **kwargs: Any) -> Any:
        raise errors.QueryCanceled("canceling statement due to statement timeout")

    monkeypatch.setattr(swing.cli, "ingest_dataset", cancelled)
    assert (
        swing.cli.main(["ingest", "--manifest", str(MANIFEST), "--schema-dir", str(SCHEMA_DIR)])
        == 1
    )
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: database error: QueryCanceled")
    assert "Traceback" not in captured.err


def test_ingest_refuses_a_faulty_manifest_before_connecting(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Issue #29: the settings, then the manifest, then the archive and the connection. The feed
    is edited and the shipped `manifest_hash` kept; `load_manifest` reads only the manifest
    file, so the copy needs none of the inputs."""
    _configure(monkeypatch, DatabaseSettings("127.0.0.1", 1, "probe", "probe", "not-a-real-secret"))

    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("psycopg.connect was called")

    monkeypatch.setattr(psycopg, "connect", refuse)
    document = json.loads(MANIFEST.read_text(encoding="utf-8"))
    document["feed"] = "other-feed"
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(document), encoding="utf-8")
    raw_dir = tmp_path / "raw"
    arguments = ["ingest", "--manifest", str(manifest), "--schema-dir", str(SCHEMA_DIR)]
    assert swing.cli.main([*arguments, "--raw-dir", str(raw_dir)]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and "manifest_hash" in captured.err
    assert "Traceback" not in captured.err
    assert not raw_dir.exists()


@pytest.mark.postgres
def test_a_manifest_or_schema_fault_exits_one_naming_it(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    import json
    import shutil

    _configure(monkeypatch, isolated_database)
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    capsys.readouterr()
    raw_dir = str(tmp_path / "raw")
    schema_dir = tmp_path / "schemas"
    schema_dir.mkdir()
    shutil.copy(SCHEMA_DIR / "dataset-manifest.schema.json", schema_dir)
    arguments = ["ingest", "--manifest", str(MANIFEST), "--raw-dir", raw_dir, "--schema-dir"]
    assert swing.cli.main([*arguments, str(schema_dir)]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and "extraction.schema.json" in captured.err
    assert "Traceback" not in captured.err
    copy = tmp_path / "demo"
    shutil.copytree(MANIFEST.parent, copy)
    document = json.loads((copy / "manifest.json").read_text(encoding="utf-8"))
    document["fixture"]["text"]["source"]["rights"]["storage"] = False
    (copy / "manifest.json").write_text(json.dumps(document), encoding="utf-8")
    assert (
        swing.cli.main(["ingest", "--manifest", str(copy / "manifest.json"), "--raw-dir", raw_dir])
        == 1
    )
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and "storage" in captured.err
    assert captured.out == ""
    assert not Path(raw_dir).exists()


def test_the_cli_context_carries_the_code_identity_and_the_lock_hash_it_reads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Issue #47 follow-up C1 (review 2): `_context` passes the revision and the dirty flag it
    read with git and the lock hash it computed, unchanged. Hand values that differ from every
    fixture's; the two mutants (`dirty=False`, `revision="0" * 40`) survived both suites before it:
    the tests that assert those fields patch `_context` whole, and no test compares a real-context
    run's revision or dirty flag with git's answer."""
    revision = "fedcba9876543210fedcba9876543210fedcba98"
    lock_hash = "1" * 64
    monkeypatch.setattr(
        swing.cli, "current_code_identity", lambda repo: CodeIdentity(revision=revision, dirty=True)
    )
    monkeypatch.setattr(swing.cli, "dependency_lock_hash", lambda lock: lock_hash)
    context = swing.cli._context()
    assert (context.code_revision, context.code_revision_dirty, context.dependency_lock_hash) == (
        revision,
        True,
        lock_hash,
    )
