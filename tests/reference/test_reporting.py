"""Independent references for the static HTML and JSON reports of issue #5.

Every input is hand-built: a two-stock snapshot (`HAND-A` passes and is the one watchlist row,
`HAND-B` is UNKNOWN or FAILs in the universe), one sector, a stage-6 row with one reclaim bar
and its event, a hand-written note and claim. The expected texts are the decimal-v1 renderings
of those hand values (eight decimals), the owner's banner and label wording (ADR, issue #5),
and relations the design fixes: the same inputs give the same bytes, untrusted text stays text,
a claim never reaches a computed cell, a data shortage is never reported as an empty result.
"""

import ast
import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from golden_master import BASELINE_RESULT_HASH
from test_replay import EVENT_KEY as DEMO_EVENT_KEY
from test_replay import FIXTURE_DIR, STAGE_6_AND_REPLAY_MODULES, STARTED_AT, _fill, _run
from test_replay import FORBIDDEN_IMPORTS as REPLAY_FORBIDDEN_IMPORTS
from test_replay import _record as _demo_record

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
    FunnelStep,
    ReasonCode,
    ReclaimState,
    Stage,
    StageStatus,
)
from swing.calculation.result import canonical_result_hash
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
    FunnelCount,
    FunnelEvaluation,
    GateFunnel,
    LLMExtractedRawData,
    MarketGate,
    MarketLegs,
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
from swing.infrastructure.archive import RawArchive
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.dataset import load_manifest
from swing.replay.original import (
    ReplayOutcome,
    ReplayStatus,
    evaluate_recorded_inputs,
    resolve_recorded_inputs,
)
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


def _record(contract_version: str = CANONICAL_OUTPUT_CONTRACT_VERSION) -> RunRecord:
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
        canonical_output_contract_version=contract_version,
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
    record: RunRecord | None = None,
) -> Report:
    record = _record() if record is None else record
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


REPORTING_MODULES = (swing.reporting.model, swing.reporting.render, swing.reporting.templates)


@pytest.mark.parametrize("module", REPORTING_MODULES)
def test_reporting_imports_no_network_process_storage_or_evaluation_module(module: Any) -> None:
    """Reporting renders what the engine computed: no evaluation module, no storage adapter."""
    imported = _imports(Path(module.__file__))
    assert {name.split(".")[0] for name in imported}.isdisjoint(FORBIDDEN_IMPORTS)
    assert {name for name in imported if name.startswith("swing")} <= ALLOWED_SWING_IMPORTS


@pytest.mark.parametrize(
    "module", [*STAGE_6_AND_REPLAY_MODULES, *REPORTING_MODULES], ids=lambda module: module.__name__
)
def test_a_guarded_module_loads_no_network_or_process_module_in_a_fresh_interpreter(
    module: Any,
) -> None:
    """Issue #47 (owner decision of 2026-10-15): this guard and `test_replay`'s read direct
    imports only, so a module reaching `subprocess` through another (a `RunContext` holding the
    provenance module's `CodeIdentity`) would pass both. A fresh interpreter (`-I`: no `PYTHON*`
    variable, user site or working directory) imports each module the two guards list and prints
    every name either forbids that it then holds (measured on 1aad22c and 8ca1271: none)."""
    forbidden = sorted(FORBIDDEN_IMPORTS | REPLAY_FORBIDDEN_IMPORTS)
    probe = (
        f"import importlib, sys; importlib.import_module({module.__name__!r}); "
        f"print(sorted({{name.split('.')[0] for name in sys.modules}} & set({forbidden!r})))"
    )
    completed = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert (completed.returncode, completed.stdout, completed.stderr) == (0, "[]\n", "")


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


# --- the v1 report keeps its bytes (issue #41 case 9) -------------------------------------------

# The demo's two stage-6 rows are final (fixtures/demo/README.md: SYN-A1 reclaims at 16:00:00Z,
# SYN-A2 never closes below the band and expires) and SYN-A1's event key is the fixture's; the
# stored ids and the one raw input are hand values, as in `PROVENANCE`.
DEMO_PROVENANCE = Provenance(
    raw_inputs={"SYN-A1": (RawInput("bar_file", "bars/daily/SYN-A1.raw.csv", HASH_A),)},
    finality={"SYN-A1": True, "SYN-A2": True},
    finality_stored=True,
    events={
        DEMO_EVENT_KEY: StoredEventView(
            signal_event_id=1,
            recorded_by_run="run-original",
            recorded_here=True,
            triggering_bar_revision_id=101,
            event_time=datetime(2026, 8, 28, 16, 0, tzinfo=UTC),
            observed_bar_revision_id=101,
        )
    },
)
# sha256 of `_demo_report`'s report.json (77,446 bytes) and report.html (79,233 bytes), measured on
# 8777def before #41 changed reporting (worklog 2026-10-15): a regression pin of report-v2's bytes,
# as the golden master pins the result, not a value derived by hand
DEMO_REPORT_JSON_SHA256 = "6fd7ec83eac5dff2a3f56f7cf28a58574d55c98ecb92321bf715e849064064c0"
DEMO_REPORT_HTML_SHA256 = "61608168ac512380a75a40326f4131bef3d6aa0c7aa857ce566f935e80b7a336"


def _demo_report(archive_dir: Path) -> Report:
    """The demo fixture's original report from fixed inputs: `test_replay`'s record (run
    `run-original` and its instants) and archive, the shipped setup and `DEMO_PROVENANCE`."""
    dataset = load_manifest(FIXTURE_DIR / "manifest.json", schema_dir=ROOT / "schemas").manifest
    archive = RawArchive(archive_dir)
    _fill(archive, dataset)
    record = _demo_record(dataset)
    result = evaluate_recorded_inputs(
        resolve_recorded_inputs(record, read_object=archive.read),
        record,
        setup=SETUP,
        run=_run("run-original", STARTED_AT),
    )
    assert canonical_result_hash(result) == BASELINE_RESULT_HASH
    return build_original_report(
        record=record, result=result, setup=SETUP, provenance=DEMO_PROVENANCE, note=None
    )


