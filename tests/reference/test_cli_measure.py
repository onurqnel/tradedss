"""`swing measure` end to end, without a database.

The run sets are written by the engine from `fixtures/leader_reclaim` as
`scripts/make_evening_test_sets.py` writes them: `d` = 2026-08-13, LR-1 (rank 1) and LR-3 (rank 2)
on the watchlist, LR-1 to LR-5 in the universe, BENCH the benchmark. The later dataset is that
fixture regenerated with total-return daily bars added after `d` and its cutoff moved to 08-27.

Sessions after `d` on nyse-v1, counted by hand: 08-14 (1st), 08-17, 08-18, 08-19, 08-20 (5th),
08-21, 08-24, 08-25, 08-26, 08-27 (10th); the later dataset ends on the 10th, so h = 20 is
pending. The added prices: LR-1 opens session 1 at 50 and closes sessions 5 and 10 at 55 and 60
(r = 0.10, 0.20); LR-3 80, then 76 and 88 (r = -0.05, 0.10); BENCH 400, then 404 and 408
(r = 0.01, 0.02). LR-2, LR-4 and LR-5 get none, so the universe mean is over LR-1 and LR-3:
(0.10 - 0.05) / 2 = 0.025 at h = 5 and (0.20 + 0.10) / 2 = 0.15 at h = 10, 3 members missing.
Excess against the universe: LR-1 0.075 and 0.05, LR-3 -0.075 and -0.05, session means 0 and 0;
against BENCH: LR-1 0.09 and 0.18, LR-3 -0.06 and 0.08, session means 0.015 and 0.13.
"""

import importlib.util
import json
import shutil
import sys
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from unittest import mock

import pytest

import swing.cli
from swing.calculation.contracts import CanonicalValue
from swing.calculation.session_calendar import session_windows
from swing.infrastructure.calendars import load_calendar_file
from swing.ingestion.dataset_writer import BarFileContent, Cutoff, DatasetContent, InputContent
from swing.reporting.artifacts import (
    ArtifactError,
    ArtifactKind,
    commit_measure_set,
    prepare_output,
)

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
SCHEMAS = ROOT / "schemas"
CALENDAR_FILE = ROOT / "calendars" / "nyse-v1.json"
D = date(2026, 8, 13)
AFTER = session_windows(
    load_calendar_file(CALENDAR_FILE, schema_dir=SCHEMAS), date(2026, 8, 14), date(2026, 9, 30)
)
# instrument -> {k-th session after d: (open, close)} on the total-return basis
LATER = {
    "LR-1": {1: ("50", "51"), 5: ("54", "55"), 10: ("59", "60")},
    "LR-3": {1: ("80", "79"), 5: ("77", "76"), 10: ("87", "88")},
    "BENCH": {1: ("400", "401"), 5: ("403", "404"), 10: ("407", "408")},
}


