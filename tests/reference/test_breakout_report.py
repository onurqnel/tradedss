"""Independent references for `report-v6`, the fact-level report of a `canonical-output-v3` run.

The run is `test_momentum_breakout.py`'s seven stocks under `move_and_base` (`MB-1` to `MB-7`,
`d` the sixth session), whose values that module's docstrings derive by hand from its bars; the
run record around it is hand-written here. The expected texts are those values in decimal-v1
text, the owner's sentences, and these relations: the funnel's counts, no trigger,
stop or other level of the base in either rendering, the layout by the recorded contract
version, the same bytes twice.
"""

import html
import json
from dataclasses import replace
from typing import Any

import pytest
from test_momentum_breakout import AS_OF, MB_1, evaluate, mb_inputs, move_and_base
from test_momentum_breakout import STOCKS as STOCKS_OF_RUN
from test_reporting import (
    CODE_REVISION,
    DATASET,
    FINISHED,
    LOCK_HASH,
    REPLAYER,
    RESULT_HASH,
    STARTED,
)

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_V2_CONTRACT_VERSION,
    CANONICAL_OUTPUT_V3_CONTRACT_VERSION,
    ContractError,
    make_calculation_run_manifest,
)
from swing.calculation.reasons import ReasonCode
from swing.calculation.result import EvaluationResult
from swing.calculation.types import CandidateSnapshot, RunMode
from swing.replay.original import ReplayOutcome, ReplayStatus
from swing.replay.record import (
    RunConfiguration,
    RunExecution,
    RunRecord,
    make_run_record,
    run_configuration_hash,
)
from swing.reporting.model import (
    Provenance,
    RawInput,
    Report,
    build_original_report,
    build_replay_report,
)
from swing.reporting.render import report_html_bytes, report_json_bytes
from swing.reporting.templates import REASON_TEXT

STOCKS = ("MB-1", "MB-2", "MB-3", "MB-4", "MB-5", "MB-6", "MB-7")
PROVENANCE = Provenance(
    raw_inputs={
        name: (RawInput("bar_file", f"bars/{name}.csv", f"{index:02d}" * 32),)
        for index, name in enumerate(STOCKS, start=1)
    },
    finality={},
    finality_stored=False,
    events={},
)


def _record(
    contract_version: str = CANONICAL_OUTPUT_V3_CONTRACT_VERSION,
    setup_id: str = "momentum_breakout",
) -> RunRecord:
    """A run recorded at the seven-stock run's cutoff, without stage 6, as `move_and_base` has
    none; the hashes are placeholders the report only copies."""
    configuration = RunConfiguration(
        snapshot_as_of=AS_OF,
        feed=DATASET.feed,
        benchmark_instrument_id="BM",
        sector_proxies={},
        calendar_hash="11" * 32,
        corporate_actions_hash="22" * 32,
        reclaim=None,
    )
    manifest = make_calculation_run_manifest(
        run_mode=RunMode.ORIGINAL,
        as_of=AS_OF,
        dataset_manifest_hash=DATASET.manifest_hash,
        setup_id=setup_id,
        setup_version="v1",
        setup_definition_hash=move_and_base().definition_hash,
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
        execution=RunExecution(
            calculation_run_id="run-test-0079", started_at=STARTED, finished_at=FINISHED
        ),
        configuration=configuration,
        dataset_manifest=DATASET,
        result_hash=RESULT_HASH,
    )


def _original(snapshot: CandidateSnapshot | None = None, record: RunRecord | None = None) -> Report:
    return build_original_report(
        record=_record() if record is None else record,
        result=EvaluationResult(
            snapshot=evaluate() if snapshot is None else snapshot, reclaim=None
        ),
        setup=move_and_base(),
        provenance=PROVENANCE,
        note=None,
    )


def _replay(snapshot: CandidateSnapshot | None = None, *, with_result: bool = True) -> Report:
    record = _record()
    outcome = ReplayOutcome(
        status=ReplayStatus.REPRODUCED if with_result else ReplayStatus.NON_REPRODUCIBLE,
        record=record,
        result=(
            EvaluationResult(snapshot=evaluate() if snapshot is None else snapshot, reclaim=None)
            if with_result
            else None
        ),
        result_hash=RESULT_HASH if with_result else None,
        problems=() if with_result else ("raw object of MB-1 missing",),
        resolved_inputs=7,
        code_revision_matches=True,
        dependency_lock_matches=True,
        inputs=None,
    )
    return build_replay_report(
        outcome=outcome, setup=move_and_base(), provenance=PROVENANCE, execution=REPLAYER
    )


