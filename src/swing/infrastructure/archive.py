"""Content-addressed local raw archive (`SWING_RAW_DIR`): bytes stored once under their sha256.

The hash is over the unmodified bytes; an object is written atomically (temporary file plus
rename in the same directory) and never rewritten. No network, no subprocess, no clock. An
archive names every hash it stored (#59), so a run's objects are published without walking the
root.
"""

import hashlib
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final, final

_SHA256_HEX: Final = re.compile(r"^[0-9a-f]{64}$")


class RawArchiveError(Exception):
    """A hash is malformed, an object is missing, or stored bytes do not match their name."""


@final
@dataclass(frozen=True, slots=True)
class StoredObject:
    content_hash: str
    path: Path
    created: bool


@final
class RawArchive:
    """`<root>/<first two hex digits>/<sha256>`; the root is created by the first store."""

    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._stored: set[str] = set()

    @property
    def root(self) -> Path:
        return self._root

    @property
    def stored(self) -> frozenset[str]:
        """Every hash this archive stored, an object already in the root included."""
        return frozenset(self._stored)

    def path_for(self, content_hash: str) -> Path:
        if not isinstance(content_hash, str) or _SHA256_HEX.fullmatch(content_hash) is None:
            raise RawArchiveError(f"{content_hash!r} is not a lowercase sha256 hex digest")
        return self._root / content_hash[:2] / content_hash

    def store(self, data: bytes) -> StoredObject:
        """Store bytes under their sha256; identical bytes already present are left untouched."""
        content_hash = hashlib.sha256(data).hexdigest()
        path = self.path_for(content_hash)
        if path.exists():
            self._verify(path, content_hash)
            self._stored.add(content_hash)
            return StoredObject(content_hash=content_hash, path=path, created=False)
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
        self._stored.add(content_hash)
        return StoredObject(content_hash=content_hash, path=path, created=True)

    def read(self, content_hash: str) -> bytes:
        path = self.path_for(content_hash)
        if not path.is_file():
            raise RawArchiveError(f"raw object {content_hash} is not in the archive")
        return self._verify(path, content_hash)

    @staticmethod
    def _verify(path: Path, content_hash: str) -> bytes:
        data = path.read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != content_hash:
            raise RawArchiveError(
                f"raw object {content_hash} at {path} hashes to {actual}; the archive is damaged"
            )
        return data
