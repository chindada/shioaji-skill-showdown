"""Shioaji-shaped stock event objects and their value converters.

Design: ``TickSTKv1`` and ``BidAskSTKv1`` mirror the official Shioaji
streaming payloads (same attribute names and Python types), so a real
Shioaji object and one of these are interchangeable inside the quote book's
callbacks. ``from_dict`` is the loader for JSON fixtures: it converts JSON
strings and numbers into ``Decimal``, arrays into tuples, applies the spec's
defaults, ignores unknown keys, and raises ``EventError`` naming the field.
The converters are shared with ``sjshowdown.book`` so duck-typed callback
payloads are normalized by exactly the same rules.

Example::

    >>> TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1}).close
    Decimal('29.9')
"""

from __future__ import annotations

import dataclasses
from decimal import Decimal, InvalidOperation
from typing import Any, List, Mapping, Optional, Tuple


class EventError(ValueError):
    """An event payload or value that cannot be converted.

    Design: one exception type for every bad-input case, so the CLI can map
    it to exit status 1; the message always names the offending field.
    Implementation: a plain ``ValueError`` subclass.
    Example: ``EventError("close is not a decimal number: 'abc'")``.
    """


def to_code(value: Any, field: str = "code") -> str:
    """Return a non-empty security code string.

    Design: ``code`` is the aggregation key, so an empty or non-string value
    is rejected rather than silently grouped.
    Implementation: type and emptiness check only.
    Example: ``to_code("2890")`` returns ``"2890"``; ``to_code("")`` raises.
    """
    if not isinstance(value, str) or not value:
        raise EventError(f"{field} must be a non-empty string, got {value!r}")
    return value


def to_decimal(value: Any, field: str) -> Decimal:
    """Return ``value`` as a finite ``Decimal`` without binary-float noise.

    Design: prices and amounts must never pass through binary float; a
    Python float is converted via ``str`` so ``29.9`` stays ``29.9``.
    Implementation: ``Decimal`` passes through, ``int`` (not ``bool``) and
    ``str`` are converted directly, ``float`` goes through ``str``; anything
    else, unparseable text, and non-finite values raise ``EventError``.
    Example: ``to_decimal(29.9, "close")`` returns ``Decimal("29.9")``.
    """
    if isinstance(value, bool):
        raise EventError(f"{field} must be a decimal number, got bool {value!r}")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, int):
        result = Decimal(value)
    elif isinstance(value, float):
        result = Decimal(str(value))
    elif isinstance(value, str):
        try:
            result = Decimal(value)
        except InvalidOperation:
            raise EventError(f"{field} is not a decimal number: {value!r}") from None
    else:
        raise EventError(f"{field} must be a decimal number, got {type(value).__name__} {value!r}")
    if not result.is_finite():
        raise EventError(f"{field} must be a finite number, got {value!r}")
    return result


def to_optional_decimal(value: Any, field: str) -> Optional[Decimal]:
    """Return ``None`` for ``None``, else ``to_decimal(value, field)``.

    Design: ``amount`` is optional; ``None`` means "use close * volume".
    Implementation: a ``None`` short-circuit in front of ``to_decimal``.
    Example: ``to_optional_decimal(None, "amount")`` returns ``None``.
    """
    return None if value is None else to_decimal(value, field)


