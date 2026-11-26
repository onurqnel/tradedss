"""Independent references for the `gates` form `move_and_base` (design 08, `momentum_breakout`).

Seven stocks over six sessions, `d` the sixth, each bar written by hand as (high, low, close) and
equal on the raw, split-adjusted and total-return bases, with a constant volume; a
corporate-action source lists none of them. Every expected value is worked out in its test's
docstring from these bars and docs/design/08-momentum-breakout.md, and was re-derived with plain
`Decimal` under decimal-v1 (prec 28, ROUND_HALF_EVEN, eight decimals) and no project code. The
engine under test never produced a value here.

The definition is `setups/leader_reclaim_v1.json` with the windows small enough for six
sessions: the universe with `min_history_sessions` 5, `dollar_volume_window` 3 and no index; the
move over 6 sessions at least 0.30; a base of 3 sessions at most 0.15 wide, ATR 2 over ATR 4 at
most 0.75, higher lows in 3 parts; the averages 2 and 3, each rising over 1 session; the ADR over
3; ranked by the 5-session total return; gain ranks over 5 sessions; `max_rows` 2; stage 5's ATR
over 2. The volume windows are 2 and 4, so the volume ratio is known (1, the volume being
constant) and above the file's maximum 0.8, which the form never compares.
"""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from swing.calculation.contracts import (
    ContractError,
    canonical_json_bytes,
    make_bar_key,
    make_bar_revision,
    make_instrument,
    sha256_hex,
)
from swing.calculation.funnel import (
    DailyInputs,
    RunIdentity,
    SplitCheck,
    evaluate_daily,
    evaluate_leaders,
    gate_funnel,
    output_contract_version,
    setup_verdict,
)
from swing.calculation.numeric import MarketDecimalText
from swing.calculation.reasons import Stage, StageStatus
from swing.calculation.reclaim import evaluate_reclaim
from swing.calculation.result import EvaluationResult, canonical_result_document
from swing.calculation.setup import (
    Gates,
    LeaderCountRule,
    MoveRule,
    SetupDefinition,
    check_gates_and_context,
    setup_definition_from_document,
)
from swing.calculation.types import (
    BarRevision,
    CandidateSnapshot,
    PriceBasis,
    QualityStatus,
    ReclaimInputs,
    SessionWindow,
    Timeframe,
)

ROOT = Path(__file__).resolve().parents[2]

MOVE_AND_BASE: dict[str, Any] = {
    "universe": {
        "instrument_types": ["common_stock"],
        "min_raw_close": "5",
        "dollar_volume_window": 3,
        "min_median_dollar_volume": "0",
        "min_history_sessions": 5,
    },
    "leader": {"move_window": 6, "min_move": "0.30"},
    "consolidation": {
        "window": 3,
        "max_width": "0.15",
        "atr_fast": 2,
        "atr_slow": 4,
        "max_atr_ratio": "0.75",
        "volume_fast": 2,
        "volume_slow": 4,
        "max_volume_ratio": "0.8",
        "higher_low_parts": 3,
        "trend_windows": [2, 3],
        "trend_lag": 1,
    },
    "setup": {
        "base_window": 3,
        "atr_window": 2,
        "epsilon_atr_multiple": "0.1",
        "max_pivot_distance": "0.03",
        "adr_window": 3,
        "sale_session": 3,
        "sale_fraction": "0.5",
        "trail_window": 3,
    },
    "ranking": {
        "max_rows": 2,
        "tie_breaker": "instrument_id",
        "return_window": 5,
        "gain_rank_windows": [5],
    },
    "gates": "move_and_base",
}


def move_and_base_document(**sections: Any) -> dict[str, Any]:
    """`leader_reclaim_v1.json` with the sections above (and any given here) replacing its own,
    without its market and context sections, under its recomputed hash (structural, not an
    expected value)."""
    document: dict[str, Any] = json.loads(
        (ROOT / "setups" / "leader_reclaim_v1.json").read_text(encoding="utf-8")
    )
    definition = document["definition"]
    del definition["market"], definition["context"]
    definition.update(json.loads(json.dumps({**MOVE_AND_BASE, **sections})))
    document["setup_id"] = "momentum_breakout"
    document["definition_hash"] = sha256_hex(canonical_json_bytes(definition))
    return document


def move_and_base() -> SetupDefinition:
    return setup_definition_from_document(move_and_base_document())


def test_the_form_builds_without_a_market_section_and_reads_each_key() -> None:
    built = move_and_base()
    assert built.gates is Gates.MOVE_AND_BASE
    assert built.market is None and built.context is None
    assert built.leader == MoveRule(move_window=6, min_move=Decimal("0.30"))
    assert [(t.name, format(t.value, "f"), t.unit) for t in built.leader.thresholds()] == [
        ("min_move", "0.30000000", "ratio")
    ]
    rule = built.consolidation
    assert (rule.higher_low_parts, rule.trend_windows, rule.trend_lag) == (3, (2, 3), 1)
    assert built.setup.adr_window == 3
    assert (built.setup.sale_session, built.setup.sale_fraction, built.setup.trail_window) == (
        3,
        Decimal("0.5"),
        3,
    )
    assert (built.ranking.return_window, built.ranking.gain_rank_windows) == (5, (5,))


def _schema_errors(document: dict[str, Any]) -> list[str]:
    schema = json.loads((ROOT / "schemas" / "setup.schema.json").read_text(encoding="utf-8"))
    return [error.message for error in Draft202012Validator(schema).iter_errors(document)]


def test_the_form_s_document_passes_the_schema() -> None:
    assert _schema_errors(move_and_base_document()) == []


