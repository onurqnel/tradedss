"""Independent references for the static HTML and JSON reports of issue #5.

Every input is hand-built: a two-stock snapshot (`HAND-A` passes and is the one watchlist row,
`HAND-B` is UNKNOWN or FAILs in the universe), one sector, a stage-6 row with one reclaim bar
and its event, a hand-written note and claim. The expected texts are the decimal-v1 renderings
of those hand values (eight decimals), the owner's banner and label wording (ADR, issue #5),
and relations the design fixes: the same inputs give the same bytes, untrusted text stays text,
a claim never reaches a computed cell, a data shortage is never reported as an empty result.
"""

import ast
import json
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

import swing.reporting.model
import swing.reporting.render
import swing.reporting.templates
from swing.calculation.contracts import (
    CANONICAL_OUTPUT_CONTRACT_VERSION,
    ContractError,
    make_bar_key,
    make_calculation_run_manifest,
    make_dataset_manifest,
    make_dataset_manifest_input,
)
from swing.calculation.reasons import (
    EventKind,
    ReasonCode,
    ReclaimState,
    Stage,
    StageStatus,
)
from swing.calculation.setup import SetupDefinition
from swing.calculation.types import (
    UNIT_DATE,
    UNIT_RATIO,
    BarObservation,
    CandidateSnapshot,
    ComputedNumericResult,
    ContextValue,
    DatasetManifest,
    EvaluationResult,
    FunnelEvaluation,
    LLMExtractedRawData,
    PriceBasis,
    ReclaimEvaluation,
    ReclaimSnapshot,
    ReferenceLevels,
    RunMode,
    SectorEvaluation,
    SetupInstance,
    SignalEvent,
    StageCounts,
    ThresholdValue,
    Timeframe,
    WatchlistRow,
)
from swing.infrastructure.setups import load_setup_file
from swing.replay.original import ReplayOutcome, ReplayStatus
from swing.replay.record import (
    ReclaimConfiguration,
    RunConfiguration,
    RunExecution,
    RunRecord,
    make_run_record,
    run_configuration_hash,
)
from swing.reporting.model import (
    NoteInput,
    OutcomeKind,
    Provenance,
    RawInput,
    ReplayExecution,
    Report,
    StoredEventView,
    build_original_report,
    build_replay_report,
)
from swing.reporting.render import report_html_bytes, report_json_bytes
from swing.reporting.templates import REASON_TEXT

ROOT = Path(__file__).resolve().parents[2]
SETUP = load_setup_file(ROOT / "setups" / "base_reclaim_v1.json", schema_dir=ROOT / "schemas")
RUN_ID = "run-hand"
AS_OF = datetime(2026, 9, 8, 20, 5, tzinfo=UTC)
RECLAIM_AS_OF = datetime(2026, 9, 9, 20, 5, tzinfo=UTC)
EXPIRES_AT = datetime(2026, 9, 9, 20, 0, tzinfo=UTC)
STARTED = datetime(2026, 9, 13, 12, 0, tzinfo=UTC)
FINISHED = datetime(2026, 9, 13, 12, 0, 2, tzinfo=UTC)
CODE_REVISION = "0123456789abcdef0123456789abcdef01234567"
LOCK_HASH = "33" * 32
RESULT_HASH = "ee" * 32
EVENT_KEY = "44" * 32
HASH_A, HASH_B, HASH_P = "aa" * 32, "bb" * 32, "cc" * 32
DATASET: DatasetManifest = make_dataset_manifest(
    dataset_id="hand",
    dataset_version="1",
    coverage_start=date(2026, 9, 1),
    coverage_end=date(2026, 9, 9),
    feed="fixture",
    instrument_ids=["HAND-A", "HAND-B", "HAND-P"],
    inputs=[
        make_dataset_manifest_input(
            input_kind="bar_file", input_ref="bars/HAND-A.csv", content_hash=HASH_A
        ),
        make_dataset_manifest_input(
            input_kind="bar_file", input_ref="bars/HAND-B.csv", content_hash=HASH_B
        ),
        make_dataset_manifest_input(
            input_kind="bar_file", input_ref="bars/HAND-P.csv", content_hash=HASH_P
        ),
    ],
    numeric_policy_version="decimal-v1",
    time_policy_version="utc-v1",
)
PROVENANCE = Provenance(
    raw_inputs={
        "HAND-A": (RawInput("bar_file", "bars/HAND-A.csv", HASH_A),),
        "HAND-B": (RawInput("bar_file", "bars/HAND-B.csv", HASH_B),),
        "HAND-P": (RawInput("bar_file", "bars/HAND-P.csv", HASH_P),),
    },
    finality={"HAND-A": True},
    finality_stored=True,
    events={
        EVENT_KEY: StoredEventView(
            signal_event_id=7,
            recorded_by_run=RUN_ID,
            recorded_here=True,
            triggering_bar_revision_id=4242,
            event_time=datetime(2026, 9, 9, 14, 0, tzinfo=UTC),
            observed_bar_revision_id=4242,
        )
    },
)
NOTE_TEXT = "Watch HAND-A above 100."
FORBIDDEN_TAGS = ("<script", "<link", "<img", "<iframe", "<a ")


def _value(name: str, text: str, unit: str, instrument_id: str) -> ComputedNumericResult:
    return ComputedNumericResult(
        feature_name=name,
        value=Decimal(text),
        unit=unit,
        instrument_id=instrument_id,
        calculation_run_id=RUN_ID,
        dataset_manifest_id=DATASET.manifest_hash,
        setup_version="v1",
        as_of=AS_OF,
    )


