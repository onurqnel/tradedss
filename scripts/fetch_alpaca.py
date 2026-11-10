"""The owner-run evening fetch from Alpaca and Cboe; no agent ever runs it.

Reads the key pair from this process's environment only, in a shell that never starts Claude Code
(docs/development.md "Fetching real data"); neither value is printed, logged or written. INPUT_DIR
holds the owner's files: `instruments.csv`, `identifier_history.csv`, `sector_membership.csv`,
`index_membership.csv`, `note.md`, `claim.json` and `config.json` (the `sectors` with their proxy,
`benchmark`, `index`, `volatility` and the note's `language`); they are checked before the first
request. The daily bars of every instrument but the volatility one come from Alpaca on three
bases, that one's from Cboe's VIX file, the splits and cash dividends from Alpaca. The dataset is
written to `.local/alpaca/<fetch instant>/`, a new `dataset_version` per fetch, and then each
response is archived under SWING_RAW_DIR (default `.local/raw`); `fetch` also returns the hashes it
archived, which a publish copies. Any failure exits non-zero with no dataset written.

Usage: uv run --frozen --offline python scripts/fetch_alpaca.py INPUT_DIR
"""

import argparse
import json
import os
import shutil
import sys
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Final, final
from zoneinfo import ZoneInfo

from swing.calculation.contracts import ContractError, make_source_record, sha256_hex
from swing.calculation.session_calendar import (
    SessionCalendar,
    closed_not_final,
    final_session,
    market_session,
    next_session,
    session_windows,
)
from swing.calculation.timebase import TimePolicyError, local_instant, packaged_zone, to_utc_instant
from swing.calculation.types import IdentifierHistory, InputKind, PriceBasis, SectorMembership
from swing.cli import DEFAULT_RAW_DIR, RAW_DIR_VARIABLE
from swing.infrastructure.archive import RawArchive, RawArchiveError
from swing.infrastructure.calendars import CalendarFileError, load_calendar_file
from swing.ingestion import alpaca
from swing.ingestion.dataset_writer import (
    BarFileContent,
    Cutoff,
    DataOnlyContent,
    DatasetContent,
    DatasetWriteError,
    InputContent,
    InstrumentNote,
    ReceiptRule,
    TextSlice,
    write_dataset,
)
from swing.ingestion.market_data import (
    CORPORATE_ACTION_COLUMNS,
    SESSION_COLUMNS,
    BarFileError,
    BarRow,
    csv_bytes,
    instant_text,
    parse_identifier_history_file,
    parse_index_membership_file,
    parse_instrument_file,
    parse_sector_membership_file,
)
from swing.ingestion.text import CLAIM_SCHEMA_FILE_NAME, load_claim_schema, validate_claim_payload
from swing.runs import printable_text

ROOT: Final = Path(__file__).resolve().parents[1]
SCHEMA_DIR: Final = ROOT / "schemas"
CALENDAR: Final = ROOT / "calendars" / "nyse-v1.json"
KEY_VARIABLES: Final = ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY")
OUTPUT_ROOT: Final = Path(".local/alpaca")
DATASET_ID: Final = "owner-evening"
GENERATOR_VERSION: Final = "fetch-alpaca-v1"
# the owner's reference files, written under `instruments/` as in `fixtures/leader_reclaim/`
REFERENCE_FILES: Final = {
    "instruments.csv": InputKind.INSTRUMENT_FILE,
    "identifier_history.csv": InputKind.IDENTIFIER_HISTORY_FILE,
    "sector_membership.csv": InputKind.SECTOR_MEMBERSHIP_FILE,
    "index_membership.csv": InputKind.INDEX_MEMBERSHIP_FILE,
}
INPUT_FILES: Final = (*REFERENCE_FILES, "note.md", "claim.json", "config.json")
# Alpaca's `adjustment` per price basis; `split,dividend` is total return, matched by the owner's
# hand check of 332 dividend factors
ADJUSTMENTS: Final = {
    PriceBasis.RAW: "raw",
    PriceBasis.SPLIT_ADJUSTED: "split",
    PriceBasis.TOTAL_RETURN: "split,dividend",
}
# the claim schema's `$id`, as the fixture generators record it on the extraction run
CLAIM_SCHEMA_ID: Final = "urn:swing-trade:schema:extracted-raw-data:v1"
# The rights of the leader_reclaim fixture's owner-note source, under an id of its own: a source
# row is compared when it is loaded again, and the fixtures' `owner-notes` and `lr-owner-notes`
# carry other texts. For the same reason every instant of the text slice comes from the owner's
# claim, never from the fetch's clock.
OWNER_NOTES: Final = make_source_record(
    source_id="owner-evening-notes",
    platform="owner_note",
    platform_user_id="owner",
    display_name="Owner notes",
    rights_collection=True,
    rights_model_transmission=False,
    rights_storage=True,
    rights_display=True,
    rights_note="Original notes by the owner: collection, storage and display permitted; no model "
    "transmission while no model is called (design 04, step 1).",
    rights_decided_at=datetime(2026, 10, 16, tzinfo=UTC),
)
# what the fetch reports as its exit 1, nothing written; a missing key variable, or a key value
# `key_headers` refuses, is its exit 2
FAILURES: Final = (
    alpaca.FetchError,
    BarFileError,
    CalendarFileError,
    ContractError,
    DatasetWriteError,
    RawArchiveError,
    TimePolicyError,
    OSError,
    KeyError,
    ValueError,
)


