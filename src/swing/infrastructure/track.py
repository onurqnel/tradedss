"""The track record's store: the table `track_record_entry` and the private bucket `track`, which
the job alone writes and reads, and the entries of a local directory the owner downloaded.

Both stores are write-once by an entry's setup, session and version: equal bytes count as
present, other bytes are refused and nothing is replaced. Every entry is read
(`swing.calculation.track.read_entry`) before it is stored, and kept as its exact bytes.
"""

import gzip
import zlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Final, final

from psycopg import Connection

from swing.calculation.contracts import ContractError
from swing.calculation.track import read_entry
from swing.infrastructure.database import ensure_track_record_entry
from swing.infrastructure.evenings import is_plain_name
from swing.infrastructure.supabase import StorageError, SupabaseStorage

TRACK_BUCKET: Final = "track"


@final
@dataclass(frozen=True, slots=True)
class DatabaseTrack:
    """The table `track_record_entry` over one connection."""

    connection: Connection[tuple[Any, ...]]

    def put(self, data: bytes) -> bool:
        """Store an entry: True when stored, False when its setup, session and version hold the
        same bytes, a `StoredRecordConflict` when they hold others. A write racing an equal one
        waits for it and finds it there."""
        entry = read_entry(data)
        with self.connection.transaction():
            return ensure_track_record_entry(
                self.connection,
                setup_id=entry.setup_id,
                session_date=entry.session_date,
                setup_version=entry.setup_version,
                entry=data,
            )

    def entries(self, setup_id: str) -> list[tuple[str, bytes]]:
        """Every entry of `setup_id`, by its name in the bucket."""
        with self.connection.transaction():
            rows = self.connection.execute(
                "SELECT session_date, setup_version, entry FROM track_record_entry "
                "WHERE setup_id = %s ORDER BY session_date, setup_version",
                (setup_id,),
            ).fetchall()
        return [(_name(setup_id, day, version), bytes(data)) for day, version, data in rows]


@final
@dataclass(frozen=True, slots=True)
class BucketTrack:
    """The bucket `track`: an entry under `<setup>/<session>.<version>.json`, gzip like every
    object `SupabaseStorage` writes."""

    storage: SupabaseStorage

    def put(self, data: bytes) -> bool:
        """Store an entry: True when stored, False when its name holds the same bytes, a
        `StorageError` when it holds others."""
        entry = read_entry(data)
        name = _name(entry.setup_id, entry.session_date, entry.setup_version)
        return self.storage.put_new(TRACK_BUCKET, name, data)

    def entries(self, setup_id: str) -> list[tuple[str, bytes]]:
        """Every entry of `setup_id`, by its name."""
        if not is_plain_name(setup_id):
            raise StorageError(f"{setup_id!r} cannot name a setup's folder")
        found: list[tuple[str, bytes]] = []
        for name, _ in self.storage.names(TRACK_BUCKET, setup_id):
            key = f"{setup_id}/{name}"
            data = self.storage.get(TRACK_BUCKET, key)
            if data is None:
                raise StorageError(f"{TRACK_BUCKET}/{key} is gone since it was listed")
            found.append((key, data))
        return found


def directory_entries(directory: Path) -> list[tuple[str, bytes]]:
    """Each entry file directly in `directory`, by its name: a `*.json` as it is, a `*.json.gz`,
    as the bucket's download gives it, gunzipped; a file of any other name is not read."""
    found: list[tuple[str, bytes]] = []
    for path in sorted(directory.iterdir()):
        if not path.is_file():
            continue
        if path.name.endswith(".json"):
            found.append((path.name, path.read_bytes()))
        elif path.name.endswith(".json.gz"):
            packed = path.read_bytes()
            try:
                found.append((path.name, gzip.decompress(packed)))
            except gzip.BadGzipFile, EOFError, zlib.error:
                raise ContractError(f"{path.name} does not gunzip") from None
    return found


def _name(setup_id: str, day: date, version: str) -> str:
    return f"{setup_id}/{day.isoformat()}.{version}.json"
