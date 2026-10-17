"""Read-only adapter over the evening artifact sets the API serves (issue #52).

The evening routine writes one demo set per dataset version under
`$SWING_ARTIFACT_DIR/owner-evening` (else `artifacts/owner-evening`), the set named by the version,
the fetch instant. Every real subdirectory of that root whose name does not start with a dot is an
evening, newest first by name (the owner's round of 2026-10-16); a dot names the staging and
set-aside directories `commit_output` keeps beside a set, and a file or a symlink is no set. The
CLI's variable and default are repeated here, since importing `swing.cli` loads the database
adapter. An evening is served only when its set is complete exactly as the preview serves one
(`read_complete_set`: every member a regular file read once, `read_side` accepting the record and
its result); otherwise it is listed with the reason, never dropped, the root's path cut to the
set's name so no local path reaches a viewer. Nothing is written, computed or cached, and no
database is read.
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final, final

from swing.reporting.artifacts import REPORT_JSON
from swing.reporting.preview import read_complete_set, refusal

EVENINGS: Final = "owner-evening"
# the demo's own artifact root variable and default (`swing.cli`)
ARTIFACT_DIR_VARIABLE: Final = "SWING_ARTIFACT_DIR"
DEFAULT_ARTIFACT_DIR: Final = Path("artifacts")
INCOMPLETE: Final = "the set is incomplete: a member is missing, foreign or not a regular file"


@final
@dataclass(frozen=True, slots=True)
class ServedEvening:
    """An evening whose set is complete: its `report.json` bytes as the set holds them."""

    evening_id: str
    report: bytes


@final
@dataclass(frozen=True, slots=True)
class RefusedEvening:
    """An evening whose set is not served, and why."""

    evening_id: str
    reason: str


type Evening = ServedEvening | RefusedEvening


def evenings_root() -> Path:
    return Path(os.environ.get(ARTIFACT_DIR_VARIABLE) or DEFAULT_ARTIFACT_DIR) / EVENINGS


def list_evenings(root: Path) -> list[Evening]:
    """Every evening under the root, newest first; none when the root is absent."""
    # ponytail: every listing re-reads and re-checks each set (2.7 ms for a 150 KB synthetic set);
    # cache on the members' mtimes once the root outgrows a few hundred evenings
    return [_evening(root / name) for name in _names(root)]


def read_evening(root: Path, evening_id: str) -> Evening | None:
    """The evening the listing names `evening_id`, else None: never a parent, a path below a set
    or a hidden directory."""
    return _evening(root / evening_id) if evening_id in _names(root) else None


def _names(root: Path) -> list[str]:
    try:
        with os.scandir(root) as entries:
            names = [
                entry.name
                for entry in entries
                if not entry.name.startswith(".") and entry.is_dir(follow_symlinks=False)
            ]
    except FileNotFoundError:
        return []
    return sorted(names, reverse=True)


def _evening(directory: Path) -> Evening:
    files = read_complete_set(directory)
    if files is not None:
        return ServedEvening(directory.name, files[REPORT_JSON])
    reason = refusal(directory) or INCOMPLETE
    return RefusedEvening(directory.name, reason.replace(str(directory), directory.name))