@final
@dataclass(frozen=True, slots=True)
class Fetched:
    """What the fetch wrote: the dataset directory, its session `d` and the session after it,
    its session and response counts, the summary lines and every hash it archived."""

    dataset: Path
    d: date
    next_session: date
    sessions: int
    responses: int
    lines: tuple[str, ...]
    stored: frozenset[str]


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] = os.environ,
    transport: urllib.request.BaseHandler | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    output_root: Path = OUTPUT_ROOT,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", type=Path, help="the owner's reference files, note, claim, config")
    arguments = parser.parse_args(argv)
    missing = [name for name in KEY_VARIABLES if not environ.get(name)]
    if missing:
        print(f"fetch_alpaca: set {' and '.join(missing)} for this command", file=sys.stderr)
        return 2
    try:
        headers = key_headers(environ)
    except alpaca.FetchError as error:
        print(f"fetch_alpaca: {error}; set it again for this command", file=sys.stderr)
        return 2
    try:
        fetched = fetch(
            arguments.input,
            headers=headers,
            opener=alpaca.data_opener(transport),
            clock=clock,
            output_root=output_root,
            raw_dir=Path(environ.get(RAW_DIR_VARIABLE) or DEFAULT_RAW_DIR),
        )
    except FAILURES as error:
        text = printable_text(f"{type(error).__name__}: {error}")
        print(f"fetch_alpaca: {text}; no dataset was written", file=sys.stderr)
        return 1
    for line in fetched.lines:
        print(printable_text(line))
    return 0


def key_headers(environ: Mapping[str, str]) -> dict[str, str]:
    """The key pair as Alpaca's request headers. A value holding whitespace or a control
    character is refused by its variable's name: no key holds one, and an error text quotes it in
    a form no cut of the whole value matches, as `http.client` quotes a newline and a server may
    escape a tab."""
    for name in KEY_VARIABLES:
        if any(character.isspace() or not character.isprintable() for character in environ[name]):
            raise alpaca.FetchError(f"{name} holds whitespace or a control character")
    return {
        "APCA-API-KEY-ID": environ["APCA_API_KEY_ID"],
        "APCA-API-SECRET-KEY": environ["APCA_API_SECRET_KEY"],
    }


