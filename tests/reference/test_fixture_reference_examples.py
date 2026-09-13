"""Independently documented expected examples for the numeric issues (#3, #4), from the
closed-form fixture stocks of issue #2.

Every literal below is hand arithmetic on the fixture parameters (`close_0 + n * step`,
constant half-range `a`, constant volume), quantized to eight places by hand under decimal-v1
(worklog 2026-09-10). The assertions re-derive each value from the shipped rows with plain
`Decimal` arithmetic in this file, never with the engine, so a future engine that disagrees
with these constants is wrong, not the fixture.

Notation follows docs/design/03-funnel-and-reclaim.md: `d` is the cutoff session
2026-08-27 (row index 259 of every 260-row file), `Rn = C_d / C_{d-n} - 1`, `SMAn` the mean
of the last n closes, `ATRn` the mean of the last n true ranges.
"""

import csv
import io
from collections.abc import Iterable
from decimal import Decimal
from pathlib import Path

import pytest

from swing.calculation.numeric import canonical_numeric_text, numeric_localcontext

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "demo"


def _rows(relative: str) -> list[dict[str, str]]:
    return list(
        csv.DictReader(
            io.StringIO((FIXTURE_DIR / relative).read_text(encoding="utf-8"), newline="")
        )
    )


def _sum(values: Iterable[Decimal]) -> Decimal:
    return sum(values, Decimal(0))


def _closes(instrument_id: str, basis: str = "raw") -> list[Decimal]:
    return [Decimal(r["close"]) for r in _rows(f"bars/daily/{instrument_id}.{basis}.csv")]


def _closes_by_session(instrument_id: str, basis: str) -> list[Decimal | None]:
    """Closes aligned to the session list, so an index is a session offset even for a gapped
    file: `SYN-A8` lacks 2026-08-14 (session 250), and its row -61 is 2026-06-01 while
    session 199 is 2026-06-02."""
    by_date = {
        r["interval_start"][:10]: Decimal(r["close"])
        for r in _rows(f"bars/daily/{instrument_id}.{basis}.csv")
    }
    return [by_date.get(session["session_date"]) for session in _rows("sessions.csv")]


def _true_ranges(rows: list[dict[str, str]]) -> list[Decimal]:
    ranges = []
    for previous, row in zip(rows, rows[1:], strict=False):
        high, low, prev_close = (
            Decimal(row["high"]),
            Decimal(row["low"]),
            Decimal(previous["close"]),
        )
        ranges.append(max(high - low, abs(high - prev_close), abs(low - prev_close)))
    return ranges


# SYN-A3: close_0 = 100.00, step = 0.10, a = 1.00, V = 1,000,000 (sector SYN-A, fails stage 3).
#   C_259 = 100.00 + 259 * 0.10 = 125.90; C_239 = 123.90; C_199 = 119.90
#   R20 = (125.90 - 123.90) / 123.90 = 2.00 / 123.90 = 0.016142050040355... -> 0.01614205
#   R60 = 6.00 / 119.90 = 0.050041701417848... -> 0.05004170
#   SMA50 = C_259 - step * 49 / 2 = 125.90 - 2.45 = 123.45; SMA200 = 125.90 - 9.95 = 115.95
#   TR = max(H - L, |H - C_prev|, |L - C_prev|) = max(2.00, 1.10, 0.90) = 2.00 -> ATR5 = ATR20 =
#   2.00
#   20-session median dollar volume = (C_249 + C_250) / 2 * V = (124.90 + 125.00) / 2 * 1e6 =
#   124,950,000
A3_EXPECTED = {
    "close_d": Decimal("125.90"),
    "r20": "0.01614205",
    "r60": "0.05004170",
    "sma50": Decimal("123.45"),
    "sma200": Decimal("115.95"),
    "atr20": Decimal("2.00"),
    "atr5": Decimal("2.00"),
    "median_dollar_volume_20": Decimal("124950000"),
}


