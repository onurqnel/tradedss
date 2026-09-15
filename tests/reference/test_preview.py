"""Independent references for the loopback report preview (issue #5).

A real server on 127.0.0.1 and an ephemeral port answers raw HTTP requests made here with
`http.client`, which sends a path exactly as written, so `/../Makefile` and `/%2e%2e/...`
reach the server unnormalised. The expected outcomes are the rules the owner fixed: only the
files of one complete generated set are served, a symlinked member is never followed, anything
else is 404, and a directory that is not a complete set gets the placeholder. A set is complete
only when `swing verify` would read it and its served result is the one its record names; a
FIFO member or an unreadable directory is refused without blocking, and a port in use is one
line on stderr and exit 1.
"""

import hashlib
import http.client
import json
import os
import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_CONTRACT_VERSION,
    make_calculation_run_manifest,
    make_dataset_manifest,
    make_dataset_manifest_input,
)
from swing.calculation.types import PriceBasis, RunMode, Timeframe
from swing.replay.record import (
    ReclaimConfiguration,
    RunConfiguration,
    RunExecution,
    make_run_record,
    run_configuration_hash,
    run_record_document,
)
from swing.reporting import preview
from swing.reporting.artifacts import ResultSide, read_side
from swing.reporting.preview import LOOPBACK, main, make_server, pages_for, read_complete_set


def _canonical(document: object) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def _run_record(result_hash: str) -> bytes:
    """A `run-record-v3` document built through the #1/#4/#7 contracts, naming `result_hash`."""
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
        canonical_output_contract_version=CANONICAL_OUTPUT_CONTRACT_VERSION,
    )
    record = make_run_record(
        manifest=manifest,
        execution=RunExecution(
            calculation_run_id="run-demo",
            started_at=datetime(2026, 9, 13, 12, 0, tzinfo=UTC),
            finished_at=datetime(2026, 9, 13, 12, 0, 2, tzinfo=UTC),
        ),
        configuration=configuration,
        dataset_manifest=dataset,
        result_hash=result_hash,
    )
    return _canonical(run_record_document(record))


