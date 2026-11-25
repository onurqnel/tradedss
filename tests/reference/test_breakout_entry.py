"""The entry session of a breakout signal (`swing.calculation.trade`), on hand-written bars.

The signal: trigger `P` 20, stop `S` 19, on `d` = 2026-11-20, a Friday. The session
after `d` is counted by hand from `calendars/nyse-v1.json`: Monday 11-23. Each bar is the raw
(O, H, L, C) of that session, written here; every expected value is worked out by hand in its
test from those prices: the entry is `P`, or the open when it is above `P`; the risk is
`entry - S`; a stop the same session leaves at `S`, `(S - entry) / risk` = -1.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_momentum_breakout import evaluate

from swing.calculation.contracts import (
    ContractError,
    make_bar_key,
    make_bar_revision,
    make_corporate_action_revision,
)
from swing.calculation.numeric import MarketDecimalText
from swing.calculation.result import EvaluationResult, canonical_result_document
from swing.calculation.series import select_daily_bars
from swing.calculation.session_calendar import session_windows
from swing.calculation.trade import (
    EntrySession,
    EntryStatus,
    Signal,
    entry_sessions,
    signals_from_document,
)
from swing.calculation.types import (
    BarRevision,
    CorporateActionRevision,
    CorporateActionType,
    PriceBasis,
    QualityStatus,
    SessionWindow,
    Timeframe,
)
from swing.infrastructure.calendars import load_calendar_file

ROOT = Path(__file__).resolve().parents[2]
CALENDAR = load_calendar_file(ROOT / "calendars" / "nyse-v1.json", schema_dir=ROOT / "schemas")
D = date(2026, 11, 20)
SESSIONS = session_windows(CALENDAR, date(2026, 11, 2), date(2026, 12, 31))
NEXT = next(s for s in SESSIONS if s.session_date == date(2026, 11, 23))
FEED = "hand"
EVERYTHING_READY = datetime(2027, 1, 31, tzinfo=UTC)
LAST = date(2026, 12, 31)
SIGNAL = Signal(
    session_date=D, rank=1, instrument_id="BRK", trigger=Decimal("20"), stop=Decimal("19")
)


def _bar(
    session: SessionWindow,
    ohlc: tuple[str, str, str, str],
    instrument_id: str = "BRK",
    basis: PriceBasis = PriceBasis.RAW,
) -> BarRevision:
    open_, high, low, close = ohlc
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
        high_text=MarketDecimalText(high),
        low_text=MarketDecimalText(low),
        close_text=MarketDecimalText(close),
        volume_text=MarketDecimalText("1000"),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=session.close_at + timedelta(minutes=15),
        ready_at=session.close_at + timedelta(minutes=15),
        raw_object_hash="0" * 64,
    )


def _entries(
    signals: list[Signal],
    bars: list[BarRevision],
    *,
    actions: tuple[CorporateActionRevision, ...] = (),
    last_session: date = LAST,
) -> tuple[EntrySession, ...]:
    return entry_sessions(
        signals,
        sessions=SESSIONS,
        bars=select_daily_bars(bars, as_of=EVERYTHING_READY, feed=FEED),
        actions=actions,
        last_session=last_session,
    )


def _action(
    effective: date,
    instrument_id: str = "BRK",
    kind: CorporateActionType = CorporateActionType.SPLIT,
) -> CorporateActionRevision:
    """A 2:1 split, or a 0.50 dividend, effective on `effective`, learned on 2026-12-31."""
    split = kind is CorporateActionType.SPLIT
    return make_corporate_action_revision(
        instrument_id=instrument_id,
        action_type=kind,
        announced_date=effective - timedelta(days=7),
        effective_date=effective,
        ratio_numerator=2 if split else None,
        ratio_denominator=1 if split else None,
        amount_text=None if split else MarketDecimalText("0.50"),
        currency="USD",
        known_at=datetime(2026, 12, 31, tzinfo=UTC),
        source="hand",
    )


CASE_2 = ("19.8", "20.5", "19.6", "20.3")


def _entry(ohlc: tuple[str, str, str, str], signal: Signal = SIGNAL) -> EntrySession:
    (entry,) = _entries([signal], [_bar(NEXT, ohlc)])
    return entry


def test_case_1_a_high_at_the_trigger_is_not_triggered() -> None:
    """(19.8, 20.0, 19.6, 19.9): the high 20.0 is not above 20, so no entry and no numbers."""
    entry = _entry(("19.8", "20.0", "19.6", "19.9"))
    assert entry.signal == SIGNAL
    assert entry.entry_session == date(2026, 11, 23)
    assert entry.status is EntryStatus.NOT_TRIGGERED
    assert (entry.entry_price, entry.risk, entry.exit_price, entry.result) == (None,) * 4


def test_case_2_a_high_above_the_trigger_enters_at_the_trigger() -> None:
    """(19.8, 20.5, 19.6, 20.3): the high 20.5 is above 20 and the open 19.8 is not, so the entry
    is 20, the risk 20 - 19 = 1; the low 19.6 is above 19, so the trade stays open."""
    entry = _entry(("19.8", "20.5", "19.6", "20.3"))
    assert entry.status is EntryStatus.ENTERED
    assert (entry.entry_price, entry.risk) == (Decimal("20.00000000"), Decimal("1.00000000"))
    assert (entry.exit_price, entry.result) == (None, None)


def test_case_3_an_open_above_the_trigger_enters_at_the_open() -> None:
    """(20.4, 20.9, 20.1, 20.6): the open 20.4 is above 20, so the entry is 20.4 and the risk
    20.4 - 19 = 1.4; the low 20.1 is above 19."""
    entry = _entry(("20.4", "20.9", "20.1", "20.6"))
    assert entry.status is EntryStatus.ENTERED
    assert (entry.entry_price, entry.risk) == (Decimal("20.40000000"), Decimal("1.40000000"))
    assert (entry.exit_price, entry.result) == (None, None)


def test_cases_4_and_5_a_low_at_or_below_the_stop_stops_the_same_session() -> None:
    """(19.8, 20.5, 18.9, 19.2) and (19.8, 20.5, 19.0, 19.5): entered at 20, risk 1, and the low
    18.9 (below 19) or 19.0 (at 19) stops it at 19: (19 - 20) / 1 = -1."""
    for low, close in (("18.9", "19.2"), ("19.0", "19.5")):
        entry = _entry(("19.8", "20.5", low, close))
        assert entry.status is EntryStatus.STOPPED
        assert (entry.entry_price, entry.risk) == (Decimal("20.00000000"), Decimal("1.00000000"))
        assert (entry.exit_price, entry.result) == (Decimal("19.00000000"), Decimal("-1.00000000"))


def test_case_6_a_session_after_the_last_final_one_is_pending() -> None:
    """The later dataset's last final session is `d` itself: whether it ends at `d` or holds
    11-23's bar before it is final, 11-23 is pending, its bar never read."""
    for bars in ([], [_bar(NEXT, CASE_2)]):
        (entry,) = _entries([SIGNAL], bars, last_session=D)
        assert (entry.entry_session, entry.status) == (date(2026, 11, 23), EntryStatus.PENDING)
        assert (entry.entry_price, entry.risk, entry.exit_price, entry.result) == (None,) * 4


