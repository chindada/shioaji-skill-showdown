# Shared task: Shioaji-shaped stock quote book

Implement a small **offline** Python package that consumes stock ticks and five-level bid/ask events using the **same field names, types, and callback shapes** as Shioaji's Python streaming API. Tests must pass without logging in and without the `shioaji` package being installed.

This is a skill-pack showdown. Agents should follow the skill pack on their branch (Superpowers or mattpocock/skills). Do not skip brainstorming/planning/TDD/review. Do not call live trading APIs in the default test path.

## Background (for implementers)

Sources checked 2026-11-30 (Asia/Taipei):

- Docs: https://sinotrade.github.io/
- Login: https://sinotrade.github.io/tutor/login/
- Simulation: https://sinotrade.github.io/tutor/simulation/
- Stock streaming (fields + callbacks): https://sinotrade.github.io/tutor/market_data/streaming/stocks/
- Python env: https://sinotrade.github.io/env_setup/python/
- Package: https://pypi.org/project/shioaji/ (v1.8.0, released 2026-11-26)
- Releases: https://sinotrade.github.io/release/

### Product facts the solution should respect

- **Simulation** still requires a real API key pair:

  ```python
  import shioaji as sj
  api = sj.Shioaji(simulation=True)
  accounts = api.login(api_key="YOUR_API_KEY", secret_key="YOUR_SECRET_KEY")
  ```

  HTTP/CLI equivalent: `SJ_API_KEY`, `SJ_SEC_KEY`, `SJ_PRODUCTION=false`, then `shioaji server start`.

- **Production** login uses `sj.Shioaji(simulation=False)` or `SJ_PRODUCTION=true`. Placing live orders also needs `api.activate_ca(...)`. This task must **not** place orders.

- **Python version:** official env setup says **Python 3.8+** on 64-bit Windows, macOS, or Linux. PyPI's classifier/requires for 1.8.0 lists `Python: >=3.7`. Target **3.8+**; this box has 3.13. Target tests with the standard library plus `pytest` only.

- **Subscribe** (stocks):

  ```python
  contract = api.contracts.get("2890")  # docs also show api.Contracts.Stocks["2330"]
  api.subscribe(contract, quote_type=sj.QuoteType.Tick)      # or quote_type="tick"
  api.subscribe(contract, quote_type=sj.QuoteType.BidAsk)    # or "bid_ask"
  # optional: quote_type="quote"; optional intraday_odd=True
  ```

  Signature from docs: `api.subscribe(contract, quote_type=..., intraday_odd=False)`.

- **Tick callback** (Python only), traditional style:

  ```python
  from shioaji import TickSTKv1, Exchange
  def quote_callback(exchange: Exchange, tick: TickSTKv1):
      ...
  api.set_on_tick_stk_v1_callback(quote_callback)
  ```

  Decorator style: `@api.on_tick_stk_v1()`.

- **Bid/ask callback:**

  ```python
  from shioaji import BidAskSTKv1, Exchange
  def quote_callback(exchange: Exchange, bidask: BidAskSTKv1):
      ...
  api.set_on_bidask_stk_v1_callback(quote_callback)
  ```

  Decorator style: `@api.on_bidask_stk_v1()`.

  Intraday odd-lot events share these same callbacks; distinguish them with `intraday_odd`.

- Official **TickSTKv1** fields used in this task (common stock). Types from the docs attribute table; example values from the callback output on the same page (2890, 2026-05-21):

  | Field | Type (docs) | Role here |
  | --- | --- | --- |
  | `code` | str | Aggregate key |
  | `exchange` | Exchange | Echo in summaries (e.g. `TSE`) |
  | `date`, `time`, `datetime` | tuple | Last event time |
  | `close` | Decimal | Last trade price |
  | `volume` | int | This tick's volume (lots for common stock) |
  | `amount` | Decimal | This tick's amount (NTD). If present, prefer it for notional; otherwise `close * volume` |
  | `simtrade` | bool | **Ignore** ticks with `simtrade=True` for VWAP / last / counts |
  | `intraday_odd` | bool | Track separately from common-stock totals (do not mix volumes) |
  | `tick_type` | int | `{1: ask, 2: bid, 0: unknown}` — store last value only |
  | `suspend` | bool | If `True`, still record the event but mark the book suspended |

  Other official fields (`open`, `avg_price`, `high`, `low`, `total_amount`, `total_volume`, `chg_type`, …) may be accepted and ignored.

