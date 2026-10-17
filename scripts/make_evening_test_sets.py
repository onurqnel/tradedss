"""Write the synthetic evening artifact sets the API and browser tests read (issue #52).

Four demo sets, each written the way `swing demo` writes one but with no database: the run
configuration and both cutoffs from the manifest's fixture block (the README's cutoffs unless
named), the original run through `record_original_run` on a fixed run context, its report through
`build_original_report` with the raw inputs `swing demo` names (`runs._raw_inputs`), no stored
event (the database holds those), the stage-6 finality derived as `swing replay` derives it and no
source note, and the set through `commit_demo_set`. The data is `fixtures/leader_reclaim` under
`setups/leader_reclaim_v1.json`:

- `4-candidates`: LR-1 and LR-3 on the watchlist;
- `3-market-closed`: the dataset regenerated with MKT-IDX closing at 600 on `d` instead of 649,
  below its EMA50 (2 * 600 + 49 * 623.50) / 51 = 622.57843137, so the market gate is closed
  and the result is a valid empty one;
- `2-data-shortage`: the daily cutoff 2026-08-13T20:15:59Z, one second before MKT-VOL's `d` bar
  is ready, so LR-1 and LR-3 are unknown and the result is not a valid empty one;
- `1-refused`: the candidates set with the first `"LR-1"` of its `result.json` made `"LR-9"`, so
  the result no longer hashes to its record and `read_side` refuses the set.

The output directory must be absent or hold these sets only, so the script never writes beside
an owner's evening sets; a set already there is swapped in whole. The values are the fixture's,
never real data.

Usage: uv run --frozen --offline python scripts/make_evening_test_sets.py <output dir>
"""

import argparse
import dataclasses
import hashlib
import itertools
import tempfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Final
from unittest import mock

import generate_leader_reclaim_fixtures as generator
from generate_demo_fixtures import Bar, InstrumentSpec

from swing.calculation.contracts import canonical_json_bytes
from swing.calculation.result import canonical_result_document
from swing.infrastructure.archive import RawArchive
from swing.infrastructure.calendars import load_calendar_file
from swing.infrastructure.finality import stage6_finality
from swing.infrastructure.setups import load_setup_file
from swing.ingestion.dataset import load_manifest
from swing.replay.original import AttachedRun, RecordedInputs, RunContext, record_original_run
from swing.replay.record import ReclaimConfiguration, RunConfiguration
from swing.reporting.artifacts import RESULT, ArtifactKind, commit_demo_set, prepare_output
from swing.reporting.model import Provenance, build_original_report
from swing.runs import _raw_inputs  # the demo's own provenance helper; it opens no connection

ROOT: Final = Path(__file__).resolve().parents[1]
FIXTURE_DIR: Final = ROOT / "fixtures" / "leader_reclaim"
SETUP_FILE: Final = ROOT / "setups" / "leader_reclaim_v1.json"
CALENDAR_FILE: Final = ROOT / "calendars" / "nyse-v1.json"
SCHEMA_DIR: Final = ROOT / "schemas"
CANDIDATES: Final = "4-candidates"
MARKET_CLOSED: Final = "3-market-closed"
DATA_SHORTAGE: Final = "2-data-shortage"
REFUSED: Final = "1-refused"
SETS: Final = (CANDIDATES, MARKET_CLOSED, DATA_SHORTAGE, REFUSED)
# one second before MKT-VOL's `d` bar is ready at 20:16:00Z
SHORTAGE_AS_OF: Final = datetime(2026, 8, 13, 20, 15, 59, tzinfo=UTC)
# the fixed run context's code identity, as `tests/reference/conftest.py`'s
CODE_REVISION: Final = "0123456789abcdef0123456789abcdef01234567"
EMPTY_SHA256: Final = hashlib.sha256(b"").hexdigest()
STARTED_AT: Final = datetime(2026, 8, 14, 20, 10, tzinfo=UTC)


def _context(run_id: str) -> RunContext:
    """A clock reading `STARTED_AT`, then one second later at each further reading, and `run_id`."""
    readings = itertools.count()
    return RunContext(
        clock=lambda: STARTED_AT + timedelta(seconds=next(readings)),
        mint_run_id=lambda: run_id,
        code_revision=CODE_REVISION,
        code_revision_dirty=False,
        dependency_lock_hash=EMPTY_SHA256,
    )


