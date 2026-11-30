"""The RFC 3161 time stamp of a track record entry: the request, the token, their store and
`swing track verify`.

Every request, reply and token here is a file openssl wrote once, offline, with a throwaway test
authority (`fixtures/time_stamp/README.md`: each command, OpenSSL 4.1.0); the times and imprints
are what `openssl ts -reply -text` printed for them. The entries and their sha256 are
`test_track_record.py`'s hand bytes. The DER lengths are counted by hand from RFC 3161's
`TimeStampReq`; the replies no openssl run gives (`waiting`, granted without a token) are DER
written by hand.
"""

import gzip
import hashlib
import ssl
import urllib.request
from dataclasses import dataclass, field
from http.client import HTTPResponse
from pathlib import Path
from urllib.error import URLError

import pytest
from conftest import ROOT
from test_evening_store import JOB_TOKEN, PROJECT_URL, PUBLISHABLE_KEY, _FakeStorage
from test_track_record import (
    CALENDAR,
    CASE_1_LINE,
    E1,
    E1_SHA256,
    E2,
    E2_SHA256,
    E3,
    R1_SHA256,
    SCHEMAS,
    SETUP,
    _migrated,
    _settings_env,
    _verify,
)

from swing.calculation.contracts import ContractError
from swing.calculation.timebase import canonical_instant_text
from swing.calculation.timestamp import read_token, time_stamp_request, token_of_reply
from swing.cli import main
from swing.infrastructure.database import StoredRecordConflict
from swing.infrastructure.settings import DatabaseSettings
from swing.infrastructure.supabase import StorageError, SupabaseStorage
from swing.infrastructure.track import BucketTrack, DatabaseTrack, request_time_stamp

FIXTURES = ROOT / "fixtures" / "time_stamp"
ZERO = bytes(32)
E1_DIGEST = bytes.fromhex(E1_SHA256)
E1_TIME = "2026-11-30T12:44:59.155000Z"
# TimeStampResp ::= SEQUENCE { PKIStatusInfo ::= SEQUENCE { INTEGER status } }
WAITING = bytes.fromhex("30053003020103")
GRANTED_WITHOUT_TOKEN = bytes.fromhex("30053003020100")


def _fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def test_the_fixture_entry_is_e1() -> None:
    assert _fixture("e1.json") == E1


@pytest.mark.parametrize(("digest", "recorded"), [(ZERO, "zero.tsq"), (E1_DIGEST, "e1.tsq")])
def test_case_1_the_request_is_the_bytes_openssl_wrote(digest: bytes, recorded: str) -> None:
    request = time_stamp_request(digest)
    assert request == _fixture(recorded)
    # SEQUENCE of 57: INTEGER 1 (3 bytes), the imprint's SEQUENCE (2 + 49: the sha256
    # AlgorithmIdentifier 2 + 13, the OCTET STRING 2 + 32), certReq TRUE (3)
    assert len(request) == 59
    assert request[:5] == bytes.fromhex("3039020101")
    assert request[5:7] == bytes.fromhex("3031")
    assert request[7:22] == bytes.fromhex("300d06096086480165030402010500")
    assert request[22:24] == bytes.fromhex("0420")
    assert request[24:56] == digest
    assert request[56:] == bytes.fromhex("0101ff")


def test_a_digest_that_is_no_sha256_is_refused() -> None:
    with pytest.raises(ContractError, match="32 bytes"):
        time_stamp_request(bytes(31))


def test_a_granted_reply_s_token_is_the_bytes_openssl_cut_from_it() -> None:
    assert token_of_reply(_fixture("e1.tsr")) == _fixture("e1.tst")


def test_case_2_the_token_reads_its_time_and_its_sha256_imprint() -> None:
    stamp = read_token(_fixture("e1.tst"))
    assert stamp.imprint == E1_DIGEST
    assert canonical_instant_text(stamp.time) == E1_TIME


@pytest.mark.parametrize(
    ("reply", "reason"),
    [
        (_fixture("sha1.tsr"), "the authority refused it: rejection"),
        (WAITING, "the authority refused it: waiting"),
        (GRANTED_WITHOUT_TOKEN, "granted without a token"),
        (b"<html>busy</html>", "the answer is no time stamp reply"),
        (_fixture("e1.tsr") + b"\x00", "the answer is no time stamp reply"),
        (_fixture("e1.tsr")[:-1], "the answer is no time stamp reply"),
    ],
)
def test_a_reply_without_a_granted_token_is_refused_by_its_reason(
    reply: bytes, reason: str
) -> None:
    with pytest.raises(ContractError) as refused:
        token_of_reply(reply)
    assert str(refused.value) == reason


