"""Independent decimal-v1 references.

Every expected value below is written by hand from the decimal-v1 decision and the
ROUND_HALF_EVEN rule, never produced by running the module under test. An exact tie
goes to the even last digit; anything that is not a tie goes to the nearer value.
"""

from decimal import (
    ROUND_HALF_EVEN,
    ROUND_UP,
    Context,
    Decimal,
    DivisionByZero,
    FloatOperation,
    Inexact,
    InvalidOperation,
    Overflow,
    Rounded,
    Underflow,
    getcontext,
    localcontext,
)

import pytest

from swing.calculation.numeric import (
    CONTRACT_QUANTUM,
    NUMERIC_POLICY_VERSION,
    MarketDecimalText,
    NumericPolicyError,
    canonical_numeric_text,
    numeric_context,
    numeric_localcontext,
    quantize_contract_value,
    to_policy_decimal,
)


def test_policy_version_and_quantum_are_pinned() -> None:
    assert NUMERIC_POLICY_VERSION == "decimal-v1"
    assert CONTRACT_QUANTUM == Decimal("0.00000001")
    assert str(CONTRACT_QUANTUM) == "1E-8"


@pytest.mark.parametrize("text", ["1.5", "1.50", "1.500000000000", "1.5000000000000000000"])
def test_equivalent_values_of_different_scale_share_canonical_text(text: str) -> None:
    """Scale carries no information at the contract boundary; 1.5 and 1.50 are one value."""
    assert canonical_numeric_text(Decimal(text)) == "1.50000000"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Exact ties at the eighth decimal: the last kept digit must end up even.
        ("0.000000005", "0.00000000"),
        ("0.000000015", "0.00000002"),
        ("0.000000025", "0.00000002"),
        ("0.000000035", "0.00000004"),
        ("-0.000000015", "-0.00000002"),
        ("-0.000000025", "-0.00000002"),
    ],
)
def test_exact_ties_round_half_to_even(text: str, expected: str) -> None:
    assert canonical_numeric_text(Decimal(text)) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Not ties: parity is irrelevant, the nearer value wins.
        ("0.000000004999", "0.00000000"),
        ("0.0000000050000001", "0.00000001"),
        ("0.000000014999999", "0.00000001"),
        ("0.000000015000001", "0.00000002"),
        ("0.00000001", "0.00000001"),
        ("-0.0000000050000001", "-0.00000001"),
    ],
)
def test_quantum_boundary_without_a_tie(text: str, expected: str) -> None:
    assert canonical_numeric_text(Decimal(text)) == expected


@pytest.mark.parametrize("text", ["-0", "-0.0", "-0.00000000", "-0.000000001", "-0.000000004"])
def test_signed_zero_normalizes(text: str) -> None:
    """Only numeric zero loses its sign, at the value and in the canonical text."""
    assert canonical_numeric_text(Decimal(text)) == "0.00000000"
    assert quantize_contract_value(Decimal(text)).is_signed() is False


def test_a_negative_value_keeps_its_sign() -> None:
    assert canonical_numeric_text(Decimal("-1.5")) == "-1.50000000"
    assert quantize_contract_value(Decimal("-1.5")).is_signed() is True


@pytest.mark.parametrize("text", ["NaN", "-NaN", "sNaN", "Infinity", "-Infinity", "-inf"])
def test_non_finite_values_are_rejected(text: str) -> None:
    """quantize propagates a quiet NaN without signalling, so the rejection is explicit."""
    value = Decimal(text)
    with pytest.raises(NumericPolicyError):
        quantize_contract_value(value)
    with pytest.raises(NumericPolicyError):
        canonical_numeric_text(value)
    with pytest.raises(NumericPolicyError):
        to_policy_decimal(MarketDecimalText(text))


def test_a_value_too_large_for_the_quantum_is_a_policy_error() -> None:
    """1E+25 needs 34 digits at eight decimals, above the 28-digit precision."""
    with pytest.raises(NumericPolicyError):
        quantize_contract_value(Decimal("1E+25"))


def test_float_input_is_rejected_at_the_conversion_boundary() -> None:
    with pytest.raises(NumericPolicyError):
        to_policy_decimal(1.5)  # type: ignore[arg-type]


def test_bool_is_not_read_as_an_int_quantity() -> None:
    with pytest.raises(NumericPolicyError):
        to_policy_decimal(True)


def test_malformed_decimal_text_is_a_policy_error() -> None:
    with pytest.raises(NumericPolicyError):
        to_policy_decimal(MarketDecimalText("12,34"))


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1.5", "1.50000000"), ("0", "0.00000000"), ("-2.25", "-2.25000000")],
)
def test_validated_decimal_text_reaches_the_canonical_form(text: str, expected: str) -> None:
    assert canonical_numeric_text(to_policy_decimal(MarketDecimalText(text))) == expected


def test_int_input_is_read_exactly() -> None:
    assert canonical_numeric_text(to_policy_decimal(-7)) == "-7.00000000"


def test_context_matches_the_recorded_policy() -> None:
    context = numeric_context()
    assert context.prec == 28
    assert context.rounding == ROUND_HALF_EVEN
    assert context.Emin == -999999
    assert context.Emax == 999999
    assert context.capitals == 1
    assert context.clamp == 0
    trapped = {signal for signal, enabled in context.traps.items() if enabled}
    assert trapped == {InvalidOperation, DivisionByZero, Overflow, Underflow, FloatOperation}
    assert context.traps[Inexact] is False
    assert context.traps[Rounded] is False
    assert not any(context.flags.values())


def test_each_call_builds_a_separate_context_with_clean_flags() -> None:
    first = numeric_context()
    second = numeric_context()
    assert first is not second
    with numeric_localcontext() as context:
        context.flags[Inexact] = True
    assert not any(numeric_context().flags.values())


def test_intermediate_arithmetic_keeps_twenty_eight_significant_digits() -> None:
    """One third at 28 digits, written out; intermediate steps are never quantized."""
    with numeric_localcontext():
        third = Decimal(1) / Decimal(3)
    assert third == Decimal("0.3333333333333333333333333333")
    assert canonical_numeric_text(third) == "0.33333333"


def test_the_caller_context_is_neither_trusted_nor_mutated() -> None:
    """A hostile caller context would round up at three digits; decimal-v1 ignores it."""
    hostile = Context(prec=3, rounding=ROUND_UP, Emin=-10, Emax=10, flags=[], traps=[])
    with localcontext(hostile):
        assert canonical_numeric_text(Decimal("0.000000005")) == "0.00000000"
        assert canonical_numeric_text(Decimal("1.005")) == "1.00500000"
        assert getcontext().prec == 3
        assert getcontext().rounding == ROUND_UP
