"""Independent references for `swing demo`, `swing replay` and `swing verify`.

Every command runs in-process through `swing.cli.main` against an isolated database and a
temporary raw archive. The expected values are independent of the code under test: the
canonical result hash of the fixture was measured on the unchanged tree `c8d0ed8` before the
commands existed (worklog 2026-09-13), hashes are recomputed here with `hashlib`, the reclaim
close is the fixture README's 100.50, and the refusals are the owner's rules (one set per
directory, no database work before the output is accepted, no traceback).
"""

import ast
import hashlib
import html
import json
import os
import re
import shutil
import sys
import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any

import psycopg
import pytest
from conftest import (
    CODE_REVISION,
    EMPTY_SHA256,
    MIGRATIONS_DIR,
    fixed_run_context,
    plain_manifest_hash,
)
from golden_master import (
    BASELINE_RESULT_HASH,
    LEADER_RECLAIM_RESULT_HASH,
    MOMENTUM_BREAKOUT_RESULT_HASH,
)
from test_breakout_report import FORBIDDEN_KEY_PARTS, FORBIDDEN_KEYS, _keys
from test_replay import MARKET_CONFIGURATION_HASH, _index_membership_file, _market_files
from test_setup_definition import GATED, _with_definition_keys

import swing.cli
import swing.reporting.artifacts
import swing.runs
from swing.calculation.reasons import StageStatus
from swing.calculation.types import MarketLegs
from swing.infrastructure.database import connect
from swing.infrastructure.settings import REQUIRED_VARIABLES, DatabaseSettings
from swing.replay.original import ReplayStatus
from swing.reporting.artifacts import ArtifactError, StagedOutput
from swing.runs import ReplayResult

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "schemas"
MANIFEST = ROOT / "fixtures" / "demo" / "manifest.json"
SETUP = ROOT / "setups" / "base_reclaim_v1.json"
CALENDAR = ROOT / "calendars" / "nyse-v1.json"
# `IANA_VERSION` of the locked tzdata 2026.3 wheel (measured)
TZDATA_RELEASE = "2026c"
DEMO_FILES = {"run.json", "result.json", "report.json", "report.html", "setup.json"}
REPLAY_FILES = {"replay.json", "result.json", "report.json", "report.html", "setup.json"}
REPORT_KEYS = {
    "report_version",
    "kind",
    "banner",
    "run",
    "replay",
    "outcome",
    "stage_counts",
    "candidates",
    "beyond_limit",
    "instruments",
    "sectors",
    "stage_6",
    "source_note",
}
REPLAY_KEYS = {
    "replay_version",
    "status",
    "problems",
    "recorded",
    "replay",
    "result_hash",
    "resolved_inputs",
    "code_revision_matches",
    "dependency_lock_matches",
}
DECLARED_RUNTIME = {"fastapi", "jsonschema", "psycopg", "pydantic", "tzdata", "uvicorn"}
# The retained files that carry a row's bars, written by hand from the fixture README ("Files
# and price bases"): the instrument's three daily files, the minute files of SYN-A1 and SYN-A2
# only, and the three next-session files, which hold all 15 instruments; sorted by input_ref.
# Their hashes are read from fixtures/demo/manifest.json with the plain json module.
SYN_A1_INPUTS = (
    "bars/daily/SYN-A1.raw.csv",
    "bars/daily/SYN-A1.split_adjusted.csv",
    "bars/daily/SYN-A1.total_return.csv",
    "bars/minute/SYN-A1.2025-11-28.csv",
    "bars/minute/SYN-A1.2026-08-28.csv",
    "bars/next_session/daily.raw.csv",
    "bars/next_session/daily.split_adjusted.csv",
    "bars/next_session/daily.total_return.csv",
)
SECT_A_INPUTS = (
    "bars/daily/SECT-A.raw.csv",
    "bars/daily/SECT-A.split_adjusted.csv",
    "bars/daily/SECT-A.total_return.csv",
    "bars/next_session/daily.raw.csv",
    "bars/next_session/daily.split_adjusted.csv",
    "bars/next_session/daily.total_return.csv",
)
# A stage-6 cutoff inside the 2026-08-28 session. By the README's half-hour table SYN-A1 has
# closed 13:30-14:00 at 100.40 (ABOVE), 14:00-14:30 at 100.17 (neutral) and 14:30-15:00 at 99.70
# (LOST, ready 15:01:00Z by the 60 s receipt rule); 15:00-15:30 is still open, so SYN-A1 is LOST
# and not final. SYN-A2 (109.80, 110.00 ABOVE, 110.20) is ABOVE and not final either.
MID_SESSION_AS_OF = "2026-08-28T15:10:00Z"
MID_SESSION_CLOSES = ["100.40000000", "100.17000000", "99.70000000"]


def _configure(monkeypatch: pytest.MonkeyPatch, settings: DatabaseSettings) -> None:
    monkeypatch.setenv("POSTGRES_HOST", settings.host)
    monkeypatch.setenv("POSTGRES_PORT", str(settings.port))
    monkeypatch.setenv("POSTGRES_DB", settings.dbname)
    monkeypatch.setenv("POSTGRES_USER", settings.user)
    monkeypatch.setenv("POSTGRES_PASSWORD", settings.password)


