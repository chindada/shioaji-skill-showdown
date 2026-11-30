"""Tests for ``QuoteBook`` aggregation (TASK section 3 with lead ruling R1).

Design: expected values are hand-derived literals (spec 5.6); notional is in
NTD and VWAP is per share (``notional / (volume * 1000)`` for common stock).
"""

from __future__ import annotations

import decimal
import json
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from sjshowdown import BidAskSTKv1, EventError, QuoteBook, TickSTKv1, UnknownCodeError, load_jsonl

TESTDATA = Path(__file__).resolve().parent.parent / "testdata"


def _official_tick():
    """Return the official 2890 tick as a ``TickSTKv1``.

    Design: the docs' callback example is the canonical input.
    Implementation: ``from_dict`` over ``official_tick.json``.
    Example: ``_official_tick().close == Decimal("29.9")``.
    """
    return TickSTKv1.from_dict(json.loads((TESTDATA / "official_tick.json").read_text(encoding="utf-8")))


def _official_bidask():
    """Return the official 2890 book as a ``BidAskSTKv1``.

    Design: the docs' callback example is the canonical input.
    Implementation: ``from_dict`` over ``official_bidask.json``.
    Example: ``_official_bidask().bid_price[0] == Decimal("29.75")``.
    """
    return BidAskSTKv1.from_dict(json.loads((TESTDATA / "official_bidask.json").read_text(encoding="utf-8")))


def _replayed(name):
    """Return a ``QuoteBook`` that replayed one fixture file.

    Design: fixture tests go through the same loader and replay as the CLI.
    Implementation: ``load_jsonl`` then ``replay``.
    Example: ``_replayed("multi_tick_vwap.jsonl").summary("2890")``.
    """
    book = QuoteBook()
    book.replay(load_jsonl(TESTDATA / name))
    return book


def _tick(**fields):
    """Build a 2890/TSE tick from keyword fields.

    Design: keeps synthetic cases short while using the real loader rules.
    Implementation: merges defaults into ``TickSTKv1.from_dict``.
    Example: ``_tick(close="29.9", volume=1)``.
    """
    return TickSTKv1.from_dict(dict({"code": "2890", "exchange": "TSE"}, **fields))


def _bidask(**fields):
    """Build a 2890/TSE book from keyword fields.

    Design: as ``_tick``, for books.
    Implementation: merges defaults into ``BidAskSTKv1.from_dict``.
    Example: ``_bidask(bid_price=["29.75"])``.
    """
    return BidAskSTKv1.from_dict(dict({"code": "2890", "exchange": "TSE"}, **fields))


def test_official_tick_replay_exposes_last_price_and_volume():
    """TASK section 5 test 1: the official tick gives last price 29.9, volume 1.

    Design: R1 makes notional 29900 NTD (from ``amount``) and VWAP 29.9 per share.
    Implementation: replays the official tick and checks the whole trade side.
    Example: ``summary("2890").last_price == Decimal("29.9")``.
    """
    book = QuoteBook()
    book.replay([_official_tick()])
    s = book.summary("2890")
    assert s.last_price == Decimal("29.9") and s.volume == 1
    assert (s.trade_count, s.notional, s.vwap) == (1, Decimal("29900"), Decimal("29.9"))
    assert (s.last_exchange, s.last_datetime) == ("TSE", (2026, 5, 21, 9, 20, 39, 959231))
    assert s.tick_type == 1 and s.suspended is False


def test_official_bidask_replay_exposes_best_bid_ask_and_mid():
    """TASK section 5 test 2: the official book gives bid 29.75, ask 29.8, mid 29.775.

    Design: a book-only code has the trade side at its defaults (spec #8).
    Implementation: replays the official book.
    Example: ``summary("2890").mid == Decimal("29.775")``.
    """
    book = QuoteBook()
    book.replay([_official_bidask()])
    s = book.summary("2890")
    assert (s.best_bid, s.best_ask) == (Decimal("29.75"), Decimal("29.8"))
    assert (s.best_bid_volume, s.best_ask_volume, s.mid) == (337, 37, Decimal("29.775"))
    assert (s.trade_count, s.volume, s.notional, s.vwap, s.last_price, s.tick_type) == (0, 0, Decimal("0"), None, None, None)


