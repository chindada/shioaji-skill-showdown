"""Tests for the Shioaji-shaped event objects in ``sjshowdown.events``.

Design: the official callback payloads (``testdata/official_*.json``) are the
source of truth for field names and types; JSON strings and numbers must
become exact ``Decimal`` values and arrays must become tuples.
"""

from __future__ import annotations

import enum
import json
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from sjshowdown import BidAskSTKv1, EventError, TickSTKv1

TESTDATA = Path(__file__).resolve().parent.parent / "testdata"
Exchange = enum.Enum("Exchange", {"TSE": "TSE"})


def test_tick_from_official_payload_converts_types():
    """The official 2890 tick loads with official names and exact types.

    Design: proves fidelity to the documented TickSTKv1 shape.
    Implementation: loads ``official_tick.json`` with plain ``json`` and
    checks Decimal prices, tuple timestamps, flags, and that unused official
    fields (``avg_price``) are ignored rather than kept.
    Example: ``"close": "29.9"`` becomes ``Decimal("29.9")``.
    """
    tick = TickSTKv1.from_dict(json.loads((TESTDATA / "official_tick.json").read_text(encoding="utf-8")))
    assert (tick.code, tick.exchange, tick.volume, tick.tick_type) == ("2890", "TSE", 1, 1)
    assert tick.close == Decimal("29.9") and type(tick.close) is Decimal
    assert tick.amount == Decimal("29900") and type(tick.amount) is Decimal
    assert tick.date == (2026, 5, 21) and tick.time == (9, 20, 39, 959231)
    assert tick.datetime == (2026, 5, 21, 9, 20, 39, 959231)
    assert (tick.simtrade, tick.intraday_odd, tick.suspend) == (False, False, False)
    assert not hasattr(tick, "avg_price")


def test_bidask_from_official_payload_converts_types():
    """The official five-level book loads with Decimal prices and int sizes.

    Design: proves fidelity to the documented BidAskSTKv1 shape.
    Implementation: loads ``official_bidask.json`` and compares every level.
    Example: ``"bid_price": ["29.75", ...]`` becomes ``[Decimal("29.75"), ...]``.
    """
    book = BidAskSTKv1.from_dict(json.loads((TESTDATA / "official_bidask.json").read_text(encoding="utf-8")))
    assert book.bid_price == [Decimal("29.75"), Decimal("29.7"), Decimal("29.65"), Decimal("29.6"), Decimal("29.55")]
    assert book.ask_price == [Decimal("29.8"), Decimal("29.85"), Decimal("29.9"), Decimal("29.95"), Decimal("30")]
    assert book.bid_volume == [337, 1423, 374, 644, 203] and book.ask_volume == [37, 92, 70, 163, 731]
    assert book.diff_bid_vol == [1, 0, 0, 0, 0] and book.diff_ask_vol == [0, 0, 0, 0, 0]
    assert all(type(p) is Decimal for p in book.bid_price + book.ask_price)


def test_optional_fields_take_documented_defaults():
    """Missing or null optional fields take the spec's defaults.

    Design: spec 5.2 defaults (``amount`` None, ``tick_type`` 0, flags False,
    empty book lists) let minimal payloads load.
    Implementation: builds a tick with only the required fields (plus explicit
    nulls) and a book with only ``code``.
    Example: ``{"code": "2890"}`` is a valid, empty bid/ask book.
    """
    tick = TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1, "amount": None, "simtrade": None})
    assert (tick.exchange, tick.datetime, tick.amount, tick.tick_type) == (None, None, None, 0)
    assert (tick.simtrade, tick.intraday_odd, tick.suspend) == (False, False, False)
    book = BidAskSTKv1.from_dict({"code": "2890"})
    assert (book.bid_price, book.ask_price, book.bid_volume, book.ask_volume) == ([], [], [], [])


def test_float_and_int_inputs_become_exact_decimals():
    """Python floats and ints convert to exact Decimals, never binary floats.

    Design: ``Decimal(29.9)`` would carry the binary expansion; the spec
    requires ``Decimal(str(f))``.
    Implementation: passes a float and an int ``close``.
    Example: ``29.9`` becomes ``Decimal("29.9")``.
    """
    assert TickSTKv1.from_dict({"code": "2890", "close": 29.9, "volume": 1}).close == Decimal("29.9")
    assert TickSTKv1.from_dict({"code": "2890", "close": 30, "volume": 1}).close == Decimal("30")


def test_exchange_is_normalized_from_enum_or_name():
    """Enum-like exchanges normalize to their plain string (R6).

    Design: real Shioaji passes ``Exchange.TSE``; summaries must show ``"TSE"``.
    Implementation: uses an enum (``.value``) and a name-only object.
    Example: ``Exchange.TSE`` becomes ``"TSE"``.
    """
    assert TickSTKv1.from_dict({"code": "2890", "close": "1", "volume": 1, "exchange": Exchange.TSE}).exchange == "TSE"
    assert TickSTKv1.from_dict({"code": "2890", "close": "1", "volume": 1, "exchange": SimpleNamespace(name="OTC")}).exchange == "OTC"


@pytest.mark.parametrize("payload, field", [
    ({"close": "29.9", "volume": 1}, "code"),
    ({"code": "", "close": "29.9", "volume": 1}, "code"),
    ({"code": "2890", "volume": 1}, "close"),
    ({"code": "2890", "close": None, "volume": 1}, "close"),
    ({"code": "2890", "close": "abc", "volume": 1}, "close"),
    ({"code": "2890", "close": "NaN", "volume": 1}, "close"),
    ({"code": "2890", "close": True, "volume": 1}, "close"),
    ({"code": "2890", "close": "29.9", "volume": True}, "volume"),
    ({"code": "2890", "close": "29.9", "volume": "1"}, "volume"),
    ({"code": "2890", "close": "29.9", "volume": 1, "simtrade": "yes"}, "simtrade"),
    ({"code": "2890", "close": "29.9", "volume": 1, "datetime": [2026, "5"]}, "datetime"),
])
def test_tick_from_dict_rejects_bad_fields(payload, field):
    """Bad tick fields raise EventError naming the field.

    Design: the CLI classifies these as bad input (exit 1), so the message
    must say which field failed.
    Implementation: one case per conversion rule in spec 5.2.
    Example: ``"close": "abc"`` raises ``EventError`` mentioning ``close``.
    """
    with pytest.raises(EventError) as err:
        TickSTKv1.from_dict(payload)
    assert field in str(err.value)


@pytest.mark.parametrize("payload, field", [
    ({"code": "2890", "bid_price": ["x"]}, "bid_price"),
    ({"code": "2890", "ask_volume": [1.5]}, "ask_volume"),
    ({"code": "2890", "ask_price": "29.8"}, "ask_price"),
])
def test_bidask_from_dict_rejects_bad_fields(payload, field):
    """Bad book fields raise EventError naming the field.

    Design: list fields must be lists of the right element type.
    Implementation: a bad element, a float size, and a non-list price.
    Example: ``"bid_price": ["x"]`` raises ``EventError`` mentioning ``bid_price``.
    """
    with pytest.raises(EventError) as err:
        BidAskSTKv1.from_dict(payload)
    assert field in str(err.value)


def test_from_dict_requires_a_mapping():
    """A non-mapping payload is bad input, not a crash.

    Design: JSONL ``data`` could be any JSON value.
    Implementation: passes a list.
    Example: ``["2890"]`` raises ``EventError``.
    """
    with pytest.raises(EventError):
        TickSTKv1.from_dict(["2890"])
