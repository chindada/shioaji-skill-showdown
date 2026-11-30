# SPEC — Shioaji-shaped stock quote book (`sjshowdown`)

Synthesized with the mattpocock `to-spec` skill from TASK.md (base commit `3181e0a`) and the settled grilling record (questions Q1–Q39). Citations of the form "TASK.md:N" refer to lines of TASK.md at that commit.

## Problem Statement

A developer building on Shioaji's Python streaming API wants a per-stock quote summary from the live tick and five-level bid/ask callbacks. The summary covers trade count, volume, notional, VWAP, last trade, best bid and ask with sizes, mid, and whether the stock is suspended. The developer faces these problems:

- **No offline access.** They cannot develop or test against the real API offline. Even simulation mode needs a real API key pair and a login (TASK.md:21-29), and the real `shioaji` wheel must not become a test dependency.
- **Shape mismatch.** Code written against home-made data shapes breaks when it meets the real client. The component has to use exactly Shioaji's field names, types and positional callback signatures, so that it can be bound to a real client unchanged.
- **Shared callbacks.** Trial-match ("simtrade") events and intraday odd-lot events arrive through the same callbacks as regular common-stock events. Mixed in naively, they silently corrupt VWAP, volume, last price and the best quotes.
- **Unit trap in VWAP.** Common-stock tick volume is in lots of 1000 shares while the tick amount is in NTD (TASK.md:78-79). A naive VWAP is therefore off by a factor of 1000, or mixes units, depending on whether the amount is present.
- **No quick inspection.** They need a fast way to inspect a recorded session from the terminal, as a human-readable table or as exact machine-readable JSON, with predictable exit codes for scripting.

## Solution

`sjshowdown` is a small, offline, standard-library-only Python package with a command-line entry point.

- **Event types.** It provides tick and bid/ask event types named and shaped like Shioaji's `TickSTKv1` and `BidAskSTKv1`, loaded from official-shaped mappings or JSONL session files. All money values are exact Decimals.
- **`QuoteBook`.**
  - It registers official-signature callbacks on any duck-typed Shioaji-like API object, so wiring into a real client is a single call.
  - It can also replay recorded events through those same callbacks, so offline results match live behaviour.
  - It keeps one board for common stock and a separate board for intraday odd lots.
  - It ignores trial-match events completely and tracks the suspended flag.
  - It returns an immutable summary per code. VWAP is in the same per-share unit as the last price.
  - An unknown code is reported as a clear error, never as an empty result.
- **CLI.** `python -m sjshowdown` reads a JSONL session and prints an aligned table, or JSON with `--json`. It exits 0 on success, 1 on bad input and 2 on usage errors.
- **Tests.** The test suite runs fully offline with pytest and the two official fixtures, plus one shared session fixture. It needs no credentials, no network and no `shioaji` install.

## User Stories

