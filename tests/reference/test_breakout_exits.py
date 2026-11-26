"""The exits of a breakout signal (`swing.calculation.trade`), on hand-written bars.

The signal of `test_breakout_entry`: trigger 20, stop 19, `d` = Friday 2026-11-20. Its sessions,
counted by hand on `calendars/nyse-v1.json`: E = Monday 11-23, E+1 11-24, E+2 11-25, E+3 Friday
11-27 (Thanksgiving 11-26 is none), E+4 11-30, E+5 12-01. Every case enters at 20 on E, risk 1.
The definition is `test_momentum_breakout`'s: half sold at the close of the third session, E
the first, then the rest out at the open after a close strictly below the simple average of 3
closes. Bars are raw (O, H, L, C); every expected value is worked out by hand in its test.
"""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from test_breakout_entry import (
    EVERYTHING_READY,
    FEED,
    ROOT,
    SESSIONS,
    SIGNAL,
    D,
    _action,
    _bar,
    _entries,
)
from test_momentum_breakout import move_and_base

from swing.calculation.contracts import ContractError
from swing.calculation.series import select_daily_bars
from swing.calculation.setup import SetupDefinition
from swing.calculation.trade import (
    Signal,
    TradeExit,
    TradeOutcome,
    TradeStatus,
    trade_outcomes,
)
from swing.calculation.types import BarRevision, CorporateActionRevision, CorporateActionType
from swing.infrastructure.setups import load_setup_file

DAYS = [
    date(2026, 11, 23),
    date(2026, 11, 24),
    date(2026, 11, 25),
    date(2026, 11, 27),
    date(2026, 11, 30),
    date(2026, 12, 1),
]
E = DAYS[0]
LAST = date(2026, 12, 31)
DEFINITION = move_and_base()

type Ohlc = tuple[str, str, str, str]

CASE_1: list[Ohlc | None] = [
    ("19.8", "20.5", "19.6", "20.3"),
    ("20.4", "21.0", "20.1", "20.8"),
    ("20.9", "22.0", "20.7", "21.6"),
    ("21.5", "21.8", "21.0", "21.2"),
    ("21.1", "21.3", "20.6", "20.8"),
    ("20.5", "20.7", "20.3", "20.6"),
]
CASE_7: list[Ohlc | None] = [
    *CASE_1[:2],
    ("20.9", "21.0", "20.4", "20.5"),
    ("20.4", "20.6", "20.1", "20.3"),
]
# seven sessions before E, each closing at 19.5, and the definition under a 10-session average
BEFORE: dict[date, Ohlc] = {
    date(2026, 11, day): ("19.4", "19.8", "19.2", "19.5") for day in (12, 13, 16, 17, 18, 19, 20)
}
TEN = replace(DEFINITION, setup=replace(DEFINITION.setup, trail_window=10))


def _session_bar(day: date, ohlc: Ohlc, instrument_id: str = "BRK") -> BarRevision:
    return _bar(next(s for s in SESSIONS if s.session_date == day), ohlc, instrument_id)


def _path(rows: list[Ohlc | None], instrument_id: str = "BRK") -> list[BarRevision]:
    """A bar on E, E+1, … for each row, a None row no bar."""
    return [
        _session_bar(day, row, instrument_id) for day, row in zip(DAYS, rows, strict=False) if row
    ]


def _outcomes(
    signals: list[Signal],
    bars: list[BarRevision],
    *,
    last_session: date = LAST,
    actions: tuple[CorporateActionRevision, ...] = (),
    setup: SetupDefinition = DEFINITION,
) -> tuple[TradeOutcome, ...]:
    """The signals' entry sessions, then their outcomes, on the same bars and actions."""
    return trade_outcomes(
        _entries(signals, bars, actions=actions, last_session=last_session),
        setup=setup,
        sessions=SESSIONS,
        bars=select_daily_bars(bars, as_of=EVERYTHING_READY, feed=FEED),
        actions=actions,
        last_session=last_session,
    )


