"""Loopback preview of one generated artifact set (issue #5): `make report-preview`.

The only module of `swing.reporting` that listens on a socket. It binds 127.0.0.1 only and
serves the files of one complete artifact set of one kind (a demo set, or a replay set with or
without `result.json`): every member is read once, at start, through one descriptor of the
directory, and only after `lstat` shows a regular file, then opened with `O_NOFOLLOW`, so a
symlinked member is never followed and a FIFO never blocks the command. A set is complete only
when `read_side`, the reader of `swing verify`, accepts it too and the served `result.json` is
the one its record names. Any other path is 404 and there is no directory listing, so `.env`,
the repository root or a parent directory is never served. A directory that is not a complete
set gets the static placeholder instead, and the command says that the placeholder proves
nothing about the demo and names why `read_side` refuses the directory, if it does (a set
written before #13 holds a `run-record-v2` run.json, one written before #7 a `run-record-v1`).
A port it cannot listen on is one line on stderr and exit 1.
"""

import argparse
import hashlib
import os
import stat
import sys
from collections.abc import Mapping, Sequence
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Final
from urllib.parse import urlsplit

from swing.reporting.artifacts import (
    DEMO_FILES,
    REPLAY_FILES,
    REPLAY_RECORD,
    REPORT_HTML,
    RESULT,
    RUN_RECORD,
    ArtifactError,
    read_side,
)

LOOPBACK: Final = "127.0.0.1"
PLACEHOLDER: Final = Path(__file__).resolve().parent / "static" / "index.html"
DEFAULT_DIRECTORY: Final = Path("artifacts/demo")
_CONTENT_TYPES: Final = {".html": "text/html; charset=utf-8", ".json": "application/json"}
_HEADERS: Final = (
    ("X-Content-Type-Options", "nosniff"),
    ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'"),
    ("Cache-Control", "no-store"),
)

type Pages = Mapping[str, tuple[bytes, str]]


def read_complete_set(directory: Path) -> dict[str, bytes] | None:
    """The bytes of a complete artifact set, or None when the directory is anything else.

    Any OSError at any step means the set is not complete. After the read, `read_side` must
    accept the directory, and the served `result.json` must hash to the result the record it
    checked names (or be absent when it names none), which closes the gap between the two.
    """
    try:
        files = _read_members(directory)
        if files is None:
            return None
        side = read_side(directory)
    except ArtifactError, OSError:
        return None
    served = files.get(RESULT)
    served_hash = None if served is None else hashlib.sha256(served).hexdigest()
    if served_hash != side.result_hash:
        return None
    return files


def refusal(directory: Path) -> str | None:
    """Why `read_side` refuses the directory, for the placeholder line; None when it accepts
    it or cannot say (an unreadable directory)."""
    try:
        read_side(directory)
    except ArtifactError as error:
        return str(error)
    except OSError:
        return None
    return None


def _read_members(directory: Path) -> dict[str, bytes] | None:
    # a symlinked directory is ENOTDIR under O_NOFOLLOW, an unreadable one EACCES
    directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        with os.scandir(directory_fd) as entries:
            names = {entry.name for entry in entries}
        if RUN_RECORD in names:
            allowed = set(DEMO_FILES)
            required = allowed
        elif REPLAY_RECORD in names:
            allowed = set(REPLAY_FILES)
            required = allowed - {RESULT}
        else:
            return None
        if not required <= names or not names <= allowed:
            return None
        files: dict[str, bytes] = {}
        for name in sorted(names):
            # lstat before open: opening a FIFO that has no writer would block for ever
            mode = os.stat(name, dir_fd=directory_fd, follow_symlinks=False).st_mode
            if not stat.S_ISREG(mode):
                return None
            member_fd = os.open(
                name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd
            )
            with os.fdopen(member_fd, "rb") as handle:
                # swapped for another kind of file after the lstat
                if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                    return None
                files[name] = handle.read()
        return files
    finally:
        os.close(directory_fd)


def pages_for(directory: Path) -> tuple[Pages, bool]:
    """The pages to serve and whether they are a generated report (else the placeholder)."""
    files = read_complete_set(directory)
    if files is None:
        body = PLACEHOLDER.read_bytes()
        html = _CONTENT_TYPES[".html"]
        return {"/": (body, html), "/index.html": (body, html)}, False
    pages = {f"/{name}": (data, _CONTENT_TYPES[Path(name).suffix]) for name, data in files.items()}
    pages["/"] = pages[f"/{REPORT_HTML}"]
    return pages, True


def make_server(pages: Pages, port: int) -> ThreadingHTTPServer:
    """A loopback server that answers exactly the given paths and 404 for everything else."""

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self._answer(with_body=True)

        def do_HEAD(self) -> None:
            self._answer(with_body=False)

        def _answer(self, *, with_body: bool) -> None:
            page = pages.get(urlsplit(self.path).path)
            if page is None:
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            body, content_type = page
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            for name, value in _HEADERS:
                self.send_header(name, value)
            self.end_headers()
            if with_body:
                self.wfile.write(body)

    return ThreadingHTTPServer((LOOPBACK, port), _Handler)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m swing.reporting.preview",
        description=(
            "Serve one complete generated artifact set on 127.0.0.1, or the placeholder when "
            "the directory holds none. The placeholder proves nothing about the demo."
        ),
    )
    parser.add_argument(
        "--directory",
        type=Path,
        default=DEFAULT_DIRECTORY,
        help=f"artifact set to serve (default: {DEFAULT_DIRECTORY})",
    )
    parser.add_argument("--port", type=int, default=8000, help="loopback port (default: 8000)")
    arguments = parser.parse_args(argv)
    pages, is_report = pages_for(arguments.directory)
    try:
        server = make_server(pages, arguments.port)
    except OSError as error:  # the port is in use or not ours to bind
        print(
            f"report-preview: cannot listen on {LOOPBACK}:{arguments.port}: "
            f"{error.strerror or error}",
            file=sys.stderr,
        )
        return 1
    if is_report:
        print(
            f"serving the artifact set {arguments.directory} at "
            f"http://{LOOPBACK}:{server.server_port}/report.html",
            flush=True,
        )
    else:
        # !r escapes what a record's text could carry, as runs.printable_text does
        reason = refusal(arguments.directory)
        why = "" if reason is None else f" ({reason!r})"
        print(
            f"{arguments.directory} holds no complete artifact set{why}: serving the "
            f"placeholder at http://{LOOPBACK}:{server.server_port}/, which proves nothing "
            "about the demo",
            flush=True,
        )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
