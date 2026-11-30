"""The track record's store: the table `track_record_entry` and the private bucket `track`, which
the job alone writes and reads, and the entries of a local directory the owner downloaded; beside
each entry, its RFC 3161 time stamp token once the authority granted one (the table
`track_record_time_stamp`, `<setup>/<session>.<version>.tst` in the bucket and a directory).

Both stores are write-once by an entry's setup, session and version: equal bytes count as
present, other bytes are refused and nothing is replaced. Every entry is read
(`swing.calculation.track.read_entry`) before it is stored, a token checked to stamp its entry's
sha256, and each kept as its exact bytes.
"""

import gzip
import hashlib
import sys
import urllib.request
import zlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Final, final
from urllib.error import HTTPError

from psycopg import Connection

from swing.calculation.contracts import ContractError
from swing.calculation.timestamp import read_token, time_stamp_request, token_of_reply
from swing.calculation.track import TrackEntry, read_entry
from swing.infrastructure.database import (
    ensure_track_record_entry,
    ensure_track_record_time_stamp,
)
from swing.infrastructure.evenings import is_plain_name
from swing.infrastructure.supabase import StorageError, SupabaseStorage, https_opener

TRACK_BUCKET: Final = "track"
TIME_STAMP_AUTHORITY: Final = "https://freetsa.org/tsr"
TIME_STAMP_TIMEOUT_SECONDS: Final = 10
ENTRY_SUFFIX: Final = ".json"
TOKEN_SUFFIX: Final = ".tst"


@final
@dataclass(frozen=True, slots=True)
class DatabaseTrack:
    """The tables `track_record_entry` and `track_record_time_stamp` over one connection."""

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

    def put_time_stamp(self, data: bytes, token: bytes) -> bool:
        """Store the token beside its stored entry `data`: True when stored, False when the entry
        holds the same token, a `StoredRecordConflict` when it holds another. A token of another
        entry is refused before any write."""
        entry = _stamped(data, token)
        with self.connection.transaction():
            return ensure_track_record_time_stamp(
                self.connection,
                setup_id=entry.setup_id,
                session_date=entry.session_date,
                setup_version=entry.setup_version,
                token=token,
            )

    def time_stamps(self, setup_id: str) -> list[tuple[str, bytes]]:
        """Every token of `setup_id`'s entries, by its name in the bucket."""
        with self.connection.transaction():
            rows = self.connection.execute(
                "SELECT session_date, setup_version, token FROM track_record_time_stamp "
                "WHERE setup_id = %s ORDER BY session_date, setup_version",
                (setup_id,),
            ).fetchall()
        return [
            (_name(setup_id, day, version, TOKEN_SUFFIX), bytes(data))
            for day, version, data in rows
        ]


@final
@dataclass(frozen=True, slots=True)
class BucketTrack:
    """The bucket `track`: an entry under `<setup>/<session>.<version>.json` and its token under
    `.tst`, gzip like every object `SupabaseStorage` writes."""

    storage: SupabaseStorage

    def put(self, data: bytes) -> bool:
        """Store an entry: True when stored, False when its name holds the same bytes, a
        `StorageError` when it holds others."""
        entry = read_entry(data)
        name = _name(entry.setup_id, entry.session_date, entry.setup_version)
        return self.storage.put_new(TRACK_BUCKET, name, data)

    def put_time_stamp(self, data: bytes, token: bytes) -> bool:
        """Store the token beside its entry `data`: True when stored, False when its name holds
        the same token, a `StorageError` when it holds another. A token of another entry is
        refused before any request."""
        entry = _stamped(data, token)
        name = _name(entry.setup_id, entry.session_date, entry.setup_version, TOKEN_SUFFIX)
        return self.storage.put_new(TRACK_BUCKET, name, token)

    def entries(self, setup_id: str) -> list[tuple[str, bytes]]:
        """Every entry of `setup_id`, by its name: each object in its folder but a token."""
        return self._objects(setup_id, tokens=False)

    def time_stamps(self, setup_id: str) -> list[tuple[str, bytes]]:
        """Every token of `setup_id`'s entries, by its name."""
        return self._objects(setup_id, tokens=True)

    def _objects(self, setup_id: str, *, tokens: bool) -> list[tuple[str, bytes]]:
        if not is_plain_name(setup_id):
            raise StorageError(f"{setup_id!r} cannot name a setup's folder")
        found: list[tuple[str, bytes]] = []
        for name, _ in self.storage.names(TRACK_BUCKET, setup_id):
            if name.endswith(TOKEN_SUFFIX) != tokens:
                continue
            key = f"{setup_id}/{name}"
            data = self.storage.get(TRACK_BUCKET, key)
            if data is None:
                raise StorageError(f"{TRACK_BUCKET}/{key} is gone since it was listed")
            found.append((key, data))
        return found


