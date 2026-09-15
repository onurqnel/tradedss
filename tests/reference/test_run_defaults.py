"""Independent references for the fixture run defaults `swing demo` reads (issue #5).

The expected values are the literals of the `fixture` block of `fixtures/demo/manifest.json` as
`fixtures/demo/README.md` documents them: the two cutoffs five minutes after the 2026-08-27 and
2026-08-28 closes (20:00Z, EDT), the sectors and the benchmark, and the corporate-action file
hash recorded with `sha256sum` (worklog 2026-09-13). Since issue #7 the run's sessions come
from the versioned calendar, so the fixture's `sessions.csv` is no run default. Every refusal is
a hand edit of a copy of the manifest document, refused by `load_manifest` before anything is
written.
"""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from swing.ingestion.dataset import IngestionError, load_manifest

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "fixtures" / "demo" / "manifest.json"
SCHEMA_DIR = ROOT / "schemas"
# sha256sum fixtures/demo/corporate_actions.csv (worklog 2026-09-13)
CORPORATE_ACTIONS_HASH = "6a56ff806534818083cbb19a19fb125a3eefa5ee9f742f7deaf5aafa82410ff8"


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