def _evaluation(
    stage: Stage,
    instrument_id: str,
    status: StageStatus,
    reason: ReasonCode | None = None,
    values: tuple[ComputedNumericResult, ...] = (),
    missing: tuple[str, ...] = (),
) -> FunnelEvaluation:
    return FunnelEvaluation(
        stage=stage,
        instrument_id=instrument_id,
        status=status,
        reason_code=reason,
        values=values,
        thresholds=(ThresholdValue("min_close", Decimal("5.00000000"), "price"),)
        if stage is Stage.UNIVERSE
        else (),
        missing=missing,
    )


def _snapshot(
    *, with_row: bool = True, hand_b: StageStatus = StageStatus.UNKNOWN
) -> CandidateSnapshot:
    a_status = StageStatus.PASS if with_row else StageStatus.FAIL
    evaluations = [
        _evaluation(
            Stage.UNIVERSE,
            "HAND-A",
            a_status,
            None if with_row else ReasonCode.UNIVERSE_PRICE_BELOW_MIN,
            values=(
                _value("close", "101.50000000", "price", "HAND-A"),
                _value("relative_return_60", "0.10000000", "ratio", "HAND-A"),
            ),
        ),
    ]
    if hand_b is StageStatus.UNKNOWN:
        evaluations.append(
            _evaluation(
                Stage.UNIVERSE,
                "HAND-B",
                StageStatus.UNKNOWN,
                ReasonCode.BARS_MISSING,
                values=(_value("close", "4.99000000", "price", "HAND-B"),),
                missing=("median_dollar_volume_20",),
            )
        )
    else:
        evaluations.append(
            _evaluation(
                Stage.UNIVERSE,
                "HAND-B",
                StageStatus.FAIL,
                ReasonCode.UNIVERSE_PRICE_BELOW_MIN,
                values=(_value("close", "4.99000000", "price", "HAND-B"),),
            )
        )
    passed = 1 if with_row else 0
    counts = (
        StageCounts(
            Stage.UNIVERSE,
            passed=passed,
            failed=2 - passed - (1 if hand_b is StageStatus.UNKNOWN else 0),
            unknown=1 if hand_b is StageStatus.UNKNOWN else 0,
        ),
    )
    instance = SetupInstance(
        setup_instance_id=f"{RUN_ID}:HAND-A",
        setup_id="base_reclaim",
        setup_version="v1",
        instrument_id="HAND-A",
        calculation_run_id=RUN_ID,
        pivot=Decimal("100.00000000"),
        invalidation_boundary=Decimal("97.00000000"),
        epsilon=Decimal("0.10000000"),
        as_of=AS_OF,
        created_at=STARTED,
        expires_at=EXPIRES_AT,
    )
    watchlist = (
        (
            WatchlistRow(
                rank=1,
                instrument_id="HAND-A",
                sector="HAND",
                sector_relative_strength=Decimal("0.05000000"),
                relative_return=Decimal("0.10000000"),
                base_width=Decimal("0.03000000"),
                median_dollar_volume=Decimal("25000000.00000000"),
                setup_instance=instance,
            ),
        )
        if with_row
        else ()
    )
    return CandidateSnapshot(
        as_of=AS_OF,
        session_date=date(2026, 9, 8),
        next_session_date=date(2026, 9, 9),
        calculation_run_id=RUN_ID,
        dataset_manifest_hash=DATASET.manifest_hash,
        setup_id="base_reclaim",
        setup_version="v1",
        setup_definition_hash=SETUP.definition_hash,
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
        created_at=STARTED,
        sectors=(
            SectorEvaluation(
                sector="HAND",
                proxy_instrument_id="HAND-P",
                status=StageStatus.PASS,
                reason_code=None,
                selected=True,
                selection_rank=1,
                relative_strength=Decimal("0.05000000"),
                breadth=Decimal("1.00000000"),
                member_count=1,
                above_count=1,
                thresholds=(),
            ),
        ),
        evaluations=tuple(evaluations),
        stage_counts=counts,
        watchlist=watchlist,
        beyond_limit=(),
    )


def _reclaim(*, with_row: bool = True) -> ReclaimSnapshot:
    if not with_row:  # an empty watchlist leaves stage 6 nothing to evaluate
        return ReclaimSnapshot(
            as_of=RECLAIM_AS_OF,
            session_date=date(2026, 9, 9),
            calculation_run_id=RUN_ID,
            created_at=STARTED,
            feed="fixture",
            price_basis=PriceBasis.RAW,
            timeframe=Timeframe.THIRTY_MINUTE,
            evaluations=(),
            events=(),
        )
    key = make_bar_key(
        instrument_id="HAND-A",
        feed="fixture",
        timeframe=Timeframe.MINUTE,
        interval_start=datetime(2026, 9, 9, 13, 59, tzinfo=UTC),
        price_basis=PriceBasis.RAW,
    )
    event = SignalEvent(
        event_kind=EventKind.RECLAIM_OBSERVED,
        instrument_id="HAND-A",
        setup_id="base_reclaim",
        setup_version="v1",
        setup_definition_hash=SETUP.definition_hash,
        setup_as_of=AS_OF,
        expires_at=EXPIRES_AT,
        pivot=Decimal("100.00000000"),
        epsilon=Decimal("0.10000000"),
        session_date=date(2026, 9, 9),
        interval_start=datetime(2026, 9, 9, 13, 30, tzinfo=UTC),
        interval_end=datetime(2026, 9, 9, 14, 0, tzinfo=UTC),
        event_time=datetime(2026, 9, 9, 14, 0, tzinfo=UTC),
        ready_at=datetime(2026, 9, 9, 14, 1, tzinfo=UTC),
        close=Decimal("100.5"),
        feed="fixture",
        price_basis=PriceBasis.RAW,
        timeframe=Timeframe.THIRTY_MINUTE,
        bar_source_hash="55" * 32,
        closing_revision_key=key,
        closing_revision_hash="66" * 32,
        idempotency_key=EVENT_KEY,
        calculation_run_id=RUN_ID,
        setup_instance_id=f"{RUN_ID}:HAND-A",
    )
    evaluation = ReclaimEvaluation(
        instrument_id="HAND-A",
        rank=1,
        state=ReclaimState.RECLAIMED,
        status=StageStatus.PASS,
        reason_code=None,
        missing=(),
        intervals_expected=13,
        intervals_available=13,
        bars=(
            BarObservation(
                interval_start=datetime(2026, 9, 9, 13, 30, tzinfo=UTC),
                interval_end=datetime(2026, 9, 9, 14, 0, tzinfo=UTC),
                close=Decimal("100.5"),
                state=ReclaimState.RECLAIMED,
            ),
        ),
        events=(event,),
    )
    return ReclaimSnapshot(
        as_of=RECLAIM_AS_OF,
        session_date=date(2026, 9, 9),
        calculation_run_id=RUN_ID,
        created_at=STARTED,
        feed="fixture",
        price_basis=PriceBasis.RAW,
        timeframe=Timeframe.THIRTY_MINUTE,
        evaluations=(evaluation,),
        events=(event,),
    )