def _document(report: Report) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(report_json_bytes(report))
    return document


# --- the version and the funnel -----------------------------------------------------------------


@pytest.mark.parametrize("build", [_original, _replay], ids=["original", "replay"])
def test_a_v3_run_reports_report_v6_with_the_funnel_of_its_steps(build: Any) -> None:
    """The funnel: universe 7 of 7; move 7 reached, 5 pass,
    1 fail (MB-3), 1 unknown (MB-7); base 5 reached, 3 pass, 2 fail (MB-4, MB-5); stage 5 3
    reached, 2 pass, 1 fail (MB-6); the sector and accumulation stages context. Both renderings
    show it, as no web view draws this setup's funnel."""
    report = build()
    document = _document(report)
    assert document["report_version"] == "report-v6"
    assert document["funnel"] == {
        "steps": [
            {"step": "universe", "reached": 7, "passed": 7, "failed": 0, "unknown": 0},
            {"step": "move", "reached": 7, "passed": 5, "failed": 1, "unknown": 1},
            {"step": "base", "reached": 5, "passed": 3, "failed": 2, "unknown": 0},
            {"step": "setup", "reached": 3, "passed": 2, "failed": 1, "unknown": 0},
        ],
        "context": ["sector", "accumulation"],
    }
    page = report_html_bytes(report).decode()
    assert (
        "<thead><tr><th>step</th><th>reached</th><th>pass</th><th>fail</th><th>unknown</th></tr>"
        "</thead><tbody><tr><td>universe</td><td>7</td><td>7</td><td>0</td><td>0</td></tr>"
        "<tr><td>move</td><td>7</td><td>5</td><td>1</td><td>1</td></tr>"
        "<tr><td>base</td><td>5</td><td>3</td><td>2</td><td>0</td></tr>"
        "<tr><td>setup</td><td>3</td><td>2</td><td>1</td><td>0</td></tr></tbody>"
    ) in page
    assert "<p>Context stages, read by no step: sector, accumulation</p>" in page


def test_the_layout_follows_the_recorded_contract_never_the_setup_id() -> None:
    """A v3 run recorded under another setup id still gets `report-v6`; a v3 result under a run
    recorded as v1 or v2 is refused by name, as no other layout renders one."""
    renamed = _original(record=_record(setup_id="leader_reclaim"))
    assert _document(renamed)["report_version"] == "report-v6"
    for version in ("canonical-output-v1", CANONICAL_OUTPUT_V2_CONTRACT_VERSION):
        with pytest.raises(ContractError, match="^report-v[25] renders no canonical-output-v3"):
            _original(record=_record(contract_version=version))


def test_a_v6_layout_refuses_a_result_of_another_contract() -> None:
    """A run recorded as v3 whose result is a v2 one is refused by name, never rendered as v6."""
    v2 = replace(evaluate(), canonical_output_contract_version=CANONICAL_OUTPUT_V2_CONTRACT_VERSION)
    with pytest.raises(ContractError, match="^report-v6 renders only a canonical-output-v3"):
        _original(snapshot=v2)


# --- each stock's status and reason ----------------------------------------------------------

PRIOR_FAILED = ("fail", "prior_stage_failed", "An earlier stage failed, so no setup is frozen.")
PASSED = ("pass", None, None)
MISSING_BAR = (
    "unknown",
    "bars_missing",
    "A closed, ready bar this stage needs is missing at the cutoff.",
)
SENTENCES = {
    ReasonCode.MOVE_BELOW_MIN: "The largest rise in the move window is below the setup's minimum.",
    ReasonCode.LOWS_NOT_HIGHER: (
        "A part of the base has its lowest low not above the lowest low of the part before it."
    ),
    ReasonCode.CLOSE_NOT_ABOVE_AVERAGE: (
        "The close is not above one of the setup's simple moving averages."
    ),
    ReasonCode.AVERAGE_NOT_RISING: (
        "A simple moving average is not above its value the setup's lag earlier."
    ),
    ReasonCode.STOP_WIDTH_NOT_POSITIVE: (
        "The cutoff session's low is not below the base's highest high, so the stop width is not "
        "positive."
    ),
    ReasonCode.STOP_WIDER_THAN_ADR: "The stop width is larger than the average daily range.",
}


