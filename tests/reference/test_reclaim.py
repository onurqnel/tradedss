"""Independent references for the stage-6 reclaim state machine and its events (issue #4).

The fixture sequence is the one `fixtures/demo/README.md` documents for 2026-08-28 (SYN-A1
above, neutral, lost, neutral, reclaimed at the fifth close; SYN-A2 first breakout only);
the pivot, boundary and epsilon are the hand values of `test_daily_funnel.py`; the
idempotency key and the lineage hashes are `sha256sum` results over hand-written canonical
documents (worklog 2026-09-13). Hand-built cases use a synthetic setup (P 50.00, epsilon 0.20,
boundary 47.00) on a five-interval session. Nothing here derives an expectation from the
module under test.
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from swing.calculation.contracts import (
    ContractError,
    canonical_json_bytes,
    make_bar_key,
    make_bar_revision,
    make_corporate_action_revision,
)
from swing.calculation.funnel import (
    DailyInputs,
    RunIdentity,
    evaluate_daily,
)
from swing.calculation.numeric import MarketDecimalText
from swing.calculation.reasons import EventKind, ReasonCode, ReclaimState, StageStatus
from swing.calculation.reclaim import evaluate_reclaim, signal_event_key
from swing.calculation.result import (
    EvaluationResult,
    canonical_result_document,
    canonical_result_hash,
    reclaim_evaluation_document,
    reclaim_snapshot_document,
    signal_event_document,
)
from swing.calculation.setup import SetupDefinition
from swing.calculation.types import (
    BarRevision,
    CandidateSnapshot,
    CorporateActionRevision,
    CorporateActionType,
    PriceBasis,
    QualityStatus,
    ReclaimEvaluation,
    ReclaimInputs,
    ReclaimSnapshot,
    SessionWindow,
    SetupInstance,
    Timeframe,
    WatchlistRow,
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
DAILY_AS_OF = datetime(2026, 8, 27, 20, 5, tzinfo=UTC)
RECLAIM_AS_OF = datetime(2026, 8, 28, 20, 5, tzinfo=UTC)
RUN = RunIdentity(
    calculation_run_id="run-test-0001",
    dataset_manifest_hash="b0a59cd6" + "0" * 56,
    created_at=datetime(2026, 8, 27, 20, 6, tzinfo=UTC),
)
SESSIONS = parse_session_file((FIXTURE_DIR / "sessions.csv").read_bytes())
CORPORATE_ACTIONS = parse_corporate_actions_file(
    (FIXTURE_DIR / "corporate_actions.csv").read_bytes()
)

# sha256sum of the hand-written 329-byte canonical key document {"epsilon":"0.17000000",
# "event_kind":"reclaim_observed","expires_at":"2026-08-28T20:00:00.000000Z","instrument_id":
# "SYN-A1","pivot":"100.00000000","setup_as_of":"2026-08-27T20:05:00.000000Z",
# "setup_definition_hash":"ffaaf7a9...ca61","setup_id":"base_reclaim","setup_version":"v1"}
EVENT_KEY = "1aa36508894c7ced2c9ff03f323cad58f9dbf0d0c30a8a01fed8a54d4ecd4a59"
TRIGGER_SOURCE_HASH = "6d7849ad1110f992b488f709752a3411a87290551b390ae3fb983499f6d6a3f3"
TRIGGER_CLOSING_HASH = "03a75093842e3d1f2aab8fa9991be046917dc6c38c9c8be3d65fb39471e928af"
INTERVAL_STARTS = [
    f"2026-08-28T{hour:02d}:{minute:02d}:00.000000Z"
    for hour, minute in (
        (13, 30),
        (14, 0),
        (14, 30),
        (15, 0),
        (15, 30),
        (16, 0),
        (16, 30),
        (17, 0),
        (17, 30),
        (18, 0),
        (18, 30),
        (19, 0),
        (19, 30),
    )
]


def _read_bars(relative: str) -> tuple[BarRevision, ...]:
    data = (FIXTURE_DIR / relative).read_bytes()
    return parse_bar_file(data, feed=FEED, raw_object_hash=hashlib.sha256(data).hexdigest())


def _daily_bars() -> tuple[BarRevision, ...]:
    bars: list[BarRevision] = []
    for path in sorted((FIXTURE_DIR / "bars" / "daily").glob("*.csv")):
        bars.extend(_read_bars(f"bars/daily/{path.name}"))
    return tuple(bars)


def _minute_bars() -> tuple[BarRevision, ...]:
    bars: list[BarRevision] = []
    for path in sorted((FIXTURE_DIR / "bars" / "minute").glob("*.csv")):
        bars.extend(_read_bars(f"bars/minute/{path.name}"))
    return tuple(bars)


@pytest.fixture(scope="module")
def setup() -> SetupDefinition:
    return load_setup_file(ROOT / "setups" / "base_reclaim_v1.json", schema_dir=ROOT / "schemas")


@pytest.fixture(scope="module")
def snapshot(setup: SetupDefinition) -> CandidateSnapshot:
    manifest = json.loads((FIXTURE_DIR / "manifest.json").read_text(encoding="utf-8"))
    sectors = manifest["fixture"]["sectors"]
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
        bars=_daily_bars(),
        corporate_actions=CORPORATE_ACTIONS,
        feed=FEED,
    )
    return evaluate_daily(inputs, setup, as_of=DAILY_AS_OF, run=RUN)


@pytest.fixture(scope="module")
def minutes() -> tuple[BarRevision, ...]:
    return _minute_bars()


def _inputs(
    snapshot: CandidateSnapshot,
    minutes: tuple[BarRevision, ...],
    *,
    corporate_actions: tuple[CorporateActionRevision, ...] | None = CORPORATE_ACTIONS,
    sessions: tuple[SessionWindow, ...] = SESSIONS,
) -> ReclaimInputs:
    return ReclaimInputs(
        snapshot=snapshot,
        sessions=sessions,
        bars=minutes,
        corporate_actions=corporate_actions,
        feed=FEED,
        price_basis=PriceBasis.RAW,
    )


@pytest.fixture(scope="module")
def reclaim(snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]) -> ReclaimSnapshot:
    return evaluate_reclaim(_inputs(snapshot, minutes), as_of=RECLAIM_AS_OF, run=RUN)


def _evaluation(reclaim: ReclaimSnapshot, instrument_id: str) -> ReclaimEvaluation:
    matches = [e for e in reclaim.evaluations if e.instrument_id == instrument_id]
    assert len(matches) == 1, instrument_id
    return matches[0]


def _observed(evaluation: ReclaimEvaluation) -> list[tuple[str, ReclaimState]]:
    return [(str(bar.close), bar.state) for bar in evaluation.bars]


# --- the fixture sequence -----------------------------------------------------------------


def test_syn_a1_reclaims_once_with_the_documented_sequence(
    reclaim: ReclaimSnapshot, setup: SetupDefinition
) -> None:
    a1 = _evaluation(reclaim, "SYN-A1")
    assert (a1.state, a1.status, a1.reason_code, a1.missing) == (
        ReclaimState.RECLAIMED,
        StageStatus.PASS,
        None,
        (),
    )
    assert (a1.rank, a1.intervals_expected, a1.intervals_available) == (1, 13, 13)
    # the first breakout is not a signal and the walk stops at the event: no bar after the
    # reclaim is recorded and none emits a second event. 100.17 (P + epsilon) arrives while
    # ABOVE, which reacts only to the lower edge, and 99.83 (P - epsilon) while LOST, which
    # reacts only to the upper edge, so these two bars decide no transition edge; the edges
    # are pinned by `test_closes_on_the_band_edges_never_move_the_state` (WAIT_ABOVE) and
    # `test_a_close_on_a_band_edge_leaves_above_and_lost_unchanged` (ABOVE, LOST)
    assert _observed(a1) == [
        ("100.40", ReclaimState.ABOVE),
        ("100.17", ReclaimState.ABOVE),
        ("99.70", ReclaimState.LOST),
        ("99.83", ReclaimState.LOST),
        ("100.50", ReclaimState.RECLAIMED),
    ]
    assert len(a1.events) == 1
    event = a1.events[0]
    assert event.event_kind is EventKind.RECLAIM_OBSERVED
    assert event.event_kind.value == "reclaim_observed"
    assert event.instrument_id == "SYN-A1"
    assert (event.setup_id, event.setup_version) == ("base_reclaim", "v1")
    assert event.setup_definition_hash == setup.definition_hash
    assert event.setup_as_of == DAILY_AS_OF
    assert event.expires_at == datetime(2026, 8, 28, 20, 0, tzinfo=UTC)
    assert (event.pivot, event.epsilon) == (Decimal("100.00000000"), Decimal("0.17000000"))
    assert event.session_date == date(2026, 8, 28)
    assert event.interval_start == datetime(2026, 8, 28, 15, 30, tzinfo=UTC)
    assert event.interval_end == datetime(2026, 8, 28, 16, 0, tzinfo=UTC)
    assert event.event_time == datetime(2026, 8, 28, 16, 0, tzinfo=UTC)
    assert event.ready_at == datetime(2026, 8, 28, 16, 1, tzinfo=UTC)
    assert event.close == Decimal("100.50")
    assert (event.feed, event.price_basis, event.timeframe) == (
        FEED,
        PriceBasis.RAW,
        Timeframe.THIRTY_MINUTE,
    )
    assert event.bar_source_hash == TRIGGER_SOURCE_HASH
    assert event.closing_revision_hash == TRIGGER_CLOSING_HASH
    assert event.closing_revision_key == make_bar_key(
        instrument_id="SYN-A1",
        feed=FEED,
        timeframe=Timeframe.MINUTE,
        interval_start=datetime(2026, 8, 28, 15, 59, tzinfo=UTC),
        price_basis=PriceBasis.RAW,
    )
    assert event.idempotency_key == EVENT_KEY
    assert event.calculation_run_id == RUN.calculation_run_id
    assert event.setup_instance_id == "run-test-0001:SYN-A1"
    assert reclaim.events == (event,)


def test_syn_a2_breaks_out_once_and_expires_without_an_event(reclaim: ReclaimSnapshot) -> None:
    a2 = _evaluation(reclaim, "SYN-A2")
    assert (a2.state, a2.status, a2.reason_code, a2.missing) == (
        ReclaimState.EXPIRED,
        StageStatus.FAIL,
        ReasonCode.SESSION_ENDED,
        (),
    )
    assert (a2.rank, a2.intervals_expected, a2.intervals_available) == (2, 13, 13)
    observed = _observed(a2)
    assert len(observed) == 13
    # 109.80 lies inside [109.495, 109.905]; 110.00 breaks out; nothing closes below 109.495
    assert observed[0] == ("109.80", ReclaimState.WAIT_ABOVE)
    assert observed[1] == ("110.00", ReclaimState.ABOVE)
    assert {state for _, state in observed[1:]} == {ReclaimState.ABOVE}
    assert a2.events == ()


def test_the_reclaim_snapshot_carries_cutoff_session_and_identity(
    reclaim: ReclaimSnapshot,
) -> None:
    assert reclaim.as_of == RECLAIM_AS_OF
    assert reclaim.session_date == date(2026, 8, 28)
    assert (reclaim.feed, reclaim.price_basis, reclaim.timeframe) == (
        FEED,
        PriceBasis.RAW,
        Timeframe.THIRTY_MINUTE,
    )
    assert reclaim.calculation_run_id == RUN.calculation_run_id
    assert reclaim.created_at == RUN.created_at
    assert [(e.rank, e.instrument_id) for e in reclaim.evaluations] == [
        (1, "SYN-A1"),
        (2, "SYN-A2"),
    ]


# --- cutoff availability -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("as_of", "state", "available", "missing_from"),
    [
        # interval 5 (15:30-16:00) has ended but its last minute is ready only at 16:01:00Z
        (datetime(2026, 8, 28, 15, 59, 59, tzinfo=UTC), ReclaimState.LOST, 4, 4),
        (datetime(2026, 8, 28, 16, 0, 30, tzinfo=UTC), ReclaimState.LOST, 4, 4),
        # before the session opens nothing is available
        (datetime(2026, 8, 28, 13, 0, tzinfo=UTC), ReclaimState.WAIT_ABOVE, 0, 0),
    ],
)
def test_delayed_or_absent_data_cannot_trigger(
    snapshot: CandidateSnapshot,
    minutes: tuple[BarRevision, ...],
    as_of: datetime,
    state: ReclaimState,
    available: int,
    missing_from: int,
) -> None:
    a1 = _evaluation(evaluate_reclaim(_inputs(snapshot, minutes), as_of=as_of, run=RUN), "SYN-A1")
    assert (a1.state, a1.status, a1.reason_code) == (
        state,
        StageStatus.UNKNOWN,
        ReasonCode.INTERVAL_PENDING,
    )
    assert a1.intervals_available == available
    assert list(a1.missing) == INTERVAL_STARTS[missing_from:]
    assert a1.events == ()


def test_the_event_appears_when_the_triggering_bar_becomes_ready(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]
) -> None:
    at_ready = evaluate_reclaim(
        _inputs(snapshot, minutes), as_of=datetime(2026, 8, 28, 16, 1, tzinfo=UTC), run=RUN
    )
    a1 = _evaluation(at_ready, "SYN-A1")
    assert a1.state is ReclaimState.RECLAIMED and a1.status is StageStatus.PASS
    assert a1.intervals_available == 5
    assert len(a1.events) == 1 and a1.events[0].idempotency_key == EVENT_KEY


def test_the_last_interval_is_pending_not_expired_until_it_is_ready(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]
) -> None:
    # the session closed at 20:00:00Z but the 19:30 bar is ready only at 20:01:00Z
    pending = evaluate_reclaim(
        _inputs(snapshot, minutes), as_of=datetime(2026, 8, 28, 20, 0, 30, tzinfo=UTC), run=RUN
    )
    a2 = _evaluation(pending, "SYN-A2")
    assert (a2.state, a2.status, a2.reason_code) == (
        ReclaimState.ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.INTERVAL_PENDING,
    )
    assert a2.intervals_available == 12 and list(a2.missing) == INTERVAL_STARTS[12:]
    ended = evaluate_reclaim(
        _inputs(snapshot, minutes), as_of=datetime(2026, 8, 28, 20, 1, tzinfo=UTC), run=RUN
    )
    assert _evaluation(ended, "SYN-A2").state is ReclaimState.EXPIRED


def test_the_cutoff_cannot_precede_the_snapshot_and_must_be_aware(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]
) -> None:
    with pytest.raises(ContractError):
        evaluate_reclaim(
            _inputs(snapshot, minutes), as_of=datetime(2026, 8, 27, 20, 4, tzinfo=UTC), run=RUN
        )
    with pytest.raises(ValueError):
        evaluate_reclaim(_inputs(snapshot, minutes), as_of=datetime(2026, 8, 28, 20, 5), run=RUN)  # noqa: DTZ001


# --- identity and documents --------------------------------------------------------------


def test_execution_identity_changes_neither_the_key_nor_the_documents(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...], reclaim: ReclaimSnapshot
) -> None:
    other = evaluate_reclaim(
        _inputs(snapshot, minutes),
        as_of=RECLAIM_AS_OF,
        run=RunIdentity(
            calculation_run_id="run-test-0002",
            dataset_manifest_hash=RUN.dataset_manifest_hash,
            created_at=datetime(2026, 9, 1, 9, 0, tzinfo=UTC),
        ),
    )
    assert other.events[0].idempotency_key == reclaim.events[0].idempotency_key == EVENT_KEY
    assert other.events[0].calculation_run_id == "run-test-0002"
    assert signal_event_document(other.events[0]) == signal_event_document(reclaim.events[0])
    assert reclaim_snapshot_document(other) == reclaim_snapshot_document(reclaim)
    text = canonical_json_bytes(reclaim_snapshot_document(reclaim)).decode("ascii")
    assert "run-test-0001" not in text and "2026-08-27T20:06" not in text
    assert "run-test-0001:SYN-A1" not in text


def test_the_event_document_is_the_documented_contract(
    reclaim: ReclaimSnapshot, setup: SetupDefinition
) -> None:
    assert signal_event_document(reclaim.events[0]) == {
        "event_kind": "reclaim_observed",
        "instrument_id": "SYN-A1",
        "setup_id": "base_reclaim",
        "setup_version": "v1",
        "setup_definition_hash": setup.definition_hash,
        "setup_as_of": "2026-08-27T20:05:00.000000Z",
        "expires_at": "2026-08-28T20:00:00.000000Z",
        "pivot": "100.00000000",
        "epsilon": "0.17000000",
        "session_date": "2026-08-28",
        "interval_start": "2026-08-28T15:30:00.000000Z",
        "interval_end": "2026-08-28T16:00:00.000000Z",
        "event_time": "2026-08-28T16:00:00.000000Z",
        "ready_at": "2026-08-28T16:01:00.000000Z",
        "close": "100.50000000",
        "feed": "fixture",
        "price_basis": "raw",
        "timeframe": "30m",
        "bar_source_hash": TRIGGER_SOURCE_HASH,
        "closing_revision": {
            "key": "SYN-A1|fixture|1m|2026-08-28T15:59:00.000000Z|raw",
            "content_hash": TRIGGER_CLOSING_HASH,
        },
        "idempotency_key": EVENT_KEY,
    }


def test_the_canonical_result_wraps_the_snapshot_and_the_reclaim(
    snapshot: CandidateSnapshot, reclaim: ReclaimSnapshot
) -> None:
    result = EvaluationResult(snapshot=snapshot, reclaim=reclaim)
    document = canonical_result_document(result)
    assert set(document) == {"canonical_output_contract_version", "snapshot", "reclaim"}
    assert document["canonical_output_contract_version"] == "canonical-output-v1"
    snapshot_document = document["snapshot"]
    assert isinstance(snapshot_document, dict)
    # the #3 snapshot document is embedded whole: its fourteen keys (README "Daily funnel")
    assert set(snapshot_document) == {
        "as_of",
        "session_date",
        "next_session_date",
        "dataset_manifest_hash",
        "setup_id",
        "setup_version",
        "setup_definition_hash",
        "numeric_policy_version",
        "time_policy_version",
        "sectors",
        "evaluations",
        "stage_counts",
        "watchlist",
        "beyond_limit",
    }
    assert snapshot_document["as_of"] == "2026-08-27T20:05:00.000000Z"
    assert snapshot_document["setup_definition_hash"] == (
        "ffaaf7a90ca06aeadef5a5419fd35a0473fd1f38bf5a129aec0123925908ca61"
    )
    reclaim_document = document["reclaim"]
    assert isinstance(reclaim_document, dict)
    assert set(reclaim_document) == {
        "as_of",
        "session_date",
        "feed",
        "price_basis",
        "timeframe",
        "evaluations",
    }
    assert reclaim_document["as_of"] == "2026-08-28T20:05:00.000000Z"
    assert reclaim_document["session_date"] == "2026-08-28"
    evaluations = reclaim_document["evaluations"]
    assert isinstance(evaluations, list) and len(evaluations) == 2
    first = evaluations[0]
    assert isinstance(first, dict)
    assert (first["instrument_id"], first["state"], first["status"], first["reason_code"]) == (
        "SYN-A1",
        "reclaimed",
        "pass",
        None,
    )
    assert first["intervals"] == {"expected": 13, "available": 13}
    assert first["bars"] == [
        {"interval_start": INTERVAL_STARTS[i], "interval_end": end, "close": close, "state": state}
        for i, (end, close, state) in enumerate(
            (
                ("2026-08-28T14:00:00.000000Z", "100.40000000", "above"),
                ("2026-08-28T14:30:00.000000Z", "100.17000000", "above"),
                ("2026-08-28T15:00:00.000000Z", "99.70000000", "lost"),
                ("2026-08-28T15:30:00.000000Z", "99.83000000", "lost"),
                ("2026-08-28T16:00:00.000000Z", "100.50000000", "reclaimed"),
            )
        )
    ]
    assert len(canonical_result_hash(result)) == 64
    daily_only = canonical_result_document(EvaluationResult(snapshot=snapshot, reclaim=None))
    assert daily_only["reclaim"] is None
    assert canonical_result_hash(EvaluationResult(snapshot=snapshot, reclaim=None)) != (
        canonical_result_hash(result)
    )


# --- missing inputs and splits -----------------------------------------------------------


def test_no_corporate_action_source_cannot_trigger(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]
) -> None:
    blind = evaluate_reclaim(
        _inputs(snapshot, minutes, corporate_actions=None), as_of=RECLAIM_AS_OF, run=RUN
    )
    a1 = _evaluation(blind, "SYN-A1")
    assert (a1.state, a1.status, a1.reason_code) == (
        ReclaimState.WAIT_ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.CORPORATE_ACTIONS_UNKNOWN,
    )
    assert a1.missing == ("corporate_actions",)
    assert a1.bars == () and a1.events == () and blind.events == ()


def _split(
    effective: date, known_at: datetime, instrument_id: str = "SYN-A1"
) -> CorporateActionRevision:
    return make_corporate_action_revision(
        instrument_id=instrument_id,
        action_type=CorporateActionType.SPLIT,
        announced_date=effective - timedelta(days=7),
        effective_date=effective,
        ratio_numerator=2,
        ratio_denominator=1,
        amount_text=None,
        currency="USD",
        known_at=known_at,
        source="hand",
    )


@pytest.mark.parametrize(
    ("action", "state", "status", "reason"),
    [
        # learned intraday, effective on the reclaim session: the pivot's share unit moves
        (
            _split(date(2026, 8, 28), datetime(2026, 8, 28, 12, 0, tzinfo=UTC)),
            ReclaimState.INVALID,
            StageStatus.FAIL,
            ReasonCode.SPLIT_PENDING,
        ),
        # learned after the daily cutoff, effective before it: the frozen levels are unresolved
        (
            _split(date(2026, 8, 20), datetime(2026, 8, 27, 21, 0, tzinfo=UTC)),
            ReclaimState.INVALID,
            StageStatus.FAIL,
            ReasonCode.SPLIT_UNRESOLVED,
        ),
        # learned after the stage-6 cutoff: invisible
        (
            _split(date(2026, 8, 28), datetime(2026, 8, 28, 20, 6, tzinfo=UTC)),
            ReclaimState.RECLAIMED,
            StageStatus.PASS,
            None,
        ),
        # known at the daily cutoff and effective before it: stage 5 checked the series
        (
            _split(date(2026, 8, 20), datetime(2026, 8, 20, 21, 0, tzinfo=UTC)),
            ReclaimState.RECLAIMED,
            StageStatus.PASS,
            None,
        ),
        # a dividend never gates
        (
            make_corporate_action_revision(
                instrument_id="SYN-A1",
                action_type=CorporateActionType.CASH_DIVIDEND,
                announced_date=date(2026, 8, 21),
                effective_date=date(2026, 8, 28),
                ratio_numerator=None,
                ratio_denominator=None,
                amount_text=MarketDecimalText("0.25"),
                currency="USD",
                known_at=datetime(2026, 8, 28, 12, 0, tzinfo=UTC),
                source="hand",
            ),
            ReclaimState.RECLAIMED,
            StageStatus.PASS,
            None,
        ),
        # The edges of `_split_reason`, in the words of its docstring and of the ADR ("Splits
        # at stage 6"): "effective after the setup's session and on or before the reclaim
        # session" is pending; "effective on or before the setup's session but learned only
        # after the daily cutoff" is unresolved; "splits stage 5 already saw are its
        # responsibility". The setup's session is 2026-08-27, the daily cutoff 20:05:00Z.
        # Effective on the setup's own session is not after it, so not pending; known a week
        # before the daily cutoff, stage 5 saw it.
        pytest.param(
            _split(date(2026, 8, 27), datetime(2026, 8, 20, 21, 0, tzinfo=UTC)),
            ReclaimState.RECLAIMED,
            StageStatus.PASS,
            None,
            id="effective-on-the-setup-session-known-before-the-daily-cutoff",
        ),
        # Effective on the setup's own session is "on or before" it; learned at 21:00Z, after
        # the 20:05Z daily cutoff: unresolved, not pending.
        pytest.param(
            _split(date(2026, 8, 27), datetime(2026, 8, 27, 21, 0, tzinfo=UTC)),
            ReclaimState.INVALID,
            StageStatus.FAIL,
            ReasonCode.SPLIT_UNRESOLVED,
            id="effective-on-the-setup-session-learned-after-the-daily-cutoff",
        ),
        # Learned exactly at the daily cutoff is not "after" it: stage 5 checks "every split
        # known at `as_of`" (design 03), so it is stage 5's.
        pytest.param(
            _split(date(2026, 8, 20), DAILY_AS_OF),
            ReclaimState.RECLAIMED,
            StageStatus.PASS,
            None,
            id="learned-exactly-at-the-daily-cutoff",
        ),
        # One microsecond later (20:05:00.000001Z) it was learned after the daily cutoff.
        pytest.param(
            _split(date(2026, 8, 20), DAILY_AS_OF + timedelta(microseconds=1)),
            ReclaimState.INVALID,
            StageStatus.FAIL,
            ReasonCode.SPLIT_UNRESOLVED,
            id="learned-one-microsecond-after-the-daily-cutoff",
        ),
    ],
)
def test_splits_learned_late_invalidate_the_frozen_setup(
    snapshot: CandidateSnapshot,
    minutes: tuple[BarRevision, ...],
    action: CorporateActionRevision,
    state: ReclaimState,
    status: StageStatus,
    reason: ReasonCode | None,
) -> None:
    evaluated = evaluate_reclaim(
        _inputs(snapshot, minutes, corporate_actions=(*CORPORATE_ACTIONS, action)),
        as_of=RECLAIM_AS_OF,
        run=RUN,
    )
    a1 = _evaluation(evaluated, "SYN-A1")
    assert (a1.state, a1.status, a1.reason_code) == (state, status, reason)
    assert (len(a1.events) == 1) == (state is ReclaimState.RECLAIMED)
    if state is ReclaimState.INVALID:
        assert a1.bars == ()


@pytest.mark.parametrize(
    (
        "ready_at",
        "first_cutoff",
        "later_cutoff",
        "state",
        "status",
        "reason",
        "missing",
        "available",
        "later_reclaims",
    ),
    [
        # the 14:03 minute arrives at 15:10Z: at 15:02Z interval 3 (ready 15:01Z) is available
        # while interval 2 is not; the session is not complete, so the hole is pending
        (
            datetime(2026, 8, 28, 15, 10, tzinfo=UTC),
            datetime(2026, 8, 28, 15, 2, tzinfo=UTC),
            RECLAIM_AS_OF,
            ReclaimState.ABOVE,
            StageStatus.UNKNOWN,
            ReasonCode.INTERVAL_PENDING,
            [INTERVAL_STARTS[1], *INTERVAL_STARTS[3:]],
            2,
            True,
        ),
        # the same minute arrives at 20:30Z, after the completeness instant 20:01Z: at 20:05Z
        # the hole is a gap, and the later cutoff reads the same data as of 20:01Z (issue #13;
        # before it, 20:35Z reclaimed under the same key)
        (
            datetime(2026, 8, 28, 20, 30, tzinfo=UTC),
            datetime(2026, 8, 28, 20, 5, tzinfo=UTC),
            datetime(2026, 8, 28, 20, 35, tzinfo=UTC),
            ReclaimState.INVALID,
            StageStatus.FAIL,
            ReasonCode.INTERVAL_MISSING,
            [INTERVAL_STARTS[1]],
            12,
            False,
        ),
    ],
)
def test_a_delayed_minute_is_pending_until_the_session_is_complete_then_a_gap(
    snapshot: CandidateSnapshot,
    minutes: tuple[BarRevision, ...],
    ready_at: datetime,
    first_cutoff: datetime,
    later_cutoff: datetime,
    state: ReclaimState,
    status: StageStatus,
    reason: ReasonCode,
    missing: list[str],
    available: int,
    later_reclaims: bool,
) -> None:
    delayed_start = datetime(2026, 8, 28, 14, 3, tzinfo=UTC)
    # the receipt times move, the values and the content hash do not (ready_at >= interval_end
    # holds, so this is a revision the contract accepts)
    delayed = tuple(
        replace(m, received_at=ready_at, ready_at=ready_at)
        if m.key.instrument_id == "SYN-A1" and m.key.interval_start == delayed_start
        else m
        for m in minutes
    )
    first = _evaluation(
        evaluate_reclaim(_inputs(snapshot, delayed), as_of=first_cutoff, run=RUN), "SYN-A1"
    )
    assert (first.state, first.status, first.reason_code) == (state, status, reason)
    assert list(first.missing) == missing
    assert (first.intervals_expected, first.intervals_available) == (13, available)
    assert _observed(first) == [("100.40", ReclaimState.ABOVE)]
    assert first.events == ()
    later = _evaluation(
        evaluate_reclaim(_inputs(snapshot, delayed), as_of=later_cutoff, run=RUN), "SYN-A1"
    )
    if later_reclaims:
        # the delayed minute is ready before the completeness instant, so it counts
        assert (later.state, later.status) == (ReclaimState.RECLAIMED, StageStatus.PASS)
        assert [event.idempotency_key for event in later.events] == [EVENT_KEY]
    else:
        assert later == first


def test_the_session_list_is_validated_before_stage_6_reads_it(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]
) -> None:
    unordered = (*SESSIONS, SESSIONS[0])
    with pytest.raises(ContractError, match="session"):
        evaluate_reclaim(
            _inputs(snapshot, minutes, sessions=unordered), as_of=RECLAIM_AS_OF, run=RUN
        )


def test_no_session_closing_at_the_expiry_is_unknown(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]
) -> None:
    without_next = tuple(s for s in SESSIONS if s.session_date != date(2026, 8, 28))
    evaluated = evaluate_reclaim(
        _inputs(snapshot, minutes, sessions=without_next), as_of=RECLAIM_AS_OF, run=RUN
    )
    a1 = _evaluation(evaluated, "SYN-A1")
    assert (a1.state, a1.status, a1.reason_code) == (
        ReclaimState.WAIT_ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.SESSION_UNKNOWN,
    )
    assert a1.missing == ("session",)
    assert (a1.intervals_expected, a1.intervals_available) == (0, 0)


# --- hand-built cases --------------------------------------------------------------------


HAND_SESSIONS = (
    SessionWindow(
        session_date=date(2026, 8, 27),
        open_at=datetime(2026, 8, 27, 13, 30, tzinfo=UTC),
        close_at=datetime(2026, 8, 27, 20, 0, tzinfo=UTC),
    ),
    SessionWindow(
        session_date=date(2026, 8, 28),
        open_at=datetime(2026, 8, 28, 13, 30, tzinfo=UTC),
        close_at=datetime(2026, 8, 28, 16, 0, tzinfo=UTC),  # five closed intervals
    ),
)
HAND_EXPIRY = datetime(2026, 8, 28, 16, 0, tzinfo=UTC)


def _hand_snapshot(expires_at: datetime) -> CandidateSnapshot:
    instance = SetupInstance(
        setup_instance_id="run-hand:HAND",
        setup_id="base_reclaim",
        setup_version="v1",
        instrument_id="HAND",
        calculation_run_id="run-hand",
        pivot=Decimal("50.00000000"),
        invalidation_boundary=Decimal("47.00000000"),
        epsilon=Decimal("0.20000000"),
        as_of=DAILY_AS_OF,
        created_at=DAILY_AS_OF + timedelta(minutes=1),
        expires_at=expires_at,
    )
    row = WatchlistRow(
        rank=1,
        instrument_id="HAND",
        sector="S",
        sector_relative_strength=Decimal("0.01000000"),
        relative_return=Decimal("0.02000000"),
        base_width=Decimal("0.05000000"),
        median_dollar_volume=Decimal("30000000.00000000"),
        setup_instance=instance,
    )
    return CandidateSnapshot(
        as_of=DAILY_AS_OF,
        session_date=date(2026, 8, 27),
        next_session_date=date(2026, 8, 28),
        calculation_run_id="run-hand",
        dataset_manifest_hash="0" * 64,
        setup_id="base_reclaim",
        setup_version="v1",
        setup_definition_hash="1" * 64,
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
        created_at=DAILY_AS_OF + timedelta(minutes=1),
        sectors=(),
        evaluations=(),
        stage_counts=(),
        watchlist=(row,),
        beyond_limit=(),
    )


def _hand_minutes(
    closes: Sequence[str | None],
    *,
    ready_after: timedelta | None = None,
    offset: timedelta = timedelta(0),
) -> tuple[BarRevision, ...]:
    """Thirty flat minutes per interval at the given close; None leaves the interval empty.

    `ready_after` moves every minute's `ready_at` to its start plus that delta past the
    constructor (`dataclasses.replace`): a "closed" minute usable before its own end, which
    `make_bar_revision` refuses since #11 and the engine must still not act on (#12).
    `offset` moves every minute away from the 13:30Z open, as bars stamped in the wrong
    zone would be (#6).
    """
    session = HAND_SESSIONS[1]
    bars: list[BarRevision] = []
    for number, close in enumerate(closes):
        if close is None:
            continue
        for k in range(30):
            start = session.open_at + offset + timedelta(minutes=30 * number + k)
            key = make_bar_key(
                instrument_id="HAND",
                feed="hand",
                timeframe=Timeframe.MINUTE,
                interval_start=start,
                price_basis=PriceBasis.RAW,
            )
            bar = make_bar_revision(
                key,
                interval_end=start + timedelta(minutes=1),
                open_text=MarketDecimalText(close),
                high_text=MarketDecimalText(close),
                low_text=MarketDecimalText(close),
                close_text=MarketDecimalText(close),
                volume_text=MarketDecimalText("100"),
                is_closed=True,
                quality_status=QualityStatus.OK,
                provider_available_at=None,
                received_at=start + timedelta(minutes=1, seconds=5),
                ready_at=start + timedelta(minutes=2),
                raw_object_hash="0" * 64,
            )
            if ready_after is not None:
                bar = replace(bar, received_at=start + ready_after, ready_at=start + ready_after)
            bars.append(bar)
    return tuple(bars)


def _hand(
    closes: Sequence[str | None],
    *,
    as_of: datetime = datetime(2026, 8, 28, 16, 5, tzinfo=UTC),
    ready_after: timedelta | None = None,
    sessions: tuple[SessionWindow, ...] = HAND_SESSIONS,
    offset: timedelta = timedelta(0),
    corporate_actions: tuple[CorporateActionRevision, ...] | None = (),
    extra_bars: tuple[BarRevision, ...] = (),
) -> ReclaimEvaluation:
    inputs = ReclaimInputs(
        snapshot=_hand_snapshot(expires_at=sessions[-1].close_at),
        sessions=sessions,
        bars=(*_hand_minutes(closes, ready_after=ready_after, offset=offset), *extra_bars),
        corporate_actions=corporate_actions,
        feed="hand",
        price_basis=PriceBasis.RAW,
    )
    evaluated = evaluate_reclaim(
        inputs,
        as_of=as_of,
        run=RunIdentity("run-hand-2", "0" * 64, datetime(2026, 8, 28, 16, 5, tzinfo=UTC)),
    )
    (evaluation,) = evaluated.evaluations
    return evaluation


def test_the_first_breakout_alone_is_not_a_reclaim() -> None:
    evaluation = _hand(["50.30", "50.40", "50.50", "50.10", "50.15"])
    assert (evaluation.state, evaluation.reason_code) == (
        ReclaimState.EXPIRED,
        ReasonCode.SESSION_ENDED,
    )
    assert [state for _, state in _observed(evaluation)] == [ReclaimState.ABOVE] * 5
    assert evaluation.events == ()


def test_a_close_below_the_boundary_invalidates_and_a_later_reclaim_emits_nothing() -> None:
    evaluation = _hand(["50.30", "49.70", "46.90", "50.30", "50.40"])
    assert (evaluation.state, evaluation.status, evaluation.reason_code) == (
        ReclaimState.INVALID,
        StageStatus.FAIL,
        ReasonCode.BASE_BROKEN,
    )
    assert _observed(evaluation) == [
        ("50.30", ReclaimState.ABOVE),
        ("49.70", ReclaimState.LOST),
        ("46.90", ReclaimState.INVALID),
    ]
    assert evaluation.events == ()


def test_a_close_exactly_at_the_boundary_is_not_a_break() -> None:
    evaluation = _hand(["50.30", "49.70", "47.00", "50.30", "50.40"])
    assert evaluation.state is ReclaimState.RECLAIMED
    assert _observed(evaluation)[2] == ("47.00", ReclaimState.LOST)
    assert len(evaluation.events) == 1
    assert evaluation.events[0].event_time == datetime(2026, 8, 28, 15, 30, tzinfo=UTC)


def test_a_gap_before_a_later_bar_invalidates() -> None:
    evaluation = _hand(["50.30", None, "49.70", "50.30", "50.40"])
    assert (evaluation.state, evaluation.status, evaluation.reason_code) == (
        ReclaimState.INVALID,
        StageStatus.FAIL,
        ReasonCode.INTERVAL_MISSING,
    )
    assert evaluation.missing == ("2026-08-28T14:00:00.000000Z",)
    assert (evaluation.intervals_expected, evaluation.intervals_available) == (5, 4)
    assert _observed(evaluation) == [("50.30", ReclaimState.ABOVE)]
    assert evaluation.events == ()


def test_closes_on_the_band_edges_never_move_the_state() -> None:
    evaluation = _hand(["50.20", "49.80", "50.20", "49.80", "50.20"])
    assert evaluation.state is ReclaimState.EXPIRED
    assert [state for _, state in _observed(evaluation)] == [ReclaimState.WAIT_ABOVE] * 5
    assert evaluation.events == ()


# Design 03, "Equality" (its Greek letter written out here): "the transitions use strict
# inequalities. A close exactly at P + epsilon or P - epsilon lies inside the neutral band
# [P - epsilon, P + epsilon] and leaves the state unchanged"; the ADR's state machine: "the
# band edges change nothing". By hand: P = 50.00 and epsilon = 0.20, so P + epsilon = 50.20
# and P - epsilon = 49.80; 50.30 > 50.20 takes WAIT_ABOVE to ABOVE and 49.70 < 49.80 takes
# ABOVE to LOST; 50.00 lies inside the band. The nearest values outside the band under the
# eight-decimal quantum are 49.79999999 and 50.20000001.
@pytest.mark.parametrize(
    ("closes", "states", "final", "events"),
    [
        # ABOVE reacts only to the lower edge: 49.80 is not below 49.80, twice
        pytest.param(
            ["50.30", "49.80", "50.30", "49.80", "50.30"],
            [ReclaimState.ABOVE] * 5,
            ReclaimState.EXPIRED,
            0,
            id="above-at-the-lower-edge",
        ),
        # 49.79999999 < 49.80 loses the pivot; 50.00 is neutral, so LOST stays to the end
        pytest.param(
            ["50.30", "49.79999999", "50.00", "50.00", "50.00"],
            [ReclaimState.ABOVE, *[ReclaimState.LOST] * 4],
            ReclaimState.EXPIRED,
            0,
            id="above-one-quantum-below-the-lower-edge",
        ),
        # LOST reacts only to the upper edge: 50.20 is not above 50.20, three times
        pytest.param(
            ["50.30", "49.70", "50.20", "50.20", "50.20"],
            [ReclaimState.ABOVE, *[ReclaimState.LOST] * 4],
            ReclaimState.EXPIRED,
            0,
            id="lost-at-the-upper-edge",
        ),
        # 50.20000001 > 50.20 reclaims at the third close and the walk stops there
        pytest.param(
            ["50.30", "49.70", "50.20000001", "50.20", "50.20"],
            [ReclaimState.ABOVE, ReclaimState.LOST, ReclaimState.RECLAIMED],
            ReclaimState.RECLAIMED,
            1,
            id="lost-one-quantum-above-the-upper-edge",
        ),
    ],
)
def test_a_close_on_a_band_edge_leaves_above_and_lost_unchanged(
    closes: list[str], states: list[ReclaimState], final: ReclaimState, events: int
) -> None:
    evaluation = _hand(closes)
    assert [state for _, state in _observed(evaluation)] == states
    assert evaluation.state is final
    assert len(evaluation.events) == events


def test_a_cutoff_equal_to_the_snapshots_as_of_is_accepted() -> None:
    # `evaluate_reclaim` refuses a cutoff that "precedes the snapshot's as_of" (its error
    # text), and the ADR's run-record rule has the daily cutoff "never after `as_of`": an
    # equal instant precedes nothing. At 2026-08-27T20:05:00Z the 2026-08-28 session (13:30Z
    # to 16:00Z) has not opened, so none of its five intervals has ended: all five are
    # pending and nothing can trigger.
    closes = ["50.30", "49.70", "50.30", "50.40", "50.50"]
    evaluation = _hand(closes, as_of=DAILY_AS_OF)
    assert (evaluation.state, evaluation.status, evaluation.reason_code) == (
        ReclaimState.WAIT_ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.INTERVAL_PENDING,
    )
    assert evaluation.missing == (
        "2026-08-28T13:30:00.000000Z",
        "2026-08-28T14:00:00.000000Z",
        "2026-08-28T14:30:00.000000Z",
        "2026-08-28T15:00:00.000000Z",
        "2026-08-28T15:30:00.000000Z",
    )
    assert (evaluation.intervals_expected, evaluation.intervals_available) == (5, 0)
    assert evaluation.bars == () and evaluation.events == ()
    # one microsecond earlier (20:04:59.999999Z) the cutoff precedes the snapshot
    with pytest.raises(ContractError, match="precedes the snapshot's as_of"):
        _hand(closes, as_of=DAILY_AS_OF - timedelta(microseconds=1))


def test_the_document_names_the_expected_and_the_available_intervals_apart() -> None:
    # The fields `intervals_expected` and `intervals_available` render as `expected` and
    # `available` (ADR, canonical result: "interval counts"); every document rendered so far
    # had 13 of 13, which a swap of the two leaves unchanged. The 13:30-16:00Z session has
    # five intervals (expected 5) and the 14:00 one is empty (available 4).
    evaluation = _hand(["50.30", None, "49.70", "50.30", "50.40"])
    assert (evaluation.intervals_expected, evaluation.intervals_available) == (5, 4)
    document = reclaim_evaluation_document(evaluation)
    assert document["intervals"] == {"expected": 5, "available": 4}


def test_the_reclaim_is_terminal_and_emits_exactly_one_event() -> None:
    evaluation = _hand(["50.30", "49.70", "50.30", "49.70", "50.30"])
    assert evaluation.state is ReclaimState.RECLAIMED
    assert len(_observed(evaluation)) == 3 and len(evaluation.events) == 1
    event = evaluation.events[0]
    assert event.event_time == datetime(2026, 8, 28, 15, 0, tzinfo=UTC)
    assert event.ready_at == datetime(2026, 8, 28, 15, 1, tzinfo=UTC)
    assert len(event.idempotency_key) == 64 and event.idempotency_key != EVENT_KEY
    assert (event.pivot, event.epsilon, event.expires_at) == (
        Decimal("50.00000000"),
        Decimal("0.20000000"),
        HAND_EXPIRY,
    )


def test_an_interval_that_has_not_ended_at_the_cutoff_yields_no_bar() -> None:
    # Issue #12: minutes "ready" 30 s after their start would let the 14:30-15:00 interval
    # trigger at 14:59:45Z with an event dated 15:00:00Z, after the cutoff.
    evaluation = _hand(
        ["50.30", "49.70", "50.30", "50.40", "50.50"],
        as_of=datetime(2026, 8, 28, 14, 59, 45, tzinfo=UTC),
        ready_after=timedelta(seconds=30),
    )
    assert (evaluation.state, evaluation.status, evaluation.reason_code) == (
        ReclaimState.LOST,
        StageStatus.UNKNOWN,
        ReasonCode.INTERVAL_PENDING,
    )
    assert (evaluation.intervals_expected, evaluation.intervals_available) == (5, 2)
    assert evaluation.missing == (
        "2026-08-28T14:30:00.000000Z",
        "2026-08-28T15:00:00.000000Z",
        "2026-08-28T15:30:00.000000Z",
    )
    assert _observed(evaluation) == [("50.30", ReclaimState.ABOVE), ("49.70", ReclaimState.LOST)]
    assert evaluation.events == ()


def test_a_hole_is_pending_while_the_last_interval_is_unavailable() -> None:
    # Issue #12 gap rule: without the session's last bar a hole may still be delayed data; the
    # cutoff lies before the session's completeness instant 16:01Z (issue #13)
    evaluation = _hand(
        ["50.30", None, "49.70", "50.30", None],
        as_of=datetime(2026, 8, 28, 16, 0, 30, tzinfo=UTC),
    )
    assert (evaluation.state, evaluation.status, evaluation.reason_code) == (
        ReclaimState.ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.INTERVAL_PENDING,
    )
    assert evaluation.missing == ("2026-08-28T14:00:00.000000Z", "2026-08-28T15:30:00.000000Z")
    assert (evaluation.intervals_expected, evaluation.intervals_available) == (5, 3)
    assert _observed(evaluation) == [("50.30", ReclaimState.ABOVE)]
    assert evaluation.events == ()


def test_every_hole_is_a_gap_once_the_session_is_complete() -> None:
    # the default 16:05Z cutoff lies after the completeness instant 16:01Z (issue #13)
    evaluation = _hand(["50.30", None, "49.70", None, "50.40"])
    assert (evaluation.state, evaluation.status, evaluation.reason_code) == (
        ReclaimState.INVALID,
        StageStatus.FAIL,
        ReasonCode.INTERVAL_MISSING,
    )
    assert evaluation.missing == ("2026-08-28T14:00:00.000000Z", "2026-08-28T15:00:00.000000Z")
    assert (evaluation.intervals_expected, evaluation.intervals_available) == (5, 3)
    assert _observed(evaluation) == [("50.30", ReclaimState.ABOVE)]
    assert evaluation.events == ()


# --- the completeness instant (issue #13) ------------------------------------------------

# The hand session closes at 16:00Z, so it is complete at 16:01:00Z (the close plus the 60 s
# completion wait of design 03); the fixture session closes at 20:00Z and is complete at
# 20:01:00Z. The hand minutes are ready 60 s after their end, so interval k's bar is ready at
# its end plus 60 s: 14:01, 14:31, 15:01, 15:31, 16:01.
HAND_COMPLETE = datetime(2026, 8, 28, 16, 1, tzinfo=UTC)
LATER_CUTOFF = datetime(2026, 8, 28, 20, 35, tzinfo=UTC)


def test_an_absent_last_interval_is_a_gap_from_the_completeness_instant() -> None:
    at_instant = _hand(["50.30", None, "49.70", "50.30", None], as_of=HAND_COMPLETE)
    assert (at_instant.state, at_instant.status, at_instant.reason_code) == (
        ReclaimState.INVALID,
        StageStatus.FAIL,
        ReasonCode.INTERVAL_MISSING,
    )
    assert at_instant.missing == ("2026-08-28T14:00:00.000000Z", "2026-08-28T15:30:00.000000Z")
    assert (at_instant.intervals_expected, at_instant.intervals_available) == (5, 3)
    assert _observed(at_instant) == [("50.30", ReclaimState.ABOVE)]
    assert at_instant.events == ()
    later = _hand(
        ["50.30", None, "49.70", "50.30", None], as_of=datetime(2026, 8, 28, 16, 30, tzinfo=UTC)
    )
    assert later == at_instant


def test_an_absent_last_interval_after_every_other_bar_is_a_gap_not_an_expiry() -> None:
    closes = ["50.30", "50.40", "50.50", "50.10", None]
    before = _hand(closes, as_of=datetime(2026, 8, 28, 16, 0, 59, tzinfo=UTC))
    assert (before.state, before.status, before.reason_code) == (
        ReclaimState.ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.INTERVAL_PENDING,
    )
    assert before.missing == ("2026-08-28T15:30:00.000000Z",)
    at_instant = _hand(closes, as_of=HAND_COMPLETE)
    assert (at_instant.state, at_instant.status, at_instant.reason_code) == (
        ReclaimState.INVALID,
        StageStatus.FAIL,
        ReasonCode.INTERVAL_MISSING,
    )
    assert at_instant.missing == ("2026-08-28T15:30:00.000000Z",)
    assert (at_instant.intervals_expected, at_instant.intervals_available) == (5, 4)
    assert [state for _, state in _observed(at_instant)] == [ReclaimState.ABOVE] * 4


def test_a_middle_hole_is_pending_until_the_instant_even_with_the_last_bar() -> None:
    # minutes ready at their own end: the last bar is ready at 16:00:00Z, before the instant,
    # and a hole may still be delayed data until 16:01Z (under #12 alone it was a gap here)
    closes = ["50.30", None, "49.70", None, "50.40"]
    early = timedelta(minutes=1)
    before = _hand(closes, as_of=datetime(2026, 8, 28, 16, 0, 30, tzinfo=UTC), ready_after=early)
    assert (before.state, before.status, before.reason_code) == (
        ReclaimState.ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.INTERVAL_PENDING,
    )
    assert before.missing == ("2026-08-28T14:00:00.000000Z", "2026-08-28T15:00:00.000000Z")
    assert (before.intervals_expected, before.intervals_available) == (5, 3)
    at_instant = _hand(closes, as_of=HAND_COMPLETE, ready_after=early)
    assert (at_instant.state, at_instant.status, at_instant.reason_code) == (
        ReclaimState.INVALID,
        StageStatus.FAIL,
        ReasonCode.INTERVAL_MISSING,
    )
    assert at_instant.missing == before.missing


@pytest.mark.parametrize(
    ("known_at", "state", "reason"),
    [
        # learned after the instant: stage 6 reads what was known at 16:01Z, at every cutoff
        (datetime(2026, 8, 28, 16, 30, tzinfo=UTC), ReclaimState.RECLAIMED, None),
        # learned exactly at the instant: known
        (HAND_COMPLETE, ReclaimState.INVALID, ReasonCode.SPLIT_PENDING),
    ],
)
def test_a_split_learned_after_the_completeness_instant_does_not_reach_stage_6(
    known_at: datetime, state: ReclaimState, reason: ReasonCode | None
) -> None:
    # ABOVE, LOST, RECLAIMED at the 14:30-15:00 close; the split is effective on the reclaim
    # session, after the 2026-08-27 setup session
    split = (_split(date(2026, 8, 28), known_at, "HAND"),)
    closes = ["50.30", "49.70", "50.30", "50.40", "50.50"]
    evaluations = [
        _hand(closes, as_of=cutoff, corporate_actions=split)
        for cutoff in (
            datetime(2026, 8, 28, 16, 5, tzinfo=UTC),
            datetime(2026, 8, 28, 17, 0, tzinfo=UTC),
        )
    ]
    assert (evaluations[0].state, evaluations[0].reason_code) == (state, reason)
    assert evaluations[1] == evaluations[0]


def _syn_a1_minute_ready_at(
    minutes: tuple[BarRevision, ...], start: datetime, ready_at: datetime
) -> tuple[BarRevision, ...]:
    """The receipt times of one SYN-A1 minute move; its values and content hash do not."""
    return tuple(
        replace(m, received_at=ready_at, ready_at=ready_at)
        if m.key.instrument_id == "SYN-A1" and m.key.interval_start == start
        else m
        for m in minutes
    )


@pytest.mark.parametrize(
    ("ready_at", "state", "reason"),
    [
        # a revision ready exactly at the instant counts
        (datetime(2026, 8, 28, 20, 1, tzinfo=UTC), ReclaimState.RECLAIMED, None),
        # one ready a microsecond later is data learned after it
        (
            datetime(2026, 8, 28, 20, 1, 0, 1, tzinfo=UTC),
            ReclaimState.INVALID,
            ReasonCode.INTERVAL_MISSING,
        ),
    ],
)
def test_a_minute_ready_after_the_completeness_instant_never_changes_the_outcome(
    snapshot: CandidateSnapshot,
    minutes: tuple[BarRevision, ...],
    ready_at: datetime,
    state: ReclaimState,
    reason: ReasonCode | None,
) -> None:
    delayed = _syn_a1_minute_ready_at(minutes, datetime(2026, 8, 28, 14, 3, tzinfo=UTC), ready_at)
    at_close, later = (
        _evaluation(evaluate_reclaim(_inputs(snapshot, delayed), as_of=cutoff, run=RUN), "SYN-A1")
        for cutoff in (RECLAIM_AS_OF, LATER_CUTOFF)
    )
    assert (at_close.state, at_close.reason_code) == (state, reason)
    assert later == at_close
    if state is ReclaimState.RECLAIMED:
        assert [event.idempotency_key for event in at_close.events] == [EVENT_KEY]
    else:
        assert list(at_close.missing) == [INTERVAL_STARTS[1]]
        assert (at_close.intervals_expected, at_close.intervals_available) == (13, 12)
        assert at_close.events == ()


def test_an_after_close_minute_ready_after_the_instant_does_not_reopen_the_row(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]
) -> None:
    # Issue #6 recorded that such a print turned the final RECLAIMED into session_unknown at a
    # later cutoff; the session guard reads the data as of the instant too (issue #13)
    start = datetime(2026, 8, 28, 20, 0, tzinfo=UTC)
    late = make_bar_revision(
        make_bar_key(
            instrument_id="SYN-A1",
            feed=FEED,
            timeframe=Timeframe.MINUTE,
            interval_start=start,
            price_basis=PriceBasis.RAW,
        ),
        interval_end=start + timedelta(minutes=1),
        open_text=MarketDecimalText("100.50"),
        high_text=MarketDecimalText("100.50"),
        low_text=MarketDecimalText("100.50"),
        close_text=MarketDecimalText("100.50"),
        volume_text=MarketDecimalText("100"),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=datetime(2026, 8, 28, 20, 30, tzinfo=UTC),
        ready_at=datetime(2026, 8, 28, 20, 30, tzinfo=UTC),
        raw_object_hash="0" * 64,
    )
    at_close, later = (
        _evaluation(
            evaluate_reclaim(_inputs(snapshot, (*minutes, late)), as_of=cutoff, run=RUN), "SYN-A1"
        )
        for cutoff in (RECLAIM_AS_OF, LATER_CUTOFF)
    )
    assert (at_close.state, at_close.status) == (ReclaimState.RECLAIMED, StageStatus.PASS)
    assert later == at_close


def test_an_after_close_minute_ready_at_the_instant_is_seen_by_the_session_guard() -> None:
    # The guard reads the minutes known at the completeness instant 16:01Z, not at the 16:00Z
    # close: a HAND minute starting at the close and ready at exactly 16:01Z disagrees with the
    # listed bounds at 16:01Z and at every later cutoff. Without it the closes reclaim at 15:00Z.
    after_close = make_bar_revision(
        make_bar_key(
            instrument_id="HAND",
            feed="hand",
            timeframe=Timeframe.MINUTE,
            interval_start=HAND_EXPIRY,
            price_basis=PriceBasis.RAW,
        ),
        interval_end=HAND_EXPIRY + timedelta(minutes=1),
        open_text=MarketDecimalText("50.50"),
        high_text=MarketDecimalText("50.50"),
        low_text=MarketDecimalText("50.50"),
        close_text=MarketDecimalText("50.50"),
        volume_text=MarketDecimalText("100"),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=HAND_COMPLETE,
        ready_at=HAND_COMPLETE,
        raw_object_hash="0" * 64,
    )
    closes = ["50.30", "49.70", "50.30", "50.40", "50.50"]
    guarded = (
        ReclaimState.WAIT_ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.SESSION_UNKNOWN,
        ("session",),
    )
    for cutoff in (HAND_COMPLETE, datetime(2026, 8, 28, 16, 30, tzinfo=UTC)):
        evaluation = _hand(closes, as_of=cutoff, extra_bars=(after_close,))
        assert (
            evaluation.state,
            evaluation.status,
            evaluation.reason_code,
            evaluation.missing,
        ) == guarded
        # the 15:30-16:00 bar is ready at 16:01Z too, so all five intervals are available
        assert (evaluation.intervals_expected, evaluation.intervals_available) == (5, 5)
        assert evaluation.events == ()
    assert _hand(closes, as_of=HAND_COMPLETE).state is ReclaimState.RECLAIMED


def test_a_row_that_expires_by_the_snapshot_cutoff_is_refused() -> None:
    # Issue #13 review: stage 6 reads a row as of its session's completeness instant, so a row
    # expiring at or before the daily cutoff would read less than its frozen setup saw (a split
    # learned between the two would go unseen); the funnel never freezes such a row either
    def inputs(snapshot_as_of: datetime) -> ReclaimInputs:
        return ReclaimInputs(
            snapshot=replace(_hand_snapshot(HAND_EXPIRY), as_of=snapshot_as_of),
            sessions=HAND_SESSIONS,
            bars=_hand_minutes(["50.30", "49.70", "50.30", "50.40", "50.50"]),
            corporate_actions=(),
            feed="hand",
            price_basis=PriceBasis.RAW,
        )

    cutoff = datetime(2026, 8, 28, 17, 30, tzinfo=UTC)
    for snapshot_as_of in (HAND_EXPIRY, datetime(2026, 8, 28, 17, 0, tzinfo=UTC)):
        with pytest.raises(ContractError, match="HAND expires at 2026-08-28T16:00:00.000000Z"):
            evaluate_reclaim(inputs(snapshot_as_of), as_of=cutoff, run=RUN)
    # one microsecond earlier the row is evaluated: ABOVE, LOST, RECLAIMED at the third close
    accepted = evaluate_reclaim(
        inputs(HAND_EXPIRY - timedelta(microseconds=1)), as_of=cutoff, run=RUN
    )
    assert accepted.evaluations[0].state is ReclaimState.RECLAIMED


# --- a wrong session or time zone (issue #6) ---------------------------------------------

# Under the listed 13:30-16:00Z session the first close breaks the base (47.00); skipping that
# interval would leave ABOVE, LOST, RECLAIMED.
BROKEN_FIRST = ["46.90", "50.30", "49.70", "50.30", "50.40"]


def _hand_sessions_with_the_28th(
    open_at: tuple[int, int], close_at: tuple[int, int]
) -> tuple[SessionWindow, ...]:
    return (
        HAND_SESSIONS[0],
        SessionWindow(
            session_date=date(2026, 8, 28),
            open_at=datetime(2026, 8, 28, *open_at, tzinfo=UTC),
            close_at=datetime(2026, 8, 28, *close_at, tzinfo=UTC),
        ),
    )


def test_the_listed_session_breaks_the_base_in_its_first_interval() -> None:
    evaluation = _hand(BROKEN_FIRST)
    assert (evaluation.state, evaluation.reason_code) == (
        ReclaimState.INVALID,
        ReasonCode.BASE_BROKEN,
    )
    assert _observed(evaluation) == [("46.90", ReclaimState.INVALID)]
    assert evaluation.events == ()


# The minutes cover 13:30-15:59Z unless moved. Hand counts at the 16:05Z cutoff: the row 30
# minutes late has the intervals 14:00-16:30Z, of which 14:00-15:30 are complete (4; 16:00 has
# not ended); the row an hour late 14:30-17:00Z with 14:30-15:30 complete (3); the row an hour
# early 12:30-15:00Z with 13:30-14:30 complete (3); minutes written in New York time as UTC
# (09:30-11:59Z) complete none of 13:30-15:30Z (0). The row an hour early is complete at 15:01Z
# (issue #13), so stage 6 reads it as of 15:01Z: the minutes after its close (ready 15:02Z on)
# are not seen, and its empty first intervals are a gap, which cannot trigger either.
GUARDED = (ReclaimState.WAIT_ABOVE, StageStatus.UNKNOWN, ReasonCode.SESSION_UNKNOWN, ("session",))


@pytest.mark.parametrize(
    ("sessions", "offset", "available", "outcome"),
    [
        pytest.param(
            _hand_sessions_with_the_28th((14, 0), (16, 30)),
            timedelta(0),
            4,
            GUARDED,
            id="row-30-min-late",
        ),
        pytest.param(
            _hand_sessions_with_the_28th((14, 30), (17, 0)),
            timedelta(0),
            3,
            GUARDED,
            id="row-1h-late",
        ),
        pytest.param(
            _hand_sessions_with_the_28th((12, 30), (15, 0)),
            timedelta(0),
            3,
            (
                ReclaimState.INVALID,
                StageStatus.FAIL,
                ReasonCode.INTERVAL_MISSING,
                ("2026-08-28T12:30:00.000000Z", "2026-08-28T13:00:00.000000Z"),
            ),
            id="row-1h-early",
        ),
        pytest.param(
            HAND_SESSIONS, timedelta(hours=-4), 0, GUARDED, id="minutes-local-time-as-utc"
        ),
    ],
)
def test_minutes_outside_the_listed_session_cannot_trigger(
    sessions: tuple[SessionWindow, ...],
    offset: timedelta,
    available: int,
    outcome: tuple[ReclaimState, StageStatus, ReasonCode, tuple[str, ...]],
) -> None:
    # before #6 the row 30 minutes late skipped the breaking bar and reclaimed at 15:30Z
    evaluation = _hand(BROKEN_FIRST, sessions=sessions, offset=offset)
    assert (
        evaluation.state,
        evaluation.status,
        evaluation.reason_code,
        evaluation.missing,
    ) == outcome
    assert (evaluation.intervals_expected, evaluation.intervals_available) == (5, available)
    assert _observed(evaluation) == []
    assert evaluation.events == ()


def test_a_holiday_on_the_expiry_date_cannot_trigger(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]
) -> None:
    # the fixture list names no holiday; a holiday row carries no bounds and yields no window
    text = (FIXTURE_DIR / "sessions.csv").read_text(encoding="utf-8")
    regular = "2026-08-28,regular,2026-08-28T13:30:00Z,2026-08-28T20:00:00Z,-04:00\n"
    assert text.endswith(regular)
    holiday = parse_session_file(
        text.replace(regular, "2026-08-28,holiday,,,-04:00\n").encode("utf-8")
    )
    evaluated = evaluate_reclaim(
        _inputs(snapshot, minutes, sessions=holiday), as_of=RECLAIM_AS_OF, run=RUN
    )
    for instrument_id in ("SYN-A1", "SYN-A2"):
        evaluation = _evaluation(evaluated, instrument_id)
        assert (evaluation.state, evaluation.status, evaluation.reason_code) == (
            ReclaimState.WAIT_ABOVE,
            StageStatus.UNKNOWN,
            ReasonCode.SESSION_UNKNOWN,
        )
        assert (evaluation.intervals_expected, evaluation.intervals_available) == (0, 0)
    assert evaluated.events == ()


@pytest.mark.parametrize(
    ("corporate_actions", "listed_outcome"),
    [
        pytest.param(
            None,
            (ReclaimState.WAIT_ABOVE, StageStatus.UNKNOWN, ReasonCode.CORPORATE_ACTIONS_UNKNOWN),
            id="no-source",
        ),
        pytest.param(
            (_split(date(2026, 8, 28), datetime(2026, 8, 28, 12, 0, tzinfo=UTC), "HAND"),),
            (ReclaimState.INVALID, StageStatus.FAIL, ReasonCode.SPLIT_PENDING),
            id="split-pending",
        ),
    ],
)
def test_the_session_guard_runs_before_the_corporate_action_and_split_checks(
    corporate_actions: tuple[CorporateActionRevision, ...] | None,
    listed_outcome: tuple[ReclaimState, StageStatus, ReasonCode],
) -> None:
    # Under the listed session a missing source is unknown, and a split effective on the
    # reclaim session (after the 2026-08-27 setup session) and learned at 12:00Z is pending:
    # INVALID and final. With the row 30 minutes late the guard answers first, so neither can
    # name another cause or make the untrusted row final (issue #6).
    listed = _hand(BROKEN_FIRST, corporate_actions=corporate_actions)
    assert (listed.state, listed.status, listed.reason_code) == listed_outcome
    shifted = _hand(
        BROKEN_FIRST,
        sessions=_hand_sessions_with_the_28th((14, 0), (16, 30)),
        corporate_actions=corporate_actions,
    )
    assert (shifted.state, shifted.status, shifted.reason_code) == (
        ReclaimState.WAIT_ABOVE,
        StageStatus.UNKNOWN,
        ReasonCode.SESSION_UNKNOWN,
    )
    assert shifted.missing == ("session",)
    assert (shifted.intervals_expected, shifted.intervals_available) == (5, 4)
    assert shifted.events == ()


def test_the_event_kind_is_a_vocabulary_and_the_key_is_recomputable(
    reclaim: ReclaimSnapshot,
) -> None:
    # Issue #12: the document refuses an event whose key its own fields do not reproduce
    event = reclaim.events[0]
    assert event.event_kind is EventKind.RECLAIM_OBSERVED
    assert signal_event_key(event) == EVENT_KEY
    with pytest.raises(ContractError, match="idempotency_key"):
        signal_event_document(replace(event, idempotency_key="0" * 64))
    with pytest.raises(ContractError, match="idempotency_key"):
        signal_event_document(replace(event, pivot=Decimal("101.00000000")))


def test_rows_stopped_by_a_split_or_a_missing_source_still_report_availability(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]
) -> None:
    # Issue #12: `intervals_available` counts the derived bars at the cutoff whatever stopped
    # the row; at 20:05Z all 13 bars of SYN-A1 are ready, at 16:01Z five
    blind = _evaluation(
        evaluate_reclaim(
            _inputs(snapshot, minutes, corporate_actions=None), as_of=RECLAIM_AS_OF, run=RUN
        ),
        "SYN-A1",
    )
    assert (blind.intervals_expected, blind.intervals_available) == (13, 13)
    pending = _split(date(2026, 8, 28), datetime(2026, 8, 28, 12, 0, tzinfo=UTC))
    with_split = _inputs(snapshot, minutes, corporate_actions=(*CORPORATE_ACTIONS, pending))
    at_close = _evaluation(evaluate_reclaim(with_split, as_of=RECLAIM_AS_OF, run=RUN), "SYN-A1")
    assert (at_close.state, at_close.reason_code) == (
        ReclaimState.INVALID,
        ReasonCode.SPLIT_PENDING,
    )
    assert (at_close.intervals_expected, at_close.intervals_available) == (13, 13)
    intraday = _evaluation(
        evaluate_reclaim(with_split, as_of=datetime(2026, 8, 28, 16, 1, tzinfo=UTC), run=RUN),
        "SYN-A1",
    )
    assert (intraday.intervals_expected, intraday.intervals_available) == (13, 5)
    assert intraday.bars == () and intraday.events == ()


def test_stage_6_reads_the_raw_minute_basis_only(
    snapshot: CandidateSnapshot, minutes: tuple[BarRevision, ...]
) -> None:
    # the record layer pins `raw` (#12); the engine entry point refuses anything else too
    adjusted = replace(_inputs(snapshot, minutes), price_basis=PriceBasis.SPLIT_ADJUSTED)
    with pytest.raises(ContractError, match="price_basis"):
        evaluate_reclaim(adjusted, as_of=RECLAIM_AS_OF, run=RUN)