def test_syn_a3_closed_forms() -> None:
    rows = _rows("bars/daily/SYN-A3.raw.csv")
    closes = [Decimal(r["close"]) for r in rows]
    assert closes[0] == Decimal("100.00") and closes[259] == A3_EXPECTED["close_d"]
    assert all(b - a == Decimal("0.10") for a, b in zip(closes, closes[1:], strict=False))
    with numeric_localcontext():
        assert canonical_numeric_text(closes[259] / closes[239] - 1) == A3_EXPECTED["r20"]
        assert canonical_numeric_text(closes[259] / closes[199] - 1) == A3_EXPECTED["r60"]
        assert _sum(closes[210:]) / 50 == A3_EXPECTED["sma50"]
        assert _sum(closes[60:]) / 200 == A3_EXPECTED["sma200"]
        ranges = _true_ranges(rows)
        assert _sum(ranges[-20:]) / 20 == A3_EXPECTED["atr20"]
        assert _sum(ranges[-5:]) / 5 == A3_EXPECTED["atr5"]
        dollar = sorted(Decimal(r["close"]) * Decimal(r["volume"]) for r in rows[240:])
        assert (dollar[9] + dollar[10]) / 2 == A3_EXPECTED["median_dollar_volume_20"]


# Proxies and benchmark (all arithmetic, V constant):
#   SECT-A: 50.00 + 0.10 n -> C_259 = 75.90, C_239 = 73.90, R20 = 2.00 / 73.90   -> 0.02706360
#   BENCH: 400.00 + 0.20 n -> C_259 = 451.80, C_239 = 447.80, R20 = 4.00 / 447.80 -> 0.00893256
#   SECT-B: 80.00 - 0.05 n -> C_259 = 67.05, C_239 = 68.05, R20 = -1.00 / 68.05 -> -0.01469508
#   RS20(SYN-A) = R20(SECT-A) - R20(BENCH) = 0.01813104 (> 0); RS20(SYN-B) < 0
@pytest.mark.parametrize(
    ("instrument_id", "close_d", "r20"),
    [
        ("SECT-A", "75.90", "0.02706360"),
        ("BENCH", "451.80", "0.00893256"),
        ("SECT-B", "67.05", "-0.01469508"),
    ],
)
def test_proxy_and_benchmark_r20(instrument_id: str, close_d: str, r20: str) -> None:
    closes = _closes(instrument_id)
    assert closes[259] == Decimal(close_d)
    with numeric_localcontext():
        assert canonical_numeric_text(closes[259] / closes[239] - 1) == r20


def test_sector_relative_strength_signs() -> None:
    with numeric_localcontext():
        a = _closes("SECT-A")
        b = _closes("SECT-B")
        bench = _closes("BENCH")
        rs_a = a[259] / a[239] - bench[259] / bench[239]
        rs_b = b[259] / b[239] - bench[259] / bench[239]
        assert canonical_numeric_text(rs_a) == "0.01813104"
        assert rs_a > 0 > rs_b


# Other closed-form stocks: (close_0, step) and C_259 = close_0 + 259 * step.
@pytest.mark.parametrize(
    ("instrument_id", "close_0", "step", "close_d"),
    [
        ("SYN-A5", "90.00", "-0.10", "64.10"),
        ("SYN-A9", "80.00", "0.10", "105.90"),
        ("SYN-A10", "120.00", "0.15", "158.85"),
        ("SYN-A6", "30.00", "0.05", "42.95"),  # split_adjusted basis
        ("SYN-A7", "40.00", "0.05", "52.95"),  # split_adjusted basis
    ],
)
def test_arithmetic_series_parameters(
    instrument_id: str, close_0: str, step: str, close_d: str
) -> None:
    closes = _closes(instrument_id, "split_adjusted")
    assert closes[0] == Decimal(close_0) and closes[259] == Decimal(close_d)
    assert {b - a for a, b in zip(closes, closes[1:], strict=False)} == {Decimal(step)}


