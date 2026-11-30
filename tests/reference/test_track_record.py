"""The track record: entries chained by hash, their store and `swing track verify`.

Every entry and result document here is hand-written canonical JSON, written with `printf '%s'`
and hashed with `sha256sum` (2026-11-29); each `previous_entry_hash` inside an entry is the
`sha256sum` of the entry before it, never a value the code under test produced. Sessions are
`calendars/nyse-v1.json`'s: 2026-01-09 is a Friday, 2026-01-19 a holiday. The outcomes are hand
trades of `momentum_breakout`'s rules: `inst-a` signalled on 2026-01-09 at trigger 10 and stop
9, entered at 10 on 2026-01-12 (pending: its sale session is the third) and stopped at 9 on
2026-01-13, the result (9 - 10) / (10 - 9) = -1.
"""

import gzip
import hashlib
import json
import os
import threading
import time
from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT
from psycopg import Connection
from test_evening_store import JOB_TOKEN, PROJECT_URL, PUBLISHABLE_KEY, _FakeStorage

from swing.calculation.contracts import ContractError
from swing.calculation.track import FollowedSignal, build_entry, followed_signals
from swing.calculation.trade import (
    EntrySession,
    EntryStatus,
    Signal,
    TradeExit,
    TradeOutcome,
    TradeStatus,
)
from swing.cli import main
from swing.infrastructure.database import StoredRecordConflict, connect
from swing.infrastructure.migrations import apply_migrations, discover_migrations
from swing.infrastructure.settings import DatabaseSettings
from swing.infrastructure.supabase import StorageError, SupabaseStorage
from swing.infrastructure.track import BucketTrack, DatabaseTrack

CALENDAR = str(ROOT / "calendars" / "nyse-v1.json")
SCHEMAS = str(ROOT / "schemas")
SETUP = "momentum_breakout"
DEFINITION = "d1" * 32

# minimal canonical-output-v3 results: what the builder reads of a stored run
R1 = (
    b'{"canonical_output_contract_version":"canonical-output-v3","snapshot":{"session_date":'
    b'"2026-01-09","setup_definition_hash":"d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1'
    b'd1d1d1d1d1d1d1","setup_id":"momentum_breakout","setup_version":"v1","watchlist":[{"inst'
    b'rument_id":"inst-a","rank":1,"setup":{"pivot":"10.00000000","stop":"9.00000000"}}]}}'
)
R2 = (
    b'{"canonical_output_contract_version":"canonical-output-v3","snapshot":{"session_date":'
    b'"2026-01-12","setup_definition_hash":"d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1'
    b'd1d1d1d1d1d1d1","setup_id":"momentum_breakout","setup_version":"v1","watchlist":[]}}'
)
R3 = (
    b'{"canonical_output_contract_version":"canonical-output-v3","snapshot":{"session_date":'
    b'"2026-01-13","setup_definition_hash":"d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1'
    b'd1d1d1d1d1d1d1","setup_id":"momentum_breakout","setup_version":"v1","watchlist":[{"inst'
    b'rument_id":"inst-b","rank":1,"setup":{"pivot":"20.00000000","stop":"19.00000000"}}]}}'
)
R1_SHA256 = "e981fbf21515e11fc34939785efa26c748d9097039a3965563f6bce8f0238906"
R2_SHA256 = "d0ac315cb184f2e393343473bb3596fd45e4f5d16f6f78030b9748fb3c3eaaf2"
R3_SHA256 = "3905f5cbc7cfbcd3f1fe4debcf04b5665440101c884b52a03d4e93f50a3a34be"