def test_the_demo_fixtures_v1_report_keeps_report_v2_and_its_bytes(tmp_path: Path) -> None:
    """Issue #41 case 9: a run recorded as `canonical-output-v1` keeps `report-v2` and every byte
    of both renderings. The report is built from the golden-master result (its hash is
    `BASELINE_RESULT_HASH`, so the fixture, the setup, the configuration and the event key are the
    pinned ones) and pinned by sha256; the watchlist SYN-A1, SYN-A2 is the fixture README's."""
    report = _demo_report(tmp_path)
    document = _document(report)
    assert document["report_version"] == "report-v2"
    assert [row["instrument_id"] for row in document["candidates"]] == ["SYN-A1", "SYN-A2"]
    assert hashlib.sha256(report_json_bytes(report)).hexdigest() == DEMO_REPORT_JSON_SHA256
    assert hashlib.sha256(report_html_bytes(report)).hexdigest() == DEMO_REPORT_HTML_SHA256


# --- canonical-output-v2 results: report-v3 (issue #41) -----------------------------------------

V2 = "canonical-output-v2"
# A v2 stage-5 evaluation's thresholds: the market section's ceiling, then the setup rule's (the
# v1 references 0.03 and 0.1), each quantised once at the contract boundary (17 -> 17.00000000).
MAX_VOLATILITY = ThresholdValue("max_volatility_close", Decimal("17.00000000"), "price")
SETUP_THRESHOLDS = (
    MAX_VOLATILITY,
    ThresholdValue("max_pivot_distance", Decimal("0.03000000"), "ratio"),
    ThresholdValue("epsilon_atr_multiple", Decimal("0.10000000"), "ratio"),
)
# Case 1's market, design 07's definitions: the index closes 249 sessions at 100.00, then 101.00,
# so its EMA50 (seeded with the SMA of the first 50 of the last 250 closes, all 100) takes one step
# off 100: (2 x 101 + 49 x 100) / 51 = 5102 / 51 = 100.0392156862... -> 100.03921569; the
# volatility index closes at 16.99, below 17.
PASSING_MARKET = (
    ("market_index_close", "101.00000000"),
    ("market_index_ema_50", "100.03921569"),
    ("volatility_close", "16.99000000"),
)
MARKET_HEADING = "<h2>Market gate (stage 5, once per run)</h2>"
# the section a gate carrying `PASSING_MARKET` gives (cases 1 and 8), typed from the values above:
# both legs hold, so the gate records no reason and the section no statement (#57, owner)
PASSING_MARKET_SECTION: dict[str, Any] = {
    "statement": None,
    "index": {
        "value": {"name": "market_index_close", "unit": "price", "value": "101.00000000"},
        "edge": "strictly above",
        "reference": {"name": "market_index_ema_50", "unit": "price", "value": "100.03921569"},
        "missing": [],
        "status": "pass",
    },
    "volatility": {
        "value": {"name": "volatility_close", "unit": "price", "value": "16.99000000"},
        "edge": "strictly below",
        "reference": {"name": "max_volatility_close", "unit": "price", "value": "17.00000000"},
        "missing": [],
        "status": "pass",
    },
    "reason_code": None,
    "reason_text": None,
}


def _setup_stage(
    status: StageStatus = StageStatus.PASS,
    reason: ReasonCode | None = None,
    *,
    instrument_id: str = "HAND-A",
    market: tuple[tuple[str, str], ...] = PASSING_MARKET,
    missing: tuple[str, ...] = (),
) -> FunnelEvaluation:
    """A v2 stage-5 evaluation: the market values first, as the engine records them (#35), then
    the pivot distance (0.01, inside the 0.03 reference); a market value the caller leaves out
    of `market` it names in `missing`."""
    return FunnelEvaluation(
        stage=Stage.SETUP,
        instrument_id=instrument_id,
        status=status,
        reason_code=reason,
        values=(
            *(_value(name, text, "price", instrument_id) for name, text in market),
            _value("pivot_distance", "0.01000000", "ratio", instrument_id),
        ),
        thresholds=SETUP_THRESHOLDS,
        missing=missing,
    )


def _gate(
    legs: tuple[StageStatus, StageStatus] = (StageStatus.PASS, StageStatus.PASS),
    pair: tuple[StageStatus, ReasonCode | None] = (StageStatus.PASS, None),
    *,
    market: tuple[tuple[str, str], ...] = PASSING_MARKET,
    missing: tuple[str, ...] = (),
) -> MarketGate:
    """A run's market gate as the engine carries it (#57): these leg verdicts and this pair, these
    values in stage 5's order, the volatility close stamped VOL's and the index's IDX's, and the
    17.00000000 maximum; a value the caller leaves out of `market` it names in `missing`."""
    return MarketGate(
        legs=MarketLegs(*legs),
        status=pair[0],
        reason_code=pair[1],
        values=tuple(
            _value(name, text, "price", "VOL" if name == "volatility_close" else "IDX")
            for name, text in market
        ),
        thresholds=(MAX_VOLATILITY,),
        missing=missing,
    )


def _v2_snapshot(*evaluations: FunnelEvaluation, **changes: Any) -> CandidateSnapshot:
    """`_snapshot()` as a `canonical-output-v2` result with these evaluations after its two
    universe rows, in the engine's order (stage, then instrument id), and these changes."""
    snapshot = _snapshot()
    return replace(
        snapshot,
        canonical_output_contract_version=V2,
        evaluations=(*snapshot.evaluations, *evaluations),
        **changes,
    )


