"""Independent references for the daily funnel (stages 1-5), ranking and frozen setup (#3).

Every expected value is hand arithmetic on the fixture parameters of `fixtures/demo/README.md`
(closed forms `close_0 + n * step`, the documented bases of SYN-A1/A2/A4) quantized by hand
under decimal-v1; the derivations are in the 2026-09-11 worklog and, for the values shared
with #2, in `test_fixture_reference_examples.py`. The fixture files are read through the
ingestion parsers only; nothing here derives an expectation from the engine under test.
"""

import functools
import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_setup_definition import CONTEXT, COUNT_FORM, GATED, MARKET, _with_definition_keys

from swing.calculation.contracts import (
    ContractError,
    canonical_json_bytes,
    make_bar_key,
    make_bar_revision,
    make_instrument,
    make_sector_membership,
)
from swing.calculation.funnel import (
    DailyInputs,
    LeaderValues,
    LeaderVerdict,
    MarketValues,
    RankingRecord,
    RunIdentity,
    SectorValues,
    SplitCheck,
    candidate_snapshot_document,
    candidate_snapshot_hash,
    corporate_action_status,
    evaluate_daily,
    evaluate_leaders,
    evaluate_sectors,
    market_legs,
    market_verdict,
    rank_candidates,
    setup_verdict,
)
from swing.calculation.numeric import MarketDecimalText, canonical_numeric_text
from swing.calculation.reasons import ReasonCode, Stage, StageStatus
from swing.calculation.result import canonical_result_document
from swing.calculation.setup import (
    CountRounding,
    Gates,
    LeaderRule,
    MarketRule,
    SetupDefinition,
    setup_definition_from_document,
)
from swing.calculation.types import (
    BarRevision,
    CandidateSnapshot,
    CorporateActionRevision,
    CorporateActionType,
    EvaluationResult,
    FunnelEvaluation,
    PriceBasis,
    QualityStatus,
    SectorEvaluation,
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
AS_OF = datetime(2026, 8, 27, 20, 5, tzinfo=UTC)
RUN = RunIdentity(
    calculation_run_id="run-test-0001",
    dataset_manifest_hash="b0a59cd6" + "0" * 56,
    created_at=datetime(2026, 8, 27, 20, 6, tzinfo=UTC),
)
STOCKS = [f"SYN-A{n}" for n in range(1, 11)] + ["SYN-B1", "SYN-B2"]


def _read_bars(relative: str) -> tuple[BarRevision, ...]:
    data = (FIXTURE_DIR / relative).read_bytes()
    return parse_bar_file(data, feed="fixture", raw_object_hash=hashlib.sha256(data).hexdigest())


@functools.cache
def _daily_bars() -> tuple[BarRevision, ...]:
    bars: list[BarRevision] = []
    for path in sorted((FIXTURE_DIR / "bars" / "daily").glob("*.csv")):
        bars.extend(_read_bars(f"bars/daily/{path.name}"))
    return tuple(bars)


def _next_session_bars() -> tuple[BarRevision, ...]:
    bars: list[BarRevision] = []
    for basis in ("raw", "split_adjusted", "total_return"):
        bars.extend(_read_bars(f"bars/next_session/daily.{basis}.csv"))
    return tuple(bars)


def _inputs(extra_bars: Iterable[BarRevision] = ()) -> DailyInputs:
    manifest = json.loads((FIXTURE_DIR / "manifest.json").read_text(encoding="utf-8"))
    sectors = manifest["fixture"]["sectors"]
    return DailyInputs(
        instruments=parse_instrument_file(
            (FIXTURE_DIR / "instruments/instruments.csv").read_bytes()
        ),
        sector_memberships=parse_sector_membership_file(
            (FIXTURE_DIR / "instruments/sector_membership.csv").read_bytes()
        ),
        sector_proxies={name: item["proxy"] for name, item in sectors.items()},
        benchmark_instrument_id=manifest["fixture"]["benchmark"],
        sessions=parse_session_file((FIXTURE_DIR / "sessions.csv").read_bytes()),
        bars=_daily_bars() + tuple(extra_bars),
        corporate_actions=parse_corporate_actions_file(
            (FIXTURE_DIR / "corporate_actions.csv").read_bytes()
        ),
        feed=manifest["feed"],
    )


@pytest.fixture(scope="module")
def setup() -> SetupDefinition:
    return load_setup_file(ROOT / "setups" / "base_reclaim_v1.json", schema_dir=ROOT / "schemas")


@pytest.fixture(scope="module")
def inputs() -> DailyInputs:
    return _inputs()


@pytest.fixture(scope="module")
def snapshot(inputs: DailyInputs, setup: SetupDefinition) -> CandidateSnapshot:
    return evaluate_daily(inputs, setup, as_of=AS_OF, run=RUN)


def _evaluation(snapshot: CandidateSnapshot, stage: Stage, instrument_id: str) -> FunnelEvaluation:
    matches = [
        e for e in snapshot.evaluations if e.stage is stage and e.instrument_id == instrument_id
    ]
    assert len(matches) == 1, (stage, instrument_id, len(matches))
    return matches[0]


def _value(evaluation: FunnelEvaluation, feature_name: str) -> str:
    matches = [v for v in evaluation.values if v.feature_name == feature_name]
    assert len(matches) == 1, (evaluation.stage, evaluation.instrument_id, feature_name)
    return canonical_numeric_text(matches[0].value)


def _statuses(snapshot: CandidateSnapshot, stage: Stage) -> dict[str, StageStatus]:
    return {e.instrument_id: e.status for e in snapshot.evaluations if e.stage is stage}


def _counts(snapshot: CandidateSnapshot, stage: Stage) -> tuple[int, int, int]:
    match = [c for c in snapshot.stage_counts if c.stage is stage]
    assert len(match) == 1
    return (match[0].passed, match[0].failed, match[0].unknown)


# --- session and cutoff -------------------------------------------------------------------


def test_the_cutoff_session_and_the_next_session_follow_the_session_list(
    snapshot: CandidateSnapshot,
) -> None:
    assert snapshot.as_of == AS_OF
    assert snapshot.session_date == date(2026, 8, 27)
    assert snapshot.next_session_date == date(2026, 8, 28)
    assert snapshot.setup_id == "base_reclaim" and snapshot.setup_version == "v1"
    assert snapshot.calculation_run_id == RUN.calculation_run_id
    assert snapshot.dataset_manifest_hash == RUN.dataset_manifest_hash


# --- initial universe ---------------------------------------------------------------------


def test_universe_counts_and_statuses(snapshot: CandidateSnapshot) -> None:
    statuses = _statuses(snapshot, Stage.UNIVERSE)
    # every instrument is evaluated; the ETFs fail the versioned instrument-type rule (#10)
    assert set(statuses) == set(STOCKS) | {"BENCH", "SECT-A", "SECT-B"}
    for etf in ("BENCH", "SECT-A", "SECT-B"):
        assert statuses[etf] is StageStatus.FAIL
        assert (
            _evaluation(snapshot, Stage.UNIVERSE, etf).reason_code
            is ReasonCode.UNIVERSE_INSTRUMENT_TYPE_EXCLUDED
        )
    assert statuses["SYN-B1"] is StageStatus.FAIL
    assert statuses["SYN-B2"] is StageStatus.FAIL
    assert statuses["SYN-A8"] is StageStatus.UNKNOWN
    assert all(
        statuses[s] is StageStatus.PASS for s in STOCKS if s not in ("SYN-B1", "SYN-B2", "SYN-A8")
    )
    assert _counts(snapshot, Stage.UNIVERSE) == (9, 5, 1)  # 2 stocks and 3 ETFs fail


def test_universe_values_and_reasons(snapshot: CandidateSnapshot) -> None:
    # SYN-B1: 2.40 + 0.01 * 259 = 4.99 < 5; median dollar volume (4.89 + 4.90) / 2 * 10,000,000
    b1 = _evaluation(snapshot, Stage.UNIVERSE, "SYN-B1")
    assert b1.reason_code is ReasonCode.UNIVERSE_PRICE_BELOW_MIN
    assert _value(b1, "raw_close") == "4.99000000"
    assert _value(b1, "median_dollar_volume_20") == "48950000.00000000"
    assert _value(b1, "history_sessions") == "260.00000000"
    # SYN-B2: 150 sessions, close 44.90, median (43.90 + 44.00) / 2 * 300,000 = 13,185,000
    b2 = _evaluation(snapshot, Stage.UNIVERSE, "SYN-B2")
    assert b2.reason_code is ReasonCode.UNIVERSE_DOLLAR_VOLUME_BELOW_MIN
    assert _value(b2, "raw_close") == "44.90000000"
    assert _value(b2, "median_dollar_volume_20") == "13185000.00000000"
    assert _value(b2, "history_sessions") == "150.00000000"
    # SYN-A8: the 2026-08-14 bar is absent inside the 20-session window -> UNKNOWN, not zero
    a8 = _evaluation(snapshot, Stage.UNIVERSE, "SYN-A8")
    assert a8.reason_code is ReasonCode.BARS_MISSING
    assert "median_dollar_volume_20" in a8.missing
    assert _value(a8, "raw_close") == "52.95000000"
    assert _value(a8, "history_sessions") == "259.00000000"
    # SYN-A3: (124.90 + 125.00) / 2 * 1,000,000
    a3 = _evaluation(snapshot, Stage.UNIVERSE, "SYN-A3")
    assert a3.reason_code is None
    assert _value(a3, "median_dollar_volume_20") == "124950000.00000000"
    thresholds = {t.name: canonical_numeric_text(t.value) for t in a3.thresholds}
    assert thresholds == {
        "min_raw_close": "5.00000000",
        "min_median_dollar_volume": "20000000.00000000",
        "min_history_sessions": "200.00000000",
    }


def test_every_value_carries_run_dataset_setup_and_cutoff_provenance(
    snapshot: CandidateSnapshot,
) -> None:
    for evaluation in snapshot.evaluations:
        for value in evaluation.values:
            assert value.instrument_id == evaluation.instrument_id
            assert value.calculation_run_id == RUN.calculation_run_id
            assert value.dataset_manifest_id == RUN.dataset_manifest_hash
            assert value.setup_version == "v1"
            assert value.as_of == AS_OF
            assert value.value == value.value.quantize(Decimal("0.00000001"))
        if evaluation.status is StageStatus.UNKNOWN:
            assert evaluation.missing, evaluation


# --- stage 1: sector ----------------------------------------------------------------------


def test_sector_evaluations(snapshot: CandidateSnapshot) -> None:
    by_sector = {s.sector: s for s in snapshot.sectors}
    assert set(by_sector) == {"SYN-A", "SYN-B"}
    a = by_sector["SYN-A"]
    # RS20 = 2.00 / 73.90 - 4.00 / 447.80; breadth 8 of 9 (SYN-A5 declines, SYN-A8 excluded)
    assert a.status is StageStatus.PASS and a.selected and a.selection_rank == 1
    assert (
        a.relative_strength is not None
        and canonical_numeric_text(a.relative_strength) == "0.01813104"
    )
    assert a.breadth is not None and canonical_numeric_text(a.breadth) == "0.88888889"
    assert (a.member_count, a.above_count) == (9, 8)
    b = by_sector["SYN-B"]
    # RS20 = -1.00 / 68.05 - 4.00 / 447.80 < 0; no universe member -> breadth UNKNOWN
    assert b.status is StageStatus.FAIL and not b.selected and b.selection_rank is None
    assert b.reason_code is ReasonCode.SECTOR_RS_NOT_POSITIVE
    assert (
        b.relative_strength is not None
        and canonical_numeric_text(b.relative_strength) == "-0.02362764"
    )
    assert b.breadth is None and (b.member_count, b.above_count) == (0, None)


def test_stage_1_marks_every_syn_a_member_and_nothing_else(snapshot: CandidateSnapshot) -> None:
    statuses = _statuses(snapshot, Stage.SECTOR)
    assert set(statuses) == {f"SYN-A{n}" for n in range(1, 11) if n != 8}
    assert set(statuses.values()) == {StageStatus.PASS}
    a1 = _evaluation(snapshot, Stage.SECTOR, "SYN-A1")
    assert _value(a1, "sector_relative_strength_20") == "0.01813104"
    assert _value(a1, "sector_breadth_50") == "0.88888889"
    assert _counts(snapshot, Stage.SECTOR) == (9, 0, 0)


# --- stage 2: leader ----------------------------------------------------------------------


def test_leader_ranking_on_the_total_return_basis(snapshot: CandidateSnapshot) -> None:
    # R60 = C_259 / C_199 - 1 on total_return; sector proxy SECT-A: 75.90 / 69.90 - 1
    # SYN-A7's total-return C_199 is 0.99 * 49.95 = 49.4505 (ex-date inside the window)
    # relative = R60(stock) - R60(sector); A9 and A10 tie at 6.00/99.90 = 9.00/149.85 and the
    # stable instrument_id tie-break puts "SYN-A10" before "SYN-A9".
    expected_rank = {
        "SYN-A1": ("0.10974930", "0.02391239", 1),
        "SYN-A2": ("0.09418838", "0.00835147", 2),
        "SYN-A4": ("0.08583691", "0.00000000", 3),
        "SYN-A6": ("0.07509387", "-0.01074304", 4),
        "SYN-A7": ("0.07076774", "-0.01506917", 5),
        "SYN-A10": ("0.06006006", "-0.02577685", 6),
        "SYN-A9": ("0.06006006", "-0.02577685", 7),
        "SYN-A3": ("0.05004170", "-0.03579521", 8),
        "SYN-A5": ("-0.08559201", "-0.17142892", 9),
    }
    for instrument_id, (r60, relative, rank) in expected_rank.items():
        evaluation = _evaluation(snapshot, Stage.LEADER, instrument_id)
        assert _value(evaluation, "return_60") == r60, instrument_id
        assert _value(evaluation, "sector_return_60") == "0.08583691"
        assert _value(evaluation, "relative_return_60") == relative, instrument_id
        assert _value(evaluation, "leader_rank") == f"{rank}.00000000", instrument_id
        assert _value(evaluation, "leader_count") == "2.00000000"  # ceil(0.20 * 9)


def test_leader_statuses_and_trend(snapshot: CandidateSnapshot) -> None:
    statuses = _statuses(snapshot, Stage.LEADER)
    assert statuses["SYN-A1"] is StageStatus.PASS and statuses["SYN-A2"] is StageStatus.PASS
    assert _counts(snapshot, Stage.LEADER) == (2, 7, 0)
    a1 = _evaluation(snapshot, Stage.LEADER, "SYN-A1")
    # SMA50 = mean of closes 210..259 = 97.175; SMA200 = mean of closes 60..259 = 79.5125
    assert _value(a1, "close") == "99.60000000"
    assert _value(a1, "sma_50") == "97.17500000"
    assert _value(a1, "sma_200") == "79.51250000"
    assert a1.reason_code is None
    a4 = _evaluation(snapshot, Stage.LEADER, "SYN-A4")
    assert a4.status is StageStatus.FAIL and a4.reason_code is ReasonCode.LEADER_BELOW_CUT
    a5 = _evaluation(snapshot, Stage.LEADER, "SYN-A5")
    # declining: below the cut and 64.10 < SMA50 66.55 < SMA200 74.05; the cut is reported first
    assert a5.reason_code is ReasonCode.LEADER_BELOW_CUT
    assert _value(a5, "sma_50") == "66.55000000" and _value(a5, "sma_200") == "74.05000000"
    # the share form records no EMA value (issue #34's invariant; the count form's is ema_<n>)
    assert [v.feature_name for v in a1.values if v.feature_name.startswith("ema_")] == []


# --- stage 3: consolidation ---------------------------------------------------------------


def test_consolidation_values(snapshot: CandidateSnapshot) -> None:
    expected = {
        # width (max H - min L) / C, ATR5 / ATR20, mean V5 / mean V20
        "SYN-A1": (
            "0.03012048",
            "0.80000000",
            "1.70000000",
            "0.47058824",
            "0.75675676",
            StageStatus.PASS,
            None,
        ),
        "SYN-A2": (
            "0.03571429",
            "1.00000000",
            "2.05000000",
            "0.48780488",
            "0.66666667",
            StageStatus.PASS,
            None,
        ),
        "SYN-A4": (
            "0.04611331",
            "0.80000000",
            "1.70000000",
            "0.47058824",
            "0.41237113",
            StageStatus.PASS,
            None,
        ),
        # SYN-A3: (126.90 - 123.00) / 125.90; constant true range 2.00 and constant volume
        "SYN-A3": (
            "0.03097697",
            "2.00000000",
            "2.00000000",
            "1.00000000",
            "1.00000000",
            StageStatus.FAIL,
            ReasonCode.ATR_RATIO_ABOVE_MAX,
        ),
    }
    for instrument_id, (
        width,
        atr5,
        atr20,
        atr_ratio,
        volume_ratio,
        status,
        reason,
    ) in expected.items():
        e = _evaluation(snapshot, Stage.CONSOLIDATION, instrument_id)
        assert e.status is status and e.reason_code is reason, instrument_id
        assert _value(e, "base_width_20") == width, instrument_id
        assert _value(e, "atr_5") == atr5 and _value(e, "atr_20") == atr20, instrument_id
        assert _value(e, "atr_ratio_5_20") == atr_ratio, instrument_id
        assert _value(e, "volume_ratio_5_20") == volume_ratio, instrument_id
    assert _counts(snapshot, Stage.CONSOLIDATION) == (3, 6, 0)


# --- stage 4: accumulation proxy ----------------------------------------------------------


def test_accumulation_values(snapshot: CandidateSnapshot) -> None:
    # SYN-A1: 7 up sessions at 99.00 * 1,000,000 plus the five 700,000 sessions; down 99.00 and
    # 7 * 98.00 * 1,000,000. SYN-A2: 8 * 108.00 * 1,000,000 plus five 600,000 sessions; down
    # 7 * 107.00 * 1,000,000. SYN-A4 (documented base): U 420,240,000 / D 1,032,060,000.
    expected = {
        "SYN-A1": (
            "1040900000.00000000",
            "785000000.00000000",
            "0.57007503",
            StageStatus.PASS,
            None,
        ),
        "SYN-A2": (
            "1190400000.00000000",
            "749000000.00000000",
            "0.61379808",
            StageStatus.PASS,
            None,
        ),
        "SYN-A4": (
            "420240000.00000000",
            "1032060000.00000000",
            "0.28936170",
            StageStatus.FAIL,
            ReasonCode.ACCUMULATION_BELOW_MIN,
        ),
    }
    for instrument_id, (up, down, ratio, status, reason) in expected.items():
        e = _evaluation(snapshot, Stage.ACCUMULATION, instrument_id)
        assert e.status is status and e.reason_code is reason, instrument_id
        assert _value(e, "up_dollar_volume_20") == up, instrument_id
        assert _value(e, "down_dollar_volume_20") == down, instrument_id
        assert _value(e, "accumulation_ratio_20") == ratio, instrument_id
    # rising closed forms have only up days (ratio 1); SYN-A5 only down days (ratio 0)
    assert (
        _value(_evaluation(snapshot, Stage.ACCUMULATION, "SYN-A3"), "accumulation_ratio_20")
        == "1.00000000"
    )
    a5 = _evaluation(snapshot, Stage.ACCUMULATION, "SYN-A5")
    assert _value(a5, "accumulation_ratio_20") == "0.00000000" and a5.status is StageStatus.FAIL
    assert _counts(snapshot, Stage.ACCUMULATION) == (7, 2, 0)


# --- stage 5: setup and the frozen instance ----------------------------------------------


def test_setup_stage_and_frozen_setups(snapshot: CandidateSnapshot) -> None:
    assert _counts(snapshot, Stage.SETUP) == (2, 7, 0)
    a1 = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert a1.status is StageStatus.PASS
    assert _value(a1, "pivot") == "100.00000000"
    assert _value(a1, "invalidation_boundary") == "97.00000000"
    assert _value(a1, "epsilon") == "0.17000000"
    assert _value(a1, "pivot_distance") == "0.00400000"
    a2 = _evaluation(snapshot, Stage.SETUP, "SYN-A2")
    assert _value(a2, "pivot_distance") == "0.00455789"
    a4 = _evaluation(snapshot, Stage.SETUP, "SYN-A4")
    assert a4.status is StageStatus.FAIL and a4.reason_code is ReasonCode.PRIOR_STAGE_FAILED
    a6 = _evaluation(snapshot, Stage.SETUP, "SYN-A6")
    # the 2-for-1 split of 2026-03-23 is resolved (raw 74.90 = 2 * 37.45 before, 37.50 = 37.50 at)
    assert a6.reason_code is ReasonCode.PRIOR_STAGE_FAILED
    assert _value(a6, "split_resolved") == "1.00000000"

    rows = snapshot.watchlist
    assert [(r.rank, r.instrument_id, r.sector) for r in rows] == [
        (1, "SYN-A1", "SYN-A"),
        (2, "SYN-A2", "SYN-A"),
    ]
    a1_setup, a2_setup = rows[0].setup_instance, rows[1].setup_instance
    assert (a1_setup.pivot, a1_setup.invalidation_boundary, a1_setup.epsilon) == (
        Decimal("100.00000000"),
        Decimal("97.00000000"),
        Decimal("0.17000000"),
    )
    assert (a2_setup.pivot, a2_setup.invalidation_boundary, a2_setup.epsilon) == (
        Decimal("109.70000000"),
        Decimal("105.80000000"),
        Decimal("0.20500000"),
    )
    for instance in (a1_setup, a2_setup):
        assert instance.as_of == AS_OF
        assert instance.created_at == RUN.created_at
        assert instance.expires_at == datetime(2026, 8, 28, 20, 0, tzinfo=UTC)
        assert (instance.setup_id, instance.setup_version) == ("base_reclaim", "v1")
        assert instance.calculation_run_id == RUN.calculation_run_id
        assert instance.setup_instance_id == f"{RUN.calculation_run_id}:{instance.instrument_id}"
    assert snapshot.beyond_limit == ()


def test_ranking_keys_of_the_watchlist(snapshot: CandidateSnapshot) -> None:
    a1, a2 = snapshot.watchlist
    # both keys are known on every base_reclaim_v1 row; only the `gates` key leaves them unknown
    assert a1.sector_relative_strength is not None and a1.base_width is not None
    assert canonical_numeric_text(a1.sector_relative_strength) == "0.01813104"
    assert canonical_numeric_text(a1.relative_return) == "0.02391239"
    assert canonical_numeric_text(a2.relative_return) == "0.00835147"
    assert canonical_numeric_text(a1.base_width) == "0.03012048"
    # 20-session median raw dollar volume: seven 98.00 * 1,000,000 sessions hold the middle
    assert canonical_numeric_text(a1.median_dollar_volume) == "98000000.00000000"
    assert canonical_numeric_text(a2.median_dollar_volume) == "107000000.00000000"


# --- evaluation invariants and the value insertion order (issue #22) ----------------------


def test_a_pass_names_nothing_missing_and_an_unknown_names_something(
    snapshot: CandidateSnapshot,
) -> None:
    # The code-side control (issue #22) of the two CHECKs of migrations/0005_run_results.sql,
    # funnel_evaluation_pass (migrations/README.md: "a pass misses nothing") and
    # funnel_evaluation_unknown: a PASS evaluation names nothing missing, an UNKNOWN one names
    # something. The UNKNOWN half repeats
    # test_every_value_carries_run_dataset_setup_and_cutoff_provenance on purpose. The fixture holds
    # all three statuses (SYN-A8's universe evaluation is the one UNKNOWN), so neither half is
    # vacuous. A pin of ADR "Status precedence" ("else UNKNOWN when a component is missing, else
    # PASS"; "An UNKNOWN evaluation always names at least one missing feature"): current behaviour,
    # green from the start.
    assert {e.status for e in snapshot.evaluations} == set(StageStatus)
    for evaluation in snapshot.evaluations:
        if evaluation.status is StageStatus.PASS:
            assert evaluation.missing == (), evaluation
        if evaluation.status is StageStatus.UNKNOWN:
            assert evaluation.missing != (), evaluation


@pytest.mark.parametrize(
    ("stage", "names"),
    [
        pytest.param(
            Stage.UNIVERSE,
            ["raw_close", "median_dollar_volume_20", "history_sessions"],
            id="universe",
        ),
        pytest.param(
            Stage.SECTOR, ["sector_relative_strength_20", "sector_breadth_50"], id="stage-1"
        ),
        pytest.param(
            Stage.LEADER,
            [
                "return_60",
                "sector_return_60",
                "relative_return_60",
                "leader_rank",
                "leader_count",
                "close",
                "sma_50",
                "sma_200",
            ],
            id="stage-2",
        ),
        pytest.param(
            Stage.CONSOLIDATION,
            ["base_width_20", "atr_5", "atr_20", "atr_ratio_5_20", "volume_ratio_5_20"],
            id="stage-3",
        ),
        pytest.param(
            Stage.ACCUMULATION,
            ["up_dollar_volume_20", "down_dollar_volume_20", "accumulation_ratio_20"],
            id="stage-4",
        ),
        pytest.param(
            Stage.SETUP,
            [
                "pivot",
                "invalidation_boundary",
                "atr_20",
                "epsilon",
                "close",
                "pivot_distance",
                "split_resolved",
                "splits_checked",
                "splits_before_window",
            ],
            id="stage-5",
        ),
    ],
)
def test_syn_a1_records_its_values_in_insertion_order(
    snapshot: CandidateSnapshot, stage: Stage, names: list[str]
) -> None:
    # A pin of the value and missing insertion order (issue #22), current behaviour, green from the
    # start. report.json and report.html (reporting `_stage_cell`) and the funnel_evaluation.missing
    # rows take the tuple order as it is, while the canonical document sorts the names, so the
    # golden master cannot see a reordering. The expected names are the lists of issue #22's
    # acceptance criteria (stages 2-5) and of issue #24's "must not change" insertion order
    # (universe and stage 1), each the record order of the stage function with the setup file's
    # windows: the universe dollar-volume window 20, the sector windows 20 and 50, the leader return
    # window 60 and averages 50 and 200, consolidation 20 with ATR and volume 5 over 20,
    # accumulation 20, and stage 5's base and ATR windows 20. Stage 5 records the two split counts
    # because the fixture supplies a corporate-action file. SYN-A1 passes every stage, so nothing is
    # missing. The universe and stage-1 cases extend the issue's stages 2-5 on the owner's decision
    # of 2026-10-01.
    evaluation = _evaluation(snapshot, stage, "SYN-A1")
    assert evaluation.status is StageStatus.PASS
    assert [v.feature_name for v in evaluation.values] == names
    assert evaluation.missing == ()


# --- reported thresholds per stage (issue #23) --------------------------------------------

# The (name, unit) list each stage reports, in report order: the lists of issue #23's acceptance
# criteria, which give the names, units and order the funnel reported at HEAD (the setup file
# carries no unit).
STAGE_THRESHOLDS = {
    Stage.UNIVERSE: [
        ("min_raw_close", "price"),
        ("min_median_dollar_volume", "usd"),
        ("min_history_sessions", "sessions"),
    ],
    Stage.SECTOR: [("min_sector_relative_strength", "ratio"), ("min_breadth_share", "ratio")],
    Stage.LEADER: [("leader_share", "ratio")],
    Stage.CONSOLIDATION: [
        ("max_width", "ratio"),
        ("max_atr_ratio", "ratio"),
        ("max_volume_ratio", "ratio"),
    ],
    Stage.ACCUMULATION: [("min_accumulation_ratio", "ratio")],
    Stage.SETUP: [("max_pivot_distance", "ratio"), ("epsilon_atr_multiple", "ratio")],
}


def _assert_stage_thresholds(snapshot: CandidateSnapshot) -> None:
    """Each evaluation carries its stage's (name, unit) list from STAGE_THRESHOLDS, or none exactly
    where the issue's edge says: stage 1 or 2 with sector_membership_unknown. Every stage carries
    its list somewhere, and every sector carries stage 1's."""
    for evaluation in snapshot.evaluations:
        without_sector = (
            evaluation.stage in (Stage.SECTOR, Stage.LEADER)
            and evaluation.reason_code is ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN
        )
        expected = [] if without_sector else STAGE_THRESHOLDS[evaluation.stage]
        assert [(t.name, t.unit) for t in evaluation.thresholds] == expected, evaluation
    assert {e.stage for e in snapshot.evaluations if e.thresholds} == set(Stage)
    for sector in snapshot.sectors:
        assert [(t.name, t.unit) for t in sector.thresholds] == STAGE_THRESHOLDS[Stage.SECTOR]


def test_every_stage_reports_its_rule_thresholds_by_name_and_unit(
    snapshot: CandidateSnapshot,
) -> None:
    # A characterisation (issue #23): current behaviour, green from the start. The owner tied the
    # empty list to sector_membership_unknown on 2026-10-01; every fixture stock has a sector, so
    # here no list is empty. The canonical document sorts thresholds by name, so the golden master
    # cannot see their order; the report renders the tuple as it is.
    _assert_stage_thresholds(snapshot)


def test_a_stock_without_a_sector_reports_no_stage_1_or_2_thresholds(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    # A characterisation of the issue's edge (issue #23), green from the start; the owner asked for
    # it on 2026-10-01 after both reviewers found the edge's empty list asserted by no test. SYN-A1
    # without its one membership has no sector at the cutoff, so stage 1 (`_evaluate_membership`)
    # and stage 2 (the sector-less branch of `_evaluate_leaders`) are UNKNOWN
    # sector_membership_unknown and emit no thresholds, while stage 5 inherits UNKNOWN
    # prior_stage_unknown; the helper checks every other list, SYN-A1's included.
    memberships = tuple(m for m in inputs.sector_memberships if m.instrument_id != "SYN-A1")
    sectorless = evaluate_daily(
        replace(inputs, sector_memberships=memberships), setup, as_of=AS_OF, run=RUN
    )
    _assert_stage_thresholds(sectorless)
    for stage in (Stage.SECTOR, Stage.LEADER):
        evaluation = _evaluation(sectorless, stage, "SYN-A1")
        assert (evaluation.status, evaluation.reason_code) == (
            StageStatus.UNKNOWN,
            ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN,
        )
        assert evaluation.thresholds == ()  # the acceptance criterion, stated literally
    setup_stage = _evaluation(sectorless, Stage.SETUP, "SYN-A1")
    assert (setup_stage.status, setup_stage.reason_code) == (
        StageStatus.UNKNOWN,
        ReasonCode.PRIOR_STAGE_UNKNOWN,
    )


# --- canonical document and point-in-time ------------------------------------------------


def test_the_canonical_document_is_stable_and_excludes_execution_identity(
    snapshot: CandidateSnapshot, inputs: DailyInputs, setup: SetupDefinition
) -> None:
    document = candidate_snapshot_document(snapshot)
    first = canonical_json_bytes(document)
    assert json.loads(first) == document
    text = first.decode("ascii")
    assert RUN.calculation_run_id not in text
    assert "2026-08-27T20:06" not in text  # created_at
    assert "run-test-0001:SYN-A1" not in text  # setup_instance_id
    assert document["as_of"] == "2026-08-27T20:05:00.000000Z"
    assert document["setup_definition_hash"] == setup.definition_hash
    other = evaluate_daily(
        inputs,
        setup,
        as_of=AS_OF,
        run=RunIdentity(
            calculation_run_id="run-test-0002",
            dataset_manifest_hash=RUN.dataset_manifest_hash,
            created_at=RUN.created_at + timedelta(hours=3),
        ),
    )
    assert canonical_json_bytes(candidate_snapshot_document(other)) == first
    assert candidate_snapshot_hash(other) == candidate_snapshot_hash(snapshot)
    assert len(candidate_snapshot_hash(snapshot)) == 64


def test_future_bars_and_a_later_correction_do_not_change_the_pinned_evaluation(
    snapshot: CandidateSnapshot, setup: SetupDefinition
) -> None:

    leaked = _inputs(_next_session_bars() + _read_bars("corrections/SYN-B1.2026-08-27.csv"))
    # 13 instruments x 260 rows + SYN-A8 259 + SYN-B2 150 on three bases, plus 45 + 3 leaked
    assert len(leaked.bars) == 3 * (13 * 260 + 259 + 150) + 45 + 3
    replayed = evaluate_daily(leaked, setup, as_of=AS_OF, run=RUN)
    assert candidate_snapshot_document(replayed) == candidate_snapshot_document(snapshot)
    assert candidate_snapshot_hash(replayed) == candidate_snapshot_hash(snapshot)


def test_a_later_cutoff_sees_the_correction_and_changes_the_hash(
    snapshot: CandidateSnapshot, setup: SetupDefinition
) -> None:
    leaked = _inputs(_next_session_bars() + _read_bars("corrections/SYN-B1.2026-08-27.csv"))
    later = evaluate_daily(leaked, setup, as_of=datetime(2026, 8, 28, 6, 5, tzinfo=UTC), run=RUN)
    # d is still 2026-08-27 (the next session has not closed), but the 5.02 correction is ready
    assert later.session_date == date(2026, 8, 27)
    b1 = _evaluation(later, Stage.UNIVERSE, "SYN-B1")
    assert b1.status is StageStatus.PASS
    assert _value(b1, "raw_close") == "5.02000000"
    assert _counts(later, Stage.UNIVERSE) == (10, 4, 1)
    assert [r.instrument_id for r in later.watchlist] == ["SYN-A1", "SYN-A2"]
    assert candidate_snapshot_hash(later) != candidate_snapshot_hash(snapshot)


def test_the_next_session_bar_flips_syn_b1_at_a_later_cutoff(
    snapshot: CandidateSnapshot, setup: SetupDefinition
) -> None:
    # Issue #6: without the correction only a cutoff after the 2026-08-28 close (its bars are
    # ready at 20:01:00Z) sees SYN-B1's 5.01. The window of sessions 241-260 then holds the
    # closes 4.81 ... 4.99 and 5.01 at 10,000,000 shares; the sorted 10th and 11th dollar
    # volumes are 49,000,000 and 49,100,000, and the history counts 260 + 1 sessions. The
    # session list ends on 2026-08-28, so no setup can be frozen: the watchlist is empty.
    later = evaluate_daily(
        _inputs(_next_session_bars()),
        setup,
        as_of=datetime(2026, 8, 28, 20, 5, tzinfo=UTC),
        run=RUN,
    )
    assert (later.session_date, later.next_session_date) == (date(2026, 8, 28), None)
    b1 = _evaluation(later, Stage.UNIVERSE, "SYN-B1")
    assert b1.status is StageStatus.PASS
    assert _value(b1, "raw_close") == "5.01000000"
    assert _value(b1, "median_dollar_volume_20") == "49050000.00000000"
    assert _value(b1, "history_sessions") == "261.00000000"
    assert _counts(later, Stage.UNIVERSE) == (10, 4, 1)
    assert later.watchlist == ()
    for instrument_id in ("SYN-A1", "SYN-A2"):
        setup_stage = _evaluation(later, Stage.SETUP, instrument_id)
        assert (setup_stage.status, setup_stage.reason_code) == (
            StageStatus.UNKNOWN,
            ReasonCode.NEXT_SESSION_UNKNOWN,
        )
    assert candidate_snapshot_hash(later) != candidate_snapshot_hash(snapshot)


def test_a_cutoff_before_readiness_is_a_valid_empty_result(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    # 30 s after the close: the session is over, its bars are ready only at 20:01:00Z
    early = evaluate_daily(
        inputs, setup, as_of=datetime(2026, 8, 27, 20, 0, 30, tzinfo=UTC), run=RUN
    )
    assert early.session_date == date(2026, 8, 27)
    assert early.watchlist == ()
    # SYN-B2 is the one known outcome: 149 complete sessions before the unready bar can never
    # reach 200, so its history check fails; every other stock is UNKNOWN, never FAIL.
    assert _counts(early, Stage.UNIVERSE) == (0, 4, 11)  # SYN-B2 and the three ETFs fail
    assert all(s.status is StageStatus.UNKNOWN for s in early.sectors)
    reasons = {
        e.instrument_id: e.reason_code for e in early.evaluations if e.stage is Stage.UNIVERSE
    }
    assert reasons.pop("SYN-B2") is ReasonCode.UNIVERSE_HISTORY_SHORT
    for etf in ("BENCH", "SECT-A", "SECT-B"):
        assert reasons.pop(etf) is ReasonCode.UNIVERSE_INSTRUMENT_TYPE_EXCLUDED
    assert set(reasons.values()) == {ReasonCode.BARS_MISSING}
    assert (
        _value(_evaluation(early, Stage.UNIVERSE, "SYN-B2"), "history_sessions") == "149.00000000"
    )


def test_a_cutoff_outside_the_setup_validity_is_rejected(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    with pytest.raises(ValueError, match="valid"):
        evaluate_daily(inputs, setup, as_of=datetime(2025, 8, 14, 23, 0, tzinfo=UTC), run=RUN)


def test_a_naive_cutoff_is_rejected(inputs: DailyInputs, setup: SetupDefinition) -> None:
    with pytest.raises(ValueError):
        evaluate_daily(inputs, setup, as_of=datetime(2026, 8, 27, 20, 5), run=RUN)  # noqa: DTZ001


def test_no_corporate_action_input_makes_stage_5_unknown(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    blind = evaluate_daily(replace(inputs, corporate_actions=None), setup, as_of=AS_OF, run=RUN)
    a1 = _evaluation(blind, Stage.SETUP, "SYN-A1")
    assert a1.status is StageStatus.UNKNOWN
    assert a1.reason_code is ReasonCode.CORPORATE_ACTIONS_UNKNOWN
    assert blind.watchlist == ()
    assert _counts(blind, Stage.SETUP) == (0, 7, 2)


def test_a_split_pending_for_the_next_session_keeps_the_stock_off_the_watchlist(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    # Stage 5's split FAIL gate through evaluate_daily (R1 of issue #24's review, placed in #26 by
    # the owner on 2026-10-02). SYN-A1 passes every stage at the documented cutoff
    # (test_setup_stage_and_frozen_setups) and here gets a 2-for-1 split known on 2026-08-21,
    # before the cutoff, and effective on 2026-08-28: after the cutoff session 2026-08-27 and on
    # the next session (test_the_cutoff_session_and_the_next_session_follow_the_session_list).
    # ADR "Split status": such a split is FAIL split_pending, and a FAIL is reported (ADR "Status
    # precedence"). split_resolved is a flag (ADR "Daily funnel", unit flag) whose 1 for a
    # resolved split test_setup_stage_and_frozen_setups pins on SYN-A6 (its inline hand check of
    # the two closes); a pending split is not resolved, so it records 0, the value owner decision
    # 4 of issue #26 names for this pin and that #24's review (R1) found unpinned. Nothing is
    # missing, and the pinned watchlist [SYN-A1, SYN-A2] loses SYN-A1. A pin of current behaviour,
    # green from the start.
    assert inputs.corporate_actions is not None
    pending = replace(
        _split(date(2026, 8, 28), datetime(2026, 8, 21, 21, 0, tzinfo=UTC)), instrument_id="SYN-A1"
    )
    snapshot = evaluate_daily(
        replace(inputs, corporate_actions=(*inputs.corporate_actions, pending)),
        setup,
        as_of=AS_OF,
        run=RUN,
    )
    a1 = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert (a1.status, a1.reason_code) == (StageStatus.FAIL, ReasonCode.SPLIT_PENDING)
    assert _value(a1, "split_resolved") == "0.00000000"
    assert a1.missing == ()
    assert [row.instrument_id for row in snapshot.watchlist] == ["SYN-A2"]


def test_a_missing_stage_5_feature_alone_makes_stage_5_unknown_bars_missing(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    # The stage-5 fallback through evaluate_daily, with a missing stage-5 feature as the only
    # unknown (owner decision 5 of issue #26, 2026-10-02). Under the shipped windows a missing
    # stage-5 feature leaves stage 3 unknown or failed first (issue #24's worklog), so the case
    # widens the setup's ATR window to 249, as the leader-count case varies the leader rule, and
    # drops SYN-A1's split-adjusted bar of session index 39, 220 sessions before the cutoff at
    # index 259 (2025-10-10 in fixtures/demo/sessions.csv). By hand: ATR249 takes the last 249
    # true ranges, the bars of index 10..259, so the gap makes atr_249 and the epsilon derived
    # from it UNKNOWN (ADR "Gap rule"); pivot, boundary, close and pivot distance use the
    # 20-session base. Stages 1-4 use windows of at most 200 sessions (SMA200: index 60..259) and
    # 259 history sessions are at least 200, so SYN-A1 passes them as at the documented cutoff; it
    # has no split, and the next session is listed. The missing features are stage 5's only
    # unknown: UNKNOWN bars_missing (ADR "Status precedence"; the last unknown, #26 decision 1),
    # naming atr_249 and epsilon, asserted as a set under issue #20's rule, which issue #22 makes
    # binding (#26 decision 6), and the watchlist keeps SYN-A2 alone. A pin of current behaviour,
    # green from the start.
    dropped = inputs.sessions[259 - 220]
    assert dropped.session_date == date(2025, 10, 10)
    bars = tuple(
        bar
        for bar in inputs.bars
        if not (
            bar.key.instrument_id == "SYN-A1"
            and bar.key.price_basis is PriceBasis.SPLIT_ADJUSTED
            and bar.key.interval_start == dropped.open_at
        )
    )
    wide_atr = replace(setup, setup=replace(setup.setup, atr_window=249))
    snapshot = evaluate_daily(replace(inputs, bars=bars), wide_atr, as_of=AS_OF, run=RUN)
    for stage in (
        Stage.UNIVERSE,
        Stage.SECTOR,
        Stage.LEADER,
        Stage.CONSOLIDATION,
        Stage.ACCUMULATION,
    ):
        assert _evaluation(snapshot, stage, "SYN-A1").status is StageStatus.PASS, stage
    a1 = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert (a1.status, a1.reason_code) == (StageStatus.UNKNOWN, ReasonCode.BARS_MISSING)
    assert set(a1.missing) == {"atr_249", "epsilon"}
    assert [row.instrument_id for row in snapshot.watchlist] == ["SYN-A2"]


def test_a_close_too_far_below_the_pivot_fails_stage_5_and_leaves_the_watchlist(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    # Stage 5's distance failure through evaluate_daily (F-1 of issue #26's Review 2, placed here
    # by the owner on 2026-10-03): until now no test made the engine report
    # close_too_far_below_pivot, so the distance and the setup that the stage-5 body hands the
    # rule were pinned on the passing side only. The case lowers the setup's maximum pivot
    # distance to 0.0045, as the fallback case above widens the ATR window. By hand, from the
    # distances test_setup_stage_and_frozen_setups pins at the documented cutoff: SYN-A1's
    # 0.00400000 is at most 0.0045 and still qualifies; SYN-A2's 0.00455789 is above it and fails
    # stage 5 close_too_far_below_pivot (design 03 stage 5, "close at most ... below the top of
    # the base"). Both pass stages 1-4 as before, nothing is missing, and the pinned watchlist
    # [SYN-A1, SYN-A2] loses SYN-A2. A pin of current behaviour, green from the start.
    tight = replace(setup, setup=replace(setup.setup, max_pivot_distance=Decimal("0.0045")))
    snapshot = evaluate_daily(inputs, tight, as_of=AS_OF, run=RUN)
    a1 = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert _value(a1, "pivot_distance") == "0.00400000"
    assert (a1.status, a1.reason_code) == (StageStatus.PASS, None)
    a2 = _evaluation(snapshot, Stage.SETUP, "SYN-A2")
    assert _value(a2, "pivot_distance") == "0.00455789"
    assert (a2.status, a2.reason_code) == (StageStatus.FAIL, ReasonCode.CLOSE_TOO_FAR_BELOW_PIVOT)
    assert a2.missing == ()
    assert [row.instrument_id for row in snapshot.watchlist] == ["SYN-A1"]


def test_a_failed_stage_4_alone_fails_stage_5_and_leaves_the_watchlist(
    inputs: DailyInputs, setup: SetupDefinition
) -> None:
    # Stage 4 as a gate of stage 5 through evaluate_daily (F-2 of issue #26's Review 2, placed here
    # by the owner on 2026-10-03): no fixture stock fails stage 4 alone, so until now stage 4 could
    # drop out of the statuses stage 5 reads with every test green. The case raises the
    # accumulation minimum to 0.60. By hand, from the ratios test_accumulation_values pins:
    # SYN-A1's 0.57007503 is below 0.60 and fails stage 4 accumulation_below_min, while SYN-A2's
    # 0.61379808 still passes (design 03 stage 4, U/(U+D) at least the minimum). SYN-A1 passes the
    # universe and stages 1-3 as at the documented cutoff, and its pivot distance 0.00400000 is
    # within 3%, so the failed prior stage is stage 5's only failing check: FAIL prior_stage_failed
    # with nothing missing (ADR "Status precedence": stage 5 requires stages 1-4 PASS), and the
    # pinned watchlist [SYN-A1, SYN-A2] loses SYN-A1. A pin of current behaviour, green from the
    # start.
    strict = replace(setup, accumulation=replace(setup.accumulation, min_ratio=Decimal("0.60")))
    snapshot = evaluate_daily(inputs, strict, as_of=AS_OF, run=RUN)
    for stage in (Stage.UNIVERSE, Stage.SECTOR, Stage.LEADER, Stage.CONSOLIDATION):
        assert _evaluation(snapshot, stage, "SYN-A1").status is StageStatus.PASS, stage
    stage_four = _evaluation(snapshot, Stage.ACCUMULATION, "SYN-A1")
    assert _value(stage_four, "accumulation_ratio_20") == "0.57007503"
    assert (stage_four.status, stage_four.reason_code) == (
        StageStatus.FAIL,
        ReasonCode.ACCUMULATION_BELOW_MIN,
    )
    a1 = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert (a1.status, a1.reason_code) == (StageStatus.FAIL, ReasonCode.PRIOR_STAGE_FAILED)
    assert a1.missing == ()
    assert _evaluation(snapshot, Stage.SETUP, "SYN-A2").status is StageStatus.PASS
    assert [row.instrument_id for row in snapshot.watchlist] == ["SYN-A2"]


# --- hand-built unit cases ---------------------------------------------------------------


def _sector(sector: str, rs: str | None, breadth: str | None, members: int = 5) -> SectorValues:
    return SectorValues(
        sector=sector,
        proxy_instrument_id=f"X{sector}",
        relative_strength=None if rs is None else Decimal(rs),
        breadth=None if breadth is None else Decimal(breadth),
        member_count=members,
        above_count=None if breadth is None else 4,
    )


def test_sector_selection_caps_at_three_and_breaks_ties_by_sector_id(
    setup: SetupDefinition,
) -> None:
    values = [
        _sector("S-D", "0.02", "0.60"),
        _sector("S-B", "0.02", "0.60"),  # ties with S-D: id order S-B < S-D
        _sector("S-A", "0.05", "0.80"),
        _sector("S-E", "0.01", "0.90"),  # fourth by RS20: beyond the cap
        _sector("S-F", "-0.01", "1.00"),  # negative RS20
        _sector("S-G", "0.03", "0.50"),  # breadth below 55%
        _sector("S-H", "0.04", None, members=0),  # breadth unknown: excluded, not failed
        _sector("S-I", None, "0.70"),  # proxy or benchmark missing
    ]
    evaluations = evaluate_sectors(values, setup)
    by = {e.sector: e for e in evaluations}
    # Issue #19 (ADR "Pre-feed decision round", Sector cut): the passing order is S-A, S-B, S-D,
    # S-E. S-I (RS20 unknown) could outrank every one of them and S-H (0.04) all but S-A, so
    # S-A is 1 + 1 = 2 <= 3 and selected, S-B 2 + 2 and S-D 3 + 2 exceed the cap of 3 from a
    # position inside it (UNKNOWN), and S-E at position 4 is beyond it whatever the unknowns.
    assert [e.sector for e in evaluations if e.selected] == ["S-A"]
    assert by["S-A"].selection_rank == 1
    for sector in ("S-B", "S-D"):
        assert by[sector].status is StageStatus.UNKNOWN, sector
        assert by[sector].reason_code is ReasonCode.SECTOR_CUT_UNKNOWN, sector
        assert not by[sector].selected and by[sector].selection_rank is None, sector
    assert (
        by["S-E"].status is StageStatus.FAIL
        and by["S-E"].reason_code is ReasonCode.SECTOR_BEYOND_CAP
    )
    assert by["S-F"].reason_code is ReasonCode.SECTOR_RS_NOT_POSITIVE
    assert by["S-G"].reason_code is ReasonCode.SECTOR_BREADTH_BELOW_MIN
    assert (
        by["S-H"].status is StageStatus.UNKNOWN
        and by["S-H"].reason_code is ReasonCode.SECTOR_BREADTH_UNKNOWN
    )
    assert (
        by["S-I"].status is StageStatus.UNKNOWN
        and by["S-I"].reason_code is ReasonCode.SECTOR_PROXY_MISSING
    )
    # a known failure outranks an unknown component
    mixed = evaluate_sectors([_sector("S-J", "-0.01", None, members=0)], setup)
    assert (
        mixed[0].status is StageStatus.FAIL
        and mixed[0].reason_code is ReasonCode.SECTOR_RS_NOT_POSITIVE
    )


type Cut = tuple[StageStatus, ReasonCode | None, bool, int | None]
"""A sector's outcome at the cut: status, reason, selected and selection rank."""


def _cut(evaluation: SectorEvaluation) -> Cut:
    return evaluation.status, evaluation.reason_code, evaluation.selected, evaluation.selection_rank


def _selected(rank: int) -> Cut:
    return StageStatus.PASS, None, True, rank


CUT_UNKNOWN: Cut = (StageStatus.UNKNOWN, ReasonCode.SECTOR_CUT_UNKNOWN, False, None)
BREADTH_UNKNOWN: Cut = (StageStatus.UNKNOWN, ReasonCode.SECTOR_BREADTH_UNKNOWN, False, None)
PROXY_MISSING: Cut = (StageStatus.UNKNOWN, ReasonCode.SECTOR_PROXY_MISSING, False, None)
# S-A, S-B and S-C pass by their own components at positions 1, 2 and 3 of the cap of 3.
THREE_PASSING = [
    _sector("S-A", "0.05", "0.80"),
    _sector("S-B", "0.04", "0.70"),
    _sector("S-C", "0.02", "0.60"),
]


@pytest.mark.parametrize(
    ("unknown", "third", "own"),
    [
        # A: 0.03 lies between S-B and S-C, so S-U could outrank S-C only: 3 + 1 = 4 > 3
        pytest.param(_sector("S-U", "0.03", None, members=0), CUT_UNKNOWN, BREADTH_UNKNOWN, id="A"),
        # B: 0.01 is below S-C, so S-U could outrank nothing: 3 + 0 = 3
        pytest.param(
            _sector("S-U", "0.01", None, members=0), _selected(3), BREADTH_UNKNOWN, id="B"
        ),
        # C: an unknown RS20 could outrank all three: S-A 1 + 1 and S-B 2 + 1 stay selected at
        # their positions, S-C 3 + 1 = 4 > 3
        pytest.param(_sector("S-U", None, "0.80"), CUT_UNKNOWN, PROXY_MISSING, id="C"),
        # D, the tie edge at RS20 0.02: a smaller sector id (S-BZ < S-C) would sort before S-C
        pytest.param(
            _sector("S-BZ", "0.02", None, members=0),
            CUT_UNKNOWN,
            BREADTH_UNKNOWN,
            id="D-smaller-id",
        ),
        # ... and a larger one (S-U > S-C) would not
        pytest.param(
            _sector("S-U", "0.02", None, members=0),
            _selected(3),
            BREADTH_UNKNOWN,
            id="D-larger-id",
        ),
    ],
)
def test_an_unknown_sector_that_could_outrank_the_third_passing_sector_leaves_its_cut_unknown(
    setup: SetupDefinition,
    unknown: SectorValues,
    third: Cut,
    own: Cut,
) -> None:
    """Issue #19, ADR "Pre-feed decision round" (Sector cut): an UNKNOWN sector can outrank a
    passing one when its RS20 is unknown, greater, or equal with a smaller sector id; with `u`
    such sectors the passing sector at position `p` is selected when `p + u <= 3` and UNKNOWN
    `sector_cut_unknown` when `p <= 3 < p + u`. The UNKNOWN sector keeps its own reason."""
    by = {e.sector: e for e in evaluate_sectors([*THREE_PASSING, unknown], setup)}
    assert _cut(by["S-A"]) == _selected(1)
    assert _cut(by["S-B"]) == _selected(2)
    assert _cut(by["S-C"]) == third
    assert _cut(by[unknown.sector]) == own


def test_unknown_sectors_take_the_slots_after_a_passing_sector_not_its_rank(
    setup: SetupDefinition,
) -> None:
    """Case F of issue #19: two UNKNOWN sectors of unknown RS20 could outrank any passing
    sector. S-A alone is 1 + 2 = 3 <= 3 and selected at rank 1, its position among the passing
    sectors (owner decision of 2026-09-30: `selection_rank` stays `p`); S-B behind it is
    2 + 2 = 4 > 3 from position 2, UNKNOWN `sector_cut_unknown`."""
    unknown = [_sector("S-U1", None, "0.70"), _sector("S-U2", None, None, members=0)]
    alone = {e.sector: e for e in evaluate_sectors([THREE_PASSING[0], *unknown], setup)}
    assert _cut(alone["S-A"]) == _selected(1)
    with_b = {e.sector: e for e in evaluate_sectors([*THREE_PASSING[:2], *unknown], setup)}
    assert _cut(with_b["S-A"]) == _selected(1)
    assert _cut(with_b["S-B"]) == CUT_UNKNOWN
    assert {_cut(with_b[s]) for s in ("S-U1", "S-U2")} == {PROXY_MISSING}


# Stage 2 on values alone (issue #25): `evaluate_leaders` decides the leader cut and the trend
# chain from one sector's computed member values, with no bars or sessions. Every expected value
# is hand arithmetic from ADR "Leader cut" (count = ceil(0.20 x n) over the sector's members,
# ranked by relative return descending, then instrument_id; with u unknown members, positions
# at most count - u lead, positions beyond count do not, and those between are UNKNOWN
# leader_cut_unknown), the shipped share 0.20, ceil and SMA windows 50 and 200, ADR "Status
# precedence" (FAIL over UNKNOWN; check order cut, close vs SMA50, SMA50 vs SMA200), design 03
# stage 2 (C > SMA50 > SMA200, both strict) and ADR decimal-v1 (the eight-decimal quantize, L9).


def _leader(
    instrument_id: str,
    relative: str | None,
    *,
    close: str = "11",
    sma_fast: str = "10",
    sma_slow: str | None = "9",
) -> LeaderValues:
    """One member's stage-2 values; unstated ones pass the trend chain, 11 > 10 > 9 (issue #25)."""
    return LeaderValues(
        instrument_id=instrument_id,
        relative_return=None if relative is None else Decimal(relative),
        close=Decimal(close),
        sma_fast=Decimal(sma_fast),
        sma_slow=None if sma_slow is None else Decimal(sma_slow),
    )


def _nine_members(*unknown: str) -> list[LeaderValues]:
    """M-1 .. M-9 with relative returns 0.09 down to 0.01; the named members' are unknown."""
    return [
        _leader(f"M-{n}", None if f"M-{n}" in unknown else f"0.0{10 - n}") for n in range(1, 10)
    ]


def _leads(position: int, count: int) -> LeaderVerdict:
    return LeaderVerdict(
        status=StageStatus.PASS, reason_code=None, position=position, count=count, in_band=False
    )


def _below(position: int, count: int) -> LeaderVerdict:
    return LeaderVerdict(
        status=StageStatus.FAIL,
        reason_code=ReasonCode.LEADER_BELOW_CUT,
        position=position,
        count=count,
        in_band=False,
    )


def _band(position: int, count: int) -> LeaderVerdict:
    return LeaderVerdict(
        status=StageStatus.UNKNOWN,
        reason_code=ReasonCode.LEADER_CUT_UNKNOWN,
        position=position,
        count=count,
        in_band=True,
    )


def _unranked(reason: ReasonCode, count: int) -> LeaderVerdict:
    return LeaderVerdict(
        status=StageStatus.UNKNOWN, reason_code=reason, position=None, count=count, in_band=False
    )


def test_the_leader_count_is_strict_and_position_count_leads(setup: SetupDefinition) -> None:
    """L1: nine members, 0.20 x 9 = 1.80, ceil 2. M-1 and M-2 at positions 1 and 2 lead, M-3 ..
    M-9 at 3 .. 9 are below the cut, and none lies in the band: position 2 = count leads, so the
    cut is `position > count`, not `>=`."""
    assert evaluate_leaders(_nine_members(), setup) == (
        _leads(1, 2),
        _leads(2, 2),
        *(_below(position, 2) for position in range(3, 10)),
    )


def test_one_unknown_relative_return_leaves_the_last_slot_undecided(
    setup: SetupDefinition,
) -> None:
    """L2: M-2 unknown. Known 8, u 1, and the count stays ceil(0.20 x 9) = 2, since every member
    counts. M-1 at 1: 1 + 1 <= 2 leads. M-3 at 2: 2 <= 2 < 2 + 1 is UNKNOWN leader_cut_unknown in
    the band. M-4 .. M-9 at 3 .. 8 are below the cut. M-2 is UNKNOWN bars_missing, with no
    position and outside the band."""
    assert evaluate_leaders(_nine_members("M-2"), setup) == (
        _leads(1, 2),
        _unranked(ReasonCode.BARS_MISSING, 2),
        _band(2, 2),
        *(_below(position, 2) for position in range(3, 9)),
    )


def test_two_unknown_relative_returns_leave_no_decided_leader(setup: SetupDefinition) -> None:
    """L3: M-2 and M-3 unknown, u 2, so count - u is 0. M-1 at 1 and M-4 at 2 are UNKNOWN
    leader_cut_unknown; M-5 .. M-9 at 3 .. 7 are below the cut."""
    assert evaluate_leaders(_nine_members("M-2", "M-3"), setup) == (
        _band(1, 2),
        _unranked(ReasonCode.BARS_MISSING, 2),
        _unranked(ReasonCode.BARS_MISSING, 2),
        _band(2, 2),
        *(_below(position, 2) for position in range(3, 8)),
    )


def test_a_tie_goes_to_the_smaller_instrument_id_and_verdicts_keep_the_input_order(
    setup: SetupDefinition,
) -> None:
    """L4: B-2 and A-9 both 0.05; 0.20 x 2 = 0.40, ceil 1. A-9 sorts first by instrument_id and
    leads at position 1, B-2 at position 2 is below the cut; the verdicts come back in input
    order, B-2's first."""
    assert evaluate_leaders([_leader("B-2", "0.05"), _leader("A-9", "0.05")], setup) == (
        _below(2, 1),
        _leads(1, 1),
    )


@pytest.mark.parametrize(
    ("members", "rounding", "count"),
    [
        pytest.param(5, CountRounding.CEIL, 1, id="5-members-1.00"),
        pytest.param(6, CountRounding.CEIL, 2, id="6-members-1.20-ceil"),
        pytest.param(6, CountRounding.FLOOR, 1, id="6-members-1.20-floor"),
        pytest.param(11, CountRounding.CEIL, 3, id="11-members-2.20"),
    ],
)
def test_the_leader_count_rounds_share_times_members_as_the_rule_names(
    setup: SetupDefinition, members: int, rounding: CountRounding, count: int
) -> None:
    """L5: n members with relative returns from n hundredths down to 0.01. 0.20 x 5 = 1.00 is 1;
    0.20 x 6 = 1.20 is 2 under the shipped ceil and 1 under a leader rule naming floor;
    0.20 x 11 = 2.20 is 3. The member at position count leads, the one at count + 1 is below the
    cut."""
    assert isinstance(setup.leader, LeaderRule)  # the share form names a rounding (#34)
    variant = replace(setup, leader=replace(setup.leader, count_rounding=rounding))
    values = [_leader(f"M-{n}", f"0.{members + 1 - n:02d}") for n in range(1, members + 1)]
    verdicts = evaluate_leaders(values, variant)
    assert {verdict.count for verdict in verdicts} == {count}
    assert verdicts[count - 1] == _leads(count, count)
    assert verdicts[count] == _below(count + 1, count)


def test_an_unknown_relative_return_names_the_missing_proxy_or_the_missing_bars(
    setup: SetupDefinition,
) -> None:
    """L6: three members without a relative return; 0.20 x 3 = 0.60, ceil 1. With the sector's
    proxy return unknown each is UNKNOWN sector_proxy_missing, otherwise bars_missing; none has a
    position or lies in the band."""
    values = [_leader(f"P-{n}", None) for n in range(1, 4)]
    proxy_missing = evaluate_leaders(values, setup, sector_return_missing=True)
    assert proxy_missing == (_unranked(ReasonCode.SECTOR_PROXY_MISSING, 1),) * 3
    assert evaluate_leaders(values, setup) == (_unranked(ReasonCode.BARS_MISSING, 1),) * 3


def test_the_cut_is_checked_before_the_trend_chain_and_a_known_failure_wins(
    setup: SetupDefinition,
) -> None:
    """L7: the check order is the cut, close vs SMA50, SMA50 vs SMA200; FAIL wins over UNKNOWN."""
    # L2's M-3 in the band with close 10 = SMA fast 10: the trend fails and the band stays (the
    # producer still names leader_status)
    banded = _nine_members("M-2")
    banded[2] = _leader("M-3", "0.07", close="10")
    assert evaluate_leaders(banded, setup)[2] == LeaderVerdict(
        status=StageStatus.FAIL,
        reason_code=ReasonCode.TREND_CLOSE_NOT_ABOVE_SMA50,
        position=2,
        count=2,
        in_band=True,
    )
    # L1's M-3 below the cut with close 9 < SMA fast 10: the cut is the first check, as fixture
    # SYN-A5 pins through evaluate_daily
    falling = _nine_members()
    falling[2] = _leader("M-3", "0.07", close="9")
    assert evaluate_leaders(falling, setup)[2] == _below(3, 2)
    # a sector's only member, at position 1 of ceil(0.20 x 1) = 1, with SMA slow unknown
    assert evaluate_leaders([_leader("S-1", "0.05", sma_slow=None)], setup) == (
        LeaderVerdict(
            status=StageStatus.UNKNOWN,
            reason_code=ReasonCode.BARS_MISSING,
            position=1,
            count=1,
            in_band=False,
        ),
    )
    # L1's M-3 below the cut with SMA slow unknown: the known failure outranks the unknown
    partial = _nine_members()
    partial[2] = _leader("M-3", "0.07", sma_slow=None)
    assert evaluate_leaders(partial, setup)[2] == _below(3, 2)


@pytest.mark.parametrize(
    ("close", "sma_fast", "sma_slow", "status", "reason"),
    [
        pytest.param(
            "10.00",
            "10.00",
            "8.50",
            StageStatus.FAIL,
            ReasonCode.TREND_CLOSE_NOT_ABOVE_SMA50,
            id="close-equals-sma50",
        ),
        pytest.param(
            "11",
            "10",
            "10",
            StageStatus.FAIL,
            ReasonCode.TREND_SMA50_NOT_ABOVE_SMA200,
            id="sma50-equals-sma200",
        ),
        pytest.param(
            "10.00000001", "10", "9.99999999", StageStatus.PASS, None, id="one-quantum-above-each"
        ),
    ],
)
def test_the_trend_chain_is_strict_on_values_alone(
    setup: SetupDefinition,
    close: str,
    sma_fast: str,
    sma_slow: str,
    status: StageStatus,
    reason: ReasonCode | None,
) -> None:
    """L8: design 03 stage 2 "with C > SMA50 > SMA200", both strict. One member: count
    ceil(0.20 x 1) = 1, position 1, relative 0.05, so the cut passes and the chain decides. These
    are the T-CLOSE and T-SMA cases of the boundaries file on values alone; eight decimals
    survive the quantize."""
    member = _leader("T-1", "0.05", close=close, sma_fast=sma_fast, sma_slow=sma_slow)
    assert evaluate_leaders([member], setup) == (
        LeaderVerdict(status=status, reason_code=reason, position=1, count=1, in_band=False),
    )


def test_the_rule_compares_eight_decimal_contract_values(setup: SetupDefinition) -> None:
    """L9 (owner decision of 2026-10-02): the rule quantizes the values it is given (issue #25 In
    scope; ADR decimal-v1: filtering and ranking use the eight-decimal values). A close of
    10.000000004 is 10.00000000 = SMA fast 10, so the trend fails. Relative returns 0.050000004
    (B-1) and 0.050000001 (A-1) are both 0.05000000 and tie, so A-1 leads by instrument_id
    (0.20 x 2 = 0.40, ceil 1). Compared unquantized, both outcomes would flip."""
    assert evaluate_leaders([_leader("Q-1", "0.05", close="10.000000004")], setup) == (
        LeaderVerdict(
            status=StageStatus.FAIL,
            reason_code=ReasonCode.TREND_CLOSE_NOT_ABOVE_SMA50,
            position=1,
            count=1,
            in_band=False,
        ),
    )
    tied = [_leader("B-1", "0.050000004"), _leader("A-1", "0.050000001")]
    assert evaluate_leaders(tied, setup) == (_below(2, 1), _leads(1, 1))


def test_the_leader_count_is_taken_over_every_member_known_or_not(
    setup: SetupDefinition,
) -> None:
    """L10 (review 2 of 2026-10-02): six members, M-2 and M-3 unknown. The count is
    ceil(0.20 x 6) = ceil(1.20) = 2 over all six members, not ceil(0.20 x 4) = 1 over the four
    known. M-1 at 1 and M-4 at 2: 1 + 2 and 2 + 2 exceed 2, so both lie in the band; M-5 at 3 and
    M-6 at 4 are below the cut. Over the known members alone M-4 would be below a cut of 1."""
    six = [_leader(f"M-{n}", None if n in (2, 3) else f"0.0{7 - n}") for n in range(1, 7)]
    assert evaluate_leaders(six, setup) == (
        _band(1, 2),
        _unranked(ReasonCode.BARS_MISSING, 2),
        _unranked(ReasonCode.BARS_MISSING, 2),
        _band(2, 2),
        _below(3, 2),
        _below(4, 2),
    )


def test_a_known_relative_return_under_a_missing_proxy_return_is_never_pass(
    setup: SetupDefinition,
) -> None:
    """L11 (owner decision 5 of 2026-10-02): the public rule can receive known relative returns
    with the sector's proxy return unknown, which evaluate_daily never produces. The members are
    ranked and cut as in L2, but sector_proxy_missing is set first: M-1 at position 1 and M-3 in
    the band are UNKNOWN sector_proxy_missing, never PASS, and M-3 keeps in_band; M-4 .. M-9 at
    3 .. 8 are below the cut, a known failure winning over the unknown."""
    flagged = evaluate_leaders(_nine_members("M-2"), setup, sector_return_missing=True)
    assert flagged == (
        LeaderVerdict(
            status=StageStatus.UNKNOWN,
            reason_code=ReasonCode.SECTOR_PROXY_MISSING,
            position=1,
            count=2,
            in_band=False,
        ),
        _unranked(ReasonCode.SECTOR_PROXY_MISSING, 2),
        LeaderVerdict(
            status=StageStatus.UNKNOWN,
            reason_code=ReasonCode.SECTOR_PROXY_MISSING,
            position=2,
            count=2,
            in_band=True,
        ),
        *(_below(position, 2) for position in range(3, 9)),
    )


# --- stage 2 under the count form (issue #34) -------------------------------------------------
# Owner decisions of 2026-10-09 on the issue's open points: keys `count` and `ema_window`, the
# recorded value `ema_<n>`, the code `trend_close_not_above_ema`, the threshold `max_leaders`.
# Rules: design 07 "Leaders and trend" (a fixed 3 per sector through the three-way cut; the one
# strict leg `C_d > EMA50_d`; members ranked before the trend check), design 07 "Notation" and
# ADR 2026-10-07 "EMA" (`5n` closes, the SMA seed, one quantize), ADR "Status precedence".


@pytest.fixture(scope="module")
def count_setup() -> SetupDefinition:
    """The count form on the shipped document: count 3, EMA50, return window 60."""
    return _count_form(ema_window=50)


def _shipped_with(keys: dict[str, Any], **document_keys: str) -> SetupDefinition:
    """The shipped document with these definition keys (and top-level keys) set. The hash is
    recomputed because it is structural, not an expected value (`_with_definition_keys`, as the
    robustness tests do)."""
    document = json.loads((ROOT / "setups" / "base_reclaim_v1.json").read_text(encoding="utf-8"))
    return setup_definition_from_document(
        _with_definition_keys({**document, **document_keys}, keys)
    )


def _count_form(*, ema_window: int) -> SetupDefinition:
    """The shipped document with the leader section in the count form."""
    return _shipped_with({"leader": {**COUNT_FORM, "ema_window": ema_window}})


def _count_leader(
    instrument_id: str, relative: str | None, *, close: str | None = "11", ema: str | None = "10"
) -> LeaderValues:
    """One member's stage-2 values under the count form; unstated ones pass the leg, 11 > 10."""
    return LeaderValues(
        instrument_id=instrument_id,
        relative_return=None if relative is None else Decimal(relative),
        close=None if close is None else Decimal(close),
        ema=None if ema is None else Decimal(ema),
    )


def _seven_members(*unknown: str) -> list[LeaderValues]:
    """C-1 .. C-7 with relative returns 0.30, 0.20, 0.10, 0.05, 0.00, -0.05, -0.10; the named
    members' are unknown."""
    relatives = ("0.30", "0.20", "0.10", "0.05", "0.00", "-0.05", "-0.10")
    return [
        _count_leader(f"C-{n}", None if f"C-{n}" in unknown else relative)
        for n, relative in enumerate(relatives, start=1)
    ]


def test_a_fixed_count_leads_the_first_three_and_cuts_the_rest(
    count_setup: SetupDefinition, setup: SetupDefinition
) -> None:
    """L1 of issue #34: seven members above their EMA and count 3. Positions 1 to 3 lead, 4 to
    7 are below the cut, and `count` is 3 on every verdict; v1's share 0.20 `ceil` would give
    ceil(1.4) = 2 on the same sector."""
    assert evaluate_leaders(_seven_members(), count_setup) == (
        _leads(1, 3),
        _leads(2, 3),
        _leads(3, 3),
        *(_below(position, 3) for position in range(4, 8)),
    )
    assert {verdict.count for verdict in evaluate_leaders(_seven_members(), setup)} == {2}


def test_an_unknown_member_leaves_the_third_slot_of_the_fixed_count_undecided(
    count_setup: SetupDefinition,
) -> None:
    """L2: C-2 (0.20) unknown, u = 1. C-1 at 1: 1 + 1 <= 3 leads; C-3 at 2: 2 + 1 <= 3 leads;
    C-4 at 3: 3 <= 3 < 4 is UNKNOWN leader_cut_unknown in the band (the producer names
    `leader_status`); C-5 .. C-7 at 4 .. 6 are below the cut; C-2 is UNKNOWN bars_missing with no
    position."""
    assert evaluate_leaders(_seven_members("C-2"), count_setup) == (
        _leads(1, 3),
        _unranked(ReasonCode.BARS_MISSING, 3),
        _leads(2, 3),
        _band(3, 3),
        _below(4, 3),
        _below(5, 3),
        _below(6, 3),
    )


def test_a_sector_smaller_than_the_count_leads_every_member(count_setup: SetupDefinition) -> None:
    """L3: two members above their EMA and count 3: both lead (positions 1 and 2 are at most 3)."""
    two = [_count_leader("C-1", "0.30"), _count_leader("C-2", "0.20")]
    assert evaluate_leaders(two, count_setup) == (_leads(1, 3), _leads(2, 3))


def test_a_leader_failing_the_ema_leg_is_not_replaced_by_the_fourth(
    count_setup: SetupDefinition,
) -> None:
    """L4: L1's position-2 member on T1's 98.00 series (EMA50 5096/51 = 99.92156863): FAIL on
    the new code at position 2, and position 4 stays below the cut. The position-4 member on the
    same values reports leader_below_cut: the cut is checked first."""
    members = _seven_members()
    members[1] = _count_leader("C-2", "0.20", close="98.00", ema="99.92156863")
    verdicts = evaluate_leaders(members, count_setup)
    assert verdicts[1] == LeaderVerdict(
        status=StageStatus.FAIL,
        reason_code=ReasonCode.TREND_CLOSE_NOT_ABOVE_EMA,
        position=2,
        count=3,
        in_band=False,
    )
    assert verdicts[3] == _below(4, 3)
    falling = _seven_members()
    falling[3] = _count_leader("C-4", "0.05", close="98.00", ema="99.92156863")
    assert evaluate_leaders(falling, count_setup)[3] == _below(4, 3)


@pytest.mark.parametrize(
    ("close", "ema", "status", "reason"),
    [
        pytest.param("102.00", "100.07843137", StageStatus.PASS, None, id="close-above-ema"),
        pytest.param(
            "98.00",
            "99.92156863",
            StageStatus.FAIL,
            ReasonCode.TREND_CLOSE_NOT_ABOVE_EMA,
            id="close-below-ema",
        ),
        pytest.param(
            "100.00",
            "100.00000000",
            StageStatus.FAIL,
            ReasonCode.TREND_CLOSE_NOT_ABOVE_EMA,
            id="close-equals-ema",
        ),
        pytest.param(
            "100.00",
            "99.999999996",
            StageStatus.FAIL,
            ReasonCode.TREND_CLOSE_NOT_ABOVE_EMA,
            id="ema-quantizes-onto-the-close",
        ),
    ],
)
def test_the_ema_leg_is_strict_on_values_alone(
    count_setup: SetupDefinition,
    close: str,
    ema: str,
    status: StageStatus,
    reason: ReasonCode | None,
) -> None:
    """T1: one member, position 1 of count 3, so the leg decides. 249 closes of 100.00 then
    102.00 give EMA50 = (2 x 102 + 49 x 100) / 51 = 5104/51 = 100.07843137 and the leg passes;
    98.00 gives 5096/51 = 99.92156863, FAIL on the new code; 250 closes of 100.00 give
    100.00000000, equal to the close, FAIL (strict, design 07 "üzerinde"). The leg compares the
    eight-decimal contract values (issue In scope; L9 for the share form): an EMA of 99.999999996
    quantizes half-even to 100.00000000, equal to the close, FAIL, where the unquantized value
    would pass (the #34 review, 2026-10-09)."""
    member = _count_leader("T-1", "0.05", close=close, ema=ema)
    assert evaluate_leaders([member], count_setup) == (
        LeaderVerdict(status=status, reason_code=reason, position=1, count=3, in_band=False),
    )


def test_an_unknown_ema_is_bars_missing_after_the_cut(count_setup: SetupDefinition) -> None:
    """T2 on values alone: a member whose cut passes but whose EMA is unknown is UNKNOWN
    bars_missing; one below the cut keeps its known failure (ADR "Status precedence")."""
    assert evaluate_leaders([_count_leader("S-1", "0.05", ema=None)], count_setup) == (
        LeaderVerdict(
            status=StageStatus.UNKNOWN,
            reason_code=ReasonCode.BARS_MISSING,
            position=1,
            count=3,
            in_band=False,
        ),
    )
    partial = _seven_members()
    partial[3] = _count_leader("C-4", "0.05", ema=None)
    assert evaluate_leaders(partial, count_setup)[3] == _below(4, 3)
    # an unknown close beside a known EMA is a missing component too: UNKNOWN, never PASS (the
    # #34 review, 2026-10-09)
    assert evaluate_leaders([_count_leader("S-2", "0.05", close=None)], count_setup) == (
        LeaderVerdict(
            status=StageStatus.UNKNOWN,
            reason_code=ReasonCode.BARS_MISSING,
            position=1,
            count=3,
            in_band=False,
        ),
    )


def test_the_band_and_the_ema_leg_keep_the_status_precedence(
    count_setup: SetupDefinition,
) -> None:
    """L2's sector (C-2 unknown, u = 1), C-4 at position 3 in the band (3 <= 3 < 4). ADR "Status
    precedence" and the issue's reason order (cut, then the EMA leg, then the unknowns): on
    98.00 under 99.92156863 C-4 fails the leg, and a known failure wins over the band's unknown
    (FAIL trend_close_not_above_ema, as L7 for the share form); with an unknown EMA it stays
    leader_cut_unknown, the earlier unknown (the #34 review, 2026-10-09)."""
    failing = _seven_members("C-2")
    failing[3] = _count_leader("C-4", "0.05", close="98.00", ema="99.92156863")
    assert evaluate_leaders(failing, count_setup)[3] == LeaderVerdict(
        status=StageStatus.FAIL,
        reason_code=ReasonCode.TREND_CLOSE_NOT_ABOVE_EMA,
        position=3,
        count=3,
        in_band=True,
    )
    unknown = _seven_members("C-2")
    unknown[3] = _count_leader("C-4", "0.05", ema=None)
    assert evaluate_leaders(unknown, count_setup)[3] == _band(3, 3)


# E4 and T2 through evaluate_daily: 300 sessions of consecutive days. E-1 closes at 200.00 for 50
# sessions, then at 100.00 for 250: EMA50 reads only the last 5 x 50 = 250 closes, so it is exactly
# 100.00 and the strict leg fails. E-2 has bars on the last 249 sessions only and E-3 lacks the bar
# of session index 100 (outside the 61-session R60 window and the 20-session stage-3/4 windows):
# each EMA window is short or has a gap, so the EMA is UNKNOWN, named in `missing`, not recorded.
# Every stock closes flat at 100.00 over the last 61 sessions, as does the proxy PX, so each
# relative return is 0 and the instrument-id tie ranks E-1, E-2, E-3 at 1, 2, 3, all within the
# count. The universe admits E-2 with 249 history sessions (at least 200) and a dollar volume of
# 100,000,000 (above 20,000,000); the benchmark BM is flat too (stage 1 is not under test).
EMA_FIRST_OPEN = datetime(2025, 10, 1, 14, 30, tzinfo=UTC)
EMA_SESSIONS = tuple(
    SessionWindow(
        session_date=(EMA_FIRST_OPEN + timedelta(days=n)).date(),
        open_at=EMA_FIRST_OPEN + timedelta(days=n),
        close_at=EMA_FIRST_OPEN + timedelta(days=n) + timedelta(hours=6, minutes=30),
    )
    for n in range(300)
)
EMA_AS_OF = EMA_SESSIONS[-1].close_at + timedelta(hours=1)
EMA_RUN = RunIdentity(
    calculation_run_id="run-test-0034",
    dataset_manifest_hash="0" * 64,
    created_at=EMA_AS_OF + timedelta(minutes=1),
)


def _ema_bars(
    instrument_id: str,
    closes: Sequence[str],
    *,
    skip: int | None = None,
    flat: Mapping[PriceBasis, str] | None = None,
) -> list[BarRevision]:
    """One closed, ready bar per session on every basis with open = high = low = close and
    volume 1,000,000; `closes` ends at the last session, `skip` leaves that index out, and `flat`
    gives a basis one close for every session instead."""
    first = len(EMA_SESSIONS) - len(closes)
    bars: list[BarRevision] = []
    for offset, level in enumerate(closes):
        index = first + offset
        if index == skip:
            continue
        for basis in PriceBasis:
            close = level if flat is None else flat.get(basis, level)
            bars.append(_hand_bar(instrument_id, index, basis, (close, close, close, "1000000")))
    return bars


def _hand_bar(instrument_id: str, index: int, basis: PriceBasis, row: Sequence[str]) -> BarRevision:
    """A closed, `ok` daily bar on the hand feed at `EMA_SESSIONS[index]` from a (high, low,
    close, volume) row, open = close; received and ready a minute after the close."""
    high, low, close, volume = row
    session = EMA_SESSIONS[index]
    key = make_bar_key(
        instrument_id=instrument_id,
        feed="hand",
        timeframe=Timeframe.DAY,
        interval_start=session.open_at,
        price_basis=basis,
    )
    return make_bar_revision(
        key,
        interval_end=session.close_at,
        open_text=MarketDecimalText(close),
        high_text=MarketDecimalText(high),
        low_text=MarketDecimalText(low),
        close_text=MarketDecimalText(close),
        volume_text=MarketDecimalText(volume),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=session.close_at + timedelta(minutes=1),
        ready_at=session.close_at + timedelta(minutes=1),
        raw_object_hash="0" * 64,
    )


def _ema_inputs(*, e1_flat: Mapping[PriceBasis, str] | None = None) -> DailyInputs:
    early = datetime(2025, 1, 1, tzinfo=UTC)
    stocks = ("E-1", "E-2", "E-3")
    return DailyInputs(
        instruments=tuple(
            make_instrument(
                instrument_id=name,
                instrument_type="common_stock" if name in stocks else "etf",
                currency="USD",
                issuer_name=None,
            )
            for name in (*stocks, "PX", "BM")
        ),
        sector_memberships=tuple(
            make_sector_membership(
                instrument_id=name,
                sector="S",
                valid_from=early,
                valid_to=None,
                known_at=early,
                source="hand",
                mapping_version="v",
            )
            for name in stocks
        ),
        sector_proxies={"S": "PX"},
        benchmark_instrument_id="BM",
        sessions=EMA_SESSIONS,
        bars=tuple(
            _ema_bars("E-1", ["200.00"] * 50 + ["100.00"] * 250, flat=e1_flat)
            + _ema_bars("E-2", ["100.00"] * 249)
            + _ema_bars("E-3", ["100.00"] * 300, skip=100)
            + _ema_bars("PX", ["100.00"] * 300)
            + _ema_bars("BM", ["100.00"] * 300)
        ),
        corporate_actions=(),
        feed="hand",
    )


def test_the_count_form_reads_the_last_five_windows_and_names_a_missing_ema(
    count_setup: SetupDefinition,
) -> None:
    """E4 and T2 of issue #34 through evaluate_daily (the block comment above): E-1's EMA50 is
    100.00000000 from the last 250 closes alone and the strict leg fails on the new code, with
    `close`, `ema_50`, `leader_count` and the rank recorded and no SMA value; E-2 (249 sessions)
    and E-3 (one session missing in the window) are UNKNOWN bars_missing naming `ema_50` only."""
    snapshot = evaluate_daily(_ema_inputs(), count_setup, as_of=EMA_AS_OF, run=EMA_RUN)
    e1 = _evaluation(snapshot, Stage.LEADER, "E-1")
    assert (e1.status, e1.reason_code) == (StageStatus.FAIL, ReasonCode.TREND_CLOSE_NOT_ABOVE_EMA)
    assert _value(e1, "ema_50") == "100.00000000"
    assert _value(e1, "close") == "100.00000000"
    assert _value(e1, "leader_count") == "3.00000000"
    assert _value(e1, "leader_rank") == "1.00000000"
    assert e1.missing == ()
    assert [v.feature_name for v in e1.values if v.feature_name.startswith("sma_")] == []
    assert [(t.name, t.unit) for t in e1.thresholds] == [("max_leaders", "count")]
    for name, rank in (("E-2", "2"), ("E-3", "3")):
        evaluation = _evaluation(snapshot, Stage.LEADER, name)
        assert (evaluation.status, evaluation.reason_code) == (
            StageStatus.UNKNOWN,
            ReasonCode.BARS_MISSING,
        ), name
        assert evaluation.missing == ("ema_50",), name
        assert "ema_50" not in {v.feature_name for v in evaluation.values}, name
        assert _value(evaluation, "leader_rank") == f"{rank}.00000000", name
    assert _counts(snapshot, Stage.LEADER) == (0, 1, 2)
    assert _evaluation(snapshot, Stage.UNIVERSE, "E-2").status is StageStatus.PASS


def test_the_count_form_reads_split_adjusted_levels(count_setup: SetupDefinition) -> None:
    """Design 07 "Notation" (the last 5n split-adjusted closes) and ADR 2026-10-07 "Price bases"
    (split-adjusted for close, SMA, EMA): E-1 as in E4, with its raw bars flat at 150.00 and its
    total-return bars flat at 50.00 (the #34 review, 2026-10-09). The raw close still admits it
    (150.00 at least 5; dollar volume 150,000,000 at least 20,000,000) and the flat total-return
    series keeps its relative return 0, so it ranks first by id. Close and EMA50 read from the
    split-adjusted levels are both 100.00000000 and the strict leg fails; a close read from the
    raw bars (150.00 > 100.00) or an EMA read from the total-return bars (100.00 > 50.00) would
    pass."""
    inputs = _ema_inputs(e1_flat={PriceBasis.RAW: "150.00", PriceBasis.TOTAL_RETURN: "50.00"})
    snapshot = evaluate_daily(inputs, count_setup, as_of=EMA_AS_OF, run=EMA_RUN)
    e1 = _evaluation(snapshot, Stage.LEADER, "E-1")
    assert (e1.status, e1.reason_code) == (StageStatus.FAIL, ReasonCode.TREND_CLOSE_NOT_ABOVE_EMA)
    assert (_value(e1, "close"), _value(e1, "ema_50")) == ("100.00000000", "100.00000000")
    assert _value(e1, "leader_rank") == "1.00000000"


def test_the_recorded_ema_name_follows_the_window() -> None:
    """The recorded value is `ema_<n>` for the file's `ema_window` (owner decision of 2026-10-09;
    the #34 review): under a count form with EMA20, E-1 reads its last 5 x 20 = 100 closes, all
    100.00, and records `ema_20` = 100.00000000 and no other EMA value."""
    setup = _count_form(ema_window=20)
    snapshot = evaluate_daily(_ema_inputs(), setup, as_of=EMA_AS_OF, run=EMA_RUN)
    e1 = _evaluation(snapshot, Stage.LEADER, "E-1")
    assert _value(e1, "ema_20") == "100.00000000"
    assert [v.feature_name for v in e1.values if v.feature_name.startswith("ema_")] == ["ema_20"]


def _record(
    instrument_id: str, rs: str | None, rel: str, width: str, liquidity: str
) -> RankingRecord:
    return RankingRecord(
        instrument_id=instrument_id,
        sector="S",
        sector_relative_strength=None if rs is None else Decimal(rs),
        relative_return=Decimal(rel),
        base_width=Decimal(width),
        median_dollar_volume=Decimal(liquidity),
    )


def test_ranking_order_and_the_display_limit() -> None:
    records = [
        _record("Z-01", "0.01", "0.05", "0.10", "50000000"),
        _record("Z-02", "0.02", "0.01", "0.10", "50000000"),  # higher sector RS wins first
        _record("Z-03", "0.01", "0.05", "0.05", "10000000"),  # tighter base beats liquidity
        _record("Z-04", "0.01", "0.05", "0.10", "60000000"),  # more liquid than Z-01
        _record("A-05", "0.01", "0.05", "0.10", "50000000"),  # equal keys: id tie-break
    ]
    ranked, beyond = rank_candidates(records, max_rows=20)
    assert [r.instrument_id for r in ranked] == ["Z-02", "Z-03", "Z-04", "A-05", "Z-01"]
    assert beyond == ()
    many = [_record(f"M-{n:02d}", "0.01", "0.05", "0.10", "50000000") for n in range(21, 0, -1)]
    ranked, beyond = rank_candidates(many, max_rows=20)
    assert [r.instrument_id for r in ranked] == [f"M-{n:02d}" for n in range(1, 21)]
    assert [r.instrument_id for r in beyond] == ["M-21"]
    assert rank_candidates([], max_rows=20) == ((), ())


def test_a_display_limit_of_zero_displays_nothing_and_a_negative_one_is_refused() -> None:
    """Edge `max_rows == 0`. `rank_candidates` refuses with "max_rows must not be negative" and
    returns "the displayed rows (at most `max_rows`) and the survivors beyond the limit": zero
    is not negative, so no row is displayed and every record is beyond the limit, ranked."""
    low = _record("Z-01", "0.01", "0.05", "0.10", "50000000")
    high = _record("Z-02", "0.02", "0.01", "0.10", "50000000")  # higher sector RS ranks first
    assert rank_candidates([low, high], max_rows=0) == ((), (high, low))
    with pytest.raises(ContractError, match="max_rows must not be negative"):
        rank_candidates([low, high], max_rows=-1)


def _split_bar(
    index: int, close: str, basis: PriceBasis, instrument_id: str = "SPLIT"
) -> BarRevision:
    start = datetime(2026, 3, 16, 13, 30, tzinfo=UTC) + timedelta(days=index)
    key = make_bar_key(
        instrument_id=instrument_id,
        feed="hand",
        timeframe=Timeframe.DAY,
        interval_start=start,
        price_basis=basis,
    )
    return make_bar_revision(
        key,
        interval_end=start + timedelta(hours=6, minutes=30),
        open_text=MarketDecimalText(close),
        high_text=MarketDecimalText(close),
        low_text=MarketDecimalText(close),
        close_text=MarketDecimalText(close),
        volume_text=MarketDecimalText("1000"),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=start + timedelta(hours=7),
        ready_at=start + timedelta(hours=7),
        raw_object_hash="0" * 64,
    )


SPLIT_SESSIONS = tuple(
    SessionWindow(
        session_date=date(2026, 3, 16) + timedelta(days=i),
        open_at=datetime(2026, 3, 16, 13, 30, tzinfo=UTC) + timedelta(days=i),
        close_at=datetime(2026, 3, 16, 20, 0, tzinfo=UTC) + timedelta(days=i),
    )
    for i in range(6)
)


def _split(effective: date, known_at: datetime) -> CorporateActionRevision:
    return CorporateActionRevision(
        instrument_id="SPLIT",
        action_type=CorporateActionType.SPLIT,
        announced_date=effective - timedelta(days=7),
        effective_date=effective,
        ratio_numerator=2,
        ratio_denominator=1,
        amount=None,
        currency="USD",
        known_at=known_at,
        source="hand",
    )


def test_split_resolution_pending_and_unknown_cases() -> None:
    known = datetime(2026, 3, 10, 21, 0, tzinfo=UTC)
    adjusted = [
        _split_bar(i, c, PriceBasis.SPLIT_ADJUSTED)
        for i, c in enumerate(("10", "10", "11", "11", "12", "12"))
    ]
    # 2-for-1 effective on session index 2: raw = 2 x adjusted before, equal at and after
    resolved_raw = [
        _split_bar(i, c, PriceBasis.RAW) for i, c in enumerate(("20", "20", "11", "11", "12", "12"))
    ]
    unresolved_raw = [
        _split_bar(i, c, PriceBasis.RAW) for i, c in enumerate(("10", "10", "11", "11", "12", "12"))
    ]
    as_of = datetime(2026, 3, 21, 20, 5, tzinfo=UTC)  # after session index 5 closes

    def check(
        actions: list[CorporateActionRevision] | None,
        raw: Sequence[BarRevision | None],
        adjusted: Sequence[BarRevision | None],
    ) -> tuple[StageStatus, ReasonCode | None]:
        result = corporate_action_status(
            actions,
            instrument_id="SPLIT",
            as_of=as_of,
            sessions=SPLIT_SESSIONS,
            cutoff_index=5,
            next_session_date=date(2026, 3, 23),
            raw=raw,
            adjusted=adjusted,
        )
        return result.status, result.reason_code

    status, reason = check([_split(date(2026, 3, 18), known)], resolved_raw, adjusted)
    assert (status, reason) == (StageStatus.PASS, None)
    status, reason = check([_split(date(2026, 3, 18), known)], unresolved_raw, adjusted)
    assert (status, reason) == (StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED)
    # effective on the next session: the frozen pivot would be in the wrong share unit
    status, reason = check([_split(date(2026, 3, 23), known)], unresolved_raw, adjusted)
    assert (status, reason) == (StageStatus.FAIL, ReasonCode.SPLIT_PENDING)
    # effective later than the next session: no effect on this setup
    status, reason = check([_split(date(2026, 3, 30), known)], unresolved_raw, adjusted)
    assert (status, reason) == (StageStatus.PASS, None)
    # learned after the cutoff: not visible, whatever it says
    status, reason = check(
        [_split(date(2026, 3, 18), as_of + timedelta(seconds=1))], unresolved_raw, adjusted
    )
    assert (status, reason) == (StageStatus.PASS, None)
    # the bar before the effective session is missing: the check cannot run
    status, reason = check(
        [_split(date(2026, 3, 18), known)],
        [resolved_raw[0], None, *resolved_raw[2:]],
        [adjusted[0], None, *adjusted[2:]],
    )
    assert (status, reason) == (StageStatus.UNKNOWN, ReasonCode.BARS_MISSING)
    # no input at all
    status, reason = check(None, resolved_raw, adjusted)
    assert (status, reason) == (StageStatus.UNKNOWN, ReasonCode.CORPORATE_ACTIONS_UNKNOWN)


# Stage 5 on values alone (issue #26): `setup_verdict` decides the stage from the statuses of
# stages 1-4, the pivot distance, whether a stage-5 feature was recorded missing, the split check
# and whether a next session is listed, with no bars or sessions. Every expected value is hand
# arithmetic from ADR "Status precedence" (a known failure wins over an unknown; within each, the
# first check in the stage's fixed order) on the order issue #26 states (In scope: the prior
# stages, the pivot distance, the split check, the next session, and a missing feature last, owner
# decision 1 of 2026-10-02), design 03 stage 5 ("close at most 3% below the top of the base", the
# shipped max_pivot_distance 0.03), ADR "Split status" and "Cutoff and expiry", and ADR decimal-v1
# (the eight-decimal quantize, S1). Each case starts from one passing base and changes only what
# it names.

PRIOR_PASS = (StageStatus.PASS,) * 4
STAGE_1_FAILS = (StageStatus.FAIL, StageStatus.PASS, StageStatus.PASS, StageStatus.PASS)
STAGE_2_FAILS = (StageStatus.PASS, StageStatus.FAIL, StageStatus.PASS, StageStatus.PASS)
STAGE_2_UNKNOWN = (StageStatus.PASS, StageStatus.UNKNOWN, StageStatus.PASS, StageStatus.PASS)
STAGE_3_UNKNOWN = (StageStatus.PASS, StageStatus.PASS, StageStatus.UNKNOWN, StageStatus.PASS)
STAGE_4_FAILS = (StageStatus.PASS, StageStatus.PASS, StageStatus.PASS, StageStatus.FAIL)
STAGE_4_UNKNOWN = (StageStatus.PASS, StageStatus.PASS, StageStatus.PASS, StageStatus.UNKNOWN)
STAGE_1_FAILS_STAGE_2_UNKNOWN = (
    StageStatus.FAIL,
    StageStatus.UNKNOWN,
    StageStatus.PASS,
    StageStatus.PASS,
)
SPLIT_RESOLVED = SplitCheck(StageStatus.PASS, None, 0, 0)
PASSED = (StageStatus.PASS, None)
TOO_FAR = (StageStatus.FAIL, ReasonCode.CLOSE_TOO_FAR_BELOW_PIVOT)
UNKNOWN_BARS = (StageStatus.UNKNOWN, ReasonCode.BARS_MISSING)


def _verdict(
    setup: SetupDefinition,
    *,
    prior: tuple[StageStatus, ...] = PRIOR_PASS,
    distance: str | None = "0.01",
    feature_missing: bool = False,
    split: SplitCheck = SPLIT_RESOLVED,
    next_session_known: bool = True,
) -> tuple[StageStatus, ReasonCode | None]:
    """Stage 5 from the passing base of issue #26: stages 1-4 PASS, distance 0.01, no feature
    recorded missing, a resolved split check and a listed next session."""
    return setup_verdict(
        prior,
        None if distance is None else Decimal(distance),
        feature_missing=feature_missing,
        split=split,
        next_session_known=next_session_known,
        setup=setup,
    )


def test_a_pivot_distance_of_exactly_three_percent_qualifies_on_values_alone(
    setup: SetupDefinition,
) -> None:
    """S1: "close at most 3% below the top of the base" with the maximum 0.03. A distance of 0.03
    is not above it and passes; 0.03000001, one eight-decimal unit above, fails
    close_too_far_below_pivot; 0.030000004 is 0.03000000 at eight decimals (its ninth digit 4 is
    below half under ROUND_HALF_EVEN) and passes. An unknown distance with a missing feature is
    UNKNOWN bars_missing. Added by the review of 2026-10-03: the tie 0.030000005 rounds to the
    even 0.03000000 and passes, and 0.030000006 is 0.03000001 and fails (decimal-v1,
    ROUND_HALF_EVEN); a close at the pivot, distance 0, passes; and the maximum is the setup's own,
    so under a maximum of 0.05 a distance of 0.04 passes and 0.05000001 fails."""
    assert _verdict(setup, distance="0.03") == PASSED
    assert _verdict(setup, distance="0.03000001") == TOO_FAR
    assert _verdict(setup, distance="0.030000004") == PASSED
    assert _verdict(setup, distance=None, feature_missing=True) == UNKNOWN_BARS
    assert _verdict(setup, distance="0.030000005") == PASSED
    assert _verdict(setup, distance="0.030000006") == TOO_FAR
    assert _verdict(setup, distance="0") == PASSED
    wider = replace(setup, setup=replace(setup.setup, max_pivot_distance=Decimal("0.05")))
    assert _verdict(wider, distance="0.04") == PASSED
    assert _verdict(wider, distance="0.05000001") == TOO_FAR


def test_a_failed_prior_stage_comes_first_and_a_known_failure_outranks_an_unknown_one(
    setup: SetupDefinition,
) -> None:
    """S2: stage 5 requires stages 1-4 PASS, its first check. Stage 2 FAIL with distance 0.05 >
    0.03 is FAIL prior_stage_failed, reported before the distance. Stage 2 UNKNOWN with distance
    0.05 is FAIL close_too_far_below_pivot: a known failure outranks the unknown prior stage. Stage
    2 UNKNOWN with the base's 0.01 is UNKNOWN prior_stage_unknown. Added by the review of
    2026-10-03: the later stages count the same way, stage 4 FAIL with distance 0.05 being
    prior_stage_failed and stage 3 or stage 4 UNKNOWN prior_stage_unknown; and stage 1 FAIL beside
    stage 2 UNKNOWN is FAIL prior_stage_failed, the known failure outranking the unknown stage."""
    assert _verdict(setup, prior=STAGE_2_FAILS, distance="0.05") == (
        StageStatus.FAIL,
        ReasonCode.PRIOR_STAGE_FAILED,
    )
    assert _verdict(setup, prior=STAGE_2_UNKNOWN, distance="0.05") == TOO_FAR
    assert _verdict(setup, prior=STAGE_2_UNKNOWN) == (
        StageStatus.UNKNOWN,
        ReasonCode.PRIOR_STAGE_UNKNOWN,
    )
    assert _verdict(setup, prior=STAGE_4_FAILS, distance="0.05") == (
        StageStatus.FAIL,
        ReasonCode.PRIOR_STAGE_FAILED,
    )
    for later_unknown in (STAGE_3_UNKNOWN, STAGE_4_UNKNOWN):
        assert _verdict(setup, prior=later_unknown) == (
            StageStatus.UNKNOWN,
            ReasonCode.PRIOR_STAGE_UNKNOWN,
        ), later_unknown
    assert _verdict(setup, prior=STAGE_1_FAILS_STAGE_2_UNKNOWN) == (
        StageStatus.FAIL,
        ReasonCode.PRIOR_STAGE_FAILED,
    )


def test_a_failed_split_check_fails_stage_5_after_the_pivot_distance(
    setup: SetupDefinition,
) -> None:
    """S3: ADR "Split status": an unresolved split fails stage 5 split_unresolved and a split
    pending for the next session split_pending. The split check follows the pivot distance, so
    with distance 0.05 as well the distance's failure is the one reported. Added by the review of
    2026-10-03: the split's failure is a known failure too, so it outranks an unknown prior stage,
    a missing next session and a missing feature (ADR "Status precedence")."""
    unresolved = SplitCheck(StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED, 1, 0)
    assert _verdict(setup, split=unresolved) == (StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED)
    assert _verdict(setup, split=unresolved, distance="0.05") == TOO_FAR
    pending = SplitCheck(StageStatus.FAIL, ReasonCode.SPLIT_PENDING, 0, 0)
    assert _verdict(setup, split=pending) == (StageStatus.FAIL, ReasonCode.SPLIT_PENDING)
    split_fails = (StageStatus.FAIL, ReasonCode.SPLIT_UNRESOLVED)
    assert _verdict(setup, split=unresolved, prior=STAGE_2_UNKNOWN) == split_fails
    assert _verdict(setup, split=unresolved, next_session_known=False) == split_fails
    assert _verdict(setup, split=unresolved, feature_missing=True) == split_fails


def test_an_unknown_split_check_follows_the_prior_stages_and_yields_to_a_failure(
    setup: SetupDefinition,
) -> None:
    """S4: without a corporate-action source the split check is UNKNOWN corporate_actions_unknown
    (ADR "Split status"). With stage 2 UNKNOWN as well, the prior stages come first and
    prior_stage_unknown is reported; with distance 0.05 as well, the known failure outranks the
    unknown split. Added by the review of 2026-10-03: with stage 1 FAIL as well, the failed prior
    stage outranks the unknown split too."""
    blind = SplitCheck(StageStatus.UNKNOWN, ReasonCode.CORPORATE_ACTIONS_UNKNOWN, 0, 0)
    assert _verdict(setup, split=blind) == (
        StageStatus.UNKNOWN,
        ReasonCode.CORPORATE_ACTIONS_UNKNOWN,
    )
    assert _verdict(setup, split=blind, prior=STAGE_2_UNKNOWN) == (
        StageStatus.UNKNOWN,
        ReasonCode.PRIOR_STAGE_UNKNOWN,
    )
    assert _verdict(setup, split=blind, distance="0.05") == TOO_FAR
    assert _verdict(setup, split=blind, prior=STAGE_1_FAILS) == (
        StageStatus.FAIL,
        ReasonCode.PRIOR_STAGE_FAILED,
    )


def test_the_split_check_comes_before_the_next_session(setup: SetupDefinition) -> None:
    """S5: without a next listed session stage 5 has no expiry and is UNKNOWN
    next_session_unknown (ADR "Cutoff and expiry"). A split check that could not run for lack of
    bars, UNKNOWN bars_missing, precedes the next-session check and is the one reported. Added by
    the review of 2026-10-03: a known failure outranks the missing next session, distance 0.05
    giving FAIL close_too_far_below_pivot and stage 1 FAIL prior_stage_failed (ADR "Status
    precedence")."""
    assert _verdict(setup, next_session_known=False) == (
        StageStatus.UNKNOWN,
        ReasonCode.NEXT_SESSION_UNKNOWN,
    )
    unchecked = SplitCheck(StageStatus.UNKNOWN, ReasonCode.BARS_MISSING, 1, 0)
    assert _verdict(setup, next_session_known=False, split=unchecked) == UNKNOWN_BARS
    assert _verdict(setup, next_session_known=False, distance="0.05") == TOO_FAR
    assert _verdict(setup, next_session_known=False, prior=STAGE_1_FAILS) == (
        StageStatus.FAIL,
        ReasonCode.PRIOR_STAGE_FAILED,
    )


def test_a_missing_feature_is_the_last_unknown_and_never_outranks_a_failure(
    setup: SetupDefinition,
) -> None:
    """S6: a stage-5 feature recorded missing makes the stage UNKNOWN bars_missing, whether the
    distance is unknown or known (a missing epsilon, say). It is the last check (owner decision
    1), so a missing next session is reported first, with the distance known or, as for a missing
    pivot behind a missing expiry (the issue's open point 1), unknown; and a known failure, stage
    1 FAIL or the distance 0.05, outranks it. Added by the review of 2026-10-03: stage 1 FAIL
    outranks it with the distance unknown as well."""
    assert _verdict(setup, feature_missing=True, distance=None) == UNKNOWN_BARS
    assert _verdict(setup, feature_missing=True) == UNKNOWN_BARS
    assert _verdict(setup, feature_missing=True, next_session_known=False) == (
        StageStatus.UNKNOWN,
        ReasonCode.NEXT_SESSION_UNKNOWN,
    )
    assert _verdict(setup, feature_missing=True, distance=None, next_session_known=False) == (
        StageStatus.UNKNOWN,
        ReasonCode.NEXT_SESSION_UNKNOWN,
    )
    assert _verdict(setup, feature_missing=True, prior=STAGE_1_FAILS) == (
        StageStatus.FAIL,
        ReasonCode.PRIOR_STAGE_FAILED,
    )
    assert _verdict(setup, feature_missing=True, distance="0.05") == TOO_FAR
    assert _verdict(setup, feature_missing=True, distance=None, prior=STAGE_1_FAILS) == (
        StageStatus.FAIL,
        ReasonCode.PRIOR_STAGE_FAILED,
    )


@pytest.mark.parametrize(
    "split",
    [
        pytest.param(SplitCheck(StageStatus.FAIL, None, 0, 0), id="fail-without-reason"),
        pytest.param(SplitCheck(StageStatus.UNKNOWN, None, 0, 0), id="unknown-without-reason"),
        pytest.param(
            SplitCheck(StageStatus.PASS, ReasonCode.SPLIT_PENDING, 0, 0), id="pass-with-reason"
        ),
    ],
)
def test_a_split_check_whose_status_and_reason_disagree_is_refused(
    setup: SetupDefinition, split: SplitCheck
) -> None:
    """S7 (owner decision 3 of issue #26, 2026-10-02): the public rule can receive a split check
    that evaluate_daily never produces. A FAIL or UNKNOWN check without a reason would leave stage
    5 PASS on a failed or undetermined split, and a PASS check with a reason contradicts itself;
    each is refused."""
    with pytest.raises(ContractError, match="split check"):
        _verdict(setup, split=split)


def test_an_unknown_pivot_distance_is_never_pass(setup: SetupDefinition) -> None:
    """S8 (owner decision 3 of issue #26, 2026-10-02): an unknown distance with no feature recorded
    missing, which evaluate_daily never produces (a None distance always names pivot_distance), is
    still a missing component: UNKNOWN bars_missing, never PASS (ADR "Status precedence"; design
    03, "Neither missing data nor an unvalidated LLM claim can produce a passing result")."""
    assert _verdict(setup, distance=None) == UNKNOWN_BARS


# --- the market gate at stage 5 (issue #35) -------------------------------------------------------
# Owner decisions of 2026-10-09 on the issue's open points: the names of the issue's proposal, one
# FAIL code per leg, `bars_missing` when a market value cannot be determined (no id supplied
# included). Rules: design 07 "Gates" (the index `C_d > EMA50_d` and the volatility index
# `C_d < 17`, both strict, in the table's order, index first), design 07 "Market gate" (once per run
# on `d`, right after the prior-stage check, only `d`'s bar ready at `as_of`, a known failure
# winning over an unknown), ADR "Status precedence" and decimal-v1 (the eight-decimal values
# compared).
# Hand values (design 07 "Notation": the SMA of the first 50 closes seeds the EMA, each of the other
# 200 applies E = (2 x C + 49 x E) / 51): 249 index closes of 100.00 then 101.00 keep the seed and
# every flat step at 100, and the last step gives (202 + 4900) / 51 = 5102/51 =
# 100.0392156862745098039215686, 100.03921569 at eight decimals; 250 closes of 100.00 give
# 100.00000000; 249 of 100.00 then 99.00 give 5098/51 = 99.96078431372549019607843137, 99.96078431
# (the probes in the worklog).

MARKET_RULE = MarketRule(index_ema_window=50, max_volatility_close=Decimal("17"))
INDEX_FAILS = (StageStatus.FAIL, ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA)
VOLATILITY_FAILS = (StageStatus.FAIL, ReasonCode.MARKET_VOLATILITY_NOT_BELOW_MAX)
EMA_5102_51 = "100.0392156862745098039215686"
EMA_5098_51 = "99.96078431372549019607843137"


def _market(
    index_close: str | None,
    index_ema: str | None,
    volatility_close: str | None,
    *,
    rule: MarketRule = MARKET_RULE,
) -> tuple[StageStatus, ReasonCode | None]:
    """The market rule on hand values, under design 07's maximum 17 unless `rule` is given; None is
    a value that cannot be determined."""
    return market_verdict(
        MarketValues(
            index_close=None if index_close is None else Decimal(index_close),
            index_ema=None if index_ema is None else Decimal(index_ema),
            volatility_close=None if volatility_close is None else Decimal(volatility_close),
        ),
        rule,
    )


def test_both_market_legs_pass_on_values_alone() -> None:
    """G1 of issue #35: the index closes at 101.00 above its EMA50 5102/51 (100.03921569 at eight
    decimals) and the volatility index at 16.99, below 17: the market passes."""
    assert _market("101.00", EMA_5102_51, "16.99") == PASSED


def test_the_index_leg_is_strict_on_the_eight_decimal_ema() -> None:
    """G2: 250 closes of 100.00 give an EMA50 of 100.00000000, equal to the close, so the strict leg
    fails on the index code ("üzerinde", design 07 "Notation"); a close of 99.00 under 5098/51
    (99.96078431) fails too. On the eight-decimal contract values (the issue's In scope): an EMA of
    99.999999996 is 100.00000000 at eight decimals (its ninth digit 6 rounds up), equal to the close
    100.00, so the leg fails where the unquantized value would pass; so does a close of
    100.000000004, 100.00000000 at eight decimals (its ninth digit 4 rounds down), beside an EMA of
    100.00000000 (the review of 2026-10-09: no case quantized the close)."""
    assert _market("100.00", "100.00000000", "16.99") == INDEX_FAILS
    assert _market("99.00", EMA_5098_51, "16.99") == INDEX_FAILS
    assert _market("100.00", "99.999999996", "16.99") == INDEX_FAILS
    assert _market("100.000000004", "100.00000000", "16.99") == INDEX_FAILS


def test_the_volatility_leg_is_strict_below_the_maximum() -> None:
    """G3: a volatility close of 17.00 is not below 17 and fails on the volatility code (strict,
    "altında"); 16.99 passes. On the eight-decimal value: 16.999999996 is 17.00000000 at eight
    decimals and fails, where the unquantized value would pass. The leg reads the rule's maximum,
    not design 07's number (the review of 2026-10-09): under a maximum of 18, 17.50 passes and
    18.00 fails."""
    assert _market("101.00", EMA_5102_51, "17.00") == VOLATILITY_FAILS
    assert _market("101.00", EMA_5102_51, "16.99") == PASSED
    assert _market("101.00", EMA_5102_51, "16.999999996") == VOLATILITY_FAILS
    maximum_18 = MarketRule(index_ema_window=50, max_volatility_close=Decimal("18"))
    assert _market("101.00", EMA_5102_51, "17.50", rule=maximum_18) == PASSED
    assert _market("101.00", EMA_5102_51, "18.00", rule=maximum_18) == VOLATILITY_FAILS


def test_a_known_market_failure_wins_over_an_unknown_value() -> None:
    """G4: the index failing (250 closes of 100.00) beside an unknown volatility close is FAIL on
    the index code; an unknown index (no bar at `d`, so neither its close nor its EMA) beside a
    volatility close of 17.50 is FAIL on the volatility code; beside 16.99 it is UNKNOWN
    bars_missing (owner decision 3); both legs failing report the index code, the first in design
    07's table. With no value at all, as when no id is supplied, the market is UNKNOWN
    bars_missing."""
    assert _market("100.00", "100.00000000", None) == INDEX_FAILS
    assert _market(None, None, "17.50") == VOLATILITY_FAILS
    assert _market(None, None, "16.99") == UNKNOWN_BARS
    assert _market("100.00", "100.00000000", "17.50") == INDEX_FAILS
    assert _market(None, None, None) == UNKNOWN_BARS


def test_an_unknown_index_value_leaves_the_market_unknown() -> None:
    """G5: a gap inside the index's 250-session window leaves its EMA50 unknown while its close of
    101.00 is known; with the volatility close at 16.99 the market is UNKNOWN bars_missing. The
    public rule reads an unknown close beside a known EMA the same way, a pair the engine never
    builds, since the EMA's window ends at `d` (the review of 2026-10-09)."""
    assert _market("101.00", None, "16.99") == UNKNOWN_BARS
    assert _market(None, EMA_5102_51, "16.99") == UNKNOWN_BARS


def _legs(
    index_close: str | None, index_ema: str | None, volatility_close: str | None
) -> tuple[StageStatus, StageStatus]:
    """Each market leg's own verdict, index then volatility, on hand values under design 07's
    maximum 17; None is a value that cannot be determined."""
    legs = market_legs(
        MarketValues(
            index_close=None if index_close is None else Decimal(index_close),
            index_ema=None if index_ema is None else Decimal(index_ema),
            volatility_close=None if volatility_close is None else Decimal(volatility_close),
        ),
        MARKET_RULE,
    )
    return legs.index, legs.volatility


def test_each_market_leg_has_its_own_verdict_beside_the_gate_s() -> None:
    """Issue #55 (owner D1): each leg is PASS, FAIL or UNKNOWN by the gate's own strict comparisons
    on the eight-decimal values, and the gate's (status, reason) pair stays as #35 fixed it. On the
    browser tests' market-closed set MKT-IDX closes at 600 under its EMA50
    (2 x 600 + 49 x 623.50) / 51 = 31751.5 / 51 = 622.57843137 and MKT-VOL at 15.50 under 17: the
    index leg fails, the volatility leg holds, and the gate reports the index code. The index
    holding at 101.00 over 5102/51 beside a volatility close of 17.50 fails the volatility leg
    alone; a close of exactly 17.00 fails it too (strict, never `<=`), 16.99 holds. A missing
    volatility close leaves that leg UNKNOWN beside a holding index, a gap in the index's window
    (no EMA) leaves the index leg UNKNOWN beside a holding volatility leg, the gate UNKNOWN
    bars_missing in both; both legs failing are each FAIL, the gate on the index code."""
    fail, holds, unknown = StageStatus.FAIL, StageStatus.PASS, StageStatus.UNKNOWN
    assert _legs("600.00", "622.57843137", "15.50") == (fail, holds)
    assert _market("600.00", "622.57843137", "15.50") == INDEX_FAILS
    assert _legs("101.00", EMA_5102_51, "17.50") == (holds, fail)
    assert _market("101.00", EMA_5102_51, "17.50") == VOLATILITY_FAILS
    assert _legs("101.00", EMA_5102_51, "17.00") == (holds, fail)
    assert _legs("101.00", EMA_5102_51, "16.99") == (holds, holds)
    assert _legs("101.00", EMA_5102_51, None) == (holds, unknown)
    assert _market("101.00", EMA_5102_51, None) == UNKNOWN_BARS
    assert _legs("101.00", None, "16.99") == (unknown, holds)
    assert _market("101.00", None, "16.99") == UNKNOWN_BARS
    assert _legs("100.00", "100.00000000", "17.50") == (fail, fail)
    assert _market("100.00", "100.00000000", "17.50") == INDEX_FAILS


def _stage_5(
    setup: SetupDefinition,
    market: tuple[StageStatus, ReasonCode | None],
    *,
    prior: tuple[StageStatus, ...] = PRIOR_PASS,
    distance: str = "0.01",
    split: SplitCheck = SPLIT_RESOLVED,
) -> tuple[StageStatus, ReasonCode | None]:
    """Stage 5 on #26's passing base (stages 1-4 PASS, distance 0.01, no feature missing, a
    resolved split check, a listed next session) with the market's (status, reason) pair."""
    return setup_verdict(
        prior,
        Decimal(distance),
        feature_missing=False,
        split=split,
        next_session_known=True,
        setup=setup,
        market=market,
    )


def test_the_market_check_follows_the_prior_stages_and_precedes_the_rest_of_stage_5(
    market_setup: SetupDefinition,
) -> None:
    """P of issue #35: design 07 "Market gate" places the check right after the prior-stage check,
    before the pivot distance, the split, the next-session and the feature checks; a known failure
    wins over every unknown (ADR "Status precedence"). Stage 2 FAIL beside a failing market is FAIL
    prior_stage_failed; stage 2 UNKNOWN beside a market failing on the index is FAIL on the index
    code; a market UNKNOWN beside distance 0.05 (above 0.03) is FAIL close_too_far_below_pivot;
    stage 2 UNKNOWN beside a market UNKNOWN is UNKNOWN prior_stage_unknown; a market UNKNOWN
    beside a split check UNKNOWN corporate_actions_unknown is UNKNOWN with the market's reason.
    Pinning the same place on the failing side: a market failing on the volatility leg beside
    distance 0.05 reports the market's code. A passing market changes nothing on the base."""
    blind = SplitCheck(StageStatus.UNKNOWN, ReasonCode.CORPORATE_ACTIONS_UNKNOWN, 0, 0)
    assert _stage_5(market_setup, INDEX_FAILS, prior=STAGE_2_FAILS) == (
        StageStatus.FAIL,
        ReasonCode.PRIOR_STAGE_FAILED,
    )
    assert _stage_5(market_setup, INDEX_FAILS, prior=STAGE_2_UNKNOWN) == INDEX_FAILS
    assert _stage_5(market_setup, UNKNOWN_BARS, distance="0.05") == TOO_FAR
    assert _stage_5(market_setup, UNKNOWN_BARS, prior=STAGE_2_UNKNOWN) == (
        StageStatus.UNKNOWN,
        ReasonCode.PRIOR_STAGE_UNKNOWN,
    )
    assert _stage_5(market_setup, UNKNOWN_BARS, split=blind) == UNKNOWN_BARS
    assert _stage_5(market_setup, VOLATILITY_FAILS, distance="0.05") == VOLATILITY_FAILS
    assert _stage_5(market_setup, PASSED) == PASSED


@pytest.mark.parametrize(
    "market",
    [
        pytest.param((StageStatus.FAIL, None), id="fail-without-reason"),
        pytest.param((StageStatus.UNKNOWN, None), id="unknown-without-reason"),
        pytest.param(
            (StageStatus.PASS, ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA), id="pass-with-reason"
        ),
    ],
)
def test_a_market_pair_whose_status_and_reason_disagree_is_refused(
    market_setup: SetupDefinition, market: tuple[StageStatus, ReasonCode | None]
) -> None:
    """Owner decision 4 of issue #35 (2026-10-09), as #26 decision 3 for the split check: a FAIL or
    UNKNOWN market pair without a reason would leave stage 5 PASS on a failed or undetermined
    market, and a PASS pair with a reason contradicts itself; `market_verdict` never returns
    either, and the public rule refuses each."""
    with pytest.raises(ContractError, match="market verdict"):
        _stage_5(market_setup, market)


@pytest.mark.parametrize(
    ("gated", "market"),
    [
        pytest.param(True, None, id="a-market-section-without-a-pair"),
        pytest.param(False, PASSED, id="a-pair-without-a-market-section"),
    ],
)
def test_a_market_pair_that_disagrees_with_the_definition_is_refused(
    setup: SetupDefinition,
    market_setup: SetupDefinition,
    gated: bool,
    market: tuple[StageStatus, ReasonCode | None] | None,
) -> None:
    """The owner's choice in the review of 2026-10-09, the class of decision 4 and of #26
    decision 3 (inputs `evaluate_daily` never produces): the market pair goes with the
    definition's market section. Left out (None) under a definition with the section, stage 5
    would pass on #26's passing base with the market never checked; passed under a definition
    without it, the rule would apply a gate the definition does not have. Both are refused."""
    with pytest.raises(ContractError, match="market section"):
        setup_verdict(
            PRIOR_PASS,
            Decimal("0.01"),
            feature_missing=False,
            split=SPLIT_RESOLVED,
            next_session_known=True,
            setup=market_setup if gated else setup,
            market=market,
        )


# The fixture cases of issue #35 run evaluate_daily on the demo fixture at AS_OF under a test
# definition made of base_reclaim_v1's rules plus a market section (50, "17"), with in-memory
# split-adjusted bars of an index IDX and a volatility index VOL on the run's feed `fixture`, each
# ready one minute after its session's close unless a case says otherwise (the fixture's own bars
# are ready at 20:01Z). The index closes at 100.00 on the 249 sessions ending 2026-08-26 and at
# 101.00 on 2026-08-27, the cutoff session `d` (session index 259 of fixtures/demo/sessions.csv;
# the 250 sessions of the EMA50 window are 10 to 259): EMA50 5102/51 = 100.03921569 (the block
# comment above). Neither IDX nor VOL is an instrument of the fixture, so no stage evaluates them.
D_INDEX = 259
SETUP_VALUE_NAMES = [
    "pivot",
    "invalidation_boundary",
    "atr_20",
    "epsilon",
    "close",
    "pivot_distance",
    "split_resolved",
    "splits_checked",
    "splits_before_window",
]  # test_syn_a1_records_its_values_in_insertion_order's stage-5 list


def _market_definition(*, gates: bool) -> SetupDefinition:
    """The shipped document plus design 07's market section (50, "17") and, when asked, the
    `gates` key `leader_and_market` (#36)."""
    return _shipped_with(GATED if gates else {"market": MARKET})


@pytest.fixture(scope="module")
def market_setup() -> SetupDefinition:
    return _market_definition(gates=False)


def _market_bar(
    instrument_id: str, session: SessionWindow, close: str, *, ready_at: datetime | None = None
) -> BarRevision:
    """A closed, `ok` split-adjusted daily bar on the fixture feed with open = high = low = close
    and volume 0, which the bar contract accepts (it refuses only a negative volume); received and
    ready one minute after the session's close unless `ready_at` is given."""
    ready = session.close_at + timedelta(minutes=1) if ready_at is None else ready_at
    key = make_bar_key(
        instrument_id=instrument_id,
        feed="fixture",
        timeframe=Timeframe.DAY,
        interval_start=session.open_at,
        price_basis=PriceBasis.SPLIT_ADJUSTED,
    )
    return make_bar_revision(
        key,
        interval_end=session.close_at,
        open_text=MarketDecimalText(close),
        high_text=MarketDecimalText(close),
        low_text=MarketDecimalText(close),
        close_text=MarketDecimalText(close),
        volume_text=MarketDecimalText("0"),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=ready,
        ready_at=ready,
        raw_object_hash="0" * 64,
    )


def _index_bars(
    sessions: Sequence[SessionWindow], last: str | None = "101.00", *, skip: int | None = None
) -> list[BarRevision]:
    """IDX at 100.00 on the 249 sessions 10 to 258, then `last` on `d` (none when None); `skip`
    leaves that session index out."""
    bars = [
        _market_bar("IDX", sessions[index], "100.00")
        for index in range(D_INDEX - 249, D_INDEX)
        if index != skip
    ]
    if last is not None:
        bars.append(_market_bar("IDX", sessions[D_INDEX], last))
    return bars


def _with_market(
    inputs: DailyInputs, bars: Iterable[BarRevision], *, ids: bool = True
) -> DailyInputs:
    """The fixture inputs with the market bars added and, unless `ids` is False, IDX and VOL named
    as the index and volatility instruments."""
    added = replace(inputs, bars=inputs.bars + tuple(bars))
    return (
        replace(added, index_instrument_id="IDX", volatility_instrument_id="VOL") if ids else added
    )


def _market_values(evaluation: FunnelEvaluation) -> dict[str, str]:
    return {
        v.feature_name: canonical_numeric_text(v.value)
        for v in evaluation.values
        if v.feature_name in ("market_index_close", "market_index_ema_50", "volatility_close")
    }


def test_the_fixture_passes_the_market_and_every_stage_5_evaluation_records_it(
    inputs: DailyInputs, market_setup: SetupDefinition
) -> None:
    """X1 of issue #35 (G1 through the engine): VOL closes at 16.99 on `d`, ready 20:01Z. The market
    passes, so the watchlist is the fixture's (SYN-A1 rank 1 and SYN-A2 rank 2 with pivots
    100.00000000 and 109.70000000, as test_setup_stage_and_frozen_setups pins) and stage 5 counts
    (2, 7, 0) as there. Every stage-5 evaluation, the seven prior_stage_failed ones too, records
    the index close 101.00000000, its EMA50 100.03921569 and the volatility close 16.99000000, and
    reports the maximum 17.00000000; values and threshold come first, the market being checked
    first (owner decision 1), before the stage's own values in their pinned order."""
    vol = _market_bar("VOL", inputs.sessions[D_INDEX], "16.99")
    snapshot = evaluate_daily(
        _with_market(inputs, [*_index_bars(inputs.sessions), vol]),
        market_setup,
        as_of=AS_OF,
        run=RUN,
    )
    assert [(r.rank, r.instrument_id) for r in snapshot.watchlist] == [(1, "SYN-A1"), (2, "SYN-A2")]
    assert [r.setup_instance.pivot for r in snapshot.watchlist] == [
        Decimal("100.00000000"),
        Decimal("109.70000000"),
    ]
    assert _counts(snapshot, Stage.SETUP) == (2, 7, 0)
    setup_stage = [e for e in snapshot.evaluations if e.stage is Stage.SETUP]
    assert len(setup_stage) == 9
    for evaluation in setup_stage:
        assert _market_values(evaluation) == {
            "market_index_close": "101.00000000",
            "market_index_ema_50": "100.03921569",
            "volatility_close": "16.99000000",
        }, evaluation.instrument_id
        assert [
            (t.name, canonical_numeric_text(t.value), t.unit) for t in evaluation.thresholds
        ] == [
            ("max_volatility_close", "17.00000000", "price"),
            ("max_pivot_distance", "0.03000000", "ratio"),
            ("epsilon_atr_multiple", "0.10000000", "ratio"),
        ], evaluation.instrument_id
    a1 = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert [v.feature_name for v in a1.values] == [
        "market_index_close",
        "market_index_ema_50",
        "volatility_close",
        *SETUP_VALUE_NAMES,
    ]
    assert {v.unit for v in a1.values[:3]} == {"price"}
    assert a1.missing == ()


def test_only_the_volatility_bar_of_d_ready_at_the_cutoff_counts(
    inputs: DailyInputs, market_setup: SetupDefinition
) -> None:
    """X2: VOL closes at 15.00 on 2026-08-26, ready 2026-08-26T20:16Z, and at 16.99 on `d`, ready
    2026-08-27T20:16Z. At 20:05Z `d`'s bar is not ready, and the ready 15.00 of `d - 1` never stands
    in for it (design 07 "Which bar"): SYN-A1 and SYN-A2 are stage 5 UNKNOWN bars_missing naming
    only `volatility_close`, the index values recorded; stage 5 counts (0, 7, 2) and the watchlist
    is empty. At 2026-08-27T20:20Z the 16.99 is ready and both pass; no fixture bar becomes ready
    between the two cutoffs (the SYN-B1 correction is not among these inputs)."""
    ready_late = timedelta(minutes=16)
    market = _with_market(
        inputs,
        [
            *_index_bars(inputs.sessions),
            _market_bar(
                "VOL",
                inputs.sessions[D_INDEX - 1],
                "15.00",
                ready_at=inputs.sessions[D_INDEX - 1].close_at + ready_late,
            ),
            _market_bar(
                "VOL",
                inputs.sessions[D_INDEX],
                "16.99",
                ready_at=inputs.sessions[D_INDEX].close_at + ready_late,
            ),
        ],
    )
    early = evaluate_daily(market, market_setup, as_of=AS_OF, run=RUN)
    for instrument_id in ("SYN-A1", "SYN-A2"):
        evaluation = _evaluation(early, Stage.SETUP, instrument_id)
        assert (evaluation.status, evaluation.reason_code) == (
            StageStatus.UNKNOWN,
            ReasonCode.BARS_MISSING,
        ), instrument_id
        assert evaluation.missing == ("volatility_close",), instrument_id
        assert _market_values(evaluation) == {
            "market_index_close": "101.00000000",
            "market_index_ema_50": "100.03921569",
        }, instrument_id
    assert _counts(early, Stage.SETUP) == (0, 7, 2)
    assert early.watchlist == ()
    later = evaluate_daily(
        market, market_setup, as_of=datetime(2026, 8, 27, 20, 20, tzinfo=UTC), run=RUN
    )
    assert [r.instrument_id for r in later.watchlist] == ["SYN-A1", "SYN-A2"]
    for instrument_id in ("SYN-A1", "SYN-A2"):
        evaluation = _evaluation(later, Stage.SETUP, instrument_id)
        assert evaluation.status is StageStatus.PASS, instrument_id
        assert _market_values(evaluation)["volatility_close"] == "16.99000000", instrument_id


def test_a_failing_market_fails_the_two_qualified_stocks_and_empties_the_watchlist(
    inputs: DailyInputs, market_setup: SetupDefinition
) -> None:
    """X3: VOL closes at 17.00 on `d`, not below 17: SYN-A1 and SYN-A2, which pass stages 1-4, are
    stage 5 FAIL on the volatility code with nothing missing; the seven others keep
    prior_stage_failed, the first check (P); stage 5 counts (0, 9, 0) and the watchlist is empty."""
    vol = _market_bar("VOL", inputs.sessions[D_INDEX], "17.00")
    snapshot = evaluate_daily(
        _with_market(inputs, [*_index_bars(inputs.sessions), vol]),
        market_setup,
        as_of=AS_OF,
        run=RUN,
    )
    reasons = {
        e.instrument_id: (e.status, e.reason_code, e.missing)
        for e in snapshot.evaluations
        if e.stage is Stage.SETUP
    }
    for instrument_id in ("SYN-A1", "SYN-A2"):
        assert reasons.pop(instrument_id) == (
            StageStatus.FAIL,
            ReasonCode.MARKET_VOLATILITY_NOT_BELOW_MAX,
            (),
        ), instrument_id
    assert len(reasons) == 7
    assert {(status, reason) for status, reason, _ in reasons.values()} == {
        (StageStatus.FAIL, ReasonCode.PRIOR_STAGE_FAILED)
    }
    assert _counts(snapshot, Stage.SETUP) == (0, 9, 0)
    assert snapshot.watchlist == ()


def test_a_market_section_without_market_ids_leaves_stage_5_unknown(
    inputs: DailyInputs, market_setup: SetupDefinition
) -> None:
    """X4 (owner decision 3: no id supplied is UNKNOWN, as `corporate_actions=None` is, never a
    `ContractError`): the market section with neither id in DailyInputs, X1's bars present but
    unnamed. SYN-A1 and SYN-A2 are stage 5 UNKNOWN bars_missing naming the three market values (a
    set, issue #22's rule for a multi-name `missing`), and the watchlist is empty."""
    vol = _market_bar("VOL", inputs.sessions[D_INDEX], "16.99")
    snapshot = evaluate_daily(
        _with_market(inputs, [*_index_bars(inputs.sessions), vol], ids=False),
        market_setup,
        as_of=AS_OF,
        run=RUN,
    )
    for instrument_id in ("SYN-A1", "SYN-A2"):
        evaluation = _evaluation(snapshot, Stage.SETUP, instrument_id)
        assert (evaluation.status, evaluation.reason_code) == (
            StageStatus.UNKNOWN,
            ReasonCode.BARS_MISSING,
        ), instrument_id
        assert set(evaluation.missing) == {
            "market_index_close",
            "market_index_ema_50",
            "volatility_close",
        }, instrument_id
        assert _market_values(evaluation) == {}, instrument_id
    assert snapshot.watchlist == ()


def test_the_index_ema_window_and_its_name_follow_the_market_section(
    inputs: DailyInputs, market_setup: SetupDefinition
) -> None:
    """The section's `index_ema_window` sets both the EMA's window of 5n closes and the recorded
    name (the review of 2026-10-09: every other case reads 50). X1's bars under a window of 3: the
    last 15 index closes are 14 of 100.00 and 101.00 on `d`; the SMA of the first 3 seeds the EMA at
    100, each flat step (2 x 100 + 2 x 100) / 4 keeps it, and the last gives (2 x 101 + 2 x 100) /
    4 = 100.5. SYN-A1 records it as market_index_ema_3, 100.50000000; 101.00 is above it and VOL's
    16.99 below 17, so SYN-A1 passes."""
    window_3 = replace(
        market_setup, market=MarketRule(index_ema_window=3, max_volatility_close=Decimal("17"))
    )
    vol = _market_bar("VOL", inputs.sessions[D_INDEX], "16.99")
    snapshot = evaluate_daily(
        _with_market(inputs, [*_index_bars(inputs.sessions), vol]), window_3, as_of=AS_OF, run=RUN
    )
    a1 = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert [(v.feature_name, canonical_numeric_text(v.value)) for v in a1.values[:3]] == [
        ("market_index_close", "101.00000000"),
        ("market_index_ema_3", "100.50000000"),
        ("volatility_close", "16.99000000"),
    ]
    assert (a1.status, a1.missing) == (StageStatus.PASS, ())


@pytest.mark.parametrize(
    ("last", "skip", "vol", "status", "reason", "missing", "recorded"),
    [
        pytest.param(
            "100.00",
            None,
            None,
            StageStatus.FAIL,
            ReasonCode.MARKET_INDEX_NOT_ABOVE_EMA,
            {"volatility_close"},
            {"market_index_close": "100.00000000", "market_index_ema_50": "100.00000000"},
            id="g4-index-fails-without-a-volatility-bar",
        ),
        pytest.param(
            None,
            None,
            "16.99",
            StageStatus.UNKNOWN,
            ReasonCode.BARS_MISSING,
            {"market_index_close", "market_index_ema_50"},
            {"volatility_close": "16.99000000"},
            id="g4-no-index-bar-at-d",
        ),
        pytest.param(
            "101.00",
            100,
            "16.99",
            StageStatus.UNKNOWN,
            ReasonCode.BARS_MISSING,
            {"market_index_ema_50"},
            {"market_index_close": "101.00000000", "volatility_close": "16.99000000"},
            id="g5-a-gap-in-the-index-window",
        ),
        pytest.param(
            "101.00",
            D_INDEX - 249,
            "16.99",
            StageStatus.UNKNOWN,
            ReasonCode.BARS_MISSING,
            {"market_index_ema_50"},
            {"market_index_close": "101.00000000", "volatility_close": "16.99000000"},
            id="a-short-index-history",
        ),
    ],
)
def test_the_market_names_what_it_could_not_determine(
    inputs: DailyInputs,
    market_setup: SetupDefinition,
    last: str | None,
    skip: int | None,
    vol: str | None,
    status: StageStatus,
    reason: ReasonCode,
    missing: set[str],
    recorded: dict[str, str],
) -> None:
    """G4 and G5 through the engine, on SYN-A1, which passes stages 1-4: 250 index closes of 100.00
    and no VOL bar is FAIL on the index code, the known failure winning, with `volatility_close`
    named missing; no index bar on `d` (its close unknown, so is its EMA50, whose window ends at
    `d`) beside 16.99 is UNKNOWN bars_missing naming the index close and EMA; session index 100
    missing inside the window 10 to 259, with 101.00 on `d`, is UNKNOWN naming only the EMA, the
    close recorded. A short history (the issue's In scope) reads the same: without session 10, IDX
    has 249 closes, fewer than the 250 of the EMA50 window (the review of 2026-10-09)."""
    bars = _index_bars(inputs.sessions, last, skip=skip)
    if vol is not None:
        bars.append(_market_bar("VOL", inputs.sessions[D_INDEX], vol))
    snapshot = evaluate_daily(_with_market(inputs, bars), market_setup, as_of=AS_OF, run=RUN)
    a1 = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert (a1.status, a1.reason_code) == (status, reason)
    assert set(a1.missing) == missing
    assert _market_values(a1) == recorded


def test_a_definition_without_the_market_section_ignores_the_market_inputs(
    inputs: DailyInputs, setup: SetupDefinition, snapshot: CandidateSnapshot
) -> None:
    """The invariant of issue #35: under base_reclaim_v1, which has no market section, X3's failing
    market supplied with both ids changes nothing. The canonical document, and so its hash, equals
    the fixture's at the documented cutoff: no market value, threshold or code appears, and the
    stage counts keep their keys."""
    vol = _market_bar("VOL", inputs.sessions[D_INDEX], "17.00")
    with_ids = evaluate_daily(
        _with_market(inputs, [*_index_bars(inputs.sessions), vol]), setup, as_of=AS_OF, run=RUN
    )
    assert candidate_snapshot_document(with_ids) == candidate_snapshot_document(snapshot)


def test_an_evening_with_no_universe_member_still_carries_the_run_s_market_gate(
    inputs: DailyInputs, switch_setup: SetupDefinition
) -> None:
    """Issue #57 (owner, open point 1 (c)): X1's index bars and VOL at 17.00 on `d` under the gated
    definition with a raw close floor of 1000, above every fixture close, so every universe row
    fails and no stage-5 row records the market. The snapshot still carries the gate the run
    decided once on `d`: the index leg holds (101.00 above the EMA50 5102/51, 100.03921569), the
    volatility leg fails (17.00 is not below 17), the pair is FAIL on the volatility code, and the
    three values, each quantized once and stamped with its index's id, sit beside the 17.00000000
    maximum, none missing. With neither market id the same evening carries no value, all three
    names missing in stage 5's order, both legs UNKNOWN and the pair UNKNOWN bars_missing. The
    canonical document holds none of it."""
    floor = replace(
        switch_setup, universe=replace(switch_setup.universe, min_raw_close=Decimal("1000"))
    )
    bars = [*_index_bars(inputs.sessions), _market_bar("VOL", inputs.sessions[D_INDEX], "17.00")]
    snapshot = evaluate_daily(_with_market(inputs, bars), floor, as_of=AS_OF, run=RUN)
    assert {(e.stage, e.status) for e in snapshot.evaluations} == {
        (Stage.UNIVERSE, StageStatus.FAIL)
    }
    gate = snapshot.market
    assert gate is not None
    assert (gate.legs.index, gate.legs.volatility) == (StageStatus.PASS, StageStatus.FAIL)
    assert (gate.status, gate.reason_code) == VOLATILITY_FAILS
    assert [
        (v.feature_name, canonical_numeric_text(v.value), v.unit, v.instrument_id)
        for v in gate.values
    ] == [
        ("market_index_close", "101.00000000", "price", "IDX"),
        ("market_index_ema_50", "100.03921569", "price", "IDX"),
        ("volatility_close", "17.00000000", "price", "VOL"),
    ]
    assert {(v.calculation_run_id, v.as_of) for v in gate.values} == {
        (RUN.calculation_run_id, AS_OF)
    }
    assert [(t.name, canonical_numeric_text(t.value), t.unit) for t in gate.thresholds] == [
        ("max_volatility_close", "17.00000000", "price")
    ]
    assert gate.missing == ()
    assert candidate_snapshot_document(snapshot) == candidate_snapshot_document(
        replace(snapshot, market=None)
    )
    unnamed = evaluate_daily(_with_market(inputs, bars, ids=False), floor, as_of=AS_OF, run=RUN)
    gate = unnamed.market
    assert gate is not None
    assert (gate.legs.index, gate.legs.volatility) == (StageStatus.UNKNOWN, StageStatus.UNKNOWN)
    assert (gate.status, gate.reason_code) == UNKNOWN_BARS
    assert gate.values == ()
    assert gate.missing == ("market_index_close", "market_index_ema_50", "volatility_close")


# --- the leader_and_market gates of stage 5 (issue #36) ------------------------------------------
# Owner decisions of 2026-10-12 (the issue's proposals): one optional definition key `gates`, whose
# one value "leader_and_market" makes stage 5 read only stage 2 among the four prior statuses
# `setup_verdict` receives, beside the market, split, next-session and feature checks; the pivot
# distance is still recorded with `max_pivot_distance` reported and is never compared (design 07
# "Stage 5, ranking and stage 6" and "Context (zero weight)"). The switch definition is
# base_reclaim_v1's rules plus #35's market section (50, "17") plus the key; each v1 side runs under
# `market_setup`, the same rules without the key. Expected values are hand applications of design
# 07's stage-5 rule and ADR "Status precedence" (a known failure wins; within each kind, the first
# check in the stage's order) to the values the funnel tests above pin.


def _switch_definition() -> SetupDefinition:
    """`market_setup`'s rules plus `gates` "leader_and_market" (a plain function, so that
    `test_results_persistence.py` can import it)."""
    return _market_definition(gates=True)


@pytest.fixture(scope="module")
def switch_setup() -> SetupDefinition:
    return _switch_definition()


PRIOR_FAILED = (StageStatus.FAIL, ReasonCode.PRIOR_STAGE_FAILED)
PRIOR_UNKNOWN = (StageStatus.UNKNOWN, ReasonCode.PRIOR_STAGE_UNKNOWN)
F, P, U = StageStatus.FAIL, StageStatus.PASS, StageStatus.UNKNOWN


@pytest.mark.parametrize(
    ("prior", "distance", "market", "switched", "v1"),
    [
        pytest.param((F, P, F, U), "0.25", PASSED, PASSED, PRIOR_FAILED, id="only-stage-2-read"),
        pytest.param((U, P, U, U), "0.01", PASSED, PASSED, PRIOR_UNKNOWN, id="unknown-context"),
        pytest.param((P, F, P, P), "0.01", PASSED, PRIOR_FAILED, PRIOR_FAILED, id="stage-2-fails"),
        pytest.param(
            (F, U, F, F), "0.01", PASSED, PRIOR_UNKNOWN, PRIOR_FAILED, id="stage-2-unknown"
        ),
        pytest.param(
            (F, P, F, F), "0.01", INDEX_FAILS, INDEX_FAILS, PRIOR_FAILED, id="market-fails"
        ),
        pytest.param(PRIOR_PASS, "0.25", PASSED, PASSED, TOO_FAR, id="s2-distance-is-context"),
    ],
)
def test_under_the_gates_key_stage_5_reads_stage_2_and_the_market_alone(
    market_setup: SetupDefinition,
    switch_setup: SetupDefinition,
    prior: tuple[StageStatus, ...],
    distance: str,
    market: tuple[StageStatus, ReasonCode | None],
    switched: tuple[StageStatus, ReasonCode | None],
    v1: tuple[StageStatus, ReasonCode | None],
) -> None:
    """S1 and S2 of issue #36 on values (#26's passing base otherwise: distance 0.01, split PASS,
    next session known, nothing missing). Under the key stages 1, 3 and 4 are read by no check:
    (FAIL, PASS, FAIL, UNKNOWN) with distance 0.25 and (UNKNOWN, PASS, UNKNOWN, UNKNOWN) pass,
    where v1 reports the failed, then the unknown prior stage; stage 2 FAIL fails both; stage 2
    UNKNOWN beside failed context stages is UNKNOWN prior_stage_unknown, where v1's known failure
    wins; a market failing on the index fails on its code, where v1 reports the prior stages
    first. S2: a close of 75.00 under a pivot of 100.00 is the distance (100 - 75) / 100 = 0.25
    (0.25000000 at eight decimals, the probe), above `max_pivot_distance` 0.03: PASS under the key,
    close_too_far_below_pivot under v1."""
    assert _stage_5(switch_setup, market, prior=prior, distance=distance) == switched
    assert _stage_5(market_setup, market, prior=prior, distance=distance) == v1


@pytest.mark.parametrize("count", [1, 3, 5])
def test_a_prior_that_is_not_the_four_statuses_of_stages_1_to_4_is_refused(
    setup: SetupDefinition, switch_setup: SetupDefinition, count: int
) -> None:
    """Owner decision 1 of issue #36, the class of #26 decision 3 and #35 decision 4 (inputs
    `evaluate_daily` never produces): under the key the rule reads stage 2 by its place among the
    four prior statuses, so a shorter or longer sequence would leave stage 2 unread or misread; it
    is refused under either definition."""
    prior = (StageStatus.PASS,) * count
    with pytest.raises(ContractError, match="four statuses of stages 1-4"):
        _verdict(setup, prior=prior)
    with pytest.raises(ContractError, match="four statuses of stages 1-4"):
        _stage_5(switch_setup, PASSED, prior=prior)


def _passing_market(inputs: DailyInputs) -> DailyInputs:
    """The fixture inputs with #35's X1 market bars: IDX at 101.00 above its EMA50 100.03921569 and
    VOL at 16.99 on `d`, ready at the cutoff: the market passes."""
    vol = _market_bar("VOL", inputs.sessions[D_INDEX], "16.99")
    return _with_market(inputs, [*_index_bars(inputs.sessions), vol])


def _missing_benchmark(inputs: DailyInputs) -> DailyInputs:
    """X1's inputs: the benchmark id NOPE, which names no instrument, and the passing market."""
    return _passing_market(replace(inputs, benchmark_instrument_id="NOPE"))


def _thresholds_of(evaluation: FunnelEvaluation) -> list[tuple[str, str, str]]:
    return [(t.name, canonical_numeric_text(t.value), t.unit) for t in evaluation.thresholds]


def test_a_failed_stage_4_is_context_under_the_gates_key(
    inputs: DailyInputs, switch_setup: SetupDefinition
) -> None:
    """X2 of issue #36: the accumulation minimum raised to 0.60, as in
    test_a_failed_stage_4_alone_fails_stage_5_and_leaves_the_watchlist. SYN-A1 is still stage 4
    FAIL accumulation_below_min at 0.57007503, evaluated and recorded as in design 03, but stage 5
    no longer reads it: SYN-A1 passes with nothing missing and the watchlist is [SYN-A1, SYN-A2],
    where v1's is [SYN-A2]."""
    strict = replace(
        switch_setup, accumulation=replace(switch_setup.accumulation, min_ratio=Decimal("0.60"))
    )
    snapshot = evaluate_daily(_passing_market(inputs), strict, as_of=AS_OF, run=RUN)
    stage_four = _evaluation(snapshot, Stage.ACCUMULATION, "SYN-A1")
    assert _value(stage_four, "accumulation_ratio_20") == "0.57007503"
    assert (stage_four.status, stage_four.reason_code) == (
        StageStatus.FAIL,
        ReasonCode.ACCUMULATION_BELOW_MIN,
    )
    a1 = _evaluation(snapshot, Stage.SETUP, "SYN-A1")
    assert (a1.status, a1.reason_code, a1.missing) == (StageStatus.PASS, None, ())
    assert [row.instrument_id for row in snapshot.watchlist] == ["SYN-A1", "SYN-A2"]


def test_the_pivot_distance_is_recorded_and_never_gates_under_the_gates_key(
    inputs: DailyInputs, market_setup: SetupDefinition, switch_setup: SetupDefinition
) -> None:
    """X3 of issue #36: `max_pivot_distance` lowered to 0.001, below SYN-A1's 0.00400000 and
    SYN-A2's 0.00455789. Under the key both pass stage 5 with their distances recorded and the
    threshold 0.00100000 reported (as context, never compared); under v1 both fail
    close_too_far_below_pivot and the watchlist is empty."""
    market = _passing_market(inputs)

    def tight(definition: SetupDefinition) -> SetupDefinition:
        return replace(
            definition, setup=replace(definition.setup, max_pivot_distance=Decimal("0.001"))
        )

    switched = evaluate_daily(market, tight(switch_setup), as_of=AS_OF, run=RUN)
    v1 = evaluate_daily(market, tight(market_setup), as_of=AS_OF, run=RUN)
    for instrument_id, distance in (("SYN-A1", "0.00400000"), ("SYN-A2", "0.00455789")):
        evaluation = _evaluation(switched, Stage.SETUP, instrument_id)
        assert (evaluation.status, evaluation.missing) == (StageStatus.PASS, ()), instrument_id
        assert _value(evaluation, "pivot_distance") == distance, instrument_id
        assert ("max_pivot_distance", "0.00100000", "ratio") in _thresholds_of(evaluation)
        failed = _evaluation(v1, Stage.SETUP, instrument_id)
        assert (failed.status, failed.reason_code) == TOO_FAR, instrument_id
    assert [row.instrument_id for row in switched.watchlist] == ["SYN-A1", "SYN-A2"]
    assert v1.watchlist == ()


def test_stage_2_still_gates_under_the_gates_key(
    inputs: DailyInputs, switch_setup: SetupDefinition
) -> None:
    """X4 of issue #36: SYN-A4, stage 2 FAIL leader_below_cut (position 3 of a count of 2, as
    test_leader_statuses_and_trend pins), stays stage 5 FAIL prior_stage_failed under the key."""
    snapshot = evaluate_daily(_passing_market(inputs), switch_setup, as_of=AS_OF, run=RUN)
    leader = _evaluation(snapshot, Stage.LEADER, "SYN-A4")
    assert (leader.status, leader.reason_code) == (StageStatus.FAIL, ReasonCode.LEADER_BELOW_CUT)
    stage_five = _evaluation(snapshot, Stage.SETUP, "SYN-A4")
    assert (stage_five.status, stage_five.reason_code) == PRIOR_FAILED


# S2 through the engine (owner decision 4 of 2026-10-12): one stock L-1 in sector S with the flat
# proxy PX and benchmark BM of the #34 cases, and IDX and VOL as in #35, all on EMA_SESSIONS through
# `_ema_bars` (open = high = low = close, volume 1,000,000), with the cutoff after session 298, so
# session 299 is the next session (its bars are ready after the cutoff and never read). L-1 closes
# at 60.00 except 100.00 at session 289 and 75.00 at the cutoff session. By hand (the probes in the
# worklog): SMA50 = (48 x 60 + 100 + 75) / 50 = 61.1 and SMA200 = (198 x 60 + 175) / 200 = 60.275,
# so 75 > 61.1 > 60.275; R60 = 75 / 60 - 1 = 0.25 against the flat proxy's 0, the one member of a
# count of ceil(0.20 x 1) = 1: stage 2 PASS. The 20-session base reads pivot 100.00 and boundary
# 60.00; ATR20 = (40 + 40 + 15) / 20 = 4.75, epsilon 0.475; the distance is (100 - 75) / 100 =
# 0.25. As context: stage 1 FAIL sector_not_selected (RS20 = 0 - 0, not above 0) and stage 3 FAIL
# base_too_wide (width (100 - 60) / 75 = 0.53333333 > 0.12). IDX closes 100.00 then 101.00 on `d`
# (EMA50 100.03921569) and VOL 16.99: the market passes. Through the engine v1 reports
# prior_stage_failed for this stock (its stage 3 bounds any distance: width >= distance), which is
# why S2's v1 side is on values above.
GATES_AS_OF = EMA_SESSIONS[298].close_at + timedelta(hours=1)
GATES_RUN = RunIdentity(
    calculation_run_id="run-test-0036",
    dataset_manifest_hash="0" * 64,
    created_at=GATES_AS_OF + timedelta(minutes=1),
)


def _one_sector_inputs(stocks: Sequence[str], bars: Iterable[BarRevision]) -> DailyInputs:
    """The stocks as common stock in sector S with proxy PX, the benchmark BM and the market
    instruments IDX and VOL, on EMA_SESSIONS and the hand feed, with no corporate action."""
    early = datetime(2025, 1, 1, tzinfo=UTC)
    return DailyInputs(
        instruments=tuple(
            make_instrument(
                instrument_id=name,
                instrument_type="common_stock" if name in stocks else "etf",
                currency="USD",
                issuer_name=None,
            )
            for name in (*stocks, "PX", "BM")
        ),
        sector_memberships=tuple(
            make_sector_membership(
                instrument_id=name,
                sector="S",
                valid_from=early,
                valid_to=None,
                known_at=early,
                source="hand",
                mapping_version="v",
            )
            for name in stocks
        ),
        sector_proxies={"S": "PX"},
        benchmark_instrument_id="BM",
        sessions=EMA_SESSIONS,
        bars=tuple(bars),
        corporate_actions=(),
        feed="hand",
        index_instrument_id="IDX",
        volatility_instrument_id="VOL",
    )


def _gates_inputs() -> DailyInputs:
    return _one_sector_inputs(
        ["L-1"],
        _ema_bars("L-1", ["60.00"] * 289 + ["100.00"] + ["60.00"] * 8 + ["75.00"] * 2)
        + _ema_bars("PX", ["100.00"] * 300)
        + _ema_bars("BM", ["100.00"] * 300)
        + _ema_bars("IDX", ["100.00"] * 298 + ["101.00"] * 2)
        + _ema_bars("VOL", ["16.99"] * 2),
    )


def test_a_close_a_quarter_below_the_pivot_reaches_the_watchlist_under_the_gates_key(
    market_setup: SetupDefinition, switch_setup: SetupDefinition
) -> None:
    """S2 of issue #36 through the engine (the block comment above): L-1's stage 5 records the
    distance 0.25000000 with `max_pivot_distance` 0.03000000 reported and passes with nothing
    missing; stages 1 and 3 are evaluated and recorded as context (FAIL sector_not_selected, FAIL
    base_too_wide at 0.53333333); L-1 is the one watchlist row, its setup frozen at pivot
    100.00000000, boundary 60.00000000 and epsilon 0.47500000. Under v1 its stage 5 is FAIL
    prior_stage_failed."""
    snapshot = evaluate_daily(_gates_inputs(), switch_setup, as_of=GATES_AS_OF, run=GATES_RUN)
    stage_five = _evaluation(snapshot, Stage.SETUP, "L-1")
    assert (stage_five.status, stage_five.reason_code, stage_five.missing) == (
        StageStatus.PASS,
        None,
        (),
    )
    assert (_value(stage_five, "pivot"), _value(stage_five, "close")) == (
        "100.00000000",
        "75.00000000",
    )
    assert _value(stage_five, "pivot_distance") == "0.25000000"
    assert ("max_pivot_distance", "0.03000000", "ratio") in _thresholds_of(stage_five)
    sector = _evaluation(snapshot, Stage.SECTOR, "L-1")
    assert (sector.status, sector.reason_code) == (
        StageStatus.FAIL,
        ReasonCode.SECTOR_NOT_SELECTED,
    )
    base = _evaluation(snapshot, Stage.CONSOLIDATION, "L-1")
    assert (base.status, base.reason_code) == (StageStatus.FAIL, ReasonCode.BASE_TOO_WIDE)
    assert _value(base, "base_width_20") == "0.53333333"
    assert _evaluation(snapshot, Stage.LEADER, "L-1").status is StageStatus.PASS
    [row] = snapshot.watchlist
    assert (row.rank, row.instrument_id) == (1, "L-1")
    instance = row.setup_instance
    assert (instance.pivot, instance.invalidation_boundary, instance.epsilon) == (
        Decimal("100.00000000"),
        Decimal("60.00000000"),
        Decimal("0.47500000"),
    )
    v1 = evaluate_daily(_gates_inputs(), market_setup, as_of=GATES_AS_OF, run=GATES_RUN)
    v1_stage_five = _evaluation(v1, Stage.SETUP, "L-1")
    assert (v1_stage_five.status, v1_stage_five.reason_code) == PRIOR_FAILED


def test_under_the_gates_key_the_watchlist_is_ranked_by_relative_return_then_id() -> None:
    """R of issue #36 (design 07 "Stage 5, ranking and stage 6": `R60(stock) - R60(sector proxy)`
    descending, then `instrument_id`; context never ranks). K1 (sector RS 0.09, relative 0.05,
    width 0.04), K2 (0.01, 0.10, 0.11) and K3 (unknown, 0.10, 0.02), equal median dollar volume:
    K2 and K3 tie on 0.10 and K2 leads by id, then K1; the unknown sector RS of K3 is read by no
    key. With `max_rows` 2 the rows are K2 and K3 and K1 is beyond the limit. v1's four keys on
    the same records with K3's RS at 0.01 give K1 (the highest RS), then K3 before K2 (equal RS and
    relative return, the tighter base first), and refuse an unknown key, as before #36."""
    k1 = _record("K1", "0.09", "0.05", "0.04", "50000000")
    k2 = _record("K2", "0.01", "0.10", "0.11", "50000000")
    k3 = _record("K3", None, "0.10", "0.02", "50000000")
    gates = Gates.LEADER_AND_MARKET
    assert rank_candidates([k1, k2, k3], max_rows=20, gates=gates) == ((k2, k3, k1), ())
    assert rank_candidates([k1, k2, k3], max_rows=2, gates=gates) == ((k2, k3), (k1,))
    k3_known = replace(k3, sector_relative_strength=Decimal("0.01"))
    assert rank_candidates([k1, k2, k3_known], max_rows=20) == ((k1, k3_known, k2), ())
    with pytest.raises(ContractError, match="a ranked value cannot be unknown"):
        rank_candidates([k1, k2, k3], max_rows=20)


def test_a_missing_benchmark_leaves_rows_ranked_by_relative_return_with_a_null_sector_strength(
    inputs: DailyInputs, switch_setup: SetupDefinition
) -> None:
    """X1 of issue #36: the benchmark id NOPE, as in
    test_a_missing_benchmark_makes_stage_1_and_5_unknown_for_every_member under v1. Every sector
    is UNKNOWN benchmark_missing and so is SYN-A1's stage 1, but under the key stage 5 no longer
    reads stage 1: SYN-A1 and SYN-A2 pass with nothing missing (no `prior_stages` named: the one
    prior stage read, stage 2, passed). The watchlist is SYN-A1 (relative return 0.02391239) then
    SYN-A2 (0.00835147), both rows with the sector relative strength unknown (None) and SYN-A1's
    base width 0.03012048, the values test_ranking_keys_of_the_watchlist pins."""
    snapshot = evaluate_daily(_missing_benchmark(inputs), switch_setup, as_of=AS_OF, run=RUN)
    assert {(s.status, s.reason_code) for s in snapshot.sectors} == {
        (StageStatus.UNKNOWN, ReasonCode.BENCHMARK_MISSING)
    }
    a1_sector = _evaluation(snapshot, Stage.SECTOR, "SYN-A1")
    assert (a1_sector.status, a1_sector.reason_code) == (
        StageStatus.UNKNOWN,
        ReasonCode.BENCHMARK_MISSING,
    )
    for instrument_id in ("SYN-A1", "SYN-A2"):
        evaluation = _evaluation(snapshot, Stage.SETUP, instrument_id)
        assert (evaluation.status, evaluation.reason_code, evaluation.missing) == (
            StageStatus.PASS,
            None,
            (),
        ), instrument_id
    a1, a2 = snapshot.watchlist
    assert [
        (r.rank, r.instrument_id, canonical_numeric_text(r.relative_return)) for r in (a1, a2)
    ] == [
        (1, "SYN-A1", "0.02391239"),
        (2, "SYN-A2", "0.00835147"),
    ]
    assert (a1.sector_relative_strength, a2.sector_relative_strength) == (None, None)
    assert a1.base_width is not None
    assert canonical_numeric_text(a1.base_width) == "0.03012048"


def test_the_cut_under_the_gates_key_leaves_the_rest_beyond_the_limit_in_relative_return_order(
    inputs: DailyInputs, switch_setup: SetupDefinition
) -> None:
    """R of issue #36 pinned the cut at `rank_candidates` on values; this is the cut through the
    engine (the review's C1). X1's inputs under the key with `max_rows` 1 leave the watchlist
    [SYN-A1] and SYN-A2 beyond the limit, and with `max_rows` 0 both beyond, in the relative-return
    order SYN-A1 (0.02391239) then SYN-A2 (0.00835147) that the test above pins; the snapshot
    document's `beyond_limit` lists the same ids in the same order."""
    gapped = _missing_benchmark(inputs)
    for max_rows, rows, beyond in ((1, ["SYN-A1"], ["SYN-A2"]), (0, [], ["SYN-A1", "SYN-A2"])):
        cut = replace(switch_setup, ranking=replace(switch_setup.ranking, max_rows=max_rows))
        snapshot = evaluate_daily(gapped, cut, as_of=AS_OF, run=RUN)
        assert [(row.rank, row.instrument_id) for row in snapshot.watchlist] == [
            (position, instrument_id) for position, instrument_id in enumerate(rows, start=1)
        ], max_rows
        assert list(snapshot.beyond_limit) == beyond, max_rows
        assert candidate_snapshot_document(snapshot)["beyond_limit"] == beyond, max_rows


def test_a_gated_result_names_canonical_output_v2_and_writes_null_row_values(
    inputs: DailyInputs, switch_setup: SetupDefinition, snapshot: CandidateSnapshot
) -> None:
    """D of issue #36 (owner decision 2 of 2026-10-12): X1's result, daily only, names
    `canonical-output-v2`; the snapshot carries the version and `canonical_result_document`
    writes it, never the snapshot's own document. Both rows write the unknown sector relative
    strength as `"sector_relative_strength":null`, beside their base widths 0.03012048 and
    0.03571429 (test_consolidation_values). The fixture's base_reclaim_v1 result still names
    `canonical-output-v1`; its bytes are the golden master that test_replay pins as
    `BASELINE_RESULT_HASH`."""
    gated = evaluate_daily(_missing_benchmark(inputs), switch_setup, as_of=AS_OF, run=RUN)
    body = canonical_json_bytes(
        canonical_result_document(EvaluationResult(snapshot=gated, reclaim=None))
    )
    document = json.loads(body)
    assert document["canonical_output_contract_version"] == "canonical-output-v2"
    assert "canonical_output_contract_version" not in candidate_snapshot_document(gated)
    assert [
        (row["instrument_id"], row["sector_relative_strength"], row["base_width"])
        for row in document["snapshot"]["watchlist"]
    ] == [("SYN-A1", None, "0.03012048"), ("SYN-A2", None, "0.03571429")]
    assert body.count(b'"sector_relative_strength":null') == 2
    v1 = canonical_result_document(EvaluationResult(snapshot=snapshot, reclaim=None))
    assert v1["canonical_output_contract_version"] == "canonical-output-v1"


def test_an_unknown_pivot_distance_is_never_pass_under_the_gates_key(
    switch_setup: SetupDefinition,
) -> None:
    """Owner decision 1 of issue #36 (the review of 2026-10-12): under the key the distance is never
    compared, but an unknown one is still a missing stage-5 feature, so on #26's passing base with a
    passing market stage 5 is UNKNOWN bars_missing, as test_an_unknown_pivot_distance_is_never_pass
    pins without the key (a PASS names nothing missing, #22)."""
    verdict = setup_verdict(
        PRIOR_PASS,
        None,
        feature_missing=False,
        split=SPLIT_RESOLVED,
        next_session_known=True,
        setup=switch_setup,
        market=PASSED,
    )
    assert verdict == UNKNOWN_BARS


def test_an_unknown_stage_2_names_the_prior_stages_beside_a_failed_context_stage(
    inputs: DailyInputs, market_setup: SetupDefinition, switch_setup: SetupDefinition
) -> None:
    """The `prior_stages` missing name follows the statuses read (issue #36 In scope; the review of
    2026-10-12). SYN-A2's total-return bar 30 sessions before the cutoff dropped, as in
    test_one_missing_historical_bar_leaves_the_cut_band_unknown, leaves its relative return and so
    its stage 2 UNKNOWN bars_missing; an accumulation minimum of 0.62 fails its stage 4 at the
    0.61379808 test_accumulation_values pins (stage 4 reads the split-adjusted and raw bases, not
    the dropped bar). Under the key stage 5 reads stage 2 alone: UNKNOWN prior_stage_unknown naming
    `prior_stages`, the failed stage 4 being context; under v1 the failed stage 4 wins: FAIL
    prior_stage_failed with nothing missing."""
    target = inputs.sessions[259 - 30].open_at
    bars = tuple(
        b
        for b in inputs.bars
        if not (
            b.key.instrument_id == "SYN-A2"
            and b.key.price_basis is PriceBasis.TOTAL_RETURN
            and b.key.interval_start == target
        )
    )
    gapped = _passing_market(replace(inputs, bars=bars))

    def strict(definition: SetupDefinition) -> SetupDefinition:
        return replace(
            definition, accumulation=replace(definition.accumulation, min_ratio=Decimal("0.62"))
        )

    switched = evaluate_daily(gapped, strict(switch_setup), as_of=AS_OF, run=RUN)
    leader = _evaluation(switched, Stage.LEADER, "SYN-A2")
    assert (leader.status, leader.reason_code) == (StageStatus.UNKNOWN, ReasonCode.BARS_MISSING)
    stage_four = _evaluation(switched, Stage.ACCUMULATION, "SYN-A2")
    assert _value(stage_four, "accumulation_ratio_20") == "0.61379808"
    assert (stage_four.status, stage_four.reason_code) == (
        StageStatus.FAIL,
        ReasonCode.ACCUMULATION_BELOW_MIN,
    )
    stage_five = _evaluation(switched, Stage.SETUP, "SYN-A2")
    assert (stage_five.status, stage_five.reason_code, stage_five.missing) == (
        *PRIOR_UNKNOWN,
        ("prior_stages",),
    )
    v1 = _evaluation(
        evaluate_daily(gapped, strict(market_setup), as_of=AS_OF, run=RUN), Stage.SETUP, "SYN-A2"
    )
    assert (v1.status, v1.reason_code, v1.missing) == (*PRIOR_FAILED, ())


def test_an_unknown_base_width_is_context_and_written_as_null_under_the_gates_key(
    inputs: DailyInputs, market_setup: SetupDefinition, switch_setup: SetupDefinition
) -> None:
    """A row's base width is null exactly when stage 3's ranking key is unknown (issue #36 In
    scope, the nullable watchlist values; the review of 2026-10-12, where a mutant writing the
    width through `canonical_numeric_text` survived every test). Stage 3 reads the split-adjusted
    series that stage 2's SMA legs and stage 5's base read too, so its width is unknown alone
    only when its window reaches further back than theirs: with a consolidation window of 201
    sessions and SYN-A1's split-adjusted bar 200 sessions before the cutoff dropped, the
    200-session SMA, the 20-session base and the 21-bar ATR20 are intact while `base_width_201`
    is missing. Under the key stage 3 is context: SYN-A1 passes stage 5 with nothing missing and
    leads the watchlist with its base width None, written as `"base_width":null`, beside SYN-A2's
    known width (its stage 3 FAIL base_too_wide over 201 sessions is context too). Under v1 the
    unknown stage 3 makes SYN-A1's stage 5 UNKNOWN prior_stage_unknown and SYN-A2's FAIL
    prior_stage_failed: an empty watchlist."""
    target = inputs.sessions[D_INDEX - 200].open_at
    bars = tuple(
        b
        for b in inputs.bars
        if not (
            b.key.instrument_id == "SYN-A1"
            and b.key.price_basis is PriceBasis.SPLIT_ADJUSTED
            and b.key.interval_start == target
        )
    )
    gapped = _passing_market(replace(inputs, bars=bars))

    def wide(definition: SetupDefinition) -> SetupDefinition:
        return replace(definition, consolidation=replace(definition.consolidation, window=201))

    switched = evaluate_daily(gapped, wide(switch_setup), as_of=AS_OF, run=RUN)
    base = _evaluation(switched, Stage.CONSOLIDATION, "SYN-A1")
    assert (base.status, base.reason_code, base.missing) == (
        StageStatus.UNKNOWN,
        ReasonCode.BARS_MISSING,
        ("base_width_201",),
    )
    for stage in (Stage.SECTOR, Stage.LEADER, Stage.ACCUMULATION, Stage.SETUP):
        evaluation = _evaluation(switched, stage, "SYN-A1")
        assert (evaluation.status, evaluation.missing) == (StageStatus.PASS, ()), stage
    a1, a2 = switched.watchlist
    assert (a1.instrument_id, a1.base_width, a2.instrument_id) == ("SYN-A1", None, "SYN-A2")
    a2_base = _evaluation(switched, Stage.CONSOLIDATION, "SYN-A2")
    assert (a2_base.status, a2_base.reason_code) == (StageStatus.FAIL, ReasonCode.BASE_TOO_WIDE)
    assert a2.base_width is not None
    assert canonical_numeric_text(a2.base_width) == _value(a2_base, "base_width_201")
    body = canonical_json_bytes(candidate_snapshot_document(switched))
    document = json.loads(body)
    assert [(row["instrument_id"], row["base_width"]) for row in document["watchlist"]] == [
        ("SYN-A1", None),
        ("SYN-A2", _value(a2_base, "base_width_201")),
    ]
    assert body.count(b'"base_width":null') == 1
    v1 = evaluate_daily(gapped, wide(market_setup), as_of=AS_OF, run=RUN)
    v1_a1 = _evaluation(v1, Stage.SETUP, "SYN-A1")
    assert (v1_a1.status, v1_a1.reason_code, v1_a1.missing) == (*PRIOR_UNKNOWN, ("prior_stages",))
    assert _evaluation(v1, Stage.SETUP, "SYN-A2").reason_code is ReasonCode.PRIOR_STAGE_FAILED
    assert v1.watchlist == ()


# --- the zero-weight context of each watchlist row (issue #37) ---------------------------------
# Owner decisions of 2026-10-13 (the issue's proposals): the windows live in an optional `context`
# section of the definition, which requires the `gates` key; a tie for the largest jump goes to the
# later session, compared at eight decimals; the block is flat, one entry per value with its text
# or null, its unit and, when null, its own name as missing (design 07 "Context (zero weight)").
# `_leader_reclaim_definition` is design 07's setup built in code. The universes are #36's one
# sector (stocks in S, proxy PX, benchmark BM, IDX and VOL as the market) on EMA_SESSIONS with the
# cutoff GATES_AS_OF: `d` is session 298 (2026-07-26) and session 299, the next one, has no bar.
# By default IDX closes 100.00 on 249 sessions and 101.00 on `d` on every basis (EMA50 5102/51 =
# 100.03921569 below 101.00, and R60 0.01) and VOL 16.99, so the market passes; PX is flat at
# 100.00. U1: L-1 closes 100.00 + i on the 250 sessions ending at `d` (349.00) on every basis; L-2
# closes 50.00 on 249 sessions, then 51.00 on `d` (split-adjusted and raw) and 50.75 (total
# return), so a value read from the wrong basis shows; high = low = close, 1,000,000 shares. R60 is
# 349/289 - 1 = 0.20761246 and 50.75/50 - 1 = 0.015 against the flat proxy, both within the count
# of 3, and both close above their EMA50 (324.5 and 2552/51 = 50.03921569), so L-1 ranks 1 and L-2
# 2. RANGE is C4's L-3. Every expected value is hand arithmetic under decimal-v1 (the worklog's
# probes).
CONTEXT_D = 298
LINE = [(f"{100 + i}.00",) * 3 + ("1000000",) for i in range(250)]
STEP = [("50.00",) * 3 + ("1000000",)] * 249 + [("51.00",) * 3 + ("1000000",)]
L2: dict[PriceBasis, Sequence[tuple[str, ...]]] = {
    PriceBasis.SPLIT_ADJUSTED: STEP,
    PriceBasis.RAW: STEP,
    PriceBasis.TOTAL_RETURN: STEP[:249] + [("50.75",) * 3 + ("1000000",)],
}
RANGE = [("90.00",) * 3 + ("1000000",)] * 229 + [("98.50", "95.50", "97.00", "1000000")] * 21


def _leader_reclaim_definition(*, context: bool = True) -> SetupDefinition:
    """Design 07's leader_reclaim built in code on the shipped document: the universe floor "0"
    over 250 sessions, the count form (60, 3, EMA50), the market section (50, "17"), the gates key,
    `max_rows` 33 and, unless `context` is False, the context section with design 07's windows (9,
    21, 50, 20, 20, 60, 60, 20: test_setup_definition's `CONTEXT`); stages 1, 3 and 4 keep v1's
    values as references."""
    shipped = json.loads((ROOT / "setups" / "base_reclaim_v1.json").read_text(encoding="utf-8"))
    universe = {**shipped["definition"]["universe"], "min_median_dollar_volume": "0"}
    keys: dict[str, Any] = {
        "universe": {**universe, "min_history_sessions": 250},
        "leader": COUNT_FORM,
        **GATED,
        "ranking": {**shipped["definition"]["ranking"], "max_rows": 33},
    }
    if context:
        keys["context"] = CONTEXT
    return _shipped_with(keys, setup_id="leader_reclaim")


@pytest.fixture(scope="module")
def leader_reclaim() -> SetupDefinition:
    return _leader_reclaim_definition()


def _every_basis(rows: Sequence[tuple[str, ...]]) -> dict[PriceBasis, Sequence[tuple[str, ...]]]:
    return {basis: rows for basis in PriceBasis}


def _context_bars(
    instrument_id: str, rows: Mapping[PriceBasis, Sequence[tuple[str, ...]]]
) -> list[BarRevision]:
    """Closed, `ok` daily bars on the hand feed, one per (high, low, close, volume) row on each
    basis given, open = close, the last row of each basis on `d`; ready a minute after the close."""
    return [
        _hand_bar(instrument_id, CONTEXT_D + 1 - len(series) + offset, basis, row)
        for basis, series in rows.items()
        for offset, row in enumerate(series)
    ]


def _context_inputs(
    stocks: Mapping[str, Mapping[PriceBasis, Sequence[tuple[str, ...]]]],
    *,
    index: Mapping[PriceBasis, Sequence[tuple[str, ...]]] | None = None,
    proxy: Mapping[PriceBasis, Sequence[tuple[str, ...]]] | None = None,
) -> DailyInputs:
    """The one-sector universe of the block comment above around `stocks`, with the default IDX
    and PX unless `index` or `proxy` gives their rows."""
    flat_index = [("100.00",) * 3 + ("1000000",)] * 249 + [("101.00",) * 3 + ("1000000",)]
    flat_proxy = [("100.00",) * 3 + ("1000000",)] * 250
    return _one_sector_inputs(
        list(stocks),
        [bar for name, rows in stocks.items() for bar in _context_bars(name, rows)]
        + _context_bars("PX", _every_basis(flat_proxy) if proxy is None else proxy)
        + _context_bars("IDX", _every_basis(flat_index) if index is None else index)
        + _ema_bars("BM", ["100.00"] * 300)
        + _ema_bars("VOL", ["16.99"] * 2),
    )


def _block(snapshot: CandidateSnapshot, instrument_id: str) -> dict[str, dict[str, object]]:
    """The named row's context block as the canonical snapshot document writes it."""
    document = json.loads(canonical_json_bytes(candidate_snapshot_document(snapshot)))
    [row] = [row for row in document["watchlist"] if row["instrument_id"] == instrument_id]
    block: dict[str, dict[str, object]] = row["context"]
    return block


def _ratio(text: str) -> dict[str, object]:
    """A known context entry: its eight-decimal text, unit `ratio`, nothing missing."""
    return {"value": text, "unit": "ratio", "missing": []}


def _null(name: str) -> dict[str, object]:
    """An unknown context entry: null, unit `ratio`, its own name missing, never 0."""
    return {"value": None, "unit": "ratio", "missing": [name]}


def _u1() -> DailyInputs:
    return _context_inputs({"L-1": _every_basis(LINE), "L-2": L2})


def test_the_distances_to_ema_9_and_21_on_a_line_and_after_one_step(
    leader_reclaim: SetupDefinition,
) -> None:
    """C1 and C2 of issue #37 (design 07: `C_d / EMAn - 1` on split-adjusted closes, the EMA over
    `5n` closes). L-1's line: EMA9 of 305 .. 349 and EMA21 of 245 .. 349 keep the lag `(n - 1)/2`,
    345 and 339, so the distances are 4/345 = 0.01159420 and 10/339 = 0.02949853. L-2's step: EMA9
    = (2 x 51 + 8 x 50)/10 = 50.2 and EMA21 = 1102/22, so 0.8/50.2 = 0.01593625 and 20/1102 =
    0.01814882, each quantized once from the unquantized EMA. L-2's total-return close of 50.75
    would give 51/50.15 - 1 for EMA9 read from it, and 50.75/50.2 - 1 for the close read from it.
    With L-1's raw closes at twice its line, 200.00 + 2i, the distances stay as they are, where an
    EMA read from the raw closes gives 349/690 - 1 and a close read from them 698/345 - 1 (the #37
    review, 2026-10-13)."""
    snapshot = evaluate_daily(_u1(), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN)
    assert [(row.rank, row.instrument_id) for row in snapshot.watchlist] == [(1, "L-1"), (2, "L-2")]
    line, step = _block(snapshot, "L-1"), _block(snapshot, "L-2")
    assert (line["distance_to_ema_9"], line["distance_to_ema_21"]) == (
        _ratio("0.01159420"),
        _ratio("0.02949853"),
    )
    assert (step["distance_to_ema_9"], step["distance_to_ema_21"]) == (
        _ratio("0.01593625"),
        _ratio("0.01814882"),
    )
    raw = [(f"{200 + 2 * i}.00",) * 3 + ("1000000",) for i in range(250)]
    doubled = _context_inputs({"L-1": {**_every_basis(LINE), PriceBasis.RAW: raw}, "L-2": L2})
    line = _block(evaluate_daily(doubled, leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN), "L-1")
    assert (line["distance_to_ema_9"], line["distance_to_ema_21"]) == (
        _ratio("0.01159420"),
        _ratio("0.02949853"),
    )


def _line_with_volumes(volumes: Sequence[str]) -> list[tuple[str, ...]]:
    """LINE's bars with the given volumes, oldest first."""
    return [(*bar[:3], volume) for bar, volume in zip(LINE, volumes, strict=True)]


@pytest.mark.parametrize(
    ("volumes", "expected"),
    [
        pytest.param(
            ["1000000"] * 224 + ["1400000"] * 25 + ["1800000"],
            _ratio("1.50000000"),
            id="above-the-mean",
        ),
        pytest.param(
            ["1000000"] * 224 + ["1400000"] * 25 + ["1000000"],
            _ratio("0.83333333"),
            id="below-the-mean",
        ),
        pytest.param(
            ["1000000"] * 199 + ["0"] * 50 + ["1800000"],
            _null("relative_volume_50"),
            id="zero-mean",
        ),
        pytest.param(
            ["1000000"] * 220 + ["10000000"] + ["1000000"] * 28 + ["1800000"],
            _ratio("1.52542373"),
            id="the-mean-not-the-median",
        ),
    ],
)
def test_relative_volume_50_and_a_zero_mean_named_missing(
    leader_reclaim: SetupDefinition, volumes: list[str], expected: dict[str, object]
) -> None:
    """C3 of issue #37 (design 07 "Notation": RVOLn is `V_d` over the mean `V` of the n sessions
    before `d`, in split-adjusted shares). U1 with L-1's split-adjusted volumes before `d` at 25
    sessions of 1,000,000 and 25 of 1,400,000, a mean of 1,200,000: `V_d` 1,800,000 gives 1.5 and
    1,000,000 gives 0.83333333. Fifty sessions of 0 before `d` leave a zero denominator: null, named
    missing, and L-1 keeps rank 1 (its relative return reads the total-return bars, whose volumes
    stay 1,000,000, as the raw ones do). One session of 10,000,000 among 49 of 1,000,000 makes the
    mean 1,180,000 and the value 1.8/1.18 = 1.52542373, where their median would give 1.8 (the
    #37 review, 2026-10-13)."""
    stocks: dict[str, Mapping[PriceBasis, Sequence[tuple[str, ...]]]] = {
        "L-1": {**_every_basis(LINE), PriceBasis.SPLIT_ADJUSTED: _line_with_volumes(volumes)},
        "L-2": L2,
    }
    snapshot = evaluate_daily(
        _context_inputs(stocks), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN
    )
    assert [(row.rank, row.instrument_id) for row in snapshot.watchlist] == [(1, "L-1"), (2, "L-2")]
    assert _block(snapshot, "L-1")["relative_volume_50"] == expected


def test_adr_and_atr_pct_20_read_the_split_adjusted_range(leader_reclaim: SetupDefinition) -> None:
    """C4 of issue #37 (design 07 "Notation": `ADR%n` is the mean of `H/L - 1` over n sessions and
    `ATR%n = ATRn / C_d`, ATR design 03's simple mean of true range, both split-adjusted). L-3
    closes 90.00 on 229 sessions, then 21 bars of H 98.50, L 95.50 and C 97.00 end at `d` (EMA50
    93.97836486 below 97 and R60 97/90 - 1 against the flat proxy: the one row). Each of the last
    20 true ranges is max(3.00, 1.50, 1.50) = 3.00, so ATR%20 = 3/97 = 0.03092784, and ADR%20 =
    98.5/95.5 - 1 = 0.03141361. Its raw and total-return bars carry the same closes with high = low
    = close, so a range read from them would be 0. With H 99.00 at `d - 20` and 98.20 at `d - 19`
    the window's edges show (the #37 review, 2026-10-13): ADR%20 = (98.2/95.5 - 1 + 19 x (98.5/95.5
    - 1))/20 = 0.03125654, where 21 sessions give 0.03151334 and 19 give 0.03141361."""
    closes = [(close,) * 3 + (volume,) for _, _, close, volume in RANGE]

    def run(split_adjusted: Sequence[tuple[str, ...]]) -> CandidateSnapshot:
        bases = {
            PriceBasis.SPLIT_ADJUSTED: split_adjusted,
            PriceBasis.RAW: closes,
            PriceBasis.TOTAL_RETURN: closes,
        }
        return evaluate_daily(
            _context_inputs({"L-3": bases}), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN
        )

    snapshot = run(RANGE)
    assert [(row.rank, row.instrument_id) for row in snapshot.watchlist] == [(1, "L-3")]
    block = _block(snapshot, "L-3")
    assert (block["adr_pct_20"], block["atr_pct_20"]) == (
        _ratio("0.03141361"),
        _ratio("0.03092784"),
    )
    edged = [*RANGE[:229], ("99.00", "95.50", "97.00", "1000000")]
    edged += [("98.20", "95.50", "97.00", "1000000"), *RANGE[231:]]
    assert _block(run(edged), "L-3")["adr_pct_20"] == _ratio("0.03125654")


def _without_context(snapshot: CandidateSnapshot) -> dict[str, Any]:
    """The canonical snapshot document with every row's context block taken out."""
    body = canonical_json_bytes(candidate_snapshot_document(snapshot))
    document: dict[str, Any] = json.loads(body)
    for row in document["watchlist"]:
        row.pop("context", None)
    return document


def test_the_return_against_the_index_and_an_index_without_total_return_bars(
    leader_reclaim: SetupDefinition,
) -> None:
    """C5 of issue #37 (design 07: `R60(stock) - R60(index)` on total-return closes, the index the
    run's market index of #35). L-5's total-return closes are 90.00 on 249 sessions and 100.00 on
    `d` (R60 1/9 against the flat proxy: the one row), its split-adjusted and raw closes 95.00 and
    100.00 (EMA50 4855/51 = 95.19607843 below 100; their R60 would be 100/95 - 1). IDX's
    total-return closes are 100.00 at `d - 60` and 105.00 at `d`, beside the split-adjusted 100.00
    and 101.00 the market gate reads: 1/9 - 0.05 = 0.06111111. Without IDX's total-return bars the
    market still passes, the value is null and named missing, and nothing outside the block moves:
    stage 2, the market values of stage 5 and the rank are the first run's. Two more indexes (the
    #37 review, 2026-10-13): total-return closes of 97.00 then 100.00 give 1/9 - 3/97 = 70/873 =
    0.08018328, quantized once, where the two returns rounded first give 0.11111111 - 0.03092784 =
    0.08018327; closes rising 100.00 + i give 1/9 - (349/289 - 1) = -0.09650135, where 61 or 59
    sessions of the index would give -0.10069444 or -0.09233716."""
    l5 = [("95.00",) * 3 + ("1000000",)] * 249 + [("100.00",) * 3 + ("1000000",)]
    l5_returns = [("90.00",) * 3 + ("1000000",)] * 249 + [("100.00",) * 3 + ("1000000",)]
    levels = [("100.00",) * 3 + ("1000000",)] * 249 + [("101.00",) * 3 + ("1000000",)]
    returns = [("100.00",) * 3 + ("1000000",)] * 249 + [("105.00",) * 3 + ("1000000",)]
    stocks = {"L-5": {**_every_basis(l5), PriceBasis.TOTAL_RETURN: l5_returns}}
    both = {PriceBasis.SPLIT_ADJUSTED: levels, PriceBasis.TOTAL_RETURN: returns}
    with_returns = evaluate_daily(
        _context_inputs(stocks, index=both), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN
    )
    without = evaluate_daily(
        _context_inputs(stocks, index={PriceBasis.SPLIT_ADJUSTED: levels}),
        leader_reclaim,
        as_of=GATES_AS_OF,
        run=GATES_RUN,
    )
    assert [(row.rank, row.instrument_id) for row in with_returns.watchlist] == [(1, "L-5")]
    assert _block(with_returns, "L-5")["relative_return_vs_market_60"] == _ratio("0.06111111")
    assert _block(without, "L-5")["relative_return_vs_market_60"] == _null(
        "relative_return_vs_market_60"
    )
    assert _without_context(without) == _without_context(with_returns)
    rounded = [("97.00",) * 3 + ("1000000",)] * 249 + [("100.00",) * 3 + ("1000000",)]
    rising = [(f"{100 + i}.00",) * 3 + ("1000000",) for i in range(250)]
    for index_returns, expected in ((rounded, "0.08018328"), (rising, "-0.09650135")):
        index = {PriceBasis.SPLIT_ADJUSTED: levels, PriceBasis.TOTAL_RETURN: index_returns}
        snapshot = evaluate_daily(
            _context_inputs(stocks, index=index), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN
        )
        assert _block(snapshot, "L-5")["relative_return_vs_market_60"] == _ratio(expected)


@pytest.mark.parametrize(
    "jumps",
    [pytest.param((239,), id="one-jump"), pytest.param((219, 239), id="a-tie-takes-the-later")],
)
def test_the_largest_jump_its_date_and_its_relative_volume(
    leader_reclaim: SetupDefinition, jumps: tuple[int, ...]
) -> None:
    """C6 of issue #37 (design 07: the largest one-session return in 60 sessions with its date and
    that day's RVOL; owner decision of 2026-10-13: a tie takes the later session). L-6's
    total-return closes are 100.00 on the 250 sessions ending at `d`, except 112.00 at `d - 10` (row
    239, session 288, 2026-07-16): the largest R1 is 0.12, the next session's 100/112 - 1 =
    -0.10714286 counts for nothing, and the session's 4,000,000 split-adjusted shares after 50
    sessions of 1,000,000 give its RVOL50 4.00000000. With a second 112.00 at `d - 30` (row 219,
    1,000,000 shares) the two returns tie and the later one is shown. L-6's split-adjusted and raw
    closes are 90.00, then 100.00 on `d` (EMA50 4610/51 below 100; R60 0 against the flat proxy:
    the one row); its raw and total-return volumes stay 1,000,000 throughout. With 2,000,000
    shares on the ten sessions before the fifty and 1,500,000 on the last twenty of them, the jump
    day's mean is (30 x 1,000,000 + 20 x 1,500,000)/50 and its RVOL50 4/1.2 = 3.33333333, where 60
    sessions would give 3.00000000 and 20 give 2.66666667 (the #37 review, 2026-10-13)."""
    returns = [
        (("112.00",) if row in jumps else ("100.00",)) * 3 + ("1000000",) for row in range(250)
    ]
    raw = [("90.00",) * 3 + ("1000000",)] * 249 + [("100.00",) * 3 + ("1000000",)]
    levels = [*raw[:239], ("90.00",) * 3 + ("4000000",), *raw[240:]]
    stocks = {
        "L-6": {
            PriceBasis.SPLIT_ADJUSTED: levels,
            PriceBasis.RAW: raw,
            PriceBasis.TOTAL_RETURN: returns,
        }
    }
    snapshot = evaluate_daily(
        _context_inputs(stocks), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN
    )
    assert [(row.rank, row.instrument_id) for row in snapshot.watchlist] == [(1, "L-6")]
    block = _block(snapshot, "L-6")
    assert block["largest_jump_60"] == _ratio("0.12000000")
    assert block["largest_jump_60_date"] == {"value": "2026-07-16", "unit": "date", "missing": []}
    assert block["largest_jump_60_relative_volume_50"] == _ratio("4.00000000")
    twice, more = (("90.00",) * 3 + (volume,) for volume in ("2000000", "1500000"))
    varied = [*levels[:179], *[twice] * 10, *levels[189:219], *[more] * 20, *levels[239:]]
    stocks["L-6"] = {**stocks["L-6"], PriceBasis.SPLIT_ADJUSTED: varied}
    snapshot = evaluate_daily(
        _context_inputs(stocks), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN
    )
    assert _block(snapshot, "L-6")["largest_jump_60_relative_volume_50"] == _ratio("3.33333333")


def test_the_proxy_up_volume_share_and_a_flat_proxy_named_missing(
    leader_reclaim: SetupDefinition,
) -> None:
    """C7 of issue #37 (design 07: the sector proxy's up-volume share over 20 sessions, by design
    03's stage-4 formula `U/(U+D)` of raw dollar volume, direction from split-adjusted closes, flat
    days left out). PX's last 21 split-adjusted closes are 100.00, 101.00 .. 113.00, then 112.00 ..
    106.00: 13 up and 7 down days; its raw closes stay 100.00 on 100,000 shares on the up days and
    60,000 on the down days, so U = 13 x 10,000,000 and D = 7 x 6,000,000, and
    130,000,000/172,000,000 = 0.75581395 on L-1's row (U1's line). With those 21 split-adjusted
    closes all 100.00 nothing moved: null, named missing, and nothing outside the block moves, the
    proxy's stage-2 return (`sector_return_60`, read from its flat total-return bars) included.
    With the close at `d - 21` lowered to 99.00 the session before the window is an up day of
    100,000,000 and the share stays 0.75581395, where 21 sessions would give 230/272 = 0.84558824
    (the #37 review, 2026-10-13)."""
    flat = [("100.00",) * 3 + ("1000000",)] * 250
    directions = [f"{100 + k}.00" for k in range(14)] + [f"{113 - k}.00" for k in range(1, 8)]
    levels = flat[:229] + [(close,) * 3 + ("1000000",) for close in directions]
    raw = flat[:230] + [("100.00",) * 3 + ("100000",)] * 13 + [("100.00",) * 3 + ("60000",)] * 7
    stocks = {"L-1": _every_basis(LINE)}

    def run(split_adjusted: Sequence[tuple[str, ...]]) -> CandidateSnapshot:
        proxy: dict[PriceBasis, Sequence[tuple[str, ...]]] = {
            PriceBasis.SPLIT_ADJUSTED: split_adjusted,
            PriceBasis.RAW: raw,
            PriceBasis.TOTAL_RETURN: flat,
        }
        return evaluate_daily(
            _context_inputs(stocks, proxy=proxy), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN
        )

    moved, still = run(levels), run(flat)
    assert [(row.rank, row.instrument_id) for row in moved.watchlist] == [(1, "L-1")]
    assert _block(moved, "L-1")["sector_proxy_up_volume_share_20"] == _ratio("0.75581395")
    lowered = [*levels[:228], ("99.00",) * 3 + ("1000000",), *levels[229:]]
    assert _block(run(lowered), "L-1")["sector_proxy_up_volume_share_20"] == _ratio("0.75581395")
    assert _block(still, "L-1")["sector_proxy_up_volume_share_20"] == _null(
        "sector_proxy_up_volume_share_20"
    )
    for snapshot in (moved, still):
        assert _value(_evaluation(snapshot, Stage.LEADER, "L-1"), "sector_return_60") == (
            "0.00000000"
        )
    assert _without_context(still) == _without_context(moved)


def test_the_context_block_of_each_v2_row_by_hand(leader_reclaim: SetupDefinition) -> None:
    """The block of issue #37 (owner decision of 2026-10-13 on open point 3) in U1's
    canonical-output-v2 result: ten entries per row, each value's eight-decimal text with unit
    `ratio`, the jump's session date as ISO text with unit `date`, nothing missing beside a known
    value and its own name beside a null; the flat proxy leaves the up-volume share null. By hand:
    L-1's line has H = L (ADR%20 0), true ranges of 1.00 (ATR%20 1/349 = 0.00286533), 1,000,000
    shares throughout (RVOL50 1), R60 60/289 against IDX's 0.01 (0.19761246) and its largest R1,
    1/(C - 1) at its largest, 1/289 = 0.00346021 at `d - 59` (2026-05-28); L-2's step has one true
    range of 1.00 in 20 (ATR%20 0.05/51 = 0.00098039), a total-return R60 of 0.015 against 0.01
    (0.005) and its one jump, 0.015, on `d` itself (2026-07-26). Every value the engine holds is
    already at eight decimals, as decimal-v1 quantizes it once. No name, unit or missing name says
    money flow or institution. A row built by hand with one name twice cannot write two values
    under one name: the document refuses the row (equal EMA windows, the one way a definition
    could name two values alike, are refused by evaluate_daily before any row exists)."""
    snapshot = evaluate_daily(_u1(), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN)
    body = canonical_json_bytes(
        canonical_result_document(EvaluationResult(snapshot=snapshot, reclaim=None))
    )
    document = json.loads(body)
    assert document["canonical_output_contract_version"] == "canonical-output-v2"
    blocks = {row["instrument_id"]: row["context"] for row in document["snapshot"]["watchlist"]}
    unknown_share = _null("sector_proxy_up_volume_share_20")
    assert blocks == {
        "L-1": {
            "distance_to_ema_9": _ratio("0.01159420"),
            "distance_to_ema_21": _ratio("0.02949853"),
            "relative_volume_50": _ratio("1.00000000"),
            "adr_pct_20": _ratio("0.00000000"),
            "atr_pct_20": _ratio("0.00286533"),
            "relative_return_vs_market_60": _ratio("0.19761246"),
            "largest_jump_60": _ratio("0.00346021"),
            "largest_jump_60_date": {"value": "2026-05-28", "unit": "date", "missing": []},
            "largest_jump_60_relative_volume_50": _ratio("1.00000000"),
            "sector_proxy_up_volume_share_20": unknown_share,
        },
        "L-2": {
            "distance_to_ema_9": _ratio("0.01593625"),
            "distance_to_ema_21": _ratio("0.01814882"),
            "relative_volume_50": _ratio("1.00000000"),
            "adr_pct_20": _ratio("0.00000000"),
            "atr_pct_20": _ratio("0.00098039"),
            "relative_return_vs_market_60": _ratio("0.00500000"),
            "largest_jump_60": _ratio("0.01500000"),
            "largest_jump_60_date": {"value": "2026-07-26", "unit": "date", "missing": []},
            "largest_jump_60_relative_volume_50": _ratio("1.00000000"),
            "sector_proxy_up_volume_share_20": unknown_share,
        },
    }
    null_entry = (
        b'"sector_proxy_up_volume_share_20":{"missing":["sector_proxy_up_volume_share_20"],'
        b'"unit":"ratio","value":null}'
    )
    assert body.count(null_entry) == 2
    held = [value.value for row in snapshot.watchlist for value in row.context or ()]
    assert {v.as_tuple().exponent for v in held if isinstance(v, Decimal)} == {-8}
    words = json.dumps(blocks).lower()
    assert "money" not in words and "institution" not in words
    line, step = snapshot.watchlist
    assert line.context is not None
    twice = replace(line, context=(*line.context, line.context[0]))
    with pytest.raises(ContractError, match="duplicate context names in one row"):
        candidate_snapshot_document(replace(snapshot, watchlist=(twice, step)))


def test_context_values_never_move_a_status_a_rank_or_a_frozen_value(
    leader_reclaim: SetupDefinition,
) -> None:
    """Zero weight (issue #37; design 07 "Context (zero weight)": never filtering, never ranking,
    never frozen). U1 with C4's L-3 (R60 97/90 - 1 = 0.07777778, between L-1's and L-2's) under a
    display limit of 2, so L-2 is beyond it, evaluated under the definition with the context section
    and without it: the two documents differ only in the rows' context blocks and the definition
    hash. Every status, reason, stage value, threshold, missing name and stage count, the ranks,
    `beyond_limit` and the frozen setups are the same, and no stage gains a context name."""

    def limited(definition: SetupDefinition) -> SetupDefinition:
        return replace(definition, ranking=replace(definition.ranking, max_rows=2))

    inputs = _context_inputs(
        {"L-1": _every_basis(LINE), "L-2": _every_basis(STEP), "L-3": _every_basis(RANGE)}
    )
    with_context = evaluate_daily(inputs, limited(leader_reclaim), as_of=GATES_AS_OF, run=GATES_RUN)
    without = evaluate_daily(
        inputs,
        limited(_leader_reclaim_definition(context=False)),
        as_of=GATES_AS_OF,
        run=GATES_RUN,
    )
    assert [row.instrument_id for row in with_context.watchlist] == ["L-1", "L-3"]
    assert with_context.beyond_limit == ("L-2",)
    assert all(row.context is not None for row in with_context.watchlist)
    assert all(row.context is None for row in without.watchlist)
    masked = [_without_context(snapshot) for snapshot in (with_context, without)]
    assert masked[0].pop("setup_definition_hash") != masked[1].pop("setup_definition_hash")
    assert masked[0] == masked[1]


def test_no_context_block_under_base_reclaim_v1_or_the_gates_key_alone(
    inputs: DailyInputs,
    snapshot: CandidateSnapshot,
    switch_setup: SetupDefinition,
    leader_reclaim: SetupDefinition,
) -> None:
    """The invariants of issue #37: only a definition with the context section writes a block, and
    only into canonical-output-v2 rows. The fixture's base_reclaim_v1 rows (canonical-output-v1, the
    golden master's bytes) and the rows of #36's X1 result under the gates key alone
    (canonical-output-v2, test_a_gated_result_names_canonical_output_v2_and_writes_null_row_values)
    carry no `context` key and no context values. A definition built in code with the context
    section but no gates key, which the builder refuses in a file, would put the block into
    canonical-output-v1 rows: evaluate_daily refuses it with the builder's words (the spec review of
    2026-10-13)."""
    gated = evaluate_daily(_missing_benchmark(inputs), switch_setup, as_of=AS_OF, run=RUN)
    for result in (snapshot, gated):
        assert [row.instrument_id for row in result.watchlist] == ["SYN-A1", "SYN-A2"]
        assert all(row.context is None for row in result.watchlist)
        document = json.loads(canonical_json_bytes(candidate_snapshot_document(result)))
        assert all("context" not in row for row in document["watchlist"])
    with pytest.raises(
        ContractError,
        match="^context names the windows of values only canonical-output-v2 rows carry, but the "
        "definition has no gates key$",
    ):
        evaluate_daily(_u1(), replace(leader_reclaim, gates=None), as_of=GATES_AS_OF, run=GATES_RUN)


def test_the_ema_distance_and_atr_pct_are_quantized_once(leader_reclaim: SetupDefinition) -> None:
    """Issue #37 (decimal-v1: each value quantized once, from its unquantized parts; the #37
    review, 2026-10-13). L-8 closes 5.00 on 249 sessions and 5.73 on `d`: EMA21 = (2 x 5.73 + 20 x
    5)/22 = 111.46/22, so 5.73 x 22/111.46 - 1 = 14.6/111.46 = 0.13098870, where the EMA rounded
    first to 5.06636364 gives 0.13098869. L-10 closes 5.99, then 6.00 on `d`, on bars 1.00 wide
    (high 6.49, low 5.49; 6.50 and 5.50 on `d`), one of them 1.00000091 wide at `d - 9`: ATR20 =
    20.00000091/20 = 1.0000000455 and ATR%20 = 0.16666667, where the ATR rounded first to
    1.00000005 gives 0.16666668. Both rank by R60 against the flat proxy (0.146 and 1/599) and
    close above their EMA50."""
    l10_closes = [("5.99",) * 3 + ("1000000",)] * 249 + [("6.00",) * 3 + ("1000000",)]
    l10 = [("6.49", "5.49", "5.99", "1000000")] * 249 + [("6.50", "5.50", "6.00", "1000000")]
    l10[240] = ("6.49000091", "5.49", "5.99", "1000000")
    stocks = {
        "L-8": _every_basis([("5.00",) * 3 + ("1000000",)] * 249 + [("5.73",) * 3 + ("1000000",)]),
        "L-10": {**_every_basis(l10_closes), PriceBasis.SPLIT_ADJUSTED: l10},
    }
    snapshot = evaluate_daily(
        _context_inputs(stocks), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN
    )
    assert [row.instrument_id for row in snapshot.watchlist] == ["L-8", "L-10"]
    assert _block(snapshot, "L-8")["distance_to_ema_21"] == _ratio("0.13098870")
    assert _block(snapshot, "L-10")["atr_pct_20"] == _ratio("0.16666667")


def test_each_value_reads_its_own_window_when_the_windows_differ(
    leader_reclaim: SetupDefinition,
) -> None:
    """Issue #37 with eight distinct windows (9, 21, 50, ADR 10, ATR 14, 60, jump 30, up-volume 15):
    design 07's repeat 20 and 60, so a value read over another value's window passed every case
    above (the #37 review, 2026-10-13). L-9 closes 100.00 + i; its last ten split-adjusted bars
    are 1.00 above and below the close, so ADR%10 = (2/339 + ... + 2/348)/10 = 0.00582282 and
    ATR14 = (4 x 1 + 10 x 2)/14, ATR%14 = 24/14/349 = 0.00491199; its split-adjusted volumes are
    1,000,000, then 2,000,000 on the ten sessions before `d` and 3,000,000 on `d`, so RVOL50 =
    3/1.2 = 2.5. IDX's total-return closes run 200.00 + i: 60/289 - 60/389 = 0.05337081. The
    largest R1 in 30 sessions is 320/319 - 1 = 0.00313480 on 2026-06-27 (row 220, RVOL50 1). PX's
    split-adjusted closes fall from 100.00 to 95.00 over five sessions, rise to 100.00, dip to
    99.00 and rise to 108.00; at 100,000 raw shares on up days and 60,000 on down days the last 15
    sessions hold 14 up days and one down: 140/146 = 0.95890411. Over the neighbouring windows the
    values differ (ADR over 15 sessions 0.00388188, the index over 30 0.13601341, the share over 20
    0.79545455)."""
    assert leader_reclaim.context is not None
    windows = {"adr_window": 10, "atr_window": 14, "jump_window": 30, "up_volume_window": 15}
    distinct = replace(leader_reclaim, context=replace(leader_reclaim.context, **windows))
    volumes = ["1000000"] * 239 + ["2000000"] * 10 + ["3000000"]
    ranged = [
        (f"{100 + i + (i >= 240)}.00", f"{100 + i - (i >= 240)}.00", f"{100 + i}.00", volume)
        for i, volume in enumerate(volumes)
    ]
    levels = [("100.00",) * 3 + ("1000000",)] * 249 + [("101.00",) * 3 + ("1000000",)]
    rising = [(f"{200 + i}.00",) * 3 + ("1000000",) for i in range(250)]
    closes = [100] * 230 + [99, 98, 97, 96, 95, 96, 97, 98, 99, 100, 99] + list(range(100, 109))
    falls = [i > 0 and closes[i] < closes[i - 1] for i in range(250)]
    proxy: dict[PriceBasis, Sequence[tuple[str, ...]]] = {
        PriceBasis.SPLIT_ADJUSTED: [(f"{close}.00",) * 3 + ("1000000",) for close in closes],
        PriceBasis.RAW: [("100.00",) * 3 + ("60000" if fall else "100000",) for fall in falls],
        PriceBasis.TOTAL_RETURN: [("100.00",) * 3 + ("1000000",)] * 250,
    }
    inputs = _context_inputs(
        {"L-9": {**_every_basis(LINE), PriceBasis.SPLIT_ADJUSTED: ranged}},
        index={PriceBasis.SPLIT_ADJUSTED: levels, PriceBasis.TOTAL_RETURN: rising},
        proxy=proxy,
    )
    snapshot = evaluate_daily(inputs, distinct, as_of=GATES_AS_OF, run=GATES_RUN)
    assert [(row.rank, row.instrument_id) for row in snapshot.watchlist] == [(1, "L-9")]
    assert _block(snapshot, "L-9") == {
        "distance_to_ema_9": _ratio("0.01159420"),
        "distance_to_ema_21": _ratio("0.02949853"),
        "relative_volume_50": _ratio("2.50000000"),
        "adr_pct_10": _ratio("0.00582282"),
        "atr_pct_14": _ratio("0.00491199"),
        "relative_return_vs_market_60": _ratio("0.05337081"),
        "largest_jump_30": _ratio("0.00313480"),
        "largest_jump_30_date": {"value": "2026-06-27", "unit": "date", "missing": []},
        "largest_jump_30_relative_volume_50": _ratio("1.00000000"),
        "sector_proxy_up_volume_share_15": _ratio("0.95890411"),
    }


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        pytest.param(
            {"return_window": 0},
            r"^context\.return_window must be at least 1, not 0$",
            id="a-zero-window",
        ),
        pytest.param(
            {"ema_slow": 9},
            r"^context\.ema_slow must be greater than context\.ema_fast "
            r"\(9 is not greater than 9\)$",
            id="equal-ema-windows",
        ),
    ],
)
def test_evaluate_daily_holds_a_context_section_built_in_code_to_the_builder_rules(
    leader_reclaim: SetupDefinition, changes: dict[str, int], message: str
) -> None:
    """The #37 review (2026-10-13): a definition built in code past the builder meets the context
    section's rules again in evaluate_daily, with the builder's own words: a window of 0 would
    publish `relative_return_vs_market_0` as 0.00000000, a return no session gave (measured on U1),
    and equal EMA windows would name two values alike."""
    assert leader_reclaim.context is not None
    changed = replace(leader_reclaim, context=replace(leader_reclaim.context, **changes))
    with pytest.raises(ContractError, match=message):
        evaluate_daily(_u1(), changed, as_of=GATES_AS_OF, run=GATES_RUN)


def test_the_jump_its_date_and_its_relative_volume_are_null_together_on_a_gap(
    leader_reclaim: SetupDefinition,
) -> None:
    """Issue #37 under a jump window of 100 (C1 of the #37 review, 2026-10-13): L-1's total-return
    bar at `d - 80` missing leaves the jump's 101 closes gapped, so the largest jump, its date and
    its RVOL are null together, each naming itself and the date keeping its unit `date`, never 0,
    while the other seven entries and both ranks are U1's. L-1's line starts one session earlier,
    at 99.00 on every basis, so that 250 sessions still carry all three bases (the universe gate;
    without that session the gap drops L-1 as `universe_history_short`); its R60 and every other
    window end within the last 250 sessions and stay whole."""
    assert leader_reclaim.context is not None
    hundred = replace(leader_reclaim, context=replace(leader_reclaim.context, jump_window=100))
    earlier = [("99.00",) * 3 + ("1000000",), *LINE]
    inputs = _context_inputs({"L-1": _every_basis(earlier), "L-2": L2})
    gap = EMA_SESSIONS[CONTEXT_D - 80].open_at
    missing = (
        bar
        for bar in inputs.bars
        if (bar.key.instrument_id, bar.key.price_basis, bar.key.interval_start)
        == ("L-1", PriceBasis.TOTAL_RETURN, gap)
    )
    [dropped] = missing
    gapped = replace(inputs, bars=tuple(bar for bar in inputs.bars if bar is not dropped))
    snapshot = evaluate_daily(gapped, hundred, as_of=GATES_AS_OF, run=GATES_RUN)
    assert [(row.rank, row.instrument_id) for row in snapshot.watchlist] == [(1, "L-1"), (2, "L-2")]
    block = _block(snapshot, "L-1")
    jumps = {name: block.pop(name) for name in sorted(block) if name.startswith("largest_jump_")}
    assert jumps == {
        "largest_jump_100": _null("largest_jump_100"),
        "largest_jump_100_date": {
            "value": None,
            "unit": "date",
            "missing": ["largest_jump_100_date"],
        },
        "largest_jump_100_relative_volume_50": _null("largest_jump_100_relative_volume_50"),
    }
    u1 = _block(evaluate_daily(_u1(), leader_reclaim, as_of=GATES_AS_OF, run=GATES_RUN), "L-1")
    assert block == {name: entry for name, entry in u1.items() if not name.startswith("largest_")}