MARKET: dict[str, Any] = {"index_ema_window": 50, "max_volatility_close": "17"}
CONTEXT: dict[str, Any] = {
    "ema_fast": 9,
    "ema_slow": 21,
    "relative_volume_window": 50,
    "adr_window": 20,
    "atr_window": 20,
    "return_window": 60,
    "jump_window": 60,
    "up_volume_window": 20,
}
COUNT_FORM: dict[str, Any] = {
    "return_window": 60,
    "count": 3,
    "ema_window": 50,
    "tie_breaker": "instrument_id",
}


def _consolidation(**keys: Any) -> dict[str, Any]:
    return {"consolidation": {**MOVE_AND_BASE["consolidation"], **keys}}


def _setup(**keys: Any) -> dict[str, Any]:
    return {"setup": {**MOVE_AND_BASE["setup"], **keys}}


# the setup section's keys only the form names
FORM_SETUP_KEYS = ("adr_window", "sale_session", "sale_fraction", "trail_window")


@pytest.mark.parametrize(
    ("sections", "schema_passes", "message"),
    [
        pytest.param(
            {"market": MARKET},
            False,
            r"^gates 'move_and_base' reads no market section, but the definition has one$",
            id="a-market-section",
        ),
        pytest.param(
            {"context": CONTEXT},
            False,
            r"^gates 'move_and_base' reads no context section, but the definition has one$",
            id="a-context-section",
        ),
        pytest.param(
            {"leader": COUNT_FORM},
            False,
            r"^gates 'move_and_base' reads the leader section's move form \(move_window and "
            r"min_move\), but the leader section names another form$",
            id="the-count-form",
        ),
        pytest.param(
            {"leader": {"move_window": 6, "min_move": "0.30", "count": 3}},
            False,
            r"^leader names keys of two forms \(min_move, move_window and count\)",
            id="move-beside-count",
        ),
        pytest.param(
            {"leader": {"move_window": "6", "min_move": "0.30"}},
            False,
            r"^leader\.move_window must be an integer",
            id="move-window-as-text",
        ),
        pytest.param(
            {"ranking": {"max_rows": 2, "tie_breaker": "instrument_id", "return_window": 5}},
            False,
            r"^ranking has missing keys: gain_rank_windows$",
            id="no-gain-rank-windows",
        ),
        pytest.param(
            _consolidation(trend_windows=[2, 2]),
            False,
            r"^consolidation\.trend_windows must not repeat a window$",
            id="a-repeated-trend-window",
        ),
        pytest.param(
            _consolidation(trend_windows=[]),
            False,
            r"^consolidation\.trend_windows must be a non-empty list of integer windows$",
            id="no-trend-window",
        ),
        pytest.param(
            _consolidation(higher_low_parts=1),
            False,
            r"^consolidation\.higher_low_parts must be at least 2 and divide "
            r"consolidation\.window \(1 parts of a window of 3\)$",
            id="one-part",
        ),
        pytest.param(
            _consolidation(higher_low_parts=2),
            True,
            r"^consolidation\.higher_low_parts must be at least 2 and divide "
            r"consolidation\.window \(2 parts of a window of 3\)$",
            id="parts-not-dividing-the-window",
        ),
        pytest.param(
            _setup(sale_fraction="0"),
            True,
            r"^setup\.sale_fraction must be above 0 and below 1, not 0$",
            id="nothing-sold",
        ),
        pytest.param(
            _setup(sale_fraction="1"),
            True,
            r"^setup\.sale_fraction must be above 0 and below 1, not 1$",
            id="everything-sold",
        ),
        pytest.param(
            _setup(sale_session="3"),
            False,
            r"^setup\.sale_session must be an integer",
            id="sale-session-as-text",
        ),
        pytest.param(
            {"setup": {k: v for k, v in MOVE_AND_BASE["setup"].items() if k != "trail_window"}},
            False,
            r"^setup has missing keys: trail_window$",
            id="no-trail-window",
        ),
    ],
)
def test_a_malformed_form_is_refused_by_name(
    sections: dict[str, Any], schema_passes: bool, message: str
) -> None:
    """Each refused by the builder naming the field and, where JSON Schema can say it, by the
    schema too; two parts of a three-session window pass the schema, which cannot divide one key
    by another."""
    document = move_and_base_document(**sections)
    assert (_schema_errors(document) == []) is schema_passes
    with pytest.raises(ContractError, match=message):
        setup_definition_from_document(document)


def test_the_form_s_keys_under_another_form_are_refused_by_name() -> None:
    """The move form under `leader_and_market`, and a form key in a definition without the gates
    key, each refused by the schema and the builder."""
    document = move_and_base_document(gates="leader_and_market", market=MARKET)
    del document["definition"]["consolidation"]["higher_low_parts"]
    for key in FORM_SETUP_KEYS:
        del document["definition"]["setup"][key]
    with_form_keys = json.loads(json.dumps(document))
    for section, keys in (
        ("consolidation", ("trend_windows", "trend_lag")),
        ("ranking", ("return_window", "gain_rank_windows")),
    ):
        for key in keys:
            del document["definition"][section][key]
    document["definition_hash"] = sha256_hex(canonical_json_bytes(document["definition"]))
    assert _schema_errors(document) != []
    with pytest.raises(
        ContractError,
        match=r"^the leader section's move form belong to gates 'move_and_base' only, but the "
        r"definition names gates 'leader_and_market'$",
    ):
        setup_definition_from_document(document)
    with_form_keys["definition"]["leader"] = COUNT_FORM
    del with_form_keys["definition"]["gates"], with_form_keys["definition"]["market"]
    with_form_keys["definition_hash"] = sha256_hex(
        canonical_json_bytes(with_form_keys["definition"])
    )
    assert _schema_errors(with_form_keys) != []
    with pytest.raises(
        ContractError, match=r"^consolidation has unknown keys: trend_lag, trend_windows$"
    ):
        setup_definition_from_document(with_form_keys)


