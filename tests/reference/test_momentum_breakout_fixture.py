"""Independent references for `fixtures/momentum_breakout/` and the run it gives.

The tree is what `scripts/generate_momentum_breakout_fixtures.py` writes (the drift check, as for
the other datasets). Every expected value below is the hand table of
`fixtures/momentum_breakout/README.md`, derived from its series and design 08 before the generator
existed and re-checked with plain `Decimal` under decimal-v1 and no project code. The run
evaluates the dataset under the shipped `setups/momentum_breakout_v1.json` through the call
`swing demo` makes, `record_original_run` under the fixed run context, daily-only, from a raw
archive of the fixture's files, without a database.
"""

import csv
import hashlib
import importlib.util
import json
import re
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from conftest import fixed_run_context
from golden_master import MOMENTUM_BREAKOUT_RESULT_HASH
from test_demo_fixture_generator import _tree

from swing.calculation.contracts import canonical_json_bytes
from swing.calculation.result import canonical_result_document
from swing.calculation.session_calendar import session_windows
from swing.calculation.timebase import canonical_instant_text, parse_instant_text
from swing.infrastructure.archive import RawArchive
from swing.infrastructure.calendars import load_calendar_file
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.dataset import load_manifest
from swing.replay.original import AttachedRun, record_original_run
from swing.replay.record import RunConfiguration

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "fixtures" / "momentum_breakout"
SCRIPTS = ROOT / "scripts"
GENERATOR = SCRIPTS / "generate_momentum_breakout_fixtures.py"
SCHEMA_DIR = ROOT / "schemas"
MOMENTUM_BREAKOUT_SETUP = ROOT / "setups" / "momentum_breakout_v1.json"
CALENDAR_FILE = ROOT / "calendars" / "nyse-v1.json"
# the README's cutoffs ("Sessions, cutoffs and receipt")
DAILY_AS_OF = datetime(2026, 8, 27, 20, 5, tzinfo=UTC)
RECLAIM_AS_OF = datetime(2026, 8, 28, 20, 5, tzinfo=UTC)
STOCKS = ["MB-1", "MB-2", "MB-3", "MB-4", "MB-5", "MB-6", "MB-7", "MB-X"]
MEMBERS = STOCKS[:7]
INSTRUMENT_IDS = ["BENCH", *STOCKS, "PROXY-T"]
# the masked names: the benchmark and the proxy of the other datasets, MB-<digit> or MB-X
MASKED = re.compile(r"MB-[1-9X]|BENCH|PROXY-T")


def _load_generator() -> ModuleType:
    """The generator imports the demo generator's writers, a sibling module under scripts/."""
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location(
            "generate_momentum_breakout_fixtures", GENERATOR
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(SCRIPTS))
    return module


def test_regeneration_reproduces_the_checked_in_tree_byte_for_byte(tmp_path: Path) -> None:
    generator = _load_generator()
    generator.generate(tmp_path / "one")
    generator.generate(tmp_path / "two")
    generated = _tree(tmp_path / "one")
    committed = _tree(FIXTURE_DIR)
    assert sorted(generated) == sorted(committed)
    assert [name for name in committed if generated[name] != committed[name]] == []
    assert _tree(tmp_path / "two") == generated