def _v2_original(snapshot: CandidateSnapshot, **changes: Any) -> Report:
    """The original report of a run recorded as `canonical-output-v2`."""
    return _original(snapshot=snapshot, record=_record(V2), **changes)


def _market_html(report: Report) -> str:
    """The page's market section: from its heading to the outcome's, which follows it."""
    page = report_html_bytes(report).decode()
    return page[page.index(MARKET_HEADING) : page.index("<h2>Outcome</h2>")]


def test_a_v2_run_reports_report_v3_with_the_market_values_and_their_edges() -> None:
    """Issue #41 case 1: a run recorded as `canonical-output-v2` reports `report-v3`, whose market
    section shows the gate's four market values as the snapshot carries them (#57), each edge a
    fixed word, right after the banner. Both legs hold, so the gate records no reason and the
    section gives no statement (#57, owner). The same result under a run recorded as v1 keeps
    `report-v2` with no market section: the layout follows the recorded contract version."""
    snapshot = _v2_snapshot(_setup_stage(), market=_gate())
    report = _v2_original(snapshot)
    document = _document(report)
    assert document["report_version"] == "report-v5"
    assert document["market"] == PASSING_MARKET_SECTION
    page = report_html_bytes(report).decode()
    assert page.rindex('class="banner"') < page.index(MARKET_HEADING)
    section = _market_html(report)
    for text in (
        "market_index_close = 101.00000000 price",
        "strictly above",
        "market_index_ema_50 = 100.03921569 price",
        "volatility_close = 16.99000000 price",
        "strictly below",
        "max_volatility_close = 17.00000000 price",
    ):
        assert text in section
    assert "<p>" not in section
    recorded_v1 = _original(snapshot=snapshot)
    assert _document(recorded_v1)["report_version"] == "report-v2"
    assert "market" not in _document(recorded_v1)
    assert "Market gate" not in report_html_bytes(recorded_v1).decode()


# Issue #54: a hand funnel with a different count in each field of a step, so a swapped key shows
HAND_FUNNEL = GateFunnel(
    steps=(
        FunnelCount(FunnelStep.UNIVERSE, 9, 5, 3, 1),
        FunnelCount(FunnelStep.LEADER, 5, 2, 2, 1),
        FunnelCount(FunnelStep.MARKET, 2, 0, 0, 2),
        FunnelCount(FunnelStep.SETUP, 0, 0, 0, 0),
    ),
    context=(Stage.SECTOR, Stage.CONSOLIDATION, Stage.ACCUMULATION),
)


def test_report_v4_writes_the_snapshot_s_funnel_in_its_json_alone() -> None:
    """Issue #54: a run recorded as `canonical-output-v2` writes the funnel its snapshot carries,
    as the engine counted it, under `funnel`, and the HTML page shows none of it: the page is the
    one the same report renders without a funnel. A snapshot carrying none writes null (the
    owner's round of 2026-10-17); a run recorded as v1 keeps report-v2 with no funnel key."""
    report = _v2_original(_v2_snapshot(_setup_stage(), funnel=HAND_FUNNEL))
    assert _document(report)["funnel"] == {
        "steps": [
            {"step": "universe", "reached": 9, "passed": 5, "failed": 3, "unknown": 1},
            {"step": "leader", "reached": 5, "passed": 2, "failed": 2, "unknown": 1},
            {"step": "market", "reached": 2, "passed": 0, "failed": 0, "unknown": 2},
            {"step": "setup", "reached": 0, "passed": 0, "failed": 0, "unknown": 0},
        ],
        "context": ["sector", "consolidation", "accumulation"],
    }
    assert report_html_bytes(report) == report_html_bytes(replace(report, funnel=None))
    assert _document(_v2_original(_v2_snapshot(_setup_stage())))["funnel"] is None
    recorded_v1 = _original(snapshot=_v2_snapshot(_setup_stage(), funnel=HAND_FUNNEL))
    assert "funnel" not in _document(recorded_v1)


def test_report_v5_copies_each_market_leg_s_verdict_from_the_snapshot() -> None:
    """Issue #55 (owner D1, open point 3): a run recorded as `canonical-output-v2` writes each
    market leg's verdict as its snapshot carries it, the leg's `status`, in the JSON and in a
    status column of the page's legs table, and compares nothing: the hand values pass both legs
    (101.00 over 100.03921569, 16.99 under 17), the snapshot's verdicts read fail and unknown, and
    the report writes those."""
    legs = (StageStatus.FAIL, StageStatus.UNKNOWN)
    report = _v2_original(_v2_snapshot(_setup_stage(), market=_gate(legs)))
    market = _document(report)["market"]
    assert (market["index"]["status"], market["volatility"]["status"]) == ("fail", "unknown")
    section = _market_html(report)
    assert "<th>missing</th><th>status</th></tr>" in section
    for leg, status in (("index", "fail"), ("volatility", "unknown")):
        row = section.split(f"<tr><td>{leg}</td>")[1].split("</tr>")[0]
        assert row.endswith(f"<td>{status}</td>"), leg