def test_case_7_a_missing_bar_or_a_split_before_the_session_is_unknown_and_counted() -> None:
    """Three signals of one run: BRK has no bar on 11-23, SPL has case 2's bar but a 2:1 split
    effective 11-23 (its raw bar is in half `d`'s share unit), OK has case 2's bar and no split.
    Each is listed once: unknown, unknown, entered at 20; nothing filled or rescaled."""
    signals = [
        SIGNAL,
        Signal(D, 2, "SPL", Decimal("20"), Decimal("19")),
        Signal(D, 3, "OK", Decimal("20"), Decimal("19")),
    ]
    entries = _entries(
        signals,
        [_bar(NEXT, CASE_2, "SPL"), _bar(NEXT, CASE_2, "OK")],
        actions=(_action(date(2026, 11, 23), "SPL"),),
    )
    assert [(e.signal, e.status) for e in entries] == [
        (signals[0], EntryStatus.UNKNOWN),
        (signals[1], EntryStatus.UNKNOWN),
        (signals[2], EntryStatus.ENTERED),
    ]
    for entry in entries[:2]:
        assert (entry.entry_price, entry.risk, entry.exit_price, entry.result) == (None,) * 4


def test_only_a_split_after_d_through_the_session_after_it_makes_it_unknown() -> None:
    """A split effective on `d` (the levels are already in its unit), one on 11-24 (after the
    entry session), one of another stock and a dividend on 11-23 each leave case 2 entered at
    20, risk 1; a split effective Saturday 11-21, between `d` and 11-23, makes it unknown."""
    for actions in (
        (_action(D),),
        (_action(date(2026, 11, 24)),),
        (_action(date(2026, 11, 23), "OTHER"),),
        (_action(date(2026, 11, 23), kind=CorporateActionType.CASH_DIVIDEND),),
    ):
        (entry,) = _entries([SIGNAL], [_bar(NEXT, CASE_2)], actions=actions)
        assert (entry.status, entry.entry_price, entry.risk) == (
            EntryStatus.ENTERED,
            Decimal("20.00000000"),
            Decimal("1.00000000"),
        ), actions
    (entry,) = _entries([SIGNAL], [_bar(NEXT, CASE_2)], actions=(_action(date(2026, 11, 21)),))
    assert entry.status is EntryStatus.UNKNOWN