def test_a_definition_built_in_code_meets_the_builder_s_rules() -> None:
    """`check_gates_and_context` refuses a definition built past the builder as the builder
    refuses the document: a form key left out, or one set under another form."""
    built = move_and_base()
    without = replace(built, ranking=replace(built.ranking, return_window=None))
    with pytest.raises(
        ContractError, match=r"^gates 'move_and_base' needs ranking\.return_window$"
    ):
        check_gates_and_context(without)
    for setup, message in (
        (replace(built.setup, trail_window=None), r"needs setup\.trail_window$"),
        (replace(built.setup, sale_fraction=None), r"needs setup\.sale_fraction$"),
        (replace(built.setup, sale_session=0), r"^setup\.sale_session must be at least 1, not 0$"),
        (
            replace(built.setup, sale_fraction=Decimal("1.5")),
            r"^setup\.sale_fraction must be above 0 and below 1, not 1\.5$",
        ),
    ):
        with pytest.raises(ContractError, match=message):
            check_gates_and_context(replace(built, setup=setup))
    other = replace(built, gates=None, leader=LeaderCountRule(60, 3, 50))
    with pytest.raises(
        ContractError,
        match=r"^consolidation\.higher_low_parts, consolidation\.trend_windows, "
        r"consolidation\.trend_lag, setup\.adr_window, setup\.sale_session, "
        r"setup\.sale_fraction, setup\.trail_window, ranking\.return_window, "
        r"ranking\.gain_rank_windows belong to gates 'move_and_base' only, but the definition "
        r"names no gates key$",
    ):
        check_gates_and_context(other)


# --- seven stocks over six sessions ------------------------------------------------------------

# NYSE sessions of February 2026, 09:30 to 16:00 EST (14:30 to 21:00 UTC): no holiday and no
# daylight-saving change between them
SESSIONS = tuple(
    SessionWindow(
        session_date=date(2026, 2, day),
        open_at=datetime(2026, 2, day, 14, 30, tzinfo=UTC),
        close_at=datetime(2026, 2, day, 21, 0, tzinfo=UTC),
    )
    for day in (2, 3, 4, 5, 6, 9, 10)
)
AS_OF = SESSIONS[5].close_at + timedelta(hours=1)  # `d` is the sixth session, the seventh next
RUN = RunIdentity(
    calculation_run_id="run-test-0079",
    dataset_manifest_hash="0" * 64,
    created_at=AS_OF + timedelta(minutes=1),
)
VOLUME = "1000000"

type Row = tuple[str, str, str]

MB_1: list[Row] = [
    ("10.4", "10.0", "10.2"),
    ("12.0", "10.4", "11.8"),
    ("14.0", "11.8", "13.8"),
    ("14.0", "13.0", "13.4"),
    ("13.9", "13.2", "13.6"),
    ("14.0", "13.4", "13.9"),
]
STOCKS: dict[str, list[Row | None]] = {
    "MB-1": [*MB_1],
    # MB-1 with every price doubled, by hand
    "MB-2": [
        ("20.8", "20.0", "20.4"),
        ("24.0", "20.8", "23.6"),
        ("28.0", "23.6", "27.6"),
        ("28.0", "26.0", "26.8"),
        ("27.8", "26.4", "27.2"),
        ("28.0", "26.8", "27.8"),
    ],
    "MB-3": [("11.4", "11.0", "11.2"), ("12.4", "11.2", "12.2"), *MB_1[2:]],
    "MB-4": [*MB_1[:4], ("13.9", "12.9", "13.6"), MB_1[5]],
    "MB-5": [*MB_1[:5], ("14.0", "13.4", "13.5")],
    "MB-6": [
        *MB_1[:2],
        ("14.0", "11.8", "13.0"),
        ("14.0", "13.4", "13.5"),
        ("13.6", "13.45", "13.55"),
        ("13.6", "13.5", "13.58"),
    ],
    "MB-7": [MB_1[0], None, *MB_1[2:]],
}


def _bar(instrument_id: str, index: int, basis: PriceBasis, row: Row) -> BarRevision:
    """A closed, `ok` daily bar on the hand feed at `SESSIONS[index]` from a (high, low, close)
    row, open = close and a constant volume; received and ready a minute after the close."""
    high, low, close = row
    session = SESSIONS[index]
    return make_bar_revision(
        make_bar_key(
            instrument_id=instrument_id,
            feed="hand",
            timeframe=Timeframe.DAY,
            interval_start=session.open_at,
            price_basis=basis,
        ),
        interval_end=session.close_at,
        open_text=MarketDecimalText(close),
        high_text=MarketDecimalText(high),
        low_text=MarketDecimalText(low),
        close_text=MarketDecimalText(close),
        volume_text=MarketDecimalText(VOLUME),
        is_closed=True,
        quality_status=QualityStatus.OK,
        provider_available_at=None,
        received_at=session.close_at + timedelta(minutes=1),
        ready_at=session.close_at + timedelta(minutes=1),
        raw_object_hash="0" * 64,
    )


def _known[T](value: T | None) -> T:
    assert value is not None
    return value