def _stage_rows(
    document: dict[str, Any],
) -> dict[str, dict[str, tuple[str, str | None, str | None]]]:
    return {
        row["instrument_id"]: {
            stage["stage"]: (stage["status"], stage["reason_code"], stage["reason_text"])
            for stage in row["stages"]
            if stage["stage"] in ("universe", "leader", "consolidation", "setup")
        }
        for row in document["instruments"]
    }


def test_each_stock_shows_its_status_and_the_sentence_of_its_reason() -> None:
    """Each stock's case: MB-1 and MB-2 pass every step; MB-3 fails the move, MB-4 the higher
    lows, MB-5 the close above SMA2, MB-6 the stop width against the ADR; MB-7's gap leaves the
    move and the base unknown and stage 5 unknown apart from a failure."""

    def stock(leader: Any = PASSED, base: Any = PASSED, setup: Any = PASSED) -> Any:
        return {"universe": PASSED, "leader": leader, "consolidation": base, "setup": setup}

    def failed(code: ReasonCode) -> tuple[str, str, str]:
        return ("fail", code.value, SENTENCES[code])

    assert _stage_rows(_document(_original())) == {
        "MB-1": stock(),
        "MB-2": stock(),
        "MB-3": stock(leader=failed(ReasonCode.MOVE_BELOW_MIN), setup=PRIOR_FAILED),
        "MB-4": stock(base=failed(ReasonCode.LOWS_NOT_HIGHER), setup=PRIOR_FAILED),
        "MB-5": stock(base=failed(ReasonCode.CLOSE_NOT_ABOVE_AVERAGE), setup=PRIOR_FAILED),
        "MB-6": stock(setup=failed(ReasonCode.STOP_WIDER_THAN_ADR)),
        "MB-7": stock(
            leader=MISSING_BAR,
            base=MISSING_BAR,
            setup=(
                "unknown",
                "prior_stage_unknown",
                "An earlier stage is unknown, so no setup is frozen.",
            ),
        ),
    }
    page = report_html_bytes(_original()).decode()
    mb_7 = page[page.index("<h3>MB-7</h3>") :]
    assert "<tr><td>leader</td><td>unknown</td><td><code>bars_missing</code>" in mb_7
    mb_3 = page[page.index("<h3>MB-3</h3>") :]
    assert "<tr><td>leader</td><td>fail</td><td><code>move_below_min</code>" in mb_3


@pytest.mark.parametrize(
    ("code", "stocks", "instrument_id"),
    [
        (ReasonCode.MOVE_BELOW_MIN, STOCKS_OF_RUN, "MB-3"),
        (ReasonCode.LOWS_NOT_HIGHER, STOCKS_OF_RUN, "MB-4"),
        (ReasonCode.CLOSE_NOT_ABOVE_AVERAGE, STOCKS_OF_RUN, "MB-5"),
        # the strict-trend case: SMA3 13.6 a session earlier equals the newest
        (ReasonCode.AVERAGE_NOT_RISING, {"MB-Z": [*MB_1[:5], ("14.0", "13.4", "13.8")]}, "MB-Z"),
        # the case of `d`'s low at the base's highest high, a width of 0
        (
            ReasonCode.STOP_WIDTH_NOT_POSITIVE,
            {"MB-Z": [*MB_1[:5], ("14.0", "14.0", "14.0")]},
            "MB-Z",
        ),
        (ReasonCode.STOP_WIDER_THAN_ADR, STOCKS_OF_RUN, "MB-6"),
    ],
    ids=lambda value: value.value if isinstance(value, ReasonCode) else None,
)
def test_every_new_reason_code_renders_the_owner_s_sentence(
    code: ReasonCode, stocks: Any, instrument_id: str
) -> None:
    """Each reason `move_and_base` adds has one fixed sentence, shown beside its code in both
    renderings of the stock it decides."""
    assert REASON_TEXT[code] == SENTENCES[code]
    report = _original(snapshot=evaluate(mb_inputs(stocks)))
    (row,) = (r for r in _document(report)["instruments"] if r["instrument_id"] == instrument_id)
    assert [(s["reason_code"], s["reason_text"]) for s in row["stages"] if s["status"] == "fail"][
        0
    ] == (code.value, SENTENCES[code])
    page = report_html_bytes(report).decode()
    assert f"<code>{code.value}</code><div>{html.escape(SENTENCES[code])}</div>" in page