def _v3_document() -> Any:
    """`test_momentum_breakout`'s seven-stock run, `d` = 2026-02-09: two rows, MB-1 and MB-2."""
    return canonical_result_document(EvaluationResult(snapshot=evaluate(), reclaim=None))


def test_a_v3_result_gives_each_row_s_trigger_and_stop_in_rank_order() -> None:
    """The rows' frozen levels, worked by hand in `test_momentum_breakout`: MB-1 trigger 14.0
    (its base's highest high) and stop 13.4 (`d`'s low), MB-2 the same doubled."""
    assert signals_from_document(_v3_document()) == (
        Signal(date(2026, 2, 9), 1, "MB-1", Decimal("14.00000000"), Decimal("13.40000000")),
        Signal(date(2026, 2, 9), 2, "MB-2", Decimal("28.00000000"), Decimal("26.80000000")),
    )


def test_an_empty_v3_watchlist_gives_no_signal() -> None:
    document = _v3_document()
    document["snapshot"]["watchlist"] = []
    assert signals_from_document(document) == ()


@pytest.mark.parametrize("version", ["canonical-output-v1", "canonical-output-v2", None])
def test_a_result_of_another_contract_holds_no_signal_and_is_refused_by_name(
    version: str | None,
) -> None:
    """A v1 or v2 result freezes no stop: refused, never read as an evening without signals."""
    document = _v3_document()
    document["canonical_output_contract_version"] = version
    with pytest.raises(ContractError, match=rf"^a {version} result holds no signal"):
        signals_from_document(document)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda setup: setup.pop("pivot"), r"row 2's trigger is missing"),
        (lambda setup: setup.pop("stop"), r"row 2's stop is missing"),
        (lambda setup: setup.update(stop=None), r"row 2's stop is missing"),
        (lambda setup: setup.update(pivot="28.0.0"), r"^the watchlist's row 2's trigger: "),
        (
            lambda setup: setup.update(stop="26.800000001"),
            r"^the watchlist's row 2's stop: stop 26.800000001 has more than eight decimals",
        ),
        (
            lambda setup: setup.update(stop="28.00000000"),
            r"^MB-2's stop 28.00000000 is not below its trigger 28.00000000$",
        ),
    ],
)
def test_a_v3_row_without_a_trigger_or_a_stop_below_it_is_refused(
    change: Any, message: str
) -> None:
    document = _v3_document()
    change(document["snapshot"]["watchlist"][1]["setup"])
    with pytest.raises(ContractError, match=message):
        signals_from_document(document)


