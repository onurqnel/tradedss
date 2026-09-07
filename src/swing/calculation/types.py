"""Nominal data contracts only; no parsing, conversion, or numeric computation."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import final


@final
@dataclass(frozen=True, slots=True)
class LLMExtractedRawData:
    """Untrusted claim tied to source evidence; a number in text is still text."""

    source_revision_id: str
    extraction_run_id: str
    raw_value_text: str
    evidence_start: int
    evidence_end: int
    published_at: datetime | None
    received_at: datetime


@final
@dataclass(frozen=True, slots=True)
class ComputedNumericResult:
    """Code-produced value tied to a run; never constructed by parsing an LLM claim."""

    feature_name: str
    value: Decimal
    unit: str
    instrument_id: str
    calculation_run_id: str
    dataset_manifest_id: str
    setup_version: str
    as_of: datetime