def fetch(
    input_dir: Path,
    *,
    headers: Mapping[str, str],
    opener: urllib.request.OpenerDirector,
    clock: Callable[[], datetime],
    output_root: Path,
    raw_dir: Path,
) -> Fetched:
    """Check the owner's files, fetch, convert, write the dataset and archive the responses; the
    summary lines and the archived hashes."""
    started = to_utc_instant(clock())
    owner = {name: (input_dir / name).read_bytes() for name in INPUT_FILES}
    read_at = to_utc_instant(clock())
    instruments = parse_instrument_file(owner["instruments.csv"])
    config = _config(owner["config.json"], {row.instrument_id for row in instruments})
    history = parse_identifier_history_file(owner["identifier_history.csv"])
    in_force: dict[str, set[str]] = {}
    for membership in parse_sector_membership_file(owner["sector_membership.csv"]):
        if _in_force(membership, started):
            in_force.setdefault(membership.instrument_id, set()).add(membership.sector)
    # the engine reads two sectors in force as no sector, and so does the manifest's note
    sectors = {key: next(iter(named)) for key, named in in_force.items() if len(named) == 1}
    parse_index_membership_file(owner["index_membership.csv"])
    claim = validate_claim_payload(
        json.loads(owner["claim.json"]),
        validator=load_claim_schema(SCHEMA_DIR / CLAIM_SCHEMA_FILE_NAME),
        source_text=owner["note.md"].decode("utf-8"),
    )
    calendar = load_calendar_file(CALENDAR, schema_dir=SCHEMA_DIR)
    zone = packaged_zone(calendar.time_zone)
    d = final_session(calendar, started)
    next_day = next_session(calendar, d)
    final_at = closed_not_final(calendar, started)
    if final_at is not None:
        raise alpaca.FetchError(
            f"{next_day} closed, but its bar is final only at {instant_text(final_at)}; fetched "
            f"now, the dataset would end at {d}, the session before the one a run scans"
        )
    windows = session_windows(calendar, calendar.coverage_start, d)
    sessions = {window.session_date: window for window in windows}
    volatility = str(config["volatility"])
    symbols = {
        instrument.instrument_id: _symbol(instrument.instrument_id, history, started)
        for instrument in instruments
        if instrument.instrument_id != volatility
    }
    by_symbol = {symbol: instrument_id for instrument_id, symbol in symbols.items()}
    if len(by_symbol) != len(symbols):
        raise alpaca.FetchError("identifier_history.csv: two instruments share one symbol")
    requested = sorted(symbols.values())
    version = started.strftime("%Y%m%dT%H%M%S.%fZ")
    target = output_root / version
    if target.exists():
        raise alpaca.FetchError(f"{target} exists; a fetch writes a new dataset_version")

    responses: list[alpaca.Response] = []
    rows: list[BarRow] = []
    outside = 0
    for basis, adjustment in ADJUSTMENTS.items():
        pages = alpaca.daily_bars(
            opener,
            requested,
            adjustment,
            start=local_instant(windows[0].session_date, time(0), zone),
            end=local_instant(d, alpaca.EXTENDED_CLOSE, zone),
            headers=headers,
            clock=clock,
        )
        found, skipped = alpaca.bar_rows(
            pages, basis=basis, instrument_ids=by_symbol, sessions=sessions, zone=zone
        )
        responses += pages
        rows += found
        outside += skipped
    action_pages = alpaca.corporate_actions(
        opener,
        requested,
        start=windows[0].session_date,
        end=next_day,
        headers=headers,
        clock=clock,
    )
    actions = alpaca.corporate_action_rows(action_pages, instrument_ids=by_symbol, zone=zone)
    responses += action_pages
    vix = alpaca.get(opener, alpaca.VIX_URL, headers={}, clock=clock)
    rows += alpaca.vix_rows(vix, instrument_id=volatility, sessions=sessions)
    responses.append(vix)

    files: dict[tuple[str, PriceBasis], list[BarRow]] = {}
    for row in rows:
        files.setdefault((row.instrument_id, PriceBasis(row.price_basis)), []).append(row)
    if not rows:
        raise alpaca.FetchError("no response carried a bar of a listed session")
    last = max(read_at, *(response.received_at for response in responses))
    # a run takes its session from the dataset's as_of, `last`: a close passed during the fetch
    # makes that a session after `d`, one the dataset lacks
    # ponytail: a fetch running past that session's final instant (over four hours) is not
    # caught; compare next_day's close with `last` if a fetch ever runs that long
    final_at = closed_not_final(calendar, last)
    if final_at is not None:
        raise alpaca.FetchError(
            f"{next_day} closed while the fetch ran, and its bar is final only at "
            f"{instant_text(final_at)}; written now, the dataset would end at {d}, the session "
            f"before the one a run at its suggested_as_of {instant_text(last)} scans"
        )
    offset = min(row.received_at - row.interval_end for row in rows) // timedelta(seconds=1)
    content = DatasetContent(
        dataset_id=DATASET_ID,
        dataset_version=version,
        feed=alpaca.FEED,
        coverage_start=windows[0].session_date,
        coverage_end=next_day,
        instrument_ids=tuple(instrument.instrument_id for instrument in instruments),
        inputs=(
            *(
                InputContent(
                    kind, f"instruments/{name}", owner[name], read_at, read_at, "the owner's file"
                )
                for name, kind in REFERENCE_FILES.items()
            ),
            *(
                BarFileContent(
                    f"bars/daily/{instrument_id}.{basis}.csv",
                    tuple(sorted(found, key=lambda row: row.interval_start)),
                    f"daily bars of {instrument_id} on the {basis} basis",
                )
                for (instrument_id, basis), found in sorted(files.items())
            ),
            InputContent(
                InputKind.NOTE,
                "text/note.md",
                owner["note.md"],
                read_at,
                read_at,
                "the owner's note; zero weight",
            ),
            InputContent(
                InputKind.CLAIM,
                "text/note.claim.json",
                owner["claim.json"],
                read_at,
                read_at,
                "the owner's prepared claim (extractor_type=fixture on the run)",
            ),
        ),
        sessions=DataOnlyContent(
            "sessions.csv",
            _sessions_csv(calendar, windows[0].session_date, next_day, zone),
            "The nyse-v1 sessions of the coverage; not loaded, the run derives them itself.",
        ),
        corporate_actions=DataOnlyContent(
            "corporate_actions.csv",
            csv_bytes(CORPORATE_ACTION_COLUMNS, actions),
            "Alpaca's splits and cash dividends, known when their response was received; the "
            "announced date is the earlier of the ex-date and the fetch date.",
        ),
        other_data_only=(
            DataOnlyContent(
                "responses.csv",
                csv_bytes(
                    ("url", "sha256", "x_request_id", "received_at"),
                    [
                        (
                            response.url,
                            sha256_hex(response.body),
                            response.request_id or "",
                            instant_text(response.received_at),
                        )
                        for response in responses
                    ],
                ),
                "Every response of the fetch, archived by its sha256 under SWING_RAW_DIR.",
            ),
        ),
        later_revisions=(),
        generator_script="scripts/fetch_alpaca.py",
        generator_version=GENERATOR_VERSION,
        receipt_rule=ReceiptRule(
            offset,
            offset,
            "Real receipt: each row is received and ready at the instant its response was read "
            "(Alpaca's pages, Cboe's file), a file at its last row's; the seconds are the "
            "minimum observed after a session close. Nothing is backdated.",
        ),
        cutoff=Cutoff(d, last, next_day, last),
        sector_proxies={str(sector): str(proxy) for sector, proxy in config["sectors"].items()},
        benchmark=str(config["benchmark"]),
        index_instrument_id=str(config["index"]),
        volatility_instrument_id=volatility,
        instruments={
            instrument.instrument_id: InstrumentNote(
                symbols.get(instrument.instrument_id, "VIX (Cboe)"),
                instrument.instrument_type,
                sectors.get(instrument.instrument_id),
                _role(instrument.instrument_id, config),
                "Cboe VIX_History.csv on three equal bases, volume 0"
                if instrument.instrument_id == volatility
                else "Alpaca daily bars, feed=sip",
            )
            for instrument in instruments
        },
        text=TextSlice(
            source=OWNER_NOTES,
            content_revision_id=claim.source_revision_id,
            platform_content_id=claim.source_revision_id,
            language=str(config["language"]),
            published_at=claim.published_at,
            edited_at=None,
            received_at=claim.received_at,
            ready_at=claim.received_at,
            retention_until=None,
            extraction_run_id=claim.extraction_run_id,
            schema_version=CLAIM_SCHEMA_ID,
            started_at=claim.received_at,
            finished_at=claim.received_at,
        ),
    )
    write_dataset(target, content, schema_dir=SCHEMA_DIR)
    try:
        archive = RawArchive(raw_dir)
        for response in responses:
            archive.store(response.body)
    except BaseException:
        # a dataset whose responses are not archived is not written: the owner runs it again
        shutil.rmtree(target, ignore_errors=True)
        raise
    lines = _summary(target, content, files, len(windows), outside, symbols, volatility)
    return Fetched(target, d, next_day, len(windows), len(responses), tuple(lines), archive.stored)


