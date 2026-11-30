"""Shioaji-shaped stock event types and their loaders.

The field names mirror Shioaji's ``TickSTKv1`` and ``BidAskSTKv1`` callback
payloads, so code written against these types reads the same as code written
against the live API.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple, TypeVar, Union

_T = TypeVar("_T")


class BadEventError(ValueError):
    """Raised for any malformed event field, envelope or session line.

    Example:
        >>> from sjshowdown import TickSTKv1
        >>> TickSTKv1.from_dict({"code": "2890", "close": 29.9, "volume": 1})
        Traceback (most recent call last):
        sjshowdown.events.BadEventError: close: expected a decimal string, int or Decimal, got 29.9
    """


def _required(data: Mapping[str, Any], name: str) -> Any:
    """Return a required field's value, or raise ``BadEventError`` if it is missing."""
    if name not in data:
        raise BadEventError(f"{name}: required field is missing")
    return data[name]


def _code(data: Mapping[str, Any]) -> str:
    """Return the required, non-empty string ``code``."""
    code = _required(data, "code")
    if not isinstance(code, str) or not code:
        raise BadEventError(f"code: expected a non-empty string, got {code!r}")
    return code


def _decimal(name: str, value: Any) -> Decimal:
    """Convert a price or amount exactly: ``str``, ``int`` or ``Decimal`` only, finite."""
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise BadEventError(f"{name}: expected a decimal string, int or Decimal, got {value!r}")
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise BadEventError(f"{name}: not a number: {value!r}") from None
    if not number.is_finite():
        raise BadEventError(f"{name}: not a finite number: {value!r}")
    return number