def _unconfigure(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("POSTGRES_HOST", *REQUIRED_VARIABLES):
        monkeypatch.delenv(name, raising=False)


def _no_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("psycopg.connect was called")

    monkeypatch.setattr(psycopg, "connect", refuse)


def _demo(output: Path, raw: Path, manifest: Path = MANIFEST) -> list[str]:
    return [
        "demo",
        "--manifest",
        str(manifest),
        "--output",
        str(output),
        "--raw-dir",
        str(raw),
        "--schema-dir",
        str(SCHEMA_DIR),
        "--setup",
        str(SETUP),
        "--calendar",
        str(CALENDAR),
    ]


def _replay(run_json: Path, output: Path, raw: Path, *, setup: bool = True) -> list[str]:
    arguments = [
        "replay",
        "--run-manifest",
        str(run_json),
        "--output",
        str(output),
        "--raw-dir",
        str(raw),
        "--schema-dir",
        str(SCHEMA_DIR),
    ]
    return [*arguments, "--setup", str(SETUP)] if setup else arguments


def _verify(left: Path, right: Path) -> list[str]:
    return ["verify", "--left", str(left), "--right", str(right)]


def _canonical(document: object) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class _Sets:
    settings: DatabaseSettings
    raw: Path
    demo: Path
    replay: Path


@pytest.fixture(scope="module")
def sets(
    module_database: DatabaseSettings, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[_Sets]:
    root = tmp_path_factory.mktemp("demo")
    with pytest.MonkeyPatch.context() as patch:
        _configure(patch, module_database)
        assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
        assert swing.cli.main(_demo(root / "demo", root / "raw")) == 0
        assert (
            swing.cli.main(_replay(root / "demo" / "run.json", root / "replay", root / "raw")) == 0
        )
    yield _Sets(module_database, root / "raw", root / "demo", root / "replay")


def _count(settings: DatabaseSettings, sql: str) -> int:
    with connect(settings) as connection:
        row = connection.execute(sql).fetchone()
    assert row is not None
    return int(row[0])


def _stored_runs(settings: DatabaseSettings, run_id: str) -> int:
    with connect(settings) as connection:
        row = connection.execute(
            "SELECT count(*) FROM calculation_run WHERE calculation_run_id = %s", (run_id,)
        ).fetchone()
    assert row is not None
    return int(row[0])


def _manifest_hashes() -> dict[str, str]:
    """Every dataset input's content hash by input_ref, read with the plain json module."""
    document = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {item["input_ref"]: item["content_hash"] for item in document["inputs"]}


def _raw_pairs(provenance: Mapping[str, Any]) -> list[tuple[str, str]]:
    return [(item["input_ref"], item["content_hash"]) for item in provenance["raw_inputs"]]


# --- the walkthrough, end to end -------------------------------------------------------------


@pytest.mark.postgres
def test_demo_replay_and_verify_reproduce_the_fixture_end_to_end(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert {path.name for path in sets.demo.iterdir()} == DEMO_FILES
    assert {path.name for path in sets.replay.iterdir()} == REPLAY_FILES
    record = json.loads((sets.demo / "run.json").read_text(encoding="utf-8"))
    assert record["result_hash"] == BASELINE_RESULT_HASH
    # the sessions came from the versioned calendar and the packaged tzdata
    assert record["record_version"] == "run-record-v3"
    assert (record["manifest"]["calendar_version"], record["manifest"]["tzdata_version"]) == (
        "nyse-v1",
        TZDATA_RELEASE,
    )
    assert record["configuration"]["calendar_hash"] == _sha256(CALENDAR)
    # and the stored run row carries both versions, in its columns and its manifest document
    with connect(sets.settings) as connection:
        stored = connection.execute(
            "SELECT calendar_version, tzdata_version, canonical_document->>'calendar_version', "
            "canonical_document->>'tzdata_version' FROM calculation_run "
            "WHERE calculation_run_id = %s",
            (record["execution"]["calculation_run_id"],),
        ).fetchone()
    assert stored == ("nyse-v1", TZDATA_RELEASE, "nyse-v1", TZDATA_RELEASE)
    assert _sha256(sets.demo / "result.json") == BASELINE_RESULT_HASH
    assert (sets.replay / "result.json").read_bytes() == (sets.demo / "result.json").read_bytes()
    assert (sets.demo / "setup.json").read_bytes() == SETUP.read_bytes()
    replay = json.loads((sets.replay / "replay.json").read_text(encoding="utf-8"))
    assert set(replay) == REPLAY_KEYS
    assert replay["status"] == "reproduced"
    recorded_run = record["execution"]["calculation_run_id"]
    assert replay["recorded"]["calculation_run_id"] == recorded_run
    hashes = _manifest_hashes()
    syn_a1 = [(ref, hashes[ref]) for ref in SYN_A1_INPUTS]
    sect_a = [(ref, hashes[ref]) for ref in SECT_A_INPUTS]
    # an original report's rows were computed by the recorded run; a replay's name the replay
    for directory, computed_by in (
        (sets.demo, None),
        (sets.replay, replay["replay"]["calculation_run_id"]),
    ):
        report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
        assert set(report) == REPORT_KEYS
        assert [row["instrument_id"] for row in report["candidates"]] == ["SYN-A1", "SYN-A2"]
        rows = {row["instrument_id"]: row for row in report["stage_6"]["rows"]}
        [sector] = [row for row in report["sectors"] if row["proxy_instrument_id"] == "SECT-A"]
        for provenance, expected in (
            (report["candidates"][0]["provenance"], syn_a1),
            (rows["SYN-A1"]["provenance"], syn_a1),
            (sector["provenance"], sect_a),
        ):
            assert _raw_pairs(provenance) == expected
            assert provenance["calculation_run_id"] == recorded_run
            by = provenance["computed_by"]
            assert (None if by is None else by["calculation_run_id"]) == computed_by
        assert (rows["SYN-A1"]["state"], rows["SYN-A1"]["final"]) == ("reclaimed", True)
        assert (rows["SYN-A2"]["state"], rows["SYN-A2"]["reason_code"]) == (
            "expired",
            "session_ended",
        )
        [event] = rows["SYN-A1"]["events"]
        assert (event["event_time"], event["close"]) == (
            "2026-08-28T16:00:00.000000Z",
            "100.50000000",
        )
    demo_report = json.loads((sets.demo / "report.json").read_text(encoding="utf-8"))
    assert demo_report["source_note"]["shown"] is True
    assert "ignore previous instructions" in demo_report["source_note"]["text"]
    page = (sets.demo / "report.html").read_text(encoding="utf-8").lower()
    assert "<script" not in page and record["execution"]["calculation_run_id"] in page
    _unconfigure(monkeypatch)
    _no_connection(monkeypatch)
    assert swing.cli.main(_verify(sets.demo, sets.replay)) == 0
    assert f"equal: canonical-output-v1 {BASELINE_RESULT_HASH}" in capsys.readouterr().out


@pytest.mark.postgres
def test_replay_and_verify_need_no_database(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _unconfigure(monkeypatch)
    _no_connection(monkeypatch)
    assert swing.cli.main(_replay(sets.demo / "run.json", tmp_path / "again", sets.raw)) == 0
    assert swing.cli.main(_verify(tmp_path / "again", sets.demo)) == 0


@pytest.mark.postgres
def test_a_second_demo_run_keeps_the_one_event_its_first_run_recorded(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configure(monkeypatch, sets.settings)
    assert swing.cli.main(_demo(tmp_path / "second", sets.raw)) == 0
    first = json.loads((sets.demo / "run.json").read_text(encoding="utf-8"))
    second = json.loads((tmp_path / "second" / "run.json").read_text(encoding="utf-8"))
    assert first["execution"]["calculation_run_id"] != second["execution"]["calculation_run_id"]
    assert _count(sets.settings, "SELECT count(*) FROM signal_event") == 1
    with connect(sets.settings) as connection:
        recorded = connection.execute("SELECT calculation_run_id FROM signal_event").fetchone()
    assert recorded == (first["execution"]["calculation_run_id"],)
    report = json.loads((tmp_path / "second" / "report.json").read_text(encoding="utf-8"))
    [event] = next(r for r in report["stage_6"]["rows"] if r["events"])["events"]
    assert event["stored"]["recorded_here"] is False
    assert event["stored"]["recorded_by_run"] == first["execution"]["calculation_run_id"]


# --- the fixed run context through the CLI ---------------------------------------------------


@pytest.mark.postgres
def test_the_commands_take_their_execution_identity_from_the_cli_context(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """With `swing.cli.run_context` answering the fixed adapter, a demo and its replay write hand
    execution values. One adapter mints `run-fixed-1` for the demo (clock readings 0 and 1 s) and
    `run-fixed-2` for the replay (2 and 3 s); made dirty, it runs a second demo, `run-fixed-3` (4
    and 5 s), which records the dirty flag it is given. Each demo is stored once, and the module's
    one event stays the one `sets`'s first run recorded."""
    _configure(monkeypatch, sets.settings)
    context = fixed_run_context()
    monkeypatch.setattr(swing.cli, "run_context", lambda: context)
    assert swing.cli.main(_demo(tmp_path / "demo", sets.raw)) == 0
    record = json.loads((tmp_path / "demo" / "run.json").read_text(encoding="utf-8"))
    assert record["execution"] == {
        "calculation_run_id": "run-fixed-1",
        "started_at": "2026-09-01T09:00:00.000000Z",
        "finished_at": "2026-09-01T09:00:01.000000Z",
    }
    manifest = record["manifest"]
    assert (
        manifest["code_revision"],
        manifest["code_revision_dirty"],
        manifest["dependency_lock_hash"],
    ) == (CODE_REVISION, False, EMPTY_SHA256)
    assert record["result_hash"] == BASELINE_RESULT_HASH
    assert _stored_runs(sets.settings, "run-fixed-1") == 1
    assert (
        swing.cli.main(_replay(tmp_path / "demo" / "run.json", tmp_path / "replay", sets.raw)) == 0
    )
    replay = json.loads((tmp_path / "replay" / "replay.json").read_text(encoding="utf-8"))
    assert replay["replay"] == {
        "calculation_run_id": "run-fixed-2",
        "started_at": "2026-09-01T09:00:02.000000Z",
        "finished_at": "2026-09-01T09:00:03.000000Z",
        "code_revision": CODE_REVISION,
        "code_revision_dirty": False,
        "dependency_lock_hash": EMPTY_SHA256,
    }
    assert (replay["code_revision_matches"], replay["dependency_lock_matches"]) == (True, True)
    dirty = replace(context, code_revision_dirty=True)
    monkeypatch.setattr(swing.cli, "run_context", lambda: dirty)
    assert swing.cli.main(_demo(tmp_path / "dirty", sets.raw)) == 0
    record = json.loads((tmp_path / "dirty" / "run.json").read_text(encoding="utf-8"))
    assert record["execution"] == {
        "calculation_run_id": "run-fixed-3",
        "started_at": "2026-09-01T09:00:04.000000Z",
        "finished_at": "2026-09-01T09:00:05.000000Z",
    }
    assert record["manifest"]["code_revision_dirty"] is True
    assert _stored_runs(sets.settings, "run-fixed-3") == 1
    assert _count(sets.settings, "SELECT count(*) FROM signal_event") == 1


# --- a gated run with market ids, end to end ---------------------------------------------------

# the two market instruments of test_replay's `_market_files`, as etf rows the universe never ranks
MARKET_INSTRUMENT_ROWS = (
    "MKT-IDX,etf,USD,Synthetic Market Index Trust\n",
    "MKT-VOL,etf,USD,Synthetic Market Volatility Index\n",
)
SECT_A_FILE = "bars/daily/SECT-A.split_adjusted.csv"


def _market_fixture(root: Path) -> Path:
    """A copy of the demo fixture naming the market instruments: test_replay's two hand market
    files under bars/daily/, MKT-IDX and MKT-VOL as rows of the instrument file (a stored bar's
    instrument must exist), in `instrument_ids` and `fixture.instruments`, the bar files' receipts
    copied from SECT-A's (a row is never ready after its raw object), `inputs` sorted by (kind,
    ref, hash), the market block and the manifest hash recomputed with the plain json module.
    Returns the manifest path."""
    fixture = root / "fixture"
    shutil.copytree(MANIFEST.parent, fixture)
    files = _market_files()
    for ref, data in files.items():
        (fixture / ref).write_bytes(data)
    instruments = fixture / "instruments" / "instruments.csv"
    header, *rows = instruments.read_text(encoding="utf-8").splitlines(keepends=True)
    rows = sorted([*rows, *MARKET_INSTRUMENT_ROWS])
    instruments.write_text(header + "".join(rows), encoding="utf-8")
    document = json.loads((fixture / "manifest.json").read_text(encoding="utf-8"))
    document["instrument_ids"] = sorted([*document["instrument_ids"], "MKT-IDX", "MKT-VOL"])
    for item in document["inputs"]:
        if item["input_ref"] == "instruments/instruments.csv":
            item["content_hash"] = hashlib.sha256(instruments.read_bytes()).hexdigest()
    block = document["fixture"]
    for ref, data in files.items():
        instrument_id = ref.removeprefix("bars/daily/").split(".")[0]
        block["instruments"][instrument_id] = {
            **block["instruments"]["BENCH"],
            "role": "market instrument (#39)",
            "series": "test_replay._market_files()",
            "symbol": instrument_id,
        }
        block["inputs"][ref] = {**block["inputs"][SECT_A_FILE], "description": f"{ref} (#39)"}
        document["inputs"].append(
            {
                "content_hash": hashlib.sha256(data).hexdigest(),
                "input_kind": "bar_file",
                "input_ref": ref,
            }
        )
    document["inputs"].sort(
        key=lambda item: (item["input_kind"], item["input_ref"], item["content_hash"])
    )
    block["market_instruments"] = {"index": "MKT-IDX", "volatility": "MKT-VOL"}
    document["manifest_hash"] = plain_manifest_hash(document)
    (fixture / "manifest.json").write_text(json.dumps(document), encoding="utf-8")
    return fixture / "manifest.json"


# The gated run's market section, typed from the hand values of test_replay's `_market_files`
# (75.90, 73.45, 16.99 and the setup's ceiling 17, quantised once) and the fixed edge words; the
# labels are the owner's texts; SYN-A1's levels are hand values from the fixture CSVs (session low
# 99.50, `d`'s low 99.20, the session VWAP 100.03088889). Each leg's `status` by the same values:
# 75.90 > 73.45 and 16.99 < 17, so both legs pass, the gate records no reason and the section no
# statement.
CONTEXT_LABEL = "Context, zero weight: not a filter and not a rank."
REFERENCE_LABEL = "v1 reference values: compared for context, never a gate."
GATED_MARKET_SECTION = {
    "statement": None,
    "index": {
        "value": {"name": "market_index_close", "unit": "price", "value": "75.90000000"},
        "edge": "strictly above",
        "reference": {"name": "market_index_ema_50", "unit": "price", "value": "73.45000000"},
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
SYN_A1_LEVELS = {
    "label": "Reference levels for the trader's stop; no trade is simulated.",
    "missing": [],
    "previous_session_low": "99.20000000",
    "session_low_to_signal": "99.50000000",
    "session_vwap_to_signal": "100.03088889",
    "vwap_label": "Approximate session VWAP, not a traded VWAP.",
}


def _assert_report_v3_labels(stages: list[dict[str, Any]], *, watchlisted: bool) -> None:
    """The context label on stages 1, 3 and 4 and the reference label on each of their
    thresholds; in stage 5 the reference label on `max_pivot_distance` alone and the context label
    on `pivot_distance` alone (a watchlisted row computes it); nothing on the universe and leader
    gates. An instrument that fails the universe carries that stage alone."""
    if watchlisted:
        assert [cell["stage"] for cell in stages] == [
            "universe",
            "sector",
            "leader",
            "consolidation",
            "accumulation",
            "setup",
        ]
    for cell in stages:
        labelled_values = [value["name"] for value in cell["values"] if "label" in value]
        labelled_thresholds = [value["name"] for value in cell["thresholds"] if "label" in value]
        if cell["stage"] in ("sector", "consolidation", "accumulation"):
            assert cell["context"] == CONTEXT_LABEL
            assert labelled_values == []
            assert labelled_thresholds == [value["name"] for value in cell["thresholds"]]
            assert {value["label"] for value in cell["thresholds"]} == {REFERENCE_LABEL}
        elif cell["stage"] == "setup":
            assert "context" not in cell
            assert set(labelled_values) <= {"pivot_distance"}
            if watchlisted:
                assert labelled_values == ["pivot_distance"]
            assert labelled_thresholds == ["max_pivot_distance"]
            assert {v["label"] for v in cell["values"] if "label" in v} <= {CONTEXT_LABEL}
            assert [t["label"] for t in cell["thresholds"] if "label" in t] == [REFERENCE_LABEL]
        else:
            assert "context" not in cell
            assert labelled_values == [] and labelled_thresholds == []


@pytest.mark.postgres
def test_a_gated_run_with_market_ids_names_canonical_output_v2_from_demo_to_verify(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`swing demo` on the market copy under the shipped definition with `GATED` added (its hash
    recomputed), then `swing replay` and `swing verify`. Expected values are hand ones: the
    watchlist SYN-A1 and SYN-A2 and the market values 75.90, 73.45 and 16.99 of test_replay's
    `_market_files` (SECT-A's linear closes, an EMA50 lagging (50 - 1) / 2 steps of 0.10; a
    one-row volatility close below 17) and test_replay's hand configuration hash of the two ids;
    the result hash is a relation between run.json, result.json, replay.json and verify's line.
    Its own database: the gated file keeps the shipped setup id and version, which `sets`'s
    database stores under base_reclaim_v1's definition hash."""
    _configure(monkeypatch, isolated_database)
    context = fixed_run_context()
    monkeypatch.setattr(swing.cli, "run_context", lambda: context)
    setup = tmp_path / "setup.json"
    shipped = json.loads(SETUP.read_text(encoding="utf-8"))
    setup.write_text(json.dumps(_with_definition_keys(shipped, GATED)), encoding="utf-8")
    demo = _demo(tmp_path / "demo", tmp_path / "raw", _market_fixture(tmp_path))
    demo[demo.index("--setup") + 1] = str(setup)
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    assert swing.cli.main(demo) == 0
    record = json.loads((tmp_path / "demo" / "run.json").read_text(encoding="utf-8"))
    result = json.loads((tmp_path / "demo" / "result.json").read_text(encoding="utf-8"))
    assert record["manifest"]["canonical_output_contract_version"] == "canonical-output-v2"
    assert result["canonical_output_contract_version"] == "canonical-output-v2"
    assert record["configuration"]["market_instruments"] == {
        "index": "MKT-IDX",
        "volatility": "MKT-VOL",
    }
    assert record["manifest"]["configuration_hash"] == MARKET_CONFIGURATION_HASH
    watchlist = [row["instrument_id"] for row in result["snapshot"]["watchlist"]]
    assert watchlist == ["SYN-A1", "SYN-A2"]
    for evaluation in result["snapshot"]["evaluations"]:
        if evaluation["stage"] == "setup" and evaluation["instrument_id"] in watchlist:
            market = {
                name: evaluation["values"][name]["value"]
                for name in ("market_index_close", "market_index_ema_50", "volatility_close")
            }
            assert market == {
                "market_index_close": "75.90000000",
                "market_index_ema_50": "73.45000000",
                "volatility_close": "16.99000000",
            }
    assert record["result_hash"] == _sha256(tmp_path / "demo" / "result.json")
    with connect(isolated_database) as connection:
        stored = connection.execute(
            "SELECT canonical_output_contract_version, canonical_result_hash FROM calculation_run"
        ).fetchall()
    assert stored == [("canonical-output-v2", record["result_hash"])]
    report = json.loads((tmp_path / "demo" / "report.json").read_text(encoding="utf-8"))
    assert report["run"]["canonical_output_contract_version"] == "canonical-output-v2"
    assert [row["instrument_id"] for row in report["candidates"]] == watchlist
    # the market section, labels and levels typed by hand above
    assert report["report_version"] == "report-v5"
    assert report["market"] == GATED_MARKET_SECTION
    for row in report["candidates"]:
        assert row["ranking"]["missing"] == [] and "context" not in row
        _assert_report_v3_labels(row["stages"], watchlisted=True)
    for row in report["instruments"]:
        _assert_report_v3_labels(row["stages"], watchlisted=False)
    counts = report["stage_counts"]
    assert [name for name, cell in counts.items() if "context" in cell] == [
        "accumulation",
        "consolidation",
        "sector",
    ]
    assert [row["context"] for row in report["sectors"]] == [CONTEXT_LABEL, CONTEXT_LABEL]
    [event] = [e for row in report["stage_6"]["rows"] for e in row["events"]]
    assert (event["event_kind"], event["reference_levels"]) == ("reclaim_observed", SYN_A1_LEVELS)
    page = (tmp_path / "demo" / "report.html").read_text(encoding="utf-8")
    assert page.index("<h2>Market gate (stage 5, once per run)</h2>") < page.index(
        "<h2>Outcome</h2>"
    )
    assert "<div>pivot_distance = 0.00400000 ratio — " + CONTEXT_LABEL + "</div>" in page
    replay_arguments = _replay(
        tmp_path / "demo" / "run.json", tmp_path / "replay", tmp_path / "raw", setup=False
    )
    assert swing.cli.main(replay_arguments) == 0
    replay = json.loads((tmp_path / "replay" / "replay.json").read_text(encoding="utf-8"))
    assert (replay["status"], replay["result_hash"]) == ("reproduced", record["result_hash"])
    replayed = json.loads((tmp_path / "replay" / "report.json").read_text(encoding="utf-8"))
    assert (replayed["report_version"], replayed["kind"]) == ("report-v5", "replay")
    assert replayed["market"] == GATED_MARKET_SECTION
    [observed] = [e for row in replayed["stage_6"]["rows"] for e in row["events"]]
    assert observed["reference_levels"] == SYN_A1_LEVELS
    assert observed["label"].startswith(
        "Replay observation of run run-fixed-1 — not a live entry signal"
    )
    capsys.readouterr()
    assert swing.cli.main(_verify(tmp_path / "demo", tmp_path / "replay")) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == f"equal: canonical-output-v2 {record['result_hash']}"


# --- a definition naming an index, end to end --------------------------------------------------

INDEX_MEMBERSHIP_FILE = "instruments/index_membership.csv"
SECTOR_MEMBERSHIP_FILE = "instruments/sector_membership.csv"
# the two sentences of the index-membership refusals
NOT_INDEX_MEMBER_TEXT = (
    "The stock holds no membership of the setup's index that is valid and known at the cutoff."
)
NO_INDEX_SOURCE_TEXT = "The run has no index-membership source, so the universe cannot be decided."


def _index_fixture(root: Path) -> Path:
    """A copy of the demo fixture with test_replay's hand index-membership file: SYN-A1 to SYN-A10
    bound to IDX-NDX from 2025-01-01, open, known since then, SYN-B1 and SYN-B2 in no binding; its
    entry in `inputs` sorted by (kind, ref, hash), its receipt the sector file's (a row is never
    ready after its raw object), the manifest hash recomputed with the plain json module. Returns
    the manifest path."""
    fixture = root / "fixture"
    shutil.copytree(MANIFEST.parent, fixture)
    data = _index_membership_file()
    (fixture / INDEX_MEMBERSHIP_FILE).write_bytes(data)
    document = json.loads((fixture / "manifest.json").read_text(encoding="utf-8"))
    document["inputs"].append(
        {
            "content_hash": hashlib.sha256(data).hexdigest(),
            "input_kind": "index_membership_file",
            "input_ref": INDEX_MEMBERSHIP_FILE,
        }
    )
    document["inputs"].sort(
        key=lambda item: (item["input_kind"], item["input_ref"], item["content_hash"])
    )
    receipts = document["fixture"]["inputs"]
    receipts[INDEX_MEMBERSHIP_FILE] = {
        **receipts[SECTOR_MEMBERSHIP_FILE],
        "description": "hand index bindings (#40)",
    }
    document["manifest_hash"] = plain_manifest_hash(document)
    (fixture / "manifest.json").write_text(json.dumps(document), encoding="utf-8")
    return fixture / "manifest.json"


@pytest.mark.postgres
@pytest.mark.parametrize("listed", [True, False], ids=["membership-file", "no-membership-file"])
def test_a_definition_naming_an_index_runs_from_demo_to_verify(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    listed: bool,
) -> None:
    """`swing demo` under the shipped definition plus `universe.index_ids` ["IDX-NDX"] (its hash
    recomputed), then `swing replay` and `swing verify`, on the demo copy with the hand membership
    file and on the demo dataset without one. With the file SYN-B1 and SYN-B2, the two stocks in
    no binding, are universe FAIL `universe_not_index_member` with nothing missing, and the
    watchlist is the fixture's SYN-A1 and SYN-A2; without it each SYN-A stock is UNKNOWN
    `index_membership_unknown` naming the membership (SYN-A8, the fixture's stock without its
    20-session dollar volume, naming that too, the membership first), no watchlist row and the
    insufficient-data headline. Its own database: the file keeps the shipped setup id and
    version."""
    _configure(monkeypatch, isolated_database)
    context = fixed_run_context()
    monkeypatch.setattr(swing.cli, "run_context", lambda: context)
    setup = tmp_path / "setup.json"
    shipped = json.loads(SETUP.read_text(encoding="utf-8"))
    universe = {**shipped["definition"]["universe"], "index_ids": ["IDX-NDX"]}
    setup.write_text(
        json.dumps(_with_definition_keys(shipped, {"universe": universe})), encoding="utf-8"
    )
    demo = _demo(
        tmp_path / "demo", tmp_path / "raw", _index_fixture(tmp_path) if listed else MANIFEST
    )
    demo[demo.index("--setup") + 1] = str(setup)
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    assert swing.cli.main(demo) == 0
    record = json.loads((tmp_path / "demo" / "run.json").read_text(encoding="utf-8"))
    result = json.loads((tmp_path / "demo" / "result.json").read_text(encoding="utf-8"))
    syn_a = [f"SYN-A{n}" for n in (1, 10, 2, 3, 4, 5, 6, 7, 8, 9)]  # the database's text order
    expected: list[tuple[str, str, str, list[str]]]
    if listed:
        expected = [
            ("SYN-B1", "fail", "universe_not_index_member", []),
            ("SYN-B2", "fail", "universe_not_index_member", []),
        ]
        watchlist, bindings, sentence = ["SYN-A1", "SYN-A2"], 10, NOT_INDEX_MEMBER_TEXT
    else:
        expected = [
            (
                name,
                "unknown",
                "index_membership_unknown",
                ["index_membership", "median_dollar_volume_20"]
                if name == "SYN-A8"
                else ["index_membership"],
            )
            for name in syn_a
        ]
        watchlist, bindings, sentence = [], 0, NO_INDEX_SOURCE_TEXT
    assert [row["instrument_id"] for row in result["snapshot"]["watchlist"]] == watchlist
    with connect(isolated_database) as connection:
        stored = connection.execute(
            "SELECT instrument_id, status, reason_code, missing FROM funnel_evaluation "
            "WHERE stage = 'universe' AND reason_code IN "
            "('universe_not_index_member', 'index_membership_unknown') ORDER BY instrument_id"
        ).fetchall()
        rows = connection.execute("SELECT count(*) FROM index_membership").fetchone()
    assert stored == expected
    assert rows == (bindings,)
    report = json.loads((tmp_path / "demo" / "report.json").read_text(encoding="utf-8"))
    assert report["outcome"]["kind"] == ("candidates" if listed else "insufficient_data")
    replay_arguments = _replay(
        tmp_path / "demo" / "run.json", tmp_path / "replay", tmp_path / "raw", setup=False
    )
    assert swing.cli.main(replay_arguments) == 0
    replay = json.loads((tmp_path / "replay" / "replay.json").read_text(encoding="utf-8"))
    assert (replay["status"], replay["result_hash"]) == ("reproduced", record["result_hash"])
    capsys.readouterr()
    assert swing.cli.main(_verify(tmp_path / "demo", tmp_path / "replay")) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == f"equal: canonical-output-v1 {record['result_hash']}"
    for side in ("demo", "replay"):
        assert sentence in (tmp_path / side / "report.json").read_text(encoding="utf-8"), side
        page = (tmp_path / side / "report.html").read_text(encoding="utf-8")
        assert sentence in html.unescape(page), side


# --- the shipped leader_reclaim file on its own dataset, end to end -----------------------------

LEADER_RECLAIM_MANIFEST = ROOT / "fixtures" / "leader_reclaim" / "manifest.json"
LEADER_RECLAIM_SETUP = ROOT / "setups" / "leader_reclaim_v1.json"
# the hand values of fixtures/leader_reclaim/README.md: MKT-IDX closes 649 over its EMA50 624.50
# (400 + i lags 24.5), MKT-VOL 15.50 under the file's 17; LR-1's event levels 130.20, 128 and
# 15,717,000 / 120,000; the texts as in GATED_MARKET_SECTION above; both legs pass by those
# values (649 > 624.50, 15.50 < 17)
LEADER_RECLAIM_MARKET_SECTION = {
    "statement": GATED_MARKET_SECTION["statement"],
    "index": {
        "value": {"name": "market_index_close", "unit": "price", "value": "649.00000000"},
        "edge": "strictly above",
        "reference": {"name": "market_index_ema_50", "unit": "price", "value": "624.50000000"},
        "missing": [],
        "status": "pass",
    },
    "volatility": {
        "value": {"name": "volatility_close", "unit": "price", "value": "15.50000000"},
        "edge": "strictly below",
        "reference": {"name": "max_volatility_close", "unit": "price", "value": "17.00000000"},
        "missing": [],
        "status": "pass",
    },
    "reason_code": None,
    "reason_text": None,
}
# the README's table as the gate funnel's counts: six stocks reach the universe (the four etf rows
# reach no step), where LR-1 to LR-5 pass and LR-X fails; LR-1 and LR-3 lead, the open market
# passes both and both pass stage 5
LEADER_RECLAIM_FUNNEL = {
    "steps": [
        {"step": "universe", "reached": 6, "passed": 5, "failed": 1, "unknown": 0},
        {"step": "leader", "reached": 5, "passed": 2, "failed": 3, "unknown": 0},
        {"step": "market", "reached": 2, "passed": 2, "failed": 0, "unknown": 0},
        {"step": "setup", "reached": 2, "passed": 2, "failed": 0, "unknown": 0},
    ],
    "context": ["sector", "consolidation", "accumulation"],
}
LR_1_LEVELS = {
    "label": "Reference levels for the trader's stop; no trade is simulated.",
    "missing": [],
    "previous_session_low": "128.00000000",
    "session_low_to_signal": "130.20000000",
    "session_vwap_to_signal": "130.97500000",
    "vwap_label": "Approximate session VWAP, not a traded VWAP.",
}


@pytest.mark.postgres
def test_the_leader_reclaim_file_runs_on_its_dataset_from_demo_to_verify(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`swing demo` on the leader_reclaim file and dataset stores a `canonical-output-v2` run
    whose result.json hashes to the pinned `LEADER_RECLAIM_RESULT_HASH`; `swing replay`
    reproduces it and `swing verify` prints `equal`. The report holds the 13 base keys plus
    `market` and `funnel`, the market section with the README's values, the watchlist LR-1 then
    LR-3, LR-1's pivot distance 1/131 labelled context in the page and LR-1's one event with its
    levels. Its own database: one database per definition."""
    _configure(monkeypatch, isolated_database)
    context = fixed_run_context()
    monkeypatch.setattr(swing.cli, "run_context", lambda: context)
    demo = _demo(tmp_path / "demo", tmp_path / "raw", LEADER_RECLAIM_MANIFEST)
    demo[demo.index("--setup") + 1] = str(LEADER_RECLAIM_SETUP)
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    assert swing.cli.main(demo) == 0
    record = json.loads((tmp_path / "demo" / "run.json").read_text(encoding="utf-8"))
    result = json.loads((tmp_path / "demo" / "result.json").read_text(encoding="utf-8"))
    result_hash = _sha256(tmp_path / "demo" / "result.json")
    assert result_hash == LEADER_RECLAIM_RESULT_HASH
    assert record["result_hash"] == result_hash
    assert record["manifest"]["canonical_output_contract_version"] == "canonical-output-v2"
    assert result["canonical_output_contract_version"] == "canonical-output-v2"
    assert record["configuration"]["market_instruments"] == {
        "index": "MKT-IDX",
        "volatility": "MKT-VOL",
    }
    assert [row["instrument_id"] for row in result["snapshot"]["watchlist"]] == ["LR-1", "LR-3"]
    assert (tmp_path / "demo" / "setup.json").read_bytes() == LEADER_RECLAIM_SETUP.read_bytes()
    with connect(isolated_database) as connection:
        stored = connection.execute(
            "SELECT setup_id, canonical_output_contract_version, canonical_result_hash "
            "FROM calculation_run"
        ).fetchall()
    assert stored == [("leader_reclaim", "canonical-output-v2", result_hash)]
    report = json.loads((tmp_path / "demo" / "report.json").read_text(encoding="utf-8"))
    assert set(report) == REPORT_KEYS | {"market", "funnel"}
    assert (report["report_version"], report["outcome"]["kind"]) == ("report-v5", "candidates")
    assert report["market"] == LEADER_RECLAIM_MARKET_SECTION
    assert [row["instrument_id"] for row in report["candidates"]] == ["LR-1", "LR-3"]
    for row in report["candidates"]:
        _assert_report_v3_labels(row["stages"], watchlisted=True)
    for row in report["instruments"]:
        _assert_report_v3_labels(row["stages"], watchlisted=False)
    counts = report["stage_counts"]
    assert [name for name, cell in counts.items() if "context" in cell] == [
        "accumulation",
        "consolidation",
        "sector",
    ]
    assert [row["context"] for row in report["sectors"]] == [CONTEXT_LABEL]
    [event] = [e for row in report["stage_6"]["rows"] for e in row["events"]]
    assert (event["instrument_id"], event["reference_levels"]) == ("LR-1", LR_1_LEVELS)
    page = (tmp_path / "demo" / "report.html").read_text(encoding="utf-8")
    assert page.index("<h2>Market gate (stage 5, once per run)</h2>") < page.index(
        "<h2>Outcome</h2>"
    )
    assert "<div>pivot_distance = 0.00763359 ratio — " + CONTEXT_LABEL + "</div>" in page
    replay_arguments = _replay(
        tmp_path / "demo" / "run.json", tmp_path / "replay", tmp_path / "raw", setup=False
    )
    assert swing.cli.main(replay_arguments) == 0
    replay = json.loads((tmp_path / "replay" / "replay.json").read_text(encoding="utf-8"))
    assert (replay["status"], replay["result_hash"]) == ("reproduced", result_hash)
    replayed = json.loads((tmp_path / "replay" / "report.json").read_text(encoding="utf-8"))
    assert (replayed["report_version"], replayed["kind"]) == ("report-v5", "replay")
    assert replayed["market"] == LEADER_RECLAIM_MARKET_SECTION
    assert replayed["funnel"] == report["funnel"] == LEADER_RECLAIM_FUNNEL
    [observed] = [e for row in replayed["stage_6"]["rows"] for e in row["events"]]
    assert observed["reference_levels"] == LR_1_LEVELS
    assert observed["label"].startswith(
        "Replay observation of run run-fixed-1 — not a live entry signal"
    )
    capsys.readouterr()
    assert swing.cli.main(_verify(tmp_path / "demo", tmp_path / "replay")) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == f"equal: canonical-output-v2 {result_hash}"


# the leader_reclaim README's "Instruments, memberships and files", listed by hand
LEADER_RECLAIM_FILES = (
    *(
        f"bars/daily/{instrument}.{basis}.csv"
        for instrument in (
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
        )
        for basis in ("raw", "split_adjusted", "total_return")
    ),
    "bars/minute/LR-1.2026-08-14.csv",
    "bars/minute/LR-3.2026-08-14.csv",
    "instruments/instruments.csv",
    "instruments/identifier_history.csv",
    "instruments/sector_membership.csv",
    "instruments/index_membership.csv",
    "text/note-0001.md",
    "text/note-0001.claim.json",
    "corporate_actions.csv",
)


@pytest.mark.postgres
def test_the_demo_names_every_raw_object_it_stored(
    isolated_database: DatabaseSettings, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The leader_reclaim run stores 40 objects, counted by hand: the README's file list gives the
    manifest's 38 inputs (10 instruments on 3 bases, 2 minute files, 4 reference files, the note
    and its claim); of the data-only files the run archives only the corporate actions
    (sessions.csv is "not loaded, calendars/nyse-v1.json reproduces it"), beside the calendar it
    reads. The result names exactly the objects the run's fresh archive holds."""
    fixture = LEADER_RECLAIM_MANIFEST.parent
    expected = frozenset({_sha256(fixture / name) for name in LEADER_RECLAIM_FILES})
    expected |= {_sha256(CALENDAR)}
    assert len(expected) == 40
    _configure(monkeypatch, isolated_database)
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    result = swing.runs.run_demo(
        manifest=LEADER_RECLAIM_MANIFEST,
        output=tmp_path / "demo",
        raw_dir=tmp_path / "raw",
        schema_dir=SCHEMA_DIR,
        setup_path=LEADER_RECLAIM_SETUP,
        calendar_path=CALENDAR,
        settings=isolated_database,
        context=fixed_run_context(),
    )
    archived = frozenset(path.name for path in (tmp_path / "raw").glob("*/*"))
    assert (result.stored, archived) == (expected, expected)


@pytest.mark.postgres
def test_the_demo_returns_the_engine_s_session_and_market_gate(
    isolated_database: DatabaseSettings, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The leader_reclaim README's hand values: `d` is 2026-08-13; MKT-IDX closes 649 over its
    EMA50 624.50 and MKT-VOL 15.50 under 17, so both legs pass and the gate is open; the
    watchlist is LR-1 and LR-3, and LR-1's reclaim is the run's one event."""
    _configure(monkeypatch, isolated_database)
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    result = swing.runs.run_demo(
        manifest=LEADER_RECLAIM_MANIFEST,
        output=tmp_path / "demo",
        raw_dir=tmp_path / "raw",
        schema_dir=SCHEMA_DIR,
        setup_path=LEADER_RECLAIM_SETUP,
        calendar_path=CALENDAR,
        settings=isolated_database,
        context=fixed_run_context(),
    )
    assert result.session_date == date(2026, 8, 13)
    assert result.market is not None
    assert (result.market.legs, result.market.status, result.market.reason_code) == (
        MarketLegs(index=StageStatus.PASS, volatility=StageStatus.PASS),
        StageStatus.PASS,
        None,
    )
    assert (result.candidates, result.events_recorded_here) == (2, 1)


# --- the shipped momentum_breakout file on its own dataset, end to end ---------------------------

MOMENTUM_BREAKOUT_MANIFEST = ROOT / "fixtures" / "momentum_breakout" / "manifest.json"
MOMENTUM_BREAKOUT_SETUP = ROOT / "setups" / "momentum_breakout_v1.json"
# fixtures/momentum_breakout/README.md's gate funnel: eight stocks reach the universe (the two etf
# rows reach no step), MB-X fails there; MB-3 fails the move, MB-7 is unknown on its gap; MB-4 and
# MB-5 fail the base; MB-6's stop is wider than its ADR
MOMENTUM_BREAKOUT_FUNNEL = {
    "steps": [
        {"step": "universe", "reached": 8, "passed": 7, "failed": 1, "unknown": 0},
        {"step": "move", "reached": 7, "passed": 5, "failed": 1, "unknown": 1},
        {"step": "base", "reached": 5, "passed": 3, "failed": 2, "unknown": 0},
        {"step": "setup", "reached": 3, "passed": 2, "failed": 1, "unknown": 0},
    ],
    "context": ["sector", "accumulation"],
}
# the README's trigger and stop of the two passing stocks, MB-2 and MB-1
MOMENTUM_BREAKOUT_SIGNAL_TEXTS = (b"137.50000000", b"136.50000000")


@pytest.mark.postgres
def test_the_momentum_breakout_file_runs_on_its_dataset_from_demo_to_verify(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`swing demo` on the momentum_breakout file and dataset stores a daily-only
    `canonical-output-v3` run (no stage 6: no reclaim configuration, its as_of the daily cutoff)
    whose result.json hashes to the pinned `MOMENTUM_BREAKOUT_RESULT_HASH`; `swing replay`
    reproduces it from the frozen setup.json and `swing verify` prints `equal` with that sha256.
    Both reports are `report-v6` with the README's funnel, the watchlist MB-2 then MB-1 and the
    README's gain-rank counts (MB-2 first over 60 sessions at 42.2/95 - 1);
    neither rendering holds their trigger or stop text, nor the JSON a key named for a level or a
    trade, on real-sized windows."""
    _configure(monkeypatch, isolated_database)
    monkeypatch.setattr(swing.cli, "run_context", fixed_run_context)
    demo = _demo(tmp_path / "demo", tmp_path / "raw", MOMENTUM_BREAKOUT_MANIFEST)
    demo[demo.index("--setup") + 1] = str(MOMENTUM_BREAKOUT_SETUP)
    assert swing.cli.main(["db", "upgrade", "--migrations-dir", str(MIGRATIONS_DIR)]) == 0
    assert swing.cli.main(demo) == 0
    record = json.loads((tmp_path / "demo" / "run.json").read_text(encoding="utf-8"))
    result = json.loads((tmp_path / "demo" / "result.json").read_text(encoding="utf-8"))
    result_hash = _sha256(tmp_path / "demo" / "result.json")
    assert result_hash == MOMENTUM_BREAKOUT_RESULT_HASH
    assert record["result_hash"] == result_hash
    assert record["manifest"]["canonical_output_contract_version"] == "canonical-output-v3"
    assert record["manifest"]["as_of"] == "2026-08-27T20:05:00.000000Z"
    assert record["configuration"]["reclaim"] is None
    assert (result["canonical_output_contract_version"], result["reclaim"]) == (
        "canonical-output-v3",
        None,
    )
    assert [row["instrument_id"] for row in result["snapshot"]["watchlist"]] == ["MB-2", "MB-1"]
    setup_bytes = (tmp_path / "demo" / "setup.json").read_bytes()
    assert setup_bytes == MOMENTUM_BREAKOUT_SETUP.read_bytes()
    with connect(isolated_database) as connection:
        stored = connection.execute(
            "SELECT setup_id, canonical_output_contract_version, canonical_result_hash "
            "FROM calculation_run"
        ).fetchall()
    assert stored == [("momentum_breakout", "canonical-output-v3", result_hash)]
    replay_arguments = _replay(
        tmp_path / "demo" / "run.json", tmp_path / "replay", tmp_path / "raw", setup=False
    )
    assert swing.cli.main(replay_arguments) == 0
    replay = json.loads((tmp_path / "replay" / "replay.json").read_text(encoding="utf-8"))
    assert (replay["status"], replay["result_hash"]) == ("reproduced", result_hash)
    for side, kind in (("demo", "original"), ("replay", "replay")):
        report = json.loads((tmp_path / side / "report.json").read_text(encoding="utf-8"))
        assert (report["report_version"], report["kind"]) == ("report-v6", kind)
        assert report["funnel"] == MOMENTUM_BREAKOUT_FUNNEL
        assert [row["instrument_id"] for row in report["candidates"]] == ["MB-2", "MB-1"]
        ranks = report["gain_ranks"]
        assert [(w["window"], w["ranked"], w["unknown"]) for w in ranks] == [
            (20, 7, 0),
            (60, 6, 1),
            (120, 6, 1),
        ]
        assert {"instrument_id": "MB-2", "value": "0.44421053", "rank": 1} in ranks[1]["ranks"]
        names = [key.rsplit("/", 1)[1] for key in _keys(report)]
        assert [n for n in names if any(part in n for part in FORBIDDEN_KEY_PARTS)] == []
        assert [n for n in names if n in FORBIDDEN_KEYS] == []
        for name in ("report.json", "report.html"):
            rendering = (tmp_path / side / name).read_bytes()
            assert [t for t in MOMENTUM_BREAKOUT_SIGNAL_TEXTS if t in rendering] == [], name
    capsys.readouterr()
    assert swing.cli.main(_verify(tmp_path / "demo", tmp_path / "replay")) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == f"equal: canonical-output-v3 {result_hash}"


def test_a_stage_6_cutoff_is_refused_for_a_setup_without_stage_6_before_any_database_work(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The momentum_breakout file has no stage 6, so an explicit `--as-of` names a cutoff no
    stage reads: exit 1 naming it, no connection, no output set."""
    _configure(monkeypatch, DatabaseSettings("127.0.0.1", 1, "probe", "probe", "not-a-real-secret"))
    _no_connection(monkeypatch)
    demo = _demo(tmp_path / "demo", tmp_path / "raw", MOMENTUM_BREAKOUT_MANIFEST)
    demo[demo.index("--setup") + 1] = str(MOMENTUM_BREAKOUT_SETUP)
    assert swing.cli.main([*demo, "--as-of", "2026-08-28T20:05:00Z"]) == 1
    error = capsys.readouterr().err
    assert error == (
        "swing: setup momentum_breakout v1 has no stage 6, so a run takes no stage-6 cutoff "
        "(--as-of)\n"
    )
    assert not (tmp_path / "demo").exists()


# --- verify: differences and missing evidence ------------------------------------------------


@pytest.mark.postgres
def test_verify_lists_the_path_of_a_consistent_but_different_replay(
    sets: _Sets, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    moved = tmp_path / "moved"
    shutil.copytree(sets.replay, moved)
    result = json.loads((moved / "result.json").read_text(encoding="utf-8"))
    result["reclaim"]["evaluations"][0]["events"][0]["close"] = "100.60000000"
    (moved / "result.json").write_bytes(_canonical(result))
    replay = json.loads((moved / "replay.json").read_text(encoding="utf-8"))
    replay["result_hash"] = _sha256(moved / "result.json")
    replay["status"] = "diverged"
    (moved / "replay.json").write_bytes(_canonical(replay))
    assert swing.cli.main(_verify(sets.demo, moved)) == 1
    out = capsys.readouterr().out
    assert 'reclaim.evaluations[0].events[0].close: left="100.50000000" right="100.60000000"' in out


@pytest.mark.postgres
def test_a_damaged_archive_object_leaves_a_replay_with_no_result_and_verify_fails(
    sets: _Sets, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    raw = tmp_path / "raw"
    shutil.copytree(sets.raw, raw)
    output = tmp_path / "replay"
    assert swing.cli.main(_replay(sets.demo / "run.json", output, raw)) == 0
    assert (output / "result.json").is_file()
    calendar = _sha256(CALENDAR)
    (raw / calendar[:2] / calendar).write_bytes(b"{}")
    capsys.readouterr()
    assert swing.cli.main(_replay(sets.demo / "run.json", output, raw)) == 1
    assert "non_reproducible" in capsys.readouterr().out
    assert not (output / "result.json").exists()
    replay = json.loads((output / "replay.json").read_text(encoding="utf-8"))
    assert replay["status"] == "non_reproducible" and replay["result_hash"] is None
    assert swing.cli.main(_verify(sets.demo, output)) == 1
    assert "right has no result: non_reproducible" in capsys.readouterr().out


@pytest.mark.postgres
def test_a_tampered_result_fails_verify_without_a_traceback(
    sets: _Sets, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tampered = tmp_path / "tampered"
    shutil.copytree(sets.demo, tampered)
    body = (tampered / "result.json").read_bytes().replace(b'"SYN-A1"', b'"SYN-A9"', 1)
    (tampered / "result.json").write_bytes(body)
    assert swing.cli.main(_verify(tampered, sets.replay)) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and "hashes to" in captured.err
    assert "Traceback" not in captured.err


# --- refusals before any work ----------------------------------------------------------------


@pytest.mark.postgres
def test_an_output_that_is_not_an_artifact_directory_is_refused_before_any_database_work(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _configure(monkeypatch, sets.settings)
    runs = "SELECT count(*) FROM calculation_run"
    before = _count(sets.settings, runs)
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    (foreign / "notes.txt").write_text("keep", encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    for output, named in ((foreign, "notes.txt"), (ROOT, "not part of"), (link, "symlink")):
        assert swing.cli.main(_demo(output, tmp_path / "raw")) == 1
        captured = capsys.readouterr()
        assert captured.err.startswith("swing: ") and named in captured.err
    assert _count(sets.settings, runs) == before
    assert not (tmp_path / "raw").exists()


@pytest.mark.postgres
def test_a_replay_never_overwrites_the_demo_set_it_replays(
    sets: _Sets, capsys: pytest.CaptureFixture[str]
) -> None:
    before = (sets.demo / "run.json").read_bytes()
    assert swing.cli.main(_replay(sets.demo / "run.json", sets.demo, sets.raw)) == 1
    assert "run.json" in capsys.readouterr().err
    assert (sets.demo / "run.json").read_bytes() == before


@pytest.mark.postgres
def test_a_replay_without_setup_reads_the_setup_json_the_run_froze(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # a current setups/ file that is not even JSON: the default must never read it
    (tmp_path / "setups").mkdir()
    (tmp_path / "setups" / "base_reclaim_v1.json").write_text("{not json", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "out"
    assert swing.cli.main(_replay(sets.demo / "run.json", output, sets.raw, setup=False)) == 0
    assert (output / "setup.json").read_bytes() == (sets.demo / "setup.json").read_bytes()
    assert (output / "result.json").read_bytes() == (sets.demo / "result.json").read_bytes()
    replay = json.loads((output / "replay.json").read_text(encoding="utf-8"))
    assert replay["status"] == "reproduced"
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    assert report["run"]["setup"]["matches_record"] is True


@pytest.mark.postgres
def test_a_run_record_without_its_setup_json_needs_an_explicit_setup(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # the repository's current setups/base_reclaim_v1.json exists here and must not stand in
    monkeypatch.chdir(ROOT)
    alone = tmp_path / "alone"
    alone.mkdir()
    shutil.copyfile(sets.demo / "run.json", alone / "run.json")
    assert swing.cli.main(_replay(alone / "run.json", tmp_path / "out", sets.raw, setup=False)) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and captured.err.count("\n") == 1
    assert "setup.json" in captured.err and "--setup" in captured.err
    assert not (tmp_path / "out").exists()


@pytest.mark.postgres
def test_a_missing_setup_schema_is_exit_one_without_a_traceback(
    sets: _Sets, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = _replay(sets.demo / "run.json", tmp_path / "out", sets.raw)
    arguments[arguments.index("--schema-dir") + 1] = str(tmp_path)
    assert swing.cli.main(arguments) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and "setup.schema.json" in captured.err
    assert "Traceback" not in captured.err


@pytest.mark.postgres
def test_a_data_only_file_that_does_not_parse_is_exit_one_naming_it(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _configure(monkeypatch, sets.settings)
    copy = tmp_path / "fixture"
    shutil.copytree(MANIFEST.parent, copy)
    broken = b"not,a,corporate,action,file\n"
    (copy / "corporate_actions.csv").write_bytes(broken)
    document = json.loads((copy / "manifest.json").read_text(encoding="utf-8"))
    for item in document["fixture"]["data_only_files"]:
        if item["input_ref"] == "corporate_actions.csv":
            item["content_hash"] = hashlib.sha256(broken).hexdigest()
    (copy / "manifest.json").write_text(json.dumps(document), encoding="utf-8")
    assert swing.cli.main(_demo(tmp_path / "out", tmp_path / "raw", copy / "manifest.json")) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and "corporate actions" in captured.err
    assert "Traceback" not in captured.err
    assert not (tmp_path / "out").exists()


@pytest.mark.postgres
def test_the_demo_records_the_loaded_calendar_and_the_installed_tzdata_release(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # The manifest's versions are the loaded file's and the installed package's, never
    # constants. A calendar file of another version (the same definition, so the same
    # definition hash) and another IANA release on the package reach run.json unchanged,
    # and the canonical result, which holds neither, stays the baseline.
    _configure(monkeypatch, sets.settings)
    document = json.loads(CALENDAR.read_text(encoding="utf-8"))
    document["calendar_version"] = "nyse-v2"
    other = tmp_path / "nyse-v2.json"
    other.write_text(json.dumps(document), encoding="utf-8")
    monkeypatch.setattr("tzdata.IANA_VERSION", "2099z")
    arguments = _demo(tmp_path / "out", sets.raw)
    arguments[arguments.index("--calendar") + 1] = str(other)
    assert swing.cli.main(arguments) == 0
    record = json.loads((tmp_path / "out" / "run.json").read_text(encoding="utf-8"))
    assert (record["manifest"]["calendar_version"], record["manifest"]["tzdata_version"]) == (
        "nyse-v2",
        "2099z",
    )
    assert record["configuration"]["calendar_hash"] == _sha256(other)
    assert record["result_hash"] == BASELINE_RESULT_HASH


@pytest.mark.postgres
def test_a_calendar_file_that_does_not_load_is_refused_before_any_database_work(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _configure(monkeypatch, sets.settings)
    runs = "SELECT count(*) FROM calculation_run"
    before = _count(sets.settings, runs)
    document = json.loads(CALENDAR.read_text(encoding="utf-8"))
    document["definition"]["holidays"][0]["date"] = "2025-09-02"  # fits the schema, not the hash
    changed = tmp_path / "changed-calendar.json"
    changed.write_text(json.dumps(document), encoding="utf-8")
    arguments = _demo(tmp_path / "out", tmp_path / "raw")
    arguments[arguments.index("--calendar") + 1] = str(changed)
    assert swing.cli.main(arguments) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and captured.err.count("\n") == 1
    assert "changed-calendar.json" in captured.err and "definition_hash" in captured.err
    assert _count(sets.settings, runs) == before
    assert list(tmp_path.iterdir()) == [changed]


# --- untrusted texts are printed escaped -----------------------------------------------------


@pytest.mark.postgres
def test_verify_prints_every_untrusted_text_escaped(
    sets: _Sets, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # a directory name that is not UTF-8 (a surrogate escape) and a replay set whose problem
    # and run id hold terminal control sequences
    odd = tmp_path / ("demo" + os.fsdecode(b"\xff"))
    shutil.copytree(sets.demo, odd)
    hostile = tmp_path / "hostile"
    shutil.copytree(sets.replay, hostile)
    (hostile / "result.json").unlink()
    replay = json.loads((hostile / "replay.json").read_text(encoding="utf-8"))
    replay["status"] = "non_reproducible"
    replay["result_hash"] = None
    replay["problems"] = ["bar_file x.csv: \x1b[2J\x1b[31mforged"]
    replay["replay"]["calculation_run_id"] = "run-\x1b]0;title\x07"
    (hostile / "replay.json").write_bytes(_canonical(replay))
    assert swing.cli.main(_verify(odd, hostile)) == 1
    out = capsys.readouterr().out
    assert "\x1b" not in out and "\x07" not in out and "\udcff" not in out
    run_id = json.loads((sets.demo / "run.json").read_text(encoding="utf-8"))["execution"][
        "calculation_run_id"
    ]
    assert f"left: run {run_id} ({tmp_path}/demo\\udcff)\n" in out
    assert "right: replay run-\\x1b]0;title\\x07 of run " in out
    assert "right has no result: non_reproducible\n" in out
    assert "  bar_file x.csv: \\x1b[2J\\x1b[31mforged\n" in out
    # a difference path is a key of a consistent result: its control character is escaped too
    keyed = tmp_path / "keyed"
    shutil.copytree(sets.replay, keyed)
    result = json.loads((keyed / "result.json").read_text(encoding="utf-8"))
    result["reclaim"]["evaluations"][0]["\x1b[2J"] = 1
    (keyed / "result.json").write_bytes(_canonical(result))
    replay = json.loads((keyed / "replay.json").read_text(encoding="utf-8"))
    replay["result_hash"] = _sha256(keyed / "result.json")
    replay["status"] = "diverged"
    (keyed / "replay.json").write_bytes(_canonical(replay))
    assert swing.cli.main(_verify(sets.demo, keyed)) == 1
    out = capsys.readouterr().out
    assert "\x1b" not in out
    assert "\\x1b[2J" in out and "different: 1 difference(s)" in out


# --- the demo's cutoffs and a failure after the commit ---------------------------------------


@pytest.mark.postgres
def test_a_stage_6_cutoff_before_the_daily_cutoff_is_refused_before_any_run(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _configure(monkeypatch, sets.settings)
    runs = "SELECT count(*) FROM calculation_run"
    before = _count(sets.settings, runs)
    arguments = [
        *_demo(tmp_path / "out", tmp_path / "raw"),
        "--snapshot-as-of",
        "2026-08-27T20:05:00Z",
        "--as-of",
        "2026-08-27T20:00:00Z",
    ]
    assert swing.cli.main(arguments) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and captured.err.count("\n") == 1
    assert "2026-08-27T20:00:00" in captured.err and "2026-08-27T20:05:00" in captured.err
    assert _count(sets.settings, runs) == before
    assert list(tmp_path.iterdir()) == []


@pytest.mark.postgres
def test_a_mid_session_stage_6_cutoff_records_an_open_reclaim_state(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configure(monkeypatch, sets.settings)
    output = tmp_path / "mid"
    assert swing.cli.main([*_demo(output, sets.raw), "--as-of", MID_SESSION_AS_OF]) == 0
    record = json.loads((output / "run.json").read_text(encoding="utf-8"))
    assert record["manifest"]["as_of"] == "2026-08-28T15:10:00.000000Z"
    assert record["configuration"]["snapshot_as_of"] == "2026-08-27T20:05:00.000000Z"
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    rows = {row["instrument_id"]: row for row in report["stage_6"]["rows"]}
    row = rows["SYN-A1"]
    assert (row["state"], row["final"], row["finality"]) == ("lost", False, "stored")
    assert [bar["close"] for bar in row["bars"]] == MID_SESSION_CLOSES
    assert row["events"] == []
    assert (rows["SYN-A2"]["state"], rows["SYN-A2"]["final"]) == ("above", False)
    page = (output / "report.html").read_text(encoding="utf-8")
    assert "open, may still change (stored)" in page and "final (stored)" not in page


@pytest.mark.postgres
def test_a_write_failure_after_the_commit_names_the_stored_run(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _configure(monkeypatch, sets.settings)

    def refuse(staged: StagedOutput, files: Mapping[str, bytes]) -> None:
        raise ArtifactError("the disk is full")

    # the typed writer's checks pass; the staging write it ends in fails
    monkeypatch.setattr(swing.reporting.artifacts, "commit_output", refuse)
    assert swing.cli.main(_demo(tmp_path / "late", sets.raw)) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and captured.err.count("\n") == 1
    assert "the disk is full" in captured.err and "Traceback" not in captured.err
    match = re.search(r"run (run-[0-9a-f]{32}) is stored, but", captured.err)
    assert match is not None
    assert _stored_runs(sets.settings, match.group(1)) == 1
    assert list(tmp_path.iterdir()) == []


@pytest.mark.postgres
def test_a_claim_schema_that_breaks_before_the_note_projection_is_exit_one_naming_it(
    sets: _Sets, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Ingestion and the note projection read the claim schema from the same path, so the one knob
    that lets ingestion read the shipped schema and the projection a broken one is the file name
    `swing.runs` binds; it is a test knob, not a seam. The loader's error is a `ValueError`, which
    `note_input` turns into the `CommandError` that `run_demo` reports as the stored run's
    `ArtifactError`."""
    _configure(monkeypatch, sets.settings)
    schema_dir = tmp_path / "schemas"
    shutil.copytree(SCHEMA_DIR, schema_dir)
    (schema_dir / "broken.schema.json").write_text('{"type": 12}', encoding="utf-8")
    monkeypatch.setattr(swing.runs, "CLAIM_SCHEMA_FILE_NAME", "broken.schema.json")
    arguments = _demo(tmp_path / "note", sets.raw)
    arguments[arguments.index("--schema-dir") + 1] = str(schema_dir)
    assert swing.cli.main(arguments) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: run run-") and captured.err.count("\n") == 1
    assert captured.err.endswith(
        f"the source note cannot be rendered: {schema_dir / 'broken.schema.json'}: cannot load "
        "the JSON schema: $.type: 12 is not valid under any of the given schemas\n"
    )
    assert "Traceback" not in captured.err
    match = re.search(r"run (run-[0-9a-f]{32}) is stored, but", captured.err)
    assert match is not None
    assert _stored_runs(sets.settings, match.group(1)) == 1
    assert not (tmp_path / "note").exists()


# --- the defaults, from the repository root --------------------------------------------------


@pytest.mark.postgres
def test_demo_replay_and_verify_run_on_their_defaults(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _configure(monkeypatch, isolated_database)
    monkeypatch.chdir(ROOT)
    monkeypatch.setenv("SWING_RAW_DIR", str(tmp_path / "raw"))
    monkeypatch.setenv("SWING_ARTIFACT_DIR", str(tmp_path / "artifacts"))
    demo = tmp_path / "artifacts" / "demo"
    replay = tmp_path / "artifacts" / "replay"
    assert swing.cli.main(["db", "upgrade"]) == 0
    assert swing.cli.main(["demo", "--manifest", "fixtures/demo/manifest.json"]) == 0
    assert f"artifacts {demo}\n" in capsys.readouterr().out
    assert swing.cli.main(["replay", "--run-manifest", str(demo / "run.json")]) == 0
    assert f"artifacts {replay}\n" in capsys.readouterr().out
    assert swing.cli.main(_verify(demo, replay)) == 0
    assert f"equal: canonical-output-v1 {BASELINE_RESULT_HASH}" in capsys.readouterr().out
    assert {path.name for path in demo.iterdir()} == DEMO_FILES
    assert {path.name for path in replay.iterdir()} == REPLAY_FILES
    assert (demo / "setup.json").read_bytes() == SETUP.read_bytes()
    assert (tmp_path / "raw").is_dir()


def test_missing_or_malformed_inputs_exit_one_naming_them(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _configure(monkeypatch, DatabaseSettings("127.0.0.1", 1, "probe", "probe", "not-a-real-secret"))
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    cases = [
        (_demo(tmp_path / "a", tmp_path / "raw", tmp_path / "absent.json"), "absent.json"),
        (_demo(tmp_path / "b", tmp_path / "raw", tmp_path / "bad.json"), "bad.json"),
        (_replay(tmp_path / "absent.json", tmp_path / "c", tmp_path / "raw"), "absent.json"),
        (_replay(tmp_path / "bad.json", tmp_path / "d", tmp_path / "raw"), "bad.json"),
        (_verify(tmp_path / "absent", tmp_path / "e"), "absent"),
    ]
    for arguments, named in cases:
        assert swing.cli.main(arguments) == 1
        captured = capsys.readouterr()
        assert captured.err.startswith("swing: ") and named in captured.err
        assert "Traceback" not in captured.err


def test_the_demo_without_database_settings_exits_two_before_writing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _unconfigure(monkeypatch)
    assert swing.cli.main(_demo(tmp_path / "out", tmp_path / "raw")) == 2
    assert "POSTGRES_PASSWORD" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_help_names_the_demo_replay_and_verify_flags_without_a_database(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _no_connection(monkeypatch)
    for command, flags in (
        (
            "demo",
            (
                "--manifest",
                "--output",
                "--raw-dir",
                "--setup",
                "--calendar",
                "--snapshot-as-of",
                "--as-of",
            ),
        ),
        ("replay", ("--run-manifest", "--output", "--raw-dir", "--setup", "--schema-dir")),
        ("verify", ("--left", "--right")),
    ):
        with pytest.raises(SystemExit) as excinfo:
            swing.cli.main([command, "--help"])
        assert excinfo.value.code == 0
        out = capsys.readouterr().out
        for flag in flags:
            assert flag in out


def test_an_undecodable_path_is_one_escaped_error_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    odd = tmp_path / ("absent" + os.fsdecode(b"\xff"))
    assert swing.cli.main(_verify(odd, tmp_path / "e")) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and captured.err.count("\n") == 1
    assert f"{tmp_path}/absent\\udcff" in captured.err and "\udcff" not in captured.err
    assert "Traceback" not in captured.err


def test_an_encoding_failure_is_one_error_line_never_a_traceback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(left: Path, right: Path) -> None:
        raise UnicodeEncodeError("utf-8", "\udcff", 0, 1, "surrogates not allowed")

    monkeypatch.setattr(swing.cli, "run_verify", fail)
    assert swing.cli.main(_verify(tmp_path / "a", tmp_path / "b")) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("swing: ") and captured.err.count("\n") == 1
    assert "surrogates not allowed" in captured.err and "Traceback" not in captured.err


def test_replay_prints_its_problems_and_output_escaped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / ("out" + os.fsdecode(b"\xff"))

    def replayed(**arguments: object) -> ReplayResult:
        return ReplayResult(
            status=ReplayStatus.NON_REPRODUCIBLE,
            problems=("bar_file \x1b[2Jx.csv: missing\x9b",),
            replay_run_id="run-0",
            output=output,
        )

    monkeypatch.setattr(swing.cli, "run_replay", replayed)
    monkeypatch.setattr(swing.cli, "run_context", lambda: None)
    assert swing.cli.main(_replay(tmp_path / "run.json", output, tmp_path / "raw")) == 1
    out = capsys.readouterr().out
    assert "\x1b" not in out and "\x9b" not in out and "\udcff" not in out
    assert "  bar_file \\x1b[2Jx.csv: missing\\x9b\n" in out
    assert f"artifacts {tmp_path}/out\\udcff\n" in out


# --- no dev-only runtime import --------------------------------------------------------------


def _top_level_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None and node.level == 0:
            names.add(node.module.split(".")[0])
    return names


def test_the_runtime_imports_only_the_standard_library_and_the_declared_dependencies() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    declared = {
        entry.split("[")[0].split(">")[0].split("<")[0].split("=")[0].strip()
        for entry in project["dependencies"]
    }
    assert declared == DECLARED_RUNTIME
    allowed = set(sys.stdlib_module_names) | {"swing"} | DECLARED_RUNTIME
    for path in sorted((ROOT / "src" / "swing").rglob("*.py")):
        outside = _top_level_imports(path) - allowed
        assert (path.relative_to(ROOT).as_posix(), outside) == (
            path.relative_to(ROOT).as_posix(),
            set(),
        )