def _outcome(
    rows: list[Ohlc | None],
    *,
    last_session: date = LAST,
    before: dict[date, Ohlc] | None = None,
    actions: tuple[CorporateActionRevision, ...] = (),
    setup: SetupDefinition = DEFINITION,
    signal: Signal = SIGNAL,
) -> TradeOutcome:
    """One signal on `rows`; `before` adds bars on sessions before E."""
    bars = _path(rows) + [_session_bar(day, row) for day, row in (before or {}).items()]
    (outcome,) = _outcomes([signal], bars, last_session=last_session, actions=actions, setup=setup)
    return outcome


def _exit(day: date, fraction: str, price: str) -> TradeExit:
    return TradeExit(session_date=day, fraction=Decimal(fraction), price=Decimal(price))


def test_case_2_stopped_before_the_third_session() -> None:
    """E as in case 1; E+1 (19.5, 19.7, 18.8, 19.0): the open 19.5 is above 19, the low 18.8 at
    or below it, so all of it leaves at 19: (19 - 20) / 1 = -1."""
    outcome = _outcome([CASE_1[0], ("19.5", "19.7", "18.8", "19.0")])
    assert outcome.entry.signal == SIGNAL
    assert (outcome.status, outcome.exits, outcome.result) == (
        TradeStatus.CLOSED,
        (_exit(DAYS[1], "1", "19"),),
        Decimal("-1.00000000"),
    )


def test_case_3_a_gap_through_the_stop_leaves_at_the_open() -> None:
    """E as in case 1; E+1 (18.5, 18.9, 18.2, 18.6): the open 18.5 is below 19, so all of it
    leaves at 18.5: (18.5 - 20) / 1 = -1.5."""
    outcome = _outcome([CASE_1[0], ("18.5", "18.9", "18.2", "18.6")])
    assert (outcome.status, outcome.exits, outcome.result) == (
        TradeStatus.CLOSED,
        (_exit(DAYS[1], "1", "18.5"),),
        Decimal("-1.50000000"),
    )


def test_case_4_after_the_sale_the_stop_is_the_entry_price() -> None:
    """E to E+2 as in case 1: half out at E+2's close 21.6, 0.5 x 1.6 = 0.8; the average
    (20.3 + 20.8 + 21.6) / 3 = 20.9 is below that close. E+3 (20.6, 20.8, 19.9, 20.2): the stop
    is now 20 and the low 19.9 reaches it, the rest out at 20, 0.5 x 0 = 0: 0.8 in all."""
    outcome = _outcome([*CASE_1[:3], ("20.6", "20.8", "19.9", "20.2")])
    assert (outcome.status, outcome.exits, outcome.result) == (
        TradeStatus.CLOSED,
        (_exit(DAYS[2], "0.5", "21.6"), _exit(DAYS[3], "0.5", "20")),
        Decimal("0.80000000"),
    )


def test_case_1_the_whole_path() -> None:
    """E+2 (20.9, 22.0, 20.7, 21.6), the third session: half out at 21.6, 0.5 x 1.6 = 0.8; the
    average (20.3 + 20.8 + 21.6) / 3 = 20.9 is below the close. E+3 (21.5, 21.8, 21.0, 21.2): the
    stop, now 20, is not reached; the average (20.8 + 21.6 + 21.2) / 3 = 21.2 equals the close,
    which is not below it. E+4 (21.1, 21.3, 20.6, 20.8): the average (21.6 + 21.2 + 20.8) / 3 =
    21.2, the close 20.8 below it, so the rest goes at the next open. E+5 opens at 20.5:
    0.5 x 0.5 = 0.25. Closed, 0.8 + 0.25 = 1.05."""
    outcome = _outcome(CASE_1)
    assert (outcome.status, outcome.exits, outcome.result) == (
        TradeStatus.CLOSED,
        (_exit(DAYS[2], "0.5", "21.6"), _exit(DAYS[5], "0.5", "20.5")),
        Decimal("1.05000000"),
    )


