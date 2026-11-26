"""The simulated trade of a `momentum_breakout` signal on stored bars: no order, fill or account.

A run at `d` freezes each signal's trigger `P` and stop `S`; the session after `d`, read from a
later dataset, says whether the stock traded through `P`, and the sessions after it how the
position left under the setup's exits. Bars are raw: `P` and `S` are in `d`'s share unit, and
so is a raw bar until a split. No clock, file or network.
"""

import bisect
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, DecimalException
from enum import StrEnum
from typing import assert_never, final

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_V3_CONTRACT_VERSION,
    CanonicalValue,
    ContractError,
    require_contract_decimals,
)
from swing.calculation.features import simple_moving_average
from swing.calculation.numeric import (
    MarketDecimalText,
    NumericPolicyError,
    numeric_localcontext,
    quantize_contract_value,
    to_policy_decimal,
)
from swing.calculation.series import SelectedBars, validate_sessions
from swing.calculation.setup import SetupDefinition, check_gates_and_context
from swing.calculation.types import (
    BarRevision,
    CorporateActionRevision,
    CorporateActionType,
    PriceBasis,
    SessionWindow,
)


class EntryStatus(StrEnum):
    NOT_TRIGGERED = "not_triggered"
    ENTERED = "entered"
    STOPPED = "stopped"
    PENDING = "pending"
    UNKNOWN = "unknown"


@final
@dataclass(frozen=True, slots=True)
class Signal:
    """One watchlist row of a run: its `d`, rank, instrument, trigger and a stop below it."""

    session_date: date
    rank: int
    instrument_id: str
    trigger: Decimal
    stop: Decimal

    def __post_init__(self) -> None:
        if self.stop >= self.trigger:
            raise ContractError(
                f"{self.instrument_id}'s stop {self.stop} is not below its trigger {self.trigger}"
            )


@final
@dataclass(frozen=True, slots=True)
class EntrySession:
    """A signal on the session after its `d`; a price or result is None unless it was reached."""

    signal: Signal
    entry_session: date
    status: EntryStatus
    entry_price: Decimal | None = None
    risk: Decimal | None = None
    exit_price: Decimal | None = None
    result: Decimal | None = None


class TradeStatus(StrEnum):
    NOT_TRIGGERED = "not_triggered"
    OPEN = "open"
    CLOSED = "closed"
    PENDING = "pending"
    UNKNOWN = "unknown"


@final
@dataclass(frozen=True, slots=True)
class TradeExit:
    """A part of the position leaving: its session, its fraction of the whole and its price."""

    session_date: date
    fraction: Decimal
    price: Decimal


@final
@dataclass(frozen=True, slots=True)
class TradeOutcome:
    """A signal after its entry session: the parts that left so far, and the result in multiples
    of the initial risk once all of it has (closed); None while open, pending or unknown."""

    entry: EntrySession
    status: TradeStatus
    exits: tuple[TradeExit, ...] = ()
    result: Decimal | None = None


def signals_from_document(document: Mapping[str, CanonicalValue]) -> tuple[Signal, ...]:
    """The signals a `canonical-output-v3` result records, in rank order: each row's `d`,
    trigger (`setup.pivot`) and stop (`setup.stop`). A result of another contract freezes no
    stop and is refused, never read as an evening without signals."""
    version = document.get("canonical_output_contract_version")
    if version != CANONICAL_OUTPUT_V3_CONTRACT_VERSION:
        raise ContractError(
            f"a {version} result holds no signal; only a "
            f"{CANONICAL_OUTPUT_V3_CONTRACT_VERSION} result does"
        )
    snapshot = document.get("snapshot")
    if not isinstance(snapshot, dict):
        raise ContractError("the result holds no snapshot object")
    session_date, watchlist = snapshot.get("session_date"), snapshot.get("watchlist")
    if not isinstance(session_date, str) or not isinstance(watchlist, list):
        raise ContractError("the snapshot lacks its session date or watchlist")
    try:
        day = date.fromisoformat(session_date)
    except ValueError:
        raise ContractError(f"the snapshot's session date {session_date!r} is no date") from None
    signals: list[Signal] = []
    for rank, row in enumerate(watchlist, start=1):
        if not isinstance(row, dict) or row.get("rank") != rank:
            raise ContractError(f"the watchlist's row {rank} is not ranked {rank}")
        instrument_id, setup = row.get("instrument_id"), row.get("setup")
        if not isinstance(instrument_id, str) or not instrument_id or not isinstance(setup, dict):
            raise ContractError(f"the watchlist's row {rank} lacks its instrument or setup")
        trigger = _level(setup.get("pivot"), rank, "trigger")
        stop = _level(setup.get("stop"), rank, "stop")
        signals.append(Signal(day, rank, instrument_id, trigger, stop))
    return tuple(signals)


