"""Independent references for the dataset and calculation-run manifest contracts.

The canonical JSON bytes below are written by hand and hashed with `sha256sum` in the
shell (worklog 2026-09-10); the module under test never produced an expected value.
"""

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from conftest import in_a_small_stack

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_CONTRACT_VERSION,
    CanonicalValue,
    ContractError,
    calculation_run_manifest_document,
    canonical_json_bytes,
    dataset_manifest_document,
    make_calculation_run_manifest,
    make_dataset_manifest,
    make_dataset_manifest_input,
    sha256_hex,
)
from swing.calculation.types import CalculationRunManifest, DatasetManifest, InputKind, RunMode
from swing.infrastructure.schemas import SchemaFileError
from swing.ingestion.dataset import INPUT_KINDS, IngestionError, load_manifest

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "schemas"
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
BAR_HASH = "38cef1222de86bc3b30bd6ab04fdfbc2e6c0e586bd98ce26e37e5e73f5a8c3bb"
BAR_REF = "AAPL-SYN|fixture|1d|2026-09-08T00:00:00.000000Z|split_adjusted"
# sha256sum of the 413 hand-written canonical bytes asserted below (2026-09-13, issue #12:
# the input kind became the vocabulary value `bar_file`; the #11 value b623408e… had the
# made-up kind `bar_revision`, and the 2026-09-10 value a8c0be8a… had no feed key).
DATASET_HASH = "c48712a9d0397e5026fd14f0002ee9efbe0a73d0b4156012b6cee97797e81c10"
# sha256sum of the hand-written canonical bytes RUN_DOCUMENT_BYTES below (2026-09-13).
RUN_HASH = "054e1a8c86837dca7ff6efa049757733491d6ef4e5c83ef119325d66b2c81f64"
RUN_DOCUMENT_BYTES = (
    b'{"as_of":"2026-09-08T17:45:30.123456Z","calendar_version":null,'
    b'"canonical_output_contract_version":"canonical-output-v1",'
    b'"code_revision":"0123456789abcdef0123456789abcdef01234567","code_revision_dirty":false,'
    b'"configuration_hash":"' + EMPTY_SHA256.encode() + b'",'
    b'"dataset_manifest_hash":"' + EMPTY_SHA256.encode() + b'",'
    b'"dependency_lock_hash":"' + EMPTY_SHA256.encode() + b'",'
    b'"numeric_policy_version":"decimal-v1","run_mode":1,'
    b'"setup_definition_hash":"' + EMPTY_SHA256.encode() + b'",'
    b'"setup_id":"base_reclaim_v1","setup_version":"1","time_policy_version":"utc-v1",'
    b'"tzdata_version":null}'
)
CODE_REVISION = "0123456789abcdef0123456789abcdef01234567"
MINUS_FOUR = timezone(timedelta(hours=-4))

RUN_DOCUMENT_KEYS = {
    "as_of",
    "calendar_version",
    "canonical_output_contract_version",
    "code_revision",
    "code_revision_dirty",
    "configuration_hash",
    "dataset_manifest_hash",
    "dependency_lock_hash",
    "numeric_policy_version",
    "run_mode",
    "setup_definition_hash",
    "setup_id",
    "setup_version",
    "time_policy_version",
    "tzdata_version",
}


def _dataset(
    instrument_ids: Sequence[str] = ("AAPL-SYN",),
    *,
    coverage_start: date = date(2026, 9, 8),
    coverage_end: date = date(2026, 9, 8),
    feed: str = "fixture",
) -> DatasetManifest:
    return make_dataset_manifest(
        dataset_id="demo",
        dataset_version="1",
        coverage_start=coverage_start,
        coverage_end=coverage_end,
        feed=feed,
        instrument_ids=instrument_ids,
        inputs=(
            make_dataset_manifest_input(
                input_kind="bar_file", input_ref=BAR_REF, content_hash=BAR_HASH
            ),
        ),
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
    )