def _record() -> RunRecord:
    configuration = RunConfiguration(
        snapshot_as_of=AS_OF,
        feed="fixture",
        benchmark_instrument_id="HAND-P",
        sector_proxies={"HAND": "HAND-P"},
        calendar_hash="11" * 32,
        corporate_actions_hash="22" * 32,
        reclaim=ReclaimConfiguration(timeframe=Timeframe.THIRTY_MINUTE, price_basis=PriceBasis.RAW),
    )
    manifest = make_calculation_run_manifest(
        run_mode=RunMode.ORIGINAL,
        as_of=RECLAIM_AS_OF,
        dataset_manifest_hash=DATASET.manifest_hash,
        setup_id="base_reclaim",
        setup_version="v1",
        setup_definition_hash=SETUP.definition_hash,
        code_revision=CODE_REVISION,
        code_revision_dirty=False,
        dependency_lock_hash=LOCK_HASH,
        configuration_hash=run_configuration_hash(configuration),
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
        calendar_version="nyse-v1",
        tzdata_version="2026c",
        canonical_output_contract_version=CANONICAL_OUTPUT_CONTRACT_VERSION,
    )
    return make_run_record(
        manifest=manifest,
        execution=RunExecution(calculation_run_id=RUN_ID, started_at=STARTED, finished_at=FINISHED),
        configuration=configuration,
        dataset_manifest=DATASET,
        result_hash=RESULT_HASH,
    )


def _note(**changes: Any) -> NoteInput:
    fields: dict[str, Any] = {
        "source_id": "owner-notes",
        "display_name": "Owner notes",
        "rights_display": True,
        "content_revision_id": "note-1-r1",
        "published_at": datetime(2026, 9, 9, 1, 10, tzinfo=UTC),
        "note_ready_at": datetime(2026, 9, 9, 1, 12, tzinfo=UTC),
        "note_text": NOTE_TEXT,
        "claim": LLMExtractedRawData(
            source_revision_id="note-1-r1",
            extraction_run_id="xr-1",
            raw_value_text="above 100",
            evidence_start=13,
            evidence_end=22,
            published_at=None,
            received_at=datetime(2026, 9, 9, 1, 12, tzinfo=UTC),
        ),
        "claim_ready_at": datetime(2026, 9, 9, 1, 13, tzinfo=UTC),
        "extraction_finished_at": datetime(2026, 9, 9, 1, 13, tzinfo=UTC),
        "extractor_type": "fixture",
    }
    fields.update(changes)
    return NoteInput(**fields)


def _original(
    *,
    snapshot: CandidateSnapshot | None = None,
    reclaim: ReclaimSnapshot | None = None,
    note: NoteInput | None = None,
    record: RunRecord | None = None,
    provenance: Provenance = PROVENANCE,
) -> Report:
    return build_original_report(
        record=_record() if record is None else record,
        result=EvaluationResult(
            snapshot=_snapshot() if snapshot is None else snapshot,
            reclaim=_reclaim() if reclaim is None else reclaim,
        ),
        setup=SETUP,
        provenance=provenance,
        note=_note() if note is None else note,
    )


def _document(report: Report) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(report_json_bytes(report))
    return document


REPLAYER = ReplayExecution(
    calculation_run_id="run-replayer",
    started_at=datetime(2026, 9, 14, 9, 0, tzinfo=UTC),
    finished_at=datetime(2026, 9, 14, 9, 0, 1, tzinfo=UTC),
    code_revision=CODE_REVISION,
    code_revision_dirty=False,
    dependency_lock_hash=LOCK_HASH,
)


def _replay(
    status: ReplayStatus,
    *,
    with_result: bool,
    setup: SetupDefinition = SETUP,
    execution: ReplayExecution = REPLAYER,
    snapshot: CandidateSnapshot | None = None,
    reclaim: ReclaimSnapshot | None = None,
) -> Report:
    record = _record()
    result = (
        EvaluationResult(
            snapshot=_snapshot() if snapshot is None else snapshot,
            reclaim=_reclaim() if reclaim is None else reclaim,
        )
        if with_result
        else None
    )
    outcome = ReplayOutcome(
        status=status,
        record=record,
        result=result,
        result_hash=RESULT_HASH if with_result else None,
        problems=() if with_result else ("bar_file bars/HAND-A.csv (aaaa): not in the archive",),
        resolved_inputs=5 if with_result else 0,
        code_revision_matches=execution.code_revision == CODE_REVISION,
        dependency_lock_matches=execution.dependency_lock_hash == LOCK_HASH,
        inputs=None,
    )
    return build_replay_report(
        outcome=outcome,
        setup=setup,
        provenance=replace(PROVENANCE, finality_stored=False, events={}),
        execution=execution,
    )


