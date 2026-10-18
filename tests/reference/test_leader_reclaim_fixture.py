"""Independent references for `fixtures/leader_reclaim/` and the run it gives (issue #42).

The tree is what `scripts/generate_leader_reclaim_fixtures.py` writes (the drift check, as for
the demo). Every expected value below is the hand table of `fixtures/leader_reclaim/README.md`,
derived from the issue's series before the generator existed: design 07's EMA (a linear series
lags (n - 1)/2 steps), design 03's ATR, pivot, band and state machine, the issue's minutes. Cases
3 and 4 evaluate the dataset under the shipped `setups/leader_reclaim_v1.json` through the call
`swing demo` makes, `record_original_run` under the fixed run context (#47), from a raw archive of
the fixture's files, without a database; #48 renders that run's report-v3 the same way.
"""

import csv
import hashlib
import importlib.util
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from conftest import fixed_run_context
from golden_master import LEADER_RECLAIM_RESULT_HASH
from test_cli_demo import LEADER_RECLAIM_MARKET_SECTION, _assert_report_v3_labels
from test_demo_fixture_generator import _tree
from test_evenings_api import _load_script

from swing.calculation.contracts import canonical_json_bytes
from swing.calculation.result import canonical_result_document
from swing.calculation.timebase import canonical_instant_text, parse_instant_text
from swing.infrastructure.archive import RawArchive
from swing.infrastructure.finality import stage6_finality
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.dataset import load_manifest
from swing.replay.original import AttachedRun, record_original_run
from swing.replay.record import ReclaimConfiguration, RunConfiguration
from swing.reporting.model import Provenance, build_original_report
from swing.reporting.render import report_json_bytes

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "leader_reclaim"
SCRIPTS = ROOT / "scripts"
GENERATOR = SCRIPTS / "generate_leader_reclaim_fixtures.py"
SCHEMA_DIR = ROOT / "schemas"
LEADER_RECLAIM_SETUP = ROOT / "setups" / "leader_reclaim_v1.json"
CALENDAR_FILE = ROOT / "calendars" / "nyse-v1.json"
# the README's cutoffs (open point 4)
DAILY_AS_OF = datetime(2026, 8, 13, 20, 20, tzinfo=UTC)
RECLAIM_AS_OF = datetime(2026, 8, 14, 20, 5, tzinfo=UTC)
# the README's masked ids, sorted
INSTRUMENT_IDS = [
    "BENCH",
    "LR-1",
    "LR-2",
    "LR-3",
    "LR-4",
    "LR-5",
    "LR-X",
    "MKT-IDX",
    "MKT-VOL",
    "PROXY-T",
]
MEMBERS = ["LR-1", "LR-2", "LR-3", "LR-4", "LR-5"]
# `manifest_hash` of the shipped fixtures/leader_reclaim/manifest.json, read by shell before this
# pin (worklog 2026-10-15): the dataset's identity, as conftest's `DEMO_MANIFEST_HASH` is the demo's
LEADER_RECLAIM_MANIFEST_HASH = "ef3813aa1a37b6c82f18017ce1f66b0eabadeddae7138fafd5ad036923468be1"


def _load_generator() -> ModuleType:
    """The generator imports the demo generator's writers, a sibling module under scripts/."""
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location("generate_leader_reclaim_fixtures", GENERATOR)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(SCRIPTS))
    return module


# --- case 2: the dataset ------------------------------------------------------------------------


def test_regeneration_reproduces_the_checked_in_tree_byte_for_byte(tmp_path: Path) -> None:
    generator = _load_generator()
    generator.generate(tmp_path / "one")
    generator.generate(tmp_path / "two")
    generated = _tree(tmp_path / "one")
    committed = _tree(FIXTURE_DIR)
    assert sorted(generated) == sorted(committed)
    assert [name for name in committed if generated[name] != committed[name]] == []
    assert _tree(tmp_path / "two") == generated


