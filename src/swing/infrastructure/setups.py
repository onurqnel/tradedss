"""File boundary for versioned setup definitions under `setups/` (issue #3).

Reads one JSON file, checks it against `schemas/setup.schema.json` and hands the document to
the pure builder in `swing.calculation.setup`, which reads every threshold under decimal-v1
and recomputes the definition hash. No network and no database.
"""

import json
from pathlib import Path
from typing import Final

from jsonschema import Draft202012Validator

from swing.calculation.contracts import ContractError
from swing.calculation.setup import SetupDefinition, setup_definition_from_document

SETUP_SCHEMA_FILE_NAME: Final = "setup.schema.json"


class SetupFileError(ValueError):
    """The file is not a valid setup definition; the message names the first problem."""


def load_setup_file(path: Path, *, schema_dir: Path) -> SetupDefinition:
    schema = json.loads((schema_dir / SETUP_SCHEMA_FILE_NAME).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SetupFileError(f"{path}: cannot read the setup file: {error}") from error
    errors = sorted(validator.iter_errors(document), key=lambda error: error.json_path)
    if errors:
        first = errors[0]
        raise SetupFileError(
            f"{path}: {first.json_path}: {first.message} "
            f"({len(errors)} error(s) against {SETUP_SCHEMA_FILE_NAME})"
        )
    if not isinstance(document, dict):
        raise SetupFileError(f"{path}: the setup file must hold a JSON object")
    try:
        return setup_definition_from_document(document)
    except ContractError as error:
        raise SetupFileError(f"{path}: {error}") from error
