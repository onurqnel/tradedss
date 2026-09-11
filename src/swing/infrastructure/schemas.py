"""One loader for the checked-in JSON schemas under `schemas/`.

Reads the file, checks that it is a valid Draft 2020-12 schema and returns the validator;
the manifest, claim and setup loaders share it so schema loading and its errors have one
behaviour. No network: `$schema` URLs are never fetched.
"""

import json
from pathlib import Path

from jsonschema import Draft202012Validator


def load_schema_validator(path: Path) -> Draft202012Validator:
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def first_error_text(validator: Draft202012Validator, document: object, name: str) -> str | None:
    """The first schema error by JSON path with the error count, or None when the document fits."""
    errors = sorted(validator.iter_errors(document), key=lambda error: error.json_path)
    if not errors:
        return None
    first = errors[0]
    return f"{first.json_path}: {first.message} ({len(errors)} error(s) against {name})"