def test_syn_a5_closes_below_its_sma50_so_stage_2_fails() -> None:
    closes = _closes("SYN-A5")
    with numeric_localcontext():
        assert closes[259] < _sum(closes[210:]) / 50 == Decimal("66.55")  # 64.10 + 0.10 * 49 / 2


# SYN-A8: 40.00 + 0.05 n with the 2026-08-14 session (index 250) absent, 259 rows.
def test_syn_a8_has_a_gap_inside_the_last_twenty_sessions() -> None:
    rows = _rows("bars/daily/SYN-A8.raw.csv")
    assert len(rows) == 259
    dates = [r["interval_start"][:10] for r in rows]
    assert "2026-08-14" not in dates and "2026-08-13" in dates and "2026-08-17" in dates
    assert Decimal(rows[-1]["close"]) == Decimal("52.95")


# SYN-B2: 150 rows from index 110, close = 30.00 + 0.10 (n - 110), V = 300,000 -> C_259 = 44.90,
# 20-session median dollar volume = (43.90 + 44.00) / 2 * 300,000 = 13,185,000 < 20,000,000.
def test_syn_b2_is_short_and_thin() -> None:
    rows = _rows("bars/daily/SYN-B2.raw.csv")
    assert len(rows) == 150 and rows[0]["interval_start"][:10] == "2026-01-23"
    assert Decimal(rows[-1]["close"]) == Decimal("44.90")
    dollar = sorted(Decimal(r["close"]) * Decimal(r["volume"]) for r in rows[-20:])
    assert (dollar[9] + dollar[10]) / 2 == Decimal("13185000")


# SYN-A1 base (rows 240..259): closes 99.00/98.00 alternating for 15 sessions with a = 1.00,
# then 99.20, 99.30, 99.40, 99.50, 99.60 with a = 0.40; volumes 1,000,000 then 700,000.
#   pivot P = max H20 = 100.00; invalidation boundary = min L20 = 97.00
#   ATR20 = (15 * 2.00 + 5 * 0.80) / 20 = 1.70; ATR5 = 0.80; ratio 0.47058824
#   epsilon = 0.1 * ATR20 = 0.17 -> 0.17000000
#   mean V5 / mean V20 = 700,000 / 925,000 = 0.75675676
#   R60 = (99.60 - 89.75) / 89.75 = 0.10974930 (C_199 = 40.00 + 0.25 * 199)
# SYN-A2 base: 108.00/107.00 alternating with a = 1.20, then 108.40, 108.60, 108.80, 109.00,
# 109.20 with a = 0.50; volumes 1,000,000 then 600,000.
#   P = 109.70; boundary = 105.80; ATR20 = (15 * 2.40 + 5 * 1.00) / 20 = 2.05; ATR5 = 1.00
#   epsilon = 0.205 -> 0.20500000; volume ratio 600,000 / 900,000 = 0.66666667
#   R60 = (109.20 - 99.80) / 99.80 = 0.09418838 (C_199 = 60.00 + 0.20 * 199)
@pytest.mark.parametrize(
    ("instrument_id", "expected"),
    [
        (
            "SYN-A1",
            {
                "close_d": "99.60",
                "pivot": "100.00",
                "boundary": "97.00",
                "atr20": "1.70",
                "atr5": "0.80",
                "atr_ratio": "0.47058824",
                "epsilon": "0.17000000",
                "volume_ratio": "0.75675676",
                "r60": "0.10974930",
                "c199": "89.75",
            },
        ),
        (
            "SYN-A2",
            {
                "close_d": "109.20",
                "pivot": "109.70",
                "boundary": "105.80",
                "atr20": "2.05",
                "atr5": "1.00",
                "atr_ratio": "0.48780488",
                "epsilon": "0.20500000",
                "volume_ratio": "0.66666667",
                "r60": "0.09418838",
                "c199": "99.80",
            },
        ),
    ],
)
def test_candidate_bases_freeze_the_documented_pivot_and_epsilon(
    instrument_id: str, expected: dict[str, str]
) -> None:
    rows = _rows(f"bars/daily/{instrument_id}.raw.csv")
    base = rows[240:]
    assert len(rows) == 260 and len(base) == 20
    with numeric_localcontext():
        closes = [Decimal(r["close"]) for r in rows]
        assert closes[259] == Decimal(expected["close_d"])
        assert closes[199] == Decimal(expected["c199"])
        assert max(Decimal(r["high"]) for r in base) == Decimal(expected["pivot"])
        assert min(Decimal(r["low"]) for r in base) == Decimal(expected["boundary"])
        ranges = _true_ranges(rows)
        atr20 = _sum(ranges[-20:]) / 20
        atr5 = _sum(ranges[-5:]) / 5
        assert atr20 == Decimal(expected["atr20"]) and atr5 == Decimal(expected["atr5"])
        assert canonical_numeric_text(atr5 / atr20) == expected["atr_ratio"]
        assert canonical_numeric_text(Decimal("0.1") * atr20) == expected["epsilon"]
        volumes = [Decimal(r["volume"]) for r in base]
        assert (
            canonical_numeric_text((_sum(volumes[-5:]) / 5) / (_sum(volumes) / 20))
            == expected["volume_ratio"]
        )
        assert canonical_numeric_text(closes[259] / closes[199] - 1) == expected["r60"]
        # Stage 5 hypothesis: the close is at most 3% below the pivot.
        assert (Decimal(expected["pivot"]) - closes[259]) / Decimal(expected["pivot"]) <= Decimal(
            "0.03"
        )
        # Stage 2 trend: C > SMA50 > SMA200.
        assert closes[259] > _sum(closes[210:]) / 50 > _sum(closes[60:]) / 200


