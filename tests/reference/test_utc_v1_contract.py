"""Independent utc-v1 references.

Every expected instant below is written by hand from the utc-v1 decision and plain
offset arithmetic, never produced by running the module under test. Naive values are
constructed on purpose, so the DTZ rules are suppressed one call at a time. Text inputs
are literal ISO 8601 strings; the one test that calls `datetime.fromisoformat` directly
pins CPython's behavior, not the module's.
"""

from datetime import UTC, datetime, timedelta, timezone, tzinfo

import pytest

from swing.calculation.timebase import (
    TIME_POLICY_VERSION,
    TimePolicyError,
    canonical_instant_text,
    parse_instant_text,
    reject_ambiguous_local_time,
    to_optional_utc_instant,
    to_utc_instant,
)

MINUS_FOUR = timezone(timedelta(hours=-4))
MINUS_FIVE = timezone(timedelta(hours=-5))
PLUS_FIVE_THIRTY = timezone(timedelta(hours=5, minutes=30))
MINUS_ONE = timezone(timedelta(hours=-1))
PLUS_ONE = timezone(timedelta(hours=1))


class _NoOffset(tzinfo):
    """Aware by attribute but not by contract: tzinfo is set while utcoffset is None."""

    def utcoffset(self, dt: datetime | None) -> timedelta | None:
        return None

    def dst(self, dt: datetime | None) -> timedelta | None:
        return None

    def tzname(self, dt: datetime | None) -> str | None:
        return None


class _FoldSensitive(tzinfo):
    """A synthetic fall-back transition, so the case needs no time-zone database."""

    def utcoffset(self, dt: datetime | None) -> timedelta | None:
        if dt is None:
            return None
        return MINUS_FOUR.utcoffset(None) if dt.fold == 0 else MINUS_FIVE.utcoffset(None)

    def dst(self, dt: datetime | None) -> timedelta | None:
        if dt is None:
            return None
        return timedelta(hours=1) if dt.fold == 0 else timedelta(0)

    def tzname(self, dt: datetime | None) -> str | None:
        return None


def test_policy_version_is_pinned() -> None:
    assert TIME_POLICY_VERSION == "utc-v1"


def test_a_naive_instant_is_rejected_everywhere() -> None:
    naive = datetime(2026, 9, 8, 13, 45, 30, 123456)  # noqa: DTZ001
    with pytest.raises(TimePolicyError):
        to_utc_instant(naive)
    with pytest.raises(TimePolicyError):
        to_optional_utc_instant(naive)
    with pytest.raises(TimePolicyError):
        canonical_instant_text(naive)
    with pytest.raises(TimePolicyError):
        reject_ambiguous_local_time(naive)


def test_a_tzinfo_without_an_offset_is_rejected() -> None:
    """tzinfo is not None here, so the utcoffset check is what rejects the value."""
    offsetless = datetime(2026, 9, 8, 13, 45, 30, 123456, tzinfo=_NoOffset())
    assert offsetless.tzinfo is not None
    with pytest.raises(TimePolicyError):
        to_utc_instant(offsetless)
    with pytest.raises(TimePolicyError):
        canonical_instant_text(offsetless)


def test_a_non_utc_offset_normalizes_to_utc() -> None:
    """09:45:30.123456 at -04:00 is 13:45:30.123456 UTC."""
    normalized = to_utc_instant(datetime(2026, 9, 8, 9, 45, 30, 123456, tzinfo=MINUS_FOUR))
    assert normalized == datetime(2026, 9, 8, 13, 45, 30, 123456, tzinfo=UTC)
    assert normalized.tzinfo is UTC
    assert normalized.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    ("instant", "expected"),
    [
        # 13:45:30.123456 at -04:00 is 17:45:30.123456 UTC.
        (
            datetime(2026, 9, 8, 13, 45, 30, 123456, tzinfo=MINUS_FOUR),
            "2026-09-08T17:45:30.123456Z",
        ),
        # 03:04:05 at +05:30 falls back to the previous day, 21:34:05 UTC.
        (datetime(2026, 1, 2, 3, 4, 5, tzinfo=PLUS_FIVE_THIRTY), "2026-01-01T21:34:05.000000Z"),
        # A whole second still carries six microsecond digits.
        (datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC), "2026-01-02T03:04:05.000000Z"),
        # Summer -04:00 and winter -05:00, written out rather than read from a database.
        (datetime(2026, 7, 1, 12, 0, tzinfo=MINUS_FOUR), "2026-07-01T16:00:00.000000Z"),
        (datetime(2026, 12, 1, 12, 0, tzinfo=MINUS_FIVE), "2026-12-01T17:00:00.000000Z"),
        # A single microsecond keeps its leading zeros.
        (datetime(2026, 3, 4, 5, 6, 7, 1, tzinfo=UTC), "2026-03-04T05:06:07.000001Z"),
    ],
)
def test_canonical_instant_text_is_exact(instant: datetime, expected: str) -> None:
    assert canonical_instant_text(instant) == expected


