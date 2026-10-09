"""Hand-computed OHLCV examples for the daily feature functions of issue #3.

Six split-adjusted bars, written by hand; every expected value is worked out on paper from
the design definitions (docs/design/03-funnel-and-reclaim.md) and quantized by hand under
decimal-v1 (worklog 2026-09-11). The engine under test never produced a value here.

    i   open   high   low    close  volume   true range (from i=1)
    0   10.0   10.5    9.5   10.0    1000    -
    1   10.0   11.0    9.8   10.8    1200    max(1.2, 1.0, 0.2) = 1.2
    2   10.8   11.2   10.4   10.6     900    max(0.8, 0.4, 0.4) = 0.8
    3   10.6   10.9   10.1   10.6    1100    max(0.8, 0.3, 0.5) = 0.8   (flat close)
    4   10.6   12.0   10.5   11.9    2000    max(1.5, 1.4, 0.1) = 1.5
    5   11.9   12.3   11.6   12.0     800    max(0.7, 0.4, 0.3) = 0.7
"""

from datetime import UTC, datetime, timedelta
from decimal import ROUND_UP, Context, Decimal, localcontext

import pytest

from swing.calculation.contracts import make_bar_key, make_bar_revision
from swing.calculation.features import (
    EMA_WINDOW_FACTOR,
    accumulation_ratio,
    average_true_range,
    base_width,
    dollar_volume,
    exponential_moving_average,
    median,
    n_session_return,
    ratio,
    simple_moving_average,
    true_range,
)
from swing.calculation.numeric import MarketDecimalText, canonical_numeric_text
from swing.calculation.types import BarRevision, PriceBasis, QualityStatus, Timeframe

ROWS = [
    ("10.0", "10.5", "9.5", "10.0", "1000"),
    ("10.0", "11.0", "9.8", "10.8", "1200"),
    ("10.8", "11.2", "10.4", "10.6", "900"),
    ("10.6", "10.9", "10.1", "10.6", "1100"),
    ("10.6", "12.0", "10.5", "11.9", "2000"),
    ("11.9", "12.3", "11.6", "12.0", "800"),
]


def _bar(index: int, row: tuple[str, str, str, str, str]) -> BarRevision:
    start = datetime(2026, 1, 5, 14, 30, tzinfo=UTC) + timedelta(days=index)
    key = make_bar_key(
        instrument_id="HAND",
        feed="hand",
        timeframe=Timeframe.DAY,
        interval_start=start,
        price_basis=PriceBasis.SPLIT_ADJUSTED,
    )
    open_text, high_text, low_text, close_text, volume_text = (MarketDecimalText(v) for v in row)
    return make_bar_revision(
        key,
        interval_end=start + timedelta(hours=6, minutes=30),
        open_text=open_text,
        high_text=high_text,
        low_text=low_text,
        close_text=close_text,
        volume_text=volume_text,
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=start + timedelta(hours=7),
        ready_at=start + timedelta(hours=7),
        raw_object_hash="0" * 64,
    )


BARS = [_bar(i, row) for i, row in enumerate(ROWS)]
CLOSES = [bar.close for bar in BARS]


def test_true_ranges_use_the_previous_close() -> None:
    expected = ["1.2", "0.8", "0.8", "1.5", "0.7"]
    got = [true_range(bar, previous.close) for previous, bar in zip(BARS, BARS[1:], strict=False)]
    assert got == [Decimal(v) for v in expected]


def test_average_true_range_is_the_simple_mean_over_the_window() -> None:
    # ATR5 over the six bars = (1.2 + 0.8 + 0.8 + 1.5 + 0.7) / 5 = 1.0; ATR2 = (1.5 + 0.7) / 2
    assert average_true_range(BARS) == Decimal("1.0")
    assert average_true_range(BARS[-3:]) == Decimal("1.1")


def test_average_true_range_needs_a_previous_close() -> None:
    # One bar has no true range: UNKNOWN, never zero.
    assert average_true_range(BARS[:1]) is None
    assert average_true_range([]) is None


