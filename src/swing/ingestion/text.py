"""Validation of permitted, untrusted text and prepared raw claims.

A note is data: nothing here executes, fetches or interprets its content. A claim payload
passes the strict envelope of `schemas/extraction.schema.json` (unknown fields, wrong types
and missing fields are rejected) and then the code checks the schema cannot express: the two
instants must parse under utc-v1, and the evidence range must be a non-empty span inside the
source text, counted in code points. The result is the nominal `LLMExtractedRawData` only;
no number is ever read from `raw_value_text` here or anywhere else.
"""

from datetime import datetime
from pathlib import Path
from typing import Final

from jsonschema import Draft202012Validator

from swing.calculation.timebase import TimePolicyError, parse_instant_text
from swing.calculation.types import LLMExtractedRawData
from swing.infrastructure.schemas import load_schema_validator

CLAIM_SCHEMA_FILE_NAME: Final = "extraction.schema.json"


class ClaimValidationError(ValueError):
    """The payload is outside the envelope or its evidence/time fields cannot be verified."""


def load_claim_schema(path: Path) -> Draft202012Validator:
    return load_schema_validator(path)


def validate_claim_payload(
    payload: object, *, validator: Draft202012Validator, source_text: str
) -> LLMExtractedRawData:
    errors = sorted(validator.iter_errors(payload), key=lambda error: error.json_path)
    if errors:
        raise ClaimValidationError(
            "; ".join(f"{error.json_path}: {error.message}" for error in errors)
        )
    if not isinstance(payload, dict):
        raise ClaimValidationError("the payload must be a JSON object")
    published_at_text = payload["published_at"]
    published_at = (
        None if published_at_text is None else _instant("published_at", published_at_text)
    )
    received_at = _instant("received_at", payload["received_at"])
    start = _offset("evidence_start", payload["evidence_start"])
    end = _offset("evidence_end", payload["evidence_end"])
    length = len(source_text)
    if not 0 <= start < end <= length:
        raise ClaimValidationError(
            f"evidence range [{start}, {end}) must be non-empty and inside the source of "
            f"{length} code points"
        )
    return LLMExtractedRawData(
        source_revision_id=payload["source_revision_id"],
        extraction_run_id=payload["extraction_run_id"],
        raw_value_text=payload["raw_value_text"],
        evidence_start=start,
        evidence_end=end,
        published_at=published_at,
        received_at=received_at,
    )


def _offset(name: str, value: object) -> int:
    """jsonschema's `integer` accepts an integral float; the offset must be a real int."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ClaimValidationError(f"{name} must be an int code-point offset")
    return value


def _instant(name: str, text: object) -> datetime:
    if not isinstance(text, str):
        raise ClaimValidationError(f"{name} must be instant text")
    try:
        return parse_instant_text(text)
    except TimePolicyError as error:
        raise ClaimValidationError(f"{name}: {error}") from error