def test_case_7_the_trail_on_the_sale_s_own_close() -> None:
    """E and E+1 as in case 1; E+2 (20.9, 21.0, 20.4, 20.5), the third session: half out at
    20.5, 0.5 x 0.5 = 0.25; the average (20.3 + 20.8 + 20.5) / 3 = 20.53333333 is above the
    close, so the rest goes at the next open. E+3 opens at 20.4: 0.5 x 0.4 = 0.2. Closed, 0.45."""
    outcome = _outcome(CASE_7)
    assert (outcome.status, outcome.exits, outcome.result) == (
        TradeStatus.CLOSED,
        (_exit(DAYS[2], "0.5", "20.5"), _exit(DAYS[3], "0.5", "20.4")),
        Decimal("0.45000000"),
    )


def test_case_5_held_after_the_sale_at_the_last_final_session_is_open() -> None:
    """Case 1's bars up to E+3, the later dataset's last final session: half sold at E+2's
    21.6, E+3's close equal to its average, so the rest is held: open, no result."""
    outcome = _outcome(CASE_1[:4], last_session=DAYS[3])
    assert (outcome.status, outcome.exits, outcome.result) == (
        TradeStatus.OPEN,
        (_exit(DAYS[2], "0.5", "21.6"),),
        None,
    )


def test_case_6_a_missing_bar_is_unknown_and_a_sale_not_final_pending() -> None:
    """Case 1 without E+1's bar: unknown. With E+1 the last final session, so that E+2, the
    sale's session, is not yet final: pending, its bar never read."""
    unknown = _outcome([CASE_1[0], None, *CASE_1[2:]])
    pending = _outcome(CASE_1, last_session=DAYS[1])
    assert (unknown.status, unknown.exits, unknown.result) == (TradeStatus.UNKNOWN, (), None)
    assert (pending.status, pending.exits, pending.result) == (TradeStatus.PENDING, (), None)


def test_case_8_a_trail_exit_not_yet_priced_is_pending() -> None:
    """Case 1's bars up to E+4, the last final session: the exit is decided at E+4's close and
    E+5's open is not final: pending, the half sold at E+2 stated."""
    outcome = _outcome(CASE_1, last_session=DAYS[4])
    assert (outcome.status, outcome.exits, outcome.result) == (
        TradeStatus.PENDING,
        (_exit(DAYS[2], "0.5", "21.6"),),
        None,
    )


def test_each_entry_session_s_status_carries_into_the_outcome() -> None:
    """Four signals of one run: NT's high 20.0 is not above 20 (not triggered); ST's low 18.9
    stops it on E at 19 (closed, -1, all of it on E); UN has no bar on E (unknown); OK walks
    case 1 (closed, 1.05). With `d` the last final session, E itself is pending."""
    names = ("NT", "ST", "UN", "OK")
    signals = [
        Signal(D, rank, name, Decimal("20"), Decimal("19")) for rank, name in enumerate(names, 1)
    ]
    bars = [
        _session_bar(E, ("19.8", "20.0", "19.6", "19.9"), "NT"),
        _session_bar(E, ("19.8", "20.5", "18.9", "19.2"), "ST"),
        *_path(CASE_1, "OK"),
    ]
    outcomes = _outcomes(signals, bars)
    assert [(o.entry.signal, o.status, o.exits, o.result) for o in outcomes] == [
        (signals[0], TradeStatus.NOT_TRIGGERED, (), None),
        (signals[1], TradeStatus.CLOSED, (_exit(E, "1", "19"),), Decimal("-1.00000000")),
        (signals[2], TradeStatus.UNKNOWN, (), None),
        (
            signals[3],
            TradeStatus.CLOSED,
            (_exit(DAYS[2], "0.5", "21.6"), _exit(DAYS[5], "0.5", "20.5")),
            Decimal("1.05000000"),
        ),
    ]
    (pending,) = _outcomes([SIGNAL], _path(CASE_1), last_session=D)
    assert (pending.status, pending.exits, pending.result) == (TradeStatus.PENDING, (), None)