# --- determinism, escaping and the raw/computed boundary --------------------------------------


def test_two_renders_of_one_run_are_byte_identical() -> None:
    assert report_json_bytes(_original()) == report_json_bytes(_original())
    assert report_html_bytes(_original()) == report_html_bytes(_original())
    replay = _replay(ReplayStatus.REPRODUCED, with_result=True)
    assert report_html_bytes(replay) == report_html_bytes(
        _replay(ReplayStatus.REPRODUCED, with_result=True)
    )


def test_a_script_bearing_note_stays_escaped_text() -> None:
    hostile = '<script>alert("x")</script> <img src=x onerror=alert(1)> & <a href="y">z</a>'
    report = _original(note=_note(note_text=hostile, claim=None))
    page = report_html_bytes(report).decode("utf-8")
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in page
    lowered = page.lower()
    for tag in FORBIDDEN_TAGS:
        assert tag not in lowered
    # the escaped note still spells "src=" as text; no tag of the page carries either attribute
    tags = [part.split(">", 1)[0] for part in lowered.split("<")[1:]]
    assert [tag for tag in tags if "src=" in tag or "href=" in tag] == []
    assert _document(report)["source_note"]["text"] == hostile


def test_a_claim_that_reads_like_a_pivot_changes_no_computed_cell() -> None:
    claim = LLMExtractedRawData(
        source_revision_id="note-1-r1",
        extraction_run_id="xr-1",
        raw_value_text="pivot 999.99",
        evidence_start=0,
        evidence_end=5,
        published_at=None,
        received_at=datetime(2026, 9, 9, 1, 12, tzinfo=UTC),
    )
    document = _document(_original(note=_note(claim=claim)))
    [candidate] = document["candidates"]
    assert candidate["setup"]["pivot"] == "100.00000000"
    assert document["source_note"]["claim"]["raw_value_text"] == "pivot 999.99"
    outside_notes = json.dumps({k: v for k, v in document.items() if k != "source_note"})
    assert "999.99" not in outside_notes


def test_decimal_text_is_kept_and_a_missing_value_is_never_zero() -> None:
    document = _document(_original())
    [candidate] = document["candidates"]
    [universe] = candidate["stages"]
    assert {"name": "relative_return_60", "unit": "ratio", "value": "0.10000000"} in universe[
        "values"
    ]
    assert candidate["setup"]["epsilon"] == "0.10000000"
    hand_b = next(row for row in document["instruments"] if row["instrument_id"] == "HAND-B")
    [stage] = hand_b["stages"]
    assert stage["status"] == "unknown"
    assert stage["missing"] == ["median_dollar_volume_20"]
    assert "median_dollar_volume_20" not in {cell["name"] for cell in stage["values"]}
    [bar] = document["stage_6"]["rows"][0]["bars"]
    assert bar["close"] == "100.50000000"


# --- outcome headlines -----------------------------------------------------------------------


def test_the_headline_separates_candidates_empty_insufficient_data_and_data_failure() -> None:
    candidates = _document(_original())["outcome"]
    assert candidates["kind"] == OutcomeKind.CANDIDATES.value == "candidates"
    assert any("unknown" in notice for notice in candidates["notices"])
    empty = _document(
        _original(
            snapshot=_snapshot(with_row=False, hand_b=StageStatus.FAIL),
            reclaim=_reclaim(with_row=False),
        )
    )["outcome"]
    insufficient = _document(
        _original(snapshot=_snapshot(with_row=False), reclaim=_reclaim(with_row=False))
    )["outcome"]
    failure = _document(_replay(ReplayStatus.NON_REPRODUCIBLE, with_result=False))["outcome"]
    assert empty["kind"] == "valid_empty"
    assert insufficient["kind"] == "insufficient_data"
    assert "no eligible" not in insufficient["headline"].lower()
    assert failure["kind"] == "data_failure"
    assert "not in the archive" in json.dumps(failure)


UNKNOWN_SECTOR = SectorEvaluation(
    sector="HAND",
    proxy_instrument_id="HAND-P",
    status=StageStatus.UNKNOWN,
    reason_code=ReasonCode.SECTOR_BREADTH_UNKNOWN,
    selected=False,
    selection_rank=None,
    relative_strength=Decimal("0.05000000"),
    breadth=None,
    member_count=1,
    above_count=None,
    thresholds=(),
)
UNKNOWN_NOTICE = (
    "{} instrument evaluation(s) are unknown for want of data; an unknown is never counted as a "
    "pass or a fail."
)
SECTOR_NOTICE = "1 sector evaluation(s) are unknown for want of data."


def test_a_setup_that_fails_beside_an_unknown_sector_decides_the_instrument() -> None:
    # HAND-A is the one universe member: its sector is unknown, its base too wide, and stage 5
    # lets the failure win over the unknown; nothing else was evaluated
    snapshot = replace(
        _snapshot(with_row=False),
        sectors=(UNKNOWN_SECTOR,),
        evaluations=(
            _evaluation(Stage.UNIVERSE, "HAND-A", StageStatus.PASS),
            _evaluation(
                Stage.SECTOR,
                "HAND-A",
                StageStatus.UNKNOWN,
                ReasonCode.SECTOR_BREADTH_UNKNOWN,
                missing=("breadth",),
            ),
            _evaluation(Stage.CONSOLIDATION, "HAND-A", StageStatus.FAIL, ReasonCode.BASE_TOO_WIDE),
            _evaluation(Stage.SETUP, "HAND-A", StageStatus.FAIL, ReasonCode.PRIOR_STAGE_FAILED),
        ),
        stage_counts=(
            StageCounts(Stage.UNIVERSE, passed=1, failed=0, unknown=0),
            StageCounts(Stage.SECTOR, passed=0, failed=0, unknown=1),
            StageCounts(Stage.CONSOLIDATION, passed=0, failed=1, unknown=0),
            StageCounts(Stage.SETUP, passed=0, failed=1, unknown=0),
        ),
    )
    outcome = _document(_original(snapshot=snapshot, reclaim=_reclaim(with_row=False)))["outcome"]
    assert outcome["kind"] == "valid_empty"
    assert outcome["headline"].startswith("Valid empty result: ")
    assert outcome["notices"] == [UNKNOWN_NOTICE.format(1), SECTOR_NOTICE]


