"""The track record: one canonical `track-record-v1` entry per evening and setup version, each
holding the sha256 of the entry before it in its setup's chain, whatever that entry's version, so
that a later change to one shows; and the check of a chain. No clock, file or network.

An entry names its run (`d`, the setup, its version and definition hash, the result hash), the
evening's signals and the outcome of every signal the entry before it follows: that entry's own
signals and each outcome it states that is not final. A closed or not-triggered outcome is
final, so stated once; an open, pending or unknown one is stated again every evening. The
chain's order is the session, then the version's name as text, so `v10` comes before `v2`. An
entry's RFC 3161 time stamp token, kept beside it under the same name, shows that the entry
existed at the token's time, which the chain alone cannot: the secret key could relink it.
"""

import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Final, final

from swing.calculation.contracts import (
    CanonicalValue,
    ContractError,
    canonical_json_bytes,
    sha256_hex,
)
from swing.calculation.numeric import (
    MarketDecimalText,
    NumericPolicyError,
    canonical_numeric_text,
    to_policy_decimal,
)
from swing.calculation.session_calendar import SessionCalendar, session_windows
from swing.calculation.timebase import canonical_instant_text
from swing.calculation.timestamp import read_token
from swing.calculation.trade import Signal, TradeOutcome, TradeStatus, signals_from_document

TRACK_RECORD_VERSION: Final = "track-record-v1"
FINAL_STATUSES: Final = frozenset({TradeStatus.CLOSED, TradeStatus.NOT_TRIGGERED})
_ENTRY_KEYS: Final = frozenset(
    {
        "outcomes",
        "previous_entry_hash",
        "result_hash",
        "session_date",
        "setup_definition_hash",
        "setup_id",
        "setup_version",
        "signals",
        "track_record_version",
    }
)
_SIGNAL_KEYS: Final = frozenset({"instrument_id", "rank", "stop", "trigger"})
_FOLLOWED_KEYS: Final = _SIGNAL_KEYS | {"session_date", "setup_version"}
_OUTCOME_KEYS: Final = frozenset({"entry_price", "exits", "result", "signal", "status"})
_EXIT_KEYS: Final = frozenset({"fraction", "price", "session_date"})
# the setup file's patterns (schemas/setup.schema.json)
_SETUP_ID: Final = re.compile(r"[a-z][a-z0-9_]*")
_SETUP_VERSION: Final = re.compile(r"v[1-9][0-9]*")
_SHA256: Final = re.compile(r"[0-9a-f]{64}")
_DATE: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


@final
@dataclass(frozen=True, slots=True)
class FollowedSignal:
    """A signal whose outcome the next entry states, with the version that gave it."""

    setup_version: str
    signal: Signal

    @property
    def key(self) -> tuple[date, str, str]:
        """The signal's identity in its chain: its evening, version and instrument."""
        return self.signal.session_date, self.setup_version, self.signal.instrument_id


@final
@dataclass(frozen=True, slots=True)
class TrackEntry:
    """An entry as read from its bytes: what its chain and counts need, and its sha256."""

    entry_hash: str
    session_date: date
    setup_id: str
    setup_version: str
    previous_entry_hash: str | None
    signals: tuple[Signal, ...]
    outcomes: tuple[tuple[FollowedSignal, TradeStatus], ...]

    @property
    def label(self) -> str:
        """The entry's name in a printed line: its setup, session and version, no content."""
        return f"{self.setup_id} {self.session_date.isoformat()} {self.setup_version}"

    @property
    def order(self) -> tuple[date, str]:
        """Its place in the chain: the session, then the version's name as text."""
        return self.session_date, self.setup_version


@final
@dataclass(frozen=True, slots=True)
class ChainCheck:
    """The lines `swing track verify` prints, counts or a name only, and whether the chain
    holds."""

    lines: tuple[str, ...]
    intact: bool


