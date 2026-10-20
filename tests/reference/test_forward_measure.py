"""Forward returns of an evening watchlist (`swing.calculation.forward`), on hand-written bars.

Every expected value is worked by hand from the prices written here; the sessions are nyse-v1's
from `session_windows`, counted by hand from the calendar file: after `d` = 2026-11-20 (a Friday)
come 11-23, 11-24, 11-25, 11-27 (the 13:00 early close; 11-26 is Thanksgiving), 11-30, then
12-01 to 12-04, 12-07 (the 10th), and 12-21 is the 20th.
"""

from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from swing.calculation.contracts import ContractError, make_bar_key, make_bar_revision
from swing.calculation.forward import (
    Control,
    HorizonStatus,
    RowHorizon,
    SeriesStatistics,
    Verdict,
    WatchlistRun,
    newey_west_standard_error,
    row_horizons,
    series_statistics,
    verdict,
)
from swing.calculation.numeric import MarketDecimalText
from swing.calculation.series import select_daily_bars
from swing.calculation.session_calendar import session_windows
from swing.calculation.types import (
    BarRevision,
    PriceBasis,
    QualityStatus,
    SessionWindow,
    Timeframe,
)
from swing.infrastructure.calendars import load_calendar_file

ROOT = Path(__file__).resolve().parents[2]
CALENDAR = load_calendar_file(ROOT / "calendars" / "nyse-v1.json", schema_dir=ROOT / "schemas")
D = date(2026, 11, 20)
SESSIONS = session_windows(CALENDAR, D, date(2026, 12, 31))
AFTER = SESSIONS[1:]  # AFTER[k - 1] is the k-th session after d
FEED = "hand"
EVERYTHING_READY = datetime(2027, 1, 31, tzinfo=UTC)
LAST = date(2026, 12, 31)


def _bar(
    instrument_id: str, basis: PriceBasis, session: SessionWindow, open_: str, close: str
) -> BarRevision:
    low, high = sorted((Decimal(open_), Decimal(close)))
    return make_bar_revision(
        make_bar_key(
            instrument_id=instrument_id,
            feed=FEED,
            timeframe=Timeframe.DAY,
            interval_start=session.open_at,
            price_basis=basis,
        ),
        interval_end=session.close_at,
        open_text=MarketDecimalText(open_),
        high_text=MarketDecimalText(str(high)),
        low_text=MarketDecimalText(str(low)),
        close_text=MarketDecimalText(close),
        volume_text=MarketDecimalText("1000"),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=session.close_at + timedelta(minutes=15),
        ready_at=session.close_at + timedelta(minutes=15),
        raw_object_hash="0" * 64,
    )


def _path(
    instrument_id: str,
    prices: Mapping[int, tuple[str, str]],
    basis: PriceBasis = PriceBasis.TOTAL_RETURN,
) -> list[BarRevision]:
    """Bars on the k-th sessions after d, `prices[k]` = (open, close)."""
    return [_bar(instrument_id, basis, AFTER[k - 1], *pair) for k, pair in sorted(prices.items())]


def _rising(
    instrument_id: str, start: int, step: int, sessions: range = range(1, 21)
) -> list[BarRevision]:
    """Session k opens at start + step * (k - 1) and closes at start + step * k."""
    return _path(
        instrument_id, {k: (str(start + step * (k - 1)), str(start + step * k)) for k in sessions}
    )


def _rows(
    run: WatchlistRun, bars: list[BarRevision], last_session: date = LAST
) -> dict[tuple[str, int], RowHorizon]:
    selected = select_daily_bars(bars, as_of=EVERYTHING_READY, feed=FEED)
    rows = row_horizons([run], sessions=SESSIONS, bars=selected, last_session=last_session)
    return {(row.instrument_id, row.horizon): row for row in rows}


def _run(watchlist: tuple[str, ...], universe: tuple[str, ...]) -> WatchlistRun:
    return WatchlistRun(
        result_hash="a" * 64,
        session_date=D,
        benchmark_instrument_id="BENCH",
        watchlist=watchlist,
        universe=universe,
    )


