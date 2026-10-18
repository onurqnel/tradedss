"""The evening-set store (#59) and its local-directory adapter; the API serves its sets (#52).

A store lists its sets newest first by name, each with a change token, reads a set's members as
bytes, and publishes a set under a new name, never over a set (the owner's round of 2026-10-18):
`bound_members` checks the set and adds its `set.json`, so a published set is bound member by
member. Every reader validates a set from its bytes alone (`check_complete_set`), so a set is
served only when it is complete exactly as the preview serves one; otherwise it is listed with the
reason, never dropped, the set's name standing for any path so no local path reaches a viewer.
The Supabase adapter is `swing.infrastructure.supabase`.

`LocalEvenings` is the layout `make evening` writes (#56): under `$SWING_ARTIFACT_DIR/owner-evening`
(else `artifacts/owner-evening`), one set per fetch named by the fetch's dataset version, the fetch
instant. Every real subdirectory whose name does not start with a dot is a set, newest first by
name (the owner's round of 2026-10-16); a dot names the staging and set-aside directories
`commit_output` and the publish keep beside a set, and a file or a symlink is no set. A set's token
is its `signature`, its lstat, the key under which the API keeps the set's listing entry (#56).
`swing demo --output` keeps writing a set straight into the root, replacing its own; a published
set holds `set.json`, one `swing demo` writes does not. The CLI's variable and default are repeated
here, since importing `swing.cli` loads the database adapter. No database is read.
"""

import os
import shutil
import tempfile
from collections.abc import Hashable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Protocol, final

from swing.reporting.artifacts import REPORT_JSON, ArtifactError, bound_members, check_complete_set
from swing.reporting.preview import read_members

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


class EveningStore(Hashable, Protocol):
    """Where the evening sets live (#59); hashable, since the API keys its listing on the store. A
    store's own failure, such as Storage not answering, is raised as the store's error."""

    def listing(self) -> list[tuple[str, Hashable | None]]:
        """Every set's name, newest first, with a token that changes whenever the set may have:
        a local set's lstat signature, a published Storage set's manifest id, which a set written
        once keeps; None when the set cannot be read to make one."""
        ...

    def read(self, name: str) -> Mapping[str, bytes] | None:
        """A set's members as bytes; None when the name holds no set that can be read."""
        ...

    def publish(self, name: str, members: Mapping[str, bytes]) -> None:
        """Store a complete set, bound by its `set.json`, under a name no set holds; an
        `ArtifactError` refuses an incomplete set and a name that holds a set."""
        ...


@final
@dataclass(frozen=True, slots=True)
class LocalEvenings:
    """The sets under one directory, `<root>/<name>/<member>`; the root is made by a publish."""

    root: Path

    def listing(self) -> list[tuple[str, Hashable | None]]:
        return [(name, signature(self.root / name)) for name in evening_ids(self.root)]

    def read(self, name: str) -> Mapping[str, bytes] | None:
        return read_members(self.root / name) if is_plain_name(name) else None

    def publish(self, name: str, members: Mapping[str, bytes]) -> None:
        files = publishable(name, members)
        target = self.root / name
        if target.exists() or target.is_symlink():
            raise already_published(name)
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            staging = Path(tempfile.mkdtemp(prefix=f".{name}.", suffix=".tmp", dir=self.root))
        except OSError as error:
            raise ArtifactError(f"cannot publish the evening {name}: {error}") from None
        try:
            for member, data in sorted(files.items()):
                with open(staging / member, "xb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
            # ponytail: checked then renamed, one publisher at a time; a rename replaces an empty
            # directory made in between (os has no RENAME_NOREPLACE), never a set (ENOTEMPTY)
            os.rename(staging, target)
        except OSError as error:
            shutil.rmtree(staging, ignore_errors=True)
            raise ArtifactError(f"cannot publish the evening {name}: {error}") from None


def publishable(name: str, members: Mapping[str, bytes]) -> dict[str, bytes]:
    """The members every adapter's publish stores under `name`, bound by their `set.json`; an
    `ArtifactError` for a name no listing could show or an incomplete set."""
    if not is_plain_name(name):
        raise ArtifactError(f"{name!r} cannot name an evening")
    return bound_members(members, name)


def already_published(name: str) -> ArtifactError:
    return ArtifactError(f"the evening {name} exists; a published set is never replaced")


def evenings_root() -> Path:
    return Path(os.environ.get(ARTIFACT_DIR_VARIABLE) or DEFAULT_ARTIFACT_DIR) / EVENINGS


def evening_store() -> LocalEvenings:
    """The store the API serves: the evening root the demo writes."""
    return LocalEvenings(evenings_root())


def list_evenings(store: EveningStore) -> list[Evening]:
    """Every evening of the store, newest first."""
    return [read_set(store, name) for name, _ in store.listing()]


def read_evening(store: EveningStore, evening_id: str) -> Evening | None:
    """The evening the listing names `evening_id`, else None: never a parent, a path below a set
    or a hidden directory."""
    listed = {name for name, _ in store.listing()}
    return read_set(store, evening_id) if evening_id in listed else None


def read_set(store: EveningStore, name: str) -> Evening:
    """The evening of a set the listing names, served or refused with the reason; a name from a
    request goes through `read_evening`."""
    files = store.read(name)
    if files is None:
        return RefusedEvening(name, INCOMPLETE)
    try:
        check_complete_set(files, name)
    except ArtifactError as error:
        return RefusedEvening(name, str(error))
    return ServedEvening(name, files[REPORT_JSON])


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


def is_plain_name(name: str) -> bool:
    """One path segment, not hidden: a name a listing can show, and a dataset version a key can
    hold."""
    return bool(name) and not name.startswith(".") and "/" not in name and "\0" not in name
