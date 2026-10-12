"""Independent references for the one JSON-schema loader, `swing.infrastructure.schemas` (#33).

Every expected message is a literal built from the test's own `tmp_path` and the texts of the
standard library and jsonschema measured before the code (worklog
`2026-10-11-schema-loader-error.md`), never read back from the loader. The depth 100 000 and the
1 MiB thread stack are those of `conftest.in_a_small_stack`.
"""

import json
import re
from pathlib import Path

import pytest
from conftest import FIXTURE_DIR, in_a_small_stack
from jsonschema import Draft202012Validator, SchemaError

from swing.infrastructure.archive import RawArchive
from swing.infrastructure.schemas import SchemaFileError, load_schema_validator
from swing.ingestion.dataset import load_manifest
from swing.runs import CommandError, note_input

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "schemas"
PACKAGE = ROOT / "src" / "swing"
# jsonschema's one-line text for `{"type": 12}` at its path in the schema: the metaschema wants a
# type name or a list of them.
TYPE_12 = "$.type: 12 is not valid under any of the given schemas"


@pytest.mark.parametrize(
    "name",
    [
        "calendar.schema.json",
        "dataset-manifest.schema.json",
        "extraction.schema.json",
        "setup.schema.json",
    ],
)
def test_each_shipped_schema_loads_as_a_draft_2020_12_validator(name: str) -> None:
    """L1, a characterisation pin: green before #33 and after it."""
    assert isinstance(load_schema_validator(SCHEMA_DIR / name), Draft202012Validator)


def test_a_missing_file_is_the_loader_error_naming_it(tmp_path: Path) -> None:
    """L2. The message embeds the OSError's own text, which names the path again, quoted as
    Python's `repr` quotes it."""
    path = tmp_path / "absent.schema.json"
    with pytest.raises(SchemaFileError) as raised:
        load_schema_validator(path)
    assert str(raised.value) == (
        f"{path}: cannot load the JSON schema: [Errno 2] No such file or directory: {str(path)!r}"
    )
    assert isinstance(raised.value.__cause__, OSError)


def test_bytes_that_are_not_utf8_are_the_loader_error_naming_the_file(tmp_path: Path) -> None:
    """L3. 0xFF is never a UTF-8 lead byte."""
    path = tmp_path / "latin.schema.json"
    path.write_bytes(b"\xff{")
    with pytest.raises(SchemaFileError) as raised:
        load_schema_validator(path)
    assert str(raised.value) == (
        f"{path}: cannot load the JSON schema: "
        "'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"
    )
    assert isinstance(raised.value.__cause__, UnicodeDecodeError)


def test_text_that_is_not_json_is_the_loader_error_naming_the_file(tmp_path: Path) -> None:
    """L4."""
    path = tmp_path / "brace.schema.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(SchemaFileError) as raised:
        load_schema_validator(path)
    assert str(raised.value) == (
        f"{path}: cannot load the JSON schema: "
        "Expecting property name enclosed in double quotes: line 1 column 2 (char 1)"
    )
    assert isinstance(raised.value.__cause__, json.JSONDecodeError)


def test_json_that_is_no_draft_2020_12_schema_is_the_loader_error_naming_the_file(
    tmp_path: Path,
) -> None:
    """L5. jsonschema's one-line text at its path in the schema, never its multi-line dump
    (owner decision 5, 2026-10-12); the raised error is not itself a SchemaError."""
    path = tmp_path / "type12.schema.json"
    path.write_text('{"type": 12}', encoding="utf-8")
    with pytest.raises(SchemaFileError) as raised:
        load_schema_validator(path)
    assert str(raised.value) == f"{path}: cannot load the JSON schema: {TYPE_12}"
    assert isinstance(raised.value.__cause__, SchemaError)
    assert not isinstance(raised.value, SchemaError)


