"""Independent references for the artifact sets of `swing demo` and `swing replay` and for the
comparison `swing verify` runs (issue #5); no database is involved.

Every set the staging, reader and verify tests use is hand-built under `tmp_path`: a
`run-record-v3` document built through the #1/#4/#7 contracts, a small hand-written canonical
document, and its sha256 computed here with `hashlib` over bytes written here with the plain
`json` module. The `replay-v1` layout is written out by hand as the specification. The expected
outcomes are the rules the owner fixed for issue #5: one set of one kind per directory, a stale
file never survives, a result is read only when its bytes are canonical and hash to the
recorded value, and a difference is listed by its path with both values.

The typed writers of issue #49 write their sets from hand-built parts instead: that record,
`test_reporting.py`'s hand-built reports for it, and hand result and setup bytes. The member
names and the hashes are hand values; the report files are compared with the renderer's bytes
of the one report the writer was given, whose rendering `test_reporting.py` checks.
"""

import errno
import hashlib
import json
import os
import re
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from test_reporting import REPLAYER, _original, _replay

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_CONTRACT_VERSION,
    make_calculation_run_manifest,
    make_dataset_manifest,
    make_dataset_manifest_input,
)
from swing.calculation.types import PriceBasis, RunMode, Timeframe
from swing.replay.original import ReplayOutcome, ReplayStatus
from swing.replay.record import (
    ReclaimConfiguration,
    RunConfiguration,
    RunExecution,
    RunRecord,
    make_run_record,
    run_configuration_hash,
    run_record_document,
)
from swing.reporting.artifacts import (
    DEMO_FILES,
    REPLAY_FILES,
    ArtifactError,
    ArtifactKind,
    commit_demo_set,
    commit_output,
    commit_replay_set,
    discard_output,
    prepare_output,
    read_side,
    required_names,
)
from swing.reporting.render import report_html_bytes, report_json_bytes
from swing.runs import run_verify

RESULT: dict[str, Any] = {
    "canonical_output_contract_version": "canonical-output-v1",
    "snapshot": {"watchlist": [{"instrument_id": "HAND-A", "pivot": "100.00000000", "rank": 1}]},
    "reclaim": {"evaluations": [{"events": [{"close": "100.50000000"}], "state": "reclaimed"}]},
}


def _canonical(document: object) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _record(
    result_hash: str | None, run_id: str, version: str = CANONICAL_OUTPUT_CONTRACT_VERSION
) -> RunRecord:
    dataset = make_dataset_manifest(
        dataset_id="hand",
        dataset_version="1",
        coverage_start=date(2026, 9, 1),
        coverage_end=date(2026, 9, 9),
        feed="fixture",
        instrument_ids=["HAND-A"],
        inputs=[
            make_dataset_manifest_input(
                input_kind="bar_file", input_ref="bars/HAND-A.csv", content_hash="aa" * 32
            )
        ],
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
    )
    configuration = RunConfiguration(
        snapshot_as_of=datetime(2026, 9, 8, 20, 5, tzinfo=UTC),
        feed="fixture",
        benchmark_instrument_id="HAND-A",
        sector_proxies={},
        calendar_hash="11" * 32,
        corporate_actions_hash="22" * 32,
        reclaim=ReclaimConfiguration(timeframe=Timeframe.THIRTY_MINUTE, price_basis=PriceBasis.RAW),
    )
    manifest = make_calculation_run_manifest(
        run_mode=RunMode.ORIGINAL,
        as_of=datetime(2026, 9, 9, 20, 5, tzinfo=UTC),
        dataset_manifest_hash=dataset.manifest_hash,
        setup_id="base_reclaim",
        setup_version="v1",
        setup_definition_hash="ffaaf7a90ca06aeadef5a5419fd35a0473fd1f38bf5a129aec0123925908ca61",
        code_revision="0123456789abcdef0123456789abcdef01234567",
        code_revision_dirty=False,
        dependency_lock_hash="33" * 32,
        configuration_hash=run_configuration_hash(configuration),
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
        calendar_version="nyse-v1",
        tzdata_version="2026c",
        canonical_output_contract_version=version,
    )
    return make_run_record(
        manifest=manifest,
        execution=RunExecution(
            calculation_run_id=run_id,
            started_at=datetime(2026, 9, 13, 12, 0, tzinfo=UTC),
            finished_at=datetime(2026, 9, 13, 12, 0, 2, tzinfo=UTC),
        ),
        configuration=configuration,
        dataset_manifest=dataset,
        result_hash=result_hash,
    )