def _config(data: bytes, instrument_ids: set[str]) -> dict[str, Any]:
    """`config.json`: four instrument ids of the instrument file, the sector proxies and the
    note's language."""
    config = json.loads(data)
    names = ("benchmark", "index", "volatility", "language")
    if (
        not isinstance(config, dict)
        or not all(isinstance(config.get(name), str) and config[name] for name in names)
        or not isinstance(config.get("sectors"), dict)
        or not config["sectors"]
        or not all(isinstance(v, str) for v in config["sectors"].values())
    ):
        raise alpaca.FetchError(
            "config.json: needs benchmark, index, volatility and language as text and sectors as "
            "an object of sector to proxy id"
        )
    named = {config[name] for name in names[:3]} | set(config["sectors"].values())
    unknown = sorted(named - instrument_ids)
    if unknown:
        raise alpaca.FetchError(f"config.json: {', '.join(unknown)} not in instruments.csv")
    return config


def _in_force(row: IdentifierHistory | SectorMembership, at: datetime) -> bool:
    """Known at `at` and valid then, on `[valid_from, valid_to)`."""
    return (
        row.known_at <= at and row.valid_from <= at and (row.valid_to is None or at < row.valid_to)
    )


def _symbol(instrument_id: str, history: Sequence[IdentifierHistory], at: datetime) -> str:
    bindings = [
        row.symbol for row in history if row.instrument_id == instrument_id and _in_force(row, at)
    ]
    if len(bindings) != 1:
        raise alpaca.FetchError(
            f"identifier_history.csv: {instrument_id} has {len(bindings)} symbols valid and known "
            f"at {at.isoformat()}, not one"
        )
    return bindings[0]