# SYN-A4 base: 15 alternating sessions (up +0.30 at V 600,000, down -0.10 at V 1,800,000,
# a = 1.00) from C_239 = 73.90, then D, U, D, U, D at V 400,000 with a = 0.40.
#   closes 240..259: 74.20 74.10 74.40 74.30 74.60 74.50 74.80 74.70 75.00 74.90 75.20 75.10
#                    75.40 75.30 75.60 | 75.50 75.80 75.70 76.00 75.90
#   ATR5 = 0.80, ATR20 = 1.70 (ratio 0.47058824); mean V5 / mean V20 = 400,000 / 970,000
#   = 0.41237113; up-day dollar volume U and down-day D over the 20 sessions give
#   U / (U + D) < 0.55 (stage 4 fails while stage 3 passes).
def test_syn_a4_passes_consolidation_but_fails_the_accumulation_proxy() -> None:
    rows = _rows("bars/daily/SYN-A4.raw.csv")
    closes = [Decimal(r["close"]) for r in rows]
    assert closes[239] == Decimal("73.90")
    assert [str(c) for c in closes[240:]] == [
        "74.20",
        "74.10",
        "74.40",
        "74.30",
        "74.60",
        "74.50",
        "74.80",
        "74.70",
        "75.00",
        "74.90",
        "75.20",
        "75.10",
        "75.40",
        "75.30",
        "75.60",
        "75.50",
        "75.80",
        "75.70",
        "76.00",
        "75.90",
    ]
    with numeric_localcontext():
        ranges = _true_ranges(rows)
        assert (
            canonical_numeric_text((_sum(ranges[-5:]) / 5) / (_sum(ranges[-20:]) / 20))
            == "0.47058824"
        )
        volumes = [Decimal(r["volume"]) for r in rows[240:]]
        assert (
            canonical_numeric_text((_sum(volumes[-5:]) / 5) / (_sum(volumes) / 20)) == "0.41237113"
        )
        up = _sum(
            Decimal(r["close"]) * Decimal(r["volume"])
            for i, r in enumerate(rows[240:], 240)
            if closes[i] > closes[i - 1]
        )
        down = _sum(
            Decimal(r["close"]) * Decimal(r["volume"])
            for i, r in enumerate(rows[240:], 240)
            if closes[i] < closes[i - 1]
        )
        assert up / (up + down) < Decimal("0.55")
        assert canonical_numeric_text(closes[259] / closes[199] - 1) == "0.08583691"