def test_a_token_whose_imprint_is_another_algorithm_s_is_refused() -> None:
    token = token_of_reply(_fixture("sha512.tsr"))
    with pytest.raises(ContractError) as refused:
        read_token(token)
    assert str(refused.value) == "the token's imprint is not sha256"


@pytest.mark.parametrize("token", [b"", b"\x30\x00", _fixture("e1.tst")[:-1], _fixture("e1.tsr")])
def test_bytes_that_are_no_token_are_refused(token: bytes) -> None:
    with pytest.raises(ContractError) as refused:
        read_token(token)
    assert str(refused.value) == "the bytes are no time stamp token"


# --- the request: one POST to the authority, never another address -------------------------------

AUTHORITY = "https://freetsa.org/tsr"
NOT_SENT = "time stamp: not the authority's address, nothing sent\n"


@dataclass
class _Authority(urllib.request.BaseHandler):
    """An RFC 3161 authority over HTTPS: it answers each request with the reply a test names, or
    raises an error at the call or at the body's read; every request is recorded."""

    reply: bytes = b""
    status: int = 200
    headers: tuple[tuple[str, str], ...] = ()
    error: Exception | None = None
    read_error: Exception | None = None
    requests: list[tuple[str, str, object, str | None]] = field(default_factory=list)
    timeouts: list[float | None] = field(default_factory=list)

    def https_open(self, request: urllib.request.Request) -> HTTPResponse:
        kind = request.get_header("Content-type")
        self.requests.append((request.get_method(), request.full_url, request.data, kind))
        self.timeouts.append(request.timeout)
        if self.error is not None:
            raise self.error
        answer = _FakeStorage._reply(
            self.status, self.reply, "application/timestamp-reply", headers=self.headers
        )
        if self.read_error is not None:
            answer.read = self._stalled  # type: ignore[method-assign,assignment]
        return answer

    def _stalled(self, amount: int | None = None) -> bytes:
        assert self.read_error is not None
        raise self.read_error


def test_a_granted_reply_gives_its_token_after_one_post_of_the_request_with_ten_seconds(
    capsys: pytest.CaptureFixture[str],
) -> None:
    authority = _Authority(_fixture("e1.tsr"))
    assert request_time_stamp(E1, transport=authority) == _fixture("e1.tst")
    assert authority.requests == [
        ("POST", AUTHORITY, _fixture("e1.tsq"), "application/timestamp-query")
    ]
    assert authority.timeouts == [10]
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    ("authority", "printed"),
    [
        # case 5: unreachable, HTTP 500, refusing
        (_Authority(error=URLError(ConnectionRefusedError())), "URLError"),
        (_Authority(b"", status=500), "HTTP 500"),
        (_Authority(_fixture("sha1.tsr")), "the authority refused it: rejection"),
        # a timeout: bare at the answer and at the body
        (_Authority(error=TimeoutError("timed out")), "TimeoutError"),
        (_Authority(_fixture("e1.tsr"), read_error=TimeoutError("timed out")), "TimeoutError"),
        (_Authority(WAITING), "the authority refused it: waiting"),
        (_Authority(GRANTED_WITHOUT_TOKEN), "granted without a token"),
        (_Authority(b"<html>busy</html>"), "the answer is no time stamp reply"),
        (_Authority(_fixture("sha512.tsr")), "the token's imprint is not sha256"),
        # a redirect is never followed: no request reaches the other address
        (
            _Authority(status=302, headers=(("Location", "https://example.invalid/tsr"),)),
            "HTTP 302",
        ),
    ],
)
def test_case_5_a_failure_is_one_printed_line_and_no_token_after_one_request(
    authority: _Authority, printed: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert request_time_stamp(E1, transport=authority) is None
    assert [url for _, url, _, _ in authority.requests] == [AUTHORITY]
    assert capsys.readouterr() == ("", f"time stamp: {printed}\n")


def test_a_token_of_another_entry_is_no_token_of_this_one(
    capsys: pytest.CaptureFixture[str],
) -> None:
    authority = _Authority(_fixture("e1.tsr"))
    assert request_time_stamp(E2, transport=authority) is None
    assert len(authority.requests) == 1
    assert capsys.readouterr() == ("", "time stamp: the token's imprint is not the entry's hash\n")


@pytest.mark.parametrize(
    "address",
    [
        "http://freetsa.org/tsr",
        "https://freetsa.org/tsr/",
        "https://example.invalid/tsr",
        "https://freetsa.org.example.invalid/tsr",
        "https://freetsa.org:443/tsr",
        "https://user@freetsa.org/tsr",
        "https://freetsa.org/tsr?x=1",
        " https://freetsa.org/tsr",
        "https://freetsa.org/tsr\n",
        "HTTPS://FREETSA.ORG/tsr",
    ],
)
def test_case_6_another_address_sends_nothing_and_prints_one_line(
    address: str, capsys: pytest.CaptureFixture[str]
) -> None:
    authority = _Authority(_fixture("e1.tsr"))
    assert request_time_stamp(E1, address=address, transport=authority) is None
    assert authority.requests == []
    assert capsys.readouterr() == ("", NOT_SENT)


# --- the store: a token beside its entry, written once ------------------------------------------

TOKEN = _fixture("e1.tst")
TOKEN_AGAIN = _fixture("e1-again.tst")
E1_ENTRY_NAME = "momentum_breakout/2026-01-09.v1.json"
E1_TOKEN_NAME = "momentum_breakout/2026-01-09.v1.tst"


def _bucket(fake: _FakeStorage) -> BucketTrack:
    return BucketTrack(SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake))


