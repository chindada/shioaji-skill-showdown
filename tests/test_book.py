"""Behaviour of the quote book, exercised only through the public library API (seam S1)."""

import enum
from decimal import Decimal
from types import SimpleNamespace

import pytest

from sjshowdown import BidAskSTKv1, QuoteBook, QuoteSummary, TickSTKv1, UnknownCodeError, read_jsonl


def test_official_tick_replay_exposes_last_price_and_volume(load_json):
    # TASK.md required test 1.
    book = QuoteBook()
    book.replay([TickSTKv1.from_dict(load_json("official_tick.json"))])

    summary = book.summary("2890")

    assert (summary.last_price, summary.volume) == (Decimal("29.9"), 1)


def test_official_tick_notional_is_its_ntd_amount_and_vwap_is_per_share(load_json):
    # SPEC: Boards and aggregation → Notional and VWAP (cited deviation): amount (NTD) is preferred;
    # VWAP = notional / (volume * 1000 shares).
    book = QuoteBook()
    book.replay([TickSTKv1.from_dict(load_json("official_tick.json"))])

    summary = book.summary("2890")

    assert (summary.trade_count, summary.notional, summary.vwap) == (1, Decimal("29900"), Decimal("29.9"))


def test_code_known_only_from_a_book_has_no_trades_and_no_vwap(load_json):
    book = QuoteBook()
    book.replay([BidAskSTKv1.from_dict(load_json("official_bidask.json"))])

    summary = book.summary("2890")

    assert (summary.trade_count, summary.volume, summary.notional, summary.vwap, summary.last_price) == (
        0,
        0,
        Decimal("0"),
        None,
        None,
    )


def test_official_bidask_replay_exposes_best_bid_best_ask_and_mid(load_json):
    # TASK.md required test 2.
    book = QuoteBook()
    book.replay([BidAskSTKv1.from_dict(load_json("official_bidask.json"))])

    summary = book.summary("2890")

    assert (
        summary.best_bid,
        summary.best_bid_volume,
        summary.best_ask,
        summary.best_ask_volume,
        summary.mid,
    ) == (Decimal("29.75"), 337, Decimal("29.80"), 37, Decimal("29.775"))


class FakeApi:
    """Records callbacks registered through Shioaji's traditional setter names."""

    def __init__(self):
        self.tick_callback = None
        self.bidask_callback = None

    def set_on_tick_stk_v1_callback(self, callback):
        self.tick_callback = callback

    def set_on_bidask_stk_v1_callback(self, callback):
        self.bidask_callback = callback


def test_bound_callbacks_take_exchange_and_payload_positionally(load_json):
    # TASK.md required test 6.
    api = FakeApi()
    book = QuoteBook()
    book.bind(api)

    api.tick_callback("TSE", TickSTKv1.from_dict(load_json("official_tick.json")))
    api.bidask_callback("TSE", BidAskSTKv1.from_dict(load_json("official_bidask.json")))

    summary = book.summary("2890")
    assert (summary.last_price, summary.volume, summary.best_bid, summary.best_ask) == (
        Decimal("29.9"),
        1,
        Decimal("29.75"),
        Decimal("29.8"),
    )


def test_summary_of_a_code_never_seen_raises_a_clear_lookup_error():
    book = QuoteBook()

    with pytest.raises(UnknownCodeError) as excinfo:
        book.summary("9999")

    assert isinstance(excinfo.value, LookupError) and str(excinfo.value) == "unknown code: '9999'"


def tick(**fields):
    """Build a common-stock 2890 tick from official field names, overriding the given ones."""
    data = {"code": "2890", "exchange": "TSE", "close": "29.8", "volume": 1, "amount": None}
    data.update(fields)
    return TickSTKv1.from_dict(data)


def test_tick_without_amount_adds_close_times_volume_times_lot_size_to_notional():
    book = QuoteBook()
    book.replay([tick(close="29.8", volume=2, amount=None)])

    summary = book.summary("2890")

    assert (summary.notional, summary.vwap) == (Decimal("59600"), Decimal("29.8"))


@pytest.fixture
def session_book(session_path):
    """A fresh book with the shared 12-line session fixture replayed into it."""
    book = QuoteBook()
    book.replay(read_jsonl(session_path))
    return book


def test_code_seen_only_in_simtrade_events_is_unknown(session_book):
    with pytest.raises(UnknownCodeError):
        session_book.summary("2884")


def test_multi_tick_session_vwap_differs_from_last_price(session_book):
    # TASK.md required test 3; expected values from SPEC: Testing Decisions → Oracle.
    summary = session_book.summary("2890")

    assert (summary.vwap, summary.last_price) == (Decimal("29.94"), Decimal("29.8"))
    assert summary.vwap != summary.last_price


