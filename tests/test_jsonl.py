"""Tests for the tagged-JSONL loader in ``sjshowdown.jsonl``.

Design: the envelope is ``{"type": "tick"|"bid_ask", "data": {...}}`` (lead
ruling R5); the whole file is validated before anything is returned, and
every error names ``<path>:<lineno>``.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from sjshowdown import BidAskSTKv1, EventError, TickSTKv1, load_jsonl

TESTDATA = Path(__file__).resolve().parent.parent / "testdata"
TICK_LINE = '{"type": "tick", "data": {"code": "2890", "close": "29.9", "volume": 1}}'


def _official(name):
    """Return an official fixture as a plain dict.

    Design: tests compare against the untouched official files, never against
    data built by the code under test.
    Implementation: ``json.loads`` of the file text.
    Example: ``_official("official_tick.json")["close"]`` is ``"29.9"``.
    """
    return json.loads((TESTDATA / name).read_text(encoding="utf-8"))


def test_session_starts_with_the_official_fixtures():
    """Lines 1-2 of session.jsonl are the official payloads, exactly.

    Design: the CLI fixture must start from the documented callback examples.
    Implementation: checks the loaded events against ``from_dict`` of the
    official files, then the raw envelopes against the raw official JSON.
    Example: line 1 is ``{"type": "tick", "data": <official_tick.json>}``.
    """
    events = load_jsonl(TESTDATA / "session.jsonl")
    assert events[0] == TickSTKv1.from_dict(_official("official_tick.json"))
    assert events[1] == BidAskSTKv1.from_dict(_official("official_bidask.json"))
    lines = (TESTDATA / "session.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0]) == {"type": "tick", "data": _official("official_tick.json")}
    assert json.loads(lines[1]) == {"type": "bid_ask", "data": _official("official_bidask.json")}


def test_load_jsonl_returns_typed_events_in_file_order():
    """Each line becomes the right event class, in file order.

    Design: replay order is arrival order, so the loader must keep it.
    Implementation: loads session.jsonl and checks classes and codes.
    Example: line 6 is a ``BidAskSTKv1`` for ``2330``.
    """
    events = load_jsonl(TESTDATA / "session.jsonl")
    assert [type(e) for e in events] == [TickSTKv1, BidAskSTKv1, TickSTKv1, TickSTKv1, TickSTKv1, BidAskSTKv1]
    assert [e.code for e in events] == ["2890", "2890", "2890", "2890", "2330", "2330"]


@pytest.mark.parametrize("name, count", [("multi_tick_vwap.jsonl", 3), ("simtrade.jsonl", 5), ("odd_lot.jsonl", 4)])
def test_fixture_files_load(name, count):
    """The test-case fixtures are valid tagged JSONL.

    Design: a broken fixture would make the aggregation tests fail for the
    wrong reason.
    Implementation: loads each file and counts events.
    Example: ``simtrade.jsonl`` holds 5 events.
    """
    assert len(load_jsonl(TESTDATA / name)) == count


def test_blank_lines_are_skipped_but_counted(tmp_path):
    """Blank lines are skipped, but line numbers still count them.

    Design: a reported line number must match what an editor shows.
    Implementation: blank, valid, whitespace-only, then a bad line 4.
    Example: the error starts with ``<path>:4: ``.
    """
    path = tmp_path / "e.jsonl"
    path.write_text("\n" + TICK_LINE + "\n   \n" + '{"type": "tick"}' + "\n", encoding="utf-8")
    with pytest.raises(EventError) as err:
        load_jsonl(path)
    assert str(err.value).startswith(f"{path}:4: ")


@pytest.mark.parametrize("line, needle", [
    ("not json", "JSON"),
    ('["tick"]', "object"),
    ('{"type": "quote", "data": {}}', "type"),
    ('{"type": "tick"}', "data"),
    ('{"type": "tick", "data": {}, "exchange": "TSE"}', "exchange"),
    ('{"type": "tick", "data": []}', "data"),
    ('{"type": "tick", "data": {"code": "2890", "volume": 1}}', "close"),
])
def test_bad_line_reports_path_line_and_reason(tmp_path, line, needle):
    """Each malformed line is reported with its path, line and reason.

    Design: spec 5.5 bad-input cases; the CLI prints this message.
    Implementation: a valid line 1, then one bad line 2 per case.
    Example: an unknown ``"type": "quote"`` reports ``<path>:2: ... type ...``.
    """
    path = tmp_path / "e.jsonl"
    path.write_text(TICK_LINE + "\n" + line + "\n", encoding="utf-8")
    with pytest.raises(EventError) as err:
        load_jsonl(path)
    assert str(err.value).startswith(f"{path}:2: ") and needle in str(err.value)


def test_json_numbers_keep_full_decimal_precision(tmp_path):  # Review Focus 1
    """A numeric JSON price keeps every digit (no float round trip).

    Design: Review Focus 1; ``json.loads`` must use ``parse_float=Decimal``.
    Implementation: a 21-digit price that a float would round to 29.9.
    Example: ``29.900000000000000001`` stays exact.
    """
    path = tmp_path / "e.jsonl"
    path.write_text('{"type": "tick", "data": {"code": "2890", "close": 29.900000000000000001, "volume": 1}}\n', encoding="utf-8")
    assert load_jsonl(path)[0].close == Decimal("29.900000000000000001")


def test_bom_and_crlf_files_load(tmp_path):  # Review Focus 2
    """Files written by Windows tools (UTF-8 BOM, CRLF) load normally.

    Design: Review Focus 2; the loader reads with ``utf-8-sig``.
    Implementation: writes raw bytes with a BOM and CRLF line endings.
    Example: two CRLF tick lines load as two ticks.
    """
    path = tmp_path / "e.jsonl"
    path.write_bytes(b"\xef\xbb\xbf" + TICK_LINE.encode() + b"\r\n" + TICK_LINE.encode() + b"\r\n")
    assert [e.close for e in load_jsonl(path)] == [Decimal("29.9"), Decimal("29.9")]


def test_invalid_utf8_is_bad_input(tmp_path):
    """Undecodable bytes are bad input with the path, not a crash.

    Design: the CLI must exit 1, so this must be an ``EventError``.
    Implementation: writes bytes that are not UTF-8.
    Example: ``b"\\xff\\xfe"`` raises ``EventError`` starting with the path.
    """
    path = tmp_path / "e.jsonl"
    path.write_bytes(b"\xff\xfe\n")
    with pytest.raises(EventError) as err:
        load_jsonl(path)
    assert str(err.value).startswith(str(path))


def test_missing_file_raises_oserror(tmp_path):
    """A missing file propagates ``OSError`` for the caller to report.

    Design: the CLI maps ``OSError`` to exit 1 with ``<path>: <strerror>``.
    Implementation: loads a path that does not exist.
    Example: ``missing.jsonl`` raises ``FileNotFoundError``.
    """
    with pytest.raises(OSError):
        load_jsonl(tmp_path / "missing.jsonl")