def build_entry(
    result: Mapping[str, CanonicalValue],
    *,
    previous: bytes | None,
    outcomes: Sequence[TradeOutcome],
) -> bytes:
    """The entry of a stored `canonical-output-v3` result, after `previous`, the setup's entry
    before it (None for its first): its run, its signals, and the outcome of each signal
    `followed_signals(previous)` names, given in that order."""
    signals = signals_from_document(result)
    snapshot = result["snapshot"]
    if not isinstance(snapshot, dict):
        raise ContractError("the result holds no snapshot object")
    session = _date(snapshot.get("session_date"), "the result's session date")
    setup_id = _match(snapshot.get("setup_id"), _SETUP_ID, "the result's setup id")
    version = _match(snapshot.get("setup_version"), _SETUP_VERSION, "the result's setup version")
    definition = _match(snapshot.get("setup_definition_hash"), _SHA256, "the definition hash")
    before = None if previous is None else read_entry(previous)
    if before is not None:
        if before.setup_id != setup_id:
            raise ContractError(f"the entry before it is {before.setup_id}'s, not {setup_id}'s")
        if before.order >= (session, version):
            raise ContractError(
                f"{setup_id} {session.isoformat()} {version} does not come after the entry "
                f"before it, {before.label}"
            )
    followed = _followed(before)
    if len(outcomes) != len(followed) or any(
        outcome.entry.signal != signal.signal
        for outcome, signal in zip(outcomes, followed, strict=True)
    ):
        raise ContractError(
            "the outcomes are not those of the signals the entry before it follows, in order"
        )
    document: dict[str, CanonicalValue] = {
        "outcomes": [
            _outcome_document(signal, outcome)
            for signal, outcome in zip(followed, outcomes, strict=True)
        ],
        "previous_entry_hash": None if previous is None else sha256_hex(previous),
        "result_hash": sha256_hex(canonical_json_bytes(result)),
        "session_date": session.isoformat(),
        "setup_definition_hash": definition,
        "setup_id": setup_id,
        "setup_version": version,
        "signals": [_signal_document(signal) for signal in signals],
        "track_record_version": TRACK_RECORD_VERSION,
    }
    data = canonical_json_bytes(document)
    read_entry(data)  # the builder writes only what the reader reads
    return data


def followed_signals(previous: bytes | None) -> tuple[FollowedSignal, ...]:
    """The signals whose outcome the entry after `previous` states, in that order: each
    outcome `previous` states that is not final, then its own signals; none before a setup's
    first entry."""
    return _followed(None if previous is None else read_entry(previous))


def read_entry(data: bytes) -> TrackEntry:
    """An entry from its bytes, refused unless they are one canonical `track-record-v1` JSON
    object; an error names the part, never a value it holds."""
    try:
        document = json.loads(data)
    except ValueError, RecursionError:
        raise ContractError("the bytes are not JSON") from None
    if not isinstance(document, dict) or canonical_json_bytes(document) != data:
        raise ContractError("the bytes are not canonical JSON")
    _keys(document, _ENTRY_KEYS, "the entry")
    if document["track_record_version"] != TRACK_RECORD_VERSION:
        raise ContractError(f"the entry is not {TRACK_RECORD_VERSION}")
    session = _date(document["session_date"], "the session date")
    _match(document["setup_definition_hash"], _SHA256, "the definition hash")
    _match(document["result_hash"], _SHA256, "the result hash")
    previous = document["previous_entry_hash"]
    signals = tuple(
        _signal(row, session, rank, f"signal {rank}")
        for rank, row in enumerate(_list(document["signals"], "the signals"), start=1)
    )
    if len({signal.instrument_id for signal in signals}) != len(signals):
        raise ContractError("an instrument holds two of the signals")
    return TrackEntry(
        entry_hash=sha256_hex(data),
        session_date=session,
        setup_id=_match(document["setup_id"], _SETUP_ID, "the setup id"),
        setup_version=_match(document["setup_version"], _SETUP_VERSION, "the setup version"),
        previous_entry_hash=None if previous is None else _match(previous, _SHA256, "the link"),
        signals=signals,
        outcomes=tuple(
            _stated(outcome, f"outcome {number}")
            for number, outcome in enumerate(_list(document["outcomes"], "the outcomes"), 1)
        ),
    )


