"""Static negative cases: mypy must reject crossing the raw/computed boundary."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from jsonschema import Draft202012Validator

from swing.calculation.contracts import make_bar_revision
from swing.calculation.features import n_session_return
from swing.calculation.funnel import DailyInputs, RunIdentity, evaluate_daily
from swing.calculation.numeric import MarketDecimalText, to_policy_decimal
from swing.calculation.reclaim import evaluate_reclaim
from swing.calculation.setup import SetupDefinition
from swing.calculation.types import (
    BarKey,
    ComputedNumericResult,
    LLMExtractedRawData,
    QualityStatus,
)
from swing.ingestion.text import validate_claim_payload
from swing.reporting.model import ComputedText, computed_text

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

    def _check_claim_boundary(validator: Draft202012Validator, payload: object) -> None:
        # A validated claim is still the raw type; passing the schema authorizes no number.
        _accepted: ComputedNumericResult = validate_claim_payload(  # type: ignore[assignment]
            payload, validator=validator, source_text=""
        )

    def _check_engine_boundary(
        raw: LLMExtractedRawData,
        inputs: DailyInputs,
        setup: SetupDefinition,
        instant: datetime,
        run: RunIdentity,
    ) -> None:
        # The engine reads bar revisions and a typed setup; a claim is neither a bar, a
        # threshold nor a close, and its text never becomes a feature input.
        evaluate_daily(
            inputs,
            raw,  # type: ignore[arg-type]
            as_of=instant,
            run=run,
        )
        n_session_return(raw.raw_value_text, Decimal(1))  # type: ignore[arg-type]

    def _check_reclaim_boundary(
        raw: LLMExtractedRawData, instant: datetime, run: RunIdentity
    ) -> None:
        # Stage 6 reads the daily snapshot and minute revisions; a claim is neither.
        evaluate_reclaim(raw, as_of=instant, run=run)  # type: ignore[arg-type]

    def _check_report_boundary(raw: LLMExtractedRawData) -> None:
        # A report's computed cell is minted from a computed value only (issue #5): a claim's
        # text is not computed text, and a claim is not a value the renderer can mint from.
        _cell: ComputedText = raw.raw_value_text  # type: ignore[assignment]
        computed_text(raw)  # type: ignore[arg-type]
