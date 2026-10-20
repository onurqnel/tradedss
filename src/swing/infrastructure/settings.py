"""Database settings from the process environment; nothing here reads a file or prints a secret."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final, Self, final

REQUIRED_VARIABLES: Final = ("POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD")
HOST_VARIABLE: Final = "POSTGRES_HOST"
DEFAULT_HOST: Final = "127.0.0.1"
ROOT_CERTIFICATE_VARIABLE: Final = "POSTGRES_SSLROOTCERT"


class ConfigurationError(ValueError):
    """A required setting is missing or malformed; the message names the variable only."""


@final
@dataclass(frozen=True, slots=True)
class DatabaseSettings:
    """Connection parameters: the local Compose database on loopback, or, with a root
    certificate, a server verified against it (TLS `verify-full`), such as Supabase's pooler."""

    host: str
    port: int
    dbname: str
    user: str
    password: str = field(repr=False)
    sslrootcert: str | None = None

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> Self:
        """Read `POSTGRES_*`; an empty value counts as unset (`.env.example` ships one)."""
        values = {name: environ.get(name, "") for name in REQUIRED_VARIABLES}
        missing = [name for name, value in values.items() if value == ""]
        if missing:
            raise ConfigurationError(
                f"{', '.join(missing)} not set in the process environment; export the local "
                "database settings before running this command"
            )
        host = environ.get(HOST_VARIABLE, "") or DEFAULT_HOST
        port_text = values["POSTGRES_PORT"]
        if not (port_text.isascii() and port_text.isdecimal()) or not 1 <= int(port_text) <= 65535:
            raise ConfigurationError("POSTGRES_PORT must be an integer between 1 and 65535")
        return cls(
            host=host,
            port=int(port_text),
            dbname=values["POSTGRES_DB"],
            user=values["POSTGRES_USER"],
            password=values["POSTGRES_PASSWORD"],
            sslrootcert=environ.get(ROOT_CERTIFICATE_VARIABLE) or None,
        )