def test_multi_tick_vwap_differs_from_last_price():
    """TASK section 5 test 3: VWAP over three ticks differs from the last price.

    Design: mixes a supplied ``amount`` with the ``close * volume * 1000``
    fallback, so both paths must agree in NTD.
    Implementation: replays multi_tick_vwap.jsonl.
    Example: 239700 NTD / 8000 shares = 29.9625, last 29.95.
    """
    s = _replayed("multi_tick_vwap.jsonl").summary("2890")
    assert (s.trade_count, s.volume, s.notional) == (3, 8, Decimal("239700"))
    assert (s.vwap, s.last_price) == (Decimal("29.9625"), Decimal("29.95"))
    assert s.vwap != s.last_price
    assert (s.last_datetime, s.tick_type) == ((2026, 5, 21, 9, 0, 2, 0), 2)


def test_amount_is_preferred_over_close_times_volume():
    """A supplied ``amount`` wins over ``close * volume * 1000``.

    Design: TASK says to prefer ``amount`` for notional when present.
    Implementation: an amount that differs from the computed fallback.
    Example: amount 29950 with close 29.9 gives VWAP 29.95.
    """
    book = QuoteBook()
    book.replay([_tick(close="29.9", volume=1, amount="29950")])
    s = book.summary("2890")
    assert (s.notional, s.vwap) == (Decimal("29950"), Decimal("29.95"))


def test_vwap_keeps_full_decimal_precision():  # Review Focus 3
    """A non-terminating VWAP is the exact 28-digit Decimal.

    Design: Review Focus 3; no float, no quantizing (spec #12).
    Implementation: 30020 NTD over 3000 shares.
    Example: VWAP ``10.00666666666666666666666667``.
    """
    book = QuoteBook()
    book.replay([_tick(close="10", volume=1), _tick(close="10.01", volume=2)])
    s = book.summary("2890")
    assert s.notional == Decimal("30020")
    assert s.vwap == Decimal("10.00666666666666666666666667") and type(s.vwap) is Decimal


def test_book_sides_update_independently():
    """Each book side updates on its own; an empty side keeps its old value.

    Design: coder call #6 (spec 5.4 step 4).
    Implementation: full book, then ask-only, then empty, then bid without sizes.
    Example: an ask-only book keeps the earlier best bid 29.75.
    """
    book = QuoteBook()
    book.replay([_bidask(bid_price=["29.75"], bid_volume=[337], ask_price=["29.8"], ask_volume=[37]),
                 _bidask(ask_price=["29.85"], ask_volume=[5])])
    s = book.summary("2890")
    assert (s.best_bid, s.best_bid_volume, s.best_ask, s.best_ask_volume, s.mid) == (
        Decimal("29.75"), 337, Decimal("29.85"), 5, Decimal("29.8"))
    book.replay([_bidask()])
    assert book.summary("2890") == s
    book.replay([_bidask(bid_price=["29.7"])])
    s = book.summary("2890")
    assert (s.best_bid, s.best_bid_volume) == (Decimal("29.7"), None)


def test_unknown_code_raises_named_error():
    """An unknown code raises ``UnknownCodeError`` naming it (R4).

    Design: no silent empty summary; ``KeyError`` subclass with a plain message.
    Implementation: asks an empty book for ``9999``.
    Example: ``unknown code '9999' (no accepted common-stock events)``.
    """
    with pytest.raises(UnknownCodeError) as err:
        QuoteBook().summary("9999")
    assert isinstance(err.value, KeyError)
    assert str(err.value) == "unknown code '9999' (no accepted common-stock events)"