def test_equivalent_offsets_produce_one_hash_input() -> None:
    as_utc = datetime(2026, 9, 8, 17, 45, 30, 123456, tzinfo=UTC)
    as_offset = datetime(2026, 9, 8, 13, 45, 30, 123456, tzinfo=MINUS_FOUR)
    assert as_utc == as_offset
    assert canonical_instant_text(as_utc) == canonical_instant_text(as_offset)
    assert canonical_instant_text(as_utc) == "2026-09-08T17:45:30.123456Z"


def test_an_instant_already_in_utc_is_unchanged() -> None:
    instant = datetime(2026, 9, 8, 17, 45, 30, 123456, tzinfo=UTC)
    normalized = to_utc_instant(instant)
    assert normalized == instant
    assert normalized.tzinfo is UTC


def test_an_unknown_optional_instant_stays_none() -> None:
    """Unknown data is never completed to UTC or to any other value."""
    assert to_optional_utc_instant(None) is None


def test_a_known_optional_instant_still_normalizes() -> None:
    known = datetime(2026, 9, 8, 13, 45, 30, 123456, tzinfo=MINUS_FOUR)
    normalized = to_optional_utc_instant(known)
    assert normalized == datetime(2026, 9, 8, 17, 45, 30, 123456, tzinfo=UTC)


def test_an_ambiguous_local_time_is_rejected_rather_than_folded() -> None:
    """Both fold readings disagree, so astimezone would have guessed fold=0 silently."""
    ambiguous = datetime(2026, 11, 1, 1, 30, tzinfo=_FoldSensitive())
    assert ambiguous.replace(fold=0).utcoffset() != ambiguous.replace(fold=1).utcoffset()
    with pytest.raises(TimePolicyError):
        reject_ambiguous_local_time(ambiguous)


@pytest.mark.parametrize(
    "instant",
    [
        datetime(2026, 9, 8, 17, 45, 30, 123456, tzinfo=UTC),
        datetime(2026, 9, 8, 13, 45, 30, 123456, tzinfo=MINUS_FOUR),
    ],
)
def test_an_unambiguous_instant_passes_the_fold_guard(instant: datetime) -> None:
    assert reject_ambiguous_local_time(instant) is instant


@pytest.mark.parametrize(
    "instant",
    [
        # 23:59:59.999999 at -01:00 on 9999-12-31 is 00:59:59.999999 UTC on a day past
        # the end of the datetime range.
        datetime(9999, 12, 31, 23, 59, 59, 999999, tzinfo=MINUS_ONE),
        # Midnight at +01:00 on 0001-01-01 is 23:00 UTC on a day before the range starts.
        datetime(1, 1, 1, tzinfo=PLUS_ONE),
    ],
)
def test_an_instant_outside_the_utc_datetime_range_is_a_time_policy_error(
    instant: datetime,
) -> None:
    """astimezone raises OverflowError here, an ArithmeticError that is not a ValueError."""
    with pytest.raises(TimePolicyError) as caught:
        to_utc_instant(instant)
    assert isinstance(caught.value.__cause__, OverflowError)
    with pytest.raises(TimePolicyError):
        canonical_instant_text(instant)


def test_the_stdlib_parser_truncates_extra_fraction_digits_silently() -> None:
    """This pins CPython, not the module: the reason the parser counts digits itself."""
    assert datetime.fromisoformat("2026-09-08T13:45:30.1234567Z").microsecond == 123456
    assert datetime.fromisoformat("2026-09-08T13:45:30.123456789Z").microsecond == 123456


@pytest.mark.parametrize(
    "text",
    [
        "2026-09-08T13:45:30.1234567Z",
        "2026-09-08T13:45:30.123456789Z",
        # Nine zeros carry no information, but the rule counts digits, not value.
        "2026-09-08T13:45:30.000000000Z",
        "2026-09-08T13:45:30.1234567+00:00",
    ],
)
def test_sub_microsecond_text_is_rejected_rather_than_truncated(text: str) -> None:
    with pytest.raises(TimePolicyError, match="never truncated"):
        parse_instant_text(text)


def test_exactly_six_fraction_digits_are_kept() -> None:
    assert parse_instant_text("2026-09-08T13:45:30.123456Z") == datetime(
        2026, 9, 8, 13, 45, 30, 123456, tzinfo=UTC
    )


@pytest.mark.parametrize(
    ("text", "microsecond"),
    [
        # A shorter fraction is a decimal fraction of a second, so .1 is one tenth.
        ("2026-09-08T13:45:30.1Z", 100000),
        ("2026-09-08T13:45:30.123Z", 123000),
        ("2026-09-08T13:45:30.000001Z", 1),
    ],
)
def test_a_shorter_fraction_is_a_decimal_fraction_not_a_truncation(
    text: str, microsecond: int
) -> None:
    assert parse_instant_text(text).microsecond == microsecond


def test_text_without_a_fraction_has_zero_microseconds() -> None:
    assert parse_instant_text("2026-09-08T13:45:30Z") == datetime(
        2026, 9, 8, 13, 45, 30, tzinfo=UTC
    )