# e1: inst-a's signal, the first entry; e2: no signal, inst-a pending; e3: inst-b's signal,
# inst-a closed at -1, stated once
E1 = (
    b'{"outcomes":[],"previous_entry_hash":null,"result_hash":"e981fbf21515e11fc34939785efa2'
    b'6c748d9097039a3965563f6bce8f0238906","session_date":"2026-01-09","setup_definition_hash'
    b'":"d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1","setup_id":"moment'
    b'um_breakout","setup_version":"v1","signals":[{"instrument_id":"inst-a","rank":1,"stop":'
    b'"9.00000000","trigger":"10.00000000"}],"track_record_version":"track-record-v1"}'
)
E2 = (
    b'{"outcomes":[{"entry_price":"10.00000000","exits":[],"result":null,"signal":{"instrume'
    b'nt_id":"inst-a","rank":1,"session_date":"2026-01-09","setup_version":"v1","stop":"9.000'
    b'00000","trigger":"10.00000000"},"status":"pending"}],"previous_entry_hash":"8d7888e15e9'
    b'e61f5409adb31dced53ccddff3c5d51cb8493751f50898e3ac880","result_hash":"d0ac315cb184f2e39'
    b'3343473bb3596fd45e4f5d16f6f78030b9748fb3c3eaaf2","session_date":"2026-01-12","setup_def'
    b'inition_hash":"d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1","setup'
    b'_id":"momentum_breakout","setup_version":"v1","signals":[],"track_record_version":"trac'
    b'k-record-v1"}'
)
E3 = (
    b'{"outcomes":[{"entry_price":"10.00000000","exits":[{"fraction":"1.00000000","price":"9.'
    b'00000000","session_date":"2026-01-13"}],"result":"-1.00000000","signal":{"instrument_id'
    b'":"inst-a","rank":1,"session_date":"2026-01-09","setup_version":"v1","stop":"9.00000000'
    b'","trigger":"10.00000000"},"status":"closed"}],"previous_entry_hash":"97c298d5edbdbd618'
    b'6979efed80f2d9f6472661274123366d8a3eb080a4b41e7","result_hash":"3905f5cbc7cfbcd3f1fe4de'
    b'bcf04b5665440101c884b52a03d4e93f50a3a34be","session_date":"2026-01-13","setup_definitio'
    b'n_hash":"d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1","setup_id":"'
    b'momentum_breakout","setup_version":"v1","signals":[{"instrument_id":"inst-b","rank":1,"'
    b'stop":"19.00000000","trigger":"20.00000000"}],"track_record_version":"track-record-v1"}'
)
E1_SHA256 = "8d7888e15e9e61f5409adb31dced53ccddff3c5d51cb8493751f50898e3ac880"
E2_SHA256 = "97c298d5edbdbd6186979efed80f2d9f6472661274123366d8a3eb080a4b41e7"
E3_SHA256 = "9b6fd1bc46da356086a948fd4c801d8e9d087e9ee56487a34fd9c04718d027e8"

_HEAD = b'{"outcomes":'
_TAIL = (
    b',"result_hash":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","session_d'
    b'ate":"%s","setup_definition_hash":"d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1d1'
    b'd1d1d1d1d1d1","setup_id":"momentum_breakout","setup_version":"%s","signals":[],"track_re'
    b'cord_version":"track-record-v1"}'
)
_PENDING = (
    b'[{"entry_price":"10.00000000","exits":[],"result":null,"signal":{"instrument_id":"inst-a'
    b'","rank":1,"session_date":"2026-01-09","setup_version":"v1","stop":"9.00000000","trigger'
    b'":"10.00000000"},"status":"pending"}]'
)
_CLOSED = (
    b'[{"entry_price":"10.00000000","exits":[{"fraction":"1.00000000","price":"9.00000000","se'
    b'ssion_date":"2026-01-13"}],"result":"-1.00000000","signal":{"instrument_id":"inst-a","ra'
    b'nk":1,"session_date":"2026-01-09","setup_version":"v1","stop":"9.00000000","trigger":"10'
    b'.00000000"},"status":"closed"}]'
)


def _entry(session: str, version: str, previous: str | None, outcomes: bytes = b"[]") -> bytes:
    """A signal-free entry as the shell's printf wrote it: the same byte pieces, in key order."""
    link = b"null" if previous is None else b'"%s"' % previous.encode()
    return (
        _HEAD
        + outcomes
        + b',"previous_entry_hash":'
        + link
        + _TAIL % (session.encode(), version.encode())
    )


