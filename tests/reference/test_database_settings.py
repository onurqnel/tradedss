"""Independent references for the environment-only database settings contract."""

import pytest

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
