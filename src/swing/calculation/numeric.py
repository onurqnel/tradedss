"""The single decimal-v1 implementation: policy context, contract quantum, canonical text."""

from collections.abc import Iterator
from contextlib import contextmanager
from decimal import (
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DecimalException,
    DivisionByZero,
    FloatOperation,
    InvalidOperation,
    Overflow,
    Underflow,
    localcontext,
)
from typing import Final, NewType

NUMERIC_POLICY_VERSION: Final = "decimal-v1"

CONTRACT_QUANTUM: Final = Decimal("0.00000001")

MarketDecimalText = NewType("MarketDecimalText", str)
"""Decimal text from validated market data, never an LLM claim such as `raw_value_text`."""

_PRECISION: Final = 28
_EXPONENT_MIN: Final = -999999
_EXPONENT_MAX: Final = 999999


class NumericPolicyError(ValueError):
    """A value or operation falls outside decimal-v1.

    Trapped decimal signals are translated into this single type, because
    `decimal.DecimalException` derives from `ArithmeticError` and would otherwise
    reach callers as an unrelated exception hierarchy.
    """


def numeric_context() -> Context:
    """Build a fresh decimal-v1 context, leaving the global and default contexts alone."""
    return Context(
        prec=_PRECISION,
        rounding=ROUND_HALF_EVEN,
        Emin=_EXPONENT_MIN,
        Emax=_EXPONENT_MAX,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow, Underflow, FloatOperation],
    )


@contextmanager
def numeric_localcontext() -> Iterator[Context]:
    """Run a pure calculation under decimal-v1 rather than trusting the caller's context."""
    with localcontext(numeric_context()) as context:
        yield context


def to_policy_decimal(value: MarketDecimalText | int | Decimal) -> Decimal:
    """Read validated decimal text or an int as a Decimal; float never crosses this boundary."""
    if isinstance(value, bool) or not isinstance(value, str | int | Decimal):
        raise NumericPolicyError(
            f"decimal-v1 reads decimal text, int, or Decimal, not {type(value).__name__}"
        )
    with numeric_localcontext():
        try:
            converted = Decimal(value)
        except DecimalException as error:
            raise NumericPolicyError(f"decimal-v1 rejects the input {value!r}: {error}") from error
    return _reject_non_finite(converted)


def quantize_contract_value(value: Decimal) -> Decimal:
    """Fix a contract-boundary value at eight decimals; intermediate steps stay unquantized."""
    _reject_non_finite(value)
    with numeric_localcontext() as context:
        try:
            quantized = value.quantize(CONTRACT_QUANTUM, rounding=ROUND_HALF_EVEN, context=context)
        except DecimalException as error:
            raise NumericPolicyError(
                f"decimal-v1 cannot quantize {value!s} to {CONTRACT_QUANTUM!s}: {error}"
            ) from error
    return _normalize_zero_sign(quantized)


def canonical_numeric_text(value: Decimal) -> str:
    """Render the hash and JSON form: eight decimals, fixed point, never exponent notation."""
    quantized = quantize_contract_value(value)
    with numeric_localcontext():
        return format(quantized, "f")


def _reject_non_finite(value: Decimal) -> Decimal:
    """Reject NaN and infinity explicitly; quantize propagates a quiet NaN without signalling."""
    if not value.is_finite():
        raise NumericPolicyError(f"decimal-v1 rejects the non-finite value {value!s}")
    return value


def _normalize_zero_sign(value: Decimal) -> Decimal:
    """Drop the sign of numeric zero only; every other value keeps its own sign."""
    return value.copy_abs() if value.is_zero() else value
