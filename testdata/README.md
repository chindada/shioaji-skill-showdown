# Fixtures

`official_tick.json` and `official_bidask.json` are the official callback field sets copied from Shioaji's stock streaming docs (2890, 2026-05-21 examples):

https://sinotrade.github.io/tutor/market_data/streaming/stocks/

Numeric prices/amounts are JSON strings so implementers can load them as `Decimal`. Tuples are JSON arrays.

Add extra fixtures on the skill-pack branches as needed for VWAP / simtrade / odd-lot cases. Do not add API keys.