@pytest.mark.parametrize("text", ["2026-09-08T13:45:30", "2026-09-08T13:45:30.123456"])
def test_offset_less_text_is_rejected(text: str) -> None:
    with pytest.raises(TimePolicyError, match="offset"):
        parse_instant_text(text)


@pytest.mark.parametrize(
    "text",
    [
        "2026-09-08T13:45:30Z",
        "2026-09-08T13:45:30+00:00",
        # RFC 3339 "-00:00" says the local offset is unknown; the instant itself is not.
        "2026-09-08T13:45:30-00:00",
        # 19:15:30 at +05:30 is 13:45:30 UTC.
        "2026-09-08T19:15:30+05:30",
        # 09:45:30 at -04:00 is 13:45:30 UTC.
        "2026-09-08T09:45:30-04:00",
    ],
)
def test_equivalent_offset_texts_read_as_one_utc_instant(text: str) -> None:
    instant = parse_instant_text(text)
    assert instant == datetime(2026, 9, 8, 13, 45, 30, tzinfo=UTC)
    assert instant.tzinfo is UTC


def test_an_offset_crossing_midnight_moves_the_date() -> None:
    """03:04:05 at +05:30 is 21:34:05 UTC on the previous day."""
    assert parse_instant_text("2026-01-02T03:04:05+05:30") == datetime(
        2026, 1, 1, 21, 34, 5, tzinfo=UTC
    )


@pytest.mark.parametrize(
    "text",
    [
        "2026-09-08T17:45:30.123456Z",
        "2026-01-01T21:34:05.000000Z",
        "2026-03-04T05:06:07.000001Z",
    ],
)
def test_canonical_text_round_trips_through_the_parser(text: str) -> None:
    assert canonical_instant_text(parse_instant_text(text)) == text


@pytest.mark.parametrize(
    "instant",
    [
        datetime(2026, 9, 8, 17, 45, 30, 123456, tzinfo=UTC),
        datetime(2026, 9, 8, 13, 45, 30, 123456, tzinfo=MINUS_FOUR),
    ],
)
def test_an_instant_round_trips_through_canonical_text(instant: datetime) -> None:
    parsed = parse_instant_text(canonical_instant_text(instant))
    assert parsed == instant
    assert parsed.tzinfo is UTC


def test_a_short_fraction_canonicalizes_to_six_digits() -> None:
    assert (
        canonical_instant_text(parse_instant_text("2026-09-08T13:45:30.1Z"))
        == "2026-09-08T13:45:30.100000Z"
    )


def test_the_rfc3339_space_separator_is_rejected() -> None:
    """fromisoformat accepts the space; utc-v1 names one separator and never rewrites text."""
    with pytest.raises(TimePolicyError):
        parse_instant_text("2026-09-08 13:45:30+00:00")


@pytest.mark.parametrize(
    "text",
    [
        "2026-09-08T13:45:30,123456Z",  # comma as the fraction separator
        "2026-09-08T13:45:30.Z",  # empty fraction
        "20260908T134530Z",  # basic format
        "2026-W37-2T13:45:30Z",  # week date
        "2026-09-08T13:45Z",  # missing seconds
        "2026-09-08T13Z",  # missing minutes
        "2026-09-08T13:45:30+0530",  # offset without a colon
        "2026-09-08T13:45:30+05",  # hours-only offset
        "2026-09-08T13:45:30+05:30:15",  # offset with seconds
        "2026-09-08T13:45:30+05:60",  # fromisoformat would read this as +06:00
        "2026-09-08T13:45:30+24:00",
        "2026-09-08T24:00:00Z",  # fromisoformat would move this to the next day
        "2026-09-08t13:45:30Z",
        "2026-09-08T13:45:30z",
        " 2026-09-08T13:45:30Z",
        "2026-09-08T13:45:30Z\n",
        "",
        "2026-09-08",  # date only
        "\uff12\uff10\uff12\uff16-09-08T13:45:30Z",  # fullwidth digits
    ],
)
def test_text_outside_the_utc_v1_grammar_is_rejected(text: str) -> None:
    with pytest.raises(TimePolicyError):
        parse_instant_text(text)


@pytest.mark.parametrize(
    "text",
    [
        "2026-13-01T00:00:00Z",
        "2026-02-30T00:00:00Z",
        "2026-09-08T13:60:00Z",
        "2026-09-08T13:45:60Z",
        "0000-01-01T00:00:00Z",
    ],
)
def test_a_calendar_impossible_text_is_a_time_policy_error(text: str) -> None:
    """The grammar passes these; fromisoformat's ValueError is translated, not leaked."""
    with pytest.raises(TimePolicyError) as caught:
        parse_instant_text(text)
    assert isinstance(caught.value, ValueError)
    assert isinstance(caught.value.__cause__, ValueError)


@pytest.mark.parametrize(
    "text",
    [
        "9999-12-31T23:59:59.999999-01:00",
        "0001-01-01T00:00:00+01:00",
    ],
)
def test_text_whose_utc_instant_leaves_the_datetime_range_is_a_time_policy_error(
    text: str,
) -> None:
    with pytest.raises(TimePolicyError) as caught:
        parse_instant_text(text)
    assert isinstance(caught.value.__cause__, OverflowError)