def test_a_definition_without_the_exits_is_refused() -> None:
    """`leader_reclaim_v1` names no exit; a definition built in code that sells 1.5 of the
    position is refused as the builder refuses its document."""
    leader_reclaim = load_setup_file(
        ROOT / "setups" / "leader_reclaim_v1.json", schema_dir=ROOT / "schemas"
    )
    with pytest.raises(ContractError, match=r"^only a definition under the gates 'move_and_base'"):
        _outcome(CASE_1, setup=leader_reclaim)
    wide = replace(DEFINITION, setup=replace(DEFINITION.setup, sale_fraction=Decimal("1.5")))
    with pytest.raises(
        ContractError, match=r"^setup\.sale_fraction must be above 0 and below 1, not 1\.5$"
    ):
        _outcome(CASE_1, setup=wide)


def test_a_split_through_a_session_the_walk_reads_makes_it_unknown() -> None:
    """A 2:1 split effective E+3 (11-27) or E+5 (12-01, whose open prices the trail exit), learned
    whenever: that bar is in half `d`'s share unit, so case 1 is unknown there, the half sold
    at E+2 stated. One effective 12-02, after the exit, a dividend on 11-27 or another stock's
    split leave case 1 closed at 1.05."""
    for day in (DAYS[3], DAYS[5]):
        outcome = _outcome(CASE_1, actions=(_action(day),))
        assert (outcome.status, outcome.exits, outcome.result) == (
            TradeStatus.UNKNOWN,
            (_exit(DAYS[2], "0.5", "21.6"),),
            None,
        ), day
    for actions in (
        (_action(date(2026, 12, 2)),),
        (_action(DAYS[3], kind=CorporateActionType.CASH_DIVIDEND),),
        (_action(DAYS[3], "OTHER"),),
    ):
        outcome = _outcome(CASE_1, actions=actions)
        assert (outcome.status, outcome.result) == (TradeStatus.CLOSED, Decimal("1.05000000"))


def test_a_ten_session_average_reads_seven_closes_from_before_the_entry() -> None:
    """E+2's average reads 11-12 to 11-20 (19.5 each) and E to E+2:
    (7 x 19.5 + 20.3 + 20.8 + 21.6) / 10 = 199.2 / 10 = 19.92, below 21.6. E+3:
    (6 x 19.5 + 20.3 + 20.8 + 21.6 + 21.2) / 10 = 200.9 / 10 = 20.09; E+4: 202.2 / 10 = 20.22;
    E+5: 203.3 / 10 = 20.33; each below its close, so case 1 is held at E+5, the last final
    session: open, its half sold at E+2 (3 closes took the rest at 1.05). Without 11-12's bar
    the walk is unknown at E+2; 11-11's, which it never reads, is absent throughout."""
    held = _outcome(CASE_1, last_session=DAYS[5], before=BEFORE, setup=TEN)
    assert (held.status, held.exits, held.result) == (
        TradeStatus.OPEN,
        (_exit(DAYS[2], "0.5", "21.6"),),
        None,
    )
    missing = {day: row for day, row in BEFORE.items() if day != date(2026, 11, 12)}
    unknown = _outcome(CASE_1, last_session=DAYS[5], before=missing, setup=TEN)
    assert (unknown.status, unknown.exits) == (
        TradeStatus.UNKNOWN,
        (_exit(DAYS[2], "0.5", "21.6"),),
    )