def _original_run(
    dataset: Path, run_id: str, daily_as_of: datetime | None = None
) -> tuple[AttachedRun, RecordedInputs]:
    """The dataset's original run, configured and recorded as `swing demo` does it, from a scratch
    archive; `daily_as_of` overrides the fixture block's daily cutoff."""
    loaded = load_manifest(dataset / "manifest.json", schema_dir=SCHEMA_DIR)
    defaults = loaded.run_defaults
    setup = load_setup_file(SETUP_FILE, schema_dir=SCHEMA_DIR)
    calendar = load_calendar_file(CALENDAR_FILE, schema_dir=SCHEMA_DIR)
    calendar_bytes = CALENDAR_FILE.read_bytes()
    with tempfile.TemporaryDirectory() as scratch:
        archive = RawArchive(Path(scratch))
        for item in loaded.manifest.inputs:
            archive.store((dataset / item.input_ref).read_bytes())
        archive.store(calendar_bytes)
        archive.store((dataset / defaults.corporate_actions.input_ref).read_bytes())
        return record_original_run(
            configuration=RunConfiguration(
                snapshot_as_of=defaults.snapshot_as_of if daily_as_of is None else daily_as_of,
                feed=loaded.manifest.feed,
                benchmark_instrument_id=defaults.benchmark_instrument_id,
                sector_proxies=dict(defaults.sector_proxies),
                calendar_hash=hashlib.sha256(calendar_bytes).hexdigest(),
                corporate_actions_hash=defaults.corporate_actions.content_hash,
                reclaim=ReclaimConfiguration(),
                index_instrument_id=defaults.index_instrument_id,
                volatility_instrument_id=defaults.volatility_instrument_id,
            ),
            dataset_manifest=loaded.manifest,
            as_of=defaults.reclaim_as_of,
            setup=setup,
            calendar_version=calendar.calendar_version,
            context=_context(run_id),
            read_object=archive.read,
        )


def _write_set(run: tuple[AttachedRun, RecordedInputs], target: Path) -> None:
    attached, inputs = run
    reclaim = attached.result.reclaim
    report = build_original_report(
        record=attached.record,
        result=attached.result,
        setup=attached.setup,
        provenance=Provenance(
            raw_inputs=_raw_inputs(attached.record, inputs),
            finality={
                e.instrument_id: stage6_finality(e.state, e.status, e.reason_code)
                for e in (() if reclaim is None else reclaim.evaluations)
            },
            finality_stored=False,
            events={},
        ),
        note=None,
    )
    commit_demo_set(
        prepare_output(target, ArtifactKind.DEMO),
        record=attached.record,
        result=canonical_json_bytes(canonical_result_document(attached.result)),
        report=report,
        setup=SETUP_FILE.read_bytes(),
    )


def _market_closed(fixture: tuple[InstrumentSpec, ...]) -> tuple[InstrumentSpec, ...]:
    """The fixture's instruments, MKT-IDX closing at 600 on `d` (the README's bar not given in
    full: O = C, H = C + 1, L = C - 1 on 1,000,000 shares)."""
    closed = Bar(Decimal(600), Decimal(601), Decimal(599), Decimal(600), generator.DAILY_VOLUME)
    return tuple(
        dataclasses.replace(
            spec,
            bases={
                basis: bars | {generator.CUTOFF_INDEX: closed} for basis, bars in spec.bases.items()
            },
        )
        if spec.instrument_id == "MKT-IDX"
        else spec
        for spec in fixture
    )


def write_sets(output: Path) -> None:
    """Write the four sets under `output`, refusing a directory that holds anything else."""
    if output.exists():
        foreign = sorted(
            path.name
            for path in output.iterdir()
            if path.name not in SETS and not path.name.startswith(".")
        )
        if foreign:
            raise SystemExit(
                f"{output} holds {', '.join(foreign)}, which this script did not write; name an "
                "absent directory or one holding only its sets"
            )
    candidates = _original_run(FIXTURE_DIR, "run-test-candidates")
    _write_set(candidates, output / CANDIDATES)
    _write_set(candidates, output / REFUSED)
    result = output / REFUSED / RESULT
    result.write_bytes(result.read_bytes().replace(b'"LR-1"', b'"LR-9"', 1))
    _write_set(
        _original_run(FIXTURE_DIR, "run-test-data-shortage", SHORTAGE_AS_OF),
        output / DATA_SHORTAGE,
    )
    fixture = generator.build_instruments()
    with tempfile.TemporaryDirectory() as scratch:
        dataset = Path(scratch) / "leader_reclaim"
        with mock.patch.object(generator, "build_instruments", lambda: _market_closed(fixture)):
            generator.generate(dataset)
        _write_set(_original_run(dataset, "run-test-market-closed"), output / MARKET_CLOSED)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", type=Path, help="the directory the sets are written under")
    output: Path = parser.parse_args().output
    write_sets(output)
    print(f"wrote {', '.join(SETS)} under {output}")


if __name__ == "__main__":
    main()
