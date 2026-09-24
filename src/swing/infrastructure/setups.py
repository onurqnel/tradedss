"""File boundary for versioned setup definitions under `setups/` (issue #3).

Reads one JSON file, checks it against `schemas/setup.schema.json` and hands the document to
the pure builder in `swing.calculation.setup`, which reads every threshold under decimal-v1
(at most eight decimals, renderable at the 28-digit precision; #15) and recomputes the
definition hash. No network and no database.
"""

import json
from pathlib import Path
from typing import Final

from jsonschema import SchemaError

from swing.calculation.contracts import ContractError
from swing.calculation.setup import SetupDefinition, setup_definition_from_document
from swing.infrastructure.schemas import first_error_text, load_schema_validator

SETUP_SCHEMA_FILE_NAME: Final = "setup.schema.json"


class SetupFileError(ValueError):
    """The file is not a valid setup definition; the message names the first problem."""


def load_setup_file(path: Path, *, schema_dir: Path) -> SetupDefinition:
    schema_path = schema_dir / SETUP_SCHEMA_FILE_NAME
    try:
        validator = load_schema_validator(schema_path)
    except (OSError, ValueError, SchemaError) as error:
        # one error boundary per command (#11): a missing or broken schema names the file
        raise SetupFileError(f"{schema_path}: cannot load the setup schema: {error}") from None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SetupFileError(f"{path}: cannot read the setup file: {error}") from error
    except RecursionError as error:
        raise SetupFileError(
            f"{path}: the setup file is nested too deeply to be a setup definition"
        ) from error
    error_text = first_error_text(validator, document, SETUP_SCHEMA_FILE_NAME)
    if error_text is not None:
        raise SetupFileError(f"{path}: {error_text}")
    if not isinstance(document, dict):
        raise SetupFileError(f"{path}: the setup file must hold a JSON object")
    try:
        return setup_definition_from_document(document)
    except ContractError as error:
        raise SetupFileError(f"{path}: {error}") from error