def test_the_manifest_validates_and_lists_only_masked_ids() -> None:
    """The ten ids are the README's, each of the masked pattern; every input and data-only file
    hashes to its declared value; the run defaults name the benchmark, the proxy and the two
    cutoffs, and no market instruments."""
    loaded = load_manifest(FIXTURE_DIR / "manifest.json", schema_dir=SCHEMA_DIR)
    manifest = loaded.manifest
    assert (manifest.dataset_id, manifest.dataset_version, manifest.feed) == (
        "momentum_breakout",
        "1",
        "fixture",
    )
    assert (manifest.coverage_start, manifest.coverage_end) == (
        date(2025, 8, 15),
        date(2026, 8, 28),
    )
    assert sorted(manifest.instrument_ids) == INSTRUMENT_IDS
    assert all(MASKED.fullmatch(instrument_id) for instrument_id in manifest.instrument_ids)
    for item in manifest.inputs:
        data = (FIXTURE_DIR / item.input_ref).read_bytes()
        assert hashlib.sha256(data).hexdigest() == item.content_hash, item.input_ref
    document = json.loads((FIXTURE_DIR / "manifest.json").read_text(encoding="utf-8"))
    for item in document["fixture"]["data_only_files"]:
        data = (FIXTURE_DIR / item["input_ref"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == item["content_hash"], item["input_ref"]
    symbols = {
        row["instrument_id"]: row["symbol"]
        for row in csv.DictReader(
            (FIXTURE_DIR / "instruments" / "identifier_history.csv").open(encoding="utf-8")
        )
    }
    assert symbols == {**{i: i for i in INSTRUMENT_IDS}, "BENCH": "BNCH"}
    defaults = loaded.run_defaults
    assert (defaults.index_instrument_id, defaults.volatility_instrument_id) == (None, None)
    assert (defaults.benchmark_instrument_id, dict(defaults.sector_proxies)) == (
        "BENCH",
        {"T": "PROXY-T"},
    )
    assert (defaults.snapshot_as_of, defaults.reclaim_as_of) == (DAILY_AS_OF, RECLAIM_AS_OF)


def test_the_sessions_are_nyse_v1_s_and_every_daily_bar_spans_one() -> None:
    """sessions.csv lists exactly nyse-v1's 261 sessions of the coverage; every daily bar spans
    one of the first 260, `d` 2026-08-27 the last, and 2026-08-28 has none; MB-7 alone lacks
    2026-07-16."""
    calendar = load_calendar_file(CALENDAR_FILE, schema_dir=SCHEMA_DIR)
    windows = session_windows(calendar, date(2025, 8, 15), date(2026, 8, 28))
    with (FIXTURE_DIR / "sessions.csv").open(encoding="utf-8", newline="") as handle:
        listed = [
            (date.fromisoformat(r["session_date"]), r["open_at"], r["close_at"])
            for r in csv.DictReader(handle)
        ]
    expected = [
        (w.session_date, canonical_instant_text(w.open_at), canonical_instant_text(w.close_at))
        for w in windows
    ]
    assert [(day, parse_instant_text(o), parse_instant_text(c)) for day, o, c in listed] == [
        (day, parse_instant_text(o), parse_instant_text(c)) for day, o, c in expected
    ]
    assert len(listed) == 261
    spans = {(w.open_at, w.close_at) for w in windows[:260]}
    for path in sorted((FIXTURE_DIR / "bars" / "daily").glob("*.csv")):
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        bars = {
            (parse_instant_text(r["interval_start"]), parse_instant_text(r["interval_end"]))
            for r in rows
        }
        assert bars <= spans, path.name
        missing = spans - bars
        if path.name.startswith("MB-7."):
            assert missing == {(windows[229].open_at, windows[229].close_at)}, path.name
            assert windows[229].session_date == date(2026, 7, 16)
        else:
            assert missing == set(), path.name
    assert windows[259].session_date == date(2026, 8, 27)


def test_every_bar_row_follows_the_receipt_rule_and_none_is_ready_after_the_cutoff() -> None:
    """Each of the 30 daily files' rows is received 5 s and ready 60 s after its interval end;
    its raw object is received and ready when its last row is, by the daily cutoff."""
    document = json.loads((FIXTURE_DIR / "manifest.json").read_text(encoding="utf-8"))
    fixture = document["fixture"]
    files = 0
    for item in document["inputs"]:
        if item["input_kind"] != "bar_file":
            continue
        ref = item["input_ref"]
        with (FIXTURE_DIR / ref).open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        offsets = {
            (
                (parse_instant_text(r["received_at"]) - parse_instant_text(r["interval_end"]))
                // timedelta(seconds=1),
                (parse_instant_text(r["ready_at"]) - parse_instant_text(r["interval_end"]))
                // timedelta(seconds=1),
            )
            for r in rows
        }
        assert offsets == {(5, 60)}, ref
        last_ready = max(parse_instant_text(r["ready_at"]) for r in rows)
        receipt = fixture["inputs"][ref]
        assert receipt["received_at"] == receipt["ready_at"] == canonical_instant_text(last_ready)
        assert last_ready <= DAILY_AS_OF, ref
        files += 1
    assert files == 30


# --- the original run, through the call `swing demo` makes ---------------------------------------


@pytest.fixture(scope="module")
def attached(tmp_path_factory: pytest.TempPathFactory) -> AttachedRun:
    """The fixture's daily-only original run under the shipped file at the README's daily
    cutoff, recorded in one call under the fixed run context, the archive holding every input,
    the calendar and the corporate-action file, as `swing demo` stores them."""
    setup = load_setup_file(MOMENTUM_BREAKOUT_SETUP, schema_dir=SCHEMA_DIR)
    manifest = load_manifest(FIXTURE_DIR / "manifest.json", schema_dir=SCHEMA_DIR).manifest
    archive = RawArchive(tmp_path_factory.mktemp("archive"))
    for item in manifest.inputs:
        archive.store((FIXTURE_DIR / item.input_ref).read_bytes())
    calendar = CALENDAR_FILE.read_bytes()
    actions = (FIXTURE_DIR / "corporate_actions.csv").read_bytes()
    archive.store(calendar)
    archive.store(actions)
    run, _ = record_original_run(
        configuration=RunConfiguration(
            snapshot_as_of=DAILY_AS_OF,
            feed="fixture",
            benchmark_instrument_id="BENCH",
            sector_proxies={"T": "PROXY-T"},
            calendar_hash=hashlib.sha256(calendar).hexdigest(),
            corporate_actions_hash=hashlib.sha256(actions).hexdigest(),
            reclaim=None,
        ),
        dataset_manifest=manifest,
        as_of=DAILY_AS_OF,
        setup=setup,
        calendar_version="nyse-v1",
        context=fixed_run_context(),
        read_object=archive.read,
    )
    return run


@pytest.fixture(scope="module")
def result(attached: AttachedRun) -> dict[str, Any]:
    return canonical_result_document(attached.result)


def _evaluation(result: dict[str, Any], stage: str, instrument_id: str) -> dict[str, Any]:
    matches: list[dict[str, Any]] = [
        e
        for e in result["snapshot"]["evaluations"]
        if (e["stage"], e["instrument_id"]) == (stage, instrument_id)
    ]
    [found] = matches
    return found


def _outcomes(result: dict[str, Any], stage: str) -> dict[str, tuple[str, str | None]]:
    return {
        e["instrument_id"]: (e["status"], e["reason_code"])
        for e in result["snapshot"]["evaluations"]
        if e["stage"] == stage
    }


def _values(result: dict[str, Any], stage: str, instrument_id: str) -> dict[str, str]:
    values = _evaluation(result, stage, instrument_id)["values"]
    return {name: value["value"] for name, value in values.items()}


def test_the_offline_document_is_the_pinned_end_to_end_result(result: dict[str, Any]) -> None:
    """The offline run writes the bytes `swing demo` stores; `MOMENTUM_BREAKOUT_RESULT_HASH` is an
    engine-produced regression pin, never an independent derivation."""
    assert hashlib.sha256(canonical_json_bytes(result)).hexdigest() == MOMENTUM_BREAKOUT_RESULT_HASH


def test_the_run_is_a_daily_only_canonical_output_v3(result: dict[str, Any]) -> None:
    assert result["canonical_output_contract_version"] == "canonical-output-v3"
    assert result["reclaim"] is None
    assert (result["snapshot"]["session_date"], result["snapshot"]["next_session_date"]) == (
        "2026-08-27",
        "2026-08-28",
    )


def test_the_universe_admits_the_seven_nasdaq_100_stocks(result: dict[str, Any]) -> None:
    """README "Universe": the two etf rows fail on type, MB-X on its missing binding; MB-1's raw
    close 137.20, median dollar volume 135,500,000 and 260 sessions; MB-7's 259."""
    excluded = ("fail", "universe_instrument_type_excluded")
    assert _outcomes(result, "universe") == {
        "BENCH": excluded,
        "PROXY-T": excluded,
        **{stock: ("pass", None) for stock in MEMBERS},
        "MB-X": ("fail", "universe_not_index_member"),
    }
    values = _values(result, "universe", "MB-1")
    assert (values["raw_close"], values["median_dollar_volume_20"], values["history_sessions"]) == (
        "137.20000000",
        "135500000.00000000",
        "260.00000000",
    )
    assert _values(result, "universe", "MB-7")["history_sessions"] == "259.00000000"
    stages = {e["stage"] for e in result["snapshot"]["evaluations"] if e["instrument_id"] == "MB-X"}
    assert stages == {"universe"}


def test_the_move_over_60_sessions_fails_mb_3_and_is_unknown_on_mb_7_s_gap(
    result: dict[str, Any],
) -> None:
    """README: 137.5/99, 137.5/94, 137.5/109, 137/99 and 145/99 minus one; MB-7's 60 sessions
    hold the gap at 2026-07-16."""
    assert _outcomes(result, "leader") == {
        "MB-1": ("pass", None),
        "MB-2": ("pass", None),
        "MB-3": ("fail", "move_below_min"),
        "MB-4": ("pass", None),
        "MB-5": ("pass", None),
        "MB-6": ("pass", None),
        "MB-7": ("unknown", "bars_missing"),
    }
    rises = {stock: _values(result, "leader", stock).get("largest_rise_60") for stock in MEMBERS}
    assert rises == {
        "MB-1": "0.38888889",
        "MB-2": "0.46276596",
        "MB-3": "0.26146789",
        "MB-4": "0.38888889",
        "MB-5": "0.38383838",
        "MB-6": "0.46464646",
        "MB-7": None,
    }
    assert _evaluation(result, "leader", "MB-7")["missing"] == ["largest_rise_60"]


# the README's base values of MB-1, MB-2, MB-3 and MB-7 (one series inside the base's windows)
BASE_OF_MB_1 = {
    "base_width_20": "0.04008746",
    "atr_5": "1.10000000",
    "atr_20": "2.62500000",
    "atr_ratio_5_20": "0.41904762",
    "volume_ratio_5_20": "1.00000000",
    "higher_lows_4": "1.00000000",
    "close": "137.20000000",
    "sma_10": "136.60000000",
    "sma_20": "135.55000000",
    "sma_10_rising_1": "1.00000000",
    "sma_20_rising_1": "1.00000000",
}


def test_the_base_in_four_parts_and_the_averages_fail_mb_4_and_mb_5(
    result: dict[str, Any],
) -> None:
    """README: MB-4's part 3 low 133 is not above part 2's 133.50; MB-5's close 136 equals its
    SMA10, not strictly above; MB-6's wick widens the base to 13/137.20 and still passes."""
    assert _outcomes(result, "consolidation") == {
        "MB-1": ("pass", None),
        "MB-2": ("pass", None),
        "MB-3": ("pass", None),
        "MB-4": ("fail", "lows_not_higher"),
        "MB-5": ("fail", "close_not_above_average"),
        "MB-6": ("pass", None),
        "MB-7": ("pass", None),
    }
    for stock in ("MB-1", "MB-2", "MB-3", "MB-7"):
        assert _values(result, "consolidation", stock) == BASE_OF_MB_1, stock
    assert _values(result, "consolidation", "MB-4") == {
        **BASE_OF_MB_1,
        "atr_20": "3.12500000",
        "atr_ratio_5_20": "0.35200000",
        "higher_lows_4": "0.00000000",
    }
    assert _values(result, "consolidation", "MB-5") == {
        **BASE_OF_MB_1,
        "base_width_20": "0.03676471",
        "atr_5": "1.00000000",
        "atr_20": "2.60000000",
        "atr_ratio_5_20": "0.38461538",
        "close": "136.00000000",
        "sma_10": "136.00000000",
        "sma_20": "135.25000000",
    }
    assert _values(result, "consolidation", "MB-6") == {
        **BASE_OF_MB_1,
        "base_width_20": "0.09475219",
        "atr_20": "3.07500000",
        "atr_ratio_5_20": "0.35772358",
    }


def test_stage_5_passes_mb_1_and_mb_2_and_fails_mb_6_s_stop_wider_than_its_adr(
    result: dict[str, Any],
) -> None:
    """README "Stage 5": the trigger 137.50 and stop 136.50, a stop width 1/137.5 under the ADR20
    (1/33 + 2/89 + 2/135 + 2/273)/4; MB-6's 8.5/145 above its 0.02213803."""
    assert _outcomes(result, "setup") == {
        "MB-1": ("pass", None),
        "MB-2": ("pass", None),
        "MB-3": ("fail", "prior_stage_failed"),
        "MB-4": ("fail", "prior_stage_failed"),
        "MB-5": ("fail", "prior_stage_failed"),
        "MB-6": ("fail", "stop_wider_than_adr"),
        "MB-7": ("unknown", "prior_stage_unknown"),
    }
    mb_1 = {
        "pivot": "137.50000000",
        "invalidation_boundary": "132.00000000",
        "atr_20": "2.62500000",
        "epsilon": "0.26250000",
        "close": "137.20000000",
        "pivot_distance": "0.00218182",
        "stop": "136.50000000",
        "stop_width": "0.00727273",
        "adr_20": "0.01872894",
        "return_60": "0.37200000",
        "split_resolved": "1.00000000",
        "splits_checked": "0.00000000",
        "splits_before_window": "0.00000000",
    }
    assert _values(result, "setup", "MB-1") == mb_1
    assert _values(result, "setup", "MB-2") == {**mb_1, "return_60": "0.44421053"}
    mb_6 = _values(result, "setup", "MB-6")
    assert (mb_6["pivot"], mb_6["stop"], mb_6["stop_width"], mb_6["adr_20"]) == (
        "145.00000000",
        "136.50000000",
        "0.05862069",
        "0.02213803",
    )
    assert "return_60" in _evaluation(result, "setup", "MB-7")["missing"]


def test_the_sector_fails_as_context(result: dict[str, Any]) -> None:
    """README "Context": BENCH and PROXY-T are flat, so sector T's RS20 0 is not above 0."""
    [sector] = result["snapshot"]["sectors"]
    assert (sector["sector"], sector["status"], sector["reason_code"]) == (
        "T",
        "fail",
        "sector_rs_not_positive",
    )
    assert _outcomes(result, "sector") == {
        stock: ("fail", "sector_not_selected") for stock in MEMBERS
    }


def test_the_watchlist_is_mb_2_then_mb_1_with_their_trigger_and_stop(
    result: dict[str, Any],
) -> None:
    rows = result["snapshot"]["watchlist"]
    assert [
        (
            row["rank"],
            row["instrument_id"],
            row["ranking_return"],
            row["setup"]["pivot"],
            row["setup"]["stop"],
            row["setup"]["expires_at"],
        )
        for row in rows
    ] == [
        (1, "MB-2", "0.44421053", "137.50000000", "136.50000000", "2026-08-28T20:00:00.000000Z"),
        (2, "MB-1", "0.37200000", "137.50000000", "136.50000000", "2026-08-28T20:00:00.000000Z"),
    ]
    assert result["snapshot"]["beyond_limit"] == []


def test_the_gate_funnel_counts_the_readme_s_steps(attached: AttachedRun) -> None:
    funnel = attached.result.snapshot.funnel
    assert funnel is not None
    assert [(s.step.value, s.reached, s.passed, s.failed, s.unknown) for s in funnel.steps] == [
        ("universe", 8, 7, 1, 0),
        ("move", 7, 5, 1, 1),
        ("base", 5, 3, 2, 0),
        ("setup", 3, 2, 1, 0),
    ]
    assert [stage.value for stage in funnel.context] == ["sector", "accumulation"]


def test_the_gain_ranks_are_the_readme_s(result: dict[str, Any]) -> None:
    def ranked(text: str, rank: int) -> dict[str, Any]:
        return {"return": text, "rank": rank, "missing": []}

    twenty = {
        stock: ranked("0.05538462", rank)
        for rank, stock in enumerate(["MB-1", "MB-2", "MB-3", "MB-4", "MB-6", "MB-7"], start=1)
    }
    twenty["MB-5"] = ranked("0.04615385", 7)

    def longer(window: int) -> dict[str, Any]:
        return {
            "MB-2": ranked("0.44421053", 1),
            "MB-1": ranked("0.37200000", 2),
            "MB-4": ranked("0.37200000", 3),
            "MB-6": ranked("0.37200000", 4),
            "MB-5": ranked("0.36000000", 5),
            "MB-3": ranked("0.24727273", 6),
            "MB-7": {"return": None, "rank": None, "missing": [f"return_{window}"]},
        }

    assert result["snapshot"]["gain_ranks"] == {
        "20": twenty,
        "60": longer(60),
        "120": longer(120),
    }