1. As a trading-tool developer, I want event types named `TickSTKv1` and `BidAskSTKv1` with Shioaji's official field names, so that code written against fixtures reads the same as code written against the live API.
2. As a trading-tool developer, I want to load the official documented 2890 tick and bid/ask callback payloads from plain mappings, so that I can reproduce the documented examples offline.
3. As a trading-tool developer, I want `close`, `amount` and every bid/ask price converted to exact `Decimal`, so that no binary-float rounding enters price or money calculations.
4. As a trading-tool developer, I want fractional or exponent numbers in session files decoded directly as `Decimal` rather than float, while integer numbers stay integers, so that a value such as 29.9 stays exactly 29.9 and volumes stay whole counts.
5. As a trading-tool developer, I want the other official fields (open, average price, high, low, day totals, change fields, closing odd-lot fields and so on) accepted and ignored, so that I can feed complete official payloads without trimming them.
6. As a trading-tool developer, I want a single clear input error type for malformed fields, so that I can catch every input problem in one place. Malformed fields include a float price, a boolean volume, a string flag, a non-numeric or non-finite price, a missing code, close or volume, and a non-integer time element.
7. As a trading-tool developer, I want missing optional flags to default to false, a missing amount to none and a missing tick type to 0 ("unknown"), so that minimal payloads load the way TASK.md's "false/missing" wording implies.
8. As a trading-tool developer, I want `date`, `time` and `datetime` exposed as tuples of integers, so that they match the documented callback payload.
9. As a strategy developer, I want `QuoteBook.bind(api)` to register its callbacks through `set_on_tick_stk_v1_callback` and `set_on_bidask_stk_v1_callback`, so that wiring the book into a real Shioaji client is one call.
10. As a strategy developer, I want the registered callbacks to take `(exchange, tick)` and `(exchange, bidask)` positionally, so that Shioaji can invoke them exactly as documented.
11. As a strategy developer, I want the callbacks to accept Shioaji's own payload objects by attribute access (duck typing), so that I never convert live objects into this package's types.
12. As a strategy developer, I want to replay recorded events through the same callbacks that `bind` registers, so that offline results are produced by the same code path as live results.
13. As a strategy developer, I want replay to reject anything that is not a tick or bid/ask event, so that a wrong object fails loudly instead of being skipped.
14. As a strategy developer, I want each code's trade count and volume to grow only from real trades (not simtrade) with positive volume, so that zero-volume and trial-match ticks never count as trades.
15. As a strategy developer, I want notional to use the exchange-reported tick amount whenever it is present, so that it matches the official NTD figure.
16. As a strategy developer, I want notional to fall back to close × volume × lot size when the amount is absent, so that such ticks still contribute in NTD and never mix units with ticks that carry an amount.
17. As a strategy developer, I want VWAP as an exact Decimal in the same per-share unit as the last price, so that I can compare VWAP with the last trade directly.
18. As a strategy developer, I want VWAP reported as none while no trade has been counted, so that "no trades yet" is never mistaken for a price of zero.
19. As a strategy developer, I want the last price, last exchange and last datetime taken from the most recently counted trade, so that "last" reflects real trading.
20. As a strategy developer, I want the last tick type (1 ask, 2 bid, 0 unknown) kept from the most recent accepted tick, so that I can see which side the latest tick hit.
21. As a strategy developer, I want the best bid and ask, their sizes and the mid from the most recent real book, so that I know the current top of book.
22. As a strategy developer, I want an empty side of an incoming book to leave the previous best value of that side unchanged, so that a one-sided update does not erase known quotes.
23. As a strategy developer, I want a best size reported as none when its volume list is empty, so that a missing size is never invented.
24. As a strategy developer, I want the mid computed exactly only when both a best bid and a best ask are known, so that a half-known book never produces a misleading mid.
25. As a strategy developer, I want trial-match (simtrade) ticks and books ignored completely, so that pre-open trial matching never pollutes VWAP, last price, best quotes or the suspended flag.
26. As a strategy developer, I want a code seen only in trial-match events treated as unknown, so that trial-only activity does not look like a real but idle stock.
27. As a strategy developer, I want intraday odd-lot ticks and books never to change common-stock volume, VWAP, last price or best quotes, so that odd-lot shares never mix with board lots.
28. As a strategy developer, I want odd-lot events tracked on their own board with the same rules, so that I can still inspect odd-lot activity separately.
29. As a strategy developer, I want odd-lot volume kept in shares and odd-lot VWAP per share, so that both boards report VWAP in the same unit as their last price.
30. As a strategy developer, I want `suspended` to reflect the most recent accepted tick or book, including zero-volume ticks and empty books, so that I know whether the latest information marks the stock suspended.
31. As a strategy developer, I want events applied strictly in arrival order, so that "last" means what the feed delivered last, with no reordering by timestamp.
32. As a strategy developer, I want `last_datetime` to be the tick's own `datetime` exactly as delivered, so that no time is synthesized or second-guessed.
33. As a strategy developer, I want the last exchange normalized to its short string form (for example "TSE") whether Shioaji passes an enum or a plain string, so that summaries are stable and printable.
34. As a strategy developer, I want a summary request for an unknown code to raise an error that names the code and, for odd lots, the board, so that a typo is never mistaken for an idle stock.
35. As a strategy developer, I want the summary to be an immutable snapshot, so that later events cannot change a value I already hold.
36. As a strategy developer, I want a summary convertible to a plain dictionary, so that I can log or serialize it.
37. As a strategy developer, I want the sorted list of codes known on the common board, so that I can iterate every summary.
38. As a CLI user, I want `python -m sjshowdown <session file>` to print an aligned table with one row per known common-stock code, so that I can read a session at a glance.
39. As a CLI user, I want `--json` to print a JSON array of full summaries with Decimals as exact strings, so that downstream tools keep full precision without float drift.
40. As a CLI user, I want each session line to be an envelope with a `type` of `tick` or `bid_ask` and the official payload under `data`, so that recorded official payloads can be pasted in unchanged.
41. As a CLI user, I want blank lines in a session file skipped, so that hand-edited files with spacing still load.
42. As a CLI user, I want exit code 2 for usage errors and exit code 0 for `--help`, so that scripts can tell misuse apart from help.
43. As a CLI user, I want exit code 1 with a "file:line: reason" message on stderr and nothing on stdout for any bad line, so that a broken session never produces partial or misleading output.
44. As a CLI user, I want a missing, unreadable or non-UTF-8 file to exit 1 with a message, so that input problems share one exit code.
45. As a CLI user, I want a session with no known code to print a header-only table (or `[]`) and exit 0, so that "nothing traded" is not reported as a failure.
46. As a CI maintainer, I want the whole suite to pass offline without `shioaji`, credentials or network access, so that it runs anywhere, including on forks and in CI.
47. As a CI maintainer, I want only the standard library at runtime and pytest for tests, with nothing pinned, so that installation never needs an API key or a private index.
48. As a CI maintainer, I want the source compatible with Python 3.8 and newer, so that it matches Shioaji's documented Python floor.
49. As a reviewer, I want the VWAP unit deviation from TASK.md's literal formula recorded with citations, so that I can judge the trade-off instead of discovering it.
50. As a reviewer, I want tests that exercise only the public library API and the CLI, so that the tests verify behaviour rather than internals.
51. As a security-minded maintainer, I want the package never to log in, place orders, import `shioaji` or read secrets, so that it cannot leak credentials or trade by accident.
52. As a strategy developer, I want the book documented as not thread-safe, so that I know to serialize access when Shioaji delivers callbacks on its own thread.

