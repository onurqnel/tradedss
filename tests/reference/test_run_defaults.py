"""Independent references for the fixture run defaults `swing demo` reads (issue #5).

The expected values are the literals of the `fixture` block of `fixtures/demo/manifest.json` as
`fixtures/demo/README.md` documents them: the two cutoffs five minutes after the 2026-08-27 and
2026-08-28 closes (20:00Z, EDT), the sectors and the benchmark, and the corporate-action file
hash recorded with `sha256sum` (worklog 2026-09-13). Since issue #7 the run's sessions come
from the versioned calendar, so the fixture's `sessions.csv` is no run default. Every run-default
refusal is a hand edit of a copy of the manifest document, refused by `load_manifest` before
anything is written.

Since issue #29 the source-note facts `swing demo` hands the report are pinned here too, without
a database: `swing.runs.note_input` over the loaded demo manifest and a temporary archive holding
the note and the claim. Each expected value is read by hand from the manifest's `fixture.text`
block (the claim's readiness from its `fixture.inputs` entry) or from the claim file, whose two
instants are its `-04:00` times written in UTC; the note's hash is its `sha256sum`. An archive
holding only the claim is refused as a command error that names the note's hash. The
`fixture.text` bindings it looks up are refused when the manifest is loaded if they name no input
of their kind or a second note is listed. The demo's instants coincide, so a copy of its `fixture`
block sets them apart and each fact is read from its own field; a note that is not UTF-8 is a
command error too.
"""

import hashlib
import json
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from conftest import plain_manifest_hash

from swing.calculation.types import LLMExtractedRawData
from swing.infrastructure.archive import RawArchive
from swing.ingestion.dataset import IngestionError, load_manifest
from swing.reporting.model import NoteInput
from swing.runs import CommandError, note_input

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "fixtures" / "demo" / "manifest.json"
TEXT_DIR = ROOT / "fixtures" / "demo" / "text"
SCHEMA_DIR = ROOT / "schemas"
# sha256sum fixtures/demo/corporate_actions.csv (worklog 2026-09-13)
CORPORATE_ACTIONS_HASH = "6a56ff806534818083cbb19a19fb125a3eefa5ee9f742f7deaf5aafa82410ff8"
# sha256sum fixtures/demo/text/note-0001.md (worklog 2026-10-10)
NOTE_SHA256 = "8c203c156360b5dc78712f81b4e8f3e19ee28160c0bc9f22ad5d9d8fdf59d1dd"


def test_the_loaded_manifest_carries_the_typed_run_defaults() -> None:
    defaults = load_manifest(MANIFEST, schema_dir=SCHEMA_DIR).run_defaults
    assert defaults.benchmark_instrument_id == "BENCH"
    assert dict(defaults.sector_proxies) == {"SYN-A": "SECT-A", "SYN-B": "SECT-B"}
    assert defaults.snapshot_as_of == datetime(2026, 8, 27, 20, 5, tzinfo=UTC)
    assert defaults.reclaim_as_of == datetime(2026, 8, 28, 20, 5, tzinfo=UTC)
    assert defaults.corporate_actions.input_ref == "corporate_actions.csv"
    assert defaults.corporate_actions.content_hash == CORPORATE_ACTIONS_HASH


def _reclaim_before_snapshot(document: dict[str, Any]) -> None:
    document["fixture"]["cutoff"]["suggested_reclaim_as_of"] = "2026-08-27T20:04:00.000000Z"


def _reclaim_missing(document: dict[str, Any]) -> None:
    del document["fixture"]["cutoff"]["suggested_reclaim_as_of"]


def _reclaim_malformed(document: dict[str, Any]) -> None:
    document["fixture"]["cutoff"]["suggested_reclaim_as_of"] = "2026-08-28T20:05:00.0000001Z"


def _corporate_actions_undeclared(document: dict[str, Any]) -> None:
    # a real fixture file, but not one the block declares as data-only
    document["fixture"]["corporate_actions_file"] = "corrections/SYN-B1.2026-08-27.csv"


