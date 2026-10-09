"""Independent reference for point-in-time revision selection on the SYN-A2 19:59 pair.

The #1/#2 review (issue #11, item 15) reproduced that `swing ingest` loads inputs in manifest
order, so the open snapshot of SYN-A2's 2026-08-28T19:59:00Z minute carries the higher
`bar_revision_id` (12568) than the closed bar (12567): "newest by id" is the snapshot. The
engine has no id and must never take an id, insertion or list position as recency:
`series.select_bars` keeps, per logical key, the closed `ok` revision with the latest
`ready_at` not after the cutoff, ties by `received_at` then `content_hash`. Expected values
are the fixture's CSV texts (closed: received 20:00:05Z, ready 20:01:00Z, volume 2000;
snapshot: received and ready 19:59:30Z, volume 900, `is_closed=false`), the generator's last
half hour of SYN-A2 (110.55/110.75/110.50/110.70, 30 x 2000) and shell `sha256sum` results
over the two hand-written 98-byte content-hash documents (worklog 2026-09-13). Nothing here
derives an expectation from the module under test.

The next section pins the comparison edges of the other two public checks of `series.py`, each
with a value exactly on the edge and the direction taken from the quoted words:
`validate_sessions` refuses a repeated session date ("strictly ascending"), accepts a session
that opens at the instant the previous one closes ("must not overlap"; a session is `[open,
close)`) and refuses a session whose close equals its open ("an open strictly before its
close", `contracts.make_market_session`); `window` refuses the length 0 ("a window needs a
positive length").

The last section pins the rule the ADR "Pre-feed decision round" (2026-09-30) fixed and issue
#20 implements: two competing revisions of one logical key that are equal on `ready_at`,
`received_at` and `content_hash` and differ in `interval_end`, the one field of a closed `ok`
revision that the hash does not cover and the database compares on a re-delivery, are refused
with a `ContractError` naming the key, in either list order and beside any third revision. An
exact copy, or one differing only in the receipt metadata `raw_object_hash` and
`provider_available_at`, is not refused and never replaces the revision already selected; a
pair whose order keys differ is decided by them as before. The hand key is (`HAND`, `hand`,
one minute, 2026-08-28T13:30Z, raw), every price 50.30 and the volume 100; the content hash is
the shell `sha256sum` of the hand document written beside it (worklog 2026-09-30).
"""

