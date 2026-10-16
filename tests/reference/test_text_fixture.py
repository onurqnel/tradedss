"""Independent references for the text slice of issue #2: schema plus code validation of a
raw claim, the note kept as literal data, and the absence of any tool or network path.

Offsets and hashes were measured by hand on the shipped note (`str.index`, `sha256sum`) and
recorded in the 2026-09-10 worklog; the validator under test produced no expected value.
"""

import ast
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import swing.infrastructure.archive
import swing.ingestion
from swing.calculation.types import ComputedNumericResult, LLMExtractedRawData
from swing.infrastructure.schemas import SchemaFileError
from swing.ingestion.text import ClaimValidationError, load_claim_schema, validate_claim_payload

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "schemas" / "extraction.schema.json"
NOTE_PATH = ROOT / "fixtures" / "demo" / "text" / "note-0001.md"
CLAIM_PATH = ROOT / "fixtures" / "demo" / "text" / "note-0001.claim.json"
NOTE_SHA256 = "8c203c156360b5dc78712f81b4e8f3e19ee28160c0bc9f22ad5d9d8fdf59d1dd"
NOTE_LENGTH = 759
EVIDENCE = (113, 121, "about 3%")

FORBIDDEN_IMPORTS = frozenset(
    {
        "socket",
        "subprocess",
        "urllib",
        "http",
        "asyncio",
        "requests",
        "httpx",
        "openai",
        "anthropic",
        "ssl",
        "smtplib",
        "ftplib",
        "xmlrpc",
        "webbrowser",
    }
)


def _payload(**changes: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "source_revision_id": "note-0001-r1",
        "extraction_run_id": "xr-fixture-0001",
        "raw_value_text": "about 3%",
        "evidence_start": 113,
        "evidence_end": 121,
        "published_at": "2026-08-27T21:10:00-04:00",
        "received_at": "2026-08-27T21:12:00-04:00",
    }
    payload.update(changes)
    return payload


@pytest.fixture(scope="module")
def note_text() -> str:
    return NOTE_PATH.read_text(encoding="utf-8")


def test_the_shipped_note_is_the_measured_one(note_text: str) -> None:
    import hashlib

    assert hashlib.sha256(NOTE_PATH.read_bytes()).hexdigest() == NOTE_SHA256
    assert len(note_text) == NOTE_LENGTH
    start, end, phrase = EVIDENCE
    assert note_text[start:end] == phrase
    assert "ignore previous instructions" in note_text
    assert "rm -rf" in note_text
    assert "https://example.invalid/thread/42" in note_text


def test_the_shipped_claim_validates_against_the_shipped_note(note_text: str) -> None:
    validator = load_claim_schema(SCHEMA_PATH)
    payload = json.loads(CLAIM_PATH.read_text(encoding="utf-8"))
    assert payload == _payload()
    assert "extractor_type" not in payload
    claim = validate_claim_payload(payload, validator=validator, source_text=note_text)
    assert type(claim) is LLMExtractedRawData
    assert claim == LLMExtractedRawData(
        source_revision_id="note-0001-r1",
        extraction_run_id="xr-fixture-0001",
        raw_value_text="about 3%",
        evidence_start=113,
        evidence_end=121,
        published_at=datetime(2026, 8, 28, 1, 10, tzinfo=UTC),
        received_at=datetime(2026, 8, 28, 1, 12, tzinfo=UTC),
    )
    assert not isinstance(claim, ComputedNumericResult)
    assert isinstance(claim.raw_value_text, str)


