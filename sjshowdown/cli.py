"""Command-line entry point: replay a JSONL session and print the common-stock summaries."""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, DecimalException
from typing import Any, List, NamedTuple, Optional, Sequence

from .book import QuoteBook, QuoteSummary
from .events import BadEventError, read_jsonl

class Column(NamedTuple):
    """One table column: its header, the ``QuoteSummary`` field it shows, and its alignment."""

    header: str
    field: str
    right_aligned: bool


# The default table's columns, in order (SPEC CLI decisions).
_COLUMNS = [
    Column("code", "code", False),
    Column("exchange", "last_exchange", False),
    Column("trades", "trade_count", True),
    Column("volume", "volume", True),
    Column("notional", "notional", True),
    Column("vwap", "vwap", True),
    Column("last", "last_price", True),
    Column("bid", "best_bid", True),
    Column("bid_vol", "best_bid_volume", True),
    Column("ask", "best_ask", True),
    Column("ask_vol", "best_ask_volume", True),
    Column("mid", "mid", True),
    Column("suspended", "suspended", False),
]


def _cell(value: Any) -> str:
    """Render one table cell: ``-`` for None, ``yes``/``no`` for booleans, else ``str()``."""
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def _table(summaries: List[QuoteSummary]) -> str:
    """Render summaries as a space-padded table with a header and a dashes separator row."""
    rows = [[_cell(getattr(summary, column.field)) for column in _COLUMNS] for summary in summaries]
    widths = [max([len(column.header)] + [len(row[i]) for row in rows]) for i, column in enumerate(_COLUMNS)]

    def line(cells: List[str]) -> str:
        padded = [
            cell.rjust(width) if column.right_aligned else cell.ljust(width)
            for cell, width, column in zip(cells, widths, _COLUMNS)
        ]
        return "  ".join(padded).rstrip()

    lines = [line([column.header for column in _COLUMNS]), "  ".join("-" * width for width in widths)]
    lines.extend(line(row) for row in rows)
    return "\n".join(lines) + "\n"


def _json_default(value: Any) -> Any:
    """Encode Decimals as exact strings (never floats); other non-JSON values are errors."""
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(f"not JSON serializable: {value!r}")


def _json(summaries: List[QuoteSummary]) -> str:
    """Render summaries as an indented JSON array of their ``to_dict()`` forms."""
    return json.dumps([summary.to_dict() for summary in summaries], indent=2, default=_json_default) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the CLI and return its exit code: 0 success, 1 bad input, 2 usage error.

    Example (shell)::

        $ python -m sjshowdown testdata/session.jsonl --json
    """
    parser = argparse.ArgumentParser(prog="sjshowdown", description=__doc__)
    parser.add_argument("path", help="JSONL session of tick / bid_ask events")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_request:  # argparse exits 2 on usage errors and 0 for --help
        return int(exit_request.code or 0)

    try:
        events = read_jsonl(args.path)
    except (BadEventError, OSError, UnicodeDecodeError) as error:
        sys.stderr.write(f"sjshowdown: {error}\n")
        return 1

    book = QuoteBook()
    try:
        book.replay(events)
        summaries = [book.summary(code) for code in book.codes()]
    except DecimalException as error:  # e.g. close 1e999999 overflows close * volume * lot size
        sys.stderr.write(f"sjshowdown: {args.path}: value out of range while aggregating ({type(error).__name__})\n")
        return 1
    sys.stdout.write(_json(summaries) if args.json else _table(summaries))
    return 0
