"""Tests for ``QuoteBook.bind`` and exchange precedence (lead ruling R6).

Design: a tiny fake API records the two traditional setters, then invokes
the recorded callbacks positionally, exactly as a Shioaji client would.
"""

from __future__ import annotations

import enum
import inspect
import json
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from sjshowdown import BidAskSTKv1, QuoteBook, TickSTKv1

TESTDATA = Path(__file__).resolve().parent.parent / "testdata"
Exchange = enum.Enum("Exchange", {"TSE": "TSE", "OTC": "OTC"})


class FakeApi:
    """A stand-in for ``shioaji.Shioaji`` that records callback registrations.

    Design: only the two traditional setters TASK requires; the test then
    calls what was registered, so the real ``QuoteBook`` is exercised.
    Implementation: stores each callback and the order of setter calls.
    Example: ``api.tick_cb(Exchange.TSE, tick)`` after ``book.bind(api)``.
    """

    def __init__(self):
        """Start with nothing registered.

        Design: lets the test assert both setters were really called.
        Implementation: two ``None`` slots and an empty call list.
        Example: ``FakeApi().calls == []``.
        """
        self.tick_cb = None
        self.bidask_cb = None
        self.calls = []

    def set_on_tick_stk_v1_callback(self, cb):
        """Record the tick callback, like Shioaji's setter.

        Design: mirrors ``api.set_on_tick_stk_v1_callback(callback)``.
        Implementation: stores ``cb`` and logs the call.
        Example: ``api.set_on_tick_stk_v1_callback(book.on_tick)``.
        """
        self.calls.append("tick")
        self.tick_cb = cb

    def set_on_bidask_stk_v1_callback(self, cb):
        """Record the bid/ask callback, like Shioaji's setter.

        Design: mirrors ``api.set_on_bidask_stk_v1_callback(callback)``.
        Implementation: stores ``cb`` and logs the call.
        Example: ``api.set_on_bidask_stk_v1_callback(book.on_bidask)``.
        """
        self.calls.append("bidask")
        self.bidask_cb = cb


def _official(cls, name):
    """Load an official fixture as the given event class.

    Design: the callbacks receive real official-shaped payloads.
    Implementation: ``cls.from_dict`` over the JSON file.
    Example: ``_official(TickSTKv1, "official_tick.json")``.
    """
    return cls.from_dict(json.loads((TESTDATA / name).read_text(encoding="utf-8")))


def _two_positional(fn):
    """Return True if ``fn`` takes exactly two positional parameters.

    Design: TASK requires the official ``(exchange, payload)`` shape.
    Implementation: inspects the bound callable's signature.
    Example: ``_two_positional(QuoteBook().on_tick)`` is ``True``.
    """
    params = list(inspect.signature(fn).parameters.values())
    return len(params) == 2 and all(p.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD for p in params)


def test_bind_registers_positional_callbacks_that_update_book():
    """TASK section 5 test 6: bound callbacks are positional and update the book.

    Design: proves ``bind`` registers on both setters and that calling the
    registered functions as ``(exchange, payload)`` changes the summary.
    Implementation: FakeApi, then positional calls with an enum exchange.
    Example: after the calls, ``summary("2890").best_bid == Decimal("29.75")``.
    """
    api, book = FakeApi(), QuoteBook()
    assert book.bind(api) is None
    assert sorted(api.calls) == ["bidask", "tick"]
    assert _two_positional(api.tick_cb) and _two_positional(api.bidask_cb)
    api.tick_cb(Exchange.TSE, _official(TickSTKv1, "official_tick.json"))
    api.bidask_cb(Exchange.TSE, _official(BidAskSTKv1, "official_bidask.json"))
    s = book.summary("2890")
    assert (s.last_price, s.best_bid, s.last_exchange) == (Decimal("29.9"), Decimal("29.75"), "TSE")


def _tick(exchange):
    """Build a 2890 tick whose payload carries ``exchange``.

    Design: isolates exchange precedence from everything else.
    Implementation: ``TickSTKv1.from_dict`` with a minimal payload.
    Example: ``_tick("OTC").exchange == "OTC"``.
    """
    return TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1, "exchange": exchange})


def test_callback_exchange_argument_wins_over_payload():
    """R6: the positional exchange argument beats the payload's exchange.

    Design: the callback argument is authoritative.
    Implementation: argument ``Exchange.TSE``, payload ``"OTC"``.
    Example: ``last_exchange == "TSE"``.
    """
    book = QuoteBook()
    book.on_tick(Exchange.TSE, _tick("OTC"))
    assert book.summary("2890").last_exchange == "TSE"


def test_missing_exchange_argument_falls_back_to_payload():
    """R6: a ``None`` argument falls back to the payload's exchange.

    Design: replay or callers without an exchange still get one.
    Implementation: argument ``None``, payload ``"OTC"``.
    Example: ``last_exchange == "OTC"``.
    """
    book = QuoteBook()
    book.on_tick(None, _tick("OTC"))
    assert book.summary("2890").last_exchange == "OTC"


def test_name_only_exchange_argument_is_normalized():
    """R6: an object with only ``.name`` normalizes to that name.

    Design: the normalization order is ``.value``, else ``.name``, else ``str``.
    Implementation: a ``SimpleNamespace(name="TSE")`` argument.
    Example: ``last_exchange == "TSE"``.
    """
    book = QuoteBook()
    book.on_tick(SimpleNamespace(name="TSE"), _tick(None))
    assert book.summary("2890").last_exchange == "TSE"