def _run(
    *,
    code_revision_dirty: bool = False,
    code_revision: str = CODE_REVISION,
    run_mode: Any = RunMode.ORIGINAL,
) -> CalculationRunManifest:
    return make_calculation_run_manifest(
        run_mode=run_mode,
        as_of=datetime(2026, 9, 8, 13, 45, 30, 123456, tzinfo=MINUS_FOUR),
        dataset_manifest_hash=EMPTY_SHA256,
        setup_id="base_reclaim_v1",
        setup_version="1",
        setup_definition_hash=EMPTY_SHA256,
        code_revision=code_revision,
        code_revision_dirty=code_revision_dirty,
        dependency_lock_hash=EMPTY_SHA256,
        configuration_hash=EMPTY_SHA256,
        numeric_policy_version="decimal-v1",
        time_policy_version="utc-v1",
        calendar_version=None,
        tzdata_version=None,
        canonical_output_contract_version=CANONICAL_OUTPUT_CONTRACT_VERSION,
    )


def test_canonical_json_bytes_form() -> None:
    document: dict[str, CanonicalValue] = {
        "b": 1,
        "a": "x",
        "n": None,
        "l": [1, "2", True],
        "u": "é",
    }
    assert canonical_json_bytes(document) == (
        b'{"a":"x","b":1,"l":[1,"2",true],"n":null,"u":"\\u00e9"}'
    )


def test_sha256_hex_of_empty_input() -> None:
    assert sha256_hex(b"") == EMPTY_SHA256


def test_canonical_output_contract_version_is_pinned() -> None:
    assert CANONICAL_OUTPUT_CONTRACT_VERSION == "canonical-output-v1"


def test_dataset_manifest_hash_matches_hand_hashed_bytes() -> None:
    manifest = _dataset()
    assert manifest.manifest_hash == DATASET_HASH
    assert canonical_json_bytes(dataset_manifest_document(manifest)) == (
        b'{"coverage_end":"2026-09-08","coverage_start":"2026-09-08","dataset_id":"demo",'
        b'"dataset_version":"1","feed":"fixture","inputs":[{"content_hash":"'
        + BAR_HASH.encode()
        + b'",'
        b'"input_kind":"bar_file","input_ref":"' + BAR_REF.encode() + b'"}],'
        b'"instrument_ids":["AAPL-SYN"],"numeric_policy_version":"decimal-v1",'
        b'"time_policy_version":"utc-v1"}'
    )


def test_the_input_kind_vocabulary_is_the_schema_enum_and_the_ingestion_table() -> None:
    """Issue #12: one vocabulary; a loaded record cannot bypass it. Since #14 the vocabulary
    is `types.InputKind`, pinned here against the schema enum and the ingestion table; #40
    adds the dated index-membership file (design 07 "Universe")."""
    kinds = frozenset(
        {
            "instrument_file",
            "identifier_history_file",
            "sector_membership_file",
            "index_membership_file",
            "bar_file",
            "note",
            "claim",
        }
    )
    assert frozenset(InputKind) == kinds
    assert set(INPUT_KINDS) == kinds
    schema = json.loads(
        (ROOT / "schemas" / "dataset-manifest.schema.json").read_text(encoding="utf-8")
    )
    assert set(schema["$defs"]["input_kind"]["enum"]) == kinds
    for kind in sorted(kinds):
        item = make_dataset_manifest_input(
            input_kind=kind, input_ref=BAR_REF, content_hash=BAR_HASH
        )
        assert item.input_kind == kind
    with pytest.raises(ContractError, match="input_kind"):
        make_dataset_manifest_input(
            input_kind="bar_files", input_ref=BAR_REF, content_hash=BAR_HASH
        )


def test_a_manifest_input_carries_the_input_kind_member() -> None:
    """Issue #14: text from a manifest file or a run record maps onto the `InputKind` member,
    and the member itself is accepted, so one input has one identity whichever way it enters."""
    from_text = make_dataset_manifest_input(
        input_kind="bar_file", input_ref=BAR_REF, content_hash=BAR_HASH
    )
    assert from_text.input_kind is InputKind.BAR_FILE
    from_member = make_dataset_manifest_input(
        input_kind=InputKind.BAR_FILE, input_ref=BAR_REF, content_hash=BAR_HASH
    )
    assert from_member == from_text


