"""Daily feature arithmetic of design 03 under decimal-v1; every function is pure.

Inputs are already-selected bars or Decimals for exactly the window the caller means; a
window with a gap never reaches these functions (see `series.py`). Results stay unquantized
(28 significant digits); the funnel quantizes at the contract boundary. Missing or
undefined values are `None`, never zero, and no library default replaces a definition:
ATR is the simple mean of true ranges, the median of an even count is the mean of the two
middle values, flat sessions leave the accumulation proxy, the EMA is design 07's seeded
recursion over `5n` closes (#34), ADR% is the mean of `H/L - 1`, and the largest one-session
return is chosen on its eight-decimal value with a tie to the later session (#37). Each function
enters the policy context once per window, not per element, except `largest_return`: it quantizes
each return to compare it, as decimal-v1 compares contract values, which enters the context once
more per return, and it still returns its own value unquantized.
"""

from collections.abc import Sequence
from decimal import Decimal
from typing import Final

from swing.calculation.numeric import numeric_localcontext, quantize_contract_value
from swing.calculation.types import BarRevision


def true_range(bar: BarRevision, previous_close: Decimal) -> Decimal:
    """`max(H - L, |H - previous C|, |L - previous C|)`."""
    with numeric_localcontext():
        return _true_range(bar, previous_close)


def average_true_range(bars: Sequence[BarRevision]) -> Decimal | None:
    """Simple mean of the true ranges of `bars[1:]`; the first bar only supplies a close.

    Fewer than two bars give no true range and therefore `None` (ATR warm-up, design 03).
    """
    if len(bars) < 2:
        return None
    with numeric_localcontext():
        ranges = [
            _true_range(bar, previous.close) for previous, bar in zip(bars, bars[1:], strict=False)
        ]
        return sum(ranges, Decimal(0)) / len(ranges)


def n_session_return(start_close: Decimal, end_close: Decimal) -> Decimal | None:
    """`end / start - 1`; a zero start close has no return."""
    if start_close == 0:
        return None
    with numeric_localcontext():
        return end_close / start_close - 1


def simple_moving_average(values: Sequence[Decimal]) -> Decimal | None:
    if not values:
        return None
    with numeric_localcontext():
        return sum(values, Decimal(0)) / len(values)


EMA_WINDOW_FACTOR: Final = 5
"""`EMAn` reads `5n` closes: the first `n` seed it with their SMA, the other `4n` step the
recursion (design 07 "Notation"; ADR 2026-10-07 "EMA"). Another factor is a new definition, so
the factor is a code constant, never a setup key."""


def exponential_moving_average(closes: Sequence[Decimal], length: int) -> Decimal | None:
    """`EMAn` of design 07 over exactly `5n` closes, oldest first: the SMA of the first `n` seeds
    it and each later close applies `E = (2·C + (n−1)·E) / (n+1)` under one context, unquantized.
    Fewer closes give None (a short window); more are the caller's error, as a mismatched window
    is for `accumulation_ratio`. No library default replaces this definition."""
    if length < 1:
        raise ValueError("an exponential moving average needs a positive window")
    needed = EMA_WINDOW_FACTOR * length
    if len(closes) < needed:
        return None
    if len(closes) > needed:
        raise ValueError(
            f"exponential_moving_average needs {needed} closes for a window of {length} "
            f"(got {len(closes)})"
        )
    with numeric_localcontext():
        value = sum(closes[:length], Decimal(0)) / length
        for close in closes[length:]:
            value = (2 * close + (length - 1) * value) / (length + 1)
        return value


def median(values: Sequence[Decimal]) -> Decimal | None:
    """Middle value of the sorted input; an even count averages the two middle values."""
    if not values:
        return None
    ordered = sorted(values)
    half = len(ordered) // 2
    with numeric_localcontext():
        if len(ordered) % 2 == 1:
            return ordered[half]
        return (ordered[half - 1] + ordered[half]) / 2


def dollar_volume(bar: BarRevision) -> Decimal:
    """Close times volume of one bar; the caller passes a raw-basis bar (design 02)."""
    with numeric_localcontext():
        return bar.close * bar.volume


def dollar_volumes(bars: Sequence[BarRevision]) -> list[Decimal]:
    """Close times volume of every bar, under one context."""
    with numeric_localcontext():
        return [bar.close * bar.volume for bar in bars]


def base_width(bars: Sequence[BarRevision], close: Decimal) -> Decimal | None:
    """`(max H - min L) / close` over the window; an empty window or a zero close is unknown."""
    if not bars or close == 0:
        return None
    with numeric_localcontext():
        highest = max(bar.high for bar in bars)
        lowest = min(bar.low for bar in bars)
        return (highest - lowest) / close


def ratio(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    """A plain quotient; a zero denominator is unknown, never zero or infinity."""
    if denominator == 0:
        return None
    with numeric_localcontext():
        return numerator / denominator


def accumulation_ratio(
    closes: Sequence[Decimal], dollar_volumes: Sequence[Decimal]
) -> tuple[Decimal, Decimal, Decimal] | None:
    """Up-day and down-day dollar volume and `U / (U + D)` over the window.

    `closes` holds the window's closes preceded by the previous session's close (direction
    comes from the split-consistent basis); `dollar_volumes` holds the window's raw dollar
    volumes in the same order. Flat sessions count for neither side; when nothing moved,
    the proxy is unknown.
    """
    if len(closes) != len(dollar_volumes) + 1:
        raise ValueError(
            "accumulation_ratio needs one more close than dollar volumes "
            f"(got {len(closes)} closes and {len(dollar_volumes)} dollar volumes)"
        )
    with numeric_localcontext():
        up = Decimal(0)
        down = Decimal(0)
        for previous, current, value in zip(closes, closes[1:], dollar_volumes, strict=False):
            if current > previous:
                up += value
            elif current < previous:
                down += value
        total = up + down
        if total == 0:
            return None
        return up, down, up / total


def average_daily_range(bars: Sequence[BarRevision]) -> Decimal | None:
    """`ADR%`: the mean of `H / L - 1` over the bars, a fraction (design 07 "Notation"); an empty
    window has no mean and a zero low no ratio, so either is unknown."""
    if not bars or any(bar.low == 0 for bar in bars):
        return None
    with numeric_localcontext():
        return sum((bar.high / bar.low - 1 for bar in bars), Decimal(0)) / len(bars)


def largest_return(closes: Sequence[Decimal]) -> tuple[int, Decimal] | None:
    """The largest one-session return `C_t / C_(t-1) - 1` over the closes, oldest first, with the
    index in `closes` of the session it fell on. Returns are compared at their eight-decimal
    contract values (decimal-v1) and a tie goes to the later session (#37); the return itself stays
    unquantized. Fewer than two closes have no return, and a zero previous close leaves the window
    unknown."""
    if len(closes) < 2 or any(close == 0 for close in closes[:-1]):
        return None
    with numeric_localcontext():
        returns = [
            current / previous - 1 for previous, current in zip(closes, closes[1:], strict=False)
        ]
    best = max(range(len(returns)), key=lambda i: (quantize_contract_value(returns[i]), i))
    return best + 1, returns[best]


def _true_range(bar: BarRevision, previous_close: Decimal) -> Decimal:
    return max(
        bar.high - bar.low,
        abs(bar.high - previous_close),
        abs(bar.low - previous_close),
    )