def mb_inputs(stocks: dict[str, list[Row | None]] = STOCKS) -> DailyInputs:
    """The stocks on all three bases alike, no sector membership or proxy (stage 1 is context),
    and a corporate-action source listing none."""
    return DailyInputs(
        instruments=tuple(
            make_instrument(
                instrument_id=name, instrument_type="common_stock", currency="USD", issuer_name=None
            )
            for name in stocks
        ),
        sector_memberships=(),
        sector_proxies={},
        benchmark_instrument_id="BM",
        sessions=SESSIONS,
        bars=tuple(
            _bar(name, index, basis, row)
            for name, rows in stocks.items()
            for index, row in enumerate(rows)
            if row is not None
            for basis in PriceBasis
        ),
        corporate_actions=(),
        feed="hand",
    )


def evaluate(
    inputs: DailyInputs | None = None, setup: SetupDefinition | None = None
) -> CandidateSnapshot:
    return evaluate_daily(
        mb_inputs() if inputs is None else inputs,
        move_and_base() if setup is None else setup,
        as_of=AS_OF,
        run=RUN,
    )


def _outcomes(snapshot: CandidateSnapshot, stage: Stage) -> dict[str, tuple[str, str | None]]:
    return {
        e.instrument_id: (e.status.value, None if e.reason_code is None else e.reason_code.value)
        for e in snapshot.evaluations
        if e.stage is stage
    }


PASSED = ("pass", None)
PRIOR_FAILED = ("fail", "prior_stage_failed")


def test_each_stock_stops_at_the_step_its_case_names() -> None:
    """Cases MB-1 to MB-7: the move, the base and trend, then stage 5, each a stage `Stage`
    already has; every universe member is evaluated at each."""
    snapshot = evaluate()
    assert set(_outcomes(snapshot, Stage.UNIVERSE).values()) == {PASSED}
    assert _outcomes(snapshot, Stage.LEADER) == {
        "MB-1": PASSED,
        "MB-2": PASSED,
        "MB-3": ("fail", "move_below_min"),
        "MB-4": PASSED,
        "MB-5": PASSED,
        "MB-6": PASSED,
        "MB-7": ("unknown", "bars_missing"),
    }
    assert _outcomes(snapshot, Stage.CONSOLIDATION) == {
        "MB-1": PASSED,
        "MB-2": PASSED,
        "MB-3": PASSED,  # its sessions 3 to 6 are MB-1's
        "MB-4": ("fail", "lows_not_higher"),
        "MB-5": ("fail", "close_not_above_average"),
        "MB-6": PASSED,
        "MB-7": ("unknown", "bars_missing"),  # ATR 4 reads sessions 2 to 6
    }
    assert _outcomes(snapshot, Stage.SETUP) == {
        "MB-1": PASSED,
        "MB-2": PASSED,
        "MB-3": PRIOR_FAILED,
        "MB-4": PRIOR_FAILED,
        "MB-5": PRIOR_FAILED,
        "MB-6": ("fail", "stop_wider_than_adr"),
        "MB-7": ("unknown", "prior_stage_unknown"),
    }
    assert [(row.rank, row.instrument_id) for row in snapshot.watchlist] == [
        (1, "MB-1"),
        (2, "MB-2"),
    ]
    assert snapshot.beyond_limit == ()


def test_the_gate_funnel_counts_the_form_s_steps() -> None:
    """Case 8: universe 7 of 7; move 7 reached, 5 pass, 1 fail, 1 unknown; base 5 reached, 3
    pass, 2 fail; stage 5 3 reached, 2 pass, 1 fail; the sector and accumulation stages are
    context."""
    funnel = evaluate().funnel
    assert funnel is not None
    assert [(s.step.value, s.reached, s.passed, s.failed, s.unknown) for s in funnel.steps] == [
        ("universe", 7, 7, 0, 0),
        ("move", 7, 5, 1, 1),
        ("base", 5, 3, 2, 0),
        ("setup", 3, 2, 1, 0),
    ]
    assert [stage.value for stage in funnel.context] == ["sector", "accumulation"]


def _values(snapshot: CandidateSnapshot, stage: Stage, instrument_id: str) -> dict[str, str]:
    (evaluation,) = (
        e for e in snapshot.evaluations if (e.stage, e.instrument_id) == (stage, instrument_id)
    )
    return {v.feature_name: format(v.value, "f") for v in evaluation.values}


def _missing(snapshot: CandidateSnapshot, stage: Stage, instrument_id: str) -> tuple[str, ...]:
    (evaluation,) = (
        e for e in snapshot.evaluations if (e.stage, e.instrument_id) == (stage, instrument_id)
    )
    return evaluation.missing


def test_mb_1_values_by_hand() -> None:
    """Case 1. The move: the lowest low before each high is session 1's 10.0, so 14.0/10.0 - 1.
    The base over sessions 4 to 6: (14.0 - 13.0)/13.9; true ranges of sessions 3 to 6 2.2, 1.0,
    0.7, 0.6, so ATR4 4.5/4, ATR2 1.3/2 and their ratio; lows 13.0 < 13.2 < 13.4; SMA2
    (13.6 + 13.9)/2 and SMA3 (13.4 + 13.6 + 13.9)/3 below the close 13.9, rising as 13.9 is above
    13.4 and 13.8; the volume ratio 1 recorded, never compared. Stage 5: the trigger 14.0, the
    stop 13.4, the width 0.6/14; ADR3 (14/13 - 1 + 13.9/13.2 - 1 + 14/13.4 - 1)/3; the base low
    13.0, ATR2 0.65 and epsilon 0.1 x 0.65; the pivot distance 0.1/14, recorded, never compared.
    The ranking key 13.9/10.2 - 1."""
    snapshot = evaluate()
    assert _values(snapshot, Stage.LEADER, "MB-1") == {"largest_rise_6": "0.40000000"}
    assert _values(snapshot, Stage.CONSOLIDATION, "MB-1") == {
        "base_width_3": "0.07194245",
        "atr_2": "0.65000000",
        "atr_4": "1.12500000",
        "atr_ratio_2_4": "0.57777778",
        "volume_ratio_2_4": "1.00000000",
        "higher_lows_3": "1.00000000",
        "close": "13.90000000",
        "sma_2": "13.75000000",
        "sma_3": "13.63333333",
        "sma_2_rising_1": "1.00000000",
        "sma_3_rising_1": "1.00000000",
    }
    assert _values(snapshot, Stage.SETUP, "MB-1") == {
        "pivot": "14.00000000",
        "invalidation_boundary": "13.00000000",
        "atr_2": "0.65000000",
        "epsilon": "0.06500000",
        "close": "13.90000000",
        "pivot_distance": "0.00714286",
        "stop": "13.40000000",
        "stop_width": "0.04285714",
        "adr_3": "0.05824317",
        "return_5": "0.36274510",
        "split_resolved": "1.00000000",
        "splits_checked": "0.00000000",
        "splits_before_window": "0.00000000",
    }
    (consolidation,) = (
        e
        for e in snapshot.evaluations
        if (e.stage, e.instrument_id) == (Stage.CONSOLIDATION, "MB-1")
    )
    assert [t.name for t in consolidation.thresholds] == ["max_width", "max_atr_ratio"]


