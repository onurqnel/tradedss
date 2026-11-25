"""The simulated trade of a `momentum_breakout` signal on stored bars: no order, fill or account.

A run at `d` freezes each signal's trigger `P` and stop `S`; the session after `d`, read from a
later dataset, says whether the stock traded through `P`. Bars are raw: `P` and `S` are in `d`'s
share unit, and so is a raw bar until a split. No clock, file or network.
"""

import bisect
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, DecimalException
from enum import StrEnum
from typing import final

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_V3_CONTRACT_VERSION,
    CanonicalValue,
    ContractError,
    require_contract_decimals,
)
from swing.calculation.numeric import (
    MarketDecimalText,
    NumericPolicyError,
    numeric_localcontext,
    quantize_contract_value,
    to_policy_decimal,
)
from swing.calculation.series import SelectedBars, validate_sessions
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
        split = any(
            action.instrument_id == signal.instrument_id
            and action.action_type is CorporateActionType.SPLIT
            and signal.session_date < action.effective_date <= day
            for action in actions
        )
        if bar is None or split:
            entries.append(EntrySession(signal, day, EntryStatus.UNKNOWN))
        else:
            entries.append(_entry_session(signal, day, bar))
    return tuple(entries)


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
