"""Read-only adapter over the evening artifact sets the API serves (issue #52).

`make evening` writes one demo set per fetch under `$SWING_ARTIFACT_DIR/owner-evening` (else
`artifacts/owner-evening`), the set named by the fetch's dataset version, the fetch instant (#56).
Every real subdirectory of that root whose name does not start with a dot is an
evening, newest first by name (the owner's round of 2026-10-16); a dot names the staging and
set-aside directories `commit_output` keeps beside a set, and a file or a symlink is no set. The
CLI's variable and default are repeated here, since importing `swing.cli` loads the database
adapter. An evening is served only when its set is complete exactly as the preview serves one
(`read_complete_set`: every member a regular file read once, `read_side` accepting the record and
its result); otherwise it is listed with the reason, never dropped, the root's path cut to the
set's name so no local path reaches a viewer. Nothing is written, computed or cached, and no
database is read; a set's `signature`, its lstat, is the key under which the API keeps the set's
listing entry (#56).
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
type Signature = tuple[tuple[str, int, int, int, int, int], ...]


def evenings_root() -> Path:
    return Path(os.environ.get(ARTIFACT_DIR_VARIABLE) or DEFAULT_ARTIFACT_DIR) / EVENINGS


def list_evenings(root: Path) -> list[Evening]:
    """Every evening under the root, newest first; none when the root is absent."""
    return [read_set(root / name) for name in evening_ids(root)]


def read_evening(root: Path, evening_id: str) -> Evening | None:
    """The evening the listing names `evening_id`, else None: never a parent, a path below a set
    or a hidden directory."""
    return read_set(root / evening_id) if evening_id in evening_ids(root) else None


def evening_ids(root: Path) -> list[str]:
    """The names of the evenings under the root, newest first; none when the root is absent."""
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


def signature(directory: Path) -> Signature | None:
    """The set's directory, then each member by name, as lstat sees them: (name, mode, inode,
    size, mtime and ctime in ns). A `commit_output` swap changes every inode, a write in place the
    size or the mtime, and a set moved aside and back by a failed swap's restore keeps those but
    not the directory's ctime, which every rename changes and no user-space call sets (the review
    of 2026-10-18). None when the set cannot be read, gone or unreadable since the scan."""
    try:
        with os.scandir(directory) as entries:
            stats = sorted((entry.name, entry.stat(follow_symlinks=False)) for entry in entries)
        stats.insert(0, (directory.name, directory.lstat()))
    except OSError:
        return None
    return tuple(
        (name, s.st_mode, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns) for name, s in stats
    )


def read_set(directory: Path) -> Evening:
    """The evening of a set directory the listing found, served or refused with the reason; a
    name from a request goes through `read_evening`."""
    files = read_complete_set(directory)
    if files is not None:
        return ServedEvening(directory.name, files[REPORT_JSON])
    reason = refusal(directory) or INCOMPLETE
    return RefusedEvening(directory.name, reason.replace(str(directory), directory.name))