def entry_sessions(
    signals: Sequence[Signal],
    *,
    sessions: Sequence[SessionWindow],
    bars: SelectedBars,
    actions: Sequence[CorporateActionRevision],
    last_session: date,
) -> tuple[EntrySession, ...]:
    """Each signal on the session after its `d`, in the signals' order: pending after the later
    dataset's last final session; else unknown without its raw bar or with a split effective
    after `d` through that session, whenever it was learned (the bar is then in another share
    unit than `P` and `S`); neither filled nor rescaled."""
    ordered = validate_sessions(sessions)
    dates = [session.session_date for session in ordered]
    entries: list[EntrySession] = []
    for signal in signals:
        position = bisect.bisect_right(dates, signal.session_date)
        if not dates or dates[0] > signal.session_date or position == len(ordered):
            raise ContractError(
                f"the sessions must cover {signal.session_date} and the session after it"
            )
        session = ordered[position]
        day = session.session_date
        if day > last_session:
            entries.append(EntrySession(signal, day, EntryStatus.PENDING))
            continue
        bar = bars.get((signal.instrument_id, PriceBasis.RAW), {}).get(session.open_at)
        if bar is None or _split(actions, signal.instrument_id, signal.session_date, day):
            entries.append(EntrySession(signal, day, EntryStatus.UNKNOWN))
        else:
            entries.append(_entry_session(signal, day, bar))
    return tuple(entries)


def trade_outcomes(
    entries: Sequence[EntrySession],
    *,
    setup: SetupDefinition,
    sessions: Sequence[SessionWindow],
    bars: SelectedBars,
    actions: Sequence[CorporateActionRevision],
    last_session: date,
) -> tuple[TradeOutcome, ...]:
    """Each signal's outcome, in the entries' order, under the exits `setup` names: one stopped
    on its entry session is closed at -1; one entered is walked (`_walk`); a signal not
    triggered, pending or unknown stays so. A walk is pending while the sale's session or a
    decided exit's open lies after the later dataset's last final session, open when it holds
    the rest there after the sale, and unknown at a missing bar or a split effective after the
    oldest close it reads through the session it reads, whenever learned; nothing is filled or
    rescaled."""
    check_gates_and_context(setup)
    rule = setup.setup
    sale, fraction, window = rule.sale_session, rule.sale_fraction, rule.trail_window
    if sale is None or fraction is None or window is None:
        raise ContractError(
            f"only a definition under the gates 'move_and_base' names the exits, not "
            f"{setup.setup_id} {setup.setup_version}"
        )
    ordered = validate_sessions(sessions)
    outcomes: list[TradeOutcome] = []
    for entry in entries:
        match entry.status:
            case EntryStatus.ENTERED:
                walk = (sale, fraction, window)
                outcomes.append(_walk(entry, ordered, bars, actions, last_session, walk))
            case EntryStatus.STOPPED:
                if entry.exit_price is None:
                    raise ContractError("a stopped signal carries its exit price")
                exits = (_part(entry.entry_session, Decimal(1), entry.exit_price),)
                outcomes.append(TradeOutcome(entry, TradeStatus.CLOSED, exits, entry.result))
            case EntryStatus.NOT_TRIGGERED:
                outcomes.append(TradeOutcome(entry, TradeStatus.NOT_TRIGGERED))
            case EntryStatus.PENDING:
                outcomes.append(TradeOutcome(entry, TradeStatus.PENDING))
            case EntryStatus.UNKNOWN:
                outcomes.append(TradeOutcome(entry, TradeStatus.UNKNOWN))
            case unreachable:
                assert_never(unreachable)
    return tuple(outcomes)


def _split(
    actions: Sequence[CorporateActionRevision], instrument_id: str, after: date, through: date
) -> bool:
    """A split of the stock effective after `after` through `through`: bars on either side of
    it are in different share units."""
    return any(
        action.instrument_id == instrument_id
        and action.action_type is CorporateActionType.SPLIT
        and after < action.effective_date <= through
        for action in actions
    )