def test_a_file_nested_too_deeply_to_decode_is_the_loader_error(tmp_path: Path) -> None:
    """L6. No RecursionError escapes."""
    path = tmp_path / "deep.schema.json"
    path.write_text("[" * 100_000 + "]" * 100_000, encoding="ascii")
    raised = in_a_small_stack(lambda: load_schema_validator(path))
    assert isinstance(raised, SchemaFileError)
    assert str(raised) == f"{path}: the JSON schema is nested too deeply"
    assert isinstance(raised.__cause__, RecursionError)


def test_a_refusal_whose_dump_cannot_print_is_worded_on_one_line(tmp_path: Path) -> None:
    """L8 (Review 2, 2026-10-12). This 2010-byte file decodes and jsonschema refuses its `type`
    list; the multi-line dump of that refusal recurses past the interpreter's limit, the
    one-line text does not, so the message is the text and no RecursionError escapes."""
    path = tmp_path / "deep-type.schema.json"
    nested = "[" * 1000 + "]" * 1000
    path.write_text('{"type": ' + nested + "}", encoding="ascii")
    with pytest.raises(SchemaFileError) as raised:
        load_schema_validator(path)
    assert str(raised.value) == (
        f"{path}: cannot load the JSON schema: $.type: {nested} is not valid under any of the "
        "given schemas"
    )
    assert isinstance(raised.value.__cause__, SchemaError)


def test_a_pattern_the_regex_compiler_cannot_size_is_the_loader_error(tmp_path: Path) -> None:
    """L9 (Review 2, 2026-10-12). The metaschema's `regex` format check compiles each `pattern`;
    a repetition count the compiler cannot hold raises OverflowError, neither a SchemaError nor
    a ValueError, so the loader names it with the compiler's text."""
    path = tmp_path / "overflow.schema.json"
    path.write_text('{"pattern": "a{4294967296}"}', encoding="utf-8")
    with pytest.raises(SchemaFileError) as raised:
        load_schema_validator(path)
    assert str(raised.value) == (
        f"{path}: cannot load the JSON schema: the repetition number is too large"
    )
    assert isinstance(raised.value.__cause__, OverflowError)


def test_the_loader_error_is_a_value_error() -> None:
    """L7. It pins the seam of `swing.runs.note_input`, whose `except` around the claim-schema
    load names `ValueError`; N1 below runs that seam."""
    assert issubclass(SchemaFileError, ValueError)


def test_a_claim_schema_that_does_not_load_stops_the_note_projection_naming_it(
    tmp_path: Path,
) -> None:
    """N1 (owner decision 4, 2026-10-11). `swing.runs.note_input` turns the loader error into a
    `CommandError` that names the claim schema, which `run_demo` reports as its stored run's
    `ArtifactError`, exit 1. The note and claim are the shipped fixture files, stored in a fresh
    archive; no database."""
    loaded = load_manifest(FIXTURE_DIR / "manifest.json", schema_dir=SCHEMA_DIR)
    archive = RawArchive(tmp_path / "raw")
    archive.store((FIXTURE_DIR / "text" / "note-0001.md").read_bytes())
    archive.store((FIXTURE_DIR / "text" / "note-0001.claim.json").read_bytes())
    schema_dir = tmp_path / "schemas"
    schema_dir.mkdir()
    schema = schema_dir / "extraction.schema.json"
    schema.write_text('{"type": 12}', encoding="utf-8")
    with pytest.raises(CommandError) as raised:
        note_input(loaded, archive, schema_dir=schema_dir)
    (problem,) = raised.value.problems
    assert problem == (
        f"the source note cannot be rendered: {schema}: cannot load the JSON schema: {TYPE_12}"
    )


def test_jsonschema_schema_error_is_named_only_by_the_loader() -> None:
    """The standing form of #33's outcome check, `grep -rn SchemaError src/` matching only the
    loader (its follow-up C2): the one-loader rule drifted once before, from #11's single
    wrapper to three copies under an ADR sentence that still said "once". A token scan over the
    package's source, so an import and an attribute access are both caught."""
    naming = {
        path.relative_to(PACKAGE).as_posix()
        for path in sorted(PACKAGE.rglob("*.py"))
        if re.search(r"\bSchemaError\b", path.read_text(encoding="utf-8"))
    }
    assert naming == {"infrastructure/schemas.py"}