def test_a_split_among_the_average_s_closes_before_the_entry_makes_it_unknown() -> None:
    """A split effective Wednesday 11-18 leaves the closes of 11-12 to 11-17 in another share
    unit than the levels: the 10-session average reads them, unknown at E+2; the 3-session one
    reads none before E, so case 1 closes at 1.05. One effective 11-12, the oldest close read,
    leaves every close read in the levels' unit: open as without it."""
    split = (_action(date(2026, 11, 18)),)
    ten = _outcome(CASE_1, last_session=DAYS[5], before=BEFORE, setup=TEN, actions=split)
    assert (ten.status, ten.exits) == (TradeStatus.UNKNOWN, (_exit(DAYS[2], "0.5", "21.6"),))
    three = _outcome(CASE_1, before=BEFORE, actions=split)
    assert (three.status, three.result) == (TradeStatus.CLOSED, Decimal("1.05000000"))
    oldest = _outcome(
        CASE_1,
        last_session=DAYS[5],
        before=BEFORE,
        setup=TEN,
        actions=(_action(date(2026, 11, 12)),),
    )
    assert oldest.status is TradeStatus.OPEN


@pytest.mark.parametrize(
    ("rows", "exits", "result"),
    [
        # the stop reached on the third session itself: the stop comes first, all of it out at
        # 19, no sale
        (
            [*CASE_1[:2], ("20.0", "20.2", "18.9", "19.5")],
            [(DAYS[2], "1", "19")],
            "-1.00000000",
        ),
        # an open exactly at the stop leaves at that open, equal to it
        ([CASE_1[0], ("19.0", "19.5", "18.7", "19.2")], [(DAYS[1], "1", "19")], "-1.00000000"),
        # a low exactly at the stop reaches it: out at 19
        ([CASE_1[0], ("19.5", "19.8", "19.0", "19.4")], [(DAYS[1], "1", "19")], "-1.00000000"),
        # after the sale a gap below the entry: the rest at the open 19.5, 0.5 x -0.5 = -0.25,
        # so 0.8 - 0.25
        (
            [*CASE_1[:3], ("19.5", "19.8", "19.2", "19.6")],
            [(DAYS[2], "0.5", "21.6"), (DAYS[3], "0.5", "19.5")],
            "0.55000000",
        ),
        # E+3's close 21.185 one cent below its average (20.8 + 21.6 + 21.185) / 3 = 21.195
        # (case 1's equal one holds): the rest at E+4's open 21.1, 0.5 x 1.1 = 0.55, so 0.8 + 0.55
        (
            [*CASE_1[:3], ("21.5", "21.8", "21.0", "21.185"), CASE_1[4]],
            [(DAYS[2], "0.5", "21.6"), (DAYS[4], "0.5", "21.1")],
            "1.35000000",
        ),
    ],
)
def test_the_step_order_on_one_bar(
    rows: list[Ohlc | None], exits: list[tuple[date, str, str]], result: str
) -> None:
    outcome = _outcome(rows)
    assert (outcome.status, outcome.exits, outcome.result) == (
        TradeStatus.CLOSED,
        tuple(_exit(*part) for part in exits),
        Decimal(result),
    )


def test_the_result_is_quantized_once_after_the_sum() -> None:
    """Entry 20, stop 17, risk 3. E+2 (20.9, 21.5, 20.7, 21.0): half out at 21; the average
    (20.3 + 20.8 + 21.0) / 3 = 20.7 is below it. E+3 (21.2, 21.4, 20.5, 20.6): the stop 20 not
    reached; the average (20.8 + 21.0 + 20.6) / 3 = 20.8, the close below it. E+4 opens at
    21.0: the rest out at 21. (0.5 x 1 + 0.5 x 1) / 3 = 1/3 = 0.33333333, where each part
    quantized apart, 0.16666667, would sum to 0.33333334."""
    rows: list[Ohlc | None] = [
        *CASE_1[:2],
        ("20.9", "21.5", "20.7", "21.0"),
        ("21.2", "21.4", "20.5", "20.6"),
        ("21.0", "21.2", "20.8", "21.1"),
    ]
    outcome = _outcome(rows, signal=Signal(D, 1, "BRK", Decimal("20"), Decimal("17")))
    assert outcome.entry.risk == Decimal("3.00000000")
    assert (outcome.status, outcome.exits, outcome.result) == (
        TradeStatus.CLOSED,
        (_exit(DAYS[2], "0.5", "21"), _exit(DAYS[4], "0.5", "21")),
        Decimal("0.33333333"),
    )