@pytest.mark.parametrize(
    ("ohlc", "status", "entry_price", "risk"),
    [
        # the open 20.4 above 20, the low 18.8 at or below 19: in at 20.4, out at 19, risk 1.4,
        # (19 - 20.4) / 1.4 = -1
        (("20.4", "20.9", "18.8", "19.0"), EntryStatus.STOPPED, "20.40000000", "1.40000000"),
        # the open 18.9 at or below the stop, the high 20.5 above 20: in at 20, then the low 18.5
        # stops it, the order unseen on a daily bar: -1
        (("18.9", "20.5", "18.5", "20.2"), EntryStatus.STOPPED, "20.00000000", "1.00000000"),
        # the open exactly at 20 is no gap: in at 20, risk 1
        (("20.0", "20.5", "19.6", "20.3"), EntryStatus.ENTERED, "20.00000000", "1.00000000"),
        # a gap to 25: in at 25, risk 25 - 19 = 6, six times the evening's risk of 1; the entry
        # reads no ADR, so no width of the gap refuses it
        (("25.0", "25.5", "24.0", "25.2"), EntryStatus.ENTERED, "25.00000000", "6.00000000"),
    ],
)
def test_the_open_sets_the_entry_and_the_low_the_stop_on_one_bar(
    ohlc: tuple[str, str, str, str], status: EntryStatus, entry_price: str, risk: str
) -> None:
    entry = _entry(ohlc)
    assert (entry.status, entry.entry_price, entry.risk) == (
        status,
        Decimal(entry_price),
        Decimal(risk),
    )
    stopped = status is EntryStatus.STOPPED
    assert entry.exit_price == (Decimal("19.00000000") if stopped else None)
    assert entry.result == (Decimal("-1.00000000") if stopped else None)


def test_the_signals_of_two_runs_are_each_read_once_on_their_own_next_session() -> None:
    """Run 11-20 names A and B, run 11-23 names C: A and B on 11-23 (case 2's bar for A, case 1's
    for B), C on 11-24 (case 3's bar); C's 11-23 bar, case 4's, is not its entry session."""
    after = next(s for s in SESSIONS if s.session_date == date(2026, 11, 24))
    signals = [
        Signal(D, 1, "A", Decimal("20"), Decimal("19")),
        Signal(D, 2, "B", Decimal("20"), Decimal("19")),
        Signal(date(2026, 11, 23), 1, "C", Decimal("20"), Decimal("19")),
    ]
    bars = [
        _bar(NEXT, CASE_2, "A"),
        _bar(NEXT, ("19.8", "20.0", "19.6", "19.9"), "B"),
        _bar(NEXT, ("19.8", "20.5", "18.9", "19.2"), "C"),
        _bar(after, ("20.4", "20.9", "20.1", "20.6"), "C"),
    ]
    entries = _entries(signals, bars)
    assert [(e.signal, e.entry_session, e.status, e.entry_price) for e in entries] == [
        (signals[0], date(2026, 11, 23), EntryStatus.ENTERED, Decimal("20.00000000")),
        (signals[1], date(2026, 11, 23), EntryStatus.NOT_TRIGGERED, None),
        (signals[2], date(2026, 11, 24), EntryStatus.ENTERED, Decimal("20.40000000")),
    ]


@pytest.mark.parametrize(
    ("d", "after"),
    [
        # Thanksgiving 11-26 is no session; Friday 11-27 closes at 13:00 and is one
        (date(2026, 11, 25), date(2026, 11, 27)),
        (date(2026, 11, 27), date(2026, 11, 30)),
        # Christmas Friday 12-25 is no session, nor the weekend after it
        (date(2026, 12, 24), date(2026, 12, 28)),
    ],
)
def test_the_session_after_d_is_the_next_listed_one(d: date, after: date) -> None:
    """Counted by hand on `calendars/nyse-v1.json`; case 2's bar on that session enters at 20."""
    session = next(s for s in SESSIONS if s.session_date == after)
    signal = Signal(d, 1, "BRK", Decimal("20"), Decimal("19"))
    (entry,) = _entries([signal], [_bar(session, CASE_2)])
    assert (entry.entry_session, entry.status, entry.entry_price) == (
        after,
        EntryStatus.ENTERED,
        Decimal("20.00000000"),
    )


def test_sessions_that_miss_d_or_the_session_after_it_are_refused() -> None:
    for d in (date(2026, 11, 1), date(2026, 12, 31)):
        with pytest.raises(ContractError, match=rf"must cover {d} and the session after it"):
            _entries([Signal(d, 1, "BRK", Decimal("20"), Decimal("19"))], [])