def test_the_entry_is_the_next_session_s_open_and_the_exit_the_h_th_session_s_close() -> None:
    """LR-A opens session k at 100 + (k - 1) and closes it at 100 + k: the entry is 11-23's open
    100, the exits are 11-30's close 105 (h = 5, across the holiday and the early close), 12-07's
    110 (h = 10) and 12-21's 120 (h = 20), so r = 5/100, 10/100 and 20/100."""
    rows = _rows(_run(("LR-A",), ("LR-A",)), _rising("LR-A", 100, 1) + _rising("BENCH", 200, 1))

    expected = {
        5: (date(2026, 11, 30), Decimal("0.05000000")),
        10: (date(2026, 12, 7), Decimal("0.10000000")),
        20: (date(2026, 12, 21), Decimal("0.20000000")),
    }
    for horizon, (exit_session, stock_return) in expected.items():
        row = rows["LR-A", horizon]
        assert row.status is HorizonStatus.KNOWN
        assert row.session_date == D
        assert row.rank == 1
        assert row.entry_session == date(2026, 11, 23)
        assert row.exit_session == exit_session
        assert row.stock_return == stock_return


def test_a_dividend_inside_the_window_is_carried_by_the_total_return_basis() -> None:
    """DIV trades at 100 on sessions 1 and 2, goes ex a 2.00 dividend on session 3 (raw 98) and
    closes session 5 at 99: raw, r = 99 / 100 - 1 = -0.01. The total-return series scales the
    bars before the ex-date by (100 - 2) / 100 = 0.98, design 02's `split,dividend` series, so
    session 1 opens at 98 and r = 99 / 98 - 1 = 0.0102040816... -> 0.01020408."""
    after = {3: ("98", "98"), 4: ("98", "98"), 5: ("98", "99")} | {
        k: ("99", "99") for k in range(6, 21)
    }
    bars = (
        _path("DIV", {1: ("98", "98"), 2: ("98", "98"), **after})
        + _path("DIV", {1: ("100", "100"), 2: ("100", "100"), **after}, PriceBasis.RAW)
        + _rising("BENCH", 200, 1)
    )

    rows = _rows(_run(("DIV",), ("DIV",)), bars)

    assert rows["DIV", 5].stock_return == Decimal("0.01020408")


def test_sessions_that_start_after_the_run_s_session_are_refused() -> None:
    """Without `d` among the sessions the first session after it cannot be told."""
    selected = select_daily_bars(_rising("LR-A", 100, 1), as_of=EVERYTHING_READY, feed=FEED)

    with pytest.raises(ContractError, match="2026-11-20"):
        row_horizons([_run(("LR-A",), ("LR-A",))], sessions=AFTER, bars=selected, last_session=LAST)


def test_the_sessions_may_end_on_the_20th_session_but_not_before_it() -> None:
    """Sessions through 12-21, the 20th after d, measure h = 20 (120 / 100 - 1); through 12-18,
    the 19th, the calendar does not reach the exit, which is refused, never guessed."""
    selected = select_daily_bars(
        _rising("LR-A", 100, 1) + _rising("BENCH", 200, 1), as_of=EVERYTHING_READY, feed=FEED
    )
    run = _run(("LR-A",), ("LR-A",))

    rows = row_horizons(
        [run],
        sessions=session_windows(CALENDAR, D, date(2026, 12, 21)),
        bars=selected,
        last_session=LAST,
    )

    last = {(row.instrument_id, row.horizon): row for row in rows}["LR-A", 20]
    assert last.status is HorizonStatus.KNOWN
    assert last.exit_session == date(2026, 12, 21)
    assert last.stock_return == Decimal("0.20000000")
    with pytest.raises(ContractError, match="20th session"):
        row_horizons(
            [run],
            sessions=session_windows(CALENDAR, D, date(2026, 12, 18)),
            bars=selected,
            last_session=LAST,
        )