def _role(instrument_id: str, config: Mapping[str, Any]) -> str:
    roles = [
        f"proxy of sector {sector}"
        for sector, proxy in config["sectors"].items()
        if proxy == instrument_id
    ]
    for key, role in (
        ("benchmark", "benchmark"),
        ("index", "market index"),
        ("volatility", "volatility index"),
    ):
        if config[key] == instrument_id:
            roles.append(role)
    return "; ".join(roles) or "stock"


def _sessions_csv(calendar: SessionCalendar, start: date, end: date, zone: ZoneInfo) -> bytes:
    rows = []
    for window in session_windows(calendar, start, end):
        session = market_session(calendar, window.session_date)
        assert session is not None
        offset = window.open_at.astimezone(zone).strftime("%z")
        rows.append(
            (
                window.session_date.isoformat(),
                str(session.session_kind),
                instant_text(window.open_at),
                instant_text(window.close_at),
                f"{offset[:3]}:{offset[3:]}",
            )
        )
    return csv_bytes(SESSION_COLUMNS, rows)


def _summary(
    target: Path,
    content: DatasetContent,
    files: Mapping[tuple[str, PriceBasis], list[BarRow]],
    session_count: int,
    outside: int,
    symbols: Mapping[str, str],
    volatility: str,
) -> list[str]:
    """What was written and what is missing: absent instruments and sessions, bars left out."""
    cutoff = content.cutoff
    lines = [
        f"wrote {target} (dataset {content.dataset_id} {content.dataset_version}, feed "
        f"{content.feed})",
        f"d = {cutoff.session_date}, next session {cutoff.next_session_date}, suggested_as_of "
        f"{instant_text(cutoff.suggested_as_of)}",
    ]
    for instrument_id in content.instrument_ids:
        source = "Cboe" if instrument_id == volatility else symbols[instrument_id]
        counts = [len(files.get((instrument_id, basis), [])) for basis in ADJUSTMENTS]
        if not any(counts):
            lines.append(f"absent: {instrument_id} ({source}) has no bar on any basis")
        elif min(counts) < session_count:
            missing = ", ".join(
                f"{basis} {session_count - count}"
                for basis, count in zip(ADJUSTMENTS, counts, strict=True)
            )
            lines.append(
                f"absent sessions: {instrument_id} ({source}) {missing} of {session_count}"
            )
    if outside:
        lines.append(f"left out: {outside} bars on no listed session up to {cutoff.session_date}")
    lines.append(f"next: make evening EVENING={target / 'manifest.json'}")
    return lines


if __name__ == "__main__":
    sys.exit(main())