@pytest.mark.parametrize(
    ("edit", "named"),
    [
        (_reclaim_before_snapshot, "suggested_reclaim_as_of"),
        (_reclaim_missing, "suggested_reclaim_as_of"),
        (_reclaim_malformed, "suggested_reclaim_as_of"),
        (_corporate_actions_undeclared, "corporate_actions_file"),
    ],
)
def test_a_faulty_run_default_is_refused_when_the_manifest_is_loaded(
    tmp_path: Path, edit: Callable[[dict[str, Any]], None], named: str
) -> None:
    document = json.loads(MANIFEST.read_text(encoding="utf-8"))
    edit(document)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(IngestionError, match=named):
        load_manifest(path, schema_dir=SCHEMA_DIR)


def _note_ref_not_a_note_input(document: dict[str, Any]) -> None:
    document["fixture"]["text"]["content_revision"]["input_ref"] = "text/other.md"


def _claim_ref_not_a_claim_input(document: dict[str, Any]) -> None:
    document["fixture"]["text"]["extraction_run"]["claim_ref"] = "text/other.json"


def _a_second_note_input(document: dict[str, Any]) -> None:
    # listed in the contract's order and rehashed, so only the one-note check can refuse it
    document["inputs"].append(
        {
            "content_hash": hashlib.sha256(b"# Another note\n").hexdigest(),
            "input_kind": "note",
            "input_ref": "text/note-0000.md",
        }
    )
    document["inputs"].sort(
        key=lambda item: (item["input_kind"], item["input_ref"], item["content_hash"])
    )
    document["fixture"]["inputs"]["text/note-0000.md"] = {
        "description": "an earlier note",
        "media_type": "text/markdown",
        "received_at": "2026-08-28T01:00:00.000000Z",
        "ready_at": "2026-08-28T01:00:00.000000Z",
    }
    document["manifest_hash"] = plain_manifest_hash(document)


@pytest.mark.parametrize(
    ("edit", "named"),
    [
        (_note_ref_not_a_note_input, "names text/other.md in fixture.text but not as a note input"),
        (
            _claim_ref_not_a_claim_input,
            "names text/other.json in fixture.text but not as a claim input",
        ),
        (_a_second_note_input, "lists more than one note input"),
    ],
)
def test_a_text_binding_fault_is_refused_when_the_manifest_is_loaded(
    tmp_path: Path, edit: Callable[[dict[str, Any]], None], named: str
) -> None:
    """`note_input` looks the note and the claim up by these bindings (issue #29)."""
    document = json.loads(MANIFEST.read_text(encoding="utf-8"))
    edit(document)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(IngestionError, match=named):
        load_manifest(path, schema_dir=SCHEMA_DIR)


