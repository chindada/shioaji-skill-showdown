"""The quote book: per-code aggregation of Shioaji-shaped ticks and books."""

from __future__ import annotations

from dataclasses import dataclass, fields
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .events import BidAskSTKv1, TickSTKv1


class UnknownCodeError(LookupError):
    """Raised by ``QuoteBook.summary`` for a code its board has never accepted.

    Example:
        >>> from sjshowdown import QuoteBook
        >>> QuoteBook().summary("9999")
        Traceback (most recent call last):
        sjshowdown.book.UnknownCodeError: unknown code: '9999'
    """


@dataclass(frozen=True)
class QuoteSummary:
    """An immutable snapshot of one code's aggregates.

    Invariant: ``vwap == notional / (volume * lot_size)``. ``notional`` is in
    NTD and ``volume`` is in the board's native unit (lots of 1000 shares on the
    common-stock board, shares on the odd-lot board), so ``vwap`` is NTD per
    share, the same unit as ``last_price``. ``vwap`` is None while volume is 0.

    Example:
        >>> from sjshowdown import QuoteBook, TickSTKv1
        >>> book = QuoteBook()
        >>> book.replay([TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1, "amount": "29900"})])
        >>> summary = book.summary("2890")
        >>> summary.notional, summary.vwap
        (Decimal('29900'), Decimal('29.9'))
    """

    code: str
    trade_count: int
    volume: int
    notional: Decimal
    vwap: Optional[Decimal]
    last_price: Optional[Decimal]
    last_exchange: Optional[str]
    last_datetime: Optional[Tuple[int, ...]]
    last_tick_type: Optional[int]
    best_bid: Optional[Decimal]
    best_ask: Optional[Decimal]
    best_bid_volume: Optional[int]
    best_ask_volume: Optional[int]
    mid: Optional[Decimal]
    suspended: bool

    def to_dict(self) -> Dict[str, Any]:
        """Return the fields as a plain dict in field order, keeping Decimal and tuple values.

        Example:
            >>> from sjshowdown import QuoteBook, TickSTKv1
            >>> book = QuoteBook()
            >>> book.replay([TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1})])
            >>> book.summary("2890").to_dict()["last_price"]
            Decimal('29.9')
        """
        return {item.name: getattr(self, item.name) for item in fields(self)}


def _exchange_name(exchange: Any) -> Optional[str]:
    """Normalize an exchange to its short name: an enum's ``.value``, else ``str()``.

    Example:
        >>> _exchange_name("TSE")
        'TSE'
    """
    if exchange is None:
        return None
    return str(getattr(exchange, "value", exchange))


def _top_of_side(prices: Sequence[Decimal], sizes: Sequence[int]) -> Optional[Tuple[Decimal, Optional[int]]]:
    """Return ``(best price, best size)`` for one book side, or None if the side is empty.

    The size is None when the side has prices but no sizes.

    Example:
        >>> _top_of_side([Decimal("29.75"), Decimal("29.7")], [])
        (Decimal('29.75'), None)
    """
    if not prices:
        return None
    return prices[0], (sizes[0] if sizes else None)


# Shares per volume unit: common-stock volume is in lots of 1000 shares,
# intraday odd-lot volume is already in shares.
_LOT_SIZE = {False: 1000, True: 1}


class _Board:
    """Mutable running state for one ``(code, intraday_odd)`` board."""

    def __init__(self, code: str, intraday_odd: bool) -> None:
        self.code = code
        self.lot_size = _LOT_SIZE[intraday_odd]
        self.trade_count = 0
        self.volume = 0
        self.notional = Decimal("0")
        self.last_price: Optional[Decimal] = None
        self.last_exchange: Optional[str] = None
        self.last_datetime: Optional[Tuple[int, ...]] = None
        self.last_tick_type: Optional[int] = None
        self.suspended = False
        self.best_bid: Optional[Decimal] = None
        self.best_ask: Optional[Decimal] = None
        self.best_bid_volume: Optional[int] = None
        self.best_ask_volume: Optional[int] = None

    def apply_tick(self, exchange_name: Optional[str], tick: Any) -> None:
        """Apply one accepted (non-simtrade) tick; only ``volume > 0`` counts as a trade."""
        self.last_tick_type = getattr(tick, "tick_type", 0)
        self.suspended = getattr(tick, "suspend", False)
        if tick.volume <= 0:
            return
        amount = getattr(tick, "amount", None)
        self.trade_count += 1
        self.volume += tick.volume
        if amount is not None:
            self.notional += amount
        else:
            self.notional += tick.close * tick.volume * self.lot_size
        self.last_price = tick.close
        self.last_exchange = exchange_name
        self.last_datetime = getattr(tick, "datetime", None)

    def apply_bidask(self, bidask: Any) -> None:
        """Apply one accepted (non-simtrade) book; an empty side keeps its previous best."""
        self.suspended = getattr(bidask, "suspend", False)
        bid = _top_of_side(getattr(bidask, "bid_price", []), getattr(bidask, "bid_volume", []))
        if bid is not None:
            self.best_bid, self.best_bid_volume = bid
        ask = _top_of_side(getattr(bidask, "ask_price", []), getattr(bidask, "ask_volume", []))
        if ask is not None:
            self.best_ask, self.best_ask_volume = ask

    def snapshot(self) -> QuoteSummary:
        """Build the immutable summary, deriving ``vwap`` and ``mid`` now."""
        both_sides = self.best_bid is not None and self.best_ask is not None
        return QuoteSummary(
            code=self.code,
            trade_count=self.trade_count,
            volume=self.volume,
            notional=self.notional,
            vwap=self.notional / (self.volume * self.lot_size) if self.volume else None,
            last_price=self.last_price,
            last_exchange=self.last_exchange,
            last_datetime=self.last_datetime,
            last_tick_type=self.last_tick_type,
            best_bid=self.best_bid,
            best_ask=self.best_ask,
            best_bid_volume=self.best_bid_volume,
            best_ask_volume=self.best_ask_volume,
            mid=(self.best_bid + self.best_ask) / 2 if both_sides else None,
            suspended=self.suspended,
        )


