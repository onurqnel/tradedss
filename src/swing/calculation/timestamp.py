"""RFC 3161 time stamps of a track record entry: the request for its sha256, the token cut from
a granted reply, and the token's time and imprint. A minimal DER reader, no signature check (the
owner's `openssl ts -verify` checks the signature); no clock, file or network.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Final, NamedTuple, final

from swing.calculation.contracts import ContractError
from swing.calculation.timebase import TimePolicyError, parse_instant_text

_SEQUENCE: Final = 0x30
_SET: Final = 0x31
_INTEGER: Final = 0x02
_OCTET_STRING: Final = 0x04
_NULL_PARAMETERS: Final = bytes.fromhex("0500")
_OID: Final = 0x06
_GENERALIZED_TIME: Final = 0x18
_EXPLICIT_0: Final = 0xA0
# the DER contents of the object identifiers read here
_SHA256: Final = bytes.fromhex("608648016503040201")
_SIGNED_DATA: Final = bytes.fromhex("2a864886f70d010702")
_TST_INFO: Final = bytes.fromhex("2a864886f70d0109100104")
# TimeStampReq version 1, MessageImprint {sha256 with NULL parameters, the digest}, certReq TRUE,
# no policy, nonce or extension: what `openssl ts -query -sha256 -cert -no_nonce` writes
_REQUEST_HEAD: Final = bytes.fromhex("30390201013031300d060960864801650304020105000420")
_REQUEST_TAIL: Final = bytes.fromhex("0101ff")
_STATUSES: Final = (
    "granted",
    "grantedWithMods",
    "rejection",
    "waiting",
    "revocationWarning",
    "revocationNotification",
)
_GENERALIZED: Final = re.compile(r"(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(\.\d+)?Z")
_NOT_A_REPLY: Final = "the answer is no time stamp reply"
_NOT_A_TOKEN: Final = "the bytes are no time stamp token"


class _Element(NamedTuple):
    """One DER element: its tag, its contents and its whole bytes, tag and length included."""

    tag: int
    contents: bytes
    whole: bytes


@final
@dataclass(frozen=True, slots=True)
class TimeStamp:
    """What a token states: the authority's time and the sha256 it stamped."""

    time: datetime
    imprint: bytes


def time_stamp_request(digest: bytes) -> bytes:
    """The DER `TimeStampReq` for a sha256 `digest`."""
    if len(digest) != 32:
        raise ContractError("a sha256 digest is 32 bytes")
    return _REQUEST_HEAD + digest + _REQUEST_TAIL


def token_of_reply(body: bytes) -> bytes:
    """The token of a `TimeStampResp` whose status grants one, as the bytes the reply holds; any
    other reply is refused with its reason, never with its text."""
    try:
        parts = _elements(_only(body, _SEQUENCE))
        if not 1 <= len(parts) <= 2 or parts[0].tag != _SEQUENCE:
            raise ContractError(_NOT_A_REPLY)
        status_info = _elements(parts[0].contents)
        if not status_info or status_info[0].tag != _INTEGER or not status_info[0].contents:
            raise ContractError(_NOT_A_REPLY)
        status = int.from_bytes(status_info[0].contents, signed=True)
    except ContractError:
        raise ContractError(_NOT_A_REPLY) from None
    if status not in (0, 1):
        name = _STATUSES[status] if 0 <= status < len(_STATUSES) else "an unknown status"
        raise ContractError(f"the authority refused it: {name}")
    if len(parts) == 1:
        raise ContractError("granted without a token")
    return parts[1].whole


def read_token(token: bytes) -> TimeStamp:
    """The time and the sha256 imprint a token states, its signature unchecked."""
    try:
        content = _elements(_only(token, _SEQUENCE))
        _expect(content, (_OID, _EXPLICIT_0))
        if content[0].contents != _SIGNED_DATA:
            raise ContractError(_NOT_A_TOKEN)
        signed = _elements(_only(content[1].contents, _SEQUENCE))
        if len(signed) < 4:
            raise ContractError(_NOT_A_TOKEN)
        _expect(signed[:3], (_INTEGER, _SET, _SEQUENCE))
        encapsulated = _elements(signed[2].contents)
        _expect(encapsulated, (_OID, _EXPLICIT_0))
        if encapsulated[0].contents != _TST_INFO:
            raise ContractError(_NOT_A_TOKEN)
        info = _elements(_only(_only(encapsulated[1].contents, _OCTET_STRING), _SEQUENCE))
        if len(info) < 5:
            raise ContractError(_NOT_A_TOKEN)
        _expect(info[:5], (_INTEGER, _OID, _SEQUENCE, _INTEGER, _GENERALIZED_TIME))
        message_imprint = _elements(info[2].contents)
        _expect(message_imprint, (_SEQUENCE, _OCTET_STRING))
        imprint, digest = message_imprint
        algorithm = _elements(imprint.contents)
        moment = _generalized_time(info[4].contents)
    except ContractError:
        raise ContractError(_NOT_A_TOKEN) from None
    if (
        not algorithm
        or (algorithm[0].tag, algorithm[0].contents) != (_OID, _SHA256)
        or [part.whole for part in algorithm[1:]] not in ([], [_NULL_PARAMETERS])
        or len(digest.contents) != 32
    ):
        raise ContractError("the token's imprint is not sha256")
    return TimeStamp(moment, digest.contents)


def _generalized_time(value: bytes) -> datetime:
    """RFC 3161's `genTime`: UTC with seconds and an optional fraction, read as utc-v1."""
    match = _GENERALIZED.fullmatch(value.decode("ascii", errors="replace"))
    if match is None:
        raise ContractError(_NOT_A_TOKEN)
    year, month, day, hour, minute, second, fraction = match.groups()
    text = f"{year}-{month}-{day}T{hour}:{minute}:{second}{fraction or ''}Z"
    try:
        return parse_instant_text(text)
    except TimePolicyError:
        raise ContractError(_NOT_A_TOKEN) from None


def _expect(elements: list[_Element], tags: tuple[int, ...]) -> None:
    if tuple(element.tag for element in elements) != tags:
        raise ContractError(_NOT_A_TOKEN)


def _only(data: bytes, tag: int) -> bytes:
    """The contents of the one element of `tag` that `data` is, whole."""
    elements = _elements(data)
    if len(elements) != 1 or elements[0].tag != tag:
        raise ContractError(_NOT_A_TOKEN)
    return elements[0].contents


def _elements(data: bytes) -> list[_Element]:
    """Each DER element `data` holds back to back; a definite, minimal length only, and nothing
    left over."""
    found: list[_Element] = []
    at = 0
    while at < len(data):
        start = at
        if at + 2 > len(data) or data[at] & 0x1F == 0x1F:
            raise ContractError(_NOT_A_TOKEN)
        tag, length = data[at], data[at + 1]
        at += 2
        if length & 0x80:
            count = length & 0x7F
            if not 1 <= count <= 4 or at + count > len(data) or data[at] == 0:
                raise ContractError(_NOT_A_TOKEN)
            length = int.from_bytes(data[at : at + count])
            at += count
            if length < 0x80:
                raise ContractError(_NOT_A_TOKEN)
        if at + length > len(data):
            raise ContractError(_NOT_A_TOKEN)
        found.append(_Element(tag, data[at : at + length], data[start : at + length]))
        at += length
    return found