def test_a_setup_left_unknown_counts_its_instrument_as_undecided() -> None:
    # HAND-A's sector and leader stages are unknown, so stage 5 is unknown: three unknown
    # evaluations and one unknown sector leave one instrument undecided; HAND-B failed
    snapshot = replace(
        _snapshot(with_row=False),
        sectors=(UNKNOWN_SECTOR,),
        evaluations=(
            _evaluation(Stage.UNIVERSE, "HAND-A", StageStatus.PASS),
            _evaluation(
                Stage.UNIVERSE, "HAND-B", StageStatus.FAIL, ReasonCode.UNIVERSE_PRICE_BELOW_MIN
            ),
            _evaluation(
                Stage.SECTOR,
                "HAND-A",
                StageStatus.UNKNOWN,
                ReasonCode.SECTOR_BREADTH_UNKNOWN,
                missing=("breadth",),
            ),
            _evaluation(
                Stage.LEADER,
                "HAND-A",
                StageStatus.UNKNOWN,
                ReasonCode.LEADER_CUT_UNKNOWN,
                missing=("relative_return_60",),
            ),
            _evaluation(
                Stage.SETUP,
                "HAND-A",
                StageStatus.UNKNOWN,
                ReasonCode.PRIOR_STAGE_UNKNOWN,
                missing=("prior_stages",),
            ),
        ),
        stage_counts=(
            StageCounts(Stage.UNIVERSE, passed=1, failed=1, unknown=0),
            StageCounts(Stage.SECTOR, passed=0, failed=0, unknown=1),
            StageCounts(Stage.LEADER, passed=0, failed=0, unknown=1),
            StageCounts(Stage.SETUP, passed=0, failed=0, unknown=1),
        ),
    )
    outcome = _document(_original(snapshot=snapshot, reclaim=_reclaim(with_row=False)))["outcome"]
    assert outcome["kind"] == "insufficient_data"
    assert outcome["headline"] == (
        "No candidates, and not a valid empty result: at the daily cutoff "
        "2026-09-08T20:05:00.000000Z 1 instrument(s) lack the data to decide their candidacy."
    )
    assert outcome["notices"] == [UNKNOWN_NOTICE.format(3), SECTOR_NOTICE]


def test_instruments_cut_by_the_row_limit_are_listed_in_engine_order() -> None:
    plain = _original()
    assert _document(plain)["beyond_limit"] == []
    assert _document(plain)["outcome"]["headline"] == (
        "1 candidate(s) on the watchlist at the daily cutoff 2026-09-08T20:05:00.000000Z."
    )
    assert "<h2>Beyond the row limit</h2>" not in report_html_bytes(plain).decode()
    report = _original(snapshot=replace(_snapshot(), beyond_limit=("HAND<C>", "HAND-D")))
    document = _document(report)
    sentence = "The stock cleared every stage but ranks beyond the displayed rows."
    assert document["beyond_limit"] == [
        {"instrument_id": "HAND<C>", "reason_code": "rank_beyond_limit", "reason_text": sentence},
        {"instrument_id": "HAND-D", "reason_code": "rank_beyond_limit", "reason_text": sentence},
    ]
    assert document["outcome"]["headline"] == (
        "1 candidate(s) on the watchlist at the daily cutoff 2026-09-08T20:05:00.000000Z; "
        "2 more instrument(s) cleared every stage but rank beyond the row limit."
    )
    page = report_html_bytes(report).decode()
    assert "<h2>Beyond the row limit</h2>" in page
    assert "HAND&lt;C&gt;" in page and "HAND<C>" not in page
    assert page.index("HAND&lt;C&gt;") < page.index("HAND-D")


# --- provenance on every row -----------------------------------------------------------------

ROW_IDENTIFIERS = {
    "calculation_run_id": RUN_ID,
    "setup_id": "base_reclaim",
    "setup_version": "v1",
    "dataset_id": "hand",
    "dataset_version": "1",
    "code_revision": CODE_REVISION,
    "code_revision_dirty": False,
    "dependency_lock_hash": LOCK_HASH,
    "snapshot_as_of": "2026-09-08T20:05:00.000000Z",
    "as_of": "2026-09-09T20:05:00.000000Z",
}


def test_every_row_links_to_the_run_setup_dataset_code_and_raw_inputs() -> None:
    record = _record()
    document = _document(_original())
    rows = [*document["candidates"], *document["instruments"], *document["sectors"]]
    assert len(rows) == 4
    for row in rows:
        provenance = row["provenance"]
        for name, value in ROW_IDENTIFIERS.items():
            assert provenance[name] == value
        assert provenance["run_manifest_hash"] == record.manifest.manifest_hash
        assert provenance["setup_definition_hash"] == SETUP.definition_hash
        assert provenance["dataset_manifest_hash"] == DATASET.manifest_hash
        assert provenance["configuration_hash"] == record.manifest.configuration_hash
    [candidate] = document["candidates"]
    assert candidate["provenance"]["raw_inputs"] == [
        {"content_hash": HASH_A, "input_kind": "bar_file", "input_ref": "bars/HAND-A.csv"}
    ]
    [sector] = document["sectors"]
    assert sector["provenance"]["raw_inputs"][0]["content_hash"] == HASH_P
    # issue #7 renamed the run block's session_list_hash to calendar_hash: a new report version
    assert document["report_version"] == "report-v2"
    run = document["run"]
    assert run["calendar_hash"] == "11" * 32
    assert (run["calendar_version"], run["tzdata_version"]) == ("nyse-v1", "2026c")
    assert run["corporate_actions_hash"] == "22" * 32
    assert run["result_hash"] == RESULT_HASH


