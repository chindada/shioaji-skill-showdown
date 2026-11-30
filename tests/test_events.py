"""Event loading and validation, exercised only through the public library API (seam S1)."""

from decimal import Decimal

import pytest

from sjshowdown import BadEventError, BidAskSTKv1, TickSTKv1, read_jsonl


def test_session_reader_returns_envelope_events_in_file_order(session_path):
    events = read_jsonl(session_path)

    # Expected order: the 12-line session design (SPEC: Testing Decisions → Fixtures).
    assert [(type(event).__name__, event.code) for event in events] == [
        ("TickSTKv1", "2890"),
        ("TickSTKv1", "2330"),
        ("TickSTKv1", "2890"),
        ("TickSTKv1", "2890"),
        ("BidAskSTKv1", "2890"),
        ("BidAskSTKv1", "2890"),
        ("TickSTKv1", "2330"),
        ("TickSTKv1", "2890"),
        ("TickSTKv1", "2890"),
        ("TickSTKv1", "2890"),
        ("BidAskSTKv1", "2890"),
        ("TickSTKv1", "2884"),
    ]


def test_minimal_tick_mapping_loads_with_documented_defaults():
    tick = TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1})

    assert (
        tick.exchange,
        tick.date,
        tick.time,
        tick.datetime,
        tick.amount,
        tick.tick_type,
        tick.simtrade,
        tick.intraday_odd,
        tick.suspend,
    ) == (None, None, None, None, None, 0, False, False, False)


def test_minimal_bidask_mapping_loads_with_documented_defaults():
    book = BidAskSTKv1.from_dict({"code": "2890"})

    assert (
        book.exchange,
        book.date,
        book.time,
        book.datetime,
        book.bid_price,
        book.bid_volume,
        book.diff_bid_vol,
        book.ask_price,
        book.ask_volume,
        book.diff_ask_vol,
        book.simtrade,
        book.intraday_odd,
        book.suspend,
    ) == (None, None, None, None, [], [], [], [], [], [], False, False, False)


def test_official_time_fields_load_as_integer_tuples(load_json):
    tick = TickSTKv1.from_dict(load_json("official_tick.json"))
    book = BidAskSTKv1.from_dict(load_json("official_bidask.json"))

    # Values from the official callback examples (TASK.md:99).
    assert (tick.date, tick.time, tick.datetime, book.date, book.time, book.datetime) == (
        (2026, 5, 21),
        (9, 20, 39, 959231),
        (2026, 5, 21, 9, 20, 39, 959231),
        (2026, 5, 21),
        (9, 57, 57, 278770),
        (2026, 5, 21, 9, 57, 57, 278770),
    )


TICK = {"code": "2890", "close": "29.9", "volume": 1}
BOOK = {"code": "2890", "bid_price": ["29.75"], "bid_volume": [337], "ask_price": ["29.8"], "ask_volume": [37]}


def load(kind, **overrides):
    """Load a minimal valid tick or book mapping with some fields overridden."""
    event_type, base = {"tick": (TickSTKv1, TICK), "book": (BidAskSTKv1, BOOK)}[kind]
    data = dict(base)
    data.update(overrides)
    return event_type.from_dict(data)


@pytest.mark.parametrize(
    "kind, overrides",
    [
        ("tick", {"close": 29.9}),
        ("tick", {"close": True}),
        ("tick", {"close": "abc"}),
        ("tick", {"close": "NaN"}),
        ("tick", {"close": "Infinity"}),
        ("tick", {"amount": 1.5}),
        ("book", {"bid_price": [29.75]}),
    ],
)
def test_decimal_fields_reject_floats_booleans_and_non_finite_or_non_numeric_values(kind, overrides):
    with pytest.raises(ValueError) as excinfo:
        load(kind, **overrides)

    assert excinfo.type is BadEventError


def test_session_json_numbers_decode_exactly_fractions_as_decimal_integers_as_int(tmp_path):
    session = tmp_path / "numbers.jsonl"
    session.write_text(
        '{"type": "tick", "data": {"code": "2890", "close": 29.9, "volume": 1, "amount": 29900}}\n',
        encoding="utf-8",
    )

    (tick,) = read_jsonl(session)

    assert (tick.close, type(tick.close), tick.amount, type(tick.amount), tick.volume, type(tick.volume)) == (
        Decimal("29.9"),
        Decimal,
        Decimal("29900"),
        Decimal,
        1,
        int,
    )


@pytest.mark.parametrize(
    "kind, overrides",
    [
        ("tick", {"volume": True}),
        ("tick", {"volume": "1"}),
        ("tick", {"volume": Decimal("1.0")}),
        ("tick", {"tick_type": False}),
        ("book", {"bid_volume": ["337"]}),
        ("book", {"ask_volume": [True]}),
        ("book", {"diff_bid_vol": [Decimal("1.5")]}),
    ],
)
def test_integer_fields_accept_only_real_ints(kind, overrides):
    with pytest.raises(BadEventError):
        load(kind, **overrides)


@pytest.mark.parametrize(
    "kind, overrides",
    [
        ("tick", {"simtrade": "false"}),
        ("tick", {"intraday_odd": 0}),
        ("tick", {"suspend": 1}),
        ("book", {"simtrade": "true"}),
        ("book", {"intraday_odd": None}),
        ("book", {"suspend": 0}),
    ],
)
def test_flags_must_be_real_booleans(kind, overrides):
    with pytest.raises(BadEventError):
        load(kind, **overrides)


@pytest.mark.parametrize(
    "event_type, data",
    [
        (TickSTKv1, {"close": "29.9", "volume": 1}),
        (TickSTKv1, {"code": "2890", "volume": 1}),
        (TickSTKv1, {"code": "2890", "close": "29.9"}),
        (TickSTKv1, {"code": "", "close": "29.9", "volume": 1}),
        (TickSTKv1, {"code": 2890, "close": "29.9", "volume": 1}),
        (BidAskSTKv1, {"bid_price": ["29.75"]}),
    ],
)
def test_missing_or_empty_required_fields_are_rejected(event_type, data):
    with pytest.raises(BadEventError):
        event_type.from_dict(data)


@pytest.mark.parametrize(
    "kind, overrides",
    [
        ("tick", {"datetime": "2026-05-21T09:20:39"}),
        ("tick", {"date": [2026, "5", 21]}),
        ("tick", {"time": [9, 20, 39.5]}),
        ("book", {"datetime": [2026, 5, 21, True]}),
    ],
)
def test_time_fields_must_be_sequences_of_ints(kind, overrides):
    with pytest.raises(BadEventError):
        load(kind, **overrides)


LIST_FIELDS = ["bid_price", "bid_volume", "ask_price", "ask_volume", "diff_bid_vol", "diff_ask_vol"]


@pytest.mark.parametrize("not_an_array", ["31", None, 337, {"29": "invalid"}], ids=["string", "null", "scalar", "object"])
@pytest.mark.parametrize("list_field", LIST_FIELDS)
def test_book_list_fields_must_be_json_arrays_when_present(list_field, not_an_array):
    # SPEC: Event types and loading → Book list fields.
    # A string was once iterated per character; null and scalars crashed.
    with pytest.raises(BadEventError):
        load("book", **{list_field: not_an_array})