def test_summary_to_dict_is_json_ready():
    """``to_dict`` gives JSON-ready values in the fixed field order.

    Design: Decimals become exact strings, tuples become lists (spec 5.4).
    Implementation: official tick plus book, then a literal comparison.
    Example: ``"vwap": "29.9"``.
    """
    book = QuoteBook()
    book.replay([_official_tick(), _official_bidask()])
    d = book.summary("2890").to_dict()
    assert list(d) == ["code", "intraday_odd", "trade_count", "volume", "notional", "vwap", "last_price",
                       "last_exchange", "last_datetime", "tick_type", "best_bid", "best_ask",
                       "best_bid_volume", "best_ask_volume", "mid", "suspended"]
    assert d == {"code": "2890", "intraday_odd": False, "trade_count": 1, "volume": 1,
                 "notional": "29900", "vwap": "29.9", "last_price": "29.9", "last_exchange": "TSE",
                 "last_datetime": [2026, 5, 21, 9, 20, 39, 959231], "tick_type": 1,
                 "best_bid": "29.75", "best_ask": "29.8", "best_bid_volume": 337, "best_ask_volume": 37,
                 "mid": "29.775", "suspended": False}
    assert json.loads(json.dumps(d)) == d


def test_summaries_are_sorted_by_code():
    """``summaries()`` lists books sorted by code.

    Design: stable CLI row order regardless of arrival order.
    Implementation: replays 2890 before 2330.
    Example: ``["2330", "2890"]``.
    """
    book = QuoteBook()
    book.replay([_tick(code="2890", close="29.9", volume=1), _tick(code="2330", close="1085", volume=1)])
    assert [s.code for s in book.summaries()] == ["2330", "2890"]


def test_replay_rejects_unknown_event_types():
    """``replay`` refuses anything that is not a tick or book event.

    Design: a dict or other object would otherwise be silently dropped.
    Implementation: replays a plain dict.
    Example: ``replay([{"code": "2890"}])`` raises ``TypeError``.
    """
    with pytest.raises(TypeError):
        QuoteBook().replay([{"code": "2890"}])


def test_simtrade_ticks_and_books_are_ignored():
    """TASK section 5 test 4: simtrade ticks and books change nothing (R3).

    Design: a simulated event is ignored completely, including ``suspend``,
    and never makes a code known.
    Implementation: replays simtrade.jsonl (real tick and book mixed with
    simulated ones, plus a simtrade-only code 2330).
    Example: the 100-lot simulated tick at 31.0 is not counted.
    """
    book = _replayed("simtrade.jsonl")
    s = book.summary("2890")
    assert (s.trade_count, s.volume, s.notional, s.vwap) == (1, 1, Decimal("29900"), Decimal("29.9"))
    assert (s.last_price, s.tick_type, s.suspended) == (Decimal("29.9"), 1, False)
    assert (s.best_bid, s.best_ask, s.best_bid_volume, s.best_ask_volume, s.mid) == (
        Decimal("29.75"), Decimal("29.8"), 337, 37, Decimal("29.775"))
    for odd in (False, True):
        with pytest.raises(UnknownCodeError):
            book.summary("2330", intraday_odd=odd)


def test_intraday_odd_ticks_do_not_mix_into_common_stock():
    """TASK section 5 test 5: odd-lot events stay in their own book (R2).

    Design: odd-lot volume is in shares (multiplier 1); common is in lots.
    Implementation: replays odd_lot.jsonl and checks both books.
    Example: common volume 2 lots, odd-lot volume 300 shares.
    """
    book = _replayed("odd_lot.jsonl")
    c = book.summary("2890")
    assert (c.intraday_odd, c.trade_count, c.volume, c.notional, c.vwap, c.last_price) == (
        False, 1, 2, Decimal("59800"), Decimal("29.9"), Decimal("29.9"))
    assert (c.best_bid, c.best_ask, c.mid) == (Decimal("29.75"), Decimal("29.8"), Decimal("29.775"))
    o = book.summary("2890", intraday_odd=True)
    assert (o.intraday_odd, o.trade_count, o.volume, o.notional, o.vwap, o.last_price) == (
        True, 1, 300, Decimal("8955"), Decimal("29.85"), Decimal("29.85"))
    assert (o.best_bid, o.best_ask, o.best_bid_volume, o.best_ask_volume, o.mid) == (
        Decimal("29.65"), Decimal("29.85"), 1200, 800, Decimal("29.75"))
    assert [(s.code, s.intraday_odd) for s in book.summaries()] == [("2890", False), ("2890", True)]