def test_an_event_names_its_closing_revision_and_the_stored_trigger() -> None:
    document = _document(_original())
    [row] = document["stage_6"]["rows"]
    assert (row["state"], row["final"], row["finality"]) == ("reclaimed", True, "stored")
    [event] = row["events"]
    assert event["closing_revision"] == {
        "content_hash": "66" * 32,
        "key": "HAND-A|fixture|1m|2026-09-09T13:59:00.000000Z|raw",
    }
    assert event["stored"]["triggering_bar_revision_id"] == 4242
    assert event["stored"]["recorded_by_run"] == RUN_ID
    assert event["stored"]["trigger_moved"] is False
    replayed = _document(_replay(ReplayStatus.REPRODUCED, with_result=True))
    [replay_row] = replayed["stage_6"]["rows"]
    assert replay_row["finality"] == "derived, not stored"
    assert replay_row["events"][0]["stored"] is None


def test_a_trigger_revision_that_moved_shows_both_revision_ids() -> None:
    view = PROVENANCE.events[EVENT_KEY]
    moved = replace(PROVENANCE, events={EVENT_KEY: replace(view, observed_bar_revision_id=4243)})
    report = _original(provenance=moved)
    [event] = _document(report)["stage_6"]["rows"][0]["events"]
    assert event["stored"]["triggering_bar_revision_id"] == 4242
    assert event["stored"]["observed_bar_revision_id"] == 4243
    assert event["stored"]["trigger_moved"] is True
    page = report_html_bytes(report).decode()
    assert "<tr><th>triggering bar revision</th><td><code>4242</code></td></tr>" in page
    assert "<tr><th>this run&#x27;s closing revision</th><td><code>4243</code></td></tr>" in page
    assert "<tr><th>trigger moved since recorded</th><td>true</td></tr>" in page


def test_every_stage_6_row_carries_the_provenance_of_its_instrument() -> None:
    record = _record()
    report = _original()
    [row] = _document(report)["stage_6"]["rows"]
    provenance = row["provenance"]
    for name, value in ROW_IDENTIFIERS.items():
        assert provenance[name] == value
    assert provenance["run_manifest_hash"] == record.manifest.manifest_hash
    assert provenance["raw_inputs"] == [
        {"content_hash": HASH_A, "input_kind": "bar_file", "input_ref": "bars/HAND-A.csv"}
    ]
    assert provenance["computed_by"] is None
    assert [event["instrument_id"] for event in row["events"]] == ["HAND-A"]
    # one provenance block per row: a candidate, two instruments, a sector and a stage-6 row
    assert report_html_bytes(report).decode().count("<summary>provenance</summary>") == 5


def test_replay_rows_keep_the_recorded_ids_and_name_the_replay_that_computed_them() -> None:
    revision = "fedcba9876543210fedcba9876543210fedcba98"
    execution = replace(
        REPLAYER, code_revision=revision, code_revision_dirty=True, dependency_lock_hash="77" * 32
    )
    report = _replay(ReplayStatus.REPRODUCED, with_result=True, execution=execution)
    document = _document(report)
    rows = [
        *document["candidates"],
        *document["instruments"],
        *document["sectors"],
        *document["stage_6"]["rows"],
    ]
    assert len(rows) == 5
    for row in rows:
        provenance = row["provenance"]
        for name, value in ROW_IDENTIFIERS.items():
            assert provenance[name] == value
        assert provenance["computed_by"] == {
            "calculation_run_id": "run-replayer",
            "code_revision": revision,
            "code_revision_dirty": True,
            "dependency_lock_hash": "77" * 32,
        }
    page = report_html_bytes(report).decode()
    computed = f"<tr><th>computed by</th><td><code>run-replayer {revision}</code></td></tr>"
    assert page.count(computed) == 5
    original = _original()
    for key in ("candidates", "instruments", "sectors"):
        for row in _document(original)[key]:
            assert row["provenance"]["computed_by"] is None
    original_page = report_html_bytes(original).decode()
    assert original_page.count("<tr><th>computed by</th><td>the recorded run</td></tr>") == 5


# --- labels ----------------------------------------------------------------------------------


def test_the_replay_report_is_labelled_an_observation_not_a_live_signal() -> None:
    replay = report_html_bytes(_replay(ReplayStatus.REPRODUCED, with_result=True)).decode()
    original = report_html_bytes(_original()).decode()
    assert f"Replay observation of run {RUN_ID} — not a live entry signal" in replay
    assert "Original run" not in replay
    assert "not a live entry signal" not in original
    assert f"Original run {RUN_ID}" in original
    assert "not investment advice" in original
    replayed = _document(_replay(ReplayStatus.REPRODUCED, with_result=True))
    assert replayed["replay"]["execution"]["calculation_run_id"] == "run-replayer"
    assert replayed["replay"]["status"] == "reproduced"
    assert replayed["source_note"]["shown"] is False


