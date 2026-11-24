"""Daily feature arithmetic of designs 03, 07 and 08 under decimal-v1; every function is pure.

Inputs are already-selected bars or Decimals for exactly the window the caller means; a
window with a gap never reaches these functions (see `series.py`). Results stay unquantized
(28 significant digits); the funnel quantizes at the contract boundary. Missing or
undefined values are `None`, never zero, and no library default replaces a definition. Each
function that does arithmetic enters the policy context once per window, not per element, except
where it quantizes each value to compare it (`largest_return`, `largest_rise`, `rising_average`,
`gain_ranks`).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from itertools import accumulate, pairwise
from types import MappingProxyType
from typing import Final, final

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
recursion (design 07 "Notation"). Another factor is a new definition, so the factor is a code
constant, never a setup key."""


def exponential_moving_average(closes: Sequence[Decimal], length: int) -> Decimal | None:
    """`EMAn` of design 07 over exactly `5n` closes, oldest first: the SMA of the first `n` seeds
    it and each later close applies `E = (2·C + (n−1)·E) / (n+1)` under one context, unquantized.
    Fewer closes give None (a short window); more are the caller's error, as a mismatched window
    is for `accumulation_ratio`."""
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
    """Close times volume of one bar; the caller passes a raw-basis bar."""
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
    contract values (decimal-v1) and a tie goes to the later session; the return itself stays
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


def largest_rise(bars: Sequence[BarRevision]) -> tuple[int, int, Decimal] | None:
    """The largest rise `H_j / L_i - 1` over the bars, oldest first, from a low `i` to a strictly
    later high `j`, with both indexes in `bars`; the caller passes split-adjusted bars. Rises are
    compared at their eight-decimal contract values (decimal-v1) and a tie goes to the later high,
    then the later low; the rise itself stays unquantized. Fewer than two bars have no rise, and a
    zero low that a rise divides by leaves the window unknown; the last bar's low divides none."""
    if len(bars) < 2 or any(bar.low == 0 for bar in bars[:-1]):
        return None
    # Each high's largest rise is from the lowest earlier low, and rounding and quantizing keep
    # that order, so one pass finds the best high and a second the later low of a tie.
    floors = accumulate((bar.low for bar in bars[:-1]), min)
    with numeric_localcontext():
        tops = [
            quantize_contract_value(bar.high / floor - 1)
            for bar, floor in zip(bars[1:], floors, strict=True)
        ]
    high = max(range(len(tops)), key=lambda index: (tops[index], index)) + 1
    with numeric_localcontext():
        rises = [bars[high].high / bar.low - 1 for bar in bars[:high]]
    low = max(
        index for index, rise in enumerate(rises) if quantize_contract_value(rise) == tops[high - 1]
    )
    return low, high, rises[low]


def rising_average(closes: Sequence[Decimal], length: int, lag: int) -> bool | None:
    """Whether `SMA_n` at the last close is strictly above `SMA_n` `k` sessions earlier, from
    exactly `n + k` closes, oldest first, compared at their eight-decimal contract values
    (decimal-v1). Fewer closes give None (a short window); more are the caller's error, as they
    are for `exponential_moving_average`."""
    if length < 1 or lag < 1:
        raise ValueError("a rising average needs a positive window and lag")
    needed = length + lag
    if len(closes) < needed:
        return None
    if len(closes) > needed:
        raise ValueError(
            f"rising_average needs {needed} closes for a window of {length} and a lag of {lag} "
            f"(got {len(closes)})"
        )
    with numeric_localcontext():
        now = sum(closes[lag:], Decimal(0)) / length
        earlier = sum(closes[:length], Decimal(0)) / length
    return quantize_contract_value(now) > quantize_contract_value(earlier)


def higher_lows(bars: Sequence[BarRevision], window: int, parts: int) -> bool | None:
    """Whether `window` bars, oldest first, cut into `parts` consecutive parts of equal length,
    have each part's lowest low strictly above the part's before it; the caller passes
    split-adjusted bars, whose lows are already eight-decimal values. Fewer bars give None (a
    short window); more, a window below 1, fewer than two parts or a window the parts do not
    divide are the caller's error."""
    if window < 1 or parts < 2 or window % parts:
        raise ValueError(
            "higher_lows needs a positive window cut into at least two equal parts "
            f"(got a window of {window} and {parts} parts)"
        )
    if len(bars) < window:
        return None
    if len(bars) > window:
        raise ValueError(f"higher_lows needs {window} bars (got {len(bars)})")
    size = window // parts
    lows = [min(bar.low for bar in bars[start : start + size]) for start in range(0, window, size)]
    return all(later > earlier for earlier, later in pairwise(lows))


@final
@dataclass(frozen=True, slots=True)
class GainRanks:
    """`ranks` holds each member whose return is known, 1 the highest; `unknown` counts the
    members without one."""

    ranks: Mapping[str, int]
    unknown: int

    @property
    def known(self) -> int:
        return len(self.ranks)


def gain_ranks(returns: Mapping[str, Decimal | None]) -> GainRanks:
    """Rank the members by return, highest first, then instrument id, on the eight-decimal
    contract values (decimal-v1); a member whose return is unknown (None) is counted, never
    ranked."""
    known = {
        instrument_id: quantize_contract_value(value)
        for instrument_id, value in returns.items()
        if value is not None
    }
    with numeric_localcontext():
        order = sorted(known, key=lambda instrument_id: (-known[instrument_id], instrument_id))
    return GainRanks(
        ranks=MappingProxyType(
            {instrument_id: rank for rank, instrument_id in enumerate(order, start=1)}
        ),
        unknown=len(returns) - len(known),
    )


def _true_range(bar: BarRevision, previous_close: Decimal) -> Decimal:
    return max(
        bar.high - bar.low,
        abs(bar.high - previous_close),
        abs(bar.low - previous_close),
    )