def _replay_record(status: str, result_hash: str | None, problems: list[str]) -> bytes:
    """A `replay-v1` document written out by hand; the replayed run recorded RESULT_HASH."""
    return _canonical(
        {
            "replay_version": "replay-v1",
            "status": status,
            "problems": problems,
            "recorded": {
                "calculation_run_id": "run-demo",
                "run_manifest_hash": "44" * 32,
                "result_hash": RESULT_HASH,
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
    )


# `{}` is a canonical result document; its sha256 is taken here with hashlib
RESULT_BODY = b"{}"
RESULT_HASH = hashlib.sha256(RESULT_BODY).hexdigest()
DEMO = {
    "run.json": _run_record(RESULT_HASH),
    "result.json": RESULT_BODY,
    "report.json": b'{"report":1}',
    "report.html": b"<p>generated report</p>",
    "setup.json": b"{}",
}
REPLAY = {k: v for k, v in DEMO.items() if k != "run.json"} | {
    "replay.json": _replay_record("reproduced", RESULT_HASH, [])
}
REPLAY_WITHOUT_RESULT = {k: v for k, v in REPLAY.items() if k != "result.json"} | {
    "replay.json": _replay_record(
        "non_reproducible", None, ["the bar file bars/HAND-A.csv is missing"]
    )
}


def _set(directory: Path, files: dict[str, bytes]) -> Path:
    directory.mkdir()
    for name, body in files.items():
        (directory / name).write_bytes(body)
    return directory


@contextmanager
def _serving(directory: Path) -> Iterator[int]:
    pages, _ = pages_for(directory)
    server = make_server(pages, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)


def _get(port: int, path: str) -> tuple[int, bytes]:
    connection = http.client.HTTPConnection(LOOPBACK, port, timeout=10)
    try:
        connection.putrequest("GET", path)
        connection.endheaders()
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def test_a_complete_set_is_served_and_nothing_else(tmp_path: Path) -> None:
    directory = _set(tmp_path / "demo", DEMO)
    with _serving(directory) as port:
        assert _get(port, "/report.html") == (200, DEMO["report.html"])
        assert _get(port, "/") == (200, DEMO["report.html"])
        assert _get(port, "/run.json") == (200, DEMO["run.json"])
        for path in ("/.env", "/../Makefile", "/%2e%2e/run.json", "/demo/run.json", "/x"):
            assert _get(port, path)[0] == 404


def test_a_partial_or_foreign_directory_gets_the_placeholder(tmp_path: Path) -> None:
    partial = _set(tmp_path / "partial", {k: v for k, v in DEMO.items() if k != "report.html"})
    foreign = _set(tmp_path / "foreign", {**DEMO, "notes.txt": b"x"})
    for directory in (partial, foreign, tmp_path / "absent"):
        pages, is_report = pages_for(directory)
        assert is_report is False
        with _serving(directory) as port:
            status, body = _get(port, "/")
            assert status == 200 and b"No report generated" in body
            assert _get(port, "/report.html")[0] == 404


def test_a_symlinked_member_is_never_followed(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_bytes(b"SECRET-NOT-A-REPORT")
    directory = _set(tmp_path / "demo", {k: v for k, v in DEMO.items() if k != "report.html"})
    (directory / "report.html").symlink_to(secret)
    assert read_complete_set(directory) is None
    with _serving(directory) as port:
        for path in ("/", "/report.html", "/index.html"):
            assert b"SECRET" not in _get(port, path)[1]


def test_the_placeholder_names_why_a_set_is_refused(tmp_path: Path) -> None:
    # a demo set written before issue #7 holds a run-record-v1 run.json
    assert DEMO["run.json"].count(b'"record_version":"run-record-v3"') == 1
    old_record = DEMO["run.json"].replace(b'"run-record-v3"', b'"run-record-v1"')
    directory = _set(tmp_path / "old", DEMO | {"run.json": old_record})
    assert pages_for(directory)[1] is False
    reason = preview.refusal(directory)
    assert reason is not None and "run.json: record_version 'run-record-v1'" in reason
    assert preview.refusal(_set(tmp_path / "demo", DEMO)) is None


def test_a_replay_set_is_complete_with_or_without_its_result(tmp_path: Path) -> None:
    with_result = _set(tmp_path / "with", REPLAY)
    without = _set(tmp_path / "without", REPLAY_WITHOUT_RESULT)
    assert read_complete_set(with_result) is not None
    assert read_complete_set(without) is not None


def test_the_server_listens_on_loopback_only(tmp_path: Path) -> None:
    pages, _ = pages_for(tmp_path / "absent")
    server = make_server(pages, 0)
    try:
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()


def _skip_as_root() -> None:
    if os.geteuid() == 0:
        pytest.skip("root ignores directory read permission; the case needs an unprivileged user")


def test_a_fifo_member_is_refused_without_ever_being_opened(tmp_path: Path) -> None:
    directory = _set(tmp_path / "demo", {k: v for k, v in DEMO.items() if k != "report.html"})
    fifo = directory / "report.html"
    os.mkfifo(fifo)
    outcome: list[dict[str, bytes] | None] = []
    thread = threading.Thread(
        target=lambda: outcome.append(read_complete_set(directory)), daemon=True
    )
    thread.start()
    thread.join(timeout=5)
    finished = not thread.is_alive()
    if not finished:
        # a reader blocked opening a FIFO wakes once a writer opens it: no thread outlives the test
        with suppress(OSError):
            os.close(os.open(fifo, os.O_WRONLY | os.O_NONBLOCK))
        thread.join(timeout=5)
    assert finished, "read_complete_set blocked on a FIFO member"
    assert outcome == [None]


def test_an_unreadable_directory_gets_the_placeholder(tmp_path: Path) -> None:
    _skip_as_root()
    directory = _set(tmp_path / "demo", DEMO)
    directory.chmod(0o300)
    try:
        assert read_complete_set(directory) is None
        assert pages_for(directory)[1] is False
    finally:
        directory.chmod(0o700)


def test_a_replay_record_naming_a_missing_result_gets_the_placeholder(tmp_path: Path) -> None:
    # the reproduced replay names the result RESULT_HASH, and result.json is not there
    directory = _set(tmp_path / "replay", {k: v for k, v in REPLAY.items() if k != "result.json"})
    assert read_complete_set(directory) is None
    pages, is_report = pages_for(directory)
    assert is_report is False
    assert b"No report generated" in pages["/"][0]


def test_the_served_result_is_the_one_the_checked_record_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # the check stands in for a record rewritten between the read of the bytes and the check:
    # the directory's name says which result the record names by then
    named: dict[str, str | None] = {
        "same": RESULT_HASH,
        "other": "ab" * 32,
        "absent": RESULT_HASH,
        "unnamed": None,
    }

    def rewritten(directory: Path) -> ResultSide:
        return replace(read_side(directory), result_hash=named[directory.name])

    monkeypatch.setattr(preview, "read_side", rewritten)
    assert read_complete_set(_set(tmp_path / "same", DEMO)) == DEMO
    assert read_complete_set(_set(tmp_path / "other", DEMO)) is None
    assert read_complete_set(_set(tmp_path / "absent", REPLAY_WITHOUT_RESULT)) is None
    assert read_complete_set(_set(tmp_path / "unnamed", REPLAY)) is None


def test_a_port_in_use_is_one_line_on_stderr_and_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((LOOPBACK, 0))
        listener.listen()
        port: int = listener.getsockname()[1]
        assert main(["--directory", str(tmp_path), "--port", str(port)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    # errno 98 reads "Address already in use" on Linux (measured 2026-09-14)
    assert captured.err == (
        f"report-preview: cannot listen on 127.0.0.1:{port}: Address already in use\n"
    )