# case 4: the calendar's sessions 2026-01-15, 16, 20 and 21 (19 is a holiday), none on the 20th
F1 = _entry("2026-01-15", "v1", None)
F2 = _entry("2026-01-16", "v1", "dc3313940b09dd9459af079ceed9b9480d3975e0c13193ca42519531d3fc0fda")
F4 = _entry("2026-01-21", "v1", "2f492333ea5483eeab51e509954c2fd1fcb584872fd394f5f0c280f460ad2cf2")
# case 9: v2 entries on e1's chain, and one v2 entry naming none
G2 = _entry("2026-01-12", "v2", E1_SHA256, _PENDING)
G3 = _entry(
    "2026-01-13", "v2", "49b2fe0153d8cdb375a98f12a25cc5926047edfea6290b86423e6bacc2a6d0d7", _CLOSED
)
G2X = _entry("2026-01-12", "v2", None, _PENDING)
# two versions on one evening, in their names' text order: v10 before v2
HV10 = _entry("2026-01-12", "v10", E1_SHA256, _PENDING)
HV2 = _entry(
    "2026-01-12", "v2", "25a1b29be4480b8a203fc525e87437885596f2c168f47f5a504d26ded00e8fec", _PENDING
)
# a fork: an entry on 2026-01-13 naming e1, which e2 names too
X3 = _entry("2026-01-13", "v1", E1_SHA256)
# after e1: inst-a's pending outcome left out, and stated at trigger 10.5; after g3: inst-a's
# closed outcome stated again
D2 = _entry("2026-01-12", "v1", E1_SHA256)
L2 = _entry(
    "2026-01-12",
    "v1",
    E1_SHA256,
    _PENDING.replace(b'"trigger":"10.00000000"', b'"trigger":"10.50000000"'),
)
G4 = _entry(
    "2026-01-14", "v2", "eb7567d693b6113c5347f8c9072fffc8ba225f8032f8c07199a976b43e1fd191", _CLOSED
)
HAND_SHA256 = {
    F1: "dc3313940b09dd9459af079ceed9b9480d3975e0c13193ca42519531d3fc0fda",
    F2: "2f492333ea5483eeab51e509954c2fd1fcb584872fd394f5f0c280f460ad2cf2",
    F4: "957b96559d042cebe2082aa2eed207a78109bcafbcdc2b94043f057ac8fea752",
    G2: "49b2fe0153d8cdb375a98f12a25cc5926047edfea6290b86423e6bacc2a6d0d7",
    G3: "eb7567d693b6113c5347f8c9072fffc8ba225f8032f8c07199a976b43e1fd191",
    G2X: "ab3557cee3479ad389e8f53b76407342392575e4a333fbe78a72bb09f52bdc84",
    HV10: "25a1b29be4480b8a203fc525e87437885596f2c168f47f5a504d26ded00e8fec",
    HV2: "87cb41fd79be09b1c2b5520fcab0967b4e8657a612d2cc97217652ce31a2f325",
    X3: "346aef60c8166f654c4672b10c12c539ebfb600d776ec6d083e3716b323fc0ed",
    D2: "c99a394b2ba651ac5fbfbefcd5288666c2491cc07eedbc501d37706572ec7160",
    L2: "403a684225a57ab7edae0723e972d649520ed477d07eeccefcbfb42f7aac4733",
    G4: "dc9341a72b66e0b1c27dce898a23d029366c1250cad7987732b7b227bcc4e098",
}
# e2 with one byte changed: its outcome's entry price 10 read as 11, still canonical JSON
E2_CHANGED = E2.replace(b'"entry_price":"10.00000000"', b'"entry_price":"11.00000000"', 1)

CASE_1_LINE = (
    "momentum_breakout: entries=3 first=2026-01-09 last=2026-01-13 gaps=0 signals=2 "
    "not_triggered=0 open=0 closed=1 pending=0 unknown=0 unstated=1 stamped=0 unstamped=3"
)
# what no printed line may hold: the entries' instruments and prices
PRIVATE = (
    "inst-a",
    "inst-b",
    "inst-q",
    "10.00000000",
    "11.00000000",
    "9.00000000",
    "20.00000000",
    "19.00000000",
    "1.00000000",
    "10.0",
)

A_SIGNAL = Signal(date(2026, 1, 9), 1, "inst-a", Decimal("10.00000000"), Decimal("9.00000000"))
B_SIGNAL = Signal(date(2026, 1, 13), 1, "inst-b", Decimal("20.00000000"), Decimal("19.00000000"))
A_ENTERED = EntrySession(
    A_SIGNAL,
    date(2026, 1, 12),
    EntryStatus.ENTERED,
    entry_price=Decimal("10.00000000"),
    risk=Decimal("1.00000000"),
)
A_PENDING = TradeOutcome(A_ENTERED, TradeStatus.PENDING)
A_CLOSED = TradeOutcome(
    A_ENTERED,
    TradeStatus.CLOSED,
    (TradeExit(date(2026, 1, 13), Decimal("1.00000000"), Decimal("9.00000000")),),
    Decimal("-1.00000000"),
)


