"""The single utc-v1 implementation: tz-aware instants, UTC normalization, canonical text.

Since issue #7 also the time-zone data: a zone is read from the locked `tzdata` package, never
from the system directory, and a local wall clock enters only through `local_instant`, which
rejects an ambiguous or non-existent DST time. The package's IANA release is what a run
manifest records as `tzdata_version`.
"""

import re
from datetime import UTC, date, datetime, time
from importlib import resources
from typing import Final
from zoneinfo import ZoneInfo

import tzdata  # type: ignore[import-untyped]  # the package ships no stubs and no py.typed

TIME_POLICY_VERSION: Final = "utc-v1"

_MICROSECOND_DIGITS: Final = 6

# One extended ISO 8601 grammar: calendar date, "T", hh:mm:ss, an optional dot fraction,
# and an optional "Z" or +-hh:mm offset. Hour 24 and offset minute 60 are excluded here
# because `fromisoformat` would rewrite them silently rather than reject them. `[0-9]` is
# deliberate: `\d` also matches non-ASCII digits.
_INSTANT_TEXT: Final = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
    r"T(?:[01][0-9]|2[0-3]):[0-9]{2}:[0-9]{2}"
    r"(?:\.(?P<fraction>[0-9]+))?"
    r"(?P<offset>Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])?"
)


class TimePolicyError(ValueError):
    """An instant falls outside utc-v1."""


def to_utc_instant(value: datetime) -> datetime:
    """Reject a naive or offset-less instant, then normalize a real offset to UTC."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise TimePolicyError(
            "utc-v1 rejects an instant without a UTC offset; it is never completed "
            "with UTC or a local time zone"
        )
    try:
        return value.astimezone(UTC)
    except OverflowError as error:
        # OverflowError derives from ArithmeticError, not ValueError, so without this
        # translation it would reach callers as an unrelated exception hierarchy.
        raise TimePolicyError(
            f"utc-v1 cannot express {value!s} as a UTC instant; the datetime range is exceeded"
        ) from error


def to_optional_utc_instant(value: datetime | None) -> datetime | None:
    """Keep an unknown optional instant as None; unknown data is never filled in."""
    return None if value is None else to_utc_instant(value)


def canonical_instant_text(value: datetime) -> str:
    """Render the hash and JSON form: UTC with exactly six microsecond digits."""
    instant = to_utc_instant(value)
    return (
        f"{instant.year:04d}-{instant.month:02d}-{instant.day:02d}"
        f"T{instant.hour:02d}:{instant.minute:02d}:{instant.second:02d}"
        f".{instant.microsecond:06d}Z"
    )


def parse_instant_text(text: str) -> datetime:
    """Read `YYYY-MM-DDThh:mm:ss[.f](Z|+hh:mm|-hh:mm)` text into a UTC instant.

    The grammar is checked before `datetime.fromisoformat`, which would otherwise
    truncate a seventh fraction digit silently, accept offset-less text as naive, and
    read forms utc-v1 does not name (space separator, comma fraction, basic format).
    The raw text stays with the caller; nothing is rewritten on the way in.
    """
    match = _INSTANT_TEXT.fullmatch(text)
    if match is None:
        raise TimePolicyError(
            f"utc-v1 reads YYYY-MM-DDThh:mm:ss[.f](Z|+hh:mm|-hh:mm) only, not {text!r}"
        )
    if match["offset"] is None:
        raise TimePolicyError(
            f"utc-v1 rejects the offset-less text {text!r}; it is never completed with UTC "
            "or a local time zone"
        )
    fraction: str | None = match["fraction"]
    if fraction is not None and len(fraction) > _MICROSECOND_DIGITS:
        raise TimePolicyError(
            f"utc-v1 rejects the sub-microsecond text {text!r}; precision is never truncated"
        )
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as error:
        raise TimePolicyError(f"utc-v1 rejects the text {text!r}: {error}") from error
    return to_utc_instant(parsed)


def reject_ambiguous_local_time(value: datetime) -> datetime:
    """Reject a local time a DST transition leaves ambiguous or non-existent.

    `astimezone` resolves both cases silently through the default `fold=0`, so the
    caller must apply this guard where a local wall clock enters the system. Per
    PEP 495 the two `fold` readings disagree exactly when the local time is
    ambiguous or does not exist; a fixed offset is unaffected.
    """
    to_utc_instant(value)
    if value.replace(fold=0).utcoffset() != value.replace(fold=1).utcoffset():
        raise TimePolicyError(
            f"utc-v1 rejects the ambiguous or non-existent local time {value!s}; "
            "fold is never guessed"
        )
    return value


def tzdata_version() -> str:
    """The IANA release of the installed `tzdata` package, e.g. `2026c` (issue #7)."""
    version: object = getattr(tzdata, "IANA_VERSION", None)
    if not isinstance(version, str) or version == "":
        raise TimePolicyError("the installed tzdata package names no IANA release")
    return version


def packaged_zone(key: str) -> ZoneInfo:
    """The zone `key` read from the installed `tzdata` package.

    CPython's `ZoneInfo(key)` opens a file under `zoneinfo.TZPATH` (the system directory)
    before it falls back to the package, so the data actually used could be a release other
    than the one `tzdata_version` records. This reads the package's file itself.
    """
    *parents, name = key.split("/")
    package = ".".join(("tzdata", "zoneinfo", *parents))
    try:
        with resources.files(package).joinpath(name).open("rb") as file:
            return ZoneInfo.from_file(file, key=key)
    except (ImportError, OSError, ValueError) as error:
        # no tzdata_version() here: a package without a release would replace this error
        raise TimePolicyError(f"utc-v1 finds no zone {key!r} in the packaged tzdata") from error


def local_instant(day: date, wall: time, zone: ZoneInfo) -> datetime:
    """The UTC instant of a local wall clock on a date: the one way a local time enters.

    An ambiguous (fall-back) or non-existent (spring-forward) wall clock raises
    `TimePolicyError`; `fold` is never guessed.
    """
    return to_utc_instant(reject_ambiguous_local_time(datetime.combine(day, wall, tzinfo=zone)))