@pytest.mark.postgres
def test_case_2_on_the_table_a_token_is_kept_once_beside_its_entry_and_a_second_refused(
    isolated_database: DatabaseSettings,
) -> None:
    with _migrated(isolated_database) as connection:
        track = DatabaseTrack(connection)
        assert track.put(E1) is True
        assert track.put_time_stamp(E1, TOKEN) is True
        assert track.put_time_stamp(E1, TOKEN) is False
        with pytest.raises(StoredRecordConflict, match="exists with different token"):
            track.put_time_stamp(E1, TOKEN_AGAIN)
        with pytest.raises(ContractError, match="not the entry's hash"):
            track.put_time_stamp(E2, TOKEN)
        assert track.time_stamps(SETUP) == [(E1_TOKEN_NAME, TOKEN)]
        assert track.entries(SETUP) == [(E1_ENTRY_NAME, E1)]


def test_case_2_on_the_bucket_a_token_is_kept_once_beside_its_entry_and_a_second_refused() -> None:
    fake = _FakeStorage()
    track = _bucket(fake)
    assert track.put(E1) is True
    assert track.put_time_stamp(E1, TOKEN) is True
    assert track.put_time_stamp(E1, TOKEN) is False
    with pytest.raises(StorageError, match="never replaced"):
        track.put_time_stamp(E1, TOKEN_AGAIN)
    assert sorted(fake.objects) == [
        ("track", "momentum_breakout/2026-01-09.v1.json.gz"),
        ("track", "momentum_breakout/2026-01-09.v1.tst.gz"),
    ]
    assert track.entries(SETUP) == [(E1_ENTRY_NAME, E1)]
    assert track.time_stamps(SETUP) == [(E1_TOKEN_NAME, TOKEN)]


def test_a_token_of_another_entry_is_refused_before_any_request() -> None:
    fake = _FakeStorage()
    with pytest.raises(ContractError, match="not the entry's hash"):
        _bucket(fake).put_time_stamp(E2, TOKEN)
    assert fake.requests == []


# --- `swing track verify`: each token's time and whether its imprint is its entry's hash --------

CHAIN = {"e1.json": E1, "e2.json": E2, "e3.json": E3}
E1_STAMPED = f"momentum_breakout 2026-01-09 v1: time stamp {E1_TIME}, imprint matches"
STAMPED_COUNTS = (
    "momentum_breakout: entries=3 first=2026-01-09 last=2026-01-13 gaps=0 signals=2 "
    "not_triggered=0 open=0 closed=1 pending=0 unknown=0 unstated=1 stamped=1 unstamped=2"
)
# case 4: e1 with another result hash, then e2 and e3 linked afresh; each hash the sha256sum of
# the bytes before it
R1 = E1.replace(R1_SHA256.encode(), b"b" * 64)
R1_HASH = "f4589ceaf53842bb4ca31450ce667ac1c8c9756b786a78d3dfa2c7c66d32ca8f"
R2 = E2.replace(E1_SHA256.encode(), R1_HASH.encode())
R2_HASH = "effced42ddc802fa211830ecf3ef934441b10a5fddf869b5e6dc10483d63b4e2"
R3 = E3.replace(E2_SHA256.encode(), R2_HASH.encode())
R3_HASH = "0baeeaf146696a47993055d1a8a2c821d0a14643cbea13807769ebdb166e0606"


