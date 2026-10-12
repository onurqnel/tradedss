"""One loader for the checked-in JSON schemas under `schemas/`.

Reads the file, checks that it is a valid Draft 2020-12 schema and returns the validator; the
manifest, claim, setup and calendar loaders share it, so schema loading and its errors have one
behaviour. A read or decoding failure, invalid JSON, an invalid schema and a file nested too
deeply all leave it as one `SchemaFileError` naming the file (#33). No network: `$schema` URLs
are never fetched.
"""

import json
from pathlib import Path

from jsonschema import Draft202012Validator, SchemaError


class SchemaFileError(ValueError):
    """The schema file cannot be loaded; the message names the file."""


def load_schema_validator(path: Path) -> Draft202012Validator:
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
    except SchemaError as error:
        # the one-line text at its path in the schema; jsonschema's multi-line str() dumps the
        # refused part and recurses once per nesting level
        raise SchemaFileError(
            f"{path}: cannot load the JSON schema: {error.json_path}: {error.message}"
        ) from error
    except (OSError, ValueError, OverflowError) as error:
        # OverflowError: the metaschema's `regex` format check compiles each `pattern`, and a
        # repetition count the compiler cannot hold is no re.error
        raise SchemaFileError(f"{path}: cannot load the JSON schema: {error}") from error
    except RecursionError as error:
        raise SchemaFileError(f"{path}: the JSON schema is nested too deeply") from error
    return Draft202012Validator(schema)


def first_error_text(validator: Draft202012Validator, document: object, name: str) -> str | None:
    """The first schema error by JSON path with the error count, or None when the document fits."""
    errors = sorted(validator.iter_errors(document), key=lambda error: error.json_path)
    if not errors:
        return None
    first = errors[0]
    return f"{first.json_path}: {first.message} ({len(errors)} error(s) against {name})"