def verify_chain(
    setup_id: str,
    stored: Sequence[tuple[str, bytes]],
    calendar: SessionCalendar,
    tokens: Sequence[tuple[str, bytes]],
) -> ChainCheck:
    """The chain of `setup_id`'s entries, each given with the name it is stored under, and the
    time stamp tokens beside them, each under its entry's name with `.tst` for `.json`: intact
    when it holds an entry and each entry reads, sits on a session of the calendar, is held
    once, names the entry before it (the first none), states the outcome of each signal that
    entry follows, in order, as `build_entry` writes it, and has at most one token, which reads
    and stamps the entry's sha256; and when every token sits beside an entry. Else the first
    entry that fails is named, by its setup, session and version, or a file by its name. Intact,
    a line per stamped entry gives the token's time, then a line counts the entries, the
    calendar's sessions between the first and the last that hold none (gaps), the signals, each
    signal's last stated outcome (`unstated` for one with none yet), and the entries with and
    without a token."""
    if not stored:
        return ChainCheck(("no entries",), False)
    beside: dict[str, tuple[str, bytes]] = {}
    for name, data in sorted(tokens):
        if _stem(name) in beside:
            return _broken(f"{name}: a second time stamp beside one entry")
        beside[_stem(name)] = (name, data)
    entries: list[TrackEntry] = []
    stems: dict[str, str] = {}
    for name, data in sorted(stored):
        try:
            entry = read_entry(data)
        except ContractError as error:
            return _broken(f"{name}: not a {TRACK_RECORD_VERSION} entry: {error}")
        if entry.setup_id != setup_id:
            return _broken(f"{name}: an entry of {entry.setup_id}, not of {setup_id}")
        entries.append(entry)
        stems[entry.entry_hash] = _stem(name)
    entries.sort(key=lambda entry: entry.order)
    first, last = entries[0].session_date, entries[-1].session_date
    sessions = {window.session_date for window in session_windows(calendar, first, last)}
    by_hash = {entry.entry_hash: entry for entry in entries}
    held: set[tuple[date, str, str]] = set()
    stated: dict[tuple[date, str, str], TradeStatus] = {}
    before: TrackEntry | None = None
    stamped: list[str] = []
    for entry in entries:
        if entry.session_date not in sessions:
            return _broken(
                f"{entry.label}: {entry.session_date} is no session of {calendar.calendar_version}"
            )
        if before is not None and before.label == entry.label:
            return _broken(f"{entry.label}: held twice")
        failure = _link_failure(entry, before, by_hash, entries)
        if failure is not None:
            return _broken(f"{entry.label}: {failure}")
        if tuple(followed for followed, _ in entry.outcomes) != _followed(before):
            return _broken(
                f"{entry.label}: its outcomes are not those of the signals the entry before it "
                "follows, in order"
            )
        token = beside.pop(stems[entry.entry_hash], None)
        if token is not None:
            try:
                stamp = read_token(token[1])
            except ContractError as error:
                return _broken(f"{entry.label}: its time stamp does not read: {error}")
            line = f"{entry.label}: time stamp {canonical_instant_text(stamp.time)}"
            if stamp.imprint.hex() != entry.entry_hash:
                return _broken(f"{line}, imprint mismatch")
            stamped.append(f"{line}, imprint matches")
        for followed, status in entry.outcomes:
            stated[followed.key] = status
        held.update(FollowedSignal(entry.setup_version, s).key for s in entry.signals)
        before = entry
    if beside:
        return _broken(f"{min(name for name, _ in beside.values())}: a time stamp beside no entry")
    counts = Counter(stated.values())
    gaps = len(sessions - {entry.session_date for entry in entries})
    by_status = " ".join(f"{status.value}={counts[status]}" for status in TradeStatus)
    return ChainCheck(
        (
            *stamped,
            f"{setup_id}: entries={len(entries)} first={first.isoformat()} "
            f"last={last.isoformat()} gaps={gaps} signals={len(held)} {by_status} "
            f"unstated={len(held) - len(stated)} stamped={len(stamped)} "
            f"unstamped={len(entries) - len(stamped)}",
        ),
        True,
    )


def _link_failure(
    entry: TrackEntry,
    before: TrackEntry | None,
    by_hash: Mapping[str, TrackEntry],
    entries: Sequence[TrackEntry],
) -> str | None:
    """Why the entry's link fails, or None. A link to no entry here cannot tell a changed entry
    before it from one missing between them, so it names both possibilities."""
    named = entry.previous_entry_hash
    if before is None:
        return None if named is None else "names an entry before it, though it is the first here"
    if named == before.entry_hash:
        return None
    if named is None:
        return f"names no entry before it, while {before.label} comes before it"
    other = by_hash.get(named)
    if other is None:
        return (
            f"names an entry that is not here: {before.label} changed, or an entry between "
            "them is missing"
        )
    twins = [e for e in entries if e is not entry and e.previous_entry_hash == named]
    fork = f": a fork, as {twins[0].label} names it too" if twins else ""
    return f"names {other.label}, not {before.label}, the entry before it{fork}"


def _broken(line: str) -> ChainCheck:
    return ChainCheck((line,), False)


def _stem(name: str) -> str:
    """A stored name without `.gz` and `.json` or `.tst`: an entry's and its token's are one."""
    plain = name.removesuffix(".gz")
    return plain.removesuffix(".json") if plain.endswith(".json") else plain.removesuffix(".tst")


def _followed(entry: TrackEntry | None) -> tuple[FollowedSignal, ...]:
    if entry is None:
        return ()
    open_ones = tuple(signal for signal, status in entry.outcomes if status not in FINAL_STATUSES)
    return open_ones + tuple(FollowedSignal(entry.setup_version, s) for s in entry.signals)