def test_a_setup_file_that_is_not_the_recorded_one_leaves_the_approval_unknown() -> None:
    foreign = replace(
        SETUP,
        definition_hash="0" * 64,
        approved_by="x",
        approved_at=datetime(2026, 9, 12, tzinfo=UTC),
    )
    report = _replay(ReplayStatus.INCOMPATIBLE, with_result=False, setup=foreign)
    setup = _document(report)["run"]["setup"]
    assert setup["definition_hash"] == SETUP.definition_hash
    assert setup["matches_record"] is False
    assert (setup["approved_by"], setup["approved_at"]) == (None, None)
    [line] = [line for line in report.banner if line.startswith("Setup ")]
    assert "approval are unknown" in line
    assert "unreviewed" not in line
    page = report_html_bytes(report).decode()
    assert SETUP.definition_hash in page
    assert "unreviewed" not in page
    original = _original()
    recorded = _document(original)["run"]["setup"]
    assert recorded["matches_record"] is True
    assert (recorded["approved_by"], recorded["approved_at"]) == (None, None)
    assert any("approved_by null (unreviewed)" in line for line in original.banner)


# --- the display right and the information cutoff --------------------------------------------


def test_the_note_is_shown_only_with_the_display_right_and_once_ready() -> None:
    shown = _document(_original())["source_note"]
    assert shown["shown"] is True and shown["text"] == NOTE_TEXT
    assert shown["claim"]["shown"] is True
    assert shown["claim"]["evidence_text"] == "above 100"
    assert shown["claim"]["extractor_type"] == "fixture"
    refused = _document(_original(note=_note(rights_display=False)))["source_note"]
    assert refused["shown"] is False and refused["text"] is None
    assert "display" in refused["statement"]
    late = _document(_original(note=_note(note_ready_at=datetime(2026, 9, 10, tzinfo=UTC))))
    assert late["source_note"]["shown"] is False and late["source_note"]["text"] is None
    # the note is ready before the cutoff, the claim only after it: the claim is withheld
    between = _note(
        claim_ready_at=datetime(2026, 9, 9, 20, 6, tzinfo=UTC),
        extraction_finished_at=datetime(2026, 9, 9, 20, 6, tzinfo=UTC),
    )
    split = _document(_original(note=between))["source_note"]
    assert split["shown"] is True
    assert split["claim"]["shown"] is False and split["claim"]["raw_value_text"] is None


# --- the reason vocabulary and the module boundary ------------------------------------------


def test_every_reason_code_has_a_template_that_claims_no_money_flow_or_institutions() -> None:
    assert set(REASON_TEXT) == set(ReasonCode)
    for code, text in REASON_TEXT.items():
        assert text.endswith("."), code
        assert "money flow" not in text.lower(), code
        assert "institution" not in text.lower(), code


def test_the_interval_missing_sentence_names_the_completeness_instant() -> None:
    # Issue #13: a gap exists only from the session's close plus the completion wait; the row's
    # finality arrives as data, so the sentence claims none
    assert REASON_TEXT[ReasonCode.INTERVAL_MISSING] == (
        "A 30-minute interval is still missing after the session's close and its completion "
        "wait: a data gap."
    )


def test_the_applied_thresholds_and_the_reason_sentences_are_shown() -> None:
    [candidate] = _document(_original())["candidates"]
    [universe] = candidate["stages"]
    assert universe["thresholds"] == [{"name": "min_close", "unit": "price", "value": "5.00000000"}]
    empty = _original(
        snapshot=_snapshot(with_row=False, hand_b=StageStatus.FAIL),
        reclaim=_reclaim(with_row=False),
    )
    rows = {row["instrument_id"]: row for row in _document(empty)["instruments"]}
    [stage] = rows["HAND-B"]["stages"]
    assert (stage["status"], stage["reason_code"]) == ("fail", "universe_price_below_min")
    assert stage["reason_text"] == "The raw close is below the universe's minimum price."
    page = report_html_bytes(empty).decode()
    assert "<div>min_close = 5.00000000 price</div>" in page
    assert "<div>The raw close is below the universe&#x27;s minimum price.</div>" in page


FORBIDDEN_IMPORTS = frozenset(
    {
        "socket",
        "subprocess",
        "urllib",
        "http",
        "asyncio",
        "requests",
        "httpx",
        "openai",
        "anthropic",
        "ssl",
        "smtplib",
        "ftplib",
        "xmlrpc",
        "webbrowser",
        "psycopg",
    }
)
ALLOWED_SWING_IMPORTS = frozenset(
    {
        "swing.calculation.contracts",
        "swing.calculation.numeric",
        "swing.calculation.reasons",
        "swing.calculation.setup",
        "swing.calculation.timebase",
        "swing.calculation.types",
        "swing.replay.original",
        "swing.replay.record",
        "swing.reporting.artifacts",
        "swing.reporting.model",
        "swing.reporting.render",
        "swing.reporting.templates",
    }
)


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
    return names


@pytest.mark.parametrize(
    "module", [swing.reporting.model, swing.reporting.render, swing.reporting.templates]
)
def test_reporting_imports_no_network_process_storage_or_evaluation_module(module: Any) -> None:
    """Reporting renders what the engine computed: no evaluation module, no storage adapter."""
    imported = _imports(Path(module.__file__))
    assert {name.split(".")[0] for name in imported}.isdisjoint(FORBIDDEN_IMPORTS)
    assert {name for name in imported if name.startswith("swing")} <= ALLOWED_SWING_IMPORTS