def test_the_two_rows_freeze_their_trigger_and_stop() -> None:
    """Case 2: MB-2 ties MB-1 on every ratio and follows it by id; trigger 28.0 and stop 26.8,
    MB-1's doubled. Each row carries the ranking return, no relative return and no sector."""
    snapshot = evaluate()
    rows = {row.instrument_id: row for row in snapshot.watchlist}
    assert {
        name: (
            format(row.setup_instance.pivot, "f"),
            format(_known(row.setup_instance.previous_session_low), "f"),
            format(_known(row.ranking_return), "f"),
            row.relative_return,
            row.sector,
        )
        for name, row in rows.items()
    } == {
        "MB-1": ("14.00000000", "13.40000000", "0.36274510", None, None),
        "MB-2": ("28.00000000", "26.80000000", "0.36274510", None, None),
    }
    assert _values(snapshot, Stage.LEADER, "MB-2") == _values(snapshot, Stage.LEADER, "MB-1")
    # the ratios as MB-1's; the levels doubled: ATR2 2.6/2, ATR4 9.0/4, SMA2 (27.2 + 27.8)/2,
    # SMA3 (26.8 + 27.2 + 27.8)/3
    assert _values(snapshot, Stage.CONSOLIDATION, "MB-2") == _values(
        snapshot, Stage.CONSOLIDATION, "MB-1"
    ) | {
        "close": "27.80000000",
        "sma_2": "27.50000000",
        "sma_3": "27.26666667",
        "atr_2": "1.30000000",
        "atr_4": "2.25000000",
    }
    assert _values(snapshot, Stage.SETUP, "MB-2")["stop_width"] == "0.04285714"
    assert _values(snapshot, Stage.SETUP, "MB-2")["adr_3"] == "0.05824317"


def test_mb_3_to_mb_7_fail_or_stop_on_their_hand_values() -> None:
    """Cases 3 to 7. MB-3: the lowest low before every high is 11.0, 14/11 - 1 below 0.30. MB-4:
    width 1.1/13.9; true ranges of sessions 5 and 6 1.0 and 0.6, ATR2 0.8 over ATR4 4.8/4; lows
    13.0, 12.9, 13.4. MB-5: width 1.0/13.5; the close 13.5 not above SMA2 (13.6 + 13.5)/2, and
    SMA3 not rising, 13.5 not above 13.8, the later check. MB-6: stop width (14.0 - 13.5)/14.0
    above ADR3 (0.04477612 + 0.01115242 + 0.00740741)/3; width 0.6/13.58, ATR ratio
    0.125/0.8625. MB-7: the universe passes on 5 sessions, the move's window holds the gap."""
    snapshot = evaluate()
    assert _values(snapshot, Stage.LEADER, "MB-3")["largest_rise_6"] == "0.27272727"
    mb_4 = _values(snapshot, Stage.CONSOLIDATION, "MB-4")
    assert (mb_4["base_width_3"], mb_4["atr_ratio_2_4"], mb_4["higher_lows_3"]) == (
        "0.07913669",
        "0.66666667",
        "0.00000000",
    )
    mb_5 = _values(snapshot, Stage.CONSOLIDATION, "MB-5")
    assert (mb_5["base_width_3"], mb_5["close"], mb_5["sma_2"], mb_5["sma_3_rising_1"]) == (
        "0.07407407",
        "13.50000000",
        "13.55000000",
        "0.00000000",
    )
    mb_6 = _values(snapshot, Stage.SETUP, "MB-6")
    assert (mb_6["stop_width"], mb_6["adr_3"]) == ("0.03571429", "0.02111198")
    mb_6_base = _values(snapshot, Stage.CONSOLIDATION, "MB-6")
    assert (mb_6_base["base_width_3"], mb_6_base["atr_ratio_2_4"]) == ("0.04418262", "0.14492754")
    assert _values(snapshot, Stage.UNIVERSE, "MB-7")["history_sessions"] == "5.00000000"
    assert _missing(snapshot, Stage.LEADER, "MB-7") == ("largest_rise_6",)