def test_a_missing_bar_anywhere_in_the_walk_is_unknown() -> None:
    """Case 1 without E+3's bar, or without E+5's, whose open prices the trail exit: unknown,
    the half sold at E+2 stated, nothing filled."""
    for gap in (3, 5):
        outcome = _outcome([None if i == gap else row for i, row in enumerate(CASE_1)])
        assert (outcome.status, outcome.exits, outcome.result) == (
            TradeStatus.UNKNOWN,
            (_exit(DAYS[2], "0.5", "21.6"),),
            None,
        ), gap


def test_the_later_dataset_ending_on_the_sale_session() -> None:
    """E+2 the last final session: case 1's close 21.6 above its average 20.9 holds the rest,
    open with its half sold; case 7's close 20.5 below 20.53333333 decides the exit at E+3's
    open, which is not final: pending."""
    held = _outcome(CASE_1, last_session=DAYS[2])
    decided = _outcome(CASE_7, last_session=DAYS[2])
    assert (held.status, held.exits) == (TradeStatus.OPEN, (_exit(DAYS[2], "0.5", "21.6"),))
    assert (decided.status, decided.exits) == (
        TradeStatus.PENDING,
        (_exit(DAYS[2], "0.5", "20.5"),),
    )


def test_sessions_that_end_before_the_walk_or_miss_the_average_s_closes_are_refused() -> None:
    """Sessions ending at E+3, the last final session, with case 5 still held there; sessions
    from 11-20 on under a 10-session average, whose window at E+2 begins 11-12; sessions without
    E, from which the walk would count E+1 as the first."""
    bars = _path(CASE_1) + [_session_bar(day, row) for day, row in BEFORE.items()]
    selected = select_daily_bars(bars, as_of=EVERYTHING_READY, feed=FEED)
    entries = _entries([SIGNAL], bars)
    through = [s for s in SESSIONS if s.session_date <= DAYS[3]]
    with pytest.raises(
        ContractError, match=r"^the sessions must cover the session after 2026-11-27$"
    ):
        trade_outcomes(
            entries,
            setup=DEFINITION,
            sessions=through,
            bars=selected,
            actions=(),
            last_session=DAYS[3],
        )
    later = [s for s in SESSIONS if s.session_date >= D]
    with pytest.raises(
        ContractError, match=r"^the sessions must cover the 10 closes ending 2026-11-25$"
    ):
        trade_outcomes(
            entries, setup=TEN, sessions=later, bars=selected, actions=(), last_session=LAST
        )
    without_e = [s for s in SESSIONS if s.session_date != E]
    with pytest.raises(
        ContractError, match=r"^the sessions must cover the entry session 2026-11-23$"
    ):
        trade_outcomes(
            entries,
            setup=DEFINITION,
            sessions=without_e,
            bars=selected,
            actions=(),
            last_session=LAST,
        )


def test_the_close_and_the_average_compare_at_eight_decimals() -> None:
    """E+1 closes at 20.76666667 and E+2 at 20.53333333: (20.3 + 20.76666667 + 20.53333333) / 3
    = 61.6 / 3 = 20.5333…, 20.53333333 at eight decimals, equal to the close and so not above
    it. With E+2 the last final session the rest is held: open, half sold at 20.53333333 (the
    average unquantized is above the close and would decide the exit)."""
    rows: list[Ohlc | None] = [
        CASE_1[0],
        ("20.4", "21.0", "20.1", "20.76666667"),
        ("20.9", "21.0", "20.4", "20.53333333"),
    ]
    outcome = _outcome(rows, last_session=DAYS[2])
    assert (outcome.status, outcome.exits) == (
        TradeStatus.OPEN,
        (_exit(DAYS[2], "0.5", "20.53333333"),),
    )