def test_dataset_manifest_sorts_members_and_rejects_duplicates() -> None:
    sorted_ids = _dataset(("ZZZ-SYN", "AAPL-SYN")).instrument_ids
    assert sorted_ids == ("AAPL-SYN", "ZZZ-SYN")
    assert (
        _dataset(("ZZZ-SYN", "AAPL-SYN")).manifest_hash
        == _dataset(("AAPL-SYN", "ZZZ-SYN")).manifest_hash
    )
    with pytest.raises(ContractError):
        _dataset(("AAPL-SYN", "AAPL-SYN"))
    with pytest.raises(ContractError):
        make_dataset_manifest(
            dataset_id="demo",
            dataset_version="1",
            coverage_start=date(2026, 9, 9),
            coverage_end=date(2026, 9, 8),
            feed="fixture",
            instrument_ids=("AAPL-SYN",),
            inputs=(),
            numeric_policy_version="decimal-v1",
            time_policy_version="utc-v1",
        )


def test_calculation_run_manifest_hash_matches_hand_hashed_bytes() -> None:
    manifest = _run()
    assert manifest.manifest_hash == RUN_HASH
    assert canonical_json_bytes(calculation_run_manifest_document(manifest)) == RUN_DOCUMENT_BYTES
    assert manifest.as_of == datetime(2026, 9, 8, 17, 45, 30, 123456, tzinfo=UTC)
    assert manifest.calendar_version is None
    assert manifest.tzdata_version is None


def test_run_document_carries_exactly_the_hashed_fields() -> None:
    document = calculation_run_manifest_document(_run())
    assert set(document) == RUN_DOCUMENT_KEYS
    assert document["as_of"] == "2026-09-08T17:45:30.123456Z"
    assert document["run_mode"] == 1
    assert document["calendar_version"] is None


def test_dirty_marker_changes_the_hash_and_stays_visible() -> None:
    clean = _run()
    dirty = _run(code_revision_dirty=True)
    assert dirty.code_revision_dirty is True
    assert dirty.manifest_hash != clean.manifest_hash
    assert _run(code_revision="fedcba9876543210fedcba9876543210fedcba98").manifest_hash != (
        clean.manifest_hash
    )


def test_code_revision_must_be_a_full_commit_hash() -> None:
    with pytest.raises(ContractError):
        _run(code_revision="0123456")
    with pytest.raises(ContractError):
        _run(code_revision="0123456789ABCDEF0123456789ABCDEF01234567")
    with pytest.raises(ContractError):
        _run(code_revision=CODE_REVISION + "-dirty")


def test_policy_versions_must_match_the_modules() -> None:
    with pytest.raises(ContractError):
        make_calculation_run_manifest(
            run_mode=RunMode.ORIGINAL,
            as_of=datetime(2026, 9, 8, 17, 45, 30, tzinfo=UTC),
            dataset_manifest_hash=EMPTY_SHA256,
            setup_id="base_reclaim_v1",
            setup_version="1",
            setup_definition_hash=EMPTY_SHA256,
            code_revision=CODE_REVISION,
            code_revision_dirty=False,
            dependency_lock_hash=EMPTY_SHA256,
            configuration_hash=EMPTY_SHA256,
            numeric_policy_version="decimal-v2",
            time_policy_version="utc-v1",
            calendar_version=None,
            tzdata_version=None,
            canonical_output_contract_version=CANONICAL_OUTPUT_CONTRACT_VERSION,
        )
    with pytest.raises(ContractError):
        make_dataset_manifest(
            dataset_id="demo",
            dataset_version="1",
            coverage_start=date(2026, 9, 8),
            coverage_end=date(2026, 9, 8),
            feed="fixture",
            instrument_ids=("AAPL-SYN",),
            inputs=(),
            numeric_policy_version="decimal-v1",
            time_policy_version="utc-v2",
        )


def test_a_naive_as_of_is_rejected() -> None:
    from swing.calculation.timebase import TimePolicyError

    with pytest.raises(TimePolicyError):
        make_calculation_run_manifest(
            run_mode=RunMode.ORIGINAL,
            as_of=datetime(2026, 9, 8, 17, 45, 30),  # noqa: DTZ001
            dataset_manifest_hash=EMPTY_SHA256,
            setup_id="base_reclaim_v1",
            setup_version="1",
            setup_definition_hash=EMPTY_SHA256,
            code_revision=CODE_REVISION,
            code_revision_dirty=False,
            dependency_lock_hash=EMPTY_SHA256,
            configuration_hash=EMPTY_SHA256,
            numeric_policy_version="decimal-v1",
            time_policy_version="utc-v1",
            calendar_version=None,
            tzdata_version=None,
            canonical_output_contract_version=CANONICAL_OUTPUT_CONTRACT_VERSION,
        )


