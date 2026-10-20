"""Independent references for the session calendar `nyse-v1` and the packaged tzdata.

Every expected value is written by hand or read from a source independent of the module under
test: the UTC bounds from the NYSE local hours (09:30-16:00, the 13:00 early close) and the US
daylight-saving rule (EDT -04:00 until 2025-11-02 and from 2026-03-08, EST -05:00 between);
the IANA release the locked tzdata 2026.3 wheel declares in its own `__init__.py`; the
definition hash from `sha256sum` over the plain-json canonical bytes; the fixture's hand-listed
`fixtures/demo/sessions.csv`.
"""

import csv
import hashlib
import json
import tomllib
import zoneinfo
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from swing.calculation.contracts import (
    CANONICAL_OUTPUT_CONTRACT_VERSION,
    ContractError,
    make_calculation_run_manifest,
)
from swing.calculation.session_calendar import (
    SessionCalendar,
    calendar_from_document,
    final_session,
    market_session,
    next_session,
    session_windows,
)
from swing.calculation.sessions import closed_intervals
from swing.calculation.timebase import (
    TimePolicyError,
    local_instant,
    packaged_zone,
    tzdata_version,
)
from swing.calculation.types import RunMode, SessionKind
from swing.infrastructure.calendars import CalendarFileError, load_calendar_file
from swing.infrastructure.schemas import SchemaFileError

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "schemas"
CALENDAR_FILE = ROOT / "calendars" / "nyse-v1.json"
SESSIONS_FILE = ROOT / "fixtures" / "demo" / "sessions.csv"
# `IANA_VERSION` of the tzdata 2026.3 wheel, read from its `__init__.py`
TZDATA_RELEASE = "2026c"
NEW_YORK = "America/New_York"
# sha256sum of the file's `definition` object as sorted-keys, no-whitespace, ASCII-escaped JSON
# (2270 bytes), computed in the shell with the plain json module.
DEFINITION_HASH = "3002384e00aa1507f42a079f3dd219c987153e3589570e6cb0e9bf9aff6496e4"
REGULAR, EARLY_CLOSE, HOLIDAY = SessionKind.REGULAR, SessionKind.EARLY_CLOSE, SessionKind.HOLIDAY


def _utc(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)


def _document() -> dict[str, Any]:
    document: dict[str, Any] = json.loads(CALENDAR_FILE.read_text(encoding="utf-8"))
    return document


