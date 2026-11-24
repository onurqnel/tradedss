"""Hand-computed OHLCV examples for the daily feature functions.

Six split-adjusted bars, written by hand; every expected value is worked out on paper from
the design definitions (docs/design/03-funnel-and-reclaim.md) and quantized by hand under
decimal-v1 (worklog 2026-09-11). The breakout features' values are worked out in each test's
docstring from docs/design/08-momentum-breakout.md "Features". The engine under test never
produced a value here.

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
    GainRanks,
    accumulation_ratio,
    average_daily_range,
    average_true_range,
    base_width,
    dollar_volume,
    exponential_moving_average,
    gain_ranks,
    higher_lows,
    largest_return,
    largest_rise,
    median,
    n_session_return,
    ratio,
    rising_average,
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
    """Design 07 "Notation": `EMAn` reads exactly `5n` closes, oldest first, seeded with the SMA of
    the first n; each later close applies `E = (2C + (n - 1)E) / (n + 1)`, unquantized, and the
    result is quantized once."""
    # EMA3 over 10, 11, 12, then twelve closes of 12. Seed (10 + 11 + 12) / 3 = 11; each step
    # halves the distance to 12, E_k = 12 - 2^-k, so E_12 = 12 - 1/4096 = 11.999755859375.
    twelve = [Decimal(10), Decimal(11), Decimal(12)] + [Decimal(12)] * 12
    assert exponential_moving_average(twelve, 3) == Decimal("11.999755859375")
    assert canonical_numeric_text(ema_or_fail(twelve, 3)) == "11.99975586"
    # EMA3 over five closes of 100.00, then ten of 100.01. The seed 100.00 holds through the
    # two flat steps, then E_k = 100.01 - 0.01 / 2^k: E_10 = 100.01 - 0.01 / 1024 =
    # 100.009990234375, quantized once to 100.00999023 (half-even on ...4375). Quantizing after
    # every step would end at 100.00999024 (measured); the contract quantizes once.
    flat_then_tick = [Decimal("100.00")] * 5 + [Decimal("100.01")] * 10
    assert exponential_moving_average(flat_then_tick, 3) == Decimal("100.009990234375")
    assert canonical_numeric_text(ema_or_fail(flat_then_tick, 3)) == "100.00999023"
    # EMA50 over 100 + i, i = 0..249. The seed is the SMA of 100..149 = 124.5 = 149 - 24.5,
    # and a linear series keeps the lag (n - 1) / 2 = 24.5 at every step: 349 - 24.5 = 324.5.
    line = [Decimal(100 + i) for i in range(250)]
    assert exponential_moving_average(line, 50) == Decimal("324.5")
    assert canonical_numeric_text(ema_or_fail(line, 50)) == "324.50000000"
    # The series of test_daily_funnel.py's `test_the_ema_leg_is_strict_on_values_alone`: 249
    # closes of 100.00 then 102.00 give (2 x 102 + 49 x 100) / 51 = 5104/51,
    # 100.0784313725490196078431373 at 28 digits, 100.07843137 once quantized; 98.00 gives
    # 5096/51 = 99.92156863 (the funnel compares the quantized values; measured)
    flat = [Decimal("100.00")] * 249
    assert canonical_numeric_text(ema_or_fail([*flat, Decimal("102.00")], 50)) == "100.07843137"
    assert canonical_numeric_text(ema_or_fail([*flat, Decimal("98.00")], 50)) == "99.92156863"


def ema_or_fail(closes: list[Decimal], length: int) -> Decimal:
    value = exponential_moving_average(closes, length)
    assert value is not None
    return value


def test_exponential_moving_average_reads_exactly_five_windows_of_closes() -> None:
    """Design 07 "fewer than `5n` sessions gives UNKNOWN"; more closes than `5n` are a caller
    error and a window of 0 is refused. The factor 5 is a code constant, never a setup key."""
    assert EMA_WINDOW_FACTOR == 5
    assert exponential_moving_average([Decimal(12)] * 14, 3) is None
    with pytest.raises(ValueError, match=r"15 closes .*got 16"):
        exponential_moving_average([Decimal(12)] * 16, 3)
    with pytest.raises(ValueError, match="positive"):
        exponential_moving_average([], 0)


def test_exponential_moving_average_ignores_the_caller_context() -> None:
    """The recursion runs under one decimal-v1 context, not the caller's: three digits rounding up
    could not hold the EMA50 line's seed sum 6225 nor the first step's 49 x 124.5 = 6100.5, yet
    the feature still returns the exact 324.5."""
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


def test_average_daily_range_is_the_mean_of_high_over_low_minus_one() -> None:
    """Design 07 "Notation": `ADR%n` is the mean over n sessions of `H/L - 1`, a fraction,
    quantized once: twenty bars of H 98.50 and L 95.50 give 3/95.5 = 0.0314136125… -> 0.03141361;
    twenty of H 101 and L 99 give 2/99 -> 0.02020202; ten at H/L 1.04 and ten at 1.06 average to
    exactly 0.05. A zero low has no ratio and an empty window no mean: unknown, never zero."""
    wide = [_bar(i, ("97.00", "98.50", "95.50", "97.00", "1000")) for i in range(20)]
    narrow = [_bar(i, ("100", "101", "99", "100", "1000")) for i in range(20)]
    mixed = [_bar(i, ("100", "104", "100", "100", "1000")) for i in range(10)] + [
        _bar(10 + i, ("100", "106", "100", "100", "1000")) for i in range(10)
    ]
    for bars, expected in ((wide, "0.03141361"), (narrow, "0.02020202"), (mixed, "0.05000000")):
        value = average_daily_range(bars)
        assert value is not None
        assert canonical_numeric_text(value) == expected
    assert average_daily_range(mixed) == Decimal("0.05")
    assert average_daily_range([*narrow[:19], _bar(19, ("0.5", "1", "0", "0.5", "1000"))]) is None
    assert average_daily_range([]) is None


def test_average_daily_range_is_neither_a_ratio_of_sums_nor_a_median() -> None:
    """ADR% is the mean of the ratios (design 07 "Notation"), which the windows above cannot tell
    from two near misses. Ten bars at H 52, L 50 and ten at H 106, L 100 average (0.04 + 0.06)/2 =
    0.05, where the sums give 1580/1500 - 1 = 0.05333333; ten ratios of 0.04, five of 0.06 and five
    of 0.10 average 1.2/20 = 0.06, where the median of the twenty is (0.04 + 0.06)/2 = 0.05."""
    lows = [_bar(i, ("51", "52", "50", "51", "1000")) for i in range(10)] + [
        _bar(10 + i, ("103", "106", "100", "103", "1000")) for i in range(10)
    ]
    skewed = (
        [_bar(i, ("102", "104", "100", "102", "1000")) for i in range(10)]
        + [_bar(10 + i, ("103", "106", "100", "103", "1000")) for i in range(5)]
        + [_bar(15 + i, ("105", "110", "100", "105", "1000")) for i in range(5)]
    )
    assert average_daily_range(lows) == Decimal("0.05")
    assert average_daily_range(skewed) == Decimal("0.06")


def test_largest_return_takes_the_largest_one_session_return_and_the_later_of_a_tie() -> None:
    """Design 07: "the largest one-session return in 60 sessions, with its date"; a tie goes to the
    later session, and decimal-v1 compares the eight-decimal values. Sixty-one closes of 100.00
    with 112.00 at index 50: the largest `C_t / C_(t-1) - 1` is 0.12 at index 50, the session after
    it falls by 100/112 - 1 = -0.10714286 and counts for nothing, as does a fall larger than the
    rise, 90/112 - 1 = -0.19642857. Two exact 0.12 jumps give the later index; 0.120000004 before
    0.120000001 tie at 0.12000000, so the later one wins, where the raw values would pick the
    earlier (measured). One close has no return, and a zero previous close leaves the window
    unknown; a zero last close is a return of -1."""
    jump = [Decimal("100.00")] * 50 + [Decimal("112.00")] + [Decimal("100.00")] * 10
    assert largest_return(jump) == (50, Decimal("0.12"))
    assert largest_return([Decimal(100), Decimal(112), Decimal(90)]) == (1, Decimal("0.12"))
    twice = [Decimal(100), Decimal(112), Decimal(100), Decimal(112)]
    assert largest_return(twice) == (3, Decimal("0.12"))
    near = [Decimal(100), Decimal("112.0000004"), Decimal(100), Decimal("112.0000001")]
    assert largest_return(near) == (3, Decimal("0.120000001"))
    assert largest_return([Decimal(100)]) is None
    assert largest_return([Decimal(100), Decimal(0), Decimal(50)]) is None
    assert largest_return([Decimal(100), Decimal(0)]) == (1, Decimal(-1))


def _bars(*rows: tuple[str, str]) -> list[BarRevision]:
    """Bars given as (high, low), oldest first; open and close sit at the low."""
    return [_bar(i, (low, high, low, low, "1000")) for i, (high, low) in enumerate(rows)]


# the rises of both later highs from the first low tie at eight decimals
TIED_HIGHS = _bars(("10", "10"), ("11.23456784", "10.6"), ("11.23456776", "10.7"))


def test_largest_rise_pairs_each_high_with_an_earlier_low() -> None:
    """The largest `H_j / L_i - 1` whose low's session `i` comes strictly before the high's `j`,
    with both positions in the window, counted from 0. Bars (H, L): (20, 19), (12, 10), (13, 11),
    (15, 12); the best pair for each high: 12/19 - 1 = -0.36842105, 13/10 - 1 = 0.3, 15/10 - 1 =
    0.5, so 0.50000000 with the low at 1 and the high at 3. The high of 20 comes before the low of
    10, so 20/10 - 1 = 1 does not count. (21, 20), (18, 16): the one pair, 18/20 - 1 =
    -0.10000000. (2, 1), (3, 0): 3/1 - 1 = 2; the last bar's zero low divides nothing."""
    found = largest_rise(_bars(("20", "19"), ("12", "10"), ("13", "11"), ("15", "12")))
    assert found is not None
    assert found == (1, 3, Decimal("0.5"))
    assert canonical_numeric_text(found[2]) == "0.50000000"
    falling = largest_rise(_bars(("21", "20"), ("18", "16")))
    assert falling is not None
    assert falling == (0, 1, Decimal("-0.1"))
    assert canonical_numeric_text(falling[2]) == "-0.10000000"
    assert largest_rise(_bars(("2", "1"), ("3", "0"))) == (0, 1, Decimal(2))


