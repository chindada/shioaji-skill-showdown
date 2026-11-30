"""Command-line interface: ``python -m sjshowdown [--json] PATH``.

Design: replays a tagged JSONL file through ``QuoteBook`` and prints one
row per book. Exit status 2 means a usage error, 1 means bad input (an
unreadable path, invalid UTF-8, malformed JSON, a bad envelope or payload),
and 0 means success. The whole file is validated before anything is printed,
so bad input never produces partial output.

Example::

    $ python -m sjshowdown --json testdata/session.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Iterable, List, Optional, Tuple

from .book import QuoteBook, QuoteSummary
from .events import EventError
from .jsonl import load_jsonl

PROG = "sjshowdown"
HEADER = ["code", "book", "trades", "volume", "notional", "vwap", "last", "bid", "ask",
          "bid_vol", "ask_vol", "mid", "suspended", "exchange", "last_datetime"]


def _parser() -> argparse.ArgumentParser:
    """Build the argument parser.

    Design: one positional path and one ``--json`` flag; argparse's own
    errors give exit status 2 (TASK section 4).
    Implementation: a plain ``ArgumentParser`` (no ``exit_on_error``, which
    is 3.9+).
    Example: ``_parser().parse_args(["--json", "x.jsonl"]).json`` is ``True``.
    """
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Replay a tagged JSONL file of Shioaji-shaped stock events and print per-code summaries.",
    )
    parser.add_argument("path", help="tagged JSONL file, for example testdata/session.jsonl")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    return parser


def _format_datetime(value: Tuple[int, ...]) -> str:
    """Render a Shioaji timestamp tuple.

    Design: the official 7-tuple reads as an ISO-like time; any other shape
    is shown as-is rather than guessed at.
    Implementation: zero-padded fields for a 7-tuple, else ``str(tuple)``.
    Example: ``(2026, 5, 21, 9, 20, 39, 959231)`` gives
    ``"2026-05-21 09:20:39.959231"``.
    """
    if len(value) == 7:
        year, month, day, hour, minute, second, micro = value
        return f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}.{micro:06d}"
    return str(value)


def _cell(value: Any) -> str:
    """Render one table cell.

    Design: ``None`` is ``-``, flags are ``yes``/``no``, Decimals print
    exactly via ``str``.
    Implementation: type dispatch, with ``bool`` checked before other types.
    Example: ``_cell(None)`` is ``"-"``; ``_cell(Decimal("29.775"))`` is ``"29.775"``.
    """
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, tuple):
        return _format_datetime(value)
    return str(value)


def _row(summary: QuoteSummary) -> List[str]:
    """Return the table cells for one summary, in ``HEADER`` order.

    Design: ``book`` names the common or odd-lot book; ``tick_type`` is JSON-only.
    Implementation: ``_cell`` over the summary fields.
    Example: ``_row(s)[:2] == ["2890", "common"]``.
    """
    return [
        summary.code,
        "odd" if summary.intraday_odd else "common",
        _cell(summary.trade_count),
        _cell(summary.volume),
        _cell(summary.notional),
        _cell(summary.vwap),
        _cell(summary.last_price),
        _cell(summary.best_bid),
        _cell(summary.best_ask),
        _cell(summary.best_bid_volume),
        _cell(summary.best_ask_volume),
        _cell(summary.mid),
        _cell(summary.suspended),
        _cell(summary.last_exchange),
        _cell(summary.last_datetime),
    ]


def render_table(summaries: Iterable[QuoteSummary]) -> str:
    """Render summaries as a plain-ASCII table with a header line.

    Design: readable default output; columns padded to their widest cell and
    separated by two spaces; trailing spaces stripped.
    Implementation: compute column widths over header and rows, then join.
    Example: an empty input renders just the header line.
    """
    rows = [HEADER] + [_row(s) for s in summaries]
    widths = [max(len(row[i]) for row in rows) for i in range(len(HEADER))]
    return "\n".join("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip() for row in rows)


def render_json(summaries: Iterable[QuoteSummary]) -> str:
    """Render summaries as a JSON array (Decimals as exact strings).

    Design: machine-readable output that never uses binary floats for money.
    Implementation: ``json.dumps`` of each ``to_dict()``, indented.
    Example: an empty input renders ``[]``.
    """
    return json.dumps([s.to_dict() for s in summaries], indent=2)


def _error(message: str) -> None:
    """Print one ``sjshowdown: error: ...`` line on stderr.

    Design: a single, greppable error line instead of a traceback.
    Implementation: ``print`` to ``sys.stderr``.
    Example: ``sjshowdown: error: x.jsonl:2: invalid JSON: ...``.
    """
    print(f"{PROG}: error: {message}", file=sys.stderr)


def main(argv: Optional[List[str]] = None) -> int:
    """Run the CLI and return its exit status (2 usage, 1 bad input, 0 success).

    Design: never raises ``SystemExit`` itself, so tests can call it directly;
    loads and validates the whole file before replaying or printing (#13, #15).
    Implementation: argparse (its ``SystemExit`` is caught), ``load_jsonl``,
    ``QuoteBook.replay``, then the table or JSON renderer.
    Example: ``main(["testdata/session.jsonl"])`` prints three rows and returns 0.
    """
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 2)
    try:
        events = load_jsonl(args.path)
        book = QuoteBook()
        book.replay(events)
    except EventError as exc:
        _error(str(exc))
        return 1
    except OSError as exc:
        _error(f"{args.path}: {exc.strerror or exc}")
        return 1
    summaries = book.summaries()
    print(render_json(summaries) if args.json else render_table(summaries))
    return 0