# Issue #41 case 2's market: the index closes at 100.00 on an EMA50 of 100.00 (250 closes of
# 100.00: equal, so not above) and the volatility index at 16.99, below 17
INDEX_FAILS_MARKET = (
    ("market_index_close", "100.00000000"),
    ("market_index_ema_50", "100.00000000"),
    ("volatility_close", "16.99000000"),
)
INDEX_FAILS_GATE = _gate(
    (StageStatus.FAIL, StageStatus.PASS),
    (StageStatus.FAIL, ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA),
    market=INDEX_FAILS_MARKET,
)
INDEX_SENTENCE = "The market index does not close above its exponential moving average."
INDEX_FAILS_SECTION: dict[str, Any] = {
    "statement": None,
    "index": {
        "value": {"name": "market_index_close", "unit": "price", "value": "100.00000000"},
        "edge": "strictly above",
        "reference": {"name": "market_index_ema_50", "unit": "price", "value": "100.00000000"},
        "missing": [],
        "status": "fail",
    },
    "volatility": {
        "value": {"name": "volatility_close", "unit": "price", "value": "16.99000000"},
        "edge": "strictly below",
        "reference": {"name": "max_volatility_close", "unit": "price", "value": "17.00000000"},
        "missing": [],
        "status": "pass",
    },
    "reason_code": "market_index_not_above_ema",
    "reason_text": INDEX_SENTENCE,
}


def test_a_failed_market_leg_shows_the_gate_s_reason() -> None:
    """Issue #41 case 2: on case 2's market the gate fails on #35's index reason, and stage 5
    records it too. The section shows the gate's code and its sentence beside the values, and no
    text the engine did not record: no statement."""
    failed = _setup_stage(
        StageStatus.FAIL, ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA, market=INDEX_FAILS_MARKET
    )
    snapshot = _v2_snapshot(failed, watchlist=(), market=INDEX_FAILS_GATE)
    report = _v2_original(snapshot, reclaim=_reclaim(with_row=False))
    assert _document(report)["market"] == INDEX_FAILS_SECTION
    section = _market_html(report)
    assert "<code>market_index_not_above_ema</code>" in section
    assert INDEX_SENTENCE in section
    assert "<p>" not in section


def test_a_missing_market_leg_shows_its_missing_name_and_the_reason_never_a_value() -> None:
    """Issue #41 case 3: the volatility index's bar for `d` is not ready at `as_of`, so the gate
    records no volatility close, names it missing, leaves that leg UNKNOWN and gives #35's UNKNOWN
    reason `bars_missing`, as stage 5 does. The section shows the missing name and the reason's
    sentence in that leg's place, never 0 and never an earlier session's close, beside the
    index's known values."""
    unknown = _setup_stage(
        StageStatus.UNKNOWN,
        ReasonCode.BARS_MISSING,
        market=PASSING_MARKET[:2],
        missing=("volatility_close",),
    )
    gate = _gate(
        (StageStatus.PASS, StageStatus.UNKNOWN),
        (StageStatus.UNKNOWN, ReasonCode.BARS_MISSING),
        market=PASSING_MARKET[:2],
        missing=("volatility_close",),
    )
    snapshot = _v2_snapshot(unknown, watchlist=(), market=gate)
    report = _v2_original(snapshot, reclaim=_reclaim(with_row=False))
    market = _document(report)["market"]
    sentence = "A closed, ready bar this stage needs is missing at the cutoff."
    assert (market["statement"], market["reason_code"], market["reason_text"]) == (
        None,
        "bars_missing",
        sentence,
    )
    assert market["volatility"] == {
        "value": None,
        "edge": "strictly below",
        "reference": {"name": "max_volatility_close", "unit": "price", "value": "17.00000000"},
        "missing": ["volatility_close"],
        "status": "unknown",
    }
    assert market["index"]["missing"] == []
    section = _market_html(report)
    assert "missing: volatility_close" in section
    assert sentence in section
    assert "<div>volatility_close =" not in section


def test_a_v2_run_without_a_stage_5_evaluation_shows_the_run_s_market_gate() -> None:
    """Issue #57 (owner, open point 1 (c)), #41's case 4 read anew: every instrument of a v2 run
    fails the universe, so no stage-5 evaluation exists, and the section shows the gate the
    snapshot carries, case 2's market: each leg's values and verdict and the gate's own reason,
    with no statement, in the JSON and on the page, whose reason row names the gate. A v2
    snapshot carrying no gate, which only a hand can build, says the run recorded no market
    values and shows no value, no edge and no reason."""
    failed = replace(
        _snapshot(with_row=False, hand_b=StageStatus.FAIL), canonical_output_contract_version=V2
    )
    no_stage_6 = _reclaim(with_row=False)
    report = _v2_original(replace(failed, market=INDEX_FAILS_GATE), reclaim=no_stage_6)
    assert _document(report)["market"] == INDEX_FAILS_SECTION
    section = _market_html(report)
    reason = "<th>reason of the market gate</th><td><code>market_index_not_above_ema</code>"
    assert reason in section
    assert "<p>" not in section
    report = _v2_original(failed, reclaim=_reclaim(with_row=False))
    assert _document(report)["market"] == {
        "statement": "The run recorded no market values.",
        "index": None,
        "volatility": None,
        "reason_code": None,
        "reason_text": None,
    }
    section = _market_html(report)
    assert "<p>The run recorded no market values.</p>" in section
    assert "strictly" not in section and "<table>" not in section


CONTEXT_LABEL = "Context, zero weight: not a filter and not a rank."
REFERENCE_LABEL = "v1 reference values: compared for context, never a gate."