@pytest.mark.parametrize(
    ("coverage_start", "coverage_end"),
    [
        pytest.param(
            datetime(2026, 9, 8, tzinfo=UTC), datetime(2026, 9, 8, tzinfo=UTC), id="aware pair"
        ),
        pytest.param(datetime(2026, 9, 8), datetime(2026, 9, 8), id="naive pair"),  # noqa: DTZ001
        pytest.param(date(2026, 9, 8), datetime(2026, 9, 8, tzinfo=UTC), id="mixed pair"),
        pytest.param(datetime(2026, 9, 8, tzinfo=UTC), date(2026, 9, 8), id="mixed pair back"),
        pytest.param("2026-09-08", "2026-09-08", id="text"),
    ],
)
def test_coverage_bounds_are_calendar_dates_never_instants(
    coverage_start: Any, coverage_end: Any
) -> None:
    """A datetime is a date subclass; hashing it as an instant would give a second hash."""
    with pytest.raises(ContractError, match="coverage"):
        _dataset(coverage_start=coverage_start, coverage_end=coverage_end)


def test_instrument_ids_must_be_a_sequence_of_texts_not_one_text() -> None:
    with pytest.raises(ContractError, match="instrument_ids"):
        _dataset("XYZ")
    with pytest.raises(ContractError, match="instrument_ids"):
        _dataset(b"XYZ")  # type: ignore[arg-type]
    with pytest.raises(ContractError):
        _dataset(("AAPL-SYN", ""))


@pytest.mark.parametrize("run_mode", [True, False, 1.0, 4, 0, "1", None])
def test_run_mode_must_be_one_of_the_int_vocabulary(run_mode: Any) -> None:
    with pytest.raises(ContractError, match="run_mode"):
        _run(run_mode=run_mode)


def test_run_mode_accepts_the_enum_and_its_int() -> None:
    assert _run(run_mode=1).manifest_hash == RUN_HASH
    assert _run(run_mode=RunMode.ORIGINAL).run_mode is RunMode.ORIGINAL


def test_the_feed_is_part_of_the_dataset_identity() -> None:
    """One manifest hash names one bar set: the feed the bars are stored under is hashed."""
    assert _dataset(feed="other-feed").manifest_hash != DATASET_HASH
    assert dataset_manifest_document(_dataset())["feed"] == "fixture"
    with pytest.raises(ContractError, match="feed"):
        _dataset(feed="")


def test_a_deeply_nested_manifest_file_is_an_ingestion_error(tmp_path: Path) -> None:
    # Review of #5 (A2-2): 100 000 nested arrays overflow the JSON decoder with a
    # RecursionError, which is not a ValueError; the loader names the file. On a fixed 1 MiB
    # thread stack they overflow under every process stack limit (conftest.in_a_small_stack).
    deep = tmp_path / "deep.json"
    deep.write_text("[" * 100_000 + "]" * 100_000, encoding="ascii")
    raised = in_a_small_stack(lambda: load_manifest(deep, schema_dir=SCHEMA_DIR))
    assert isinstance(raised, IngestionError)
    assert str(raised) == f"manifest {deep} is nested too deeply to be a manifest"


def test_a_manifest_schema_that_does_not_load_is_an_ingestion_error_naming_it(
    tmp_path: Path,
) -> None:
    """Issue #33 C3, without a database. The loader's error becomes an IngestionError carrying
    its message unchanged and caused by it; the schema's name occurring twice would mean a
    second prefix."""
    schema = tmp_path / "dataset-manifest.schema.json"
    schema.write_text('{"type": 12}', encoding="utf-8")
    with pytest.raises(IngestionError, match="dataset-manifest.schema.json") as raised:
        load_manifest(ROOT / "fixtures" / "demo" / "manifest.json", schema_dir=tmp_path)
    assert isinstance(raised.value.__cause__, SchemaFileError)
    assert str(raised.value).count("dataset-manifest.schema.json") == 1
    assert str(raised.value) == (
        f"{schema}: cannot load the JSON schema: $.type: 12 is not valid under any of the given "
        "schemas"
    )