@pytest.fixture(scope="module")
def script() -> Iterator[ModuleType]:
    """The test-set script, which imports the fixture generators, sibling modules under scripts/."""
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location(
            "make_evening_test_sets", SCRIPTS / "make_evening_test_sets.py"
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path.remove(str(SCRIPTS))


@pytest.fixture(scope="module")
def candidates(script: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The engine's set of the fixture's run: LR-1 and LR-3 on the watchlist."""
    target = tmp_path_factory.mktemp("sets") / "candidates"
    script._write_set(script._original_run(script.FIXTURE_DIR, "run-test-candidates"), target)
    return target


@pytest.fixture(scope="module")
def later(script: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The fixture regenerated with `LATER`'s bars and its cutoff on the 10th session after d."""
    return _later_dataset(script, tmp_path_factory.mktemp("later") / "leader_reclaim", 10)


@pytest.fixture(scope="module")
def before_exit(script: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The same with its cutoff on the 4th session after d: its coverage ends on the 5th, h = 5's
    exit, whose bar is not ready by the cutoff, as a fetch's dataset covers the session after
    its `d` without its final bar."""
    return _later_dataset(script, tmp_path_factory.mktemp("before-exit") / "leader_reclaim", 4)


@pytest.fixture(scope="module")
def other_feed(script: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """`later`'s bars under the feed `other-feed` instead of the runs' `fixture`."""
    target = tmp_path_factory.mktemp("other-feed") / "leader_reclaim"
    return _later_dataset(script, target, 10, feed="other-feed")


def _later_dataset(
    script: ModuleType, target: Path, last_after_d: int, feed: str | None = None
) -> Path:
    generator = script.generator
    write = generator.write_dataset
    last, following = AFTER[last_after_d - 1], AFTER[last_after_d]

    def bars(item: BarFileContent | InputContent) -> BarFileContent | InputContent:
        for instrument_id, prices in LATER.items():
            if isinstance(item, BarFileContent) and item.ref == (
                f"bars/daily/{instrument_id}.total_return.csv"
            ):
                added = tuple(
                    generator.bar_row(
                        instrument_id,
                        "1d",
                        "total_return",
                        AFTER[k - 1].open_at,
                        AFTER[k - 1].close_at,
                        script.Bar(
                            Decimal(open_),
                            max(Decimal(open_), Decimal(close)) + 1,
                            min(Decimal(open_), Decimal(close)) - 1,
                            Decimal(close),
                            1_000_000,
                        ),
                    )
                    for k, (open_, close) in sorted(prices.items())
                )
                return replace(item, rows=item.rows + added)
        return item

    def extended(output: Path, content: DatasetContent, *, schema_dir: Path) -> None:
        write(
            output,
            replace(
                content,
                feed=content.feed if feed is None else feed,
                inputs=tuple(bars(item) for item in content.inputs),
                coverage_end=following.session_date,
                cutoff=Cutoff(
                    last.session_date,
                    last.close_at + timedelta(minutes=20),
                    following.session_date,
                    following.close_at + timedelta(minutes=5),
                ),
            ),
            schema_dir=schema_dir,
        )

    with mock.patch.object(generator, "write_dataset", extended):
        generator.generate(target)
    return target / "manifest.json"


def _measure(runs: Path, manifest: Path, output: Path, calendar: Path = CALENDAR_FILE) -> int:
    return swing.cli.main(
        [
            "measure",
            "--runs",
            str(runs),
            "--manifest",
            str(manifest),
            "--output",
            str(output),
            "--schema-dir",
            str(SCHEMAS),
            "--calendar",
            str(calendar),
        ]
    )


def _runs(tmp_path: Path, **sets: Path) -> Path:
    runs = tmp_path / "runs"
    for name, source in sets.items():
        shutil.copytree(source, runs / name)
    return runs


def test_measure_writes_each_row_s_returns_the_series_and_the_verdict(
    candidates: Path, later: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runs = _runs(tmp_path, candidates=candidates)

    assert _measure(runs, later, tmp_path / "forward") == 0

    document = json.loads((tmp_path / "forward" / "forward.json").read_bytes())
    recorded = json.loads((candidates / "run.json").read_bytes())["result_hash"]
    assert document["measure_contract"] == "forward-measure-v1"
    assert document["runs"] == [{"result_hash": recorded, "session_date": "2026-08-13"}]
    # the 10th session's close, 16:00 EDT, plus the 20 minutes the fixture's cutoff waits
    assert document["dataset_as_of"] == "2026-08-27T20:20:00.000000Z"
    assert document["cutoff_session"] == "2026-08-27"
    assert document["rule"] == {
        "horizons": [5, 10, 20],
        "primary_horizon": 10,
        "primary_control": "universe",
        "min_sessions": 60,
        "z_one_sided_95": "1.64500000",
        "max_unknown_share": "0.10000000",
    }
    rows = {(row["instrument_id"], row["horizon"]): row for row in document["rows"]}
    assert rows["LR-1", 5] == {
        "result_hash": recorded,
        "session_date": "2026-08-13",
        "rank": 1,
        "instrument_id": "LR-1",
        "horizon": 5,
        "status": "known",
        "entry_session": "2026-08-14",
        "exit_session": "2026-08-20",
        "stock_return": "0.10000000",
        "benchmark_return": "0.01000000",
        "benchmark_excess": "0.09000000",
        "universe_mean": "0.02500000",
        "universe_members": 2,
        "universe_missing": 3,
        "universe_excess": "0.07500000",
    }
    assert rows["LR-3", 10]["rank"] == 2
    assert rows["LR-3", 10]["stock_return"] == "0.10000000"
    assert rows["LR-3", 10]["universe_excess"] == "-0.05000000"
    assert rows["LR-3", 10]["benchmark_excess"] == "0.08000000"
    pending = rows["LR-1", 20]
    assert (pending["status"], pending["stock_return"], pending["universe_members"]) == (
        "pending",
        None,
        None,
    )
    statistics = {(s["horizon"], s["control"]): s for s in document["statistics"]}
    assert statistics[5, "universe"]["mean"] == "0.00000000"
    assert statistics[5, "benchmark"]["mean"] == "0.01500000"
    assert statistics[10, "benchmark"]["mean"] == "0.13000000"
    assert statistics[10, "benchmark"]["series"] == [
        {"session_date": "2026-08-13", "mean": "0.13000000"}
    ]
    # one session has no standard error, so the primary series has no bound
    assert statistics[10, "universe"]["standard_error"] is None
    assert (statistics[20, "universe"]["pending"], statistics[20, "universe"]["mean"]) == (2, None)
    assert (document["verdict"], document["bound"]) == ("insufficient", None)

    lines = (tmp_path / "forward" / "forward.csv").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 + 6
    assert (
        "2026-08-13,1,LR-1,5,known,2026-08-14,2026-08-20,0.10000000,0.01000000,0.09000000,"
        "0.02500000,2,3,0.07500000"
    ) in lines
    printed = capsys.readouterr().out
    assert "verdict insufficient" in printed
    assert (
        "h=10 vs benchmark: known 2, pending 0, unknown 0, sessions 1, mean 0.13000000" in printed
    )


def test_an_exit_after_the_dataset_s_cutoff_session_is_pending_though_its_coverage_reaches_it(
    candidates: Path, before_exit: Path, tmp_path: Path
) -> None:
    runs = _runs(tmp_path, candidates=candidates)

    assert _measure(runs, before_exit, tmp_path / "forward") == 0

    document = json.loads((tmp_path / "forward" / "forward.json").read_bytes())
    statuses = {(row["instrument_id"], row["horizon"]): row["status"] for row in document["rows"]}
    assert statuses == {
        (instrument_id, horizon): "pending"
        for instrument_id in ("LR-1", "LR-3")
        for horizon in (5, 10, 20)
    }


def test_a_second_measure_of_the_same_inputs_writes_the_same_bytes(
    candidates: Path, later: Path, tmp_path: Path
) -> None:
    runs = _runs(tmp_path, candidates=candidates)

    assert _measure(runs, later, tmp_path / "first") == 0
    assert _measure(runs, later, tmp_path / "second") == 0

    for name in ("forward.json", "forward.csv"):
        assert (tmp_path / "first" / name).read_bytes() == (tmp_path / "second" / name).read_bytes()


def test_two_runs_of_one_session_are_refused_by_name(
    candidates: Path, later: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runs = _runs(tmp_path, first=candidates, second=candidates)

    assert _measure(runs, later, tmp_path / "forward") == 1

    error = capsys.readouterr().err
    assert "first" in error and "second" in error and "2026-08-13" in error
    assert not (tmp_path / "forward").exists()


def test_a_set_that_is_not_complete_is_refused_by_name(
    candidates: Path, later: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runs = _runs(tmp_path, candidates=candidates)
    (runs / "candidates" / "report.html").unlink()

    assert _measure(runs, later, tmp_path / "forward") == 1

    error = capsys.readouterr().err
    assert "candidates" in error and "report.html" in error
    assert not (tmp_path / "forward").exists()


def test_runs_of_a_feed_other_than_the_dataset_s_are_refused_by_name(
    candidates: Path, other_feed: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runs = _runs(tmp_path, candidates=candidates)

    assert _measure(runs, other_feed, tmp_path / "forward") == 1

    error = capsys.readouterr().err
    assert "other-feed" in error and "candidates (fixture)" in error
    assert not (tmp_path / "forward").exists()


def test_runs_of_different_setup_hashes_are_refused_by_name(
    script: ModuleType,
    candidates: Path,
    later: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The demo fixture's run under `base_reclaim_v1` (definition hash ffaaf7a9...) beside the
    `leader_reclaim_v1` run (f49d231f...)."""
    demo = tmp_path / "sets" / "demo"
    with mock.patch.object(script, "SETUP_FILE", ROOT / "setups" / "base_reclaim_v1.json"):
        script._write_set(script._original_run(ROOT / "fixtures" / "demo", "run-test-demo"), demo)
    runs = _runs(tmp_path, candidates=candidates, demo=demo)

    assert _measure(runs, later, tmp_path / "forward") == 1

    error = capsys.readouterr().err
    assert "candidates" in error and "demo" in error
    assert "ffaaf7a9" in error and "f49d231f" in error
    assert not (tmp_path / "forward").exists()


def test_runs_recorded_under_another_calendar_than_the_measurement_s_are_refused_by_name(
    candidates: Path, later: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The run records the calendar file's hash; the same dates in other bytes are another
    calendar, since the sessions are counted on the one the run recorded."""
    runs = _runs(tmp_path, candidates=candidates)
    other = tmp_path / "nyse-v1-copy.json"
    other.write_bytes(CALENDAR_FILE.read_bytes() + b"\n")

    assert _measure(runs, later, tmp_path / "forward", calendar=other) == 1

    error = capsys.readouterr().err
    assert "candidates" in error and "nyse-v1-copy.json" in error
    assert not (tmp_path / "forward").exists()


def test_an_instrument_id_a_spreadsheet_would_read_as_a_formula_is_refused_at_the_csv(
    tmp_path: Path,
) -> None:
    """`=`, `+`, `-` and `@` open a formula in a spreadsheet cell and a control character breaks
    the line: such an id is refused, never rewritten, and the staged output is discarded."""
    for instrument_id in ("=1+1", "-X", "A\nB"):
        document: dict[str, CanonicalValue] = {
            "rows": [
                {
                    "session_date": "2026-08-13",
                    "rank": 1,
                    "instrument_id": instrument_id,
                    "horizon": 5,
                    "status": "unknown",
                    "entry_session": "2026-08-14",
                    "exit_session": "2026-08-20",
                    "stock_return": None,
                    "benchmark_return": None,
                    "benchmark_excess": None,
                    "universe_mean": None,
                    "universe_members": None,
                    "universe_missing": None,
                    "universe_excess": None,
                }
            ]
        }

        with pytest.raises(ArtifactError, match="instrument id"):
            commit_measure_set(prepare_output(tmp_path / "forward", ArtifactKind.MEASURE), document)

        assert not (tmp_path / "forward").exists()