def test_two_bars_give_one_true_range_and_so_an_average() -> None:
    # Edge `len(bars) < 2`. Words: the `average_true_range` docstring "Fewer than two bars give
    # no true range" and design 03 "the first bar of a series has no previous close and
    # therefore no true range". Two bars are not fewer than two: the second has a previous
    # close, so there is one true range and ATR1 is its mean over one value.
    # bars 0-1: max(11.0 - 9.8, |11.0 - 10.0|, |9.8 - 10.0|) = max(1.2, 1.0, 0.2) = 1.2; 1.2 / 1
    assert average_true_range(BARS[:2]) == Decimal("1.2")
    # bars 4-5: max(12.3 - 11.6, |12.3 - 11.9|, |11.6 - 11.9|) = max(0.7, 0.4, 0.3) = 0.7; 0.7 / 1
    assert average_true_range(BARS[-2:]) == Decimal("0.7")


def test_n_session_return_is_end_over_start_minus_one() -> None:
    assert n_session_return(CLOSES[0], CLOSES[5]) == Decimal("0.2")
    assert canonical_numeric_text(n_session_return_or_fail(CLOSES[4], CLOSES[5])) == "0.00840336"
    assert n_session_return(Decimal(0), CLOSES[5]) is None


def n_session_return_or_fail(start: Decimal, end: Decimal) -> Decimal:
    value = n_session_return(start, end)
    assert value is not None
    return value


def test_simple_moving_average() -> None:
    # SMA3 of the last three closes = (10.6 + 11.9 + 12.0) / 3 = 11.5
    assert simple_moving_average(CLOSES[-3:]) == Decimal("11.5")
    assert simple_moving_average([]) is None


def test_exponential_moving_average_seed_recursion_and_lag() -> None:
    """E1 to E3 of issue #34 (design 07 "Notation"; ADR 2026-10-07 "EMA"): `EMAn` reads exactly
    `5n` closes, oldest first, seeded with the SMA of the first n; each later close applies
    `E = (2C + (n - 1)E) / (n + 1)`, unquantized, and the result is quantized once."""
    # E1: EMA3 over 10, 11, 12, then twelve closes of 12. Seed (10 + 11 + 12) / 3 = 11; each step
    # halves the distance to 12, E_k = 12 - 2^-k, so E_12 = 12 - 1/4096 = 11.999755859375.
    twelve = [Decimal(10), Decimal(11), Decimal(12)] + [Decimal(12)] * 12
    assert exponential_moving_average(twelve, 3) == Decimal("11.999755859375")
    assert canonical_numeric_text(ema_or_fail(twelve, 3)) == "11.99975586"
    # E2: EMA3 over five closes of 100.00, then ten of 100.01. The seed 100.00 holds through the
    # two flat steps, then E_k = 100.01 - 0.01 / 2^k: E_10 = 100.01 - 0.01 / 1024 =
    # 100.009990234375, quantized once to 100.00999023 (half-even on ...4375). Quantizing after
    # every step would end at 100.00999024 (measured 2026-10-09); the contract quantizes once.
    flat_then_tick = [Decimal("100.00")] * 5 + [Decimal("100.01")] * 10
    assert exponential_moving_average(flat_then_tick, 3) == Decimal("100.009990234375")
    assert canonical_numeric_text(ema_or_fail(flat_then_tick, 3)) == "100.00999023"
    # E3: EMA50 over 100 + i, i = 0..249. The seed is the SMA of 100..149 = 124.5 = 149 - 24.5,
    # and a linear series keeps the lag (n - 1) / 2 = 24.5 at every step: 349 - 24.5 = 324.5.
    line = [Decimal(100 + i) for i in range(250)]
    assert exponential_moving_average(line, 50) == Decimal("324.5")
    assert canonical_numeric_text(ema_or_fail(line, 50)) == "324.50000000"
    # T1's series: 249 closes of 100.00 then 102.00 give (2 x 102 + 49 x 100) / 51 = 5104/51,
    # 100.0784313725490196078431373 at 28 digits, 100.07843137 once quantized; 98.00 gives
    # 5096/51 = 99.92156863 (the funnel compares the quantized values; measured 2026-10-09)
    flat = [Decimal("100.00")] * 249
    assert canonical_numeric_text(ema_or_fail([*flat, Decimal("102.00")], 50)) == "100.07843137"
    assert canonical_numeric_text(ema_or_fail([*flat, Decimal("98.00")], 50)) == "99.92156863"


