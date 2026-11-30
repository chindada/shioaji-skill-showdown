"""Offline, Shioaji-shaped stock quote book.

Design: the public API re-exported here is the spec's section 5.8 list, so
callers never import from internal modules.

Example::

    >>> from sjshowdown import TickSTKv1
    >>> TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1}).volume
    1
"""

from __future__ import annotations

from .book import SHARES_PER_LOT, QuoteBook, QuoteSummary, UnknownCodeError
from .events import BidAskSTKv1, EventError, TickSTKv1
from .jsonl import load_jsonl, parse_event

__all__ = [
    "SHARES_PER_LOT",
    "BidAskSTKv1",
    "EventError",
    "QuoteBook",
    "QuoteSummary",
    "TickSTKv1",
    "UnknownCodeError",
    "load_jsonl",
    "parse_event",
]
