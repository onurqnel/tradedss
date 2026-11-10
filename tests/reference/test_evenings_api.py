"""Independent references for the evening routes and their reader, the listing's cache and the
make targets that write the sets.

The sets are the four `scripts/make_evening_test_sets.py` writes from `fixtures/leader_reclaim`
with no database, plus a hidden staging directory such as `commit_output` leaves beside a set.
The expected values are hand values: the set names and their order (names descending), the
README's cutoffs, `d`, watchlist, stage-6 session and outcomes, the report sentences as
`test_reporting.py` pins their templates, and a refusal's hashes computed here with `hashlib` over
the bytes on disk; the recorded hash is the golden master `LEADER_RECLAIM_RESULT_HASH`. The make
targets' commands are written out by hand and read through `make -n`.
"""

import ast
import asyncio
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Iterable, MutableMapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from golden_master import LEADER_RECLAIM_RESULT_HASH

from swing.api.app import create_app
from swing.calculation import types
from swing.calculation.reasons import (
    EventKind,
    FunnelStep,
    ReasonCode,
    ReclaimState,
    Stage,
    StageStatus,
)
from swing.infrastructure.evenings import (
    Evening,
    EveningStore,
    LocalEvenings,
    RefusedEvening,
    ServedEvening,
    list_evenings,
    read_evening,
    read_set,
    recorded_session,
)
from swing.reporting.model import FINALITY_DERIVED, FINALITY_STORED, OutcomeKind
from swing.reporting.preview import read_members
from swing.reporting.templates import EDGE_ABOVE, EDGE_BELOW

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
SET_NAMES = ["4-candidates", "3-market-closed", "2-data-shortage", "1-refused"]


def _load_script() -> ModuleType:
    """The script imports the fixture generators, sibling modules under scripts/."""
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location(
            "make_evening_test_sets", SCRIPTS / "make_evening_test_sets.py"
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(SCRIPTS))
    return module


@pytest.fixture(scope="module")
def root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The evening root: the four sets and, none of them a set, a hidden staging directory, a
    file and a symlink to a set that would sort first."""
    evenings = tmp_path_factory.mktemp("artifacts") / "owner-evening"
    _load_script().write_sets(evenings)
    (evenings / ".4-candidates.k2j8.tmp").mkdir()
    (evenings / "notes.txt").write_text("not a set\n", encoding="utf-8")
    (evenings / "5-link").symlink_to(evenings / "4-candidates", target_is_directory=True)
    return evenings


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_reader_lists_every_evening_newest_first_and_a_refused_set_with_its_reason(
    root: Path,
) -> None:
    """Real non-hidden subdirectories only, names descending; a refused set carries `read_side`'s
    reason with the root's path cut to the set's name (a local path never reaches a viewer)."""
    refused = root / "1-refused" / "result.json"
    assert list_evenings(LocalEvenings(root)) == [
        *(
            ServedEvening(name, (root / name / "report.json").read_bytes(), "2026-08-13")
            for name in SET_NAMES[:3]
        ),
        RefusedEvening(
            "1-refused",
            f"1-refused/result.json hashes to {_sha256(refused)}; the record names "
            f"{LEADER_RECLAIM_RESULT_HASH}",
        ),
    ]


@pytest.mark.parametrize(
    ("document", "session"),
    [
        ({"snapshot": {"session_date": "2026-08-13"}}, "2026-08-13"),
        ({"snapshot": {"session_date": None}}, None),
        ({"snapshot": {"session_date": 20260813}}, None),
        ({"snapshot": {"session_date": "13 August"}}, None),
        ({"snapshot": {"session_date": "2026-08-13\r\nX-Other: 1"}}, None),
        ({"snapshot": {"session_date": "٢٠٢٦-٠٨-١٣"}}, None),
        ({"snapshot": {}}, None),
        ({"snapshot": "2026-08-13"}, None),
        ({}, None),
        (None, None),
    ],
)
def test_an_evening_s_session_is_the_date_its_result_records_and_no_other_shape_fails(
    document: dict[str, object] | None, session: str | None
) -> None:
    """A result of another shape is one unknown date, never a failed listing."""
    assert recorded_session(document) == session


def test_the_reader_reads_one_evening_as_the_listing_shows_it(root: Path) -> None:
    store = LocalEvenings(root)
    listed = {evening.evening_id: evening for evening in list_evenings(store)}
    for name in ("4-candidates", "1-refused"):
        assert read_evening(store, name) == listed[name]


@pytest.mark.parametrize(
    "evening_id",
    [
        "5-unknown",
        "",
        ".",
        "..",
        ".4-candidates.k2j8.tmp",
        "notes.txt",
        "5-link",
        "4-candidates/report.json",
        "../owner-evening",
    ],
)
def test_the_reader_finds_no_evening_the_root_does_not_list(root: Path, evening_id: str) -> None:
    """Only a name the listing shows is an evening: never a parent, a path below a set or the
    hidden staging directory."""
    assert read_evening(LocalEvenings(root), evening_id) is None


# --- the routes, called in process: the ASGI app takes one GET as uvicorn hands it over ---------


def _get(path: str) -> tuple[int, dict[str, str], bytes]:
    """One GET through `create_app()`'s ASGI callable: the status, the headers and the body."""
    sent: list[MutableMapping[str, Any]] = []
    path, _, query = path.partition("?")
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": query.encode("ascii"),
        "root_path": "",
        "headers": [(b"host", b"127.0.0.1")],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8001),
    }

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(message)

    asyncio.run(create_app()(scope, receive, send))
    start = next(message for message in sent if message["type"] == "http.response.start")
    headers = {name.decode("latin-1"): value.decode("latin-1") for name, value in start["headers"]}
    body = b"".join(
        message.get("body", b"") for message in sent if message["type"] == "http.response.body"
    )
    return start["status"], headers, body