def test_odd_lot_board_keeps_its_own_totals_in_shares(session_book):
    # Interpretation of TASK.md:81 ("Track separately"); expected values from SPEC: Testing Decisions → Oracle.
    summary = session_book.summary("2890", intraday_odd=True)

    assert (
        summary.trade_count,
        summary.volume,
        summary.notional,
        summary.vwap,
        summary.last_price,
        summary.best_bid,
        summary.best_bid_volume,
        summary.best_ask,
        summary.best_ask_volume,
        summary.mid,
    ) == (
        2,
        500,
        Decimal("14960"),
        Decimal("29.92"),
        Decimal("29.9"),
        Decimal("29.9"),
        1200,
        Decimal("29.95"),
        900,
        Decimal("29.925"),
    )


def test_simtrade_ticks_and_books_are_ignored(session_book):
    # TASK.md required test 4: session lines 10-11 (simtrade) follow the real events they would overwrite.
    summary = session_book.summary("2890")

    assert (
        summary.trade_count,
        summary.last_price,
        summary.best_bid,
        summary.best_bid_volume,
        summary.best_ask,
        summary.best_ask_volume,
    ) == (3, Decimal("29.8"), Decimal("29.75"), 337, Decimal("29.8"), 37)


def test_odd_lot_ticks_and_books_do_not_mix_into_common_stock(session_book):
    # TASK.md required test 5: odd-lot lines 4, 6 and 9 follow the common events they would overwrite.
    summary = session_book.summary("2890")

    assert (summary.volume, summary.vwap, summary.best_bid, summary.best_ask) == (
        5,
        Decimal("29.94"),
        Decimal("29.75"),
        Decimal("29.8"),
    )


# Worked oracle for the shared session (SPEC: Testing Decisions → Oracle).
SESSION_ORACLE = {
    ("2890", False): dict(
        code="2890",
        trade_count=3,
        volume=5,
        notional=Decimal("149700"),
        vwap=Decimal("29.94"),
        last_price=Decimal("29.8"),
        last_exchange="TSE",
        last_datetime=(2026, 5, 21, 10, 0, 0, 0),
        last_tick_type=2,
        best_bid=Decimal("29.75"),
        best_ask=Decimal("29.8"),
        best_bid_volume=337,
        best_ask_volume=37,
        mid=Decimal("29.775"),
        suspended=False,
    ),
    ("2890", True): dict(
        code="2890",
        trade_count=2,
        volume=500,
        notional=Decimal("14960"),
        vwap=Decimal("29.92"),
        last_price=Decimal("29.9"),
        last_exchange="TSE",
        last_datetime=(2026, 5, 21, 10, 1, 0, 0),
        last_tick_type=1,
        best_bid=Decimal("29.9"),
        best_ask=Decimal("29.95"),
        best_bid_volume=1200,
        best_ask_volume=900,
        mid=Decimal("29.925"),
        suspended=False,
    ),
    ("2330", False): dict(
        code="2330",
        trade_count=2,
        volume=4,
        notional=Decimal("4040000"),
        vwap=Decimal("1010"),
        last_price=Decimal("1015"),
        last_exchange="TSE",
        last_datetime=(2026, 5, 21, 9, 59, 0, 0),
        last_tick_type=2,
        best_bid=None,
        best_ask=None,
        best_bid_volume=None,
        best_ask_volume=None,
        mid=None,
        suspended=False,
    ),
}


@pytest.mark.parametrize("code, intraday_odd", sorted(SESSION_ORACLE))
def test_session_summaries_match_the_worked_oracle(code, intraday_odd, session_book):
    summary = session_book.summary(code, intraday_odd=intraday_odd)

    assert summary == QuoteSummary(**SESSION_ORACLE[(code, intraday_odd)])


def test_suspended_tick_marks_the_code_suspended():
    book = QuoteBook()
    book.replay([tick(suspend=True)])

    assert book.summary("2890").suspended is True


def bidask(**fields):
    """Build a common-stock 2890 book from official field names, overriding the given ones."""
    data = {
        "code": "2890",
        "exchange": "TSE",
        "bid_price": ["29.75"],
        "bid_volume": [337],
        "ask_price": ["29.8"],
        "ask_volume": [37],
    }
    data.update(fields)
    return BidAskSTKv1.from_dict(data)


def test_later_book_without_suspend_clears_a_suspension():
    book = QuoteBook()
    book.replay([tick(suspend=True), bidask(suspend=False)])

    assert book.summary("2890").suspended is False


@pytest.mark.parametrize("volume", [0, -1], ids=["zero", "negative"])
def test_non_positive_volume_tick_is_recorded_but_not_counted_as_a_trade(volume):
    # SPEC: Boards and aggregation — only accepted ticks with volume > 0 count as trades.
    book = QuoteBook()
    book.replay([tick(volume=volume, tick_type=2, suspend=True, datetime=[2026, 5, 21, 13, 30, 0, 0])])

    summary = book.summary("2890")

    assert (
        summary.trade_count,
        summary.volume,
        summary.vwap,
        summary.last_price,
        summary.last_datetime,
        summary.last_tick_type,
        summary.suspended,
    ) == (0, 0, None, None, None, 2, True)


def test_empty_side_of_a_later_book_keeps_that_sides_previous_best():
    book = QuoteBook()
    book.replay([bidask(), bidask(bid_price=[], bid_volume=[], ask_price=["29.85"], ask_volume=[5])])

    summary = book.summary("2890")

    assert (summary.best_bid, summary.best_bid_volume, summary.best_ask, summary.best_ask_volume) == (
        Decimal("29.75"),
        337,
        Decimal("29.85"),
        5,
    )


