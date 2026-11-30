"""Tagged JSONL loading for replay fixtures (lead ruling R5).

Design: one event per line, wrapped in exactly
``{"type": "tick"|"bid_ask", "data": {...official payload...}}``. The tag
values match Shioaji's ``quote_type`` strings. The whole file is decoded and
validated before anything is returned, so a bad line never leaves a caller
with a partial replay. Every error is an ``EventError`` whose message starts
with ``<path>:<lineno>: `` (or ``<path>: `` for decoding problems).

Example::

    >>> events = load_jsonl("testdata/session.jsonl")
    >>> type(events[0]).__name__, events[0].code
    ('TickSTKv1', '2890')
"""

from __future__ import annotations

import json
import os
from decimal import Decimal
from typing import Any, List, Mapping, Union

from .events import BidAskSTKv1, EventError, TickSTKv1

_KINDS = {"tick": TickSTKv1, "bid_ask": BidAskSTKv1}
_ENVELOPE_KEYS = frozenset(["type", "data"])


def parse_event(obj: Any) -> Union[TickSTKv1, BidAskSTKv1]:
    """Turn one decoded envelope into a ``TickSTKv1`` or ``BidAskSTKv1``.

    Design: the envelope is strict (exactly ``type`` and ``data``) so a typo
    in a fixture is reported instead of silently ignored; the payload itself
    is lenient (unknown official fields are ignored by ``from_dict``).
    Implementation: checks the envelope shape and tag, then delegates the
    payload to the matching ``from_dict``. Raises ``EventError`` without a
    location; ``load_jsonl`` adds ``<path>:<lineno>``.
    Example: ``parse_event({"type": "tick", "data": {"code": "2890", "close": "1", "volume": 1}})``.
    """
    if not isinstance(obj, Mapping):
        raise EventError(f"envelope must be a JSON object, got {type(obj).__name__}")
    extra = sorted(set(obj) - _ENVELOPE_KEYS)
    if extra:
        raise EventError(f"unexpected envelope key(s): {', '.join(extra)}")
    for key in ("type", "data"):
        if key not in obj:
            raise EventError(f"missing envelope key {key!r}")
    kind = obj["type"]
    cls = _KINDS.get(kind) if isinstance(kind, str) else None
    if cls is None:
        raise EventError(f"unknown event type {kind!r} (expected 'tick' or 'bid_ask')")
    data = obj["data"]
    if not isinstance(data, Mapping):
        raise EventError(f"data must be a JSON object, got {type(data).__name__}")
    return cls.from_dict(data)


def load_jsonl(path: Union[str, "os.PathLike[str]"]) -> List[Union[TickSTKv1, BidAskSTKv1]]:
    """Load and validate a whole tagged-JSONL file, returning its events.

    Design: validate everything before returning (spec 5.5, #15); read with
    ``utf-8-sig`` so files saved with a BOM by Windows tools load (Review
    Focus 2); parse numbers with ``parse_float=Decimal`` so numeric prices
    keep every digit (Review Focus 1). ``OSError`` propagates to the caller.
    Implementation: decode all lines, skip blank ones (they still count for
    line numbers), ``json.loads`` + ``parse_event`` each, and prefix errors.
    Example: a bad line 2 raises ``EventError("<path>:2: invalid JSON: ...")``.
    """
    with open(path, encoding="utf-8-sig") as handle:
        try:
            lines = handle.readlines()
        except UnicodeDecodeError as exc:
            raise EventError(f"{path}: not valid UTF-8 ({exc.reason} at byte {exc.start})") from None
    events = []
    for lineno, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line, parse_float=Decimal)
        except json.JSONDecodeError as exc:
            raise EventError(f"{path}:{lineno}: invalid JSON: {exc.msg} (column {exc.colno})") from None
        try:
            events.append(parse_event(obj))
        except EventError as exc:
            raise EventError(f"{path}:{lineno}: {exc}") from None
    return events