import hashlib
import itertools
import json
import re
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from swing.calculation.aggregation import interval_bars_from_minutes
from swing.calculation.contracts import ContractError, make_bar_key, make_bar_revision
from swing.calculation.funnel import DailyInputs, RunIdentity, evaluate_daily
from swing.calculation.numeric import MarketDecimalText
from swing.calculation.reasons import ReasonCode, ReclaimState, StageStatus
from swing.calculation.reclaim import evaluate_reclaim
from swing.calculation.series import (
    SelectedBars,
    select_bars,
    select_daily_bars,
    validate_sessions,
    window,
)
from swing.calculation.sessions import closed_intervals, session_on
from swing.calculation.types import (
    BarRevision,
    CandidateSnapshot,
    PriceBasis,
    QualityStatus,
    ReclaimInputs,
    SessionWindow,
    Timeframe,
)
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.market_data import (
    parse_bar_file,
    parse_corporate_actions_file,
    parse_instrument_file,
    parse_sector_membership_file,
    parse_session_file,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "demo"
FEED = "fixture"
KEY = ("SYN-A2", PriceBasis.RAW)
MINUTE_START = datetime(2026, 8, 28, 19, 59, tzinfo=UTC)
LAST_INTERVAL_START = "2026-08-28T19:30:00.000000Z"
DAILY_AS_OF = datetime(2026, 8, 27, 20, 5, tzinfo=UTC)
BEFORE_READY = datetime(2026, 8, 28, 19, 59, 45, tzinfo=UTC)  # the snapshot is "ready" already
LAST_SECOND_BEFORE_READY = datetime(2026, 8, 28, 20, 0, 59, tzinfo=UTC)
AT_READY = datetime(2026, 8, 28, 20, 1, tzinfo=UTC)
AFTER_SESSION = datetime(2026, 8, 28, 20, 5, tzinfo=UTC)
# sha256sum over {"close":"110.70","high":"110.70","is_closed":true,"low":"110.70",
# "open":"110.70","volume":"2000"} and the same with is_closed false and volume "900".
CLOSED_HASH = "00ce26f8c8532bea40fb12573bd0a8478e45fc2a90a125f9f19c12f46a749819"
SNAPSHOT_HASH = "5ae3bced16ef1598f1d5d9087b9da8a7fd65a6101dfbad5d4ceb35a5e968ff03"
SESSIONS = parse_session_file((FIXTURE_DIR / "sessions.csv").read_bytes())
RUN = RunIdentity(
    calculation_run_id="run-selection-0001",
    dataset_manifest_hash="b0a59cd6" + "0" * 56,
    created_at=datetime(2026, 8, 28, 20, 6, tzinfo=UTC),
)


def _read_bars(relative: str) -> tuple[BarRevision, ...]:
    data = (FIXTURE_DIR / relative).read_bytes()
    return parse_bar_file(data, feed=FEED, raw_object_hash=hashlib.sha256(data).hexdigest())


def _closed_minutes() -> tuple[BarRevision, ...]:
    return _read_bars("bars/minute/SYN-A2.2026-08-28.csv")


def _snapshot() -> BarRevision:
    (snapshot,) = _read_bars("bars/minute/SYN-A2.2026-08-28.open-snapshot.csv")
    return snapshot


@pytest.fixture(scope="module")
def snapshot_daily() -> CandidateSnapshot:
    manifest = json.loads((FIXTURE_DIR / "manifest.json").read_text(encoding="utf-8"))
    sectors = manifest["fixture"]["sectors"]
    daily: list[BarRevision] = []
    for path in sorted((FIXTURE_DIR / "bars" / "daily").glob("*.csv")):
        daily.extend(_read_bars(f"bars/daily/{path.name}"))
    inputs = DailyInputs(
        instruments=parse_instrument_file(
            (FIXTURE_DIR / "instruments/instruments.csv").read_bytes()
        ),
        sector_memberships=parse_sector_membership_file(
            (FIXTURE_DIR / "instruments/sector_membership.csv").read_bytes()
        ),
        sector_proxies={name: item["proxy"] for name, item in sectors.items()},
        benchmark_instrument_id=manifest["fixture"]["benchmark"],
        sessions=SESSIONS,
        bars=tuple(daily),
        corporate_actions=parse_corporate_actions_file(
            (FIXTURE_DIR / "corporate_actions.csv").read_bytes()
        ),
        feed=FEED,
    )
    setup = load_setup_file(ROOT / "setups" / "base_reclaim_v1.json", schema_dir=ROOT / "schemas")
    return evaluate_daily(inputs, setup, as_of=DAILY_AS_OF, run=RUN)


def test_the_open_snapshot_listed_last_never_beats_the_closed_revision(
    snapshot_daily: CandidateSnapshot,
) -> None:
    closed_minutes = _closed_minutes()
    snapshot = _snapshot()
    (closed,) = [bar for bar in closed_minutes if bar.key.interval_start == MINUTE_START]
    # The pair as the fixture text states it: the snapshot is open, received and ready earlier.
    assert closed.key == snapshot.key and closed.content_hash == CLOSED_HASH
    assert snapshot.content_hash == SNAPSHOT_HASH and snapshot.is_closed is False
    assert (closed.received_at, closed.ready_at) == (
        datetime(2026, 8, 28, 20, 0, 5, tzinfo=UTC),
        AT_READY,
    )
    assert (
        snapshot.received_at == snapshot.ready_at == datetime(2026, 8, 28, 19, 59, 30, tzinfo=UTC)
    )
    assert (closed.volume, snapshot.volume) == (Decimal("2000"), Decimal("900"))

    # Selection: the closed revision wins in either list order, the snapshot never.
    for pair in ((closed, snapshot), (snapshot, closed)):
        for cutoff in (AT_READY, AFTER_SESSION):
            chosen = select_bars(pair, as_of=cutoff, feed=FEED, timeframe=Timeframe.MINUTE)
            assert chosen == {KEY: {MINUTE_START: closed}}
            assert chosen[KEY][MINUTE_START].content_hash == CLOSED_HASH
        for cutoff in (BEFORE_READY, LAST_SECOND_BEFORE_READY):
            assert select_bars(pair, as_of=cutoff, feed=FEED, timeframe=Timeframe.MINUTE) == {}

    # Aggregation: the last half hour exists only from the closed revision's readiness on.
    session = session_on(SESSIONS, date(2026, 8, 28))
    assert session is not None
    intervals = closed_intervals(session)
    for minutes in (closed_minutes + (snapshot,), (snapshot, *closed_minutes)):
        # the composition `reclaim.evaluate_reclaim` performs for each row, here at the given
        # cutoff where reclaim uses the row's `known_at` (issue #28)
        early = select_bars(minutes, as_of=BEFORE_READY, feed=FEED, timeframe=Timeframe.MINUTE)
        pending = interval_bars_from_minutes(early.get(KEY, {}), intervals, as_of=BEFORE_READY)
        assert pending[12] is None and pending[11] is not None
        late = select_bars(minutes, as_of=AFTER_SESSION, feed=FEED, timeframe=Timeframe.MINUTE)
        ready = interval_bars_from_minutes(late.get(KEY, {}), intervals, as_of=AFTER_SESSION)
        last = ready[12]
        assert last is not None
        assert (str(last.open), str(last.high), str(last.low), str(last.close)) == (
            "110.55",
            "110.75",
            "110.50",
            "110.70",
        )
        assert last.volume == Decimal("60000") and last.minute_count == 30
        assert last.closing_revision_hash == CLOSED_HASH != SNAPSHOT_HASH
        assert (last.received_at, last.ready_at) == (
            datetime(2026, 8, 28, 20, 0, 5, tzinfo=UTC),
            AT_READY,
        )

    # Stage 6: UNKNOWN naming the last interval before 20:01:00Z, EXPIRED after the session.
    inputs = ReclaimInputs(
        snapshot=snapshot_daily,
        sessions=SESSIONS,
        bars=closed_minutes + (snapshot,),
        corporate_actions=(),
        feed=FEED,
        price_basis=PriceBasis.RAW,
    )
    before = evaluate_reclaim(inputs, as_of=BEFORE_READY, run=RUN)
    (row,) = [e for e in before.evaluations if e.instrument_id == "SYN-A2"]
    assert (row.state, row.status, row.reason_code) == (
        ReclaimState.ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.INTERVAL_PENDING,
    )
    assert row.missing == (LAST_INTERVAL_START,)
    assert (row.intervals_expected, row.intervals_available, row.events) == (13, 12, ())
    after = evaluate_reclaim(inputs, as_of=AFTER_SESSION, run=RUN)
    (row,) = [e for e in after.evaluations if e.instrument_id == "SYN-A2"]
    assert (row.state, row.status, row.reason_code) == (
        ReclaimState.EXPIRED,
        StageStatus.FAIL,
        ReasonCode.SESSION_ENDED,
    )
    assert (row.intervals_available, len(row.bars), row.events) == (13, 13, ())
    assert str(row.bars[12].close) == "110.70"


# --- the session list and the window: the edges of `validate_sessions` and `window` ---------

MICROSECOND = timedelta(microseconds=1)
THURSDAY, FRIDAY = date(2026, 8, 27), date(2026, 8, 28)
MIDNIGHT = datetime(2026, 8, 28, 0, 0, tzinfo=UTC)  # the instant between the two dates


def test_a_repeated_session_date_is_refused() -> None:
    # "sessions must be strictly ascending by session_date": a date equal to the previous one
    # does not ascend. The two windows share the date and nothing else (13:30-16:00Z, then
    # 17:00-20:00Z), so neither the overlap rule nor the open-before-close rule can refuse them.
    morning = SessionWindow(
        FRIDAY, datetime(2026, 8, 28, 13, 30, tzinfo=UTC), datetime(2026, 8, 28, 16, tzinfo=UTC)
    )
    afternoon = SessionWindow(
        FRIDAY, datetime(2026, 8, 28, 17, tzinfo=UTC), datetime(2026, 8, 28, 20, tzinfo=UTC)
    )
    with pytest.raises(ContractError, match="strictly ascending by session_date"):
        validate_sessions((morning, afternoon))


def test_a_session_opening_at_the_previous_close_does_not_overlap_it() -> None:
    # "sessions must not overlap": a session is `[open_at, close_at)` (`sessions.Interval` is
    # "`[start, end)`" and a bar starting at `close_at` lies after the session), so the close
    # instant belongs to no session and a session opening exactly there shares no instant with
    # the previous one. One microsecond earlier it does.
    thursday = SessionWindow(THURSDAY, MIDNIGHT - timedelta(days=1), MIDNIGHT)
    friday = SessionWindow(FRIDAY, MIDNIGHT, MIDNIGHT + timedelta(days=1))
    assert validate_sessions((thursday, friday)) == (thursday, friday)
    early = SessionWindow(FRIDAY, MIDNIGHT - MICROSECOND, MIDNIGHT + timedelta(days=1))
    with pytest.raises(ContractError, match="sessions must not overlap"):
        validate_sessions((thursday, early))


def test_a_session_closing_at_its_open_is_refused() -> None:
    # The session contract (`contracts.make_market_session`): "every other kind has an open
    # strictly before its close", refused as "close_at must be after open_at"; the schema holds
    # the same rule (`market_session_shape`: `close_at > open_at`). A close equal to the open is
    # not after it; one microsecond later it is.
    opening = datetime(2026, 8, 28, 13, 30, tzinfo=UTC)
    with pytest.raises(ContractError, match="session 2026-08-28 closes before it opens"):
        validate_sessions((SessionWindow(FRIDAY, opening, opening),))
    shortest = SessionWindow(FRIDAY, opening, opening + MICROSECOND)
    assert validate_sessions((shortest,)) == (shortest,)


def test_a_window_of_length_zero_is_refused() -> None:
    # "a window needs a positive length": 0 is not positive. Read as a slice, `series[-0:]` is
    # the whole series (measured 2026-09-27: `(1, 2)[-0:] == (1, 2)`), never "no bar", so the
    # refusal is the only answer that invents nothing. Length 1 is the smallest window: the
    # last bar.
    bar = _snapshot()
    for series in ((), (bar,)):
        with pytest.raises(ContractError, match="a window needs a positive length"):
            window(series, 0)
    assert window((bar,), 1) == (bar,)


# --- the full tie: two revisions equal on the order keys that differ in interval_end ---------

TIE_START = datetime(2026, 8, 28, 13, 30, tzinfo=UTC)
TIE_RECEIVED = datetime(2026, 8, 28, 13, 31, 5, tzinfo=UTC)
TIE_READY = datetime(2026, 8, 28, 13, 32, tzinfo=UTC)
TIE_CUTOFF = datetime(2026, 8, 28, 16, 5, tzinfo=UTC)
TIE_KEY = ("HAND", PriceBasis.RAW)
TIE_KEY_TEXT = "HAND|hand|1m|2026-08-28T13:30:00.000000Z|raw"
DAILY_TIE_KEY_TEXT = "HAND|hand|1d|2026-08-28T13:30:00.000000Z|raw"
# sha256sum over {"close":"50.30","high":"50.30","is_closed":true,"low":"50.30","open":"50.30",
# "volume":"100"}: the content hash covers no interval_end, so `a` and `b` below share it.
TIE_HASH = "1c4c67514c71c38b42b4ab3096dd327bc632b9007b74957001afeabd333c88a6"
ONE_MINUTE_END = TIE_START + timedelta(minutes=1)
TWO_MINUTE_END = TIE_START + timedelta(minutes=2)


def _tie_revision(
    interval_end: datetime,
    *,
    timeframe: Timeframe = Timeframe.MINUTE,
    feed: str = "hand",
    is_closed: bool = True,
    received_at: datetime = TIE_RECEIVED,
    ready_at: datetime = TIE_READY,
    close: str = "50.30",
) -> BarRevision:
    """One revision of the hand key; every price is the close and the volume is 100."""
    key = make_bar_key(
        instrument_id="HAND",
        feed=feed,
        timeframe=timeframe,
        interval_start=TIE_START,
        price_basis=PriceBasis.RAW,
    )
    return make_bar_revision(
        key,
        interval_end=interval_end,
        open_text=MarketDecimalText(close),
        high_text=MarketDecimalText(close),
        low_text=MarketDecimalText(close),
        close_text=MarketDecimalText(close),
        volume_text=MarketDecimalText("100"),
        is_closed=is_closed,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=received_at,
        ready_at=ready_at,
        raw_object_hash="0" * 64,
    )


def _select_tie(bars: Sequence[BarRevision], *, as_of: datetime = TIE_CUTOFF) -> SelectedBars:
    return select_bars(bars, as_of=as_of, feed="hand", timeframe=Timeframe.MINUTE)


def test_a_full_tie_of_two_revisions_that_differ_in_interval_end_is_refused() -> None:
    # ADR "Pre-feed decision round", "A full tie of two revisions is refused": equal on
    # ready_at, received_at and content_hash and different in interval_end, the pair is "a
    # contract violation: `series.select_bars` raises a `ContractError` that names the key".
    # Both ends satisfy the revision contract (ready 13:32:00Z is not before either end) and
    # the hash covers no end, so nothing but the order keys could tell the two apart.
    a, b = _tie_revision(ONE_MINUTE_END), _tie_revision(TWO_MINUTE_END)
    assert a.content_hash == b.content_hash == TIE_HASH
    assert (a.ready_at, a.received_at) == (b.ready_at, b.received_at)
    for order in ((a, b), (b, a)):
        with pytest.raises(ContractError, match=re.escape(TIE_KEY_TEXT)):
            _select_tie(order)


def test_an_exact_copy_of_a_revision_is_not_refused() -> None:
    # The same bullet: "an exact copy is not refused". Design 02 "Bar identity and content
    # hashes": re-receiving the same content creates no new revision, so the copy changes
    # nothing about the selection.
    a = _tie_revision(ONE_MINUTE_END)
    assert _select_tie((a, a)) == _select_tie((a,)) == {TIE_KEY: {TIE_START: a}}


def test_receipt_metadata_makes_no_conflict_and_never_replaces_the_selected_revision() -> None:
    # The same bullet: "The receipt metadata (`raw_object_hash`, `provider_available_at`)
    # makes no conflict, as in the database". `database.py` calls those columns
    # first-observation metadata and leaves the stored row as it is on a re-delivery
    # (`ON CONFLICT ... DO NOTHING`), so the revision selected first keeps its place and a
    # copy is never promoted over it; the owner's decision 1 of issue #20 named this pin as
    # its consequence, and it is the one case that kills the `>=` flip of the winner
    # comparison, the 2026-09-27 survivor. No computed value reads either field; this pins
    # which object the selection hands back.
    a = _tie_revision(ONE_MINUTE_END)
    for copy in (
        replace(a, raw_object_hash="1" * 64),
        replace(a, provider_available_at=TIE_START + timedelta(seconds=30)),
    ):
        assert copy.content_hash == a.content_hash and copy != a
        for first, second in ((a, copy), (copy, a)):
            assert _select_tie((first, second))[TIE_KEY][TIE_START] is first


def test_a_revision_ready_later_with_another_interval_end_is_selected_not_refused() -> None:
    # The order keys decide when they differ: "the latest `ready_at` not after `as_of` (ties
    # by `received_at`, then `content_hash`)" (`series.py`). The decision covers the tie only
    # and the round of issue #20 left this pair accepted (open point 2). One microsecond is
    # the utc-v1 quantum, so this is the nearest pair that is no tie.
    a = _tie_revision(ONE_MINUTE_END)
    later = _tie_revision(TWO_MINUTE_END, ready_at=TIE_READY + MICROSECOND)
    assert later.content_hash == a.content_hash
    for order in ((a, later), (later, a)):
        assert _select_tie(order) == {TIE_KEY: {TIE_START: later}}


def test_the_daily_tie_is_refused_through_select_daily_bars() -> None:
    # `select_daily_bars` is "`select_bars` with `Timeframe.DAY`" (#3), and the ADR bullet's
    # consequence: "`select_bars` is the one place, because every daily and minute selection
    # passes through it".
    a = _tie_revision(ONE_MINUTE_END, timeframe=Timeframe.DAY)
    b = _tie_revision(TWO_MINUTE_END, timeframe=Timeframe.DAY)
    assert a.content_hash == b.content_hash == TIE_HASH
    for order in ((a, b), (b, a)):
        with pytest.raises(ContractError, match=re.escape(DAILY_TIE_KEY_TEXT)):
            select_daily_bars(order, as_of=TIE_CUTOFF, feed="hand")


def test_a_pair_that_never_competes_is_not_refused() -> None:
    # `select_bars` selects "closed, `ok`, ready-at-or-before-`as_of` revisions of one feed
    # and timeframe"; a pair outside that set competes for nothing, so its tie violates no
    # contract (issue #20, R6): both ready after the cutoff, both of another feed, both open.
    a, b = _tie_revision(ONE_MINUTE_END), _tie_revision(TWO_MINUTE_END)
    assert _select_tie((a, b), as_of=TIE_READY - MICROSECOND) == {}
    other = (
        _tie_revision(ONE_MINUTE_END, feed="other"),
        _tie_revision(TWO_MINUTE_END, feed="other"),
    )
    assert _select_tie(other) == {}
    still_open = (
        _tie_revision(ONE_MINUTE_END, is_closed=False),
        _tie_revision(TWO_MINUTE_END, is_closed=False),
    )
    assert still_open[0].content_hash == still_open[1].content_hash
    assert _select_tie(still_open) == {}


def test_revisions_of_different_logical_keys_never_tie() -> None:
    # The rule speaks of "two revisions of one logical key" (the ADR bullet). A revision of
    # another instrument, price basis or interval start with the same order keys and another
    # end is a different bar that competes with `a` for nothing, so both are selected and
    # nothing is refused (the built-in review of 2026-09-30: the guard is scoped per key).
    a = _tie_revision(ONE_MINUTE_END)
    for other in (
        replace(a, key=replace(a.key, instrument_id="OTHER"), interval_end=TWO_MINUTE_END),
        replace(
            a,
            key=replace(a.key, price_basis=PriceBasis.SPLIT_ADJUSTED),
            interval_end=TWO_MINUTE_END,
        ),
        replace(a, key=replace(a.key, interval_start=ONE_MINUTE_END), interval_end=TWO_MINUTE_END),
    ):
        assert (other.ready_at, other.received_at, other.content_hash) == (
            a.ready_at,
            a.received_at,
            a.content_hash,
        )
        assert other.interval_end != a.interval_end
        bucket = (other.key.instrument_id, other.key.price_basis)
        for order in ((a, other), (other, a)):
            selected = _select_tie(order)
            assert selected[TIE_KEY][TIE_START] is a
            assert selected[bucket][other.key.interval_start] is other


def test_the_refusal_is_independent_of_list_order_and_of_a_third_revision() -> None:
    # Owner round of issue #20, decision 1: every tied conflicting pair among the competing
    # revisions is refused, whether or not a later revision inside the cutoff supersedes it,
    # as the database would have refused the pair at ingestion. All six orders of `a`, `b` and
    # a third revision raise, whether that revision wins (a corrected close 50.31, received
    # 13:32:05Z, ready 13:33:00Z) or loses (ready 13:31:30Z); without the tie the third
    # revision is selected or not by the order keys alone.
    a, b = _tie_revision(ONE_MINUTE_END), _tie_revision(TWO_MINUTE_END)
    wins = _tie_revision(
        ONE_MINUTE_END,
        close="50.31",
        received_at=TIE_START + timedelta(minutes=2, seconds=5),
        ready_at=TIE_START + timedelta(minutes=3),
    )
    loses = _tie_revision(ONE_MINUTE_END, ready_at=TIE_START + timedelta(minutes=1, seconds=30))
    assert _select_tie((a, wins)) == {TIE_KEY: {TIE_START: wins}}
    assert _select_tie((a, loses)) == {TIE_KEY: {TIE_START: a}}
    for third in (wins, loses):
        for order in itertools.permutations((a, b, third)):
            with pytest.raises(ContractError, match=re.escape(TIE_KEY_TEXT)):
                _select_tie(order)
