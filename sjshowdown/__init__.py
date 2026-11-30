"""Offline, Shioaji-shaped stock quote book.

Example:
    >>> from sjshowdown import QuoteBook, TickSTKv1
    >>> book = QuoteBook()
    >>> book.replay([TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1})])
    >>> book.summary("2890").volume
    1
"""

from .book import QuoteBook, QuoteSummary, UnknownCodeError
from .events import BadEventError, BidAskSTKv1, TickSTKv1, read_jsonl

__all__ = [
    "TickSTKv1",
    "BidAskSTKv1",
    "BadEventError",
    "read_jsonl",
    "QuoteBook",
    "QuoteSummary",
    "UnknownCodeError",
]