# Leader ordering inside SYN-A by R60 (all on the split_adjusted basis, C_199 -> C_259, both
# session indexes of the 261-session list, never row offsets):
#   A1 0.10974930 > A2 0.09418838 > A4 0.08583691 > A6 0.07509387 > A9 0.06006006 = A10 ... > A3
# SYN-A8 (gapped, close_0 40.00, step 0.05): C_199 = 49.95, C_259 = 52.95,
#   R60 = 3.00 / 49.95 = 0.060060060060... -> 0.06006006 (a row offset would give 49.90 and
#   0.06112224, the value the 2026-09-13 review reproduced).
def test_r60_ranks_the_two_candidates_first_in_their_sector() -> None:
    with numeric_localcontext():
        r60 = {}
        for n in range(1, 11):
            instrument_id = f"SYN-A{n}"
            closes = _closes_by_session(instrument_id, "split_adjusted")
            c_259, c_199 = closes[259], closes[199]
            assert c_259 is not None and c_199 is not None
            r60[instrument_id] = c_259 / c_199 - 1
        ordered = sorted(r60, key=lambda k: (-r60[k], k))
        assert ordered[:3] == ["SYN-A1", "SYN-A2", "SYN-A4"]
        assert canonical_numeric_text(r60["SYN-A6"]) == "0.07509387"
        assert canonical_numeric_text(r60["SYN-A8"]) == "0.06006006"
        assert _closes_by_session("SYN-A8", "split_adjusted")[250] is None


# 30-minute closes on the following session 2026-08-28 (13 closed intervals, EDT), aggregated
# here from the minute rows. SYN-A1 (P 100.00, epsilon 0.17): bar 1 closes above P + epsilon
# (ABOVE), bar 2 closes exactly at P + epsilon (neutral band, unchanged), bar 3 below P - epsilon
# (LOST), bar 4 exactly at P - epsilon (unchanged), bar 5 above P + epsilon (RECLAIMED: one event
# at 16:00:00Z). SYN-A2 (P 109.70, epsilon 0.205): never closes below 109.495, so no event.
@pytest.mark.parametrize(
    ("instrument_id", "closes"),
    [
        (
            "SYN-A1",
            [
                "100.40",
                "100.17",
                "99.70",
                "99.83",
                "100.50",
                "100.60",
                "100.55",
                "100.70",
                "100.65",
                "100.80",
                "100.75",
                "100.90",
                "101.00",
            ],
        ),
        (
            "SYN-A2",
            [
                "109.80",
                "110.00",
                "110.20",
                "109.95",
                "110.10",
                "110.30",
                "110.40",
                "110.35",
                "110.50",
                "110.45",
                "110.60",
                "110.55",
                "110.70",
            ],
        ),
    ],
)
def test_thirty_minute_closes_of_the_following_session(
    instrument_id: str, closes: list[str]
) -> None:
    rows = _rows(f"bars/minute/{instrument_id}.2026-08-28.csv")
    assert len(rows) == 390
    assert [rows[30 * i + 29]["close"] for i in range(13)] == closes
    assert [rows[30 * i]["interval_start"][11:16] for i in range(13)] == [
        "13:30",
        "14:00",
        "14:30",
        "15:00",
        "15:30",
        "16:00",
        "16:30",
        "17:00",
        "17:30",
        "18:00",
        "18:30",
        "19:00",
        "19:30",
    ]


def test_early_close_session_has_seven_thirty_minute_intervals() -> None:
    rows = _rows("bars/minute/SYN-A1.2025-11-28.csv")
    assert len(rows) == 210
    assert [rows[30 * i + 29]["close"] for i in range(7)] == [
        "58.40",
        "58.90",
        "59.00",
        "58.20",
        "57.60",
        "58.00",
        "58.25",
    ]
    assert rows[-1]["interval_end"] == "2025-11-28T18:00:00Z"