@pytest.mark.parametrize("field", ["sector_relative_strength", "base_width"])
def test_a_v2_row_with_a_null_value_is_refused_naming_the_version(field: str) -> None:
    """Issue #36, owner decision 3 of 2026-10-12: until #41 gives `canonical-output-v2` results
    their report, a watchlist row whose sector relative strength or base width is null (context
    under the `gates` key, which only a v2 result carries) is refused with a `ContractError`
    naming the version, the row and the value, so report-v2 keeps its shape. The same v2 row with
    both values known renders as before. The hand snapshot leaves the version at its default,
    the v1 constant's text (`types.py` cannot import `contracts`), pinned here because the
    review's mutant swapping that literal survived every other test."""
    snapshot = _snapshot()
    assert snapshot.canonical_output_contract_version == CANONICAL_OUTPUT_CONTRACT_VERSION
    [row] = snapshot.watchlist
    null_row = (
        replace(row, sector_relative_strength=None)
        if field == "sector_relative_strength"
        else replace(row, base_width=None)
    )
    gated = replace(
        snapshot, canonical_output_contract_version="canonical-output-v2", watchlist=(null_row,)
    )
    with pytest.raises(ContractError, match=f"^the canonical-output-v2 row HAND-A has no {field}"):
        _original(snapshot=gated)
    known = replace(snapshot, canonical_output_contract_version="canonical-output-v2")
    [candidate] = _document(_original(snapshot=known))["candidates"]
    ranking = candidate["ranking"]
    assert (ranking["sector_relative_strength"], ranking["base_width"]) == (
        "0.05000000",
        "0.03000000",
    )


@pytest.mark.parametrize("field", ["sector_relative_strength", "base_width"])
def test_a_replay_report_refuses_a_v2_row_with_a_null_value_too(field: str) -> None:
    """The #36 review's C2: `build_replay_report` reaches the same check as
    `build_original_report` through `_result_parts`, so a reproduced replay whose result carries a
    `canonical-output-v2` row with a null value is refused with the same `ContractError`, and the
    same row with both values known renders, the replay label kept."""
    snapshot = _snapshot()
    [row] = snapshot.watchlist
    null_row = (
        replace(row, sector_relative_strength=None)
        if field == "sector_relative_strength"
        else replace(row, base_width=None)
    )
    gated = replace(
        snapshot, canonical_output_contract_version="canonical-output-v2", watchlist=(null_row,)
    )
    with pytest.raises(ContractError, match=f"^the canonical-output-v2 row HAND-A has no {field}"):
        _replay(ReplayStatus.REPRODUCED, with_result=True, snapshot=gated)
    known = replace(snapshot, canonical_output_contract_version="canonical-output-v2")
    report = _document(_replay(ReplayStatus.REPRODUCED, with_result=True, snapshot=known))
    [candidate] = report["candidates"]
    assert (report["kind"], candidate["ranking"][field]) == (
        "replay",
        "0.05000000" if field == "sector_relative_strength" else "0.03000000",
    )


def test_a_v2_row_context_block_changes_no_byte_of_either_report() -> None:
    """Issue #37 (C3 of its review, 2026-10-13): until #41 renders it, report-v2 reads no context
    value. A v2 hand snapshot whose row carries a context block (a value, a null and the jump's
    date) renders the same `report.json` and `report.html` bytes as the same snapshot without one,
    through the original and the replay builder; #36's refusal of a null row value still fires
    beside a block."""
    snapshot = replace(_snapshot(), canonical_output_contract_version="canonical-output-v2")
    [row] = snapshot.watchlist
    block = (
        ContextValue("distance_to_ema_9", Decimal("0.01159420"), UNIT_RATIO),
        ContextValue("relative_volume_50", None, UNIT_RATIO),
        ContextValue("largest_jump_60_date", date(2026, 7, 16), UNIT_DATE),
    )

    def rendered(candidates: CandidateSnapshot) -> list[bytes]:
        original = _original(snapshot=candidates)
        replayed = _replay(ReplayStatus.REPRODUCED, with_result=True, snapshot=candidates)
        return [
            render(report)
            for report in (original, replayed)
            for render in (report_json_bytes, report_html_bytes)
        ]

    assert rendered(replace(snapshot, watchlist=(replace(row, context=block),))) == rendered(
        snapshot
    )
    null_row = replace(row, context=block, base_width=None)
    with pytest.raises(
        ContractError, match="^the canonical-output-v2 row HAND-A has no base_width"
    ):
        _original(snapshot=replace(snapshot, watchlist=(null_row,)))


@pytest.mark.parametrize("vwap", [Decimal("100.29933333"), None], ids=["known-vwap", "null-vwap"])
def test_the_reference_levels_beside_a_v2_event_change_no_byte_of_either_report(
    vwap: Decimal | None,
) -> None:
    """Issue #38 (C3 of its review, 2026-10-13): until #41 renders them, report-v2 reads no
    reference level. A v2 hand result whose event carries `reference_levels` (the session low
    99.10, `d`'s low 99.35 and a known or a null VWAP) renders the same `report.json` and
    `report.html` bytes as the same result without them, through the original and the replay
    builder."""
    snapshot = replace(_snapshot(), canonical_output_contract_version="canonical-output-v2")
    reclaim = _reclaim()
    levels = ReferenceLevels(
        session_low_to_signal=Decimal("99.10000000"),
        previous_session_low=Decimal("99.35000000"),
        session_vwap_to_signal=vwap,
    )
    leveled = replace(
        reclaim,
        events=tuple(replace(event, reference_levels=levels) for event in reclaim.events),
        evaluations=tuple(
            replace(row, events=tuple(replace(e, reference_levels=levels) for e in row.events))
            for row in reclaim.evaluations
        ),
    )
    assert leveled.events and all(event.reference_levels == levels for event in leveled.events)

    def rendered(stage_6: ReclaimSnapshot) -> list[bytes]:
        original = _original(snapshot=snapshot, reclaim=stage_6)
        replayed = _replay(
            ReplayStatus.REPRODUCED, with_result=True, snapshot=snapshot, reclaim=stage_6
        )
        return [
            render(report)
            for report in (original, replayed)
            for render in (report_json_bytes, report_html_bytes)
        ]

    assert rendered(leveled) == rendered(reclaim)