def test_the_gain_ranks_over_five_sessions_gate_nothing() -> None:
    """Case 10: `C6 / C1 - 1` over the universe; MB-1, MB-2 and MB-4 13.9/10.2 - 1, MB-6
    13.58/10.2 - 1, MB-5 13.5/10.2 - 1, MB-3 13.9/11.2 - 1, MB-7 unknown (its window holds the
    gap). Ranked 1 to 6 by return, then id; the unknown member counted, never ranked; no status
    changes with them."""
    snapshot = evaluate()
    assert {
        g.instrument_id: (g.window, None if g.value is None else format(g.value, "f"), g.rank)
        for g in snapshot.gain_ranks
    } == {
        "MB-1": (5, "0.36274510", 1),
        "MB-2": (5, "0.36274510", 2),
        "MB-4": (5, "0.36274510", 3),
        "MB-6": (5, "0.33137255", 4),
        "MB-5": (5, "0.32352941", 5),
        "MB-3": (5, "0.24107143", 6),
        "MB-7": (5, None, None),
    }
    known = [g for g in snapshot.gain_ranks if g.rank is not None]
    assert (len(known), len(snapshot.gain_ranks) - len(known)) == (6, 1)


def _with(name: str, rows: list[Row | None]) -> dict[str, list[Row | None]]:
    return {name: rows}


@pytest.mark.parametrize(
    ("min_move", "expected"),
    [("0.40", PASSED), ("0.40000001", ("fail", "move_below_min"))],
    ids=["at-the-minimum", "a-quantum-above"],
)
def test_a_move_at_the_minimum_passes(min_move: str, expected: tuple[str, str | None]) -> None:
    """MB-1's largest rise is 0.40000000: at least the minimum passes."""
    setup = setup_definition_from_document(
        move_and_base_document(leader={"move_window": 6, "min_move": min_move})
    )
    assert _outcomes(evaluate(setup=setup), Stage.LEADER)["MB-1"] == expected


@pytest.mark.parametrize(
    ("rows", "expected", "rises"),
    [
        # MB-1 with session 3's close 13.2 and `d`'s 13.6: SMA2 (13.6 + 13.6)/2 equals the close,
        # not strictly above; SMA3 (13.4 + 13.6 + 13.6)/3 = 13.53333333 is below it, and both rise
        # (13.6 above 13.4 and 13.2), so the close alone fails
        (
            [*MB_1[:2], ("14.0", "11.8", "13.2"), *MB_1[3:5], ("14.0", "13.4", "13.6")],
            ("fail", "close_not_above_average"),
            ("1.00000000", "1.00000000"),
        ),
        # MB-1 with `d`'s close 13.8: above SMA2 13.7 and SMA3 13.6; SMA2 rises (13.8 above
        # 13.4), but the earlier SMA3 (13.8 + 13.4 + 13.6)/3 = 13.6 equals the newest
        (
            [*MB_1[:5], ("14.0", "13.4", "13.8")],
            ("fail", "average_not_rising"),
            ("1.00000000", "0.00000000"),
        ),
    ],
    ids=["close-equal-to-an-average", "an-average-equal-to-its-value-a-session-earlier"],
)
def test_the_trend_is_strict(
    rows: list[Row | None], expected: tuple[str, str | None], rises: tuple[str, str]
) -> None:
    """The base, the ATR ratio and the lows still pass: widths 1.0/13.6 and 1.0/13.8, the true
    ranges of sessions 3 to 6 2.2, 1.0, 0.7, 0.6 as MB-1's (session 4's 1.0 from the close 13.2
    too)."""
    snapshot = evaluate(mb_inputs(_with("MB-Z", rows)))
    assert _outcomes(snapshot, Stage.CONSOLIDATION)["MB-Z"] == expected
    values = _values(snapshot, Stage.CONSOLIDATION, "MB-Z")
    assert (values["sma_2_rising_1"], values["sma_3_rising_1"]) == rises


def test_d_s_low_at_the_trigger_is_an_entry_with_no_risk() -> None:
    """MB-1 with `d` (14.0, 14.0, 14.0): the move 14/10 - 1, the base 1.0/14, lows 13.0 < 13.2 <
    14.0, SMA2 13.8 and SMA3 13.66666667 below 14.0 and rising, the true ranges of sessions 5 and 6
    0.7 and 0.4 (ATR2 0.55 over ATR4 4.3/4); the stop 14.0 equals the trigger, a width of 0."""
    snapshot = evaluate(mb_inputs(_with("MB-Z", [*MB_1[:5], ("14.0", "14.0", "14.0")])))
    assert _outcomes(snapshot, Stage.CONSOLIDATION)["MB-Z"] == PASSED
    assert _outcomes(snapshot, Stage.SETUP)["MB-Z"] == ("fail", "stop_width_not_positive")
    assert _values(snapshot, Stage.SETUP, "MB-Z")["stop_width"] == "0.00000000"


SPLIT_RESOLVED = SplitCheck(StageStatus.PASS, None, 0, 0)


def _stage_5(stop_width: str | None, adr: str | None) -> tuple[str, str | None]:
    status, reason = setup_verdict(
        (StageStatus.UNKNOWN, StageStatus.PASS, StageStatus.PASS, StageStatus.UNKNOWN),
        Decimal("0.1"),
        feature_missing=False,
        split=SPLIT_RESOLVED,
        next_session_known=True,
        setup=move_and_base(),
        stop_width=None if stop_width is None else Decimal(stop_width),
        adr=None if adr is None else Decimal(adr),
    )
    return status.value, None if reason is None else reason.value