- Official **BidAskSTKv1** five-level book:

  | Field | Type (docs) | Role here |
  | --- | --- | --- |
  | `code` | str | Aggregate key |
  | `bid_price`, `ask_price` | list[Decimal] | Best bid/ask are index `0` |
  | `bid_volume`, `ask_volume` | list[int] | Best sizes at index `0` |
  | `diff_bid_vol`, `diff_ask_vol` | list[int] | Accepted, not required for the summary |
  | `simtrade` | bool | **Ignore** books with `simtrade=True` |
  | `intraday_odd` | bool | Do not mix with common-stock book |
  | `suspend` | bool | Mark suspended |

- Default printed Tick/BidAsk summaries in the docs omit many fields. The **callback** payload is the source of truth (e.g. `date=(2026, 5, 21)`, `time=(9, 20, 39, 959231)`, `bid_price=[Decimal('29.75'), ...]`).

## What to build

A package (suggested name `sjshowdown`, module path up to you) plus a CLI.

### 1. Faithful event objects

Provide constructors or loaders that accept the official field names above (JSON fixtures may use strings/numbers; convert `close` / prices / amounts to `Decimal`). You do **not** need to import `shioaji`. Duck typing is enough: attributes used below must exist.

### 2. `QuoteBook.bind(api)` (or equivalent)

Register the traditional callbacks on a duck-typed API:

- `api.set_on_tick_stk_v1_callback(callback)`
- `api.set_on_bidask_stk_v1_callback(callback)`

The callbacks **must** use the official positional signature `(exchange, tick)` and `(exchange, bidask)`.

Also provide a way to replay fixtures without a real client (call the same callbacks or a `replay(events)` method that does).

If you implement subscribe, accept `quote_type` values `tick` / `bid_ask` and the enum-like attributes `Tick` / `BidAsk` with `.value` or string equality, matching the docs.

### 3. Aggregation rules

Per `code`, for **common stock only** (`intraday_odd` is false/missing):

- From ticks with `simtrade` false and `volume > 0`:
  - `trade_count` += 1
  - `volume` += tick.volume
  - `notional` += `amount` if amount is not None, else `close * volume`
  - `vwap` = `notional / volume` (Decimal, no binary float)
  - `last_price` = `close`
  - `last_exchange`, `last_datetime` from that tick
- From bid/ask with `simtrade` false and non-empty `bid_price` / `ask_price`:
  - `best_bid` = `bid_price[0]`, `best_ask` = `ask_price[0]`
  - `best_bid_volume` / `best_ask_volume` from index 0 when present
  - `mid` = `(best_bid + best_ask) / 2` when both exist
- A `summary(code)` structure (dict or dataclass) including the fields above, plus `suspended` (true if the last accepted tick or book for that code had `suspend=True`).
- Unknown `code` → a clear error (no silent empty dict).
- Odd-lot events (`intraday_odd=True`) must **not** change common-stock VWAP/volume.

### 4. CLI

```
python -m sjshowdown testdata/session.jsonl
```

(or a console script). JSONL items are tagged events, see testdata/. Print a readable table by default; `--json` prints JSON. Exit 2 for usage errors, 1 for bad input, 0 on success.

### 5. Tests (TDD)

Use pytest. Required cases:

1. Replay the official-shaped 2890 tick in `testdata/official_tick.json` (from the docs callback example) and expose `last_price == Decimal("29.9")`, `volume == 1`.
2. Replay the official-shaped 2890 bid/ask in `testdata/official_bidask.json` and expose `best_bid == Decimal("29.75")`, `best_ask == Decimal("29.80")` (or `Decimal("29.8")`), and a mid of `Decimal("29.775")` or an equivalent exact Decimal.
3. A multi-tick fixture where VWAP is not equal to the last price (you may add files under `testdata/`).
4. `simtrade=True` ticks/books are ignored.
5. `intraday_odd=True` ticks do not mix into common-stock volume/VWAP.
6. Callback signatures are actually `(exchange, payload)`: a tiny fake API that records the registered functions and invokes them must update the book.

No network. No `shioaji` install required for tests. No credentials.

### 6. Out of scope

- Live `api.login`, CA activation, order placement.
- US stock / futures / options payloads (different types).
- Installing or depending on the real `shioaji` wheel in the default extra.

A clearly isolated, optional live adapter is allowed only if it is off by default and never reads secrets from the repo.

## Constraints

- Standard library + pytest.
- Pin nothing that needs an API key.
- English for code, tests, and commit messages. Traditional Chinese is OK in human-facing docs.
- When the work is done: tests pass, a short `NOTES.md` on the branch lists which skills were used and how (filled by the agents).