def test_the_note_facts_come_from_the_loaded_manifest_and_the_archive(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in [name for name in os.environ if name.startswith("POSTGRES_")]:
        monkeypatch.delenv(name)
    archive = RawArchive(tmp_path / "raw")
    for name in ("note-0001.md", "note-0001.claim.json"):
        archive.store((TEXT_DIR / name).read_bytes())
    loaded = load_manifest(MANIFEST, schema_dir=SCHEMA_DIR)
    note = note_input(loaded, archive, schema_dir=SCHEMA_DIR)
    assert type(note) is NoteInput
    assert note.source_id == "owner-notes"
    assert note.display_name == "Owner notes"
    assert note.rights_display is True
    assert note.content_revision_id == "note-0001-r1"
    assert note.published_at == datetime(2026, 8, 28, 1, 10, tzinfo=UTC)
    assert note.note_ready_at == datetime(2026, 8, 28, 1, 12, tzinfo=UTC)
    assert hashlib.sha256(note.note_text.encode("utf-8")).hexdigest() == NOTE_SHA256
    assert len(note.note_text) == 759
    assert note.note_text[113:121] == "about 3%"
    assert note.claim == LLMExtractedRawData(
        source_revision_id="note-0001-r1",
        extraction_run_id="xr-fixture-0001",
        raw_value_text="about 3%",
        evidence_start=113,
        evidence_end=121,
        published_at=datetime(2026, 8, 28, 1, 10, tzinfo=UTC),
        received_at=datetime(2026, 8, 28, 1, 12, tzinfo=UTC),
    )
    assert note.claim_ready_at == datetime(2026, 8, 28, 1, 13, tzinfo=UTC)
    assert note.extraction_finished_at == datetime(2026, 8, 28, 1, 13, tzinfo=UTC)
    assert note.extractor_type == "fixture"


def test_a_note_missing_from_the_archive_cannot_be_rendered(tmp_path: Path) -> None:
    loaded = load_manifest(MANIFEST, schema_dir=SCHEMA_DIR)
    archive = RawArchive(tmp_path / "raw")
    archive.store((TEXT_DIR / "note-0001.claim.json").read_bytes())
    missing = f"cannot be rendered: raw object {NOTE_SHA256} is not in the archive"
    with pytest.raises(CommandError, match=missing):
        note_input(loaded, archive, schema_dir=SCHEMA_DIR)


def _instants_apart(document: dict[str, Any]) -> None:
    # the demo's instants coincide; the revision stays ready at 01:12, the claim input at 01:13
    text = document["fixture"]["text"]
    text["source"]["rights"]["display"] = False
    text["content_revision"]["published_at"] = "2026-08-28T01:05:00.000000Z"
    text["content_revision"]["received_at"] = "2026-08-28T01:11:00.000000Z"
    text["extraction_run"]["started_at"] = "2026-08-28T01:12:30.000000Z"
    text["extraction_run"]["finished_at"] = "2026-08-28T01:12:50.000000Z"
    claim_input = document["fixture"]["inputs"]["text/note-0001.claim.json"]
    claim_input["received_at"] = "2026-08-28T01:12:30.000000Z"


def test_each_note_fact_comes_from_its_own_field(tmp_path: Path) -> None:
    """A copy whose `fixture` block (outside the hash) sets apart what the demo shares."""
    document = json.loads(MANIFEST.read_text(encoding="utf-8"))
    _instants_apart(document)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    archive = RawArchive(tmp_path / "raw")
    for name in ("note-0001.md", "note-0001.claim.json"):
        archive.store((TEXT_DIR / name).read_bytes())
    note = note_input(load_manifest(path, schema_dir=SCHEMA_DIR), archive, schema_dir=SCHEMA_DIR)
    assert note.rights_display is False
    assert note.published_at == datetime(2026, 8, 28, 1, 5, tzinfo=UTC)
    assert note.note_ready_at == datetime(2026, 8, 28, 1, 12, tzinfo=UTC)
    assert note.extraction_finished_at == datetime(2026, 8, 28, 1, 12, 50, tzinfo=UTC)
    assert note.claim_ready_at == datetime(2026, 8, 28, 1, 13, tzinfo=UTC)


def test_a_note_that_is_not_utf8_cannot_be_rendered(tmp_path: Path) -> None:
    data = (TEXT_DIR / "note-0001.md").read_bytes()[:-1] + b"\xff\n"
    document = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for item in document["inputs"]:
        if item["input_ref"] == "text/note-0001.md":
            item["content_hash"] = hashlib.sha256(data).hexdigest()
    document["manifest_hash"] = plain_manifest_hash(document)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    archive = RawArchive(tmp_path / "raw")
    for blob in (data, (TEXT_DIR / "note-0001.claim.json").read_bytes()):
        archive.store(blob)
    loaded = load_manifest(path, schema_dir=SCHEMA_DIR)
    with pytest.raises(CommandError, match="cannot be rendered: 'utf-8' codec can't decode"):
        note_input(loaded, archive, schema_dir=SCHEMA_DIR)