@pytest.mark.parametrize(
    ("stop_width", "adr", "expected"),
    [
        ("0.05", "0.05", PASSED),
        ("0.050000004", "0.05", PASSED),  # 0.05000000 at eight decimals
        ("0.05000001", "0.05", ("fail", "stop_wider_than_adr")),
        ("0", "0.05", ("fail", "stop_width_not_positive")),
        (None, "0.05", ("unknown", "bars_missing")),
        ("0.04", None, ("unknown", "bars_missing")),
    ],
    ids=["equal", "equal-at-eight-decimals", "a-quantum-wider", "zero", "no-width", "no-adr"],
)
def test_stage_5_compares_the_stop_width_with_the_adr(
    stop_width: str | None, adr: str | None, expected: tuple[str, str | None]
) -> None:
    """At most the ADR passes, at the eight-decimal values; stages 1 and 4 are context, so their
    UNKNOWN changes nothing; the pivot distance 0.1 is never compared."""
    assert _stage_5(stop_width, adr) == expected


def _leader_and_market_document(**sections: Any) -> dict[str, Any]:
    """The document above under `leader_and_market`, without the form's keys."""
    return move_and_base_document(
        **{
            "gates": "leader_and_market",
            "market": MARKET,
            "leader": COUNT_FORM,
            "consolidation": {
                key: value
                for key, value in MOVE_AND_BASE["consolidation"].items()
                if key not in ("higher_low_parts", "trend_windows", "trend_lag")
            },
            "setup": {k: v for k, v in MOVE_AND_BASE["setup"].items() if k not in FORM_SETUP_KEYS},
            "ranking": {"max_rows": 2, "tie_breaker": "instrument_id"},
            **sections,
        }
    )


@pytest.mark.parametrize("key", ["sale_session", "sale_fraction", "trail_window"])
def test_an_exit_key_under_another_form_is_refused_by_name(key: str) -> None:
    """Each of the form's exit keys under `leader_and_market`, refused by the schema and the
    builder; the same document without it passes both."""
    assert _schema_errors(_leader_and_market_document()) == []
    setup = _leader_and_market_document()["definition"]["setup"]
    document = _leader_and_market_document(setup={**setup, key: MOVE_AND_BASE["setup"][key]})
    assert _schema_errors(document) != []
    with pytest.raises(ContractError, match=rf"^setup has unknown keys: {key}$"):
        setup_definition_from_document(document)


def test_a_stop_width_under_another_form_is_refused() -> None:
    other = setup_definition_from_document(_leader_and_market_document())
    with pytest.raises(ContractError, match=r"^a stop width or ADR is compared under the gates"):
        setup_verdict(
            (StageStatus.PASS,) * 4,
            Decimal("0.01"),
            feature_missing=False,
            split=SPLIT_RESOLVED,
            next_session_known=True,
            setup=other,
            market=(StageStatus.PASS, None),
            stop_width=Decimal("0.01"),
        )


def test_a_gap_names_what_it_leaves_unknown() -> None:
    """MB-1 without session 5's bar: the base, its lows and the ADR read it (stage 3 and stage 5
    UNKNOWN); the universe's dollar volume reads `d` alone here, so the stock stays a member.
    MB-1 without session 3's bar: ATR4 (sessions 2 to 6) and SMA3's rise (sessions 3 to 6) read
    it, SMA2's rise (sessions 4 to 6) does not; the volume ratio over 4 sessions is left out,
    never named missing, as it gates nothing."""
    setup = setup_definition_from_document(
        move_and_base_document(universe={**MOVE_AND_BASE["universe"], "dollar_volume_window": 1})
    )
    snapshot = evaluate(
        mb_inputs({"MB-5G": [*MB_1[:4], None, MB_1[5]], "MB-3G": [*MB_1[:2], None, *MB_1[3:]]}),
        setup,
    )
    assert _outcomes(snapshot, Stage.CONSOLIDATION) == {
        "MB-3G": ("unknown", "bars_missing"),
        "MB-5G": ("unknown", "bars_missing"),
    }
    assert {"base_width_3", "higher_lows_3"} <= set(
        _missing(snapshot, Stage.CONSOLIDATION, "MB-5G")
    )
    assert "adr_3" in _missing(snapshot, Stage.SETUP, "MB-5G")
    assert _missing(snapshot, Stage.CONSOLIDATION, "MB-3G") == (
        "atr_4",
        "atr_ratio_2_4",
        "sma_3_rising_1",
    )
    assert "volume_ratio_2_4" not in _values(snapshot, Stage.CONSOLIDATION, "MB-3G")
    assert _values(snapshot, Stage.CONSOLIDATION, "MB-3G")["sma_2_rising_1"] == "1.00000000"


def test_no_next_session_or_no_corporate_action_source_leaves_stage_5_unknown() -> None:
    alone = {"MB-1": STOCKS["MB-1"]}
    without_next = evaluate(replace(mb_inputs(alone), sessions=SESSIONS[:6]))
    assert _outcomes(without_next, Stage.SETUP)["MB-1"] == ("unknown", "next_session_unknown")
    assert "expires_at" in _missing(without_next, Stage.SETUP, "MB-1")
    without_source = evaluate(replace(mb_inputs(alone), corporate_actions=None))
    assert _outcomes(without_source, Stage.SETUP)["MB-1"] == (
        "unknown",
        "corporate_actions_unknown",
    )


def test_a_third_passing_stock_lands_beyond_the_limit_unfrozen() -> None:
    """MB-8 is MB-1 under another id: it ties MB-1 and MB-2 on the ranking return and follows them
    by id, beyond `max_rows` 2, with no frozen setup."""
    snapshot = evaluate(mb_inputs({**STOCKS, "MB-8": [*MB_1]}))
    assert _outcomes(snapshot, Stage.SETUP)["MB-8"] == PASSED
    assert [row.instrument_id for row in snapshot.watchlist] == ["MB-1", "MB-2"]
    assert snapshot.beyond_limit == ("MB-8",)


# --- the result -------------------------------------------------------------------------------


