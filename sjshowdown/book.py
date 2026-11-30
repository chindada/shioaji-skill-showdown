"""Per-code quote book fed by Shioaji-shaped stock callbacks.

Design: one small mutable state per book, updated in O(1) by the official
positional callbacks ``on_tick(exchange, tick)`` and
``on_bidask(exchange, bidask)``; ``replay`` drives those same methods. Money
follows lead ruling R1: ``notional`` is NTD and ``vwap`` is a per-share price,
using ``SHARES_PER_LOT`` because common-stock volume is in lots. A lock guards
state because Shioaji delivers callbacks on its own thread.

Example::

    >>> book = QuoteBook()
    >>> book.replay(load_jsonl("testdata/session.jsonl"))
    >>> book.summary("2890").vwap
    Decimal('29.9')
"""

from __future__ import annotations

import dataclasses
import decimal
import threading
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .events import (
    BidAskSTKv1,
    EventError,
    TickSTKv1,
    to_bool,
    to_code,
    to_decimal,
    to_exchange,
    to_int,
    to_int_tuple,
    to_optional_decimal,
)

SHARES_PER_LOT = 1000

# Spec 5.4 #12: precision 28, ROUND_HALF_EVEN, never quantized. A private
# context keeps the book's money math independent of whatever decimal context
# the calling thread (a host app, Shioaji's callback thread) has set
# (final review I1). Example: _CTX.divide(Decimal("30020"), 3000) gives
# Decimal("10.00666666666666666666666667") even inside a precision-4 context.
_CTX = decimal.Context(
    prec=28,
    rounding=decimal.ROUND_HALF_EVEN,
    traps=[decimal.InvalidOperation, decimal.DivisionByZero, decimal.Overflow],
)


def _multiplier(intraday_odd: bool) -> int:
    """Return shares per volume unit for a book (R1).

    Design: common-stock volume is in lots of 1000 shares; intraday odd-lot
    volume is already in shares.
    Implementation: a conditional on the book flag.
    Example: ``_multiplier(False)`` is ``1000``; ``_multiplier(True)`` is ``1``.
    """
    return 1 if intraday_odd else SHARES_PER_LOT


def _first(value: Any, field: str, convert: Any) -> Any:
    """Return ``convert(value[0])`` for a non-empty list, else ``None``.

    Design: only index 0 of a book side matters (spec 5.3); ``None`` or an
    empty list means the side is empty.
    Implementation: list/tuple check, then the shared converter on item 0.
    Example: ``_first([29.75], "bid_price", to_decimal)`` is ``Decimal("29.75")``.
    """
    if value is None:
        return None
    if not isinstance(value, (list, tuple)):
        raise EventError(f"{field} must be a list, got {value!r}")
    return convert(value[0], field) if value else None


class UnknownCodeError(KeyError):
    """No accepted event exists for a code in the requested book (R4).

    Design: a ``KeyError`` subclass, so ``except KeyError`` callers keep
    working, but with a plain readable message instead of KeyError's quoting.
    Implementation: stores ``code`` and ``intraday_odd`` and formats them in
    ``__str__``.
    Example: ``str(UnknownCodeError("9999"))`` is
    ``"unknown code '9999' (no accepted common-stock events)"``.
    """

    def __init__(self, code: str, intraday_odd: bool = False) -> None:
        """Record which code and which book were missing.

        Design: the message must name both so the caller can tell books apart.
        Implementation: passes ``code`` to ``KeyError`` and keeps attributes.
        Example: ``UnknownCodeError("2890", intraday_odd=True).intraday_odd`` is ``True``.
        """
        super().__init__(code)
        self.code = code
        self.intraday_odd = intraday_odd

    def __str__(self) -> str:
        """Return the plain message naming the code and the book.

        Design: avoids ``KeyError``'s repr-style quoting of the whole message.
        Implementation: f-string over the stored attributes.
        Example: ``unknown code '2890' (no accepted odd-lot events)``.
        """
        board = "odd-lot" if self.intraday_odd else "common-stock"
        return f"unknown code {self.code!r} (no accepted {board} events)"