def _walk(
    entry: EntrySession,
    ordered: Sequence[SessionWindow],
    bars: SelectedBars,
    actions: Sequence[CorporateActionRevision],
    last_session: date,
    rule: tuple[int, Decimal, int],
) -> TradeOutcome:
    """Each session from the entry's on, read in this order: a decided trail exit leaves at its
    open; the stop takes all that is held, at the open when it opens at or below the stop, else
    at the stop when its low reaches it; at the sale session's close the fraction leaves and
    the stop moves to the entry price; from that close on, a close below the average decides
    the trail exit. A daily bar cannot show whether its low or its close came first."""
    (sale, fraction, window), signal = rule, entry.signal
    entered, risk = entry.entry_price, entry.risk
    if entered is None or risk is None:
        raise ContractError("an entered signal carries its entry price and risk")
    raw = bars.get((signal.instrument_id, PriceBasis.RAW), {})
    start = bisect.bisect_left([s.session_date for s in ordered], entry.entry_session)
    if start == len(ordered) or ordered[start].session_date != entry.entry_session:
        raise ContractError(f"the sessions must cover the entry session {entry.entry_session}")
    exits: list[TradeExit] = []
    held, stop, leave = Decimal(1), signal.stop, False
    for index in range(start, len(ordered)):
        session, number = ordered[index], index - start + 1
        day, bar = session.session_date, raw.get(session.open_at)
        if day > last_session:
            # the sale's session and a decided exit's open are known dates to wait for; the
            # trail after the sale has none, so a trade held there is open
            waiting = leave or number <= sale
            status = TradeStatus.PENDING if waiting else TradeStatus.OPEN
            return TradeOutcome(entry, status, tuple(exits))
        if bar is None or _split(actions, signal.instrument_id, signal.session_date, day):
            return TradeOutcome(entry, TradeStatus.UNKNOWN, tuple(exits))
        if leave or bar.low <= stop:
            exits.append(_part(day, held, bar.open if leave else min(bar.open, stop)))
            return _closed(entry, exits, entered, risk)
        if number == sale:
            exits.append(_part(day, fraction, bar.close))
            with _policy():
                held, stop = held - fraction, entered
        if number >= sale:
            if index + 1 < window:
                raise ContractError(f"the sessions must cover the {window} closes ending {day}")
            averaged = ordered[index + 1 - window : index + 1]
            closes = [raw.get(s.open_at) for s in averaged]
            oldest = averaged[0].session_date
            if None in closes or _split(actions, signal.instrument_id, oldest, day):
                return TradeOutcome(entry, TradeStatus.UNKNOWN, tuple(exits))
            average = simple_moving_average([c.close for c in closes if c is not None])
            leave = average is not None and bar.close < quantize_contract_value(average)
    raise ContractError(f"the sessions must cover the session after {last_session}")


def _part(day: date, fraction: Decimal, price: Decimal) -> TradeExit:
    return TradeExit(day, quantize_contract_value(fraction), quantize_contract_value(price))


def _closed(
    entry: EntrySession, exits: Sequence[TradeExit], entered: Decimal, risk: Decimal
) -> TradeOutcome:
    """The result, `Σ fraction × (exit − entry) / risk`, quantized once after the sum."""
    with _policy():
        result = sum((e.fraction * (e.price - entered) for e in exits), Decimal(0)) / risk
    return TradeOutcome(entry, TradeStatus.CLOSED, tuple(exits), quantize_contract_value(result))


def _entry_session(signal: Signal, day: date, bar: BarRevision) -> EntrySession:
    """A high above `P` enters at `P`, or at the open above it however wide the gap (a buy stop
    resting from the evening fills there); a low at or below `S` then stops it at `S`, since a
    daily bar cannot show which of the two came first."""
    if bar.high <= signal.trigger:
        return EntrySession(signal, day, EntryStatus.NOT_TRIGGERED)
    entry = max(bar.open, signal.trigger)
    with _policy():
        risk = entry - signal.stop
    entered = EntrySession(
        signal,
        day,
        EntryStatus.ENTERED,
        entry_price=quantize_contract_value(entry),
        risk=quantize_contract_value(risk),
    )
    if bar.low > signal.stop:
        return entered
    with _policy():
        result = (signal.stop - entry) / risk
    return replace(
        entered,
        status=EntryStatus.STOPPED,
        exit_price=quantize_contract_value(signal.stop),
        result=quantize_contract_value(result),
    )


def _level(value: CanonicalValue, rank: int, name: str) -> Decimal:
    if not isinstance(value, str):
        raise ContractError(f"the watchlist's row {rank}'s {name} is missing")
    try:
        return require_contract_decimals(name, to_policy_decimal(MarketDecimalText(value)))
    except (ContractError, NumericPolicyError) as error:
        raise ContractError(f"the watchlist's row {rank}'s {name}: {error}") from None


@contextmanager
def _policy() -> Iterator[None]:
    """decimal-v1 for one step, a trapped signal raised as `NumericPolicyError`."""
    with numeric_localcontext():
        try:
            yield
        except DecimalException as failure:
            raise NumericPolicyError(f"decimal-v1 rejects a trade step: {failure!r}") from None