## Implementation Decisions

### Modules

- **The package is `sjshowdown`.** It uses a flat layout at the repository root, so that both `python -m sjshowdown` and `python -m pytest` work from the repo root without installing anything.
- **It has four modules plus a package initializer:**
  - **events:** the two event types, their loaders, the JSONL session reader and the single input error type.
  - **book:** the quote book, the summary type and the unknown-code error.
  - **cli:** `main(argv) -> int`, argument parsing, and table and JSON rendering.
  - **`__main__`:** delegates to `main` and exits with its return code.
- **Public names.** The package initializer re-exports exactly `TickSTKv1`, `BidAskSTKv1`, `BadEventError`, `read_jsonl`, `QuoteBook`, `QuoteSummary` and `UnknownCodeError`. The CLI's `main` is not re-exported.
- **Project metadata** is minimal: name, version 0.1.0, `requires-python >=3.8`, no runtime dependencies, and pytest settings (test directory, and the repo root on the import path). It has no build backend, no console script, no pins and no lock file.
- **Python 3.8 compatibility.** The source avoids syntax and APIs newer than 3.8: no pattern matching, no dataclass `slots`/`kw_only`, no `str.removeprefix`, and no runtime `X | Y` unions. Postponed annotations are used throughout.

### Event types and loading

- **Two frozen dataclasses carry exactly the TASK.md table fields:**
  - `TickSTKv1`: `code, exchange, date, time, datetime, close, volume, amount, simtrade, intraday_odd, tick_type, suspend`
  - `BidAskSTKv1`: `code, exchange, date, time, datetime, bid_price, bid_volume, ask_price, ask_volume, diff_bid_vol, diff_ask_vol, simtrade, intraday_odd, suspend`

  Each has a `from_dict(mapping)` constructor. Every other key, official or unknown, is accepted and ignored (TASK.md:85).