def _result(data: bytes) -> Mapping[str, Any]:
    document: Mapping[str, Any] = json.loads(data)
    return document


def _verify(
    directory: Path, files: Mapping[str, bytes], capsys: pytest.CaptureFixture[str]
) -> tuple[int, str]:
    directory.mkdir()
    for name, data in files.items():
        (directory / name).write_bytes(data)
    code = main(
        [
            "track",
            "verify",
            "--setup-id",
            SETUP,
            "--dir",
            str(directory),
            "--calendar",
            CALENDAR,
            "--schema-dir",
            SCHEMAS,
        ]
    )
    printed = capsys.readouterr()
    return code, printed.out + printed.err


def test_the_hand_bytes_hash_to_their_sha256sum() -> None:
    for data, expected in (
        (R1, R1_SHA256),
        (R2, R2_SHA256),
        (R3, R3_SHA256),
        (E1, E1_SHA256),
        (E2, E2_SHA256),
        (E3, E3_SHA256),
        *HAND_SHA256.items(),
    ):
        assert hashlib.sha256(data).hexdigest() == expected


def test_case_1_a_chain_of_three_verifies(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, printed = _verify(tmp_path / "d", {"e1.json": E1, "e2.json": E2, "e3.json": E3}, capsys)
    assert (code, printed) == (0, CASE_1_LINE + "\n")


def test_case_2_one_changed_byte_of_e2_names_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = {"e1.json": E1, "e2.json": E2_CHANGED, "e3.json": E3}
    code, printed = _verify(tmp_path / "d", files, capsys)
    assert (code, printed) == (
        1,
        "momentum_breakout 2026-01-13 v1: names an entry that is not here: momentum_breakout "
        "2026-01-12 v1 changed, or an entry between them is missing\n",
    )


def test_case_3_a_removed_e2_leaves_e3_naming_a_missing_entry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, printed = _verify(tmp_path / "d", {"e1.json": E1, "e3.json": E3}, capsys)
    assert (code, printed) == (
        1,
        "momentum_breakout 2026-01-13 v1: names an entry that is not here: momentum_breakout "
        "2026-01-09 v1 changed, or an entry between them is missing\n",
    )


def test_case_4_a_session_without_an_entry_is_one_gap_and_a_holiday_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, printed = _verify(tmp_path / "d", {"f1.json": F1, "f2.json": F2, "f4.json": F4}, capsys)
    assert (code, printed) == (
        0,
        "momentum_breakout: entries=3 first=2026-01-15 last=2026-01-21 gaps=1 signals=0 "
        "not_triggered=0 open=0 closed=0 pending=0 unknown=0 unstated=0 stamped=0 unstamped=3\n",
    )


def test_case_6_an_evening_without_a_signal_hashes_and_links_like_any_other(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # e2 holds no signal: verified as the last entry, and as the one e3 links to (case 1)
    code, printed = _verify(tmp_path / "d", {"e1.json": E1, "e2.json": E2}, capsys)
    assert (code, printed) == (
        0,
        "momentum_breakout: entries=2 first=2026-01-09 last=2026-01-12 gaps=0 signals=1 "
        "not_triggered=0 open=0 closed=0 pending=1 unknown=0 unstated=0 stamped=0 unstamped=2\n",
    )
    assert build_entry(_result(R2), previous=E1, outcomes=(A_PENDING,)) == E2


def test_case_8_no_entries_prints_no_entries_and_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _verify(tmp_path / "empty", {}, capsys) == (1, "no entries\n")
    # a file that is no entry's by its name is not read
    assert _verify(tmp_path / "other", {"notes.txt": E1}, capsys) == (1, "no entries\n")


def test_case_9_every_version_of_a_setup_is_in_one_chain(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, printed = _verify(tmp_path / "a", {"e1.json": E1, "g2.json": G2, "g3.json": G3}, capsys)
    assert (code, printed) == (
        0,
        "momentum_breakout: entries=3 first=2026-01-09 last=2026-01-13 gaps=0 signals=1 "
        "not_triggered=0 open=0 closed=1 pending=0 unknown=0 unstated=0 stamped=0 unstamped=3\n",
    )
    code, printed = _verify(tmp_path / "b", {"e1.json": E1, "g2.json": G2X}, capsys)
    assert (code, printed) == (
        1,
        "momentum_breakout 2026-01-12 v2: names no entry before it, while momentum_breakout "
        "2026-01-09 v1 comes before it\n",
    )


def test_two_versions_on_one_evening_follow_their_names_text_order(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = {"e1.json": E1, "hv10.json": HV10, "hv2.json": HV2}
    code, printed = _verify(tmp_path / "d", files, capsys)
    assert (code, printed) == (
        0,
        "momentum_breakout: entries=3 first=2026-01-09 last=2026-01-12 gaps=0 signals=1 "
        "not_triggered=0 open=0 closed=0 pending=1 unknown=0 unstated=0 stamped=0 unstamped=3\n",
    )


def test_verify_orders_by_session_never_by_file_name_or_time(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = tmp_path / "d"
    directory.mkdir()
    for name, data, mtime in (("a.json", E3, 1), ("b.json", E2, 2), ("c.json", E1, 3)):
        (directory / name).write_bytes(data)
        os.utime(directory / name, (mtime, mtime))
    code = main(
        ["track", "verify", "--setup-id", SETUP, "--dir", str(directory)]
        + ["--calendar", CALENDAR, "--schema-dir", SCHEMAS]
    )
    assert (code, capsys.readouterr().out) == (0, CASE_1_LINE + "\n")


def test_a_fork_is_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, printed = _verify(tmp_path / "d", {"e1.json": E1, "e2.json": E2, "x3.json": X3}, capsys)
    assert (code, printed) == (
        1,
        "momentum_breakout 2026-01-13 v1: names momentum_breakout 2026-01-09 v1, not "
        "momentum_breakout 2026-01-12 v1, the entry before it: a fork, as momentum_breakout "
        "2026-01-12 v1 names it too\n",
    )


def test_an_entry_held_twice_is_named_so_never_a_fork(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # the same download kept twice, and other bytes under e2's setup, session and version
    code, printed = _verify(tmp_path / "a", {"e1.json": E1, "e1 (1).json": E1}, capsys)
    assert (code, printed) == (1, "momentum_breakout 2026-01-09 v1: held twice\n")
    files = {"e1.json": E1, "e2.json": E2, "e2-other.json": E2_CHANGED}
    code, printed = _verify(tmp_path / "b", files, capsys)
    assert (code, printed) == (1, "momentum_breakout 2026-01-12 v1: held twice\n")


def test_an_entry_states_the_outcome_of_each_signal_the_entry_before_it_follows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    not_followed = "its outcomes are not those of the signals the entry before it follows, in order"
    for name, data in (("d2.json", D2), ("l2.json", L2)):
        code, printed = _verify(tmp_path / name, {"e1.json": E1, name: data}, capsys)
        assert (code, printed) == (1, f"momentum_breakout 2026-01-12 v1: {not_followed}\n")
    files = {"e1.json": E1, "g2.json": G2, "g3.json": G3, "g4.json": G4}
    code, printed = _verify(tmp_path / "again", files, capsys)
    assert (code, printed) == (1, f"momentum_breakout 2026-01-14 v2: {not_followed}\n")


def test_the_stored_bytes_are_hashed_never_a_re_encoding(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    document = json.loads(E2)
    reordered = json.dumps(dict(reversed(document.items())), separators=(",", ":")).encode()
    assert json.loads(reordered) == document
    assert hashlib.sha256(reordered).hexdigest() != E2_SHA256
    files = {"e1.json": E1, "e2.json": reordered, "e3.json": E3}
    code, printed = _verify(tmp_path / "d", files, capsys)
    assert (code, printed) == (
        1,
        "e2.json: not a track-record-v1 entry: the bytes are not canonical JSON\n",
    )


def test_an_entry_downloaded_from_the_bucket_is_read_gunzipped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = {
        "2026-01-09.v1.json.gz": gzip.compress(E1, mtime=0),
        "2026-01-12.v1.json": E2,
        "2026-01-13.v1.json.gz": gzip.compress(E3, mtime=0),
    }
    assert _verify(tmp_path / "d", files, capsys) == (0, CASE_1_LINE + "\n")


def test_the_builder_writes_the_hand_entries_and_states_a_closed_outcome_once() -> None:
    assert build_entry(_result(R1), previous=None, outcomes=()) == E1
    assert followed_signals(E1) == (FollowedSignal("v1", A_SIGNAL),)
    assert build_entry(_result(R2), previous=E1, outcomes=(A_PENDING,)) == E2
    assert followed_signals(E2) == (FollowedSignal("v1", A_SIGNAL),)
    assert build_entry(_result(R3), previous=E2, outcomes=(A_CLOSED,)) == E3
    # closed in e3, inst-a's outcome is followed no further: only e3's own signal is
    assert followed_signals(E3) == (FollowedSignal("v1", B_SIGNAL),)
    assert followed_signals(None) == ()


def test_the_builder_refuses_outcomes_other_than_those_it_follows() -> None:
    with pytest.raises(ContractError, match="outcomes"):
        build_entry(_result(R2), previous=E1, outcomes=())
    with pytest.raises(ContractError, match="outcomes"):
        build_entry(_result(R3), previous=E2, outcomes=(A_CLOSED, A_CLOSED))
    other = TradeOutcome(
        EntrySession(B_SIGNAL, date(2026, 1, 14), EntryStatus.PENDING), TradeStatus.PENDING
    )
    with pytest.raises(ContractError, match="outcomes"):
        build_entry(_result(R3), previous=E2, outcomes=(other,))
    # an entry follows the entry before it in the chain's order, of the same setup
    with pytest.raises(ContractError, match="after"):
        build_entry(_result(R1), previous=E2, outcomes=(A_PENDING,))


def test_case_7_no_printed_line_holds_an_instrument_or_a_price(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def changed(data: bytes, old: bytes, new: bytes) -> bytes:
        assert old in data
        return data.replace(old, new, 1)

    scenarios: list[tuple[dict[str, bytes], int]] = [
        ({"e1.json": E1, "e2.json": E2, "e3.json": E3}, 0),
        ({"e1.json": E1, "e2.json": E2_CHANGED, "e3.json": E3}, 1),
        ({"e1.json": E1, "e3.json": E3}, 1),
        ({"e1.json": E1, "e2.json": E2, "x3.json": X3}, 1),
        ({"e1.json": E1, "g2.json": G2X}, 1),
        ({}, 1),
        # a stop at or above its trigger, a price not in eight decimals, an instrument not text
        ({"e1.json": changed(E1, b'"stop":"9.00000000"', b'"stop":"11.00000000"')}, 1),
        ({"e1.json": changed(E1, b'"trigger":"10.00000000"', b'"trigger":"10.0"')}, 1),
        ({"e1.json": changed(E1, b'"instrument_id":"inst-a"', b'"instrument_id":7')}, 1),
        # an outcome of a signal no earlier entry holds, one left out, one at another trigger
        ({"e1.json": E1, "g2.json": changed(G2, b'"inst-a"', b'"inst-q"')}, 1),
        ({"e1.json": E1, "d2.json": D2}, 1),
        ({"e1.json": E1, "l2.json": L2}, 1),
        # an entry on a Saturday, another setup's entry, an entry held twice
        ({"e1.json": changed(E1, b'"2026-01-09"', b'"2026-01-10"')}, 1),
        ({"e1.json": changed(E1, b'"momentum_breakout"', b'"leader_reclaim"')}, 1),
        ({"e1.json": E1, "copy.json": E1}, 1),
        ({"e1.json": b"not json inst-a 10.00000000"}, 1),
        # failures printed as `swing: …`: a session past the calendar, a download not gzip
        ({"e1.json": changed(E1, b'"2026-01-09"', b'"2029-01-09"')}, 1),
        ({"e1.json.gz": b"not gzip inst-a 10.00000000"}, 1),
    ]
    for number, (files, expected) in enumerate(scenarios):
        code, printed = _verify(tmp_path / str(number), files, capsys)
        assert code == expected, (number, printed)
        assert printed, number
        leaked = [text for text in PRIVATE if text in printed]
        assert not leaked, (number, printed)


# the store: case 5 on the table and on the bucket


def _settings_env(monkeypatch: pytest.MonkeyPatch, settings: DatabaseSettings) -> None:
    monkeypatch.setenv("POSTGRES_HOST", settings.host)
    monkeypatch.setenv("POSTGRES_PORT", str(settings.port))
    monkeypatch.setenv("POSTGRES_DB", settings.dbname)
    monkeypatch.setenv("POSTGRES_USER", settings.user)
    monkeypatch.setenv("POSTGRES_PASSWORD", settings.password)


def _migrated(settings: DatabaseSettings) -> Connection[tuple[Any, ...]]:
    connection = connect(settings)
    apply_migrations(connection, discover_migrations(ROOT / "migrations"))
    return connection


@pytest.mark.postgres
def test_case_5_on_the_table_equal_bytes_do_nothing_and_other_bytes_are_refused(
    isolated_database: DatabaseSettings,
) -> None:
    with _migrated(isolated_database) as connection:
        track = DatabaseTrack(connection)
        assert track.put(E2) is True
        assert track.put(E2) is False
        with pytest.raises(StoredRecordConflict, match="exists with different entry"):
            track.put(E2_CHANGED)
        assert track.entries(SETUP) == [("momentum_breakout/2026-01-12.v1.json", E2)]


@pytest.mark.postgres
def test_two_writes_of_equal_bytes_racing_leave_one_row(
    isolated_database: DatabaseSettings,
) -> None:
    """The holder's insert stays uncommitted while the adapter's waits on it as a `Lock`; once
    the holder commits, the adapter finds the equal bytes there."""
    outcomes: list[bool] = []
    with _migrated(isolated_database) as holder, connect(isolated_database) as second:
        with holder.transaction():
            holder.execute(
                "INSERT INTO track_record_entry (setup_id, session_date, setup_version, entry) "
                "VALUES (%s, %s, %s, %s)",
                (SETUP, date(2026, 1, 12), "v1", E2),
            )
            writer = threading.Thread(target=lambda: outcomes.append(DatabaseTrack(second).put(E2)))
            writer.start()
            waited = False
            for _ in range(200):
                row = holder.execute(
                    "SELECT wait_event_type FROM pg_stat_activity WHERE pid = %s",
                    (second.info.backend_pid,),
                ).fetchone()
                if row is not None and row[0] == "Lock":
                    waited = True
                    break
                time.sleep(0.05)
            assert waited, "the second write did not wait on the first"
        writer.join(timeout=10)
        assert not writer.is_alive()
        assert outcomes == [False]
        assert DatabaseTrack(holder).entries(SETUP) == [
            ("momentum_breakout/2026-01-12.v1.json", E2)
        ]


@pytest.mark.postgres
def test_verify_reads_the_table(
    isolated_database: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with _migrated(isolated_database) as connection:
        track = DatabaseTrack(connection)
        for data in (E3, E1, E2):
            assert track.put(data) is True
    _settings_env(monkeypatch, isolated_database)
    code = main(
        ["track", "verify", "--setup-id", SETUP, "--database"]
        + ["--calendar", CALENDAR, "--schema-dir", SCHEMAS]
    )
    assert (code, capsys.readouterr().out) == (0, CASE_1_LINE + "\n")


def test_case_5_on_the_bucket_equal_bytes_do_nothing_and_other_bytes_are_refused() -> None:
    fake = _FakeStorage()
    track = BucketTrack(SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake))
    assert track.put(E2) is True
    assert track.put(E2) is False
    with pytest.raises(StorageError, match="never replaced"):
        track.put(E2_CHANGED)
    assert list(fake.objects) == [("track", "momentum_breakout/2026-01-12.v1.json.gz")]
    assert track.entries(SETUP) == [("momentum_breakout/2026-01-12.v1.json", E2)]


def test_the_bucket_refuses_bytes_that_are_no_entry_before_any_request() -> None:
    fake = _FakeStorage()
    track = BucketTrack(SupabaseStorage(PROJECT_URL, PUBLISHABLE_KEY, JOB_TOKEN, transport=fake))
    with pytest.raises(ContractError):
        track.put(b"{}")
    assert fake.requests == []