def test_the_result_is_canonical_output_v3_with_the_signal_and_the_gain_ranks() -> None:
    """Only `move_and_base` gives `canonical-output-v3`: v2's document plus, on each row, the
    ranking return and the setup's stop, and the snapshot's gain-rank block, a missing return
    named, never 0. MB-1's median dollar volume is the median of 13.4, 13.6 and 13.9 million."""
    snapshot = evaluate()
    assert output_contract_version(move_and_base()) == "canonical-output-v3"
    document: Any = canonical_result_document(EvaluationResult(snapshot=snapshot, reclaim=None))
    assert document["canonical_output_contract_version"] == "canonical-output-v3"
    watchlist = document["snapshot"]["watchlist"]
    assert watchlist[0] == {
        "rank": 1,
        "instrument_id": "MB-1",
        "sector": None,
        "sector_relative_strength": None,
        "relative_return": None,
        "ranking_return": "0.36274510",
        "base_width": "0.07194245",
        "median_dollar_volume": "13600000.00000000",
        "setup": {
            "setup_id": "momentum_breakout",
            "setup_version": "v1",
            "pivot": "14.00000000",
            "invalidation_boundary": "13.00000000",
            "epsilon": "0.06500000",
            "as_of": "2026-02-09T22:00:00.000000Z",
            "expires_at": "2026-02-10T21:00:00.000000Z",
            "stop": "13.40000000",
        },
    }
    assert watchlist[1]["setup"]["stop"] == "26.80000000"

    def ranked(text: str, rank: int) -> dict[str, Any]:
        return {"return": text, "rank": rank, "missing": []}

    assert document["snapshot"]["gain_ranks"] == {
        "5": {
            "MB-1": ranked("0.36274510", 1),
            "MB-2": ranked("0.36274510", 2),
            "MB-3": ranked("0.24107143", 6),
            "MB-4": ranked("0.36274510", 3),
            "MB-5": ranked("0.32352941", 5),
            "MB-6": ranked("0.33137255", 4),
            "MB-7": {"return": None, "rank": None, "missing": ["return_5"]},
        }
    }


def test_the_form_has_no_stage_6() -> None:
    """Its entry is the next session's daily trigger, so a v3 snapshot is refused by name."""
    snapshot = evaluate()
    with pytest.raises(ContractError, match=r"canonical-output-v3.*has no stage 6"):
        evaluate_reclaim(
            ReclaimInputs(
                snapshot=snapshot,
                sessions=SESSIONS,
                bars=mb_inputs().bars,
                corporate_actions=(),
                feed="hand",
                price_basis=PriceBasis.RAW,
            ),
            as_of=SESSIONS[6].close_at + timedelta(hours=1),
            run=RUN,
        )


def test_the_rows_rank_by_the_ranking_return_before_the_id() -> None:
    """MB-0 is MB-1 with session 1's close 10.3: its rise is still 14.0/10.0 - 1 and it passes
    every step, but its ranking return 13.9/10.3 - 1 = 0.34951456 is below MB-1's and MB-2's
    0.36274510, so it follows both despite its id and lands beyond `max_rows` 2."""
    snapshot = evaluate(mb_inputs({**STOCKS, "MB-0": [("10.4", "10.0", "10.3"), *MB_1[1:]]}))
    assert _outcomes(snapshot, Stage.SETUP)["MB-0"] == PASSED
    assert _values(snapshot, Stage.SETUP, "MB-0")["return_5"] == "0.34951456"
    assert [row.instrument_id for row in snapshot.watchlist] == ["MB-1", "MB-2"]
    assert snapshot.beyond_limit == ("MB-0",)


def test_the_base_s_width_is_checked_before_its_lows() -> None:
    """MB-4 fails its lows (13.0, 12.9, 13.4); with a maximum width of 0.07 its width 1.1/13.9 =
    0.07913669 fails too, and the width, the earlier check, is the reason."""
    consolidation = {**MOVE_AND_BASE["consolidation"], "max_width": "0.07"}
    setup = setup_definition_from_document(move_and_base_document(consolidation=consolidation))
    snapshot = evaluate(mb_inputs({"MB-4": STOCKS["MB-4"]}), setup)
    assert _outcomes(snapshot, Stage.CONSOLIDATION)["MB-4"] == ("fail", "base_too_wide")


def test_the_gate_funnel_takes_a_market_verdict_exactly_with_a_market_step() -> None:
    evaluations = evaluate().evaluations
    with pytest.raises(ContractError, match="exactly when it has a market step"):
        gate_funnel(evaluations, StageStatus.PASS, gates=Gates.MOVE_AND_BASE)
    with pytest.raises(ContractError, match="exactly when it has a market step"):
        gate_funnel(evaluations, None, gates=Gates.LEADER_AND_MARKET)


def test_the_move_form_has_no_leader_cut() -> None:
    with pytest.raises(ContractError, match="move form has no leader cut"):
        evaluate_leaders((), move_and_base())


def test_an_unknown_ranking_return_leaves_stage_5_unknown_never_the_move() -> None:
    """A ranking window of 6 sessions reads 7 closes, one more than the data holds: MB-1's move
    is still known and passes, and stage 5, which needs the ranking key for the row, is UNKNOWN
    with the return named."""
    ranking = {**MOVE_AND_BASE["ranking"], "return_window": 6}
    setup = setup_definition_from_document(move_and_base_document(ranking=ranking))
    snapshot = evaluate(mb_inputs({"MB-1": STOCKS["MB-1"]}), setup)
    assert _outcomes(snapshot, Stage.LEADER)["MB-1"] == PASSED
    assert _outcomes(snapshot, Stage.SETUP)["MB-1"] == ("unknown", "bars_missing")
    assert _missing(snapshot, Stage.SETUP, "MB-1") == ("return_6",)