def _record_document(
    result_hash: str | None, run_id: str, version: str = CANONICAL_OUTPUT_CONTRACT_VERSION
) -> dict[str, Any]:
    document: dict[str, Any] = dict(run_record_document(_record(result_hash, run_id, version)))
    return document


def _demo_set(
    directory: Path,
    result: dict[str, Any],
    *,
    run_id: str = "run-left",
    version: str = CANONICAL_OUTPUT_CONTRACT_VERSION,
) -> None:
    body = _canonical(result)
    directory.mkdir(parents=True)
    record = _record_document(_sha256(body), run_id, version)
    (directory / "run.json").write_bytes(_canonical(record))
    (directory / "result.json").write_bytes(body)


def _replay_document(result_hash: str | None, status: str, problems: list[str]) -> dict[str, Any]:
    return {
        "replay_version": "replay-v1",
        "status": status,
        "problems": problems,
        "recorded": {
            "calculation_run_id": "run-left",
            "run_manifest_hash": "44" * 32,
            "result_hash": result_hash,
        },
        "replay": {
            "calculation_run_id": "run-replayer",
            "started_at": "2026-09-14T09:00:00.000000Z",
            "finished_at": "2026-09-14T09:00:01.000000Z",
            "code_revision": "0123456789abcdef0123456789abcdef01234567",
            "code_revision_dirty": False,
            "dependency_lock_hash": "33" * 32,
        },
        "result_hash": result_hash,
        "resolved_inputs": 3,
        "code_revision_matches": True,
        "dependency_lock_matches": True,
    }


def _replay_set(
    directory: Path,
    result: dict[str, Any] | None,
    *,
    status: str = "reproduced",
    problems: tuple[str, ...] = (),
) -> None:
    directory.mkdir(parents=True)
    body = None if result is None else _canonical(result)
    document = _replay_document(None if body is None else _sha256(body), status, list(problems))
    if status == "diverged":
        # a diverged replay differs from a recorded hash; this one stands for the demo's
        document["recorded"]["result_hash"] = "55" * 32
    (directory / "replay.json").write_bytes(_canonical(document))
    if body is not None:
        (directory / "result.json").write_bytes(body)


# --- one set of one kind per directory ---------------------------------------------------------


def test_the_two_set_kinds_name_their_files() -> None:
    assert set(DEMO_FILES) == {
        "run.json",
        "result.json",
        "report.json",
        "report.html",
        "setup.json",
    }
    assert set(REPLAY_FILES) == {
        "replay.json",
        "result.json",
        "report.json",
        "report.html",
        "setup.json",
    }


def test_a_complete_set_holds_every_member_of_its_kind_but_a_replay_s_result() -> None:
    """Issue #49: the one statement of a complete set's members, which the preview reads and
    the typed writers' sets are compared with below."""
    assert required_names(ArtifactKind.DEMO) == {
        "run.json",
        "result.json",
        "report.json",
        "report.html",
        "setup.json",
    }
    assert required_names(ArtifactKind.REPLAY) == {
        "replay.json",
        "report.json",
        "report.html",
        "setup.json",
    }


def test_a_directory_holding_anything_else_is_refused_before_anything_is_written(
    tmp_path: Path,
) -> None:
    foreign = tmp_path / "out"
    foreign.mkdir()
    (foreign / "notes.txt").write_text("keep me", encoding="utf-8")
    before = sorted(path.name for path in tmp_path.iterdir())
    with pytest.raises(ArtifactError, match="notes.txt"):
        prepare_output(foreign, ArtifactKind.DEMO)
    assert sorted(path.name for path in tmp_path.iterdir()) == before
    assert (foreign / "notes.txt").read_text(encoding="utf-8") == "keep me"