def _context_snapshot() -> CandidateSnapshot:
    """A v2 result whose watchlisted HAND-A fails stage 3 `base_too_wide` (the issue's base width
    0.24615385, as 16/65 = 0.246153846... quantised, against the v1 reference 0.12) beside its
    passing gates: stage 2 and stage 5. Under the gates key stages 1, 3 and 4 are context, so the
    failure is no contradiction (design 07, "Context (zero weight)")."""

    def stage(
        name: Stage,
        status: StageStatus,
        value: tuple[str, str],
        threshold: tuple[str, str, str],
        reason: ReasonCode | None = None,
    ) -> FunnelEvaluation:
        return FunnelEvaluation(
            stage=name,
            instrument_id="HAND-A",
            status=status,
            reason_code=reason,
            values=(_value(*value, "ratio", "HAND-A"),),
            thresholds=(ThresholdValue(threshold[0], Decimal(threshold[1]), threshold[2]),),
            missing=(),
        )

    passed = StageStatus.PASS
    return _v2_snapshot(
        stage(
            Stage.SECTOR,
            passed,
            ("sector_relative_strength_20", "0.05000000"),
            ("min_sector_relative_strength", "0.00000000", "ratio"),
        ),
        stage(
            Stage.LEADER,
            passed,
            ("relative_return_60", "0.10000000"),
            ("max_leaders", "3.00000000", "count"),
        ),
        stage(
            Stage.CONSOLIDATION,
            StageStatus.FAIL,
            ("base_width", "0.24615385"),
            ("max_width", "0.12000000", "ratio"),
            ReasonCode.BASE_TOO_WIDE,
        ),
        stage(
            Stage.ACCUMULATION,
            passed,
            ("accumulation_ratio_20", "0.60000000"),
            ("min_accumulation_ratio", "0.55000000", "ratio"),
        ),
        _setup_stage(),
        market=_gate(),
        stage_counts=(
            StageCounts(Stage.UNIVERSE, passed=1, failed=0, unknown=1),
            StageCounts(Stage.SECTOR, passed=1, failed=0, unknown=0),
            StageCounts(Stage.LEADER, passed=1, failed=0, unknown=0),
            StageCounts(Stage.CONSOLIDATION, passed=0, failed=1, unknown=0),
            StageCounts(Stage.ACCUMULATION, passed=1, failed=0, unknown=0),
            StageCounts(Stage.SETUP, passed=1, failed=0, unknown=0),
        ),
        sectors=(
            replace(
                _snapshot().sectors[0],
                thresholds=(
                    ThresholdValue("min_sector_relative_strength", Decimal("0.00000000"), "ratio"),
                    ThresholdValue("min_breadth_share", Decimal("0.55000000"), "ratio"),
                ),
            ),
        ),
    )


def test_a_v2_rows_context_stages_carry_the_label_and_their_thresholds_the_reference() -> None:
    """Issue #41 case 6: in a run recorded as v2, stages 1, 3 and 4 (the candidate's and every
    instrument's cells, the sector rows, the stage counts) carry the context label, and their
    thresholds the v1 reference label, shown in the page as their column's header. The stage-2
    gate carries neither; in stage 5 only the pivot distance and its `max_pivot_distance`
    reference are labelled, never the market values or ceiling. The same result recorded as v1
    shows neither label anywhere."""
    snapshot = _context_snapshot()
    report = _v2_original(snapshot)
    document = _document(report)
    [candidate] = document["candidates"]
    stages = {cell["stage"]: cell for cell in candidate["stages"]}
    assert stages["consolidation"] == {
        "stage": "consolidation",
        "status": "fail",
        "reason_code": "base_too_wide",
        "reason_text": "The base is wider than the setup allows.",
        "values": [{"name": "base_width", "unit": "ratio", "value": "0.24615385"}],
        "thresholds": [
            {"label": REFERENCE_LABEL, "name": "max_width", "unit": "ratio", "value": "0.12000000"}
        ],
        "missing": [],
        "context": CONTEXT_LABEL,
    }
    assert [name for name, cell in stages.items() if "context" in cell] == [
        "sector",
        "consolidation",
        "accumulation",
    ]
    assert stages["sector"]["context"] == stages["accumulation"]["context"] == CONTEXT_LABEL
    for name in ("sector", "accumulation"):
        assert [cell["label"] for cell in stages[name]["thresholds"]] == [REFERENCE_LABEL]
    for name in ("universe", "leader"):
        assert all("label" not in cell for cell in stages[name]["values"])
        assert all("label" not in cell for cell in stages[name]["thresholds"])
    setup = stages["setup"]
    assert [(cell["name"], cell.get("label")) for cell in setup["values"]] == [
        ("market_index_close", None),
        ("market_index_ema_50", None),
        ("volatility_close", None),
        ("pivot_distance", CONTEXT_LABEL),
    ]
    assert [(cell["name"], cell.get("label")) for cell in setup["thresholds"]] == [
        ("max_volatility_close", None),
        ("max_pivot_distance", REFERENCE_LABEL),
        ("epsilon_atr_multiple", None),
    ]
    hand_a = next(row for row in document["instruments"] if row["instrument_id"] == "HAND-A")
    assert hand_a["stages"] == candidate["stages"]
    counts = document["stage_counts"]  # an object: canonical JSON sorts its keys
    assert [name for name, cell in counts.items() if "context" in cell] == [
        "accumulation",
        "consolidation",
        "sector",
    ]
    assert counts["consolidation"] == {"context": CONTEXT_LABEL, "fail": 1, "pass": 0, "unknown": 0}
    [sector] = document["sectors"]
    assert sector["context"] == CONTEXT_LABEL
    assert [cell["label"] for cell in sector["thresholds"]] == [REFERENCE_LABEL, REFERENCE_LABEL]
    page = report_html_bytes(report).decode()
    assert f"<td>consolidation<div>{CONTEXT_LABEL}</div></td>" in page
    assert f"<div>{REFERENCE_LABEL}</div><div>max_width = 0.12000000 ratio</div>" in page
    assert "<td>leader</td>" in page and "<td>leader<div>" not in page
    assert f"<div>pivot_distance = 0.01000000 ratio — {CONTEXT_LABEL}</div>" in page
    assert f"<div>max_pivot_distance = 0.03000000 ratio — {REFERENCE_LABEL}</div>" in page
    assert "<div>market_index_close = 101.00000000 price</div>" in page
    assert "<div>max_volatility_close = 17.00000000 price</div>" in page
    assert f"<td>accumulation<div>{CONTEXT_LABEL}</div></td><td>1</td>" in page
    assert f"<h3>HAND (proxy HAND-P)</h3><p>{CONTEXT_LABEL}</p>" in page
    assert (
        f"<tr><th>thresholds</th><td><div>{REFERENCE_LABEL}</div>"
        "<div>min_sector_relative_strength = 0.00000000 ratio</div>"
        "<div>min_breadth_share = 0.55000000 ratio</div></td></tr>"
    ) in page
    recorded_v1 = _original(snapshot=snapshot)
    for rendered in (report_json_bytes(recorded_v1), report_html_bytes(recorded_v1)):
        assert CONTEXT_LABEL.encode() not in rendered
        assert REFERENCE_LABEL.encode() not in rendered