def test_largest_rise_needs_two_bars_and_no_zero_low_to_divide_by() -> None:
    """One bar holds no pair; in (1, 0), (2, 1) the only rise, 2/0, would divide by the zero low.
    Either is unknown, never 0."""
    assert largest_rise(_bars(("10", "9"))) is None
    assert largest_rise([]) is None
    assert largest_rise(_bars(("1", "0"), ("2", "1"))) is None


def test_largest_rise_ties_go_to_the_later_high_then_the_later_low() -> None:
    """Rises compare at their eight-decimal values (decimal-v1); a tie goes to the later high, then
    the later low, and the rise stays unquantized. (11, 10), (12, 10), (12, 11): 12/10 - 1 = 0.2
    for the high at 1 with the low at 0 and for the high at 2 with the low at 0 or 1, so low 1,
    high 2. 11.23456784/10 - 1 = 0.123456784 and 11.23456776/10 - 1 = 0.123456776 are both
    0.12345678, so the later high wins where the raw values pick the earlier (11.23456776/10.6 - 1
    = 0.0598… stays below). 12/10 - 1 = 0.2 and 12/10.00000001 - 1 = 0.1999999988… are both
    0.20000000, so the later low wins (measured)."""
    assert largest_rise(_bars(("11", "10"), ("12", "10"), ("12", "11"))) == (1, 2, Decimal("0.2"))
    assert largest_rise(TIED_HIGHS) == (0, 2, Decimal("0.123456776"))
    later_low = largest_rise(_bars(("10", "10"), ("10.5", "10.00000001"), ("12", "11")))
    assert later_low is not None
    assert later_low[:2] == (1, 2)
    assert canonical_numeric_text(later_low[2]) == "0.20000000"
    assert later_low[2] < Decimal("0.2")