def to_int(value: Any, field: str) -> int:
    """Return ``value`` if it is an ``int`` (but not a ``bool``).

    Design: volumes and tick types are integers in the official payload; a
    string or float there is malformed input, not something to coerce.
    Implementation: strict ``isinstance`` check, ``bool`` excluded.
    Example: ``to_int(1, "volume")`` returns ``1``; ``to_int("1", "volume")`` raises.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        raise EventError(f"{field} must be an integer, got {value!r}")
    return value


def to_bool(value: Any, field: str) -> bool:
    """Return a flag value; ``None`` means ``False``.

    Design: the spec treats missing or null ``simtrade``/``intraday_odd``/
    ``suspend`` as false; any other non-bool is malformed.
    Implementation: ``None`` short-circuit, then a strict ``bool`` check.
    Example: ``to_bool(None, "simtrade")`` returns ``False``.
    """
    if value is None:
        return False
    if not isinstance(value, bool):
        raise EventError(f"{field} must be true or false, got {value!r}")
    return value


def to_int_tuple(value: Any, field: str) -> Optional[Tuple[int, ...]]:
    """Return a timestamp array as a tuple of ints, or ``None``.

    Design: official ``date``/``time``/``datetime`` are tuples; JSON gives
    arrays. Values are kept exactly as given (no length check, no synthesis).
    Implementation: list or tuple of ``to_int`` items.
    Example: ``to_int_tuple([2026, 5, 21], "date")`` returns ``(2026, 5, 21)``.
    """
    if value is None:
        return None
    if not isinstance(value, (list, tuple)):
        raise EventError(f"{field} must be a list of integers, got {value!r}")
    return tuple(to_int(item, field) for item in value)


def to_decimal_list(value: Any, field: str) -> List[Decimal]:
    """Return a price list as Decimals; ``None`` means an empty list.

    Design: five-level book prices are ``list[Decimal]`` officially.
    Implementation: list or tuple of ``to_decimal`` items.
    Example: ``to_decimal_list(["29.75"], "bid_price")`` returns ``[Decimal("29.75")]``.
    """
    if value is None:
        return []
    if not isinstance(value, (list, tuple)):
        raise EventError(f"{field} must be a list of decimal numbers, got {value!r}")
    return [to_decimal(item, field) for item in value]


def to_int_list(value: Any, field: str) -> List[int]:
    """Return a size list as ints; ``None`` means an empty list.

    Design: five-level book sizes and diffs are ``list[int]`` officially.
    Implementation: list or tuple of ``to_int`` items.
    Example: ``to_int_list([337, 1423], "bid_volume")`` returns ``[337, 1423]``.
    """
    if value is None:
        return []
    if not isinstance(value, (list, tuple)):
        raise EventError(f"{field} must be a list of integers, got {value!r}")
    return [to_int(item, field) for item in value]


def to_exchange(value: Any) -> Optional[str]:
    """Normalize an exchange value to a plain string (lead ruling R6).

    Design: real Shioaji passes an ``Exchange`` enum that prints as
    ``Exchange.TSE``; summaries and JSON must show ``"TSE"``. It never raises,
    because R6 ends with "else ``str``".
    Implementation: ``None`` stays ``None``; a ``.value`` wins; a plain string
    is returned; else a string ``.name``; else ``str(value)``.
    Example: ``to_exchange(Exchange.TSE)`` returns ``"TSE"``.
    """
    if value is None:
        return None
    inner = getattr(value, "value", None)
    if inner is not None:
        return str(inner)
    if isinstance(value, str):
        return str(value)
    name = getattr(value, "name", None)
    if isinstance(name, str):
        return name
    return str(value)


def _check_mapping(data: Any, kind: str) -> Mapping[str, Any]:
    """Return ``data`` if it is a mapping, else raise ``EventError``.

    Design: JSONL ``data`` can be any JSON value; only objects are payloads.
    Implementation: ``isinstance(data, Mapping)``.
    Example: ``_check_mapping([], "tick")`` raises ``EventError``.
    """
    if not isinstance(data, Mapping):
        raise EventError(f"{kind} payload must be an object, got {type(data).__name__}")
    return data


def _required(data: Mapping[str, Any], key: str) -> Any:
    """Return ``data[key]`` or raise ``EventError`` naming the missing field.

    Design: required fields fail loudly instead of defaulting.
    Implementation: a membership check before indexing.
    Example: ``_required({}, "close")`` raises ``missing required field 'close'``.
    """
    if key not in data:
        raise EventError(f"missing required field {key!r}")
    return data[key]


@dataclasses.dataclass(frozen=True)
class TickSTKv1:
    """One stock tick, shaped like Shioaji's ``TickSTKv1`` callback payload.

    Design: only the fields the quote book uses are modelled; other official
    fields (``open``, ``avg_price``, ``total_volume`` ...) are accepted by
    ``from_dict`` and ignored. Frozen, because events are facts.
    Implementation: a frozen dataclass; ``from_dict`` converts JSON values.
    Example: ``TickSTKv1(code="2890", close=Decimal("29.9"), volume=1)``.
    """

    code: str
    close: Decimal
    volume: int
    exchange: Optional[str] = None
    date: Optional[Tuple[int, ...]] = None
    time: Optional[Tuple[int, ...]] = None
    datetime: Optional[Tuple[int, ...]] = None
    amount: Optional[Decimal] = None
    tick_type: int = 0
    simtrade: bool = False
    intraday_odd: bool = False
    suspend: bool = False

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TickSTKv1":
        """Build a tick from an official-shaped mapping (JSON object).

        Design: the single place JSON values become official Python types.
        Implementation: required ``code``/``close``/``volume``; optional
        fields default per spec 5.2; unknown keys are ignored.
        Example: ``TickSTKv1.from_dict(json.load(open("testdata/official_tick.json")))``.
        """
        data = _check_mapping(data, "tick")
        tick_type = data.get("tick_type")
        return cls(
            code=to_code(_required(data, "code")),
            close=to_decimal(_required(data, "close"), "close"),
            volume=to_int(_required(data, "volume"), "volume"),
            exchange=to_exchange(data.get("exchange")),
            date=to_int_tuple(data.get("date"), "date"),
            time=to_int_tuple(data.get("time"), "time"),
            datetime=to_int_tuple(data.get("datetime"), "datetime"),
            amount=to_optional_decimal(data.get("amount"), "amount"),
            tick_type=0 if tick_type is None else to_int(tick_type, "tick_type"),
            simtrade=to_bool(data.get("simtrade"), "simtrade"),
            intraday_odd=to_bool(data.get("intraday_odd"), "intraday_odd"),
            suspend=to_bool(data.get("suspend"), "suspend"),
        )


@dataclasses.dataclass(frozen=True)
class BidAskSTKv1:
    """One five-level book, shaped like Shioaji's ``BidAskSTKv1`` payload.

    Design: best prices are index 0 of the price lists; ``diff_*`` lists are
    accepted for fidelity but unused by the summary.
    Implementation: a frozen dataclass with list fields defaulting to empty.
    Example: ``BidAskSTKv1(code="2890", bid_price=[Decimal("29.75")])``.
    """

    code: str
    exchange: Optional[str] = None
    date: Optional[Tuple[int, ...]] = None
    time: Optional[Tuple[int, ...]] = None
    datetime: Optional[Tuple[int, ...]] = None
    bid_price: List[Decimal] = dataclasses.field(default_factory=list)
    bid_volume: List[int] = dataclasses.field(default_factory=list)
    ask_price: List[Decimal] = dataclasses.field(default_factory=list)
    ask_volume: List[int] = dataclasses.field(default_factory=list)
    diff_bid_vol: List[int] = dataclasses.field(default_factory=list)
    diff_ask_vol: List[int] = dataclasses.field(default_factory=list)
    simtrade: bool = False
    intraday_odd: bool = False
    suspend: bool = False

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "BidAskSTKv1":
        """Build a book from an official-shaped mapping (JSON object).

        Design: same conversion rules as ticks; only ``code`` is required and
        missing lists mean an empty side.
        Implementation: per-field converters; unknown keys are ignored.
        Example: ``BidAskSTKv1.from_dict({"code": "2890", "bid_price": ["29.75"]})``.
        """
        data = _check_mapping(data, "bid_ask")
        return cls(
            code=to_code(_required(data, "code")),
            exchange=to_exchange(data.get("exchange")),
            date=to_int_tuple(data.get("date"), "date"),
            time=to_int_tuple(data.get("time"), "time"),
            datetime=to_int_tuple(data.get("datetime"), "datetime"),
            bid_price=to_decimal_list(data.get("bid_price"), "bid_price"),
            bid_volume=to_int_list(data.get("bid_volume"), "bid_volume"),
            ask_price=to_decimal_list(data.get("ask_price"), "ask_price"),
            ask_volume=to_int_list(data.get("ask_volume"), "ask_volume"),
            diff_bid_vol=to_int_list(data.get("diff_bid_vol"), "diff_bid_vol"),
            diff_ask_vol=to_int_list(data.get("diff_ask_vol"), "diff_ask_vol"),
            simtrade=to_bool(data.get("simtrade"), "simtrade"),
            intraday_odd=to_bool(data.get("intraday_odd"), "intraday_odd"),
            suspend=to_bool(data.get("suspend"), "suspend"),
        )