def _rehash(document: dict[str, Any]) -> None:
    """Record the edited definition's hash with the plain json module, as the shell did."""
    canonical = json.dumps(
        document["definition"], sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    document["definition_hash"] = hashlib.sha256(canonical).hexdigest()


@pytest.fixture(scope="module")
def calendar() -> SessionCalendar:
    return calendar_from_document(_document())


# --- the packaged time-zone data ------------------------------------------------------------


def test_tzdata_is_a_locked_direct_dependency_and_its_release_is_pinned() -> None:
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    packages = {package["name"]: package for package in lock["package"]}
    assert packages["tzdata"]["version"] == "2026.3"
    # a direct dependency of the project, not only the win32 entry of a transitive one
    assert {"name": "tzdata"} in packages["swing-trade"]["dependencies"]
    assert tzdata_version() == TZDATA_RELEASE
    source = resources.files("tzdata").joinpath("__init__.py").read_text(encoding="utf-8")
    assert f'IANA_VERSION = "{TZDATA_RELEASE}"' in source


def test_the_zone_is_read_from_the_package_never_from_the_system_directory(
    tmp_path: Path, calendar: SessionCalendar
) -> None:
    # A decoy TZPATH whose America/New_York and America/Chicago are the package's own UTC
    # zone: CPython 3.14's ZoneInfo(key) opens a TZPATH file before it falls back to the
    # package, so the plain constructor reads the decoy; the packaged zone must not.
    (tmp_path / "America").mkdir()
    utc_bytes = resources.files("tzdata.zoneinfo").joinpath("UTC").read_bytes()
    for city in ("New_York", "Chicago"):
        (tmp_path / "America" / city).write_bytes(utc_bytes)
    zoneinfo.reset_tzpath(to=[str(tmp_path)])
    zoneinfo.ZoneInfo.clear_cache()
    try:
        plain = zoneinfo.ZoneInfo(NEW_YORK)
        assert datetime(2026, 1, 15, 9, 30, tzinfo=plain).utcoffset() == timedelta(0)
        # New York was loaded before the decoy (the module fixture), so a lookup cached then
        # would pass the New York checks below. No test or module loads America/Chicago, so
        # its first lookup happens here: CST -06:00 in January, 09:30 local is 15:30Z.
        chicago = packaged_zone("America/Chicago")
        assert datetime(2026, 1, 15, 9, 30, tzinfo=chicago).utcoffset() == timedelta(hours=-6)
        document = _document()
        document["definition"]["time_zone"] = "America/Chicago"
        _rehash(document)
        central = market_session(calendar_from_document(document), date(2026, 1, 15))
        assert central is not None and central.open_at == _utc(date(2026, 1, 15), 15, 30)
        zone = packaged_zone(NEW_YORK)
        assert str(zone) == NEW_YORK
        assert datetime(2026, 1, 15, 9, 30, tzinfo=zone).utcoffset() == timedelta(hours=-5)
        assert datetime(2026, 8, 28, 9, 30, tzinfo=zone).utcoffset() == timedelta(hours=-4)
        # The calendar's sessions (the run's and the replay's) use that zone too: under the
        # decoy a plain lookup would open the winter session at 09:30Z and the summer one at
        # 09:30Z, not 14:30Z and 13:30Z.
        winter = market_session(calendar, date(2026, 1, 15))
        assert winter is not None and winter.open_at == _utc(date(2026, 1, 15), 14, 30)
        [summer] = session_windows(calendar, date(2026, 8, 28), date(2026, 8, 28))
        assert (summer.open_at, summer.close_at) == (
            _utc(date(2026, 8, 28), 13, 30),
            _utc(date(2026, 8, 28), 20, 0),
        )
    finally:
        zoneinfo.reset_tzpath()
        zoneinfo.ZoneInfo.clear_cache()


def test_a_zone_the_package_lacks_is_a_time_policy_error() -> None:
    for key in ("America/Nowhere", "America", "", "../UTC"):
        with pytest.raises(TimePolicyError, match="packaged tzdata"):
            packaged_zone(key)


def test_a_tzdata_package_without_a_release_is_a_time_policy_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delattr("tzdata.IANA_VERSION")
    with pytest.raises(TimePolicyError, match="names no IANA release"):
        tzdata_version()
    # the missing zone stays the error, naming its key
    with pytest.raises(TimePolicyError, match="'America/Nowhere'"):
        packaged_zone("America/Nowhere")


def test_a_local_wall_clock_becomes_a_utc_instant_through_the_dst_guard() -> None:
    zone = packaged_zone(NEW_YORK)
    assert local_instant(date(2026, 1, 15), time(9, 30), zone) == datetime(
        2026, 1, 15, 14, 30, tzinfo=UTC
    )
    assert local_instant(date(2026, 8, 28), time(16, 0), zone) == datetime(
        2026, 8, 28, 20, 0, tzinfo=UTC
    )
    # spring forward: 02:00-03:00 does not exist on 2026-03-08
    with pytest.raises(TimePolicyError, match="fold is never guessed"):
        local_instant(date(2026, 3, 8), time(2, 30), zone)
    # fall back: 01:00-02:00 occurs twice on 2025-11-02
    with pytest.raises(TimePolicyError, match="fold is never guessed"):
        local_instant(date(2025, 11, 2), time(1, 30), zone)
    # the first unambiguous minutes after each transition
    assert local_instant(date(2026, 3, 8), time(3, 0), zone) == datetime(
        2026, 3, 8, 7, 0, tzinfo=UTC
    )
    assert local_instant(date(2025, 11, 2), time(2, 0), zone) == datetime(
        2025, 11, 2, 7, 0, tzinfo=UTC
    )


# --- the calendar file and its sessions -----------------------------------------------------


def test_the_calendar_carries_its_version_and_the_hand_hashed_definition(
    calendar: SessionCalendar,
) -> None:
    assert calendar.calendar_version == "nyse-v1"
    assert calendar.definition_hash == DEFINITION_HASH
    assert (calendar.exchange, calendar.time_zone) == ("XNYS", NEW_YORK)
    assert (calendar.coverage_start, calendar.coverage_end) == (
        date(2025, 8, 15),
        date(2028, 12, 31),
    )


@pytest.mark.parametrize(
    ("day", "kind", "open_hour", "close_hour", "intervals"),
    [
        (date(2026, 8, 28), REGULAR, (13, 30), (20, 0), 13),  # summer, EDT
        (date(2026, 1, 15), REGULAR, (14, 30), (21, 0), 13),  # winter, EST
        (date(2025, 11, 28), EARLY_CLOSE, (14, 30), (18, 0), 7),  # 13:00 EST
        (date(2028, 7, 3), EARLY_CLOSE, (13, 30), (17, 0), 7),  # 13:00 EDT
        (date(2025, 10, 31), REGULAR, (13, 30), (20, 0), 13),  # last EDT session, fall back
        (date(2025, 11, 3), REGULAR, (14, 30), (21, 0), 13),  # first EST session
        (date(2026, 3, 6), REGULAR, (14, 30), (21, 0), 13),  # last EST session, spring forward
        (date(2026, 3, 9), REGULAR, (13, 30), (20, 0), 13),  # first EDT session
        (date(2027, 12, 31), REGULAR, (14, 30), (21, 0), 13),  # New Year 2028 is a Saturday
    ],
)
def test_a_trading_day_has_the_hand_written_utc_bounds(
    calendar: SessionCalendar,
    day: date,
    kind: SessionKind,
    open_hour: tuple[int, int],
    close_hour: tuple[int, int],
    intervals: int,
) -> None:
    session = market_session(calendar, day)
    assert session is not None
    assert (session.session_date, session.session_kind) == (day, kind)
    assert (session.open_at, session.close_at) == (_utc(day, *open_hour), _utc(day, *close_hour))
    assert (session.exchange, session.calendar_version, session.tzdata_version) == (
        "XNYS",
        "nyse-v1",
        TZDATA_RELEASE,
    )
    [window] = session_windows(calendar, day, day)
    assert (window.session_date, window.open_at, window.close_at) == (
        day,
        _utc(day, *open_hour),
        _utc(day, *close_hour),
    )
    assert len(closed_intervals(window)) == intervals


def test_a_holiday_has_no_bounds_and_no_interval(calendar: SessionCalendar) -> None:
    # Thanksgiving 2025, Independence Day observed 2026, Christmas observed 2027: no window is
    # projected, so stage 6 derives no interval
    for day in (date(2025, 11, 27), date(2026, 7, 3), date(2027, 12, 24)):
        session = market_session(calendar, day)
        assert session is not None and session.session_kind is HOLIDAY
        assert (session.open_at, session.close_at) == (None, None)
        assert session_windows(calendar, day, day) == ()


def test_a_weekend_is_no_session(calendar: SessionCalendar) -> None:
    assert market_session(calendar, date(2026, 8, 29)) is None
    assert market_session(calendar, date(2028, 1, 1)) is None  # New Year's Day, not observed
    assert market_session(calendar, date(2028, 12, 31)) is None  # the last covered day, a Sunday


def test_a_date_outside_the_coverage_is_unknown_never_guessed(calendar: SessionCalendar) -> None:
    for day in (date(2025, 8, 14), date(2029, 1, 2)):
        with pytest.raises(ContractError, match="coverage"):
            market_session(calendar, day)
    with pytest.raises(ContractError, match="coverage"):
        session_windows(calendar, date(2025, 8, 1), date(2025, 8, 20))
    # the coverage is inclusive: Christmas Monday 2028-12-25, then Tuesday to Friday trade
    assert len(session_windows(calendar, date(2028, 12, 25), date(2028, 12, 31))) == 4


def test_a_reversed_range_is_refused_even_outside_the_coverage(calendar: SessionCalendar) -> None:
    for start, end in (
        (date(2026, 8, 28), date(2026, 8, 27)),
        (date(2030, 1, 2), date(2020, 1, 1)),
    ):
        with pytest.raises(ContractError, match="before its start"):
            session_windows(calendar, start, end)


def test_a_range_ending_on_the_last_representable_day_yields_its_sessions() -> None:
    # 9999-12-30 and 9999-12-31 are a Thursday and a Friday, and New York's POSIX rule gives
    # EST -05:00 in December (both measured): 09:30-16:00 local is 14:30-21:00Z.
    document = _document()
    document["definition"].update(
        coverage={"start": "9999-12-30", "end": "9999-12-31"}, holidays=[], early_closes=[]
    )
    _rehash(document)
    windows = session_windows(
        calendar_from_document(document), date(9999, 12, 30), date(9999, 12, 31)
    )
    assert [(window.open_at, window.close_at) for window in windows] == [
        (_utc(date(9999, 12, 30), 14, 30), _utc(date(9999, 12, 30), 21, 0)),
        (_utc(date(9999, 12, 31), 14, 30), _utc(date(9999, 12, 31), 21, 0)),
    ]


def test_the_calendar_reproduces_the_fixture_session_list(calendar: SessionCalendar) -> None:
    # The fixture's hand-listed sessions (2025-08-15 to 2026-08-28) are the reference: every
    # listed session matches with its kind and UTC bounds, the hand offset puts every open at
    # 09:30 local, and every other weekday of the window is a holiday.
    rows = list(csv.DictReader(SESSIONS_FILE.read_text(encoding="utf-8").splitlines()))
    assert len(rows) == 261
    windows = session_windows(calendar, date(2025, 8, 15), date(2026, 8, 28))
    assert [
        (window.session_date.isoformat(), window.open_at, window.close_at) for window in windows
    ] == [
        (
            row["session_date"],
            datetime.fromisoformat(row["open_at"]),
            datetime.fromisoformat(row["close_at"]),
        )
        for row in rows
    ]
    for row in rows:
        session = market_session(calendar, date.fromisoformat(row["session_date"]))
        assert session is not None and session.open_at is not None
        assert session.session_kind.value == row["session_kind"]
        hours, minutes = row["utc_offset"].split(":")
        offset = timedelta(hours=int(hours), minutes=int(minutes))
        assert (session.open_at + offset).time() == time(9, 30)
    listed = {row["session_date"] for row in rows}
    day = date(2025, 8, 15)
    while day <= date(2026, 8, 28):
        if day.weekday() < 5 and day.isoformat() not in listed:
            session = market_session(calendar, day)
            assert session is not None and session.session_kind is HOLIDAY, day
        day += timedelta(days=1)


def test_the_calendar_rejects_a_non_existent_or_ambiguous_local_session_time() -> None:
    # Cairo moves its clocks on weekdays (measured with tzdata 2026c): 00:00-01:00
    # on Friday 2026-04-24 does not exist, 23:00-24:00 on Thursday 2026-10-29 occurs twice.
    # The US changes fall on Sundays, so no NYSE session meets one; this calendar shows that a
    # session time falling there is rejected, never resolved with a default fold.
    document = _document()
    document["definition"].update(
        time_zone="Africa/Cairo",
        coverage={"start": "2026-04-20", "end": "2026-10-30"},
        regular_session={"open": "00:30", "close": "23:30"},
        holidays=[],
        early_closes=[],
    )
    _rehash(document)
    cairo = calendar_from_document(document)
    thursday = market_session(cairo, date(2026, 4, 23))
    assert thursday is not None and thursday.open_at == _utc(date(2026, 4, 22), 22, 30)
    with pytest.raises(TimePolicyError, match="fold is never guessed"):
        market_session(cairo, date(2026, 4, 24))  # the 00:30 open does not exist
    with pytest.raises(TimePolicyError, match="fold is never guessed"):
        market_session(cairo, date(2026, 10, 29))  # the 23:30 close occurs twice


def _holiday_on_a_saturday(document: dict[str, Any]) -> None:
    document["definition"]["holidays"][0]["date"] = "2025-08-16"


def _holiday_before_the_coverage(document: dict[str, Any]) -> None:
    document["definition"]["holidays"].insert(0, {"date": "2025-08-14", "name": "Invented"})


def _holidays_out_of_order(document: dict[str, Any]) -> None:
    holidays = document["definition"]["holidays"]
    holidays[0], holidays[1] = holidays[1], holidays[0]


def _holiday_and_early_close(document: dict[str, Any]) -> None:
    document["definition"]["early_closes"][0]["date"] = "2025-11-27"


def _early_close_at_the_regular_close(document: dict[str, Any]) -> None:
    document["definition"]["early_closes"][0]["close"] = "16:00"


def _early_close_before_the_open(document: dict[str, Any]) -> None:
    document["definition"]["early_closes"][0]["close"] = "09:00"


def _loose_time_text(document: dict[str, Any]) -> None:
    document["definition"]["regular_session"]["open"] = "9:30"


def _number_for_a_date(document: dict[str, Any]) -> None:
    document["definition"]["coverage"]["start"] = 20250815


def _coverage_reversed(document: dict[str, Any]) -> None:
    # no listed date, so the coverage check of a listed date cannot refuse it first
    document["definition"].update(
        coverage={"start": "2028-12-31", "end": "2025-08-15"}, holidays=[], early_closes=[]
    )


def _unknown_definition_key(document: dict[str, Any]) -> None:
    document["definition"]["late_opens"] = []


def _zone_the_package_lacks(document: dict[str, Any]) -> None:
    document["definition"]["time_zone"] = "America/Nowhere"


def _empty_holiday_name(document: dict[str, Any]) -> None:
    document["definition"]["holidays"][0]["name"] = ""


def _empty_version(document: dict[str, Any]) -> None:
    document["calendar_version"] = ""


def _early_close_repeated(document: dict[str, Any]) -> None:
    # 2025-11-28 listed twice: kept, the later entry would close the session at 12:00
    early_closes = document["definition"]["early_closes"]
    early_closes.insert(1, dict(early_closes[0], close="12:00"))


def _early_closes_out_of_order(document: dict[str, Any]) -> None:
    early_closes = document["definition"]["early_closes"]
    early_closes[0], early_closes[1] = early_closes[1], early_closes[0]


def _holiday_repeated(document: dict[str, Any]) -> None:
    holidays = document["definition"]["holidays"]
    holidays.insert(1, dict(holidays[0]))


def _holiday_after_the_coverage(document: dict[str, Any]) -> None:
    document["definition"]["holidays"].append({"date": "2029-01-02", "name": "Invented"})


def _early_close_at_the_open(document: dict[str, Any]) -> None:
    document["definition"]["early_closes"][0]["close"] = "09:30"


def _regular_close_at_the_open(document: dict[str, Any]) -> None:
    # no early close, so the rule that an early close ends before the regular close is not met
    document["definition"]["regular_session"]["close"] = "09:30"
    document["definition"]["early_closes"] = []


def _no_source(document: dict[str, Any]) -> None:
    document["sources"] = []


def _unknown_top_level_key(document: dict[str, Any]) -> None:
    document["notes"] = "invented"


def _basic_format_date(document: dict[str, Any]) -> None:
    document["definition"]["holidays"][0]["date"] = "20250901"


@pytest.mark.parametrize(
    ("edit", "named"),
    [
        (_holiday_on_a_saturday, "weekday"),
        (_holiday_before_the_coverage, "coverage"),
        (_holidays_out_of_order, "ascending"),
        (_holiday_and_early_close, "2025-11-27"),
        (_early_close_at_the_regular_close, "before the regular close"),
        (_early_close_before_the_open, "after the open"),
        (_loose_time_text, "HH:MM"),
        (_number_for_a_date, "YYYY-MM-DD"),
        (_coverage_reversed, "before its start"),
        (_unknown_definition_key, "unknown keys"),
        (_zone_the_package_lacks, "packaged tzdata"),
        (_empty_holiday_name, "name"),
        (_empty_version, "calendar_version"),
        (_early_close_repeated, "without repeats"),
        (_early_closes_out_of_order, "ascending"),
        (_holiday_repeated, "without repeats"),
        (_holiday_after_the_coverage, "outside the coverage"),
        (_early_close_at_the_open, "after the open"),
        (_regular_close_at_the_open, "regular close must be after the open"),
        (_no_source, "sources"),
        (_unknown_top_level_key, "unknown keys: notes"),
        (_basic_format_date, "YYYY-MM-DD"),
    ],
)
def test_a_calendar_that_breaks_a_rule_is_refused_even_with_a_matching_hash(
    edit: Callable[[dict[str, Any]], None], named: str
) -> None:
    document = _document()
    edit(document)
    _rehash(document)
    with pytest.raises(ContractError, match=named):
        calendar_from_document(document)


def test_a_coverage_of_one_day_is_a_calendar() -> None:
    # The refusal reads "the coverage ends on <end>, before its start <start>": an end equal to
    # its start is not before it, so one covered day is a calendar. Friday 2026-08-28 lies in
    # EDT (-04:00, module docstring): 09:30-16:00 local is 13:30-20:00Z.
    document = _document()
    document["definition"].update(
        coverage={"start": "2026-08-28", "end": "2026-08-28"}, holidays=[], early_closes=[]
    )
    _rehash(document)
    one_day = calendar_from_document(document)
    assert (one_day.coverage_start, one_day.coverage_end) == (date(2026, 8, 28), date(2026, 8, 28))
    [window] = session_windows(one_day, date(2026, 8, 28), date(2026, 8, 28))
    assert (window.session_date, window.open_at, window.close_at) == (
        date(2026, 8, 28),
        _utc(date(2026, 8, 28), 13, 30),
        _utc(date(2026, 8, 28), 20, 0),
    )


@pytest.mark.parametrize(
    ("listed", "day", "kind"),
    [
        ("holidays", date(2026, 8, 27), HOLIDAY),
        ("holidays", date(2026, 8, 28), HOLIDAY),
        ("early_closes", date(2026, 8, 27), EARLY_CLOSE),
        ("early_closes", date(2026, 8, 28), EARLY_CLOSE),
    ],
    ids=[
        "holiday-on-the-first-day",
        "holiday-on-the-last-day",
        "early-close-on-the-first-day",
        "early-close-on-the-last-day",
    ],
)
def test_a_day_listed_on_the_first_or_the_last_coverage_day_lies_inside_the_coverage(
    listed: str, day: date, kind: SessionKind
) -> None:
    # Module docstring of session_calendar: "holidays and early closes are ascending weekdays
    # inside the coverage"; the refusal reads "lies outside the coverage <start> to <end>". The
    # coverage is inclusive (its first and last day are answered by `market_session`), so a
    # listed day equal to either bound is inside. Coverage Thursday 2026-08-27 to Friday
    # 2026-08-28, both EDT (-04:00): the 09:30 open is 13:30Z, the 13:00 early close 17:00Z.
    entry = {"date": day.isoformat(), "name": "Invented"}
    if listed == "early_closes":
        entry["close"] = "13:00"
    document = _document()
    document["definition"].update(
        coverage={"start": "2026-08-27", "end": "2026-08-28"}, holidays=[], early_closes=[]
    )
    document["definition"][listed] = [entry]
    _rehash(document)
    session = market_session(calendar_from_document(document), day)
    assert session is not None and session.session_kind is kind
    assert (session.open_at, session.close_at) == (
        (None, None) if kind is HOLIDAY else (_utc(day, 13, 30), _utc(day, 17, 0))
    )


def test_a_definition_that_does_not_match_its_recorded_hash_is_refused() -> None:
    document = _document()
    document["definition"]["holidays"][0]["date"] = "2025-09-02"  # a Tuesday, valid otherwise
    with pytest.raises(ContractError, match="definition_hash"):
        calendar_from_document(document)


def test_the_calendar_and_tzdata_versions_are_inputs_of_the_run_manifest_hash() -> None:
    def manifest_hash(calendar_version: str, tzdata_release: str) -> str:
        return make_calculation_run_manifest(
            run_mode=RunMode.ORIGINAL,
            as_of=datetime(2026, 8, 28, 20, 5, tzinfo=UTC),
            dataset_manifest_hash="aa" * 32,
            setup_id="base_reclaim",
            setup_version="v1",
            setup_definition_hash="bb" * 32,
            code_revision="0123456789abcdef0123456789abcdef01234567",
            code_revision_dirty=False,
            dependency_lock_hash="cc" * 32,
            configuration_hash="dd" * 32,
            numeric_policy_version="decimal-v1",
            time_policy_version="utc-v1",
            calendar_version=calendar_version,
            tzdata_version=tzdata_release,
            canonical_output_contract_version=CANONICAL_OUTPUT_CONTRACT_VERSION,
        ).manifest_hash

    recorded = manifest_hash("nyse-v1", TZDATA_RELEASE)
    assert manifest_hash("nyse-v2", TZDATA_RELEASE) != recorded
    assert manifest_hash("nyse-v1", "2026d") != recorded


# --- the file boundary ----------------------------------------------------------------------


def test_the_calendar_file_fits_its_schema_and_loads_to_the_same_calendar(
    calendar: SessionCalendar,
) -> None:
    schema = json.loads((SCHEMA_DIR / "calendar.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert list(Draft202012Validator(schema).iter_errors(_document())) == []
    assert load_calendar_file(CALENDAR_FILE, schema_dir=SCHEMA_DIR) == calendar


def test_a_calendar_file_outside_its_schema_unreadable_or_without_schema_is_refused(
    tmp_path: Path,
) -> None:
    document = _document()
    document["definition"]["regular_session"]["open"] = 930  # a number, not HH:MM text
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(CalendarFileError, match="outside.json"):
        load_calendar_file(outside, schema_dir=SCHEMA_DIR)
    with pytest.raises(CalendarFileError, match="absent.json"):
        load_calendar_file(tmp_path / "absent.json", schema_dir=SCHEMA_DIR)
    tampered = _document()
    tampered["definition"]["holidays"][0]["date"] = "2025-09-02"  # fits the schema, not the hash
    changed = tmp_path / "changed.json"
    changed.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(CalendarFileError, match="definition_hash"):
        load_calendar_file(changed, schema_dir=SCHEMA_DIR)
    with pytest.raises(CalendarFileError, match="calendar.schema.json"):
        load_calendar_file(CALENDAR_FILE, schema_dir=tmp_path)


def test_a_calendar_schema_that_does_not_load_is_a_calendar_file_error_naming_it_once(
    tmp_path: Path,
) -> None:
    """The loader's error becomes a CalendarFileError carrying its message unchanged and caused
    by it; the schema's name occurring twice would mean a second prefix."""
    schema = tmp_path / "calendar.schema.json"
    schema.write_text('{"type": 12}', encoding="utf-8")
    with pytest.raises(CalendarFileError, match="calendar.schema.json") as raised:
        load_calendar_file(CALENDAR_FILE, schema_dir=tmp_path)
    assert isinstance(raised.value.__cause__, SchemaFileError)
    assert str(raised.value).count("calendar.schema.json") == 1
    assert str(raised.value) == (
        f"{schema}: cannot load the JSON schema: $.type: 12 is not valid under any of the given "
        "schemas"
    )


def test_a_calendar_file_that_repeats_a_key_is_refused(tmp_path: Path) -> None:
    # A second "holidays" key without Thanksgiving 2026, and the hash of that last-wins
    # definition: a JSON parser keeps the last key, so the list a reader sees first is not the
    # one evaluated. The schema cannot see a repeated key.
    text = CALENDAR_FILE.read_text(encoding="utf-8")
    document = _document()
    recorded_hash = document["definition_hash"]
    kept = [item for item in document["definition"]["holidays"] if item["date"] != "2026-11-26"]
    document["definition"]["holidays"] = kept
    _rehash(document)
    assert text.count('"early_closes": [') == 1 and text.count(recorded_hash) == 1
    repeated = text.replace(
        '"early_closes": [', f'"holidays": {json.dumps(kept)},\n    "early_closes": ['
    ).replace(recorded_hash, document["definition_hash"])
    path = tmp_path / "repeated.json"
    path.write_text(repeated, encoding="utf-8")
    with pytest.raises(CalendarFileError, match="repeated key 'holidays'"):
        load_calendar_file(path, schema_dir=SCHEMA_DIR)


# --- the session window: the session final by an instant, and the session after a date --------


@pytest.fixture(scope="module")
def two_weeks() -> SessionCalendar:
    """Two hand-written weeks around the 2027 change to daylight saving (Sunday 2027-03-14): a
    holiday on Thursday the 11th and a 13:00 close on Friday the 12th. A session is final at 20:15
    New York time, so 01:15Z the next day under EST (-05:00) and 00:15Z under EDT (-04:00)."""
    document: dict[str, Any] = {
        "calendar_version": "hand-window-v1",
        "title": "Two hand-written weeks",
        "description": "The session window's reference calendar.",
        "sources": [{"covers": "2027-03-08 to 2027-03-19", "url": "https://example.invalid/hand"}],
        "definition": {
            "exchange": "HAND",
            "time_zone": NEW_YORK,
            "coverage": {"start": "2027-03-08", "end": "2027-03-19"},
            "regular_session": {"open": "09:30", "close": "16:00"},
            "holidays": [{"date": "2027-03-11", "name": "hand holiday"}],
            "early_closes": [{"date": "2027-03-12", "close": "13:00", "name": "hand early close"}],
        },
        "definition_hash": "",
    }
    _rehash(document)
    return calendar_from_document(document)


@pytest.mark.parametrize(
    ("now", "final"),
    [
        (_utc(date(2027, 3, 9), 1, 15), date(2027, 3, 8)),  # Monday 20:15 EST, final at once
        (_utc(date(2027, 3, 11), 12), date(2027, 3, 10)),  # the holiday's morning
        (_utc(date(2027, 3, 12), 12), date(2027, 3, 10)),  # Friday 07:00 EST, past the holiday
        (_utc(date(2027, 3, 13), 1, 15), date(2027, 3, 12)),  # the 13:00 close, final at 20:15
        (_utc(date(2027, 3, 15), 11), date(2027, 3, 12)),  # Monday 07:00 EDT, after the change
        (_utc(date(2027, 3, 16), 0, 15), date(2027, 3, 15)),  # Monday 20:15 EDT
        (_utc(date(2027, 3, 16), 0, 14), date(2027, 3, 12)),  # a minute before it
    ],
)
def test_the_final_session_is_the_last_one_past_20_15_new_york_time(
    two_weeks: SessionCalendar, now: datetime, final: date
) -> None:
    assert final_session(two_weeks, now) == final


def test_before_the_first_final_session_of_the_coverage_none_is_guessed(
    two_weeks: SessionCalendar,
) -> None:
    with pytest.raises(ContractError, match="outside the coverage"):
        final_session(two_weeks, datetime(2027, 3, 9, 1, 14, 59, tzinfo=UTC))


def test_the_next_session_skips_a_holiday_and_a_weekend_and_is_never_guessed(
    two_weeks: SessionCalendar,
) -> None:
    assert next_session(two_weeks, date(2027, 3, 10)) == date(2027, 3, 12)
    assert next_session(two_weeks, date(2027, 3, 12)) == date(2027, 3, 15)
    with pytest.raises(ContractError, match="outside the coverage"):
        next_session(two_weeks, date(2027, 3, 19))