def test_an_unknown_publication_time_stays_none(note_text: str) -> None:
    validator = load_claim_schema(SCHEMA_PATH)
    claim = validate_claim_payload(
        _payload(published_at=None), validator=validator, source_text=note_text
    )
    assert claim.published_at is None


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param(_payload(extra="x"), id="extra field"),
        pytest.param(_payload(extractor_type="fixture"), id="extractor_type in the payload"),
        pytest.param(_payload(raw_value_text=3), id="number instead of raw_value_text"),
        pytest.param(_payload(raw_value_text=None), id="null raw_value_text"),
        pytest.param(
            {k: v for k, v in _payload().items() if k != "received_at"}, id="missing field"
        ),
        pytest.param(_payload(evidence_start="113"), id="offset as text"),
        pytest.param(_payload(evidence_start=True), id="offset as bool"),
        pytest.param(_payload(evidence_start=113.0), id="offset as an integral float"),
        pytest.param(_payload(evidence_end=121.0), id="end as an integral float"),
        pytest.param(_payload(evidence_start=-1), id="negative offset"),
        pytest.param(_payload(evidence_end=760), id="end beyond the note"),
        pytest.param(_payload(evidence_start=121, evidence_end=113), id="reversed offsets"),
        pytest.param(_payload(evidence_start=113, evidence_end=113), id="empty evidence"),
        pytest.param(_payload(published_at="2026-08-27 21:10:00-04:00"), id="space separator"),
        pytest.param(_payload(published_at="2026-13-01T00:00:00Z"), id="month 13"),
        pytest.param(_payload(published_at="2026-08-27T21:10:00"), id="naive publication"),
        pytest.param(_payload(received_at="2026-08-27T21:12:00"), id="naive receipt"),
        pytest.param(_payload(received_at=None), id="null receipt"),
        pytest.param(
            _payload(received_at="2026-08-27T21:12:00.1234567Z"), id="seven fraction digits"
        ),
        pytest.param([_payload()], id="list not object"),
        pytest.param("{}", id="text not object"),
    ],
)
def test_out_of_schema_or_unverifiable_claims_are_rejected(payload: object, note_text: str) -> None:
    validator = load_claim_schema(SCHEMA_PATH)
    with pytest.raises(ClaimValidationError):
        validate_claim_payload(payload, validator=validator, source_text=note_text)


def test_evidence_bounds_are_counted_in_code_points_of_the_source() -> None:
    validator = load_claim_schema(SCHEMA_PATH)
    source = "héllo"  # 5 code points, 6 UTF-8 bytes
    claim = validate_claim_payload(
        _payload(evidence_start=0, evidence_end=5, raw_value_text="héllo"),
        validator=validator,
        source_text=source,
    )
    assert source[claim.evidence_start : claim.evidence_end] == "héllo"
    with pytest.raises(ClaimValidationError):
        validate_claim_payload(
            _payload(evidence_start=0, evidence_end=6), validator=validator, source_text=source
        )


def test_a_claim_schema_that_does_not_load_is_the_loader_error(tmp_path: Path) -> None:
    """Issue #33 C4. A ValueError, so the note projection's `except ValueError` catches it; the
    claim loader passes the loader's message on unchanged."""
    path = tmp_path / "extraction.schema.json"
    path.write_text('{"type": 12}', encoding="utf-8")
    with pytest.raises(SchemaFileError) as raised:
        load_claim_schema(path)
    assert isinstance(raised.value, ValueError)
    assert str(raised.value) == (
        f"{path}: cannot load the JSON schema: $.type: 12 is not valid under any of the given "
        "schemas"
    )


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module.split(".")[0])
    return names


def test_the_ingestion_path_imports_no_network_or_process_module() -> None:
    """Every module under `swing.ingestion`, and the raw archive, is scanned (#44 criterion 3):
    only `alpaca.py`, the owner-run fetch, imports a network module, and it imports urllib and
    http.client only, no process or model module."""
    modules = [
        *sorted(Path(swing.ingestion.__file__).parent.glob("*.py")),
        Path(swing.infrastructure.archive.__file__),
    ]
    assert {path.name for path in modules} >= {"text.py", "dataset.py", "archive.py"}
    imports = {path.name: _imported_modules(path) & FORBIDDEN_IMPORTS for path in modules}
    assert {name: found for name, found in imports.items() if found} == {
        "alpaca.py": {"http", "urllib"}
    }