PROXY_LABEL = (
    "Up-volume share of the sector proxy: up-day dollar volume over all directional dollar volume."
)


def test_a_v2_rows_context_block_and_null_row_value_show_their_missing_names() -> None:
    """Issue #41 case 5: a v2 row's #37 block is shown under the context label, name, value or
    missing name, unit, in the block's own order. The distances come from closes 100 + i over 250
    sessions (design 07's EMA of a linear series lags by (n - 1) / 2): EMA9 = 345, so 349 / 345 - 1
    = 4/345 = 0.0115942028... -> 0.01159420; EMA21 = 339, so 10/339 = 0.0294985250... ->
    0.02949853. RVOL50 is unknown: its missing name, never 0. The jump's session is ISO text, and
    the sector proxy's value carries the up-volume label. The same row with a null sector relative
    strength, or a null base width, shows that value's missing name, never 0."""
    snapshot = _v2_snapshot(_setup_stage())
    [row] = snapshot.watchlist
    block = (
        ContextValue("distance_to_ema_9", Decimal("0.01159420"), UNIT_RATIO),
        ContextValue("distance_to_ema_21", Decimal("0.02949853"), UNIT_RATIO),
        ContextValue("relative_volume_50", None, UNIT_RATIO),
        ContextValue("largest_jump_60_date", date(2026, 7, 16), UNIT_DATE),
        ContextValue("sector_proxy_up_volume_share_20", Decimal("0.60000000"), UNIT_RATIO),
    )
    nulled = replace(row, context=block, sector_relative_strength=None)
    report = _v2_original(replace(snapshot, watchlist=(nulled,)))
    [candidate] = _document(report)["candidates"]
    assert candidate["context"] == {
        "label": CONTEXT_LABEL,
        "values": [
            {"missing": [], "name": "distance_to_ema_9", "unit": "ratio", "value": "0.01159420"},
            {"missing": [], "name": "distance_to_ema_21", "unit": "ratio", "value": "0.02949853"},
            {
                "missing": ["relative_volume_50"],
                "name": "relative_volume_50",
                "unit": "ratio",
                "value": None,
            },
            {"missing": [], "name": "largest_jump_60_date", "unit": "date", "value": "2026-07-16"},
            {
                "label": PROXY_LABEL,
                "missing": [],
                "name": "sector_proxy_up_volume_share_20",
                "unit": "ratio",
                "value": "0.60000000",
            },
        ],
    }
    assert candidate["ranking"] == {
        "base_width": "0.03000000",
        "median_dollar_volume": "25000000.00000000",
        "missing": ["sector_relative_strength"],
        "relative_return": "0.10000000",
        "sector_relative_strength": None,
    }
    page = report_html_bytes(report).decode()
    assert f"<p>{CONTEXT_LABEL}</p>" in page
    assert "<tr><td>distance_to_ema_9</td><td>0.01159420</td><td>ratio</td><td></td></tr>" in page
    assert "<tr><td>distance_to_ema_21</td><td>0.02949853</td><td>ratio</td><td></td></tr>" in page
    assert (
        "<tr><td>relative_volume_50</td><td></td><td>ratio</td>"
        '<td><div class="withheld">missing: relative_volume_50</div></td></tr>'
    ) in page
    assert "<td>2026-07-16</td><td>date</td>" in page
    assert f"<td>sector_proxy_up_volume_share_20<div>{PROXY_LABEL}</div></td>" in page
    assert (
        "<tr><th>sector relative strength</th>"
        '<td><div class="withheld">missing: sector_relative_strength</div></td></tr>'
    ) in page
    known = _document(_v2_original(snapshot))
    [plain] = known["candidates"]
    assert plain["ranking"]["missing"] == [] and "context" not in plain
    narrow = _v2_original(replace(snapshot, watchlist=(replace(row, base_width=None),)))
    [bare] = _document(narrow)["candidates"]
    assert (bare["ranking"]["base_width"], bare["ranking"]["missing"]) == (None, ["base_width"])
    assert (
        '<tr><th>base width</th><td><div class="withheld">missing: base_width</div></td></tr>'
    ) in report_html_bytes(narrow).decode()


LEVELS_LABEL = "Reference levels for the trader's stop; no trade is simulated."
VWAP_LABEL = "Approximate session VWAP, not a traded VWAP."


def _leveled(reclaim: ReclaimSnapshot, levels: ReferenceLevels) -> ReclaimSnapshot:
    """`reclaim` with `levels` beside each event, in its rows and in its event list alike."""
    return replace(
        reclaim,
        events=tuple(replace(event, reference_levels=levels) for event in reclaim.events),
        evaluations=tuple(
            replace(row, events=tuple(replace(e, reference_levels=levels) for e in row.events))
            for row in reclaim.evaluations
        ),
    )