def test_the_manifest_validates_and_lists_the_market_ids_among_its_masked_instruments() -> None:
    """Issue #42 case 2: the manifest passes its schema and the contract, which recomputes the
    pinned hash; every input's bytes and both data-only files hash to the declared values
    (`hashlib`); the ten ids are the README's masked names, none a ticker (design 07's QQQ and VIX
    are the market roles `MKT-IDX` and `MKT-VOL`), and the market ids are among them."""
    loaded = load_manifest(FIXTURE_DIR / "manifest.json", schema_dir=SCHEMA_DIR)
    manifest = loaded.manifest
    assert manifest.manifest_hash == LEADER_RECLAIM_MANIFEST_HASH
    assert (manifest.dataset_id, manifest.dataset_version, manifest.feed) == (
        "leader_reclaim",
        "1",
        "fixture",
    )
    assert (manifest.coverage_start, manifest.coverage_end) == (
        date(2025, 8, 15),
        date(2026, 8, 14),
    )
    assert sorted(manifest.instrument_ids) == INSTRUMENT_IDS
    for item in manifest.inputs:
        data = (FIXTURE_DIR / item.input_ref).read_bytes()
        assert hashlib.sha256(data).hexdigest() == item.content_hash, item.input_ref
    document = json.loads((FIXTURE_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert document["manifest_hash"] == LEADER_RECLAIM_MANIFEST_HASH
    for item in document["fixture"]["data_only_files"]:
        data = (FIXTURE_DIR / item["input_ref"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == item["content_hash"], item["input_ref"]
    defaults = loaded.run_defaults
    assert (defaults.index_instrument_id, defaults.volatility_instrument_id) == (
        "MKT-IDX",
        "MKT-VOL",
    )
    assert {"MKT-IDX", "MKT-VOL"} <= set(manifest.instrument_ids)
    assert (defaults.benchmark_instrument_id, dict(defaults.sector_proxies)) == (
        "BENCH",
        {"T": "PROXY-T"},
    )
    assert (defaults.snapshot_as_of, defaults.reclaim_as_of) == (DAILY_AS_OF, RECLAIM_AS_OF)


# the README's receipt rule: a bar is received 5 s and ready 60 s after its interval end, and
# `MKT-VOL`'s daily bars 15 min 5 s and 16 min after the close (a VIX close is published about
# 16:15 ET)
RECEIPT_OFFSETS = (5, 60)
VOLATILITY_RECEIPT_OFFSETS = (905, 960)


def _seconds_after(end: str, instant: str) -> int:
    return (parse_instant_text(instant) - parse_instant_text(end)) // timedelta(seconds=1)


def test_every_bar_row_follows_the_receipt_rule_and_none_is_ready_after_its_object() -> None:
    """Issue #42 open point 4 and design 02's point-in-time rules, on the CSVs alone: every row of
    the 29 ordinary bar files sits 5 s and 60 s after its interval end and every row of the three
    `MKT-VOL` daily files 905 s and 960 s (the manifest's `receipt_rule` integers name the common
    case); each input's receipt in `fixture.inputs` is its last row's `ready_at`, so no row is
    received or ready after its raw object; every daily input is ready by the daily cutoff and
    every minute input by the stage-6 one."""
    document = json.loads((FIXTURE_DIR / "manifest.json").read_text(encoding="utf-8"))
    fixture = document["fixture"]
    rule = fixture["receipt_rule"]
    assert (
        rule["received_after_interval_end_seconds"],
        rule["ready_after_interval_end_seconds"],
    ) == RECEIPT_OFFSETS
    cutoffs = {"daily": DAILY_AS_OF, "minute": RECLAIM_AS_OF}
    seen: dict[tuple[int, int], int] = {}
    for item in document["inputs"]:
        if item["input_kind"] != "bar_file":
            continue
        ref = item["input_ref"]
        with (FIXTURE_DIR / ref).open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        offsets = {
            (
                _seconds_after(r["interval_end"], r["received_at"]),
                _seconds_after(r["interval_end"], r["ready_at"]),
            )
            for r in rows
        }
        volatility = ref.startswith("bars/daily/MKT-VOL.")
        expected = VOLATILITY_RECEIPT_OFFSETS if volatility else RECEIPT_OFFSETS
        assert offsets == {expected}, ref
        seen[expected] = seen.get(expected, 0) + 1
        last_ready = max(parse_instant_text(r["ready_at"]) for r in rows)
        receipt = fixture["inputs"][ref]
        assert receipt["received_at"] == receipt["ready_at"] == canonical_instant_text(last_ready)
        assert last_ready <= cutoffs[ref.split("/")[1]], ref
    assert seen == {RECEIPT_OFFSETS: 29, VOLATILITY_RECEIPT_OFFSETS: 3}


# --- cases 3 and 4: the original run, through the call `swing demo` makes -------------------------


def _attached_run(as_of: datetime, archive_root: Path) -> AttachedRun:
    """The fixture's original run under the shipped file at the daily cutoff `as_of`, recorded in
    one call under the fixed run context from the README's ids, the archive holding every input,
    the calendar and the corporate-action file, as `swing demo` stores them."""
    setup = load_setup_file(LEADER_RECLAIM_SETUP, schema_dir=SCHEMA_DIR)
    manifest = load_manifest(FIXTURE_DIR / "manifest.json", schema_dir=SCHEMA_DIR).manifest
    archive = RawArchive(archive_root)
    for item in manifest.inputs:
        archive.store((FIXTURE_DIR / item.input_ref).read_bytes())
    calendar = CALENDAR_FILE.read_bytes()
    actions = (FIXTURE_DIR / "corporate_actions.csv").read_bytes()
    archive.store(calendar)
    archive.store(actions)
    attached, _ = record_original_run(
        configuration=RunConfiguration(
            snapshot_as_of=as_of,
            feed="fixture",
            benchmark_instrument_id="BENCH",
            sector_proxies={"T": "PROXY-T"},
            calendar_hash=hashlib.sha256(calendar).hexdigest(),
            corporate_actions_hash=hashlib.sha256(actions).hexdigest(),
            reclaim=ReclaimConfiguration(),
            index_instrument_id="MKT-IDX",
            volatility_instrument_id="MKT-VOL",
        ),
        dataset_manifest=manifest,
        as_of=RECLAIM_AS_OF,
        setup=setup,
        calendar_version="nyse-v1",
        context=fixed_run_context(),
        read_object=archive.read,
    )
    return attached


def _original_run(as_of: datetime, archive_root: Path) -> dict[str, Any]:
    """The canonical result document of the run `_attached_run` records at `as_of`."""
    return canonical_result_document(_attached_run(as_of, archive_root).result)


@pytest.fixture(scope="module")
def attached(tmp_path_factory: pytest.TempPathFactory) -> AttachedRun:
    """The original run at the README's daily cutoff (`fixture.cutoff.suggested_as_of`)."""
    return _attached_run(DAILY_AS_OF, tmp_path_factory.mktemp("archive"))


@pytest.fixture(scope="module")
def result(attached: AttachedRun) -> dict[str, Any]:
    """The canonical result document of the original run at the README's daily cutoff."""
    return canonical_result_document(attached.result)


def test_the_offline_document_is_the_pinned_end_to_end_result(result: dict[str, Any]) -> None:
    """Issue #42 follow-up C1: the offline original run writes the bytes `swing demo` stores, so
    its sha256 is `LEADER_RECLAIM_RESULT_HASH`, the engine-produced regression pin (never an
    independent derivation; the hand values are the other tests')."""
    assert hashlib.sha256(canonical_json_bytes(result)).hexdigest() == LEADER_RECLAIM_RESULT_HASH


def _evaluation(result: dict[str, Any], stage: str, instrument_id: str) -> dict[str, Any]:
    matches: list[dict[str, Any]] = [
        e
        for e in result["snapshot"]["evaluations"]
        if (e["stage"], e["instrument_id"]) == (stage, instrument_id)
    ]
    [found] = matches
    return found


def _values(evaluation: dict[str, Any], *names: str) -> dict[str, str]:
    return {name: evaluation["values"][name]["value"] for name in names}


def _outcome(evaluation: dict[str, Any]) -> tuple[str, str | None]:
    return evaluation["status"], evaluation["reason_code"]


def test_the_universe_admits_the_five_nasdaq_100_stocks_and_ranks_nothing_else(
    result: dict[str, Any],
) -> None:
    """Issue #42 case 3: the four `etf` rows fail on their type and `LR-X`, the strongest stock
    but bound to no index, on the membership; only the five members reach a later stage."""
    assert result["canonical_output_contract_version"] == "canonical-output-v2"
    universe = {
        e["instrument_id"]: _outcome(e)
        for e in result["snapshot"]["evaluations"]
        if e["stage"] == "universe"
    }
    excluded = ("fail", "universe_instrument_type_excluded")
    assert universe == {
        "BENCH": excluded,
        "MKT-IDX": excluded,
        "MKT-VOL": excluded,
        "PROXY-T": excluded,
        "LR-X": ("fail", "universe_not_index_member"),
        **{member: ("pass", None) for member in MEMBERS},
    }
    later = {
        e["instrument_id"] for e in result["snapshot"]["evaluations"] if e["stage"] != "universe"
    }
    assert later == set(MEMBERS)


def test_sector_t_fails_on_a_relative_strength_of_zero_as_context(result: dict[str, Any]) -> None:
    """Issue #42 case 3: `BENCH` and `PROXY-T` are flat, so RS20 is 0, not above the reference 0;
    breadth is 4 of 5 (`LR-2` closes 317.90 below its SMA50 323.878); every member's stage 1 is
    context FAIL `sector_not_selected`."""
    [sector] = result["snapshot"]["sectors"]
    assert (sector["sector"], sector["proxy_instrument_id"]) == ("T", "PROXY-T")
    assert (sector["status"], sector["reason_code"], sector["selected"]) == (
        "fail",
        "sector_rs_not_positive",
        False,
    )
    assert (sector["relative_strength"], sector["breadth"]) == ("0.00000000", "0.80000000")
    assert (sector["member_count"], sector["above_count"]) == (5, 4)
    for member in MEMBERS:
        assert _outcome(_evaluation(result, "sector", member)) == ("fail", "sector_not_selected")


def test_the_leader_cut_keeps_three_and_the_ema_leg_drops_lr_2(result: dict[str, Any]) -> None:
    """Issue #42 case 3: relative R60 against a flat proxy, ranked before the EMA50 leg; `LR-2`
    fails the leg at position 2 and `LR-4` is not promoted over it."""
    expected = {
        "LR-1": ("0.30000000", "1.00000000", "101.17647059", ("pass", None)),
        "LR-2": ("0.10000000", "2.00000000", "323.28039216", ("fail", "trend_close_not_above_ema")),
        "LR-3": ("0.05000000", "3.00000000", "100.19607843", ("pass", None)),
        "LR-4": ("0.04000000", "4.00000000", "100.15686275", ("fail", "leader_below_cut")),
    }
    for member, (relative, rank, ema, outcome) in expected.items():
        evaluation = _evaluation(result, "leader", member)
        assert _values(evaluation, "relative_return_60", "leader_rank", "ema_50") == {
            "relative_return_60": relative,
            "leader_rank": rank,
            "ema_50": ema,
        }, member
        assert _outcome(evaluation) == outcome, member
    lr_5 = _evaluation(result, "leader", "LR-5")
    assert _values(lr_5, "relative_return_60")["relative_return_60"] == "0.02000000"
    assert _outcome(lr_5) == ("fail", "leader_below_cut")


def test_stage_5_passes_lr_1_and_lr_3_on_the_market_gate_with_their_frozen_levels(
    result: dict[str, Any],
) -> None:
    """Issue #42 case 3: the market passes on 649 above 624.50 and 15.50 below 17; `LR-1` and
    `LR-3` pass with the README's pivot, boundary, ATR20 and epsilon although `LR-1`'s stages 1
    and 3 are context FAIL; the three stage-2 failures fail on the prior stage."""
    market = {
        "market_index_close": "649.00000000",
        "market_index_ema_50": "624.50000000",
        "volatility_close": "15.50000000",
    }
    levels = {
        "LR-1": ("131.00000000", "99.00000000", "3.45000000", "0.34500000"),
        "LR-3": ("106.00000000", "99.00000000", "2.20000000", "0.22000000"),
    }
    for member, (pivot, boundary, atr, epsilon) in levels.items():
        evaluation = _evaluation(result, "setup", member)
        assert _outcome(evaluation) == ("pass", None), member
        names = ("pivot", "invalidation_boundary", "atr_20", "epsilon", *market)
        assert _values(evaluation, *names) == {
            "pivot": pivot,
            "invalidation_boundary": boundary,
            "atr_20": atr,
            "epsilon": epsilon,
            **market,
        }, member
        assert evaluation["thresholds"]["max_volatility_close"]["value"] == "17.00000000"
    lr_1 = _evaluation(result, "setup", "LR-1")
    assert _values(lr_1, "pivot_distance") == {"pivot_distance": "0.00763359"}
    consolidation = _evaluation(result, "consolidation", "LR-1")
    assert _outcome(consolidation) == ("fail", "base_too_wide")
    assert _values(consolidation, "base_width_20") == {"base_width_20": "0.24615385"}
    for member in ("LR-2", "LR-4", "LR-5"):
        assert _outcome(_evaluation(result, "setup", member)) == ("fail", "prior_stage_failed")


def test_the_watchlist_is_lr_1_then_lr_3_with_lr_1_s_context(result: dict[str, Any]) -> None:
    """Issue #42 case 3: relative return descending, the frozen pivot, boundary and epsilon,
    expiring at the next close; `LR-1`'s block carries the README's EMA9 distance and RVOL50."""
    rows = result["snapshot"]["watchlist"]
    assert [(row["rank"], row["instrument_id"], row["relative_return"]) for row in rows] == [
        (1, "LR-1", "0.30000000"),
        (2, "LR-3", "0.05000000"),
    ]
    frozen = [
        (
            row["setup"]["pivot"],
            row["setup"]["invalidation_boundary"],
            row["setup"]["epsilon"],
            row["setup"]["expires_at"],
        )
        for row in rows
    ]
    assert frozen == [
        ("131.00000000", "99.00000000", "0.34500000", "2026-08-14T20:00:00.000000Z"),
        ("106.00000000", "99.00000000", "0.22000000", "2026-08-14T20:00:00.000000Z"),
    ]
    block = rows[0]["context"]
    assert block["distance_to_ema_9"]["value"] == "0.22641509"
    assert block["relative_volume_50"]["value"] == "3.00000000"


def test_stage_6_reclaims_lr_1_once_and_lets_lr_3_expire(result: dict[str, Any]) -> None:
    """Issue #42 case 4: `LR-1` goes above (131.50), lost (130.50) and reclaimed (131.40) in the
    first three intervals, one event at 15:00Z, beside it the session low through the trigger
    (130.20; interval 4's 129.00 comes later), `d`'s low 128 and the VWAP 15,717,000 / 120,000;
    `LR-3` never closes above 106.22 and expires with the session."""
    reclaim = result["reclaim"]
    assert (reclaim["as_of"], reclaim["session_date"]) == (
        "2026-08-14T20:05:00.000000Z",
        "2026-08-14",
    )
    rows = {row["instrument_id"]: row for row in reclaim["evaluations"]}
    lr_1 = rows["LR-1"]
    assert (lr_1["state"], lr_1["status"], lr_1["reason_code"]) == ("reclaimed", "pass", None)
    assert [(bar["close"], bar["state"]) for bar in lr_1["bars"]] == [
        ("131.50000000", "above"),
        ("130.50000000", "lost"),
        ("131.40000000", "reclaimed"),
    ]
    [event] = lr_1["events"]
    assert (event["interval_start"], event["event_time"], event["close"]) == (
        "2026-08-14T14:30:00.000000Z",
        "2026-08-14T15:00:00.000000Z",
        "131.40000000",
    )
    assert event["reference_levels"] == {
        "session_low_to_signal": "130.20000000",
        "previous_session_low": "128.00000000",
        "session_vwap_to_signal": "130.97500000",
        "missing": [],
    }
    lr_3 = rows["LR-3"]
    assert (lr_3["state"], lr_3["status"], lr_3["reason_code"], lr_3["events"]) == (
        "expired",
        "fail",
        "session_ended",
        [],
    )
    assert lr_3["intervals"] == {"expected": 13, "available": 13}
    assert [bar["close"] for bar in lr_3["bars"]] == ["105.00000000"] * 13


# --- #48: that run's report-v3, offline ----------------------------------------------------------


def _report_document(attached: AttachedRun) -> dict[str, Any]:
    """The run's report.json through the report builder with no stored event view and the
    stage-6 finality derived as `swing replay` derives it (#48)."""
    reclaim = attached.result.reclaim
    report = build_original_report(
        record=attached.record,
        result=attached.result,
        setup=attached.setup,
        provenance=Provenance(
            raw_inputs={},
            finality={
                e.instrument_id: stage6_finality(e.state, e.status, e.reason_code)
                for e in (() if reclaim is None else reclaim.evaluations)
            },
            finality_stored=False,
            events={},
        ),
        note=None,
    )
    document: dict[str, Any] = json.loads(report_json_bytes(report))
    return document


def test_the_offline_report_v3_shows_the_readme_s_market_section_and_labels(
    attached: AttachedRun,
) -> None:
    """Issue #48: the original run through the report builder with no stored event view and the
    stage-6 finality derived as `swing replay` derives it, so CI checks report-v3 against the real
    engine. The market section is the README's, typed by hand in `test_cli_demo.py`, whose
    PostgreSQL case checks the demo's and the replay's report against it; the labels are as
    `_assert_report_v3_labels` reads them, in stage 5 the reference label on `max_pivot_distance`
    alone and the context label on `pivot_distance`."""
    assert attached.result.reclaim is not None
    document = _report_document(attached)
    assert document["report_version"] == "report-v5"
    assert [row["instrument_id"] for row in document["candidates"]] == ["LR-1", "LR-3"]
    assert document["market"] == LEADER_RECLAIM_MARKET_SECTION
    for row in document["candidates"]:
        _assert_report_v3_labels(row["stages"], watchlisted=True)
    for row in document["instruments"]:
        _assert_report_v3_labels(row["stages"], watchlisted=False)


# --- open point 4: the daily cutoff against MKT-VOL's readiness --------------------------------

# `MKT-VOL`'s `d` bar is ready 16 min after the close (README "Sessions, cutoffs and receipt")
VOLATILITY_READY_AT = datetime(2026, 8, 13, 20, 16, tzinfo=UTC)


def test_the_cutoff_holds_by_four_minutes_over_mkt_vol_s_readiness(tmp_path: Path) -> None:
    """Issue #42 open point 4: one second before `MKT-VOL`'s `d` bar is ready the volatility leg
    has no value, so `LR-1` and `LR-3` are stage-5 UNKNOWN `bars_missing` naming `volatility_close`,
    the three stage-2 failures stay FAIL (a known failure wins), the watchlist is empty and stage 6
    has no row; at 20:16:00Z exactly (`ready_at <= as_of`) the run is the README's, so the 20:20Z
    cutoff holds by a margin of four minutes, not by accident."""
    before = _original_run(VOLATILITY_READY_AT - timedelta(seconds=1), tmp_path / "before")
    stage_5 = {
        e["instrument_id"]: _outcome(e)
        for e in before["snapshot"]["evaluations"]
        if e["stage"] == "setup"
    }
    assert stage_5 == {
        "LR-1": ("unknown", "bars_missing"),
        "LR-3": ("unknown", "bars_missing"),
        **{member: ("fail", "prior_stage_failed") for member in ("LR-2", "LR-4", "LR-5")},
    }
    for member in ("LR-1", "LR-3"):
        assert _evaluation(before, "setup", member)["missing"] == ["volatility_close"], member
    assert (before["snapshot"]["watchlist"], before["reclaim"]["evaluations"]) == ([], [])
    at = _original_run(VOLATILITY_READY_AT, tmp_path / "at")
    assert [row["instrument_id"] for row in at["snapshot"]["watchlist"]] == ["LR-1", "LR-3"]
    assert [(row["instrument_id"], row["state"]) for row in at["reclaim"]["evaluations"]] == [
        ("LR-1", "reclaimed"),
        ("LR-3", "expired"),
    ]


# --- #54: the gate funnel of report-v4, offline -----------------------------------------------

# the two market reasons of design 07's legs, typed by hand
MARKET_REASONS = {"market_index_not_above_ema", "market_volatility_not_below_max"}
# The README's table as the funnel's counts: the six stocks reach the universe, where LR-1 to LR-5
# pass and LR-X fails, and the four etf rows, which the setup's types exclude, reach no step (#58);
# of the five, LR-1 and LR-3 lead (LR-2's close is not above its EMA50, LR-4 and LR-5 fall below
# the cut of 3); stages 1, 3 and 4 are context.
UNIVERSE_AND_LEADER_STEPS = [
    {"step": "universe", "reached": 6, "passed": 5, "failed": 1, "unknown": 0},
    {"step": "leader", "reached": 5, "passed": 2, "failed": 3, "unknown": 0},
]
FUNNEL_CONTEXT = ["sector", "consolidation", "accumulation"]


def _market_reason_rows(document: dict[str, Any]) -> list[str]:
    """The instruments whose stage 5 carries a market reason, as the report lists them."""
    return [
        row["instrument_id"]
        for row in document["instruments"]
        for cell in row["stages"]
        if cell["stage"] == "setup" and cell["reason_code"] in MARKET_REASONS
    ]


def test_the_offline_report_v4_s_funnel_is_the_readme_s(attached: AttachedRun) -> None:
    """Issue #54: both market legs pass (the README's Market line), so the market step passes
    LR-1 and LR-3, and both pass stage 5 (the watchlist). No stage-5 row carries a market reason,
    as many as the market step failed."""
    document = _report_document(attached)
    assert document["report_version"] == "report-v5"
    assert document["funnel"] == {
        "steps": [
            *UNIVERSE_AND_LEADER_STEPS,
            {"step": "market", "reached": 2, "passed": 2, "failed": 0, "unknown": 0},
            {"step": "setup", "reached": 2, "passed": 2, "failed": 0, "unknown": 0},
        ],
        "context": FUNNEL_CONTEXT,
    }
    assert _market_reason_rows(document) == []


def test_an_unknown_volatility_leg_leaves_both_leaders_unknown_at_the_market_step(
    tmp_path: Path,
) -> None:
    """Issue #54 with open point 4's cutoff, one second before `MKT-VOL`'s `d` bar is ready: the
    run's verdict is UNKNOWN, so the market step leaves LR-1 and LR-3 unknown, counted apart from
    a fail, and nothing reaches the setup step; their stage 5 is `bars_missing`, no market
    reason, as many as the market step failed (none)."""
    document = _report_document(_attached_run(VOLATILITY_READY_AT - timedelta(seconds=1), tmp_path))
    assert document["funnel"] == {
        "steps": [
            *UNIVERSE_AND_LEADER_STEPS,
            {"step": "market", "reached": 2, "passed": 0, "failed": 0, "unknown": 2},
            {"step": "setup", "reached": 0, "passed": 0, "failed": 0, "unknown": 0},
        ],
        "context": FUNNEL_CONTEXT,
    }
    assert _market_reason_rows(document) == []


def test_a_closed_market_fails_both_leaders_as_many_as_carry_its_reason(tmp_path: Path) -> None:
    """Issue #54 on the browser tests' market-closed set (`scripts/make_evening_test_sets.py`:
    MKT-IDX closing at 600 on `d`, below its EMA50 622.57843137): the market step fails LR-1 and
    LR-3 and nothing reaches the setup step, and both carry the index's reason in stage 5, as many
    as the market step failed. The relation holds on this fixture, where no member is unknown at
    the leader stage; a leader-stage unknown carries a closed market's reason too, without
    reaching the market step (D in `test_gate_funnel.py`)."""
    _load_script().write_sets(tmp_path)
    document = json.loads((tmp_path / "3-market-closed" / "report.json").read_bytes())
    assert document["funnel"] == {
        "steps": [
            *UNIVERSE_AND_LEADER_STEPS,
            {"step": "market", "reached": 2, "passed": 0, "failed": 2, "unknown": 0},
            {"step": "setup", "reached": 0, "passed": 0, "failed": 0, "unknown": 0},
        ],
        "context": FUNNEL_CONTEXT,
    }
    assert _market_reason_rows(document) == ["LR-1", "LR-3"]


# --- #55: each market leg's own verdict in report-v5, offline -----------------------------------

# Each evening set's (index leg, volatility leg), typed by hand: the README's market lines
# (649 > 624.50, 15.50 < 17), the market-closed set's index (600 is not above 622.57843137, the
# script's docstring) and the data shortage's volatility bar, not ready one second before 20:16Z
# (open point 4 above), beside the README's index.
MARKET_LEGS = {
    "4-candidates": ("pass", "pass"),
    "3-market-closed": ("fail", "pass"),
    "2-data-shortage": ("pass", "unknown"),
}


def test_report_v5_serves_each_market_leg_s_own_verdict(tmp_path: Path) -> None:
    """Issue #55 (owner D1, open points 2 and 3): on the browser tests' three evening sets the
    engine's verdict of each leg, both legs, reaches report.json as the leg's `status` and
    report.html as a status column of the legs table; on the market-closed set the volatility leg
    holds although the index closes the gate."""
    _load_script().write_sets(tmp_path)
    for name, (index, volatility) in MARKET_LEGS.items():
        document = json.loads((tmp_path / name / "report.json").read_bytes())
        market = document["market"]
        assert (
            document["report_version"],
            market["index"]["status"],
            market["volatility"]["status"],
        ) == ("report-v5", index, volatility), name
        page = (tmp_path / name / "report.html").read_text(encoding="utf-8")
        assert "<th>missing</th><th>status</th></tr>" in page, name
        for leg, status in (("index", index), ("volatility", volatility)):
            row = page.split(f"<tr><td>{leg}</td>")[1].split("</tr>")[0]
            assert row.endswith(f"<td>{status}</td>"), (name, leg)
