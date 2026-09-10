"""Static negative cases: mypy must reject crossing the raw/computed boundary."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from swing.calculation.contracts import make_bar_revision
from swing.calculation.numeric import MarketDecimalText, to_policy_decimal
from swing.calculation.types import (
    BarKey,
    ComputedNumericResult,
    LLMExtractedRawData,
    QualityStatus,
)

if TYPE_CHECKING:

    def _check_boundary(raw: LLMExtractedRawData, computed: ComputedNumericResult) -> None:
        # warn_unused_ignores makes this check fail if these types become interchangeable.
        _result_from_claim: ComputedNumericResult = raw  # type: ignore[assignment]
        _claim_from_result: LLMExtractedRawData = computed  # type: ignore[assignment]
        _number_from_text: Decimal = raw.raw_value_text  # type: ignore[assignment]
        # The numeric policy boundary reads validated market text, not an LLM claim.
        _number_from_claim: Decimal = to_policy_decimal(raw.raw_value_text)  # type: ignore[arg-type]

    def _check_bar_boundary(
        raw: LLMExtractedRawData, key: BarKey, instant: datetime, market: MarketDecimalText
    ) -> None:
        # A bar revision reads validated market text only; a claim's text cannot be an OHLCV input.
        make_bar_revision(
            key,
            interval_end=instant,
            open_text=raw.raw_value_text,  # type: ignore[arg-type]
            high_text=market,
            low_text=market,
            close_text=market,
            volume_text=market,
            is_closed=True,
            quality_status=QualityStatus.OK,
            provider_available_at=None,
            received_at=instant,
            ready_at=instant,
            raw_object_hash="0" * 64,
        )