def test_a_missing_entry_or_exit_bar_makes_that_horizon_unknown_never_filled() -> None:
    """GAP-E has no bar on session 1, so every horizon lacks its entry; GAP-X lacks only session
    10's bar, so h = 10 lacks its exit while h = 5 (105 / 100 - 1) and h = 20 (120 / 100 - 1)
    stay known."""
    bars = (
        _rising("GAP-E", 100, 1, range(2, 21))
        + [bar for bar in _rising("GAP-X", 100, 1) if bar.key.interval_start != AFTER[9].open_at]
        + _rising("BENCH", 200, 1)
    )

    rows = _rows(_run(("GAP-E", "GAP-X"), ("GAP-E", "GAP-X")), bars)

    for horizon in (5, 10, 20):
        assert rows["GAP-E", horizon].status is HorizonStatus.UNKNOWN
        assert rows["GAP-E", horizon].stock_return is None
        assert rows["GAP-E", horizon].universe_excess is None
    assert rows["GAP-X", 10].status is HorizonStatus.UNKNOWN
    assert rows["GAP-X", 10].stock_return is None
    assert rows["GAP-X", 5].stock_return == Decimal("0.05000000")
    assert rows["GAP-X", 20].stock_return == Decimal("0.20000000")


def test_a_bar_ready_after_the_dataset_s_cutoff_is_not_read() -> None:
    """R's 5th-session bar and M's are ready a day after `as_of`, though both bars exist and the
    session is before the dataset's last: R's h = 5 lacks its exit and is unknown, h = 10 and 20
    stay known; at h = 10 both members are read. With R's bar on time and only M's late, h = 5 is
    known over the one member R, M counted missing."""
    late = EVERYTHING_READY + timedelta(days=1)

    def late_fifth(instrument_id: str, start: int) -> list[BarRevision]:
        on_time = [
            bar
            for bar in _rising(instrument_id, start, 1)
            if bar.key.interval_start != AFTER[4].open_at
        ]
        delayed = _bar(
            instrument_id, PriceBasis.TOTAL_RETURN, AFTER[4], str(start + 4), str(start + 5)
        )
        return [*on_time, replace(delayed, received_at=late, ready_at=late)]

    bench = _rising("BENCH", 200, 1)
    rows = _rows(_run(("R",), ("R", "M")), late_fifth("R", 100) + late_fifth("M", 50) + bench)

    assert rows["R", 5].status is HorizonStatus.UNKNOWN
    assert rows["R", 5].stock_return is None
    assert rows["R", 10].status is HorizonStatus.KNOWN
    assert (rows["R", 10].universe_members, rows["R", 10].universe_missing) == (2, 0)
    rows = _rows(_run(("R",), ("R", "M")), _rising("R", 100, 1) + late_fifth("M", 50) + bench)
    assert rows["R", 5].status is HorizonStatus.KNOWN
    assert (rows["R", 5].universe_members, rows["R", 5].universe_missing) == (1, 1)
    assert rows["R", 5].universe_excess == Decimal("0.00000000")


def test_an_exit_after_the_later_dataset_s_last_session_is_pending_not_unknown() -> None:
    """The later dataset ends on 12-07, the 10th session after d, and holds no later bar: h = 5
    and h = 10 are known, h = 20 (exit 12-21) is pending, though its exit bar is missing too."""
    bars = _rising("LR-A", 100, 1, range(1, 11)) + _rising("BENCH", 200, 1, range(1, 11))

    rows = _rows(_run(("LR-A",), ("LR-A",)), bars, last_session=date(2026, 12, 7))

    assert rows["LR-A", 5].status is HorizonStatus.KNOWN
    assert rows["LR-A", 10].status is HorizonStatus.KNOWN
    assert rows["LR-A", 20].status is HorizonStatus.PENDING
    assert rows["LR-A", 20].stock_return is None
    assert rows["LR-A", 20].exit_session == date(2026, 12, 21)