def _signal_document(signal: Signal) -> dict[str, CanonicalValue]:
    return {
        "instrument_id": signal.instrument_id,
        "rank": signal.rank,
        "stop": canonical_numeric_text(signal.stop),
        "trigger": canonical_numeric_text(signal.trigger),
    }


def _outcome_document(followed: FollowedSignal, outcome: TradeOutcome) -> dict[str, CanonicalValue]:
    signal = followed.signal
    return {
        "entry_price": _optional_text(outcome.entry.entry_price),
        "exits": [
            {
                "fraction": canonical_numeric_text(part.fraction),
                "price": canonical_numeric_text(part.price),
                "session_date": part.session_date.isoformat(),
            }
            for part in outcome.exits
        ],
        "result": _optional_text(outcome.result),
        "signal": {
            **_signal_document(signal),
            "session_date": signal.session_date.isoformat(),
            "setup_version": followed.setup_version,
        },
        "status": outcome.status.value,
    }


def _optional_text(value: Decimal | None) -> str | None:
    return None if value is None else canonical_numeric_text(value)


def _signal(value: object, session: date, rank: int, where: str) -> Signal:
    row = _keys(value, _SIGNAL_KEYS, where)
    if type(row["rank"]) is not int or row["rank"] != rank:
        raise ContractError(f"{where} is not ranked {rank}")
    instrument = row["instrument_id"]
    if not isinstance(instrument, str) or not instrument:
        raise ContractError(f"{where}'s instrument id is not text")
    trigger = _decimal(row["trigger"], f"{where}'s trigger")
    stop = _decimal(row["stop"], f"{where}'s stop")
    # checked before `Signal`, whose own refusal names the instrument and the prices
    if stop >= trigger:
        raise ContractError(f"{where}'s stop is not below its trigger")
    return Signal(session, rank, instrument, trigger, stop)


def _stated(value: object, where: str) -> tuple[FollowedSignal, TradeStatus]:
    outcome = _keys(value, _OUTCOME_KEYS, where)
    reference = _keys(outcome["signal"], _FOLLOWED_KEYS, f"{where}'s signal")
    rank = reference["rank"]
    if type(rank) is not int or rank < 1:
        raise ContractError(f"{where}'s signal has no rank")
    session = _date(reference["session_date"], f"{where}'s signal's session")
    version = _match(reference["setup_version"], _SETUP_VERSION, f"{where}'s signal's version")
    signal = _signal({k: reference[k] for k in _SIGNAL_KEYS}, session, rank, f"{where}'s signal")
    status = outcome["status"]
    if not isinstance(status, str) or status not in {s.value for s in TradeStatus}:
        raise ContractError(f"{where}'s status is none of {', '.join(TradeStatus)}")
    state = TradeStatus(status)
    if outcome["entry_price"] is not None:
        _decimal(outcome["entry_price"], f"{where}'s entry price")
    for number, part in enumerate(_list(outcome["exits"], f"{where}'s exits"), start=1):
        exit_part = _keys(part, _EXIT_KEYS, f"{where}'s exit {number}")
        _date(exit_part["session_date"], f"{where}'s exit {number}'s session")
        _decimal(exit_part["fraction"], f"{where}'s exit {number}'s fraction")
        _decimal(exit_part["price"], f"{where}'s exit {number}'s price")
    closed = state is TradeStatus.CLOSED
    if (outcome["result"] is None) == closed:
        raise ContractError(f"{where} holds a result exactly when it is closed, and does not")
    if closed:
        _decimal(outcome["result"], f"{where}'s result")
    return FollowedSignal(version, signal), state


def _keys(value: object, keys: frozenset[str], where: str) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != keys:
        raise ContractError(f"{where} is not an object of the keys {', '.join(sorted(keys))}")
    return value


def _list(value: object, where: str) -> list[object]:
    if not isinstance(value, list):
        raise ContractError(f"{where} are not a list")
    return value


def _match(value: object, pattern: re.Pattern[str], what: str) -> str:
    if not isinstance(value, str) or pattern.fullmatch(value) is None:
        raise ContractError(f"{what} is malformed")
    return value


def _date(value: object, what: str) -> date:
    text = _match(value, _DATE, what)
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ContractError(f"{what} is no date") from None


def _decimal(value: object, what: str) -> Decimal:
    """Eight-decimal text, as `canonical_numeric_text` writes it; the error holds no value."""
    if isinstance(value, str):
        try:
            number = to_policy_decimal(MarketDecimalText(value))
            if canonical_numeric_text(number) == value:
                return number
        except NumericPolicyError, ContractError:
            pass
    raise ContractError(f"{what} is not eight-decimal text")