def test_case_2_verify_prints_the_token_s_time_and_that_its_imprint_matches(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, printed = _verify(tmp_path / "d", {**CHAIN, "e1.tst": TOKEN}, capsys)
    assert (code, printed) == (0, f"{E1_STAMPED}\n{STAMPED_COUNTS}\n")


def test_case_3_the_token_beside_another_entry_is_named_an_imprint_mismatch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, printed = _verify(tmp_path / "d", {**CHAIN, "e2.tst": TOKEN}, capsys)
    assert (code, printed) == (
        1,
        f"momentum_breakout 2026-01-12 v1: time stamp {E1_TIME}, imprint mismatch\n",
    )


def test_case_4_entries_replaced_and_linked_afresh_check_but_not_against_the_token(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert [hashlib.sha256(data).hexdigest() for data in (R1, R2, R3)] == [
        R1_HASH,
        R2_HASH,
        R3_HASH,
    ]
    relinked = {"e1.json": R1, "e2.json": R2, "e3.json": R3}
    assert _verify(tmp_path / "chain", relinked, capsys) == (0, CASE_1_LINE + "\n")
    code, printed = _verify(tmp_path / "stamped", {**relinked, "e1.tst": TOKEN}, capsys)
    assert (code, printed) == (
        1,
        f"momentum_breakout 2026-01-09 v1: time stamp {E1_TIME}, imprint mismatch\n",
    )


def test_a_time_stamp_beside_no_entry_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # e3 removed, its token left: the chain alone would show only an earlier last session
    files = {"e1.json": E1, "e2.json": E2, "e3.tst": TOKEN}
    code, printed = _verify(tmp_path / "d", files, capsys)
    assert (code, printed) == (1, "e3.tst: a time stamp beside no entry\n")


@pytest.mark.parametrize(
    ("token", "reason"),
    [
        (token_of_reply(_fixture("sha512.tsr")), "the token's imprint is not sha256"),
        (b"not a token", "the bytes are no time stamp token"),
    ],
)
def test_a_token_that_does_not_read_names_its_entry(
    token: bytes, reason: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, printed = _verify(tmp_path / "d", {**CHAIN, "e1.tst": token}, capsys)
    assert (code, printed) == (
        1,
        f"momentum_breakout 2026-01-09 v1: its time stamp does not read: {reason}\n",
    )


def test_two_tokens_beside_one_entry_are_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = {**CHAIN, "e1.tst": TOKEN, "e1.tst.gz": gzip.compress(TOKEN_AGAIN)}
    code, printed = _verify(tmp_path / "d", files, capsys)
    assert (code, printed) == (1, "e1.tst.gz: a second time stamp beside one entry\n")


def test_the_bucket_s_download_verifies_with_its_token(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = _FakeStorage()
    track = _bucket(fake)
    for data in (E1, E2, E3):
        assert track.put(data) is True
    assert track.put_time_stamp(E1, TOKEN) is True
    downloaded = {key.rpartition("/")[2]: found.data for (_, key), found in fake.objects.items()}
    assert sorted(downloaded) == [
        "2026-01-09.v1.json.gz",
        "2026-01-09.v1.tst.gz",
        "2026-01-12.v1.json.gz",
        "2026-01-13.v1.json.gz",
    ]
    code, printed = _verify(tmp_path / "d", downloaded, capsys)
    assert (code, printed) == (0, f"{E1_STAMPED}\n{STAMPED_COUNTS}\n")


@pytest.mark.postgres
def test_verify_reads_the_tokens_of_the_table(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with _migrated(isolated_database) as connection:
        track = DatabaseTrack(connection)
        for data in (E3, E1, E2):
            assert track.put(data) is True
        assert track.put_time_stamp(E1, TOKEN) is True
    _settings_env(monkeypatch, isolated_database)
    code = main(
        ["track", "verify", "--setup-id", SETUP, "--database"]
        + ["--calendar", CALENDAR, "--schema-dir", SCHEMAS]
    )
    assert (code, capsys.readouterr().out) == (0, f"{E1_STAMPED}\n{STAMPED_COUNTS}\n")


@pytest.mark.parametrize(
    ("name", "fingerprint"),
    [
        ("freetsa-cacert.crt", "a6379e7cecc05faa3cbf076013d745e327bbbaa38c0b9af22469d4701d18aabc"),
        ("freetsa-tsa.crt", "32e841a95cc1164101ffde41298ef2fc75c1c4372ef095e88a6bbd47dfb191fc"),
    ],
)
def test_the_committed_freetsa_certificates_are_the_downloaded_ones(
    name: str, fingerprint: str
) -> None:
    """The SHA-256 of each one's DER bytes is the fingerprint openssl printed for the owner's
    download from freetsa.org/files/ (A6:37:9E…AA:BC, the root until 2041-03-07; 32:E8:41…91:FC,
    the signer until 2040-02-02)."""
    pem = (ROOT / "certs" / name).read_text(encoding="ascii")
    assert hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest() == fingerprint
