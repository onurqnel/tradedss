"""Static negative cases: mypy must reject crossing the raw/computed boundary."""

from decimal import Decimal
from typing import TYPE_CHECKING

from swing.calculation.numeric import to_policy_decimal
from swing.calculation.types import ComputedNumericResult, LLMExtractedRawData

if TYPE_CHECKING:

    def _check_boundary(raw: LLMExtractedRawData, computed: ComputedNumericResult) -> None:
        # warn_unused_ignores makes this check fail if these types become interchangeable.
        _result_from_claim: ComputedNumericResult = raw  # type: ignore[assignment]
        _claim_from_result: LLMExtractedRawData = computed  # type: ignore[assignment]
        _number_from_text: Decimal = raw.raw_value_text  # type: ignore[assignment]
        # The numeric policy boundary reads validated market text, not an LLM claim.
        _number_from_claim: Decimal = to_policy_decimal(raw.raw_value_text)  # type: ignore[arg-type]
