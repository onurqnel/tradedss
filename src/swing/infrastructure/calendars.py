"""File boundary for versioned session calendars under `calendars/` (issue #7).

Reads one JSON file with `parse_calendar_json` (strict UTF-8, no repeated key, as a replay reads
the archived bytes), checks it against `schemas/calendar.schema.json` and hands the document to
the pure builder in `swing.calculation.session_calendar`, which checks the calendar rules and
recomputes the definition hash. No network and no database.
"""

from pathlib import Path
from typing import Final

from jsonschema import SchemaError

from swing.calculation.contracts import ContractError
from swing.calculation.session_calendar import (
    SessionCalendar,
    calendar_from_document,
    parse_calendar_json,
)
from swing.infrastructure.schemas import first_error_text, load_schema_validator

CALENDAR_SCHEMA_FILE_NAME: Final = "calendar.schema.json"


class CalendarFileError(ValueError):
    """The file is not a valid session calendar; the message names the first problem."""


def load_calendar_file(path: Path, *, schema_dir: Path) -> SessionCalendar:
    schema_path = schema_dir / CALENDAR_SCHEMA_FILE_NAME
    try:
        validator = load_schema_validator(schema_path)
    except (OSError, ValueError, SchemaError) as error:
        raise CalendarFileError(
            f"{schema_path}: cannot load the calendar schema: {error}"
        ) from None
    try:
        document = parse_calendar_json(path.read_bytes())
    except (OSError, ValueError) as error:
        raise CalendarFileError(f"{path}: cannot read the calendar file: {error}") from error
    except RecursionError as error:
        raise CalendarFileError(f"{path}: the calendar file is nested too deeply") from error
    error_text = first_error_text(validator, document, CALENDAR_SCHEMA_FILE_NAME)
    if error_text is not None:
        raise CalendarFileError(f"{path}: {error_text}")
    try:
        return calendar_from_document(document)
    except ContractError as error:
        raise CalendarFileError(f"{path}: {error}") from error