def test_largest_rise_prefers_the_later_high_to_the_later_low() -> None:
    """Bars (H, L): (10, 10), (10.5, 10.00000003), (12, 11.5), (11.99999996, 11.5). 12/10 - 1 = 0.2,
    12/10.00000003 - 1 = 0.1999999964… and 11.99999996/10 - 1 = 0.199999996 are all 0.20000000,
    while 11.99999996/10.00000003 - 1 = 0.1999999924… is 0.19999999 (measured). The later high, at
    3 with its low at 0, wins over the later low, at 1 with its high at 2."""
    bars = _bars(("10", "10"), ("10.5", "10.00000003"), ("12", "11.5"), ("11.99999996", "11.5"))
    assert largest_rise(bars) == (0, 3, Decimal("0.199999996"))


def test_largest_rise_over_two_bars_and_over_falling_bars() -> None:
    """(10, 8), (12, 11): the one pair, 12/8 - 1 = 0.5. (30, 28), (27, 25), (24, 22), every high
    below every earlier low: 27/28 - 1 = -1/28 = -0.0357142857…, 24/28 - 1 = -0.14285714 and
    24/25 - 1 = -0.04, so the smallest fall, -0.03571429, with the low at 0 and the high at 1."""
    assert largest_rise(_bars(("10", "8"), ("12", "11"))) == (0, 1, Decimal("0.5"))
    found = largest_rise(_bars(("30", "28"), ("27", "25"), ("24", "22")))
    assert found is not None
    assert found[:2] == (0, 1)
    assert canonical_numeric_text(found[2]) == "-0.03571429"