def test_a_symlink_or_a_file_is_refused_as_an_output(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    with pytest.raises(ArtifactError, match="symlink"):
        prepare_output(link, ArtifactKind.DEMO)
    plain = tmp_path / "plain"
    plain.write_text("x", encoding="utf-8")
    with pytest.raises(ArtifactError, match="not a directory"):
        prepare_output(plain, ArtifactKind.DEMO)
    member = tmp_path / "member"
    member.mkdir()
    (member / "report.html").symlink_to(tmp_path / "plain")
    with pytest.raises(ArtifactError, match="symlink"):
        prepare_output(member, ArtifactKind.DEMO)


def test_a_replay_never_writes_over_a_demo_set_and_a_demo_never_over_a_replay_set(
    tmp_path: Path,
) -> None:
    _demo_set(tmp_path / "demo", RESULT)
    with pytest.raises(ArtifactError, match="run.json"):
        prepare_output(tmp_path / "demo", ArtifactKind.REPLAY)
    assert (tmp_path / "demo" / "run.json").is_file()
    _replay_set(tmp_path / "replay", RESULT)
    with pytest.raises(ArtifactError, match="replay.json"):
        prepare_output(tmp_path / "replay", ArtifactKind.DEMO)


def test_a_set_is_written_whole_and_a_later_set_leaves_no_stale_file(tmp_path: Path) -> None:
    target = tmp_path / "artifacts" / "replay"
    staged = prepare_output(target, ArtifactKind.REPLAY)
    commit_output(staged, {"replay.json": b"{}", "result.json": b"old", "report.html": b"<p>"})
    assert sorted(path.name for path in target.iterdir()) == [
        "replay.json",
        "report.html",
        "result.json",
    ]
    staged = prepare_output(target, ArtifactKind.REPLAY)
    commit_output(staged, {"replay.json": b"{}", "report.html": b"<p>"})
    assert sorted(path.name for path in target.iterdir()) == ["replay.json", "report.html"]
    assert sorted(path.name for path in target.parent.iterdir()) == ["replay"]


def test_a_file_outside_the_kind_is_never_written(tmp_path: Path) -> None:
    staged = prepare_output(tmp_path / "demo", ArtifactKind.DEMO)
    with pytest.raises(ArtifactError, match="replay.json"):
        commit_output(staged, {"replay.json": b"{}"})
    assert not (tmp_path / "demo").exists()
    assert list(tmp_path.iterdir()) == []


def test_a_discarded_output_leaves_none_of_the_parents_it_created(tmp_path: Path) -> None:
    target = tmp_path / "p" / "q" / "r" / "demo"
    discard_output(prepare_output(target, ArtifactKind.DEMO))
    assert list(tmp_path.iterdir()) == []
    with pytest.raises(ArtifactError, match="replay.json"):
        commit_output(prepare_output(target, ArtifactKind.DEMO), {"replay.json": b"{}"})
    assert list(tmp_path.iterdir()) == []
    commit_output(prepare_output(target, ArtifactKind.DEMO), {"report.html": b"<p>"})
    assert (target / "report.html").read_bytes() == b"<p>"
    assert sorted(path.name for path in (tmp_path / "p" / "q" / "r").iterdir()) == ["demo"]


def _skip_as_root() -> None:
    if os.geteuid() == 0:
        pytest.skip("root ignores directory write permission; the case needs an unprivileged user")


def test_a_set_that_cannot_be_moved_aside_stays_in_place_and_leaves_no_sibling(
    tmp_path: Path,
) -> None:
    _skip_as_root()
    target = tmp_path / "demo"
    commit_output(prepare_output(target, ArtifactKind.DEMO), {"report.html": b"old"})
    # A directory without write permission cannot move to another parent: its '..' entry would
    # change (rename(2) EACCES for uid 1000, measured 2026-09-14).
    target.chmod(0o555)
    try:
        staged = prepare_output(target, ArtifactKind.DEMO)
        with pytest.raises(ArtifactError, match="cannot write the artifacts"):
            commit_output(staged, {"report.html": b"new"})
        assert (target / "report.html").read_bytes() == b"old"
        assert list(tmp_path.glob(".demo.*.old")) == []
        assert sorted(path.name for path in tmp_path.iterdir()) == ["demo"]
    finally:
        target.chmod(0o755)


def test_a_failed_swap_whose_restore_fails_names_where_the_previous_set_lies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "demo"
    commit_output(prepare_output(target, ArtifactKind.DEMO), {"report.html": b"old"})
    staged = prepare_output(target, ArtifactKind.DEMO)
    real_rename = os.rename

    def rename(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
        # the new set into place fails, and so does moving the previous set back
        if Path(destination) == target:
            raise OSError(errno.EIO, "injected rename failure")
        real_rename(source, destination)

    # swing.reporting.artifacts calls os.rename through the os module patched here
    monkeypatch.setattr(os, "rename", rename)
    with pytest.raises(ArtifactError) as caught:
        commit_output(staged, {"report.html": b"new"})
    [aside] = tmp_path.glob(".demo.*.old")
    assert str(aside / "set") in str(caught.value)
    assert (aside / "set" / "report.html").read_bytes() == b"old"
    assert not target.exists()
    assert sorted(path.name for path in tmp_path.iterdir()) == [aside.name]


def test_a_written_set_is_not_a_failure_when_the_previous_set_cannot_be_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _skip_as_root()
    target = tmp_path / "demo"
    commit_output(prepare_output(target, ArtifactKind.DEMO), {"report.html": b"old"})
    staged = prepare_output(target, ArtifactKind.DEMO)
    real_rename = os.rename

    def rename(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
        real_rename(source, destination)
        if Path(destination).name == "set":
            # the previous set, just moved aside, keeps its files: they cannot be unlinked
            os.chmod(destination, 0o555)

    monkeypatch.setattr(os, "rename", rename)
    try:
        commit_output(staged, {"report.html": b"new"})
        assert (target / "report.html").read_bytes() == b"new"
    finally:
        for aside in tmp_path.glob(".demo.*.old"):
            (aside / "set").chmod(0o755)


# --- reading a result for verify -------------------------------------------------------------


def test_a_consistent_demo_set_is_read_with_its_recorded_hash(tmp_path: Path) -> None:
    _demo_set(tmp_path / "demo", RESULT, run_id="run-left")
    side = read_side(tmp_path / "demo")
    assert side.document == RESULT
    assert side.result_hash == _sha256(_canonical(RESULT))
    assert "run-left" in side.label


def _pretty(directory: Path) -> None:
    (directory / "result.json").write_text(json.dumps(RESULT, indent=2), encoding="utf-8")


def _changed(directory: Path) -> None:
    changed = json.loads(json.dumps(RESULT))
    changed["snapshot"]["watchlist"][0]["pivot"] = "999.99000000"
    (directory / "result.json").write_bytes(_canonical(changed))


def _float(directory: Path) -> None:
    (directory / "result.json").write_bytes(b'{"x":1.5}')


def _nan(directory: Path) -> None:
    (directory / "result.json").write_bytes(b'{"x":NaN}')


def _deep(directory: Path) -> None:
    (directory / "result.json").write_bytes(b"[" * 100_000 + b"]" * 100_000)


def _not_utf_8(directory: Path) -> None:
    (directory / "result.json").write_bytes(b'{"x":"\xff"}')


def _not_json(directory: Path) -> None:
    (directory / "result.json").write_bytes(b"{not json")


def _long_integer(directory: Path) -> None:
    (directory / "result.json").write_bytes(b'{"x":' + b"1" * 5000 + b"}")


def _missing_result(directory: Path) -> None:
    (directory / "result.json").unlink()


def _both_records(directory: Path) -> None:
    (directory / "replay.json").write_bytes(
        _canonical(_replay_document(None, "non_reproducible", []))
    )


@pytest.mark.parametrize(
    ("damage", "named"),
    [
        (_pretty, "canonical"),
        (_changed, "hash"),
        (_float, "result.json"),
        (_nan, "result.json"),
        (_deep, "result.json"),
        (_not_utf_8, "UTF-8"),
        (_not_json, "result.json"),
        (_long_integer, "result.json"),
        (_missing_result, "result.json"),
        (_both_records, "replay.json"),
    ],
)
def test_a_result_is_read_only_when_it_is_canonical_and_hashes_to_its_record(
    tmp_path: Path, damage: Any, named: str
) -> None:
    _demo_set(tmp_path / "demo", RESULT)
    damage(tmp_path / "demo")
    with pytest.raises(ArtifactError, match=named):
        read_side(tmp_path / "demo")


def _surrogate_problem(directory: Path) -> str:
    _replay_set(
        directory,
        None,
        status="non_reproducible",
        problems=("bar_file bars/\ud800.csv (aaaa): not in the archive",),
    )
    return "replay.json"


def _surrogate_key(directory: Path) -> str:
    _demo_set(directory, {"\ud800": "x"})
    return "result.json"


@pytest.mark.parametrize("build", [_surrogate_problem, _surrogate_key])
def test_a_text_that_is_not_valid_unicode_is_refused_with_a_printable_error(
    tmp_path: Path, build: Any
) -> None:
    # A lone surrogate escape (\ud800) is valid JSON and is written back byte-identical in the
    # canonical form, but encoding it as UTF-8 raises UnicodeEncodeError (measured 2026-09-14).
    named = build(tmp_path / "side")
    assert b"\\ud800" in (tmp_path / "side" / named).read_bytes()
    with pytest.raises(ArtifactError, match="not valid Unicode") as caught:
        read_side(tmp_path / "side")
    assert named in str(caught.value)
    str(caught.value).encode("utf-8")


def test_a_directory_with_no_record_is_no_side(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    with pytest.raises(ArtifactError, match="run.json"):
        read_side(tmp_path / "empty")
    with pytest.raises(ArtifactError, match="absent"):
        read_side(tmp_path / "absent")


def test_a_run_record_this_checkout_does_not_read_is_refused_naming_its_file(
    tmp_path: Path,
) -> None:
    # a demo set written before issue #7 holds a run-record-v1 run.json
    _demo_set(tmp_path / "demo", RESULT)
    path = tmp_path / "demo" / "run.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    document["record_version"] = "run-record-v1"
    path.write_bytes(_canonical(document))
    with pytest.raises(ArtifactError, match=r"run\.json: record_version 'run-record-v1'"):
        read_side(tmp_path / "demo")


def test_a_replay_without_a_result_is_a_side_with_its_status_and_problems(tmp_path: Path) -> None:
    _replay_set(
        tmp_path / "replay",
        None,
        status="non_reproducible",
        problems=("bar_file bars/HAND-A.csv (aaaa): not in the archive",),
    )
    side = read_side(tmp_path / "replay")
    assert side.document is None and side.result_hash is None
    assert side.status == "non_reproducible"
    assert side.problems == ("bar_file bars/HAND-A.csv (aaaa): not in the archive",)
    (tmp_path / "replay" / "result.json").write_bytes(_canonical(RESULT))
    with pytest.raises(ArtifactError, match="result.json"):
        read_side(tmp_path / "replay")


def _replay_naming(
    directory: Path, status: str, result: dict[str, Any] | None, recorded_hash: str | None
) -> None:
    """A hand-made replay set whose status, result and recorded hash are chosen independently."""
    directory.mkdir(parents=True)
    body = None if result is None else _canonical(result)
    document = _replay_document(None if body is None else _sha256(body), status, [])
    document["recorded"]["result_hash"] = recorded_hash
    (directory / "replay.json").write_bytes(_canonical(document))
    if body is not None:
        (directory / "result.json").write_bytes(body)


@pytest.mark.parametrize("status", ["non_reproducible", "incompatible"])
def test_a_status_that_never_has_a_result_refuses_a_set_that_names_one(
    tmp_path: Path, status: str
) -> None:
    # replay_original_run gives these two statuses no result; a set naming one (with a matching
    # result.json) is not a replay outcome and must never verify as equal to the demo it copies
    _demo_set(tmp_path / "demo", RESULT)
    _replay_naming(tmp_path / "replay", status, RESULT, _sha256(_canonical(RESULT)))
    with pytest.raises(ArtifactError, match=f"replay.json: status {status} "):
        read_side(tmp_path / "replay")
    with pytest.raises(ArtifactError, match=f"replay.json: status {status} "):
        run_verify(tmp_path / "demo", tmp_path / "replay")


@pytest.mark.parametrize("status", ["reproduced", "diverged", "unverified"])
def test_a_status_that_always_has_a_result_refuses_a_set_that_names_none(
    tmp_path: Path, status: str
) -> None:
    _replay_naming(tmp_path / "replay", status, None, None)
    with pytest.raises(ArtifactError, match=f"replay.json: status {status} "):
        read_side(tmp_path / "replay")


def test_a_reproduced_replay_names_the_recorded_result_hash(tmp_path: Path) -> None:
    _replay_naming(tmp_path / "replay", "reproduced", RESULT, "44" * 32)
    with pytest.raises(ArtifactError, match="replay.json: a reproduced replay"):
        read_side(tmp_path / "replay")
    _replay_naming(tmp_path / "unverified", "unverified", RESULT, None)
    side = read_side(tmp_path / "unverified")
    assert side.status == "unverified"
    assert side.result_hash == _sha256(_canonical(RESULT))


@pytest.mark.parametrize(
    ("status", "recorded", "match"),
    [
        # replay_original_run calls a result diverged only when the record names another hash
        ("diverged", "result", "a diverged replay"),
        ("diverged", None, "a diverged replay"),
        # and unverified only when the record names no hash at all
        ("unverified", "44" * 32, "an unverified replay"),
    ],
)
def test_a_status_that_contradicts_the_recorded_hash_is_refused(
    tmp_path: Path, status: str, recorded: str | None, match: str
) -> None:
    recorded_hash = _sha256(_canonical(RESULT)) if recorded == "result" else recorded
    _demo_set(tmp_path / "demo", RESULT)
    _replay_naming(tmp_path / "replay", status, RESULT, recorded_hash)
    with pytest.raises(ArtifactError, match=f"replay.json: {match}"):
        read_side(tmp_path / "replay")
    with pytest.raises(ArtifactError, match=f"replay.json: {match}"):
        run_verify(tmp_path / "demo", tmp_path / "replay")


# --- verify --------------------------------------------------------------------------------


def test_equal_sets_verify_in_either_order_and_between_two_demo_runs(tmp_path: Path) -> None:
    _demo_set(tmp_path / "demo", RESULT, run_id="run-left")
    _replay_set(tmp_path / "replay", RESULT)
    _demo_set(tmp_path / "again", RESULT, run_id="run-again")
    for left, right in (("demo", "replay"), ("replay", "demo"), ("demo", "again")):
        outcome = run_verify(tmp_path / left, tmp_path / right)
        assert outcome.equal is True
        assert outcome.lines[-1] == f"equal: canonical-output-v1 {_sha256(_canonical(RESULT))}"


def test_verify_prints_the_output_version_the_compared_documents_name(tmp_path: Path) -> None:
    """Issue #39 case 9: two sets holding the same v2 document print that version with its hash;
    a v1 set against a v2 set is different at the version's path. A document naming no version,
    which no engine writes, prints MISSING rather than a version it does not name."""
    v2 = {**RESULT, "canonical_output_contract_version": "canonical-output-v2"}
    _demo_set(tmp_path / "demo", v2, version="canonical-output-v2")  # run.json names v2 too
    _replay_set(tmp_path / "replay", v2)
    outcome = run_verify(tmp_path / "demo", tmp_path / "replay")
    assert outcome.equal is True
    assert outcome.lines[-1] == f"equal: canonical-output-v2 {_sha256(_canonical(v2))}"
    _demo_set(tmp_path / "v1", RESULT, run_id="run-v1")
    outcome = run_verify(tmp_path / "v1", tmp_path / "demo")
    assert outcome.equal is False
    assert "different: 1 difference(s)" in outcome.lines
    assert (
        'canonical_output_contract_version: left="canonical-output-v1" '
        'right="canonical-output-v2"' in outcome.lines
    )
    bare = {key: RESULT[key] for key in ("snapshot", "reclaim")}
    _demo_set(tmp_path / "bare", bare, run_id="run-bare")
    _replay_set(tmp_path / "bare-replay", bare)
    outcome = run_verify(tmp_path / "bare", tmp_path / "bare-replay")
    assert outcome.lines[-1] == f"equal: MISSING {_sha256(_canonical(bare))}"


def test_a_consistent_but_different_side_lists_the_path_with_both_values(tmp_path: Path) -> None:
    _demo_set(tmp_path / "demo", RESULT)
    moved = json.loads(json.dumps(RESULT))
    moved["reclaim"]["evaluations"][0]["events"][0]["close"] = "100.60000000"
    _replay_set(tmp_path / "replay", moved, status="diverged")
    outcome = run_verify(tmp_path / "demo", tmp_path / "replay")
    assert outcome.equal is False
    assert (
        'reclaim.evaluations[0].events[0].close: left="100.50000000" right="100.60000000"'
        in outcome.lines
    )


def test_more_than_fifty_differences_are_counted_not_dropped(tmp_path: Path) -> None:
    left = {f"k{index:02d}": "a" for index in range(60)}
    right = {f"k{index:02d}": "b" for index in range(60)}
    _demo_set(tmp_path / "demo", left)
    _replay_set(tmp_path / "replay", right, status="diverged")
    outcome = run_verify(tmp_path / "demo", tmp_path / "replay")
    assert outcome.equal is False
    assert sum(1 for line in outcome.lines if line.startswith("k")) == 50
    assert outcome.lines[-1] == "… and 10 more"


def test_a_side_without_a_result_is_missing_evidence_named_with_its_status(
    tmp_path: Path,
) -> None:
    _demo_set(tmp_path / "demo", RESULT)
    _replay_set(
        tmp_path / "replay", None, status="non_reproducible", problems=("sessions: not stored",)
    )
    outcome = run_verify(tmp_path / "demo", tmp_path / "replay")
    assert outcome.equal is False
    assert "right has no result: non_reproducible" in outcome.lines
    assert "  sessions: not stored" in outcome.lines


def test_the_temporary_directories_live_beside_the_target(tmp_path: Path) -> None:
    staged = prepare_output(tmp_path / "demo", ArtifactKind.DEMO)
    assert staged.staging.parent == tmp_path
    assert staged.staging.name.startswith(".demo.")
    assert os.access(staged.staging, os.W_OK)
    commit_output(staged, {"report.html": b"<p>"})
    assert sorted(path.name for path in tmp_path.iterdir()) == ["demo"]


# --- the typed writers (#49) -------------------------------------------------------------------

BODY = _canonical(RESULT)
OTHER_BODY = _canonical({**RESULT, "reclaim": {"evaluations": []}})
SETUP_BYTES = b'{"setup_id":"hand"}'


def test_a_demo_set_written_from_its_parts_holds_exactly_its_five_members(tmp_path: Path) -> None:
    """Issue #49 test 1: the finished record, the result bytes, one report and the setup bytes
    give the five members; `run.json` and both report files are rendered inside the writer, and
    verify's reader accepts the set."""
    record = _record(_sha256(BODY), "run-left")
    report = _original(record=record)
    target = tmp_path / "demo"
    commit_demo_set(
        prepare_output(target, ArtifactKind.DEMO),
        record=record,
        result=BODY,
        report=report,
        setup=SETUP_BYTES,
    )
    members = {path.name for path in target.iterdir()}
    assert members == {"run.json", "result.json", "report.json", "report.html", "setup.json"}
    assert members == required_names(ArtifactKind.DEMO)  # the preview reads the same statement
    assert (target / "run.json").read_bytes() == _canonical(
        _record_document(_sha256(BODY), "run-left")
    )
    assert (target / "result.json").read_bytes() == BODY
    assert (target / "report.json").read_bytes() == report_json_bytes(report)
    assert (target / "report.html").read_bytes() == report_html_bytes(report)
    assert (target / "setup.json").read_bytes() == SETUP_BYTES
    assert read_side(target).result_hash == _sha256(BODY)
    assert sorted(path.name for path in tmp_path.iterdir()) == ["demo"]


def test_a_record_without_a_result_hash_writes_no_demo_set(tmp_path: Path) -> None:
    """Issue #49 test 3: a draft record names no result, so its set could hold none; nothing
    is written and nothing remains."""
    record = _record(None, "run-left")
    with pytest.raises(ArtifactError, match="run run-left records no result hash"):
        commit_demo_set(
            prepare_output(tmp_path / "demo", ArtifactKind.DEMO),
            record=record,
            result=BODY,
            report=_original(record=record),
            setup=SETUP_BYTES,
        )
    assert list(tmp_path.iterdir()) == []


def test_result_bytes_that_do_not_hash_to_the_record_write_no_demo_set(tmp_path: Path) -> None:
    """Issue #49 test 2: the relation verify checks on read, checked on write; neither the
    target nor the staging directory remains."""
    record = _record(_sha256(BODY), "run-left")
    other = _canonical({**RESULT, "reclaim": {"evaluations": []}})
    with pytest.raises(
        ArtifactError,
        match=f"result.json hashes to {_sha256(other)}; the record names {_sha256(BODY)}",
    ):
        commit_demo_set(
            prepare_output(tmp_path / "demo", ArtifactKind.DEMO),
            record=record,
            result=other,
            report=_original(record=record),
            setup=SETUP_BYTES,
        )
    assert list(tmp_path.iterdir()) == []


def _outcome(
    record: RunRecord, result_hash: str | None, status: ReplayStatus | None = None
) -> ReplayOutcome:
    """A replay outcome by hand: reproduced when it names a result hash, else non_reproducible
    with one problem, unless `status` is given (the `replay-v1` rule broken on purpose). The
    writer reads the hash and the `replay-v1` fields, never the evaluation, so the outcome
    carries none."""
    named = result_hash is not None
    if status is None:
        status = ReplayStatus.REPRODUCED if named else ReplayStatus.NON_REPRODUCIBLE
    return ReplayOutcome(
        status=status,
        record=record,
        result=None,
        result_hash=result_hash,
        problems=() if named else ("bar_file bars/HAND-A.csv (aaaa): not in the archive",),
        resolved_inputs=1 if named else 0,
        code_revision_matches=True,
        dependency_lock_matches=True,
        inputs=None,
    )


def test_a_replay_set_holds_result_json_exactly_when_its_outcome_names_a_result(
    tmp_path: Path,
) -> None:
    """Issue #49 test 4: `replay.json` and both report files are rendered inside the writer;
    `result.json` is written for an outcome naming a result and left out for one naming none,
    and verify's reader accepts both sets."""
    record = _record(_sha256(BODY), "run-left")
    report = _replay(ReplayStatus.REPRODUCED, with_result=True, record=record)
    with_result = tmp_path / "with"
    commit_replay_set(
        prepare_output(with_result, ArtifactKind.REPLAY),
        outcome=_outcome(record, _sha256(BODY)),
        execution=REPLAYER,
        result=BODY,
        report=report,
        setup=SETUP_BYTES,
    )
    assert {path.name for path in with_result.iterdir()} == {
        "replay.json",
        "result.json",
        "report.json",
        "report.html",
        "setup.json",
    }
    assert (with_result / "result.json").read_bytes() == BODY
    assert (with_result / "report.json").read_bytes() == report_json_bytes(report)
    assert (with_result / "report.html").read_bytes() == report_html_bytes(report)
    assert (with_result / "setup.json").read_bytes() == SETUP_BYTES
    side = read_side(with_result)
    assert (side.status, side.result_hash) == ("reproduced", _sha256(BODY))
    without = tmp_path / "without"
    commit_replay_set(
        prepare_output(without, ArtifactKind.REPLAY),
        outcome=_outcome(record, None),
        execution=REPLAYER,
        result=None,
        report=_replay(ReplayStatus.NON_REPRODUCIBLE, with_result=False, record=record),
        setup=SETUP_BYTES,
    )
    members = {path.name for path in without.iterdir()}
    assert members == {"replay.json", "report.json", "report.html", "setup.json"}
    assert members == required_names(ArtifactKind.REPLAY)  # the preview reads the same statement
    assert read_side(without).status == "non_reproducible"


@pytest.mark.parametrize(
    ("named", "result", "message"),
    [
        (None, BODY, "the record names no result, yet result.json bytes were given"),
        (
            _sha256(BODY),
            None,
            f"the record names the result {_sha256(BODY)}, yet no result.json bytes were given",
        ),
        ("ab" * 32, BODY, f"result.json hashes to {_sha256(BODY)}; the record names {'ab' * 32}"),
    ],
    ids=["bytes-for-no-result", "no-bytes-for-a-result", "bytes-of-another-result"],
)
def test_a_replay_set_whose_result_disagrees_with_its_outcome_is_refused(
    tmp_path: Path, named: str | None, result: bytes | None, message: str
) -> None:
    """Issue #49 test 4: result bytes come exactly when the outcome names a result hash, and
    hash to it; nothing is written and nothing remains."""
    record = _record(_sha256(BODY), "run-left")
    with pytest.raises(ArtifactError, match=re.escape(message)):
        commit_replay_set(
            prepare_output(tmp_path / "replay", ArtifactKind.REPLAY),
            outcome=_outcome(record, named),
            execution=REPLAYER,
            result=result,
            report=_replay(ReplayStatus.REPRODUCED, with_result=True, record=record),
            setup=SETUP_BYTES,
        )
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("status", "result", "message"),
    [
        (
            ReplayStatus.NON_REPRODUCIBLE,
            BODY,
            "replay.json: status non_reproducible never has a result, yet result_hash names "
            f"{_sha256(BODY)}",
        ),
        (
            ReplayStatus.REPRODUCED,
            OTHER_BODY,
            f"replay.json: a reproduced replay's result_hash {_sha256(OTHER_BODY)} is not the "
            f"recorded result_hash '{_sha256(BODY)}'",
        ),
    ],
    ids=["non_reproducible-naming-a-result", "reproduced-naming-another-result"],
)
def test_a_replay_set_whose_outcome_breaks_the_replay_v1_rule_is_refused(
    tmp_path: Path, status: ReplayStatus, result: bytes, message: str
) -> None:
    """Issue #49, review 2: the rule verify's reader enforces on `replay.json` (a status with
    a result names a hash, one without names none, a reproduced hash is the recorded one) is
    checked on write too, so a set verify would refuse is never written. The bytes hash to the
    outcome's own hash, so only that rule refuses them; nothing remains."""
    record = _record(_sha256(BODY), "run-left")
    with pytest.raises(ArtifactError, match=re.escape(message)):
        commit_replay_set(
            prepare_output(tmp_path / "replay", ArtifactKind.REPLAY),
            outcome=_outcome(record, _sha256(result), status),
            execution=REPLAYER,
            result=result,
            report=_replay(ReplayStatus.REPRODUCED, with_result=True, record=record),
            setup=SETUP_BYTES,
        )
    assert list(tmp_path.iterdir()) == []


def test_a_typed_writer_refuses_an_output_prepared_for_the_other_kind(tmp_path: Path) -> None:
    """Issue #49 test 5: a demo set never goes into an output prepared for a replay set, nor a
    replay set into one prepared for a demo set: the staging writer refuses the other kind's
    record file, and nothing remains."""
    record = _record(_sha256(BODY), "run-left")
    with pytest.raises(ArtifactError, match="run.json is not a file of a replay artifact set"):
        commit_demo_set(
            prepare_output(tmp_path / "replay", ArtifactKind.REPLAY),
            record=record,
            result=BODY,
            report=_original(record=record),
            setup=SETUP_BYTES,
        )
    with pytest.raises(ArtifactError, match="replay.json is not a file of a demo artifact set"):
        commit_replay_set(
            prepare_output(tmp_path / "demo", ArtifactKind.DEMO),
            outcome=_outcome(record, _sha256(BODY)),
            execution=REPLAYER,
            result=BODY,
            report=_replay(ReplayStatus.REPRODUCED, with_result=True, record=record),
            setup=SETUP_BYTES,
        )
    assert list(tmp_path.iterdir()) == []