@pytest.mark.parametrize("vwap", [Decimal("101.00000000"), None], ids=["vwap", "no-volume"])
def test_a_v2_event_shows_its_stop_reference_levels_and_session_vwap(vwap: Decimal | None) -> None:
    """Issue #41 case 7: beside a v2 reclaim event, the two stop reference levels of #38 carry
    their label and the session VWAP its own. From the minutes (H, L, C, V) = (101, 99, 100, 100),
    (102, 100, 101, 200), (103, 101, 102, 100): the session low is 99.00; the typical prices are
    100, 101 and 102, so the VWAP is (100 x 100 + 101 x 200 + 102 x 100) / 400 = 40400 / 400 =
    101.00000000; `d`'s low is 99.35. With no share traded the VWAP is null: its missing name is
    shown, and both levels still are."""
    levels = ReferenceLevels(
        session_low_to_signal=Decimal("99.00000000"),
        previous_session_low=Decimal("99.35000000"),
        session_vwap_to_signal=vwap,
    )
    report = _v2_original(_v2_snapshot(_setup_stage()), reclaim=_leveled(_reclaim(), levels))
    [event] = _document(report)["stage_6"]["rows"][0]["events"]
    assert event["reference_levels"] == {
        "label": LEVELS_LABEL,
        "missing": [] if vwap is not None else ["session_vwap_to_signal"],
        "previous_session_low": "99.35000000",
        "session_low_to_signal": "99.00000000",
        "session_vwap_to_signal": None if vwap is None else "101.00000000",
        "vwap_label": VWAP_LABEL,
    }
    page = report_html_bytes(report).decode()
    assert (
        "<tr><th>stop reference levels</th><td><div>session_low_to_signal = 99.00000000</div>"
        "<div>previous_session_low = 99.35000000</div>"
        "<div>Reference levels for the trader&#x27;s stop; no trade is simulated.</div></td></tr>"
    ) in page
    shown = (
        '<div class="withheld">missing: session_vwap_to_signal</div>'
        if vwap is None
        else "<div>session_vwap_to_signal = 101.00000000</div>"
    )
    assert f"<tr><th>session VWAP</th><td>{shown}<div>{VWAP_LABEL}</div></td></tr>" in page


def test_a_v2_replay_shows_the_same_market_context_and_event_values_as_an_observation() -> None:
    """Issue #41 case 8: the replay report of a v2 run shows the market section, the context
    labels, the row's block and null value and the values beside the event exactly as the
    original report does (cases 1 and 5 to 7 pin those by hand), under the replay label "not a
    live entry signal". A v2 replay that produced no result is still report-v3, its market
    null: no stage-5 evaluation exists to read, and nothing is substituted."""
    context = _context_snapshot()
    [row] = context.watchlist
    block = (
        ContextValue("distance_to_ema_9", Decimal("0.01159420"), UNIT_RATIO),
        ContextValue("relative_volume_50", None, UNIT_RATIO),
    )
    snapshot = replace(
        context, watchlist=(replace(row, context=block, sector_relative_strength=None),)
    )
    levels = ReferenceLevels(
        Decimal("99.00000000"), Decimal("99.35000000"), Decimal("101.00000000")
    )
    reclaim = _leveled(_reclaim(), levels)
    original = _document(_v2_original(snapshot, reclaim=reclaim))
    report = _replay(
        ReplayStatus.REPRODUCED,
        with_result=True,
        snapshot=snapshot,
        reclaim=reclaim,
        record=_record(V2),
    )
    replayed = _document(report)
    assert (replayed["report_version"], replayed["kind"]) == ("report-v5", "replay")
    assert replayed["market"] == original["market"] == PASSING_MARKET_SECTION
    [candidate], [recorded] = replayed["candidates"], original["candidates"]
    for key in ("ranking", "stages", "context"):
        assert candidate[key] == recorded[key]
    assert candidate["context"]["values"][1]["missing"] == ["relative_volume_50"]
    assert replayed["stage_counts"] == original["stage_counts"]
    assert replayed["sectors"][0]["context"] == CONTEXT_LABEL
    [event] = replayed["stage_6"]["rows"][0]["events"]
    assert event["reference_levels"] == {
        "label": LEVELS_LABEL,
        "missing": [],
        "previous_session_low": "99.35000000",
        "session_low_to_signal": "99.00000000",
        "session_vwap_to_signal": "101.00000000",
        "vwap_label": VWAP_LABEL,
    }
    assert (
        event["reference_levels"] == original["stage_6"]["rows"][0]["events"][0]["reference_levels"]
    )
    assert event["label"].startswith(f"Replay observation of run {RUN_ID} — not a live entry")
    page = report_html_bytes(report).decode()
    assert f"Replay observation of run {RUN_ID} — not a live entry signal" in page
    for text in (MARKET_HEADING, CONTEXT_LABEL, REFERENCE_LABEL, VWAP_LABEL):
        assert text in page
    failure = _replay(ReplayStatus.NON_REPRODUCIBLE, with_result=False, record=_record(V2))
    document = _document(failure)
    assert (document["report_version"], document["market"]) == ("report-v5", None)
    assert MARKET_HEADING not in report_html_bytes(failure).decode()