def test_best_price_without_a_size_reports_no_size():
    book = QuoteBook()
    book.replay([bidask(), bidask(bid_price=["29.7"], bid_volume=[], ask_price=["29.85"], ask_volume=[])])

    summary = book.summary("2890")

    assert (summary.best_bid, summary.best_bid_volume, summary.best_ask, summary.best_ask_volume) == (
        Decimal("29.7"),
        None,
        Decimal("29.85"),
        None,
    )


def test_explicit_zero_amount_is_used_instead_of_the_close_times_volume_fallback():
    book = QuoteBook()
    book.replay([tick(close="29.8", volume=1, amount="0")])

    summary = book.summary("2890")

    assert (summary.notional, summary.vwap) == (Decimal("0"), Decimal("0"))


class Exchange(enum.Enum):
    """Stand-in for Shioaji's ``Exchange`` enum, whose members carry the short name as ``.value``."""

    TSE = "TSE"


def test_enum_exchange_from_the_callback_is_reported_as_its_short_name():
    api = FakeApi()
    book = QuoteBook()
    book.bind(api)

    api.tick_callback(Exchange.TSE, tick())

    assert book.summary("2890").last_exchange == "TSE"


def test_callbacks_accept_foreign_payload_objects_missing_optional_attributes():
    # A live client passes Shioaji's own objects; only the attributes read here are guaranteed.
    api = FakeApi()
    book = QuoteBook()
    book.bind(api)

    api.tick_callback("TSE", SimpleNamespace(code="2890", close=Decimal("29.9"), volume=1))
    api.bidask_callback(
        "TSE",
        SimpleNamespace(
            code="2890",
            bid_price=[Decimal("29.75")],
            bid_volume=[337],
            ask_price=[Decimal("29.8")],
            ask_volume=[37],
        ),
    )

    summary = book.summary("2890")
    assert (summary.trade_count, summary.notional, summary.last_price, summary.best_bid, summary.best_ask) == (
        1,
        Decimal("29900"),
        Decimal("29.9"),
        Decimal("29.75"),
        Decimal("29.8"),
    )


def test_replay_rejects_objects_that_are_not_tick_or_bidask_events():
    book = QuoteBook()

    with pytest.raises(TypeError):
        book.replay([{"code": "2890", "close": "29.9", "volume": 1}])


def test_code_known_only_on_the_common_board_is_unknown_on_the_odd_lot_board(session_book):
    with pytest.raises(UnknownCodeError) as excinfo:
        session_book.summary("2330", intraday_odd=True)

    assert str(excinfo.value) == "unknown code: '2330' (intraday_odd=True)"


def test_codes_lists_common_board_codes_sorted_excluding_simtrade_only_codes(session_book):
    assert session_book.codes() == ["2330", "2890"]


def test_summary_to_dict_is_a_plain_dict_in_field_order_keeping_exact_values(session_book):
    as_dict = session_book.summary("2890").to_dict()

    # Field order: the SPEC's QuoteSummary shape.
    assert list(as_dict) == [
        "code",
        "trade_count",
        "volume",
        "notional",
        "vwap",
        "last_price",
        "last_exchange",
        "last_datetime",
        "last_tick_type",
        "best_bid",
        "best_ask",
        "best_bid_volume",
        "best_ask_volume",
        "mid",
        "suspended",
    ]
    assert as_dict == SESSION_ORACLE[("2890", False)]


def test_simtrade_events_with_suspend_do_not_change_the_suspended_flag():
    # SPEC: Boards and aggregation → Accepted events — simtrade events change nothing, including the suspended flag.
    book = QuoteBook()
    book.replay([tick(suspend=False), tick(simtrade=True, suspend=True), bidask(simtrade=True, suspend=True)])

    assert book.summary("2890").suspended is False


def test_tick_without_an_exchange_leaves_last_exchange_none():
    # SPEC: Quote book interface — a missing (None) exchange stays None, never the string "None".
    book = QuoteBook()
    book.replay([TickSTKv1.from_dict({"code": "2890", "close": "29.9", "volume": 1})])

    assert book.summary("2890").last_exchange is None


def test_mid_is_none_while_only_the_bid_side_is_known():
    # SPEC: Boards and aggregation → Book sides — a half-known book never produces a mid.
    book = QuoteBook()
    book.replay([bidask(bid_price=["29.75"], bid_volume=[337], ask_price=[], ask_volume=[])])

    summary = book.summary("2890")

    assert (summary.best_bid, summary.best_ask, summary.mid) == (Decimal("29.75"), None, None)


def test_positional_exchange_from_the_callback_wins_over_the_payload_exchange():
    # SPEC: Quote book interface — "The callback's positional `exchange` is authoritative".
    api = FakeApi()
    book = QuoteBook()
    book.bind(api)

    api.tick_callback("OTC", tick(exchange="TSE"))

    assert book.summary("2890").last_exchange == "OTC"