def test_the_excess_against_the_benchmark_and_the_universe_mean_leaves_a_missing_member_out() -> (
    None
):
    """LR-A returns 0.05 / 0.10 / 0.20 at h = 5 / 10 / 20 (100 rising by 1). BENCH (200 rising by
    1) returns 0.025 / 0.05 and has no bar on session 20, so its h = 20 is unknown. The universe
    is LR-A, M-2 (50 rising by 1: 0.10 / 0.20 / 0.40), M-3 (100 rising by 3: 0.15 / 0.30 / 0.60)
    and M-4, which has no bar and is left out: the means are 0.30 / 3 = 0.10, 0.60 / 3 = 0.20 and
    1.20 / 3 = 0.40 over 3 members, 1 missing."""
    bars = (
        _rising("LR-A", 100, 1)
        + _rising("BENCH", 200, 1, range(1, 20))
        + _rising("M-2", 50, 1)
        + _rising("M-3", 100, 3)
    )

    rows = _rows(_run(("LR-A",), ("LR-A", "M-2", "M-3", "M-4")), bars)

    expected = {
        5: ("0.02500000", "0.02500000", "0.10000000", "-0.05000000"),
        10: ("0.05000000", "0.05000000", "0.20000000", "-0.10000000"),
    }
    for horizon, (benchmark, benchmark_excess, mean, universe_excess) in expected.items():
        row = rows["LR-A", horizon]
        assert row.benchmark_return == Decimal(benchmark)
        assert row.benchmark_excess == Decimal(benchmark_excess)
        assert row.universe_mean == Decimal(mean)
        assert row.universe_excess == Decimal(universe_excess)
        assert (row.universe_members, row.universe_missing) == (3, 1)
    last = rows["LR-A", 20]
    assert last.status is HorizonStatus.KNOWN
    assert (last.benchmark_return, last.benchmark_excess) == (None, None)
    assert last.universe_mean == Decimal("0.40000000")
    assert last.universe_excess == Decimal("-0.20000000")


def _hand_row(
    session_date: date,
    rank: int,
    status: HorizonStatus,
    universe_excess: str | None = None,
    benchmark_excess: str | None = None,
) -> RowHorizon:
    """A row at h = 5 whose sessions and returns the aggregation never reads."""
    known = status is HorizonStatus.KNOWN
    return RowHorizon(
        result_hash=session_date.isoformat().replace("-", "") + "0" * 56,
        session_date=session_date,
        rank=rank,
        instrument_id=f"S-{rank}",
        horizon=5,
        status=status,
        entry_session=session_date,
        exit_session=session_date,
        stock_return=Decimal("0.1") if known else None,
        benchmark_return=None,
        benchmark_excess=None if benchmark_excess is None else Decimal(benchmark_excess),
        universe_mean=None,
        universe_members=None,
        universe_missing=None,
        universe_excess=None if universe_excess is None else Decimal(universe_excess),
    )