def ema_or_fail(closes: list[Decimal], length: int) -> Decimal:
    value = exponential_moving_average(closes, length)
    assert value is not None
    return value


def test_exponential_moving_average_reads_exactly_five_windows_of_closes() -> None:
    """Edge `len(closes) != 5n`. Words: design 07 "fewer than `5n` sessions gives UNKNOWN", so
    a short list is None (the engine's `window` says so first); `features.py` "exactly the
    window the caller means", so more closes than `5n` are a caller error, as a mismatched
    window is for `accumulation_ratio`; a window of 0 is refused. The factor 5 is the
    engine's number (design 07), a code constant and never a setup key."""
    assert EMA_WINDOW_FACTOR == 5
    assert exponential_moving_average([Decimal(12)] * 14, 3) is None
    with pytest.raises(ValueError, match=r"15 closes .*got 16"):
        exponential_moving_average([Decimal(12)] * 16, 3)
    with pytest.raises(ValueError, match="positive"):
        exponential_moving_average([], 0)


def test_exponential_moving_average_ignores_the_caller_context() -> None:
    """ADR 2026-10-07 "EMA": the recursion runs "under one decimal-v1 context", not the caller's
    (the #34 review, 2026-10-09). A hostile context of three digits rounding up could not hold
    E3's seed sum 6225 nor the first step's 49 x 124.5 = 6100.5; the feature still returns E3's
    exact 324.5."""
    line = [Decimal(100 + i) for i in range(250)]
    with localcontext(Context(prec=3, rounding=ROUND_UP)):
        assert exponential_moving_average(line, 50) == Decimal("324.5")


def test_median_of_even_and_odd_counts() -> None:
    # Dollar volumes: 10000, 12960, 9540, 11660, 23800, 9600
    volumes = [dollar_volume(bar) for bar in BARS]
    assert volumes == [
        Decimal(v) for v in ("10000.0", "12960.0", "9540.0", "11660.0", "23800.0", "9600.0")
    ]
    # six values sorted: 9540 9600 10000 11660 12960 23800 -> (10000 + 11660) / 2
    assert median(volumes) == Decimal("10830")
    # last five sorted: 9540 9600 11660 12960 23800 -> 11660
    assert median(volumes[1:]) == Decimal("11660.0")
    assert median([]) is None


def test_base_width_uses_max_high_min_low_over_close() -> None:
    # (12.3 - 9.5) / 12.0 = 2.8 / 12.0
    width = base_width(BARS, CLOSES[5])
    assert width is not None
    assert canonical_numeric_text(width) == "0.23333333"
    assert base_width(BARS, Decimal(0)) is None
    assert base_width([], CLOSES[5]) is None


def test_ratio_with_zero_denominator_is_unknown() -> None:
    # mean V2 / mean V6 = 1400 / (7000 / 6) = 1.2
    fast = simple_moving_average([bar.volume for bar in BARS[-2:]])
    slow = simple_moving_average([bar.volume for bar in BARS])
    assert fast is not None and slow is not None
    value = ratio(fast, slow)
    assert value is not None
    assert canonical_numeric_text(value) == "1.20000000"
    assert ratio(Decimal(1), Decimal(0)) is None


def test_accumulation_ratio_excludes_flat_days() -> None:
    # Sessions 1..5 against the previous close: up 12960, down 9540, flat (excluded), up 23800,
    # up 9600 -> U = 46360, D = 9540, U / (U + D) = 46360 / 55900
    volumes = [dollar_volume(bar) for bar in BARS[1:]]
    result = accumulation_ratio(CLOSES, volumes)
    assert result is not None
    up, down, value = result
    assert (up, down) == (Decimal("46360.0"), Decimal("9540.0"))
    assert canonical_numeric_text(value) == "0.82933810"


def test_accumulation_ratio_with_only_flat_days_is_unknown() -> None:
    flat = [Decimal("10.0")] * 4
    assert accumulation_ratio(flat, [Decimal(100)] * 3) is None


def test_accumulation_ratio_rejects_misaligned_inputs() -> None:
    with pytest.raises(ValueError):
        accumulation_ratio(CLOSES, [Decimal(1)] * 2)