def _int(name: str, value: Any) -> int:
    """Accept a real ``int`` only (``bool`` is rejected even though it subclasses ``int``)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise BadEventError(f"{name}: expected an int, got {value!r}")
    return value


def _bool(name: str, value: Any) -> bool:
    """Accept a real ``bool`` only (no ``0``/``1``, ``"false"`` or ``null``)."""
    if not isinstance(value, bool):
        raise BadEventError(f"{name}: expected true or false, got {value!r}")
    return value


def _array(data: Mapping[str, Any], name: str, convert: Callable[[str, Any], _T]) -> List[_T]:
    """Return an optional list field converted element-wise; absent means ``[]``.

    When present, the value must be a JSON array (list or tuple); null, strings,
    objects and scalars are rejected rather than iterated.
    """
    if name not in data:
        return []
    value = data[name]
    if not isinstance(value, (list, tuple)):
        raise BadEventError(f"{name}: expected an array, got {value!r}")
    return [convert(name, item) for item in value]


def _time_tuple(name: str, value: Any) -> Optional[Tuple[int, ...]]:
    """Convert an optional ``date`` / ``time`` / ``datetime`` array of ints to a tuple."""
    if value is None:
        return None
    if not isinstance(value, (list, tuple)):
        raise BadEventError(f"{name}: expected an array of ints, got {value!r}")
    return tuple(_int(name, part) for part in value)


def _common_fields(data: Mapping[str, Any]) -> Dict[str, Any]:
    """Load the fields ticks and books share: code, exchange, time fields and flags."""
    return {
        "code": _code(data),
        "exchange": data.get("exchange"),
        "date": _time_tuple("date", data.get("date")),
        "time": _time_tuple("time", data.get("time")),
        "datetime": _time_tuple("datetime", data.get("datetime")),
        "simtrade": _bool("simtrade", data.get("simtrade", False)),
        "intraday_odd": _bool("intraday_odd", data.get("intraday_odd", False)),
        "suspend": _bool("suspend", data.get("suspend", False)),
    }


@dataclass(frozen=True)
class TickSTKv1:
    """One stock tick, shaped like Shioaji's ``TickSTKv1``.

    Example:
        >>> tick = TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1})
        >>> tick.close
        Decimal('29.9')
    """

    code: str
    close: Decimal
    volume: int
    exchange: Any = None
    date: Optional[Tuple[int, ...]] = None
    time: Optional[Tuple[int, ...]] = None
    datetime: Optional[Tuple[int, ...]] = None
    amount: Optional[Decimal] = None
    tick_type: int = 0
    simtrade: bool = False
    intraday_odd: bool = False
    suspend: bool = False

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> TickSTKv1:
        """Build a tick from an official-shaped mapping; unknown keys are ignored."""
        return cls(
            **_common_fields(data),
            close=_decimal("close", _required(data, "close")),
            volume=_int("volume", _required(data, "volume")),
            amount=None if data.get("amount") is None else _decimal("amount", data["amount"]),
            tick_type=_int("tick_type", data.get("tick_type", 0)),
        )


@dataclass(frozen=True)
class BidAskSTKv1:
    """One five-level order-book snapshot, shaped like Shioaji's ``BidAskSTKv1``.

    Example:
        >>> book = BidAskSTKv1.from_dict({"code": "2890"})
        >>> book.code
        '2890'
    """

    code: str
    exchange: Any = None
    date: Optional[Tuple[int, ...]] = None
    time: Optional[Tuple[int, ...]] = None
    datetime: Optional[Tuple[int, ...]] = None
    bid_price: List[Decimal] = field(default_factory=list)
    bid_volume: List[int] = field(default_factory=list)
    diff_bid_vol: List[int] = field(default_factory=list)
    ask_price: List[Decimal] = field(default_factory=list)
    ask_volume: List[int] = field(default_factory=list)
    diff_ask_vol: List[int] = field(default_factory=list)
    simtrade: bool = False
    intraday_odd: bool = False
    suspend: bool = False

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> BidAskSTKv1:
        """Build a book from an official-shaped mapping; unknown keys are ignored."""
        return cls(
            **_common_fields(data),
            bid_price=_array(data, "bid_price", _decimal),
            bid_volume=_array(data, "bid_volume", _int),
            diff_bid_vol=_array(data, "diff_bid_vol", _int),
            ask_price=_array(data, "ask_price", _decimal),
            ask_volume=_array(data, "ask_volume", _int),
            diff_ask_vol=_array(data, "diff_ask_vol", _int),
        )


_EVENT_TYPES = {"tick": TickSTKv1, "bid_ask": BidAskSTKv1}


def _parse_envelope(envelope: Any) -> Tuple[Any, Mapping[str, Any]]:
    """Validate a ``{"type": ..., "data": {...}}`` envelope; return (event type, payload)."""
    if not isinstance(envelope, dict):
        raise BadEventError("expected a JSON object envelope")
    tag = envelope.get("type")
    event_type = _EVENT_TYPES.get(tag) if isinstance(tag, str) else None
    if event_type is None:
        raise BadEventError(f"type: expected 'tick' or 'bid_ask', got {tag!r}")
    payload = envelope.get("data")
    if not isinstance(payload, dict):
        raise BadEventError(f"data: expected a JSON object, got {payload!r}")
    return event_type, payload


def read_jsonl(path: Any) -> List[Union[TickSTKv1, BidAskSTKv1]]:
    """Read a JSONL session of ``{"type": "tick" | "bid_ask", "data": {...}}`` lines.

    Returns the events in file order; blank lines are skipped. Fractional JSON
    numbers decode as ``Decimal``, integers stay ``int``. A malformed line raises
    ``BadEventError("<path>:<line>: <reason>")``; ``OSError`` and
    ``UnicodeDecodeError`` propagate unchanged.

    Example:
        >>> events = read_jsonl("testdata/session.jsonl")
        >>> type(events[0]).__name__
        'TickSTKv1'
    """
    events: List[Union[TickSTKv1, BidAskSTKv1]] = []
    with open(path, encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                envelope = json.loads(line, parse_float=Decimal)
            except (ValueError, ArithmeticError, RecursionError) as error:
                # JSONDecodeError (a ValueError) for bad syntax; also valid-but-pathological JSON:
                # a huge exponent (decimal.InvalidOperation), an over-long integer (ValueError),
                # or nesting deep enough to exhaust the decoder (RecursionError).
                reason = error.msg if isinstance(error, json.JSONDecodeError) else f"{type(error).__name__}: {error}"
                raise BadEventError(f"{path}:{line_number}: invalid JSON: {reason}") from None
            try:
                event_type, payload = _parse_envelope(envelope)
                events.append(event_type.from_dict(payload))
            except BadEventError as error:
                raise BadEventError(f"{path}:{line_number}: {error}") from None
    return events