def test_two_rows_on_one_session_are_averaged_before_the_series() -> None:
    """Universe excesses at h = 5: 11-02 holds 0.02 and 0.04 (mean 0.03), 11-03 holds 0.01,
    11-04 holds an unknown row and a known row whose universe excess is unknown, 11-05 a pending
    row, 11-06 holds 0.05. The series is 0.03, 0.01, 0.05: mean 0.03, deviations 0, -0.02, 0.02,
    gamma0 = 0.0008/3, gamma1 = -0.0004/3, gamma2 = 0; at lag h - 1 = 4 the Bartlett weights are
    0.8 and 0.6, S = 0.0008/3 - 1.6 * 0.0004/3 = 0.00016/3 and SE = sqrt(S/3) = 0.0042163702...
    The benchmark's series has the one session 11-04 (0.07): a mean, no standard error. The rows
    are given out of session order; the series is in session order."""
    rows = [
        _hand_row(date(2026, 11, 6), 1, HorizonStatus.KNOWN, "0.05"),
        _hand_row(date(2026, 11, 2), 1, HorizonStatus.KNOWN, "0.02"),
        _hand_row(date(2026, 11, 4), 1, HorizonStatus.UNKNOWN),
        _hand_row(date(2026, 11, 3), 1, HorizonStatus.KNOWN, "0.01"),
        _hand_row(date(2026, 11, 2), 2, HorizonStatus.KNOWN, "0.04"),
        _hand_row(date(2026, 11, 4), 2, HorizonStatus.KNOWN, None, "0.07"),
        _hand_row(date(2026, 11, 5), 1, HorizonStatus.PENDING),
    ]

    statistics = series_statistics(rows, horizon=5, control=Control.UNIVERSE)

    assert statistics == SeriesStatistics(
        horizon=5,
        control=Control.UNIVERSE,
        rows=7,
        known=4,
        pending=1,
        unknown=2,
        sessions=3,
        series=(
            (date(2026, 11, 2), Decimal("0.03000000")),
            (date(2026, 11, 3), Decimal("0.01000000")),
            (date(2026, 11, 6), Decimal("0.05000000")),
        ),
        mean=Decimal("0.03000000"),
        standard_error=Decimal("0.00421637"),
    )
    benchmark = series_statistics(rows, horizon=5, control=Control.BENCHMARK)
    assert (benchmark.known, benchmark.unknown, benchmark.sessions) == (1, 5, 1)
    assert benchmark.mean == Decimal("0.07000000")
    assert benchmark.standard_error is None


def test_the_newey_west_standard_error_of_a_short_series() -> None:
    """0.01, 0.03, 0.02, 0.06 at lag 1: mean 0.03, deviations -0.02, 0, -0.01, 0.03,
    gamma0 = 0.0014/4 = 0.00035, gamma1 = -0.0003/4 = -0.000075, S = 0.00035 + 2 * 0.5 *
    -0.000075 = 0.000275, SE = sqrt(0.000275 / 4) = 0.0082915619... One value has no spread to
    estimate."""
    series = [Decimal("0.01"), Decimal("0.03"), Decimal("0.02"), Decimal("0.06")]

    assert newey_west_standard_error(series, lag=1) == Decimal("0.00829156")
    with pytest.raises(ContractError, match="two values"):
        newey_west_standard_error([Decimal("0.04")], lag=9)


def _primary(sessions: int, known: int, unknown: int, mean: str, error: str) -> SeriesStatistics:
    return SeriesStatistics(
        horizon=10,
        control=Control.UNIVERSE,
        rows=known + unknown,
        known=known,
        pending=0,
        unknown=unknown,
        sessions=sessions,
        series=(),
        mean=Decimal(mean),
        standard_error=Decimal(error),
    )


def test_the_verdict_rule_gives_each_of_its_three_outcomes() -> None:
    """Edge: 60 sessions, 10 of 100 rows unknown (not more than 10 %), 0.01 - 1.645 * 0.005 =
    0.001775 > 0. No evidence: 0.01645 - 1.645 * 0.01 = 0, not above 0. Insufficient: 59
    sessions, or 11 of 100 rows unknown, or no session at all."""
    assert verdict(_primary(60, 90, 10, "0.01", "0.005")) is Verdict.EDGE
    assert verdict(_primary(60, 100, 0, "0.01645", "0.01")) is Verdict.NO_EVIDENCE
    assert verdict(_primary(59, 100, 0, "0.01", "0.005")) is Verdict.INSUFFICIENT
    assert verdict(_primary(60, 89, 11, "0.01", "0.005")) is Verdict.INSUFFICIENT
    empty = SeriesStatistics(
        horizon=10,
        control=Control.UNIVERSE,
        rows=0,
        known=0,
        pending=0,
        unknown=0,
        sessions=0,
        series=(),
        mean=None,
        standard_error=None,
    )
    assert verdict(empty) is Verdict.INSUFFICIENT