def test_every_new_label_is_a_sentence_that_claims_no_money_flow_and_escapes_a_name() -> None:
    """Issue #41 case 10: the wording test's two-word check and its final "." rule, applied to
    every fixed text report-v3 added to `templates.py` (the edge words are words, not sentences,
    so they take the two-word check only); a new text in that module fails here until it is
    listed. A context value named `<script>` renders as escaped text, never as a tag."""
    sentences = {
        swing.reporting.templates.CONTEXT_LABEL,
        swing.reporting.templates.REFERENCE_LABEL,
        swing.reporting.templates.PROXY_LABEL,
        swing.reporting.templates.LEVELS_LABEL,
        swing.reporting.templates.VWAP_LABEL,
        swing.reporting.templates.MARKET_NOT_RECORDED,
    }
    words = {swing.reporting.templates.EDGE_ABOVE, swing.reporting.templates.EDGE_BELOW}
    texts = {
        value
        for name, value in vars(swing.reporting.templates).items()
        if name.isupper() and isinstance(value, str)
    }
    assert texts == sentences | words
    for text in sentences | words:
        assert "money flow" not in text.lower(), text
        assert "institution" not in text.lower(), text
    for text in sentences:
        assert text.endswith("."), text
    hostile = "<script>alert(1)</script>"
    snapshot = _v2_snapshot(_setup_stage())
    [row] = snapshot.watchlist
    block = (ContextValue(hostile, Decimal("1.00000000"), UNIT_RATIO),)
    report = _v2_original(replace(snapshot, watchlist=(replace(row, context=block),)))
    page = report_html_bytes(report).decode()
    assert "<td>&lt;script&gt;alert(1)&lt;/script&gt;</td><td>1.00000000</td>" in page
    assert "<script" not in page.lower()
    [candidate] = _document(report)["candidates"]
    assert candidate["context"]["values"][0]["name"] == hostile


def test_an_instant_in_a_context_block_is_refused_never_written_as_a_date() -> None:
    """Issue #41 review (utc-v1): `computed_text` writes a session the engine chose as its ISO
    date, and to Python a `datetime` is a `date`; an instant there would be written in
    `isoformat()`'s offset form, never utc-v1's canonical text, so the report refuses it."""
    snapshot = _v2_snapshot(_setup_stage())
    [row] = snapshot.watchlist
    instant = datetime(2026, 7, 16, 20, 0, tzinfo=UTC)
    block = (ContextValue("largest_jump_60_date", instant, UNIT_DATE),)
    with pytest.raises(
        ContractError, match="^a computed cell takes a session date, not an instant"
    ):
        _v2_original(replace(snapshot, watchlist=(replace(row, context=block),)))


# --- the review's market-section cases (issue #41 review, 2026-10-15) ---------------------------


def test_a_failed_volatility_leg_shows_the_gate_s_reason() -> None:
    """Issue #41 review: the volatility index closes at 17.00 on a ceiling of 17.00 (equal, so not
    below), and the gate fails on #35's volatility reason. The section shows that code and its
    sentence beside the values, with no statement."""
    gate = _gate(
        (StageStatus.PASS, StageStatus.FAIL),
        (StageStatus.FAIL, ReasonCode.MARKET_VOLATILITY_NOT_BELOW_MAX),
        market=(
            ("market_index_close", "101.00000000"),
            ("market_index_ema_50", "100.03921569"),
            ("volatility_close", "17.00000000"),
        ),
    )
    market = _document(_v2_original(_v2_snapshot(market=gate)))["market"]
    assert (market["statement"], market["reason_code"], market["reason_text"]) == (
        None,
        "market_volatility_not_below_max",
        "The volatility index does not close below the setup's maximum.",
    )
    assert market["volatility"]["value"] == {
        "name": "volatility_close",
        "unit": "price",
        "value": "17.00000000",
    }


def test_the_section_reads_the_gate_never_a_stage_5_row() -> None:
    """Issue #57 (owner, open point 2): on an evening with no leader every stage-5 row reads
    `prior_stage_failed`, which precedes the market's reason in stage 5's order, so no row records
    the gate's reason, and here the rows record case 1's passing values. The section reports the
    gate the snapshot carries, case 2's values and its index reason: no stage-5 row is read."""
    hidden = _setup_stage(StageStatus.FAIL, ReasonCode.PRIOR_STAGE_FAILED)
    also_hidden = _setup_stage(
        StageStatus.FAIL, ReasonCode.PRIOR_STAGE_FAILED, instrument_id="HAND-B"
    )
    snapshot = _v2_snapshot(hidden, also_hidden, market=INDEX_FAILS_GATE)
    assert _document(_v2_original(snapshot))["market"] == INDEX_FAILS_SECTION


def test_a_missing_index_leg_shows_both_missing_names_and_no_value() -> None:
    """Issue #41 review: the index's bar for `d` is not ready, so the gate records neither the
    close nor the EMA, names both missing, leaves the index leg UNKNOWN and gives `bars_missing`.
    The index leg shows both names, no value and no reference; the volatility leg is complete."""
    gate = _gate(
        (StageStatus.UNKNOWN, StageStatus.PASS),
        (StageStatus.UNKNOWN, ReasonCode.BARS_MISSING),
        market=(("volatility_close", "16.99000000"),),
        missing=("market_index_close", "market_index_ema_50"),
    )
    market = _document(_v2_original(_v2_snapshot(market=gate)))["market"]
    assert market["index"] == {
        "value": None,
        "edge": "strictly above",
        "reference": None,
        "missing": ["market_index_close", "market_index_ema_50"],
        "status": "unknown",
    }
    assert market["reason_code"] == "bars_missing"
    assert market["volatility"]["missing"] == []


def test_the_ema_reference_follows_the_setups_window_by_name() -> None:
    """Issue #41 review: a definition with `index_ema_window` 21 records `market_index_ema_21`;
    the section's reference is that value, found by the engine's name prefix, so another window
    needs no reporting change."""
    gate = _gate(
        market=(
            ("market_index_close", "101.00000000"),
            ("market_index_ema_21", "100.50000000"),
            ("volatility_close", "16.99000000"),
        )
    )
    market = _document(_v2_original(_v2_snapshot(market=gate)))["market"]
    assert market["index"]["reference"] == {
        "name": "market_index_ema_21",
        "unit": "price",
        "value": "100.50000000",
    }