def _jsonable(value: Any) -> Any:
    """Convert one summary value into a JSON-ready value.

    Design: Decimals must stay exact, so they become strings, never numbers.
    Implementation: ``Decimal`` to ``str``, tuple to list, others unchanged.
    Example: ``_jsonable(Decimal("29.9"))`` returns ``"29.9"``.
    """
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, tuple):
        return list(value)
    return value


@dataclasses.dataclass(frozen=True)
class QuoteSummary:
    """A read-only snapshot of one book (spec 5.4 field list and order).

    Design: a frozen dataclass so callers cannot mutate the book through it;
    the field order is also the JSON key order.
    Implementation: plain fields; ``to_dict`` converts for JSON output.
    Example: ``book.summary("2890").to_dict()["vwap"]`` is ``"29.9"``.
    """

    code: str
    intraday_odd: bool
    trade_count: int
    volume: int
    notional: Decimal
    vwap: Optional[Decimal]
    last_price: Optional[Decimal]
    last_exchange: Optional[str]
    last_datetime: Optional[Tuple[int, ...]]
    tick_type: Optional[int]
    best_bid: Optional[Decimal]
    best_ask: Optional[Decimal]
    best_bid_volume: Optional[int]
    best_ask_volume: Optional[int]
    mid: Optional[Decimal]
    suspended: bool

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-ready dict in field order.

        Design: the CLI's ``--json`` output; exact Decimals as strings.
        Implementation: ``dataclasses.fields`` order with ``_jsonable`` values.
        Example: ``{"code": "2890", ..., "mid": "29.775", "suspended": False}``.
        """
        return {f.name: _jsonable(getattr(self, f.name)) for f in dataclasses.fields(self)}


class _BookState:
    """Mutable running totals for one book.

    Design: internal to ``QuoteBook``; holds raw totals and derives VWAP and
    mid only when a summary is taken.
    Implementation: ``__slots__`` attributes initialised to spec #8 defaults.
    Example: ``_BookState("2890", False).trade_count`` is ``0``.
    """

    __slots__ = ("code", "intraday_odd", "trade_count", "volume", "notional", "last_price",
                 "last_exchange", "last_datetime", "tick_type", "best_bid", "best_ask",
                 "best_bid_volume", "best_ask_volume", "suspended")

    def __init__(self, code: str, intraday_odd: bool) -> None:
        """Start a book with every count at zero and every price unknown.

        Design: spec #8 defaults for a known book with no data yet.
        Implementation: plain attribute assignment.
        Example: ``_BookState("2890", False).notional == Decimal("0")``.
        """
        self.code = code
        self.intraday_odd = intraday_odd
        self.trade_count = 0
        self.volume = 0
        self.notional = Decimal("0")
        self.last_price: Optional[Decimal] = None
        self.last_exchange: Optional[str] = None
        self.last_datetime: Optional[Tuple[int, ...]] = None
        self.tick_type: Optional[int] = None
        self.best_bid: Optional[Decimal] = None
        self.best_ask: Optional[Decimal] = None
        self.best_bid_volume: Optional[int] = None
        self.best_ask_volume: Optional[int] = None
        self.suspended = False

    def snapshot(self) -> QuoteSummary:
        """Return the summary, deriving VWAP and mid (R1).

        Design: ``vwap = notional / (volume * multiplier)`` is a per-share
        price, with the multiplier of this book; ``mid`` needs both sides.
        Implementation: Decimal arithmetic under the book's private ``_CTX``
        (precision 28, ``ROUND_HALF_EVEN``), not the caller's context.
        Example: notional 29900 over 1 lot gives ``vwap == Decimal("29.9")``.
        """
        multiplier = _multiplier(self.intraday_odd)
        vwap = _CTX.divide(self.notional, self.volume * multiplier) if self.volume > 0 else None
        mid = None
        if self.best_bid is not None and self.best_ask is not None:
            mid = _CTX.divide(_CTX.add(self.best_bid, self.best_ask), 2)
        return QuoteSummary(
            code=self.code, intraday_odd=self.intraday_odd, trade_count=self.trade_count,
            volume=self.volume, notional=self.notional, vwap=vwap, last_price=self.last_price,
            last_exchange=self.last_exchange, last_datetime=self.last_datetime, tick_type=self.tick_type,
            best_bid=self.best_bid, best_ask=self.best_ask, best_bid_volume=self.best_bid_volume,
            best_ask_volume=self.best_ask_volume, mid=mid, suspended=self.suspended,
        )


class QuoteBook:
    """Aggregates ticks and five-level books into per-code summaries.

    Design: callbacks keep the official positional shapes, so ``bind(api)``
    can register them on a real client; ``replay`` calls the same methods.
    Common-stock and odd-lot events never share a book (R2).
    Implementation: a dict of ``_BookState`` keyed by ``(code, intraday_odd)``,
    under a lock.
    Example: ``QuoteBook().replay([tick]); book.summary("2890")``.
    """

    def __init__(self) -> None:
        """Create an empty book.

        Design: no code is known until an event arrives (R4).
        Implementation: an empty state dict and a lock.
        Example: ``QuoteBook().summaries() == []``.
        """
        self._lock = threading.Lock()
        self._books: Dict[Tuple[str, bool], _BookState] = {}

    def _state(self, code: str, intraday_odd: bool) -> _BookState:
        """Return the state for a book, creating it (caller holds the lock).

        Design: creating the state is what makes a code known (R3).
        Implementation: ``dict.setdefault`` on the ``(code, intraday_odd)`` key.
        Example: ``self._state("2890", False).code`` is ``"2890"``.
        """
        return self._books.setdefault((code, intraday_odd), _BookState(code, intraday_odd))

    def bind(self, api: Any) -> None:
        """Register this book's callbacks on a Shioaji-like client.

        Design: the traditional setters from the official docs; the bound
        methods already have the positional ``(exchange, payload)`` shape.
        Implementation: two setter calls, no return value.
        Example: ``book.bind(api)`` then ``api.subscribe(contract, quote_type="tick")``.
        """
        api.set_on_tick_stk_v1_callback(self.on_tick)
        api.set_on_bidask_stk_v1_callback(self.on_bidask)

    def on_tick(self, exchange: Any, tick: Any) -> None:
        """Tick callback with the official ``(exchange, tick)`` signature.

        Design: simtrade ticks are ignored completely; every other tick is
        accepted and sets ``suspended`` and ``tick_type`` (R3); trades
        aggregate only when ``volume > 0``, with notional preferring
        ``amount`` over ``close * volume * multiplier`` (R1). ``last_exchange``
        is the positional ``exchange`` argument, falling back to the payload's
        ``exchange``, both normalized by ``to_exchange`` (R6). Every value is
        normalized with the shared converters and computed before any state
        changes (#15), so a bad payload leaves the book untouched.
        Implementation: read and convert, compute, then update under the lock.
        Example: ``book.on_tick("TSE", TickSTKv1.from_dict({...}))``.
        """
        if to_bool(getattr(tick, "simtrade", False), "simtrade"):
            return
        code = to_code(tick.code)
        odd = to_bool(getattr(tick, "intraday_odd", False), "intraday_odd")
        suspend = to_bool(getattr(tick, "suspend", False), "suspend")
        raw_tick_type = getattr(tick, "tick_type", 0)
        tick_type = 0 if raw_tick_type is None else to_int(raw_tick_type, "tick_type")
        volume = to_int(tick.volume, "volume")
        close = to_decimal(tick.close, "close")
        amount = to_optional_decimal(getattr(tick, "amount", None), "amount")
        last_datetime = to_int_tuple(getattr(tick, "datetime", None), "datetime")
        last_exchange = to_exchange(exchange)
        if last_exchange is None:
            last_exchange = to_exchange(getattr(tick, "exchange", None))
        notional = Decimal("0")
        if volume > 0:
            if amount is not None:
                notional = amount
            else:
                notional = _CTX.multiply(_CTX.multiply(close, volume), _multiplier(odd))
        with self._lock:
            existing = self._books.get((code, odd))
            # The new total is computed before any state is created or changed (#15).
            new_notional = _CTX.add(existing.notional if existing is not None else Decimal("0"), notional)
            state = existing if existing is not None else self._state(code, odd)
            state.suspended = suspend
            state.tick_type = tick_type
            if volume > 0:
                state.trade_count += 1
                state.volume += volume
                state.notional = new_notional
                state.last_price = close
                state.last_exchange = last_exchange
                state.last_datetime = last_datetime

    def on_bidask(self, exchange: Any, bidask: Any) -> None:
        """Book callback with the official ``(exchange, bidask)`` signature.

        Design: simtrade books are ignored completely; every other book is
        accepted and sets ``suspended`` (R3). Each side updates independently
        from a non-empty price list, and an empty side keeps its previous
        value (coder call #6). Values are normalized before any state changes.
        Implementation: index 0 of each list via ``_first``, then the update.
        Example: ``book.on_bidask("TSE", BidAskSTKv1.from_dict({...}))``.
        """
        if to_bool(getattr(bidask, "simtrade", False), "simtrade"):
            return
        code = to_code(bidask.code)
        odd = to_bool(getattr(bidask, "intraday_odd", False), "intraday_odd")
        suspend = to_bool(getattr(bidask, "suspend", False), "suspend")
        best_bid = _first(getattr(bidask, "bid_price", None), "bid_price", to_decimal)
        best_bid_volume = _first(getattr(bidask, "bid_volume", None), "bid_volume", to_int)
        best_ask = _first(getattr(bidask, "ask_price", None), "ask_price", to_decimal)
        best_ask_volume = _first(getattr(bidask, "ask_volume", None), "ask_volume", to_int)
        with self._lock:
            state = self._state(code, odd)
            state.suspended = suspend
            if best_bid is not None:
                state.best_bid = best_bid
                state.best_bid_volume = best_bid_volume
            if best_ask is not None:
                state.best_ask = best_ask
                state.best_ask_volume = best_ask_volume

    def replay(self, events: Iterable[Any]) -> None:
        """Feed events through the same callbacks a live client would call.

        Design: fixtures and live data share one code path.
        Implementation: dispatch on the event class; anything else is a
        ``TypeError``.
        Example: ``book.replay(load_jsonl("testdata/session.jsonl"))``.
        """
        for event in events:
            if isinstance(event, TickSTKv1):
                self.on_tick(event.exchange, event)
            elif isinstance(event, BidAskSTKv1):
                self.on_bidask(event.exchange, event)
            else:
                raise TypeError(f"replay expects TickSTKv1 or BidAskSTKv1, got {type(event).__name__}")

    def summary(self, code: str, intraday_odd: bool = False) -> QuoteSummary:
        """Return the summary for one book, or raise ``UnknownCodeError``.

        Design: R4 per book; ``intraday_odd=True`` selects the odd-lot book (R2).
        Implementation: dict lookup under the lock, then ``snapshot``.
        Example: ``book.summary("2890", intraday_odd=True).volume``.
        """
        key = (code, bool(intraday_odd))
        with self._lock:
            state = self._books.get(key)
            if state is None:
                raise UnknownCodeError(code, key[1])
            return state.snapshot()

    def summaries(self) -> List[QuoteSummary]:
        """Return every known book's summary, sorted by ``(code, intraday_odd)``.

        Design: a stable order for the CLI; common before odd lot per code.
        Implementation: sorted snapshot of all states under the lock.
        Example: ``[(s.code, s.intraday_odd) for s in book.summaries()]``.
        """
        with self._lock:
            return [self._books[key].snapshot() for key in sorted(self._books)]