def test_odd_lot_book_unknown_names_the_book():
    """An odd-lot lookup with no odd-lot events names the odd-lot book.

    Design: R4 per book; common events do not make the odd-lot book known.
    Implementation: replays only the official common tick.
    Example: ``unknown code '2890' (no accepted odd-lot events)``.
    """
    book = QuoteBook()
    book.replay([_official_tick()])
    with pytest.raises(UnknownCodeError) as err:
        book.summary("2890", intraday_odd=True)
    assert str(err.value) == "unknown code '2890' (no accepted odd-lot events)"


def test_accepted_zero_volume_tick_sets_suspension_and_tick_type():
    """A zero-volume tick is accepted: it sets suspension and tick type (R3).

    Design: "still record the event but mark the book suspended"; a later
    accepted event with ``suspend=False`` clears it.
    Implementation: a suspended zero-volume tick, then an unsuspended book.
    Example: ``suspended`` goes ``True`` then ``False``; ``trade_count`` stays 0.
    """
    book = QuoteBook()
    book.replay([_tick(close="29.9", volume=0, tick_type=2, suspend=True)])
    s = book.summary("2890")
    assert (s.suspended, s.tick_type, s.trade_count, s.last_price) == (True, 2, 0, None)
    book.replay([_bidask(suspend=False)])
    assert book.summary("2890").suspended is False


def test_bad_payload_leaves_book_unchanged():
    """A payload that fails validation changes nothing (coder call #15).

    Design: validate before mutating, so a bad live event cannot half-create
    a book.
    Implementation: a tick missing ``close``, then one with ``close="abc"``.
    Example: after both errors ``summary("2890")`` still raises ``UnknownCodeError``.
    """
    book = QuoteBook()
    with pytest.raises(AttributeError):
        book.on_tick("TSE", SimpleNamespace(code="2890", volume=1))
    with pytest.raises(EventError):
        book.on_tick("TSE", SimpleNamespace(code="2890", close="abc", volume=1))
    with pytest.raises(UnknownCodeError):
        book.summary("2890")


def test_duck_typed_float_payloads_become_decimals():
    """Float prices from duck-typed payloads are stored as exact Decimals.

    Design: the "no binary float" anti-goal holds for live callbacks too
    (spec 5.3); callbacks use the shared ``from_dict`` converters.
    Implementation: ``SimpleNamespace`` tick and book with float prices.
    Example: ``close=29.9`` becomes ``Decimal("29.9")``.
    """
    book = QuoteBook()
    book.on_tick("TSE", SimpleNamespace(code="2890", close=29.9, volume=1, amount=None, datetime=None))
    book.on_bidask("TSE", SimpleNamespace(code="2890", bid_price=[29.75], bid_volume=[337],
                                          ask_price=[29.8], ask_volume=[37]))
    s = book.summary("2890")
    assert (s.last_price, s.vwap, s.best_bid, s.mid) == (Decimal("29.9"), Decimal("29.9"), Decimal("29.75"), Decimal("29.775"))
    assert all(type(v) is Decimal for v in (s.last_price, s.notional, s.vwap, s.best_bid, s.best_ask, s.mid))


def test_book_math_ignores_the_callers_decimal_context():  # final review I1
    """Book arithmetic uses its own precision-28 context, not the caller's.

    Design: spec 5.4 #12 fixes precision 28 and ROUND_HALF_EVEN; a host app
    that lowers precision or traps ``Inexact`` must not change or break the
    book (final review I1).
    Implementation: replays the Review Focus 3 ticks and reads the summary
    inside a precision-4 context that traps ``Inexact``.
    Example: VWAP is still ``10.00666666666666666666666667``.
    """
    with decimal.localcontext() as ctx:
        ctx.prec = 4
        ctx.traps[decimal.Inexact] = True
        book = QuoteBook()
        book.replay([_tick(close="10", volume=1), _tick(close="10.01", volume=2)])
        s = book.summary("2890")
    assert s.notional == Decimal("30020")
    assert s.vwap == Decimal("10.00666666666666666666666667")