def _closes(*values: str) -> list[Decimal]:
    return [Decimal(value) for value in values]


def test_rising_average_compares_the_average_with_itself_k_sessions_earlier() -> None:
    """`SMA_n` at the last close strictly above `SMA_n` `k` sessions earlier, from exactly `n + k`
    closes, oldest first. n = 3, k = 1: 10, 11, 12, 13 give (11 + 12 + 13)/3 = 12 against
    (10 + 11 + 12)/3 = 11, rising; 12, 11, 13, 12 give (11 + 13 + 12)/3 = 12 against
    (12 + 11 + 13)/3 = 12, not rising (strict). n = 3, k = 2: 10, 14, 12, 15, 13 give
    (12 + 15 + 13)/3 = 13.33333333 against (10 + 14 + 12)/3 = 12, rising, where k = 1 over the last
    four gives 13.33333333 against (14 + 12 + 15)/3 = 13.66666667, not rising."""
    assert rising_average(_closes("10", "11", "12", "13"), 3, 1) is True
    assert rising_average(_closes("12", "11", "13", "12"), 3, 1) is False
    closes = _closes("10", "14", "12", "15", "13")
    assert rising_average(closes, 3, 2) is True
    assert rising_average(closes[1:], 3, 1) is False


def test_rising_average_compares_eight_decimal_values() -> None:
    """decimal-v1 compares the quantized averages: 10, 10, 10, 10.00000001 give
    30.00000001/3 = 10.0000000033… against 10, both 10.00000000, so not rising, though the newest
    close is above the oldest (measured)."""
    assert rising_average(_closes("10", "10", "10", "10.00000001"), 3, 1) is False


def test_rising_average_over_one_session_follows_the_close_n_sessions_earlier() -> None:
    """For k = 1, `SMA_n` now minus `SMA_n` a session earlier is (newest close - oldest close)/n,
    so over these closes "rising" is "the newest close is above the close n sessions earlier".
    n = 3: 10, 15, 5, 10.5 give 30.5/3 = 10.16666667 against 30/3 = 10, rising; 10, 9, 11, 9.99
    give 29.99/3 = 9.99666667 against 10, not rising. n = 5: 100, 90, 110, 95, 105, 101 give
    501/5 = 100.2 against 500/5 = 100, rising; 100, 120, 80, 130, 70, 99.5 give 499.5/5 = 99.9
    against 100, not rising."""
    cases = [
        (_closes("10", "15", "5", "10.5"), 3, True),
        (_closes("10", "9", "11", "9.99"), 3, False),
        (_closes("100", "90", "110", "95", "105", "101"), 5, True),
        (_closes("100", "120", "80", "130", "70", "99.5"), 5, False),
    ]
    for closes, length, expected in cases:
        assert rising_average(closes, length, 1) is expected
        assert (closes[-1] > closes[0]) is expected


def test_rising_average_reads_exactly_n_plus_k_closes() -> None:
    """Three closes for n = 3, k = 1 are a short window: None, never False. Five are the caller's
    error, as more closes than `5n` are for the EMA, and so is a window or a lag of 0 or below."""
    assert rising_average(_closes("10", "11", "12"), 3, 1) is None
    with pytest.raises(ValueError, match=r"4 closes .*got 5"):
        rising_average(_closes("10", "11", "12", "13", "14"), 3, 1)
    for length, lag in ((0, 1), (3, 0), (-1, 1), (3, -2)):
        with pytest.raises(ValueError, match="positive"):
            rising_average(_closes("10", "11", "12", "13"), length, lag)


def _lows(*lows: str) -> list[BarRevision]:
    """Bars given by their lows, oldest first; every high is 20, above each low here."""
    return _bars(*(("20", low) for low in lows))


def test_higher_lows_compare_the_lowest_lows_of_equal_parts() -> None:
    """A window of six bars cut into three parts of two, oldest first; each part's lowest low must
    be strictly above the part's before it. Lows 10, 11 | 12, 11.5 | 13, 12: part lows 10, 11.5,
    12, higher. Lows 10, 11 | 9.5, 12 | 13, 12: 10, 9.5, 12, not higher. Lows 10, 11 | 10, 12 |
    13, 12: 10, 10, 12, not higher (strict). Three parts of one bar: lows 10, 11, 12 are higher,
    10, 12, 11 are not."""
    assert higher_lows(_lows("10", "11", "12", "11.5", "13", "12"), 6, 3) is True
    assert higher_lows(_lows("10", "11", "9.5", "12", "13", "12"), 6, 3) is False
    assert higher_lows(_lows("10", "11", "10", "12", "13", "12"), 6, 3) is False
    assert higher_lows(_lows("10", "11", "12"), 3, 3) is True
    assert higher_lows(_lows("10", "12", "11"), 3, 3) is False