@pytest.fixture
def served(root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The API reads the root under `$SWING_ARTIFACT_DIR`, as `swing demo` writes it."""
    monkeypatch.setenv("SWING_ARTIFACT_DIR", str(root.parent))
    return root


def _run(run_id: str, snapshot_as_of: str) -> dict[str, str]:
    """The README's stage-6 cutoff is every set's `as_of`."""
    return {
        "calculation_run_id": run_id,
        "snapshot_as_of": snapshot_as_of,
        "as_of": "2026-08-14T20:05:00.000000Z",
    }


def test_the_listing_route_names_each_evening_with_its_report_s_head_newest_first(
    served: Path,
) -> None:
    """Each accepted set with its run, outcome and stage-6 session as its report.json holds them
    and the number of its candidate rows; the refused set with the reader's reason."""
    status, headers, body = _get("/api/evenings")
    assert (status, headers["content-type"], headers["cache-control"]) == (
        200,
        "application/json",
        "no-store",
    )
    refused = served / "1-refused" / "result.json"
    assert json.loads(body) == {
        "evenings": [
            {
                "id": "4-candidates",
                "status": "accepted",
                "run": _run("run-test-candidates", "2026-08-13T20:20:00.000000Z"),
                "outcome": {
                    "kind": "candidates",
                    "headline": "2 candidate(s) on the watchlist at the daily cutoff "
                    "2026-08-13T20:20:00.000000Z.",
                },
                "stage_6": {"session_date": "2026-08-14"},
                "candidate_count": 2,
            },
            {
                "id": "3-market-closed",
                "status": "accepted",
                "run": _run("run-test-market-closed", "2026-08-13T20:20:00.000000Z"),
                "outcome": {
                    "kind": "valid_empty",
                    "headline": "Valid empty result: at the daily cutoff "
                    "2026-08-13T20:20:00.000000Z every instrument's candidacy was decided on the "
                    "available data and no instrument cleared the funnel.",
                },
                "stage_6": {"session_date": "2026-08-14"},
                "candidate_count": 0,
            },
            {
                "id": "2-data-shortage",
                "status": "accepted",
                "run": _run("run-test-data-shortage", "2026-08-13T20:15:59.000000Z"),
                "outcome": {
                    "kind": "insufficient_data",
                    "headline": "No candidates, and not a valid empty result: at the daily "
                    "cutoff 2026-08-13T20:15:59.000000Z 2 instrument(s) lack the data to decide "
                    "their candidacy.",
                },
                "stage_6": {"session_date": "2026-08-14"},
                "candidate_count": 0,
            },
            {
                "id": "1-refused",
                "status": "refused",
                "reason": f"1-refused/result.json hashes to {_sha256(refused)}; the record "
                f"names {LEADER_RECLAIM_RESULT_HASH}",
            },
        ],
        "more": False,
    }


def test_the_listing_route_starts_a_page_below_the_name_it_is_given(served: Path) -> None:
    """`before` names no set of its own: the sets older than it, newest first."""
    status, _, body = _get("/api/evenings?before=3-market-closed")
    listing = json.loads(body)
    assert (status, listing["more"]) == (200, False)
    assert [entry["id"] for entry in listing["evenings"]] == ["2-data-shortage", "1-refused"]


@pytest.mark.parametrize("name", SET_NAMES[:3])
def test_the_evening_route_serves_the_set_s_report_json_bytes_unchanged(
    served: Path, name: str
) -> None:
    assert _get(f"/api/evenings/{name}") == (
        200,
        {
            "content-type": "application/json",
            "cache-control": "no-store",
            "content-length": str((served / name / "report.json").stat().st_size),
            "x-session-date": "2026-08-13",
        },
        (served / name / "report.json").read_bytes(),
    )


def test_the_candidates_set_serves_the_readme_s_stage_6_rows_final_and_derived(
    served: Path,
) -> None:
    """The fixture README: LR-1 reclaims in interval 3 and LR-3 expires after 13 bars, so both
    rows are final, derived by the script and never stored."""
    status, _, body = _get("/api/evenings/4-candidates")
    assert status == 200
    rows = json.loads(body)["stage_6"]["rows"]
    assert [
        (row["instrument_id"], row["state"], row["final"], row["finality"]) for row in rows
    ] == [
        ("LR-1", "reclaimed", True, "derived, not stored"),
        ("LR-3", "expired", True, "derived, not stored"),
    ]


@pytest.mark.parametrize("name", ["5-unknown", ".4-candidates.k2j8.tmp", "..", "."])
def test_the_evening_route_answers_404_for_a_name_the_listing_does_not_show(
    served: Path, name: str
) -> None:
    status, headers, _ = _get(f"/api/evenings/{name}")
    assert (status, "x-session-date" in headers) == (404, False)


def test_the_evening_route_answers_409_with_the_reason_for_a_refused_set(served: Path) -> None:
    status, headers, body = _get("/api/evenings/1-refused")
    refused = served / "1-refused" / "result.json"
    assert "x-session-date" not in headers
    assert (status, headers["content-type"], json.loads(body)) == (
        409,
        "application/json",
        {
            "detail": f"1-refused/result.json hashes to {_sha256(refused)}; the record names "
            f"{LEADER_RECLAIM_RESULT_HASH}"
        },
    )


def test_the_evening_route_names_no_session_for_a_result_that_records_none(
    served: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A served set with no recorded session: the bytes, and no header to read."""
    report = (served / "4-candidates" / "report.json").read_bytes()
    monkeypatch.setattr(
        "swing.api.routes.read_evening",
        lambda _store, name: ServedEvening(name, report, None),
    )
    status, headers, body = _get("/api/evenings/4-candidates")
    assert (status, body, "x-session-date" in headers) == (200, report, False)


def test_the_newest_route_names_the_newest_set_alone(served: Path) -> None:
    status, headers, body = _get("/api/evenings/newest")
    assert (status, headers["content-type"], headers["cache-control"]) == (
        200,
        "application/json",
        "no-store",
    )
    assert json.loads(body) == {"id": "4-candidates"}


def test_the_newest_route_answers_null_before_the_first_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SWING_ARTIFACT_DIR", str(tmp_path))
    status, _, body = _get("/api/evenings/newest")
    assert (status, json.loads(body)) == (200, {"id": None})


def test_a_set_whose_report_json_is_not_a_report_is_refused_alone(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`read_side` checks the record and the result, not report.json: a hand-edited report
    without the head the listing reads is refused by its own reason, in the listing and by the
    evening route, and its neighbours are still listed."""
    evenings = tmp_path / "owner-evening"
    for name in ("4-candidates", "9-broken"):
        shutil.copytree(root / "4-candidates", evenings / name)
    (evenings / "9-broken" / "report.json").write_bytes(b'{"report_version":"report-v3"}')
    monkeypatch.setenv("SWING_ARTIFACT_DIR", str(tmp_path))
    reason = (
        "report.json is not a report document: its run, outcome, stage_6 or candidates is "
        "missing or malformed"
    )
    listing = json.loads(_get("/api/evenings")[2])["evenings"]
    assert [(entry["id"], entry["status"], entry.get("reason")) for entry in listing] == [
        ("9-broken", "refused", reason),
        ("4-candidates", "accepted", None),
    ]
    status, _, body = _get("/api/evenings/9-broken")
    assert (status, json.loads(body)) == (409, {"detail": reason})


def test_a_report_without_a_stage_6_session_is_still_listed(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The report holds `stage_6.session_date` as null when the session after the cutoff is not
    in the session list (`ReclaimSection`); such an evening is listed with that null, and its
    report served, never refused as malformed."""
    evenings = tmp_path / "owner-evening"
    shutil.copytree(root / "4-candidates", evenings / "4-candidates")
    report = evenings / "4-candidates" / "report.json"
    document = json.loads(report.read_bytes())
    document["stage_6"]["session_date"] = None
    report.write_bytes(json.dumps(document).encode("utf-8"))
    monkeypatch.setenv("SWING_ARTIFACT_DIR", str(tmp_path))
    listing = json.loads(_get("/api/evenings")[2])["evenings"]
    assert [(entry["status"], entry["stage_6"]) for entry in listing] == [
        ("accepted", {"session_date": None})
    ]
    assert _get("/api/evenings/4-candidates")[0] == 200


def test_an_absent_root_lists_no_evening(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SWING_ARTIFACT_DIR", str(tmp_path / "absent"))
    assert (_get("/api/evenings")[0], json.loads(_get("/api/evenings")[2])) == (
        200,
        {"evenings": [], "more": False},
    )


def test_an_empty_variable_means_the_demo_s_default_root(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As `swing demo` reads it: an empty `SWING_ARTIFACT_DIR` is unset, the root then
    `artifacts/owner-evening` under the working directory."""
    shutil.copytree(root / "3-market-closed", tmp_path / "artifacts/owner-evening/3-market-closed")
    monkeypatch.setenv("SWING_ARTIFACT_DIR", "")
    monkeypatch.chdir(tmp_path)
    listing = json.loads(_get("/api/evenings")[2])["evenings"]
    assert [(entry["id"], entry["status"]) for entry in listing] == [
        ("3-market-closed", "accepted")
    ]


def test_a_second_listing_reads_no_unchanged_set_again(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The listing keeps each set's entry while the set is unchanged: on a copy of the root the
    first listing reads its four sets, the second none, and both answer alike."""
    shutil.copytree(root, tmp_path / "owner-evening", symlinks=True)
    monkeypatch.setenv("SWING_ARTIFACT_DIR", str(tmp_path))
    read: list[Path] = []

    def counted(directory: Path) -> dict[str, bytes] | None:
        read.append(directory)
        return read_members(directory)

    monkeypatch.setattr("swing.infrastructure.evenings.read_members", counted)
    first = _get("/api/evenings")
    after_first = len(read)
    second = _get("/api/evenings")
    assert (after_first, len(read) - after_first, second) == (4, 0, first)


def test_a_set_changed_after_a_listing_is_listed_as_it_is_now(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A report.json rewritten in place with another headline, so another size, is read again
    and listed with that headline."""
    shutil.copytree(root / "4-candidates", tmp_path / "owner-evening" / "4-candidates")
    monkeypatch.setenv("SWING_ARTIFACT_DIR", str(tmp_path))
    _get("/api/evenings")
    report = tmp_path / "owner-evening" / "4-candidates" / "report.json"
    document = json.loads(report.read_bytes())
    document["outcome"]["headline"] = "Rewritten."
    report.write_bytes(json.dumps(document).encode("utf-8"))
    listing = json.loads(_get("/api/evenings")[2])["evenings"]
    assert [entry["outcome"] for entry in listing] == [
        {"kind": "candidates", "headline": "Rewritten."}
    ]


CLOCK_REALTIME_COARSE = 5  # Linux's id of the clock file timestamps use; `time` has no name for it


def test_a_set_moved_aside_and_back_during_a_listing_s_read_is_listed_as_it_is_now(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`commit_output` moves the previous set aside and, when its swap fails, back by rename,
    which keeps every inode and mtime. A listing whose signature came before the move and whose
    read fell into the gap keeps the refusal it saw; the next listing must not serve it, since
    the two moves changed the directory's ctime."""
    evenings = tmp_path / "owner-evening"
    directory = evenings / "4-candidates"
    shutil.copytree(root / "4-candidates", directory)
    monkeypatch.setenv("SWING_ARTIFACT_DIR", str(tmp_path))
    # a kernel with coarse timestamps stamps a whole tick (3-4 ms): the moves must fall in a
    # later one than the copy, or their ctime would be the copy's
    created = directory.lstat().st_ctime_ns
    while time.clock_gettime_ns(CLOCK_REALTIME_COARSE) <= created:
        pass

    def read_in_the_gap(store: EveningStore, name: str) -> Evening:
        found = evenings / name
        aside = evenings / ".4-candidates.k2j8.old"
        aside.mkdir()
        os.rename(found, aside / "set")
        try:
            return read_set(store, name)
        finally:
            os.rename(aside / "set", found)
            aside.rmdir()

    monkeypatch.setattr("swing.api.routes.read_set", read_in_the_gap)
    raced = json.loads(_get("/api/evenings")[2])["evenings"]
    monkeypatch.setattr("swing.api.routes.read_set", read_set)
    listing = json.loads(_get("/api/evenings")[2])["evenings"]
    assert [entry["status"] for entry in raced] == ["refused"]
    assert [(entry["id"], entry["status"]) for entry in listing] == [("4-candidates", "accepted")]


# --- the targets that write the evenings --------------------------------------------------------

OLDER, NEWER = "20261015T201500.000001Z", "20261016T201500.000002Z"  # fetch instants, the names
LOAD_ENV = "if [ -f .env ]; then set -ae; . ./.env; set +ae; fi"  # as `make demo` loads .env


def _make(*arguments: str, dry_run: bool = True) -> subprocess.CompletedProcess[str]:
    """make at the repository root as the owner types it: no flag, level or variable of a make
    running this suite (`make test`) and no EVENING from the shell; `uv` as UV."""
    environment = {
        name: value
        for name, value in os.environ.items()
        if name not in {"MAKEFLAGS", "MAKELEVEL", "EVENING"}
    }
    return subprocess.run(
        ["make", *(["-n"] if dry_run else []), "UV=uv", *arguments],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def _fetches(tmp_path: Path) -> Path:
    """Two fetch directories, named as the fetch names them, each with its manifest.json."""
    fetches = tmp_path / "alpaca"
    for name in (NEWER, OLDER):
        (fetches / name).mkdir(parents=True)
        (fetches / name / "manifest.json").write_text("{}\n", encoding="utf-8")
    return fetches


def _evening_command(manifest: Path, name: str, *, load_env: str = LOAD_ENV, uv: str = "uv") -> str:
    """The demo of leader_reclaim on the fetch, its set under owner-evening named by the fetch,
    the raw archive as `make demo` names it."""
    return (
        f"{load_env}; {uv} run --frozen --offline swing demo --setup setups/leader_reclaim_v1.json "
        f'--manifest {manifest} --output "${{SWING_ARTIFACT_DIR:-artifacts}}/owner-evening/{name}" '
        '--raw-dir "${SWING_RAW_DIR:-.local/raw}"'
    )


def test_make_evening_runs_the_demo_on_the_newest_fetch(tmp_path: Path) -> None:
    """With no EVENING, the newest fetch under FETCH_ROOT by its name, the fetch instant; the set
    lands in owner-evening under that name, the root the listing reads."""
    fetches = _fetches(tmp_path)
    completed = _make("evening", f"FETCH_ROOT={fetches}")
    assert (completed.returncode, completed.stdout, completed.stderr) == (
        0,
        _evening_command(fetches / NEWER / "manifest.json", NEWER) + "\n",
        "",
    )


def test_make_evening_names_the_set_after_the_fetch_evening_names(tmp_path: Path) -> None:
    manifest = tmp_path / "X" / "manifest.json"
    completed = _make("evening", f"EVENING={manifest}", f"FETCH_ROOT={tmp_path / 'empty'}")
    assert (completed.returncode, completed.stdout) == (0, _evening_command(manifest, "X") + "\n")


def test_make_evenings_runs_every_fetch_oldest_first(tmp_path: Path) -> None:
    """After a format change every evening is made again: `make evening` once per fetch, oldest
    first; under -n the recursive make lines still run and print."""
    fetches = _fetches(tmp_path)
    completed = _make("evenings", f"FETCH_ROOT={fetches}")
    assert completed.returncode == 0
    assert [line for line in completed.stdout.splitlines() if " swing demo " in line] == [
        _evening_command(fetches / OLDER / "manifest.json", OLDER),
        _evening_command(fetches / NEWER / "manifest.json", NEWER),
    ]


def test_make_evenings_goes_on_past_a_failed_evening_and_then_fails(tmp_path: Path) -> None:
    """Every demo failing (UV=false, .env not loaded): both evenings are tried, oldest first, each
    failure reported, and make exits 2, its status for the loop's Error 1."""
    fetches = _fetches(tmp_path)
    completed = _make("evenings", f"FETCH_ROOT={fetches}", "UV=false", "LOAD_ENV=:", dry_run=False)
    assert completed.returncode == 2
    assert [line for line in completed.stdout.splitlines() if " swing demo " in line] == [
        _evening_command(fetches / name / "manifest.json", name, load_env=":", uv="false")
        for name in (OLDER, NEWER)
    ]
    failures = [line.rsplit(": ", 1)[-1] for line in completed.stderr.splitlines() if "***" in line]
    assert failures == ["evening] Error 1", "evening] Error 1", "evenings] Error 1"]


@pytest.mark.parametrize("target", ["evening", "evenings"])
def test_make_stops_when_no_fetch_is_under_the_root(tmp_path: Path, target: str) -> None:
    """make's own status for an error, 2, with the message and no command run; `evenings` stops
    as `evening` does."""
    empty = tmp_path / "empty"
    empty.mkdir()
    completed = _make(target, f"FETCH_ROOT={empty}")
    assert (completed.returncode, completed.stdout) == (2, "")
    assert f"*** no fetch under {empty}: run the fetch first, or set FETCH_ROOT.  Stop." in (
        completed.stderr
    )


# --- what the API may do and load ---------------------------------------------------------------


def _route_methods(routes: Iterable[object]) -> dict[str, set[str]]:
    """Each route's path and methods, through included routers: FastAPI 0.141 keeps an included
    router as one entry holding `original_router`, whose routes carry no prefix."""
    found: dict[str, set[str]] = {}
    for route in routes:
        included = getattr(route, "original_router", None)
        if included is not None:
            found |= _route_methods(included.routes)
        else:
            found[str(getattr(route, "path", None))] = set(getattr(route, "methods", None) or ())
    return found


def test_no_route_writes() -> None:
    """Every route answers GET (the documentation pages HEAD too): no write route. The walk must
    reach the API's own routes, or the check would pass on the documentation pages alone."""
    routes = _route_methods(create_app().routes)
    assert {"/health", "/evenings", "/evenings/{evening_id}"} <= set(routes)
    assert set().union(*routes.values()) == {"GET", "HEAD"}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
    return names


SRC = ROOT / "src" / "swing"


@pytest.mark.parametrize(
    ("module", "allowed"),
    [
        ("api/app.py", {"swing.api.routes"}),
        ("api/routes.py", {"swing.api.schemas", "swing.infrastructure.evenings"}),
        ("api/schemas.py", set()),
        ("infrastructure/evenings.py", {"swing.reporting.artifacts", "swing.reporting.preview"}),
    ],
)
def test_the_api_and_its_reader_import_no_database_calculation_or_ingestion_module(
    module: str, allowed: set[str]
) -> None:
    """Direct imports, as the reporting and replay guards read them: the routes reach the sets
    only through the reader, the reader only through the preview's acceptance; `read_side` loads
    calculation modules and `ingestion.market_data` in turn, never a database module (the next
    test)."""
    imported = _imports(SRC / module)
    assert {name for name in imported if name.startswith("swing")} <= allowed
    assert "psycopg" not in {name.split(".")[0] for name in imported}


def test_the_app_loads_no_database_module_in_a_fresh_interpreter() -> None:
    probe = (
        "import sys, swing.api.app; print(sorted(name for name in sys.modules if "
        "name.split('.')[0] == 'psycopg' or name in "
        "('swing.infrastructure.database', 'swing.infrastructure.results', 'swing.runs')))"
    )
    completed = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert (completed.returncode, completed.stdout, completed.stderr) == (0, "[]\n", "")


# --- the web's Turkish labels against the engine's vocabularies ---------------------------------

LABELS = ROOT / "web" / "src" / "labels.ts"


def _labels(name: str) -> dict[str, str]:
    """One `Record<string, string>` of labels.ts: keys bare or quoted, values one string each."""
    text = LABELS.read_text(encoding="utf-8")
    body = text.split(f"export const {name}: Record<string, string> = {{", 1)[1]
    body = body.split("\n};", 1)[0]
    return {
        quoted or bare: value
        for quoted, bare, value in re.findall(r'(?:"([^"]+)"|(\w+)):\s+"([^"]*)"', body)
    }


def test_every_code_a_report_holds_has_a_turkish_label_without_a_digit() -> None:
    """A code without a label would show the report's English text alone; no label holds a
    digit, so every digit on screen is the served data's (the browser suite's check)."""
    expected = {
        "outcomeLabels": {kind.value for kind in OutcomeKind},
        "stageLabels": {stage.value for stage in Stage},
        "stepLabels": {step.value for step in FunnelStep},
        "statusLabels": {status.value for status in StageStatus},
        "indexLegLabels": {status.value for status in StageStatus},
        "volatilityLegLabels": {status.value for status in StageStatus},
        "contextStatusLabels": {status.value for status in StageStatus},
        "reasonLabels": {code.value for code in ReasonCode},
        "reclaimStateLabels": {state.value for state in ReclaimState},
        "eventLabels": {kind.value for kind in EventKind},
        "finalityLabels": {FINALITY_STORED, FINALITY_DERIVED},
        "edgeLabels": {EDGE_ABOVE, EDGE_BELOW},
        "unitLabels": {value for name, value in vars(types).items() if name.startswith("UNIT_")},
    }
    labels = {name: _labels(name) for name in expected}
    assert {name: set(found) for name, found in labels.items()} == expected
    assert [
        text for found in labels.values() for text in found.values() if re.search(r"\d", text)
    ] == []
    order = LABELS.read_text(encoding="utf-8").split("export const stageOrder = [", 1)[1]
    assert re.findall(r'"(\w+)"', order.split("]", 1)[0]) == [stage.value for stage in Stage]