- **Conversion and validation** live in small per-kind helpers inside the events module. There is no schema framework.
  - **Decimal fields** (`close`, `amount`, each price level): accept `str`, `int` or `Decimal`, and convert an `int` exactly to `Decimal`. Reject `float`, `bool`, non-numeric strings and non-finite values.
  - **Integer fields** (`volume`, `tick_type`, each size and diff element): accept `int` but not `bool`.
  - **Flags:** must be real booleans.
  - **Book list fields** (prices, sizes, diffs): when present, must be JSON arrays; null, strings, objects and scalars are rejected.
  - **`date`, `time`, `datetime`:** sequences of integers, stored as tuples.
  - **`amount: null`:** becomes none.
- **Required fields.** A tick requires a non-empty `code`, `close` and `volume`; a book requires only `code`. Defaults are: none for `exchange`, the time fields and `amount`; false for the three flags; 0 for `tick_type`; empty lists for the book lists.
- **`BadEventError`** subclasses `ValueError` and is the only new error type for input problems.
- **Session reader.** `read_jsonl(path)` reads the whole file as UTF-8 and returns the events in file order.
  - It decodes JSON numbers that have a fraction or an exponent as Decimal (the standard decoder's float hook is replaced by Decimal), so no binary float is ever created. Integer JSON tokens stay `int`, which satisfies the integer-field rule and is accepted exactly by the Decimal-field rule.
  - It skips blank and whitespace-only lines.
  - Every malformed line raises `BadEventError` with the message "path:line: reason" (1-based line numbers that count blank lines). Malformed means invalid JSON, a non-object line, a bad envelope or a field error.
  - File-system errors and UTF-8 decoding errors propagate unchanged.
- **JSONL envelope** (decision-rich shape):

  ```
  {"type": "tick" | "bid_ask", "data": { ...official-shaped payload... }}
  ```

  The tag values are Shioaji's `QuoteType` string values (TASK.md:39-40). Extra envelope keys are ignored. A missing, non-string or unknown `type`, or a missing or non-object `data`, is bad input.

### Quote book interface

- **`bind(api)`** registers the book's own bound methods through `api.set_on_tick_stk_v1_callback` and `api.set_on_bidask_stk_v1_callback` and returns nothing.
  - The methods take `(exchange, tick)` and `(exchange, bidask)` positionally (TASK.md:116).
  - Payload attributes are read by duck typing, with the loader defaults for optional attributes. A live Shioaji object is therefore accepted as-is.
- **The callback's positional `exchange` is authoritative** for the last exchange. It is stored normalized to a string: the object's `.value` if it has one (a real Shioaji enum), otherwise `str()` of it. A missing (None) exchange stays None. No local exchange enum is defined.
- **`replay(events)`** iterates the events in order. Each tick goes to the tick callback and each book to the bid/ask callback, with the payload's own `exchange` as the positional argument. These are the same functions `bind` registers. Any other object raises `TypeError`.
- **`summary(code, *, intraday_odd=False)`** returns a fresh frozen snapshot. The default is the common-stock board; `intraday_odd=True` selects the odd-lot board. The summary type shape (decision-rich):

  ```
  QuoteSummary(frozen):
    code: str
    trade_count: int
    volume: int                      # native board unit: lots (common) / shares (odd-lot)
    notional: Decimal                # NTD
    vwap: Optional[Decimal]          # NTD per share; None while volume == 0
    last_price: Optional[Decimal]
    last_exchange: Optional[str]
    last_datetime: Optional[tuple]   # the tick's datetime exactly as given
    last_tick_type: Optional[int]
    best_bid: Optional[Decimal]
    best_ask: Optional[Decimal]
    best_bid_volume: Optional[int]
    best_ask_volume: Optional[int]
    mid: Optional[Decimal]
    suspended: bool
  ```

  `to_dict()` returns a plain dictionary that keeps the Decimal and tuple values.
- **`codes()`** returns the codes known on the common board, sorted.
- **`UnknownCodeError`** subclasses `LookupError` (not `KeyError`, which would quote the message). It is raised when the requested board has never accepted an event for the code. The messages are "unknown code: '9999'" and, for the odd-lot board, "unknown code: '2890' (intraday_odd=True)".
- **Concurrency.** The book takes no locks. Its docstring states that it is not thread-safe.

### Boards and aggregation

- **Two boards per code (interpretation of TASK.md:81).**
  - TASK.md:81 says odd-lot events are "Track[ed] separately from common-stock totals (do not mix volumes)". TASK.md:96, :139 and :157 forbid mixing them into common-stock totals, and TASK.md:124 defines the summary "for common stock only".
  - The literal reading of all of these together is two independent boards per code, keyed by the code and the odd-lot flag, using one board type and the same rules for both.
  - The default summary is the common board. The odd-lot board is reachable only through the summary's odd-lot selector, not through the CLI or `codes()`.
  - This is an interpretation of TASK.md:81, not an added feature.
- **Accepted events.** An event is accepted on its board when `simtrade` is false. Simtrade events change nothing at all: no totals, no quotes, no suspended flag, no tick type, and not whether a code is known (TASK.md:80, :95).
- **Known codes.** A board becomes known on its first accepted event: a tick of any volume or a book of any shape.
- **Ticks.**
  - Every accepted tick updates the last tick type and the suspended flag, including ticks with `volume <= 0` (TASK.md:83 "still record the event").
  - Only accepted ticks with `volume > 0` update the trade count, volume, notional, last price, last exchange and last datetime (TASK.md:126-132).
- **Books.** Every accepted book updates the suspended flag, even when its price lists are empty (TASK.md:137).
- **Ordering.** "Last" always means last in arrival order. Events are never sorted or rejected by timestamp.
- **`last_datetime`** is the counted tick's `datetime` exactly as given, or none. It is never synthesized from `date`/`time`, and `date`/`time` are never checked for conflict with it (TASK.md:76, :132).
- **Notional and VWAP: deliberate, cited deviation from TASK.md:129-130.**
  - **The conflict.** TASK.md:78 states that common-stock volume is in lots and TASK.md:79 that the tick amount is in NTD. The official fixture confirms this: amount 29900 equals close 29.9 × volume 1 × 1000. Read literally, TASK.md:129-130 gives VWAP in NTD per lot when the amount is present and in price units when it falls back to close × volume. The two branches differ by a factor of 1000 and can mix on one board. TASK.md:155 ("VWAP is not equal to the last price") only makes sense if VWAP and last price share a unit.
  - **The resolution** keeps as much of the text as possible:
    - Each board has a lot size: 1000 shares for the common board, 1 for the odd-lot board.
    - Notional is kept in NTD and starts at Decimal zero.
    - Each counted tick adds its `amount` whenever the amount is not none. An explicit zero counts as present; this is TASK.md:129's first branch, unchanged.
    - Otherwise the tick adds close × volume × lot size.
    - Volume stays in the board's native unit (TASK.md:128 unchanged).
    - VWAP is computed at summary time as notional ÷ (volume × lot size), in the default decimal context with no rounding or quantization. It is none while the volume is zero.
  - The summary docstring states the invariant `vwap == notional / (volume * lot_size)`. For the official tick, notional is 29900 and VWAP is 29.9.
- **Book sides** update independently.
  - A non-empty bid price list sets the best bid from level 0, and the best bid size from level 0 of the bid volume list, or none if that list is empty. The ask side works the same way.
  - An empty price list leaves that side's previous best price and size unchanged (TASK.md:133, literal reading).
  - The mid is (best bid + best ask) ÷ 2, exact, whenever both are known.
  - A price level of 0 is taken at face value.

### CLI

- **Usage:** `python -m sjshowdown PATH [--json]`, with exactly one positional path. There is no stdin input and no support for multiple files.
- **Exit codes:**
  - **2:** argparse usage errors. `main` returns 2 rather than exiting.
  - **0:** `--help`.
  - **1:** input errors (input-error type, file-system errors, UTF-8 decoding errors, and extreme Decimal values that overflow while aggregating). The CLI prints "sjshowdown: <message>" to stderr and nothing to stdout.
  - **0:** every other run.
- **Whole-file read.** The whole file is read before anything is replayed or printed, so a bad line can never leave partial output.
- **Common stock only.** Output covers the common-stock board only, one entry per known code, in sorted order.
- **Default table.**
  - **Columns:** code, exchange, trades, volume, notional, vwap, last, bid, bid_vol, ask, ask_vol, mid, suspended. These are every summary field except the last datetime and the last tick type, which only JSON carries.
  - **Layout:** columns are space-padded to the widest cell and separated by two spaces. Text columns are left-aligned and numeric columns right-aligned, and header cells are aligned like their columns. A header row is followed by a dashes-only separator row and then the data rows. Trailing spaces are stripped, and the output ends with one newline.
  - **Values:** Decimals print with their exact `str()` form, with no rounding or normalization. None prints as "-" and booleans print as "yes"/"no".
  - **Rendering for the shared session fixture** (decision-rich; produced by a scratch prototype of these rules during grilling):

    ```
    code  exchange  trades  volume  notional   vwap  last    bid  bid_vol   ask  ask_vol     mid  suspended
    ----  --------  ------  ------  --------  -----  ----  -----  -------  ----  -------  ------  ---------
    2330  TSE            2       4   4040000   1010  1015      -        -     -        -       -  no
    2890  TSE            3       5  149700.0  29.94  29.8  29.75      337  29.8       37  29.775  no
    ```

- **`--json`** prints one JSON array of the summaries' dictionary forms, with fields in summary order.
  - Decimals become JSON strings of their exact `str()` form, tuples become arrays, none becomes null, and booleans become JSON booleans.
  - The array is indented by two spaces and followed by one newline.
- **No known code.** An input with no known code (empty, only blank lines, or only simtrade events) prints a header-only table, or `[]` with `--json`, and exits 0.

## Testing Decisions

- **What makes a good test here.** It drives the code only through a public seam and asserts only externally observable results: summary values, raised error types and messages, exit codes, stdout and stderr. No internal helper is unit-tested directly, and nothing internal is mocked.
- **Seams (confirmed by the lead before writing this spec).** There are exactly two, each at the highest point that can observe its behaviour.
  - **S1, the public library API (primary).** Events are built with the public loaders or the session reader. They are fed through the callbacks that `bind` registers on a test-local recording fake API (invoked positionally as exchange plus payload), or through `replay`. Results are observed through `summary`, `codes` and the raised errors.
    - Catches every aggregation, board, simtrade, suspended, ordering, unit, book-side, conversion and unknown-code rule.
    - Misses argument parsing, exit codes and rendering.
  - **S2, the CLI** at `main(argv)` with captured stdout and stderr, plus exactly one subprocess run of `python -m sjshowdown` on the shared session fixture from the repo root.
    - Catches exit codes, `--help`, fail-fast with no partial stdout, the error message format, envelope rules, common-board-only output, the exact table, JSON encoding and empty-input output.
    - Misses the callback path and the odd-lot board.
  - **Test doubles.** The recording fake API is the only one. Plain stand-in data objects (an enum-like exchange, attribute-only payloads) are test data for duck typing, not test doubles.
- **Modules tested:** events and book through S1; cli through S2. The test suite is organized as one test file per module (events, book, cli).
- **Required TASK.md tests (TASK.md:151-158), all at S1:**
  1. Replaying the official 2890 tick fixture exposes last price `Decimal("29.9")` and volume 1. With this spec's units it also yields notional `Decimal("29900")` and VWAP `Decimal("29.9")`.
  2. Replaying the official 2890 bid/ask fixture exposes best bid `Decimal("29.75")`, best ask `Decimal("29.8")` and mid `Decimal("29.775")`.
  3. In the shared session fixture, the 2890 VWAP (29.94) differs from its last price (29.8).
  4. Simtrade ticks and books in the shared session fixture change nothing. They are placed after the real events they would otherwise overwrite.
  5. Odd-lot ticks and books in the shared session fixture do not change the common-stock volume, VWAP or best quotes.
  6. A recording fake API captures the two callbacks registered by `bind`. Invoking them positionally with an exchange and a payload updates the book.
- **Odd-lot test scope** stays minimal: required test 5, plus one test that the odd-lot board keeps its own totals.
- **Edge cases** are built inline or as temporary files, never as new fixture files. At S1 these are: volume ≤ 0, the suspend flag, an empty book side, an explicit zero amount, the amount fallback, the exchange normalization and the loader rejections. At S2 they are bad input and bad usage.
- **Fixtures.**
  - The two official fixtures stay untouched.
  - Exactly one new fixture is added: the shared JSONL session named in TASK.md's CLI example (TASK.md:144). It holds 12 lines in arrival order, and its exact bytes were verified by the lead (SHA-256 `6f34041c3cd36b98b2473d47ffab81157854f408c9d39e3642c1ecc7d0b0c86c`).
  - Lines 1 and 5 are the official payloads, unchanged. The other lines write out the TASK.md table fields explicitly, with string decimals, explicit null amounts and five-level books.

  | # | Event | Code | Board | Key values |
  | --- | --- | --- | --- | --- |
  | 1 | tick | 2890 | common | official payload (close 29.9, vol 1, amount 29900) |
  | 2 | tick | 2330 | common | close 1005, vol 2, amount 2010000 |
  | 3 | tick | 2890 | common | close 30, vol 3, amount 90000 |
  | 4 | tick | 2890 | odd-lot | close 29.95, vol 200, amount 5990 |
  | 5 | bid/ask | 2890 | common | official payload (bid 29.75 × 337, ask 29.8 × 37) |
  | 6 | bid/ask | 2890 | odd-lot | bid 29.9 × 1200, ask 29.95 × 900 |
  | 7 | tick | 2330 | common | close 1015, vol 2, amount 2030000 |
  | 8 | tick | 2890 | common | close 29.8, vol 1, amount null |
  | 9 | tick | 2890 | odd-lot | close 29.9, vol 300, amount null |
  | 10 | tick | 2890 | common | simtrade: close 31, vol 10, amount 310000 |
  | 11 | bid/ask | 2890 | common | simtrade: bid 31, ask 31.05 |
  | 12 | tick | 2884 | common | simtrade only: close 33.5, vol 5 |

- **Oracle** after replaying the shared session (independently re-derived by the lead):

  | Board | Trades / volume | Notional | VWAP | Last | Best bid × size | Best ask × size | Mid | Last datetime | Last tick type | Suspended |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | 2890 common | 3 / 5 lots | 149700 (renders `149700.0`) | 29.94 | 29.8 | 29.75 × 337 | 29.8 × 37 | 29.775 | (2026, 5, 21, 10, 0, 0, 0) | 2 | no |
  | 2890 odd-lot | 2 / 500 shares | 14960 (renders `14960.0`) | 29.92 | 29.9 | 29.9 × 1200 | 29.95 × 900 | 29.925 | (2026, 5, 21, 10, 1, 0, 0) | 1 | no |
  | 2330 common | 2 / 4 lots | 4040000 | 1010 | 1015 | none | none | none | (2026, 5, 21, 9, 59, 0, 0) | 2 | no |

  - The last exchange on the 2890 common board is "TSE".
  - The known common codes are 2330 and 2890.
  - Asking for 2884, or for 2330 on the odd-lot board, raises the unknown-code error.
  - The default CLI table is exactly the rendering shown under the CLI decisions. The JSON output carries the same values, with Decimals as strings.
- **Test command:** `uv run --offline --no-project --with pytest python -m pytest -q`, run from the repo root. This is the required run (CPython 3.11.16, pytest 9.2.0). A run on CPython 3.13 is best effort. Python 3.8 cannot be executed offline on this machine and is recorded as not run.
- **Prior art:** none. The repository had no code or tests before this work, so the two official fixtures are the only existing test material.

## Out of Scope

- **Excluded by TASK.md (TASK.md:162-168):**
  - live login, CA activation and order placement
  - US stock, futures and options payloads
  - installing or depending on the real `shioaji` package
- **Excluded by grilling:**
  - the optional live adapter (TASK.md:168)
  - `subscribe` and quote-type handling (TASK.md:120)
  - decorator-style callback registration (TASK.md:55, :66)
  - any import of `shioaji`, anywhere
- **Also not included:**
  - thread safety
  - odd-lot rows in the CLI, and listing codes on the odd-lot board
  - stdin input and multiple input files
  - reordering by timestamp, and synthesizing or validating times from `date`/`time`
  - rounding or quantizing VWAP or mid
  - special meaning for zero price levels
  - any runtime dependency, console script, build backend, pin or lock file
- **Secrets:** API keys, certificates and environment-file values are never read, written or stored.
- **Later deliverables:** the branch's NOTES.md and the commit are separate later deliverables, not part of this spec. They remain bound by TASK.md's delivery constraints: "English for code, tests, and commit messages" (TASK.md:174), and "a short `NOTES.md` on the branch lists which skills were used and how" (TASK.md:175).

## Further Notes

- **VWAP deviation (repeated here on purpose).** This spec deliberately departs from the literal TASK.md:129-130 formula.
  - Why: TASK.md:78-79 define common-stock volume in lots and amount in NTD, and TASK.md:155 presupposes that VWAP and last price share a unit.
  - What changes: the board's lot size enters both the amount fallback and the VWAP divisor.
  - What stays unchanged: amount-first notional (TASK.md:129) and native-unit volume (TASK.md:128).
  - The invariant `vwap == notional / (volume * lot_size)` is stated in the summary docstring, and the official tick test pins notional 29900 and VWAP 29.9.
- **Odd-lot board.** It exists as the interpretation of TASK.md:81 ("Track separately from common-stock totals"), not as an added feature. Its test footprint is limited to required test 5 plus one own-totals test.
- **Exact Decimal forms.** Decimals keep their arithmetic exponent: for example, 29.8 × 1 × 1000 renders as 149700.0 when summed into the 2890 notional. Tests compare Decimals by value, while the CLI's string forms reflect the exact `str()` output.
- **Time fields.** A reviewer raised an ambiguity about normalizing them, and the lead settled it: the tick's `datetime` is used as given.
- **Python 3.8** compatibility is maintained in source, but it is not executed in this environment.
- **Traceability.** Every decision above traces to the grilling rounds (Q1–Q39), confirmed by the lead as a shared understanding before this spec was written.