def test_higher_lows_need_a_full_window_cut_into_at_least_two_equal_parts() -> None:
    """Four bars for a window of six are a short window: None, never False. The six bars with four
    parts (6 is not divisible by 4) or one part (which compares nothing), a window of 0 or below,
    and more bars than the window are the caller's error."""
    six = _lows("10", "11", "12", "11.5", "13", "12")
    assert higher_lows(six[:4], 6, 3) is None
    for window, parts in ((6, 4), (6, 1), (0, 2), (-2, 2)):
        with pytest.raises(ValueError, match="equal parts"):
            higher_lows(six, window, parts)
    with pytest.raises(ValueError, match=r"3 bars .*got 6"):
        higher_lows(six, 3, 3)


def test_gain_rank_orders_known_returns_and_counts_unknown_ones() -> None:
    """Highest return first, then instrument id: MB-A 0.30, MB-B 0.10, MB-C 0.30, MB-D -0.05 and
    MB-E unknown give MB-A 1, MB-C 2 (the tie goes to the id), MB-B 3, MB-D 4; known 4, unknown 1.
    Every member unknown: no rank, known 0. One member: rank 1. The ranks are read-only, so known
    and unknown cannot drift apart."""
    returns = {
        "MB-E": None,
        "MB-D": Decimal("-0.05"),
        "MB-C": Decimal("0.30"),
        "MB-B": Decimal("0.10"),
        "MB-A": Decimal("0.30"),
    }
    ranked = gain_ranks(returns)
    assert ranked == GainRanks(ranks={"MB-A": 1, "MB-C": 2, "MB-B": 3, "MB-D": 4}, unknown=1)
    assert ranked.known == 4
    with pytest.raises(TypeError):
        ranked.ranks["MB-X"] = 5  # type: ignore[index]
    none_known = gain_ranks({"MB-A": None, "MB-B": None})
    assert none_known == GainRanks(ranks={}, unknown=2)
    assert none_known.known == 0
    one = gain_ranks({"MB-A": Decimal("0.4")})
    assert one == GainRanks(ranks={"MB-A": 1}, unknown=0)
    assert one.known == 1


def test_gain_rank_compares_eight_decimal_values_and_breaks_ties_by_id() -> None:
    """A three-way tie at 0.2 ranks by id. 0.05, 0 and -0.1 rank in that order. 0.123456784 and
    0.123456776 are both 0.12345678 (decimal-v1), so the id decides where the raw values would rank
    MB-Z first."""
    tie = {"MB-C": Decimal("0.2"), "MB-A": Decimal("0.2"), "MB-B": Decimal("0.2")}
    assert gain_ranks(tie).ranks == {"MB-A": 1, "MB-B": 2, "MB-C": 3}
    signs = {"MB-A": Decimal("-0.1"), "MB-B": Decimal(0), "MB-C": Decimal("0.05")}
    assert gain_ranks(signs).ranks == {"MB-C": 1, "MB-B": 2, "MB-A": 3}
    near = {"MB-Z": Decimal("0.123456784"), "MB-Y": Decimal("0.123456776")}
    assert gain_ranks(near).ranks == {"MB-Y": 1, "MB-Z": 2}


def test_the_breakout_features_ignore_the_caller_context() -> None:
    """Each runs under decimal-v1, never the caller's context. Three digits rounding up would turn
    11.23456776/10 - 1 into 0.13, the three-close averages of 10.001 to 10.004 (exactly 10.002 and
    10.003) into 10.1 each, and 0.12345678 and 0.12345677, negated for the descending order, into
    the same -0.124 (measured)."""
    returns = {"MB-A": Decimal("0.12345677"), "MB-B": Decimal("0.12345678")}
    with localcontext(Context(prec=3, rounding=ROUND_UP)):
        assert largest_rise(TIED_HIGHS) == (0, 2, Decimal("0.123456776"))
        assert rising_average(_closes("10.001", "10.002", "10.003", "10.004"), 3, 1) is True
        assert gain_ranks(returns).ranks == {"MB-B": 1, "MB-A": 2}
