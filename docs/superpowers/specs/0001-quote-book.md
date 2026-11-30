# 0001 — Shioaji-shaped stock quote book (`sjshowdown`)

- Status: draft for the spec gate (assignment A1 + addendum A1a).
- Author: t6 (Claude coder). Lead and approver: t1. Spec-gate reviewer: t8 (Codex).
- Branch `superpowers`, base `3181e0a`.
- Source of truth: [`TASK.md`](../../../TASK.md) is the approved request. It wins on any
  conflict, except where a binding **lead ruling** (R1–R6, §8) resolves a gap or a
  conflict inside TASK.md.
- Method: obra/superpowers `brainstorming` (pack `22f0b463`). This document is the
  written design. The next step after approval is `writing-plans`.
- Gate: the plan is drafted only against the gate-approved, frozen version of this
  file, whose SHA-256 the lead records. Any gate change to the fixture lines, expected
  values, envelope, test names, or CLI labels is made here first, and the plan follows
  it.

## 1. Intent and why

Build a small **offline** Python package, `sjshowdown`, plus a CLI. It consumes stock
ticks and five-level bid/ask events that use the **same field names, types, and
callback shapes** as Shioaji's Python streaming API (`TickSTKv1`, `BidAskSTKv1`,
`set_on_tick_stk_v1_callback(fn(exchange, tick))`,
`set_on_bidask_stk_v1_callback(fn(exchange, bidask))`). It keeps a per-code summary
(trade count, volume, notional, VWAP, last trade, best bid/ask, mid, suspension).

Why: this repository is a public showdown between two agent skill packs that build
the same TASK.md. The result is judged on fidelity to TASK.md and to Shioaji's
documented shapes, on test-first discipline, and on review. Success means:

- every TASK §5 test (plus the tests in §7.3) passes offline, with only the standard
  library and pytest, without `shioaji` installed and without credentials;
- `QuoteBook.bind(api)` would work unchanged against a real Shioaji client, because the
  callbacks use the official positional signatures and read only documented
  attributes;
- nothing beyond TASK.md is built.

## 2. Goals, non-goals, anti-goals

**Goals**

- G1. Event objects that accept the official field names and convert JSON values into
  the official Python types (§5.2).
- G2. `QuoteBook.bind(api)` for the traditional callbacks, plus `replay(events)`, which
  drives the same callbacks (§5.3).
- G3. Every TASK §3 aggregation rule, with the unit fix from R1 (§5.4).
- G4. A tagged JSONL format and fixtures (§5.5, §5.6).
- G5. CLI `python -m sjshowdown <file>` with a table by default, `--json`, and exit
  codes 2/1/0 (§5.7).
- G6. TDD tests covering TASK §5 cases 1–6 and the rulings (§7).

**Non-goals** (out of scope by TASK §6 or by my call, marked *[call]*)

