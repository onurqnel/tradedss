"""Independent references for the environment-only database settings contract, and for the
secret path of a failed connection under the documented `make test` form."""

import os
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest

from swing.infrastructure.database import DatabaseSessionError, connect
from swing.infrastructure.settings import ConfigurationError, DatabaseSettings

COMPLETE = {
    "POSTGRES_PORT": "55432",
    "POSTGRES_DB": "swing_trade",
    "POSTGRES_USER": "swing",
    "POSTGRES_PASSWORD": "s3cr3t-probe",
}


def test_complete_environment_defaults_the_host_to_loopback() -> None:
    settings = DatabaseSettings.from_environment(COMPLETE)
    assert settings.host == "127.0.0.1"
    assert settings.port == 55432
    assert settings.dbname == "swing_trade"
    assert settings.user == "swing"
    assert settings.password == "s3cr3t-probe"


def test_explicit_host_is_used() -> None:
    settings = DatabaseSettings.from_environment({**COMPLETE, "POSTGRES_HOST": "::1"})
    assert settings.host == "::1"


@pytest.mark.parametrize(
    "variable", ["POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"]
)
def test_a_missing_or_empty_variable_is_named(variable: str) -> None:
    missing = {name: value for name, value in COMPLETE.items() if name != variable}
    with pytest.raises(ConfigurationError, match=variable):
        DatabaseSettings.from_environment(missing)
    with pytest.raises(ConfigurationError, match=variable):
        DatabaseSettings.from_environment({**COMPLETE, variable: ""})


@pytest.mark.parametrize(
    "port", ["abc", "0", "65536", "-1", "5432.0", "５４３２", "٥٤٣٢", " 5432", "5432 ", "+5432"]
)
def test_a_bad_port_names_the_variable(port: str) -> None:
    with pytest.raises(ConfigurationError, match="POSTGRES_PORT"):
        DatabaseSettings.from_environment({**COMPLETE, "POSTGRES_PORT": port})


def test_the_password_never_appears_in_repr_or_str() -> None:
    settings = DatabaseSettings.from_environment(COMPLETE)
    assert "s3cr3t-probe" not in repr(settings)
    assert "s3cr3t-probe" not in str(settings)
    assert "127.0.0.1" in repr(settings)


def test_error_text_for_a_missing_password_names_no_other_value() -> None:
    with pytest.raises(ConfigurationError) as excinfo:
        DatabaseSettings.from_environment({**COMPLETE, "POSTGRES_PASSWORD": ""})
    assert "swing_trade" not in str(excinfo.value)


def _parameters(settings: DatabaseSettings, monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """The keyword parameters `connect` hands psycopg, which then refuses the connection."""
    seen: dict[str, object] = {}

    def refused(**parameters: object) -> None:
        seen.update(parameters)
        raise psycopg.OperationalError("refused by the test")

    monkeypatch.setattr(psycopg, "connect", refused)
    with pytest.raises(DatabaseSessionError):
        connect(settings)
    return seen


def test_a_root_certificate_turns_on_verify_full_against_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    environment = {**COMPLETE, "POSTGRES_SSLROOTCERT": "certs/hand-root.crt"}
    parameters = _parameters(DatabaseSettings.from_environment(environment), monkeypatch)
    assert (parameters["sslmode"], parameters["sslrootcert"]) == (
        "verify-full",
        "certs/hand-root.crt",
    )


@pytest.mark.parametrize("environment", [COMPLETE, {**COMPLETE, "POSTGRES_SSLROOTCERT": ""}])
def test_without_a_root_certificate_no_tls_parameter_is_passed(
    environment: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    parameters = _parameters(DatabaseSettings.from_environment(environment), monkeypatch)
    assert "sslmode" not in parameters and "sslrootcert" not in parameters
    assert parameters["options"] == "-c TimeZone=UTC"


ROOT = Path(__file__).resolve().parents[2]
_CHILD_MARKER = "SWING_SECRET_PATH_PROBE_CHILD"


def test_a_failed_connection_under_the_documented_test_form_prints_no_parameter(
    tmp_path: Path,
) -> None:
    """pytest's long traceback can print `conninfo`; a scratch test lets the connection error
    escape under the repository's configuration, and the fake password must appear nowhere."""
    probe = tmp_path / "test_probe_leak.py"
    # The value reaches the scratch test through the environment, as a real password would,
    # so no source line pytest echoes carries it.
    probe.write_text(
        "import os\n"
        "\n"
        "from swing.infrastructure.database import connect\n"
        "from swing.infrastructure.settings import DatabaseSettings\n"
        "\n"
        "\n"
        "def test_connect_to_a_closed_port() -> None:\n"
        "    settings = DatabaseSettings.from_environment(os.environ)\n"
        "    connect(settings)\n",
        encoding="utf-8",
    )
    if os.environ.get(_CHILD_MARKER) == "1":
        pytest.skip("the child pytest of the secret-path test never runs this test again")
    # The child inherits neither PYTEST_ADDOPTS (a file list there would make it collect this
    # test and recurse) nor any POSTGRES_* name of the parent.
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("POSTGRES_") and name != "PYTEST_ADDOPTS"
    }
    environment[_CHILD_MARKER] = "1"
    environment.update(
        POSTGRES_HOST="127.0.0.1",
        POSTGRES_PORT="1",
        POSTGRES_DB="probe",
        POSTGRES_USER="probe",
        POSTGRES_PASSWORD="FAKE-SECRET-PROBE",
    )
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-c",
            str(ROOT / "pyproject.toml"),
            "-p",
            "no:cacheprovider",
            "-q",
            str(probe),
        ],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    output = completed.stdout + completed.stderr
    assert completed.returncode == 1
    assert "1 failed" in output
    assert "DatabaseSessionError" in output  # psycopg's frames never enter the traceback
    assert "OperationalError" not in output
    leaked = "FAKE-SECRET-PROBE" in output
    assert leaked is False