class QuoteBook:
    """Aggregates Shioaji-shaped stock events per code, on a common-stock board
    and a separate intraday odd-lot board.

    Simtrade (trial-match) events are ignored entirely. Not thread-safe:
    Shioaji delivers callbacks on its own thread, so callers that also read
    summaries from another thread must serialize access themselves.

    Example:
        >>> from sjshowdown import QuoteBook, TickSTKv1
        >>> book = QuoteBook()
        >>> book.replay([TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1})])
        >>> book.summary("2890").last_price
        Decimal('29.9')
    """

    def __init__(self) -> None:
        self._boards: Dict[Tuple[str, bool], _Board] = {}

    def bind(self, api: Any) -> None:
        """Register ``on_tick`` / ``on_bidask`` through Shioaji's traditional setters.

        Example (with a logged-in ``api = shioaji.Shioaji(...)``, never in tests)::

            book = QuoteBook()
            book.bind(api)  # set_on_tick_stk_v1_callback + set_on_bidask_stk_v1_callback
        """
        api.set_on_tick_stk_v1_callback(self.on_tick)
        api.set_on_bidask_stk_v1_callback(self.on_bidask)

    def on_tick(self, exchange: Any, tick: Any) -> None:
        """Tick callback with Shioaji's positional ``(exchange, tick)`` signature.

        ``tick`` is duck-typed: a live Shioaji ``TickSTKv1`` works as-is, and
        missing optional attributes take the loader defaults.
        """
        if getattr(tick, "simtrade", False):
            return
        board = self._board(tick.code, getattr(tick, "intraday_odd", False))
        board.apply_tick(_exchange_name(exchange), tick)

    def on_bidask(self, exchange: Any, bidask: Any) -> None:
        """Bid/ask callback with Shioaji's positional ``(exchange, bidask)`` signature.

        ``bidask`` is duck-typed like ``on_tick``'s payload.
        """
        if getattr(bidask, "simtrade", False):
            return
        self._board(bidask.code, getattr(bidask, "intraday_odd", False)).apply_bidask(bidask)

    def _board(self, code: str, intraday_odd: bool) -> _Board:
        """Return the board for ``(code, intraday_odd)``, creating it on first use."""
        key = (code, bool(intraday_odd))
        if key not in self._boards:
            self._boards[key] = _Board(code, key[1])
        return self._boards[key]

    def replay(self, events: Iterable[Any]) -> None:
        """Feed recorded events, in order, through the same callbacks ``bind`` registers.

        Each event's own ``exchange`` is passed as the positional argument.
        Raises ``TypeError`` for anything that is not a ``TickSTKv1`` or ``BidAskSTKv1``.
        """
        for event in events:
            if isinstance(event, TickSTKv1):
                self.on_tick(event.exchange, event)
            elif isinstance(event, BidAskSTKv1):
                self.on_bidask(event.exchange, event)
            else:
                raise TypeError(f"not a TickSTKv1 or BidAskSTKv1 event: {event!r}")

    def codes(self) -> List[str]:
        """Return the codes known on the common-stock board, sorted.

        Example:
            >>> from sjshowdown import QuoteBook, read_jsonl
            >>> book = QuoteBook()
            >>> book.replay(read_jsonl("testdata/session.jsonl"))
            >>> book.codes()
            ['2330', '2890']
        """
        return sorted(code for code, intraday_odd in self._boards if not intraday_odd)

    def summary(self, code: str, *, intraday_odd: bool = False) -> QuoteSummary:
        """Return a fresh snapshot of ``code``'s common-stock board, or its odd-lot board.

        Raises ``UnknownCodeError`` if that board has never accepted an event for ``code``.

        Example:
            >>> from sjshowdown import QuoteBook, read_jsonl
            >>> book = QuoteBook()
            >>> book.replay(read_jsonl("testdata/session.jsonl"))
            >>> book.summary("2890", intraday_odd=True).vwap
            Decimal('29.92')
        """
        board = self._boards.get((code, intraday_odd))
        if board is None:
            board_note = " (intraday_odd=True)" if intraday_odd else ""
            raise UnknownCodeError(f"unknown code: {code!r}{board_note}")
        return board.snapshot()