# --- the values each check compared, and no signal --------------------------------------------


def _stages_of(document: dict[str, Any], instrument_id: str) -> dict[str, dict[str, Any]]:
    (row,) = (r for r in document["candidates"] if r["instrument_id"] == instrument_id)
    return {stage["stage"]: stage for stage in row["stages"]}


def _values(stage: dict[str, Any]) -> dict[str, str]:
    return {cell["name"]: cell["value"] for cell in stage["values"]}


def test_mb_1_shows_the_values_each_check_compared() -> None:
    """MB-1's hand values: the move 14.0/10.0 - 1; the base (14.0 - 13.0)/13.9 wide, ATR2
    1.3/2 over ATR4 4.5/4, its higher lows a flag; the close 13.9 above SMA2 13.75 and SMA3
    13.63333333, each rising; the volume ratio recorded as context. Stage 5 shows its two ratios,
    the stop width 0.6/14 and ADR3, the ranking return and the split check, and no threshold:
    none of its checks under the form compares one. The row ranks by its 5-session return."""
    document = _document(_original())
    stages = _stages_of(document, "MB-1")
    assert _values(stages["leader"]) == {"largest_rise_6": "0.40000000"}
    assert stages["leader"]["thresholds"] == [
        {"name": "min_move", "value": "0.30000000", "unit": "ratio"}
    ]
    assert _values(stages["consolidation"]) == {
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
    (volume,) = (c for c in stages["consolidation"]["values"] if c["name"] == "volume_ratio_2_4")
    assert volume["label"] == "Context, zero weight: not a filter and not a rank."
    assert [c["name"] for c in stages["consolidation"]["values"] if "label" in c] == [
        "volume_ratio_2_4"
    ]
    assert _values(stages["setup"]) == {
        "stop_width": "0.04285714",
        "adr_3": "0.05824317",
        "return_5": "0.36274510",
        "split_resolved": "1.00000000",
        "splits_checked": "0.00000000",
        "splits_before_window": "0.00000000",
    }
    assert stages["setup"]["thresholds"] == []
    (row,) = (r for r in document["candidates"] if r["instrument_id"] == "MB-1")
    assert row["ranking"] == {"ranking_return": "0.36274510"}
    page = report_html_bytes(_original()).decode()
    for line in (
        "largest_rise_6 = 0.40000000 ratio",
        "base_width_3 = 0.07194245 ratio",
        "atr_ratio_2_4 = 0.57777778 ratio",
        "sma_2 = 13.75000000 price",
        "stop_width = 0.04285714 ratio",
        "adr_3 = 0.05824317 ratio",
    ):
        assert f"<div>{line}</div>" in page


def test_the_context_stages_carry_the_label_the_funnel_names() -> None:
    """Under `move_and_base` the sector and accumulation stages are context (the funnel's
    `context`), the move and the base gate: only the first two carry the label, in each stock's
    stages and in the stage counts."""
    document = _document(_original())
    label = "Context, zero weight: not a filter and not a rank."
    stages = _stages_of(document, "MB-1")
    assert {name: stage.get("context") for name, stage in stages.items()} == {
        "universe": None,
        "sector": label,
        "leader": None,
        "consolidation": None,
        "accumulation": label,
        "setup": None,
    }
    assert {name: count.get("context") for name, count in document["stage_counts"].items()} == {
        "universe": None,
        "sector": label,
        "leader": None,
        "consolidation": None,
        "accumulation": label,
        "setup": None,
    }


# MB-1's trigger and stop and MB-2's, which no value the report shows takes (MB-6's
# stop 13.5 would not do: it is MB-5's close and SMA3, both shown)
SIGNAL_TEXTS = (b"14.00000000", b"28.00000000", b"13.40000000", b"26.80000000")


@pytest.mark.parametrize("build", [_original, _replay], ids=["original", "replay"])
def test_neither_rendering_holds_a_trigger_or_a_stop(build: Any) -> None:
    """A byte search over both renderings finds none of the four texts."""
    report = build()
    for rendering in (report_json_bytes(report), report_html_bytes(report)):
        assert [text for text in SIGNAL_TEXTS if text in rendering] == []


# a key named for a level of the frozen setup or a simulated trade; `outcome` names the run's
# headline class (candidates, valid empty, insufficient data, data failure), never a trade's result
FORBIDDEN_KEY_PARTS = (
    "trigger",
    "pivot",
    "stop",
    "entry",
    "exit",
    "risk",
    "invalidation",
    "epsilon",
)
FORBIDDEN_KEYS = frozenset({"result", "fraction", "price", "levels", "reference_levels"})


def _keys(value: Any, path: str = "") -> list[str]:
    if isinstance(value, dict):
        return [
            key
            for name, item in value.items()
            for key in (f"{path}/{name}", *_keys(item, f"{path}/{name}"))
        ]
    if isinstance(value, list):
        return [key for item in value for key in _keys(item, f"{path}[]")]
    return []


@pytest.mark.parametrize("build", [_original, _replay], ids=["original", "replay"])
def test_no_field_of_the_json_is_named_for_a_level_or_a_trade(build: Any) -> None:
    """No key names a trigger, a stop, an entry, an exit or a trade's result, and the one key
    named `outcome` is the run's headline at the top level."""
    document = _document(build())
    keys = _keys(document)
    names = [key.rsplit("/", 1)[1] for key in keys]
    assert [n for n in names if any(part in n for part in FORBIDDEN_KEY_PARTS)] == []
    assert [n for n in names if n in FORBIDDEN_KEYS] == []
    assert [key for key in keys if key.endswith("/outcome")] == ["/outcome"]
    assert document["outcome"]["kind"] == "candidates"


# --- the gain ranks, determinism and escaping ---------------------------------------------------


def test_the_gain_ranks_show_their_recorded_values_and_counts() -> None:
    """Over 5 sessions MB-1, MB-2 and MB-4 13.9/10.2 - 1, ranked 1 to 3 by id;
    MB-6 13.58/10.2 - 1 fourth, MB-5 13.5/10.2 - 1 fifth, MB-3 13.9/11.2 - 1 sixth; MB-7 unknown,
    counted and unranked. Shown in the snapshot's order, by instrument id."""
    report = _original()
    assert _document(report)["gain_ranks"] == [
        {
            "window": 5,
            "ranked": 6,
            "unknown": 1,
            "ranks": [
                {"instrument_id": "MB-1", "value": "0.36274510", "rank": 1},
                {"instrument_id": "MB-2", "value": "0.36274510", "rank": 2},
                {"instrument_id": "MB-3", "value": "0.24107143", "rank": 6},
                {"instrument_id": "MB-4", "value": "0.36274510", "rank": 3},
                {"instrument_id": "MB-5", "value": "0.32352941", "rank": 5},
                {"instrument_id": "MB-6", "value": "0.33137255", "rank": 4},
                {"instrument_id": "MB-7", "value": None, "rank": None},
            ],
        }
    ]
    page = report_html_bytes(report).decode()
    assert "<p>5-session total return: 6 ranked, 1 unknown</p>" in page
    assert "<tr><td>MB-6</td><td>0.33137255</td><td>4</td></tr>" in page
    assert "<tr><td>MB-7</td><td>null</td><td>null</td></tr>" in page


def test_a_replay_with_no_result_leaves_the_funnel_and_the_gain_ranks_unknown() -> None:
    """A data failure produced no ranking: `gain_ranks` is null like `funnel`, never an empty list
    that reads as a run with nothing ranked, and the page draws neither section."""
    failure = _replay(with_result=False)
    document = _document(failure)
    assert (document["outcome"]["kind"], document["funnel"], document["gain_ranks"]) == (
        "data_failure",
        None,
        None,
    )
    page = report_html_bytes(failure).decode()
    assert "Gate funnel" not in page and "Gain ranks" not in page


def test_two_renders_of_one_v3_run_are_byte_identical() -> None:
    for build in (_original, _replay):
        assert report_json_bytes(build()) == report_json_bytes(build())
        assert report_html_bytes(build()) == report_html_bytes(build())


def test_a_name_in_the_gain_ranks_stays_escaped_text() -> None:
    """An instrument id is data: a tag in it reaches the page escaped, never as markup."""
    snapshot = evaluate()
    first = replace(snapshot.gain_ranks[0], instrument_id="MB-<b>1</b>")
    page = report_html_bytes(
        _original(snapshot=replace(snapshot, gain_ranks=(first, *snapshot.gain_ranks[1:])))
    ).decode()
    assert "<td>MB-&lt;b&gt;1&lt;/b&gt;</td>" in page
    assert "<b>" not in page