def request_time_stamp(
    entry: bytes,
    *,
    address: str = TIME_STAMP_AUTHORITY,
    transport: urllib.request.BaseHandler | None = None,
) -> bytes | None:
    """The authority's token for the entry's sha256, from one POST of the request alone, or None:
    another address sends nothing, and any failure is one printed line naming its type, never
    retried, so that a later entry's token covers this one through the chain."""
    try:
        return _granted_token(entry, address, transport)
    except ContractError as failure:
        print(f"time stamp: {failure}", file=sys.stderr)
        return None


def _granted_token(
    entry: bytes, address: str, transport: urllib.request.BaseHandler | None
) -> bytes:
    if address != TIME_STAMP_AUTHORITY:
        raise ContractError("not the authority's address, nothing sent")
    digest = hashlib.sha256(entry).digest()
    request = urllib.request.Request(
        address,
        data=time_stamp_request(digest),
        headers={"Content-Type": "application/timestamp-query"},
        method="POST",
    )
    try:
        with https_opener(transport).open(request, timeout=TIME_STAMP_TIMEOUT_SECONDS) as reply:
            body = reply.read()
    except HTTPError as error:
        raise ContractError(f"HTTP {error.code}") from None
    except Exception as error:
        raise ContractError(type(error).__name__) from None
    token = token_of_reply(body)
    _check_imprint(token, digest)
    return token


def directory_entries(directory: Path) -> list[tuple[str, bytes]]:
    """Each entry file directly in `directory`, by its name: a `*.json` as it is, a `*.json.gz`,
    as the bucket's download gives it, gunzipped; a file of any other name is not read."""
    return _directory_files(directory, ENTRY_SUFFIX)


def directory_time_stamps(directory: Path) -> list[tuple[str, bytes]]:
    """Each token file directly in `directory`, a `*.tst` or a `*.tst.gz`, as
    `directory_entries` reads the entries."""
    return _directory_files(directory, TOKEN_SUFFIX)


def _directory_files(directory: Path, suffix: str) -> list[tuple[str, bytes]]:
    found: list[tuple[str, bytes]] = []
    for path in sorted(directory.iterdir()):
        if not path.is_file():
            continue
        if path.name.endswith(suffix):
            found.append((path.name, path.read_bytes()))
        elif path.name.endswith(f"{suffix}.gz"):
            packed = path.read_bytes()
            try:
                found.append((path.name, gzip.decompress(packed)))
            except gzip.BadGzipFile, EOFError, zlib.error:
                raise ContractError(f"{path.name} does not gunzip") from None
    return found


def _stamped(data: bytes, token: bytes) -> TrackEntry:
    """The entry a token stamps, refused unless the token's imprint is the entry's sha256."""
    entry = read_entry(data)
    _check_imprint(token, hashlib.sha256(data).digest())
    return entry


def _check_imprint(token: bytes, digest: bytes) -> None:
    if read_token(token).imprint != digest:
        raise ContractError("the token's imprint is not the entry's hash")


def _name(setup_id: str, day: date, version: str, suffix: str = ENTRY_SUFFIX) -> str:
    return f"{setup_id}/{day.isoformat()}.{version}{suffix}"