- Live `api.login`, CA activation, order placement, any network access.
- US stock, futures, options, and `quote_type="quote"` payloads.
- `subscribe` handling *[call]*. TASK makes it optional ("If you implement
  subscribe"). Without a live client it would only forward arguments to a fake, so
  it adds no tested behaviour.
- Decorator-style registration (`@api.on_tick_stk_v1()`) *[call]*. TASK requires the
  traditional setters only.
- A live adapter *[call: none]*. TASK allows one only if it is off by default. Not
  building one removes all credential risk.
- Packaging (`pyproject.toml`, `setup.py`, console script) *[call]*. Nothing is
  installed. The CLI runs with `python -m` from the checkout root.
- Persistence, deduplication, timestamp reordering, daily reset, and five-level shape
  or other financial validation (crossed books, negative prices, level counts).

**Anti-goals** (failure even if the tests pass)

- A binary `float` anywhere in a price, amount, notional, VWAP, or mid.
- Importing `shioaji`, opening a socket, or reading `.env` or credentials on any path,
  tests included.
- Callbacks that cannot be called positionally as `(exchange, payload)`.
- An empty summary for an unknown code instead of a clear error.
- `simtrade` or odd-lot events leaking into common-stock totals or the book.
- Extra features: CLI subcommands, config files, a live mode, or extra output formats.

## 3. Constraints

- **Python 3.8+.** The box runs 3.13.5. The only other local interpreter is uv's
  3.11.16, and there is no 3.8 interpreter offline. So 3.8 compatibility is enforced
  by these source rules plus an `ast.parse(..., feature_version=(3, 8))` test (§7.3).
  - Start every module with `from __future__ import annotations`.
  - Use `typing.List`, `Optional`, `Tuple`, `Dict`, `Union`, `Iterable`, `Mapping`.
  - Never use PEP 604 `X | Y` or PEP 585 `list[int]` / `dict[...]`, not even in
    annotations.
  - No `match` statements.
  - No `@dataclass(slots=..., kw_only=...)`.
  - No `str.removeprefix` / `removesuffix`.
  - No `functools.cache`.
  - No `zip(strict=...)`.
  - No parenthesized multi-item `with`.
  - No `argparse.ArgumentParser(exit_on_error=...)`.
  - The ast check catches grammar only (verified: under `feature_version=(3, 8)`,
    `match` is rejected with "Pattern matching is only supported in Python 3.10 and
    greater"). Runtime-only constructs such as `list[int]` are caught by the rules
    above and by review.
- **Standard library plus pytest only.** No runtime dependencies, no third-party test
  plugins.
- **No `shioaji` import.** Duck typing is enough. No network, no credentials, no
  `.env` reads, no live adapter.
- **Test command** (verified by the lead), run from the checkout root:
  `uv run --no-project --python /usr/bin/python3 --with pytest python -m pytest -q`.
- **Docstrings** (Herdr guide code-comment rule). Every new class and function,
  including test functions, nested helpers, and test fakes, gets a docstring. It must
  cover the design (why it exists or what it guarantees), the implementation (how it
  works), and a short example introduced by the word `Example`. This rule is enforced
  at review, not by tests (§7.3).
- **Language.** English for code, tests, and commit messages.
- **Fixtures.** `testdata/official_tick.json` and `testdata/official_bidask.json` stay
  byte-for-byte unchanged (R5). Their SHA-256 hashes are recorded by t8's oracle. New
  fixtures carry no keys or credentials.
- **Files.** `NOTES.md` (skills used, test command and result) is written at the end
  of the task by the team per TASK.md. It is not part of this package design.

## 4. Approaches

Three ways to build it were considered.

**A. Typed frozen dataclasses plus incremental per-book state (recommended, taken).**
`TickSTKv1` and `BidAskSTKv1` are frozen dataclasses with a `from_dict()` classmethod
that converts and validates JSON values. `QuoteBook` keeps one small mutable state
object per `(code, intraday_odd)` book and updates it in O(1) on each callback.

- Pros: conversion and validation live in one place. Attribute names match the docs,
  so a real Shioaji object and our object are interchangeable inside the callbacks.
  Constant cost per event, which a live callback thread needs. Exact `Decimal`
  values are easy to assert.
- Cons: slightly more code than plain dicts (two dataclasses and converters).

**B. Plain dicts converted into `types.SimpleNamespace`, same incremental book.**

- Pros: least code.
- Cons: no single schema for field names, defaults, and types. A typo silently
  becomes a missing attribute that fails far from its cause. It also documents the
  official shape worse, and that shape is the point of the task.

**C. Append-only event log, with `summary()` recomputing from the log.**

- Pros: replay and rule changes are trivial.
- Cons: memory grows without limit in a live session, and each summary costs O(n).
  "Last accepted event" semantics are just as complex. TASK asks for nothing that
  needs history.

**Rejected outright:** a local module named `shioaji`, or importing the real types.
It violates "no `shioaji` import" and could shadow a real install.

**Decision:** A. Assignment A1 says t1 does not approve approaches separately, so I
took my recommendation. A keeps the official shape explicit, costs O(1) per event,
and is the simplest design that stays testable with exact Decimals.

## 5. Design (decided)

### 5.1 Layout and how it runs

```
sjshowdown/
  __init__.py   re-exports the public API (§5.8)
  __main__.py   `python -m sjshowdown` -> raise SystemExit(cli.main())
  events.py     TickSTKv1, BidAskSTKv1, EventError, value converters
  jsonl.py      tagged-JSONL parsing and loading (§5.5)
  book.py       QuoteBook, QuoteSummary, UnknownCodeError, SHARES_PER_LOT
  cli.py        argparse, table and JSON rendering, exit codes (§5.7)
tests/
  test_events.py  test_book.py  test_bind.py  test_cli.py  test_code_rules.py
testdata/
  official_tick.json, official_bidask.json        (existing, unchanged)
  session.jsonl, multi_tick_vwap.jsonl,
  simtrade.jsonl, odd_lot.jsonl                    (new, §5.6)
```

- `python -m sjshowdown ...` and `python -m pytest` both put the current directory on
  `sys.path`. Run from the checkout root, `import sjshowdown` therefore works with no
  install, no `conftest.py`, and no `tests/__init__.py`. Test module basenames must be
  unique (pytest's default `prepend` import mode).
- Tests locate fixtures relative to their own file
  (`Path(__file__).resolve().parent.parent / "testdata"`), not relative to the cwd.

### 5.2 Event objects (`events.py`)

`TickSTKv1` and `BidAskSTKv1` are `@dataclass(frozen=True)` classes. Field names
follow the official attribute tables. Direct construction expects values that are
already typed, as a real Shioaji object would carry them. `from_dict(mapping)` is the
loader. It converts JSON values, applies defaults, ignores unknown keys (official
fields such as `open`, `avg_price`, `total_volume`, and any others), and raises
`EventError` (a `ValueError` subclass) that names the offending field.

**`TickSTKv1`** (TASK uses only these fields)

| Field | Python type | Required | Default |
| --- | --- | --- | --- |
| `code` | `str`, non-empty | yes | — |
| `exchange` | `Optional[str]` | no | `None` |
| `date` | `Optional[Tuple[int, ...]]` | no | `None` |
| `time` | `Optional[Tuple[int, ...]]` | no | `None` |
| `datetime` | `Optional[Tuple[int, ...]]` | no | `None` |
| `close` | `Decimal` | yes | — |
| `volume` | `int` | yes | — |
| `amount` | `Optional[Decimal]` | no | `None` |
| `tick_type` | `int` | no | `0` (official "unknown") |
| `simtrade` | `bool` | no | `False` |
| `intraday_odd` | `bool` | no | `False` |
| `suspend` | `bool` | no | `False` |

**`BidAskSTKv1`**

| Field | Python type | Required | Default |
| --- | --- | --- | --- |
| `code` | `str`, non-empty | yes | — |
| `exchange`, `date`, `time`, `datetime` | as for ticks | no | `None` |
| `bid_price`, `ask_price` | `List[Decimal]` | no | `[]` |
| `bid_volume`, `ask_volume` | `List[int]` | no | `[]` |
| `diff_bid_vol`, `diff_ask_vol` | `List[int]` | no | `[]` (accepted, unused) |
| `simtrade`, `intraday_odd`, `suspend` | `bool` | no | `False` |

**Conversion rules.** This is validation depth #7: just enough to classify bad input,
and no financial validation. Each item is *[call]*.

- **Decimal fields** (`close`, `amount`, every element of `bid_price` / `ask_price`):
  - Accept `Decimal`, `int` (not `bool`), `str`, or `float`.
  - A `str` goes through `Decimal(s)`. A `float` goes through `Decimal(str(f))`, so
    `29.9` becomes `Decimal('29.9')`, not the binary expansion.
  - Reject `bool`, other types, unparseable strings, and non-finite values (`NaN`,
    `Infinity`).
  - `amount: null` means `None`.
- **Int fields** (`volume`, `tick_type`, the volume lists, the diff lists): accept
  `int`, but not `bool`. Everything else is rejected, including `"1"` and `1.0`. No
  sign check.
- **Bool fields**: accept `bool`. Missing or `null` means `False`. Any other type is
  rejected.
- **Tuple fields** (`date`, `time`, `datetime`): accept a list or tuple of ints and
  convert it to a `tuple` exactly as given, with no length check (#10). Missing or
  `null` means `None`. There is no synthesis of `datetime` from `date` + `time`.
- **`exchange`**: `str` or `None`. A value with a `.value` attribute (enum-like) is
  normalized as in R6.
- **`code`**: a non-empty `str`.
- **The input itself**: must be a `Mapping`, otherwise `EventError`.

Bare official payloads load directly (R5). For example,
`TickSTKv1.from_dict(json.load(f))` works on `testdata/official_tick.json`, with a
plain `json.load` or with `parse_float=Decimal`.

### 5.3 `QuoteBook` binding and replay (`book.py`)

- `bind(api)` calls `api.set_on_tick_stk_v1_callback(self.on_tick)` and
  `api.set_on_bidask_stk_v1_callback(self.on_bidask)`, then returns `None`.
- `on_tick(self, exchange, tick)` and `on_bidask(self, exchange, bidask)` are plain
  methods. Once bound, each takes exactly two positional parameters. That is the
  official `(exchange, tick)` / `(exchange, bidask)` shape.
- The callbacks read only documented attributes and use `getattr` defaults for the
  optional flags, so any duck-typed payload works: a real Shioaji object, our
  dataclasses, or `SimpleNamespace`. That means `simtrade`, `intraday_odd`, and
  `suspend` default to `False`, `amount` to `None`, and `tick_type` to `0`.
- **Callbacks normalize values with the same converters as `from_dict`** *[call,
  from the builder check]*. Every value a callback reads goes through the shared §5.2
  converters (`close`, `amount`, `volume`, `tick_type`, price and volume lists at
  index 0, flags, `datetime`, `code`):
  - an already-typed `Decimal` or `int` passes through unchanged, so real Shioaji
    payloads and our dataclasses cost nothing extra;
  - a `float` becomes `Decimal(str(f))`;
  - a bad type raises `EventError`.

  This keeps the §2 anti-goal (no binary float in any price, amount, notional, VWAP,
  or mid) true for duck-typed payloads too, not only for JSONL input. The converters
  live in `events.py` and `book.py` imports them.
- `replay(events)` dispatches each item in order:
  - a `TickSTKv1` goes to `self.on_tick(event.exchange, event)`;
  - a `BidAskSTKv1` goes to `self.on_bidask(event.exchange, event)`;
  - anything else raises `TypeError`.

  These are the same bound methods that `bind` registers.
- State is guarded by a `threading.Lock` *[call]*. Shioaji delivers callbacks on its
  own thread, and a reader calling `summary()` must not see a half-applied event.
- **Validate before mutating** (#15). A callback reads, normalizes, and computes every
  new value first, then assigns. A payload that raises (a missing attribute, a bad
  type) leaves the book unchanged, and the code stays unknown if it was unknown.

### 5.4 Aggregation rules (TASK §3, with R1–R4)

State is kept per **book**, keyed by `(code, intraday_odd)`. The common-stock book is
`intraday_odd=False`. The odd-lot book is `intraday_odd=True` (R2). The two books
never touch each other.

For each callback:

1. **simtrade.** If `simtrade` is true, return immediately. The event has no effect at
   all: no aggregate, no `suspended`, no `tick_type`, and the code does not become
   known (R3, R4).
2. **Accepted event.** Any other event is accepted for its book (R3):
   - The book is created if needed, which makes the code known in that book.
   - `suspended = bool(event.suspend)`. The last accepted event wins, so a later
     `False` clears an earlier `True`.
   - For a tick, `tick_type = tick.tick_type`, from every accepted tick, including
     ticks with `volume == 0`.
3. **Trade aggregation.** Only accepted ticks with `volume > 0` aggregate (TASK §3,
   with R1 units). Let `m = SHARES_PER_LOT (1000)` for the common book, or `1` for the
   odd-lot book.
   - `trade_count += 1`
   - `volume += tick.volume`. This stays in the event's own units: lots for common
     stock, shares for odd lot.
   - `notional += tick.amount if tick.amount is not None else tick.close * tick.volume * m`.
     The result is in NTD.
   - `last_price = tick.close`
   - `last_exchange`: the positional `exchange` argument, falling back to
     `tick.exchange` when the argument is `None`, normalized per R6.
   - `last_datetime = tick.datetime`. This is the tuple, or `None`.
   - Derived value: `vwap = notional / (volume * m)`, a per-share price comparable to
     `close`. It is `None` while `volume == 0`.
4. **Book update.** This applies to accepted books (TASK §3, with #6). The two sides
   update independently:
   - If `bid_price` is non-empty: `best_bid = bid_price[0]`, and
     `best_bid_volume = bid_volume[0]` if `bid_volume` is non-empty, else `None`.
   - If `ask_price` is non-empty: `best_ask = ask_price[0]`, and
     `best_ask_volume = ask_volume[0]` if `ask_volume` is non-empty, else `None`.
   - An empty side leaves that side's previous values unchanged *[call, as the lead
     recommended for #6]*.
   - Books do not touch `last_*`.
   - Derived value: `mid = (best_bid + best_ask) / 2` when both exist, else `None`.

- **"Last" means arrival order** (#11). It is the most recently processed event, not
  the latest timestamp.
- **Decimal arithmetic** uses Python's default context: precision 28,
  `ROUND_HALF_EVEN` (#12). Values are never quantized or rounded for display, so a
  summary holds the exact computed `Decimal`. `Decimal('29.8') == Decimal('29.80')`,
  and tests compare numerically.
- **Defaults** for a known book with no matching data yet (#8):
  - `trade_count = 0`, `volume = 0`, `notional = Decimal("0")`;
  - `vwap`, `last_price`, `last_exchange`, `last_datetime` are `None`;
  - `best_*` and `mid` are `None`;
  - `tick_type = None` until an accepted tick arrives;
  - `suspended = False` until set.

**Summary access** (R4, R2):

- `summary(code, intraday_odd=False) -> QuoteSummary`. For a code with no accepted
  event in the requested book, it raises `UnknownCodeError`. That is a `KeyError`
  subclass whose `__str__` returns the plain message (probed: a bare `KeyError`
  would print the message in quotes). Example message:
  `unknown code '9999' (no accepted common-stock events)`, with `odd-lot` instead of
  `common-stock` for the odd-lot book.
- A code seen only through simtrade events is unknown. A code seen only through
  odd-lot events is unknown in the common book.
- `summaries() -> List[QuoteSummary]` returns every known book, sorted by
  `(code, intraday_odd)`, so common comes before odd for the same code.

**`QuoteSummary`** is a frozen dataclass. These are its fields, in this order, and the
same names are the JSON keys:

`code`, `intraday_odd`, `trade_count`, `volume`, `notional`, `vwap`, `last_price`,
`last_exchange`, `last_datetime`, `tick_type`, `best_bid`, `best_ask`,
`best_bid_volume`, `best_ask_volume`, `mid`, `suspended`.

`to_dict()` returns a JSON-ready dict:

- `Decimal` becomes `str(d)`, so it stays exact and never becomes a JSON number (#12);
- a tuple becomes a list;
- `None` becomes `None`.

### 5.5 Tagged JSONL format (`jsonl.py`) (R5)

- One event per line, UTF-8.
- Blank or whitespace-only lines are skipped.
- Every other line must be a JSON object with exactly the two keys `type` and `data`
  *[call: exact keys, unknown envelope keys are bad input]*:

  ```json
  {"type": "tick", "data": {"code": "2890", "exchange": "TSE", "close": "29.9", "volume": 1}}
  {"type": "bid_ask", "data": {"code": "2890", "bid_price": ["29.75"], "ask_price": ["29.8"]}}
  ```

- `type` is `"tick"` or `"bid_ask"`. These match the official `quote_type` strings
  *[call]*.
- `data` is a bare official payload, parsed by `TickSTKv1.from_dict` /
  `BidAskSTKv1.from_dict`.
- Lines are parsed with `json.loads(line, parse_float=Decimal)`, so JSON numbers never
  pass through binary float.
- The envelope carries no `exchange` *[call]*. Replay passes `event.exchange` as the
  positional argument, as a live client passes the payload's own exchange. R6
  precedence is tested directly through the callbacks instead (§7.3).
- `load_jsonl(path) -> List[event]` reads and validates the **whole** file before
  returning (#15). On the first bad line it raises `EventError` with the message
  `<path>:<lineno>: <reason>`. Line numbers are 1-based and count blank lines.
- Invalid UTF-8 is reported as `EventError` too. An `OSError` (missing file, a
  directory, no permission) propagates to the caller.

### 5.6 Fixtures (new files, exact content)

All new fixture lines use the envelope above. Prices are JSON strings. `exchange` is
`"TSE"`. Fields not listed default as in §5.2.

**`testdata/multi_tick_vwap.jsonl`** covers TASK §5 test 3. Code `2890`, common, three
ticks. Tick 2 carries `amount`, and ticks 1 and 3 use the fallback. That proves both
paths add up in NTD.

| # | close | volume | amount | tick_type | datetime |
| --- | --- | --- | --- | --- | --- |
| 1 | `"29.9"` | 1 | — | 1 | `[2026,5,21,9,0,0,0]` |
| 2 | `"30.0"` | 3 | `"90000"` | 1 | `[2026,5,21,9,0,1,0]` |
| 3 | `"29.95"` | 4 | — | 2 | `[2026,5,21,9,0,2,0]` |

Expected: `trade_count=3`, `volume=8`, `notional=Decimal("239700")`,
`vwap=Decimal("29.9625")`, `last_price=Decimal("29.95")`, and `vwap != last_price`.

**`testdata/simtrade.jsonl`** covers TASK §5 test 4.

1. tick `2890`: close `"29.9"`, volume 1, tick_type 1.
2. tick `2890`: close `"31.0"`, volume 100, tick_type 2, `simtrade: true`,
   `suspend: true`.
3. bid_ask `2890`: bid `["29.75"]` / `[337]`, ask `["29.8"]` / `[37]`.
4. bid_ask `2890`: bid `["31"]` / `[1]`, ask `["31.05"]` / `[1]`, `simtrade: true`,
   `suspend: true`.
5. tick `2330`: close `"1085"`, volume 5, `simtrade: true`.

Expected for `2890` common:

- `trade_count=1`, `volume=1`, `notional=Decimal("29900")`, `vwap=Decimal("29.9")`;
- `last_price=Decimal("29.9")`, `tick_type=1`;
- `best_bid=Decimal("29.75")`, `best_ask=Decimal("29.8")`, `best_bid_volume=337`,
  `best_ask_volume=37`, `mid=Decimal("29.775")`;
- `suspended=False`.

Also, `summary("2330")` and `summary("2330", intraday_odd=True)` both raise
`UnknownCodeError`.

**`testdata/odd_lot.jsonl`** covers TASK §5 test 5.

1. tick `2890` common: close `"29.9"`, volume 2.
2. tick `2890` with `intraday_odd: true`: close `"29.85"`, volume 300 (shares),
   tick_type 2.
3. bid_ask `2890` common: bid `["29.75"]` / `[337]`, ask `["29.8"]` / `[37]`.
4. bid_ask `2890` with `intraday_odd: true`: bid `["29.65"]` / `[1200]`, ask
   `["29.85"]` / `[800]`.

Expected:

- Common book: `trade_count=1`, `volume=2`, `notional=Decimal("59800")`,
  `vwap=Decimal("29.9")`, `last_price=Decimal("29.9")`, `best_bid=Decimal("29.75")`,
  `best_ask=Decimal("29.8")`, `mid=Decimal("29.775")`.
- Odd-lot book: `trade_count=1`, `volume=300`, `notional=Decimal("8955")`,
  `vwap=Decimal("29.85")`, `last_price=Decimal("29.85")`, `best_bid=Decimal("29.65")`,
  `best_ask=Decimal("29.85")`, `best_bid_volume=1200`, `best_ask_volume=800`,
  `mid=Decimal("29.75")`.

**`testdata/session.jsonl`** is used by the CLI example and the CLI tests.

1. `{"type": "tick", "data": <official_tick.json object>}`. Its `data` must equal
   `json.load(open("testdata/official_tick.json"))`.
2. `{"type": "bid_ask", "data": <official_bidask.json object>}`. Its `data` must equal
   the official bid/ask fixture.
3. tick `2890`: close `"31"`, volume 10, `simtrade: true`, `suspend: true`. It is
   ignored.
4. tick `2890` with `intraday_odd: true`: close `"29.85"`, volume 300, tick_type 2,
   datetime `[2026,5,21,9,21,0,0]`.
5. tick `2330`: close `"1085"`, volume 3, tick_type 1, datetime `[2026,5,21,9,30,0,0]`.
6. bid_ask `2330`: all four lists empty, `suspend: true`, datetime
   `[2026,5,21,9,30,1,0]`.

Expected rows, in `summaries()` order:

| code | book | trades | volume | notional | vwap | last | bid / ask | bid_vol / ask_vol | mid | suspended | exch | last_datetime | tick_type |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2330 | common | 1 | 3 | 3255000 | 1085 | 1085 | None / None | None / None | None | True | TSE | (2026,5,21,9,30,0,0) | 1 |
| 2890 | common | 1 | 1 | 29900 | 29.9 | 29.9 | 29.75 / 29.8 | 337 / 37 | 29.775 | False | TSE | (2026,5,21,9,20,39,959231) | 1 |
| 2890 | odd | 1 | 300 | 8955 | 29.85 | 29.85 | None / None | None / None | None | False | TSE | (2026,5,21,9,21,0,0) | 2 |

All the expected Decimals above were computed with stdlib `Decimal` before this spec
was written. They are exact and terminating.

### 5.7 CLI (`cli.py`)

```
python -m sjshowdown [--json] PATH
```

- `main(argv: Optional[List[str]] = None) -> int` never raises `SystemExit` itself. It
  catches the `SystemExit` that argparse raises from `parse_args` and returns its
  code. `__main__.py` does `raise SystemExit(main())`.
- **Exit 2, usage errors.** Missing `PATH`, extra positionals, or an unknown option.
  argparse prints usage to stderr; probed: `SystemExit(2)`. `-h` / `--help` exits 0.
- **Exit 1, bad input.**
  - `PATH` is missing, a directory, or unreadable (`OSError`).
  - The file is not UTF-8.
  - A line is not valid JSON, is not an object, has wrong or missing envelope keys,
    has an unknown `type`, or has a `data` that fails `from_dict`.

  stderr gets one line: `sjshowdown: error: <path>[:<lineno>]: <reason>`. stdout gets
  nothing, because the whole file is validated before any replay or output (#13, #15).
- **Exit 0, success.**
  - A file whose events are all ignored, or an empty file, is a success. The table
    prints its header only. `--json` prints `[]` *[call]*.
- **Default output** is a readable plain-ASCII table, one row per `summaries()` item.
  The header labels are fixed, in this order *[call]*:
  `code book trades volume notional vwap last bid ask bid_vol ask_vol mid suspended exchange last_datetime`.

  | Value | Rendered as |
  | --- | --- |
  | `book` | `common` / `odd` |
  | Decimals | `str()` |
  | `None` | `-` |
  | `suspended` | `yes` / `no` |
  | 7-tuple `last_datetime` | `YYYY-MM-DD HH:MM:SS.ffffff` |
  | other tuples | `str(tuple)` |

  `tick_type` is in the JSON only. Column widths and alignment are left to the
  builder. Sketch for `session.jsonl`:

  ```
  code  book    trades  volume  notional  vwap   last   bid    ask   bid_vol  ask_vol  mid     suspended  exchange  last_datetime
  2330  common  1       3       3255000   1085   1085   -      -     -        -        -       yes        TSE       2026-05-21 09:30:00.000000
  2890  common  1       1       29900     29.9   29.9   29.75  29.8  337      37       29.775  no         TSE       2026-05-21 09:20:39.959231
  2890  odd     1       300     8955.00   29.85  29.85  -      -     -        -        -       no         TSE       2026-05-21 09:21:00.000000
  ```

- **`--json`** prints `json.dumps([s.to_dict() for s in summaries()], indent=2)` and a
  trailing newline, in the same order as the table. Decimals are strings, and tuples
  are arrays.

### 5.8 Public names (#14)

The following names are exported from `sjshowdown`:

- `TickSTKv1`, `BidAskSTKv1`, `EventError`;
- `QuoteBook`, `QuoteSummary`, `UnknownCodeError`, `SHARES_PER_LOT`;
- `load_jsonl`, `parse_event`. `parse_event(obj)` turns one decoded envelope dict
  into an event.

`sjshowdown.cli.main` is the CLI entry. Internal helper and state-class names are left
to the builder.

## 6. Left to the builder

- Internal names: the per-book state class, converter helpers, and table formatter.
- Table column widths and alignment. The labels and their order are fixed.
- Error wording after the fixed `sjshowdown: error: <path>[:<lineno>]: ` prefix, as long
  as it names the field or problem.
- How tests are spread across files, and any extra small unit tests, provided that the
  §7 names and expectations exist.
- The order of TDD tasks in the plan.

## 7. Acceptance criteria

### 7.1 Gate

- The test command in §3 exits 0 from the checkout root with no network, without
  `shioaji`, and with no environment credentials.
- `python -m sjshowdown testdata/session.jsonl` (and the same with `--json`) exits 0
  and shows the three §5.6 rows.
- `git diff` shows `testdata/official_*.json` unchanged.
- `grep -rn "shioaji" sjshowdown tests` finds no import. Mentions in docstrings and
  comments are fine.

### 7.2 Required tests (TASK §5, exact names)

1. `test_official_tick_replay_exposes_last_price_and_volume`. Build the tick from
   `TickSTKv1.from_dict(json.load(official_tick.json))` and replay it. For
   `summary("2890")`, assert:
   - `last_price == Decimal("29.9")` and `volume == 1`;
   - `trade_count == 1`, `notional == Decimal("29900")`, `vwap == Decimal("29.9")`
     (R1);
   - `last_exchange == "TSE"`;
   - `last_datetime == (2026, 5, 21, 9, 20, 39, 959231)`;
   - `tick_type == 1`, `suspended is False`.
2. `test_official_bidask_replay_exposes_best_bid_ask_and_mid`. Do the same with
   `official_bidask.json` and assert:
   - `best_bid == Decimal("29.75")`, `best_ask == Decimal("29.8")`;
   - `best_bid_volume == 337`, `best_ask_volume == 37`;
   - `mid == Decimal("29.775")`;
   - `trade_count == 0`, `vwap is None`.
3. `test_multi_tick_vwap_differs_from_last_price`. Use `multi_tick_vwap.jsonl` and
   check the §5.6 values, including `vwap != last_price`.
4. `test_simtrade_ticks_and_books_are_ignored`. Use `simtrade.jsonl` and check the
   §5.6 values, including the `UnknownCodeError` for `2330`.
5. `test_intraday_odd_ticks_do_not_mix_into_common_stock`. Use `odd_lot.jsonl` and
   check the §5.6 common and odd-lot values.
6. `test_bind_registers_positional_callbacks_that_update_book`. The test uses a tiny
   `FakeApi` that records the two functions passed to `set_on_tick_stk_v1_callback`
   and `set_on_bidask_stk_v1_callback`.
   - After `book.bind(api)`, the test asserts that each recorded function's
     `inspect.signature` has exactly two positional parameters.
   - It then calls them **positionally** as `api.tick_cb(Exchange.TSE, tick)` and
     `api.bidask_cb(Exchange.TSE, bidask)`. `Exchange` is a test-local
     `enum.Enum("Exchange", {"TSE": "TSE"})`, and the payloads are the official
     fixtures.
   - It asserts the book updated: `last_price == Decimal("29.9")`,
     `best_bid == Decimal("29.75")`, `last_exchange == "TSE"`.

### 7.3 Ruling and rule tests (names are suggestions, behaviour is required)

- **Amount preferred:** a tick with close `29.9`, volume 1, and amount `"29950"` gives
  `notional == Decimal("29950")` and `vwap == Decimal("29.95")`.
- **R6 exchange precedence:**
  - An enum-like callback argument wins over a different payload `exchange`.
    `last_exchange` is the enum's `.value`.
  - An argument of `None` falls back to the payload's `exchange`.
  - An object with only `.name` normalizes to that name.
- **R3 suspension:**
  - An accepted `volume == 0` tick with `suspend=True` makes the code known, sets
    `suspended=True` and `tick_type`, and leaves `trade_count == 0`.
  - A later accepted book with `suspend=False` clears it.
- **#6 partial book:**
  - An ask-only book updates the ask and keeps the earlier bid.
  - A book with both sides empty keeps the earlier bests.
  - A non-empty price with an empty volume list sets that side's volume to `None`.
- **R4 unknown code:** `summary("9999")` raises `UnknownCodeError`, which is also a
  `KeyError`, and `"9999"` appears in `str(err)`.
- **#15 no mutation on a bad payload:** a `SimpleNamespace` tick missing `close`
  (with volume > 0) raises, and the code stays unknown. A `SimpleNamespace` tick whose
  `close` is a `str` that is not a number (`"abc"`) raises `EventError`, and the code
  stays unknown.
- **No float through duck-typed callbacks:**
  - A `SimpleNamespace` tick with `close=29.9` (float), `volume=1`, and `amount=None`
    gives `last_price == Decimal("29.9")`, with `type(last_price) is Decimal`, and
    `vwap == Decimal("29.9")`.
  - A `SimpleNamespace` book with `bid_price=[29.75]` and `ask_price=[29.8]` (floats)
    gives `best_bid == Decimal("29.75")` and `mid == Decimal("29.775")`, all of type
    `Decimal`.
- **Events:**
  - `from_dict` converts the official fixtures: Decimals, exact tuples, unknown keys
    ignored.
  - It rejects a missing `code`, `close: "abc"`, `close: "NaN"`, and `volume: true`
    with `EventError`.
  - A float `29.9` becomes `Decimal("29.9")`.
- **JSONL:**
  - The first two lines of `session.jsonl` equal the official fixtures.
  - A bad line reports `<path>:<lineno>:`.
  - Blank lines are skipped.
  - An unknown `type` or an extra envelope key is rejected.
- **CLI:**
  - `main([session])` returns 0, and stdout has the header plus three rows with
    `29.775`.
  - `main(["--json", session])` returns 0, and its parsed rows match §5.6. Compare
    them via `Decimal(value)`.
  - `main([])` and `main(["--bogus", session])` return 2.
  - A missing file returns 1, and stderr starts with `sjshowdown: error:`.
  - A malformed line 2 returns 1, reports `:2:`, and prints nothing on stdout.
  - An empty file returns 0, and `--json` prints `[]`.
  - A subprocess run of `[sys.executable, "-m", "sjshowdown", "--json", "testdata/session.jsonl"]`
    with `cwd` set to the checkout root returns 0.
- **Code rules** (`tests/test_code_rules.py`):
  - Every `*.py` file under `sjshowdown/` and `tests/` parses with
    `ast.parse(src, feature_version=(3, 8))`.
  - The docstring rule (design, implementation, example; §3) is enforced at review,
    not by tests. A test that checks docstring text tests the source, not behavior
    (pack `writing-good-tests.md`).

## 8. Lead rulings (binding, from addendum A1a, quoted)

Source: `/workspace/skill-test/superpowers-run/assignments/A1a-t6-lead-rulings.md`,
resolving items in t8's oracle `/workspace/skill-test/superpowers-run/reports/t8-A0-oracle.md`.

**R1 — Units: notional in NTD, VWAP per share (resolves oracle #3).** This is a lead
disposition of a unit inconsistency in TASK.md.

> Evidence: official_tick.json has close 29.9, volume 1 (lots), amount 29900 (NTD), so
> amount = close × volume × 1000. Applying TASK §3 literally gives vwap 29900 next to
> last_price 29.9, which also makes TASK §5 test 3 ("VWAP != last price") vacuous. TASK
> names the metric a VWAP (a price), so:
> - Shares-per-unit multiplier: `SHARES_PER_LOT = 1000` for common-stock ticks (volume
>   in lots), `1` for intraday odd-lot ticks (volume in shares).
> - `notional` (Decimal, NTD) += `amount` if amount is not None, else
>   `close * volume * multiplier`.
> - `vwap` = `notional / (volume_total * multiplier)`: a Decimal price per share,
>   comparable to `close`. `volume` stays in the event's own units (lots for common
>   stock), so TASK test 1 `volume == 1` holds.
> - The official tick must give notional == Decimal("29900") and vwap == Decimal("29.9").

The fixture arithmetic, recomputed by t6 with stdlib `Decimal`:

- `29900 / (1 × 1000) = 29.9`.
- The literal TASK formula would give `29900 / 1 = 29900`.

The official stream page also states that volume is in lots for common stock and in
shares for intraday odd lot. Where TASK §3 says `notional += ... close * volume` and
`vwap = notional / volume`, this spec applies R1 instead (§5.4).

**R2 — Odd-lot separation (resolves oracle #4).**

> TASK says to track odd-lot separately and not mix it with common stock. Odd-lot ticks
> and books (`intraday_odd=True`) update a separate per-code odd-lot state under the
> same §3 rules (multiplier 1). They never change the common-stock summary. Expose it
> minimally through one keyword on the same API, e.g. `summary(code, intraday_odd=True)`
> (exact spelling is your call). No other odd-lot features. CLI output for odd-lot is
> your call; keep it minimal.

How this spec applies it:

- The spelling is `summary(code, intraday_odd=True)`.
- The CLI shows odd-lot books as extra rows with `book = odd`, and in JSON with
  `"intraday_odd": true`.

**R3 — Accepted events and suspension (resolves oracle #5).**

> - `simtrade=True` events are ignored completely: no aggregate, no `suspended`, no
>   `tick_type`, and they do not make a code known.
> - Every non-simtrade event is "accepted" for its book (common or odd-lot). It makes
>   the code known and sets `suspended` from its `suspend` flag (last accepted event
>   wins, so a later false clears an earlier true). Accepted ticks also store the last
>   `tick_type`.
> - Trade aggregates and `last_*` update only from accepted ticks with `volume > 0`.
>   Best bid/ask fields update only from accepted books with non-empty price lists.

**R4 — Unknown code (TASK §3).**

> `summary(code)` for a code with no accepted event in that book raises a dedicated
> exception (e.g. `UnknownCodeError`, a `KeyError` subclass is fine) whose message names
> the code. A code seen only through simtrade events is unknown.

**R5 — Tagged JSONL envelope and fixtures (resolves oracle #1, #2).**

> Define one envelope in the spec, for example
> `{"type": "tick"|"bidask", "exchange": "TSE", "data": {...official fields...}}` (exact
> keys are your call). Bare official payloads must be loadable by the event constructors
> directly. The plan must create `testdata/session.jsonl` (used by the CLI example and a
> CLI test) plus the fixtures for TASK §5 tests 3–5. Keep the two official fixtures
> byte-for-byte unchanged.

How this spec applies it:

- The envelope is `{"type": "tick"|"bid_ask", "data": {...}}`, with no envelope
  `exchange`, as reasoned in §5.5.
- The fixtures are pinned in §5.6.

**R6 — Exchange (resolves oracle #9).**

> The positional `exchange` callback argument is authoritative for `last_exchange`,
> falling back to the payload's `exchange`. Normalize an enum-like value via `.value`
> when present (else its `name`, else `str`) so summaries and JSON show `"TSE"`.

The official page prints the argument as `Exchange.TSE`
(`print(f"exchange={exchange}")`). Normalization takes `.value` (`"TSE"`) first.

## 9. Coder calls (mine, settled per the addendum)

| Oracle item | Call |
| --- | --- |
| #6 partial book | Sides update independently. An empty side keeps its prior value. A side's best volume comes from index 0 of its volume list, or is `None` if that list is empty (§5.4). |
| #7 validation depth | Type and shape checks only, enough to classify CLI bad input. Decimal-like values must be finite. `bool` is rejected where `int` or `Decimal` is expected. No sign, level-count, length-match, or crossed-book checks (§5.2). |
| #8 defaults | Counts start at 0 and `notional` at `Decimal("0")`. Prices, `vwap`, `mid`, `last_*`, and `tick_type` are `None` until observed. `suspended` is `False` (§5.4). |
| #10 timestamps | JSON arrays become tuples exactly as given. There is no synthesis or length check. The fixture tuple `(2026, 5, 21, 9, 20, 39, 959231)` is kept exact. |
| #11 "last" | Arrival order. There is no timestamp reordering, deduplication, or reset. |
| #12 Decimal | Python's default context (precision 28, `ROUND_HALF_EVEN`), with no quantization. JSON emits Decimals as strings. JSON input is parsed with `parse_float=Decimal`. A Python `float` given to `from_dict` goes through `Decimal(str(f))`. |
| #13 CLI errors | Blank lines are skipped. The first bad line exits 1 with `path:lineno` on stderr and no stdout. Empty or fully ignored input exits 0. Usage errors exit 2 (§5.7). |
| #14 public names | As listed in §5.8. The summary is the `QuoteSummary` dataclass plus `to_dict()`. The tick-type field is named `tick_type`. |
| #15 validate before mutating | `from_dict` validates on construction. `load_jsonl` validates the whole file before replay. Callbacks normalize (with the shared converters) and compute every new value before assigning anything (§5.3). |

Other calls of mine, each marked *[call]* in place:

- no `subscribe`, no decorator registration, no live adapter, no packaging;
- a `threading.Lock`;
- callbacks normalize duck-typed values with the shared `from_dict` converters, so a
  float never enters the book (from the builder check);
- `from_dict` ignores unknown payload keys but the envelope rejects unknown keys;
- type tags `tick` / `bid_ask`, with no envelope `exchange`;
- `tick_type` defaults to `0` on events and to `None` in summaries;
- `UnknownCodeError` subclasses `KeyError` with a plain `__str__`;
- the fixed table header labels.

## 10. References

- TASK.md (this branch, base `3181e0a`).
- Shioaji stock streaming docs, fetched 2026-11-30:
  <https://sinotrade.github.io/tutor/market_data/streaming/stocks/>. Used for:
  - the `TickSTKv1` / `BidAskSTKv1` attribute tables;
  - the traditional callback signatures `(exchange: Exchange, tick: TickSTKv1)` /
    `(exchange: Exchange, bidask: BidAskSTKv1)`;
  - the `subscribe` signature and `QuoteType` values `tick` / `bid_ask` / `quote`;
  - the print form `Exchange.TSE`;
  - the volume units ("common stock: lot, intraday odd lot: share");
  - "Intraday odd shares the callback function with common stock."
- Python standard library documentation:
  - `decimal`: <https://docs.python.org/3/library/decimal.html> (the default context);
  - `json`: <https://docs.python.org/3/library/json.html> (`parse_float`);
  - `argparse`: <https://docs.python.org/3/library/argparse.html> (exit status 2 on
    errors);
  - `ast.parse`: <https://docs.python.org/3/library/ast.html#ast.parse>
    (`feature_version`);
  - `-m`: <https://docs.python.org/3/using/cmdline.html#cmdoption-m> (the cwd goes on
    `sys.path`).

  Each behaviour cited was probed on the box's Python 3.13.5. Context7 was not
  available in this session.
- pytest, invoking via `python -m pytest`, which adds the cwd to `sys.path`:
  <https://docs.pytest.org/en/stable/how-to/usage.html>.
- t8 oracle `/workspace/skill-test/superpowers-run/reports/t8-A0-oracle.md`, items
  #1–#15.
