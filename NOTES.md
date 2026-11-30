# NOTES — superpowers branch

## Result

`sjshowdown` is an offline, standard-library Python package with a CLI. It consumes stock ticks and
five-level bid/ask books using Shioaji's official `TickSTKv1` / `BidAskSTKv1` field names, types
and positional callbacks:

- `set_on_tick_stk_v1_callback(fn(exchange, tick))`
- `set_on_bidask_stk_v1_callback(fn(exchange, bidask))`

It keeps per-code common-stock and intraday odd-lot books (trade count, volume, NTD notional,
per-share VWAP, last trade, best bid/ask, mid, suspension), replays tagged JSONL fixtures, and
prints a table or JSON.

- Branch `superpowers`, base `3181e0a`.
- Reviewed candidate `cand-r1.tar`, SHA-256
  `bbeb3010b4f813eb5eec5fef121a5d322fb97304c456eee01cfedd3df3dfa8a9`.
- Reviewed git tree `b6d1ac55aed6da310d630e7be59f224de236ebb3`, with 17 paths: `sjshowdown/` (6),
  `tests/` (6), four new `testdata/*.jsonl`, and the spec.

## Test command and result

```
uv run --no-project --python /usr/bin/python3 --with pytest python -m pytest -q
```

- **71 passed** on CPython 3.13.5 with pytest 9.2.0, in fresh runs by the author (t6) and the
  lead (t1).
- The independent reviewer (t8) also got 71 passed offline, on CPython 3.13.5 and on CPython
  3.8.20 with pytest 8.3.5.
- CLI, run from the checkout root: `python -m sjshowdown testdata/session.jsonl` and its `--json`
  form exit 0. A usage error exits 2. Bad input exits 1 with one
  `sjshowdown: error: <path>:<line>: …` line (pathological inputs, see M2, still exit non-zero but
  print a traceback).
- Everything runs offline: no `shioaji`, no network, no credentials.

## Team and method

A Herdr team following [HERDR.md](https://github.com/chindada/herdr/blob/main/HERDR.md) and
[Herdr 多 Agent 開發](https://tocandraw.com/ai/2524/): lead t1 (Claude Code), coder t6 (Claude
Code, sole checkout editor), reviewer t8 (Codex, read-only). Only the lead commits. Each artifact
was frozen as a SHA-256-identified archive before review, and each verdict cites that digest.

## Superpowers skills invoked (in order)

The pack is obra/superpowers at `22f0b463e7a5e579904dd6211a520321035526f7` (v7.0.2), read from
`skills/<name>/SKILL.md`. The installed Claude plugin is 7.0.0. Where the texts differ (for
example brainstorming's Approaches section), the pack copy was followed. The coder announced each
skill as `Using superpowers:<name> (pack 22f0b463, <SKILL.md path>) to …` and logged it in
`reports/t6-skill-log.md`.

1. **using-superpowers** (lead and coder): a skill check before acting. Coder log entry
   `2026-11-30T01:14:01Z`.
2. **brainstorming** (coder):
   - recon, then three approaches; A was taken (frozen dataclasses plus incremental books);
   - a builder-check subagent run with `builder-check-prompt.md`;
   - the spec `docs/superpowers/specs/0001-quote-book.md`, final sha256 `69b1cf62…4bfd`.
3. **receiving-code-review** (coder): applied to the accepted spec finding (A3) and to the final
   code review (A9).
4. **writing-plans** (coder): the plan `docs/superpowers/plans/2026-11-30-quote-book.md` (7 tasks,
   Global Constraints, Review Focus). It is local and untracked per the Herdr guide. Frozen as
   `plan-r2.tar`, SHA-256 `1e5748786e19d95407bb1a3edf2b7490d4b048a18907d0cb7fdac67d44f6ddb6`.
5. **executing-plans + test-driven-development** (coder):
   - `task-start` / `task-done` were used for every task. The ledger is
     `.superpowers/sdd/2026-11-30-quote-book/progress.md`, with a copy in the run directory.
   - Each RED run was named failures with 0 errors, using interface stubs where modules did not
     exist yet. RED → GREEN per task: T1 grammar 1 failed, then 20 failed → 21 passed; T2 17 → 17;
     T3 10 → 10; T4 6 → 16; T5 4 → 4; T6 12 → 12. The suite grew 21/38/48/54/58/70.
6. **requesting-code-review** (coder, T7): one fresh `opus` subagent used the pack
   `code-reviewer.md` on a read-only review package (`f576dab6…758d`). Verdict "With fixes".
   I1, where the Decimal math followed the caller's decimal context, was fixed RED
   (`decimal.Inexact`) → GREEN, giving 71 passed.
7. **verification-before-completion**: the coder ran it fresh in T7 (suite, CLI 0/2/1, base
   files, HEAD and index unchanged). The lead ran it before freezing the candidate and before
   handing over the commit command (71 passed, CLI OK, base files unchanged).
8. **systematic-debugging**: not invoked. No step output mismatch needed root-cause debugging: the
   one Expected mismatch (the wording of a T4 RED reason) was a plan-text imprecision, recorded as
   a ledger `Ruling:`. The one code defect, I1, came from the final review; it was confirmed with a
   failing test and fixed RED → GREEN under receiving-code-review.

## Review gates (independent reviewer t8, Codex)

- **Spec r1:** `f3072b532b34f87d8097ba5cfa4e9766f639a7ecbf9b93431cb85bf3910cac89`, CLEAN. The
  author's own finding (a docstring-text test checks the source, not behavior) was accepted.
  **r2:** `dd1a57a8e2640c89973311d72d268a9fbea9e4ff7c3596efaa679a3995e92ebf`, CLEAN.
- **Plan r1:** `e2c9428de2b5aad13ded2c99978f704795772d65a49c74d03459c27bcaa08763`, CHANGES
  REQUIRED:
  - F1: a `git add` into a temporary index;
  - F2: the helper's `.gitignore` path was not in the allowed paths;
  - F3: a collection error was counted as RED.

  **r2:** `1e5748786e19d95407bb1a3edf2b7490d4b048a18907d0cb7fdac67d44f6ddb6`, CLEAN.
- **Candidate:** `bbeb3010b4f813eb5eec5fef121a5d322fb97304c456eee01cfedd3df3dfa8a9`, CLEAN
  (0 Critical, 0 Important). The author confirmed that the same digest byte-matches the working
  tree.

## Lead rulings (binding, spec §8)

- **R1 Units:** notional is in NTD and VWAP is per share (`SHARES_PER_LOT = 1000`; odd lot 1).
  The official tick gives notional `29900` and vwap `29.9`.
- **R2 Odd lot:** a separate per-code book, `summary(code, intraday_odd=True)`. It never touches
  common stock.
- **R3 Accepted events:** simtrade is ignored completely. Every other event sets `suspended` (the
  last one wins). Trades need `volume > 0`; book sides need non-empty price lists.
- **R4 Unknown code:** raises `UnknownCodeError` (a `KeyError` subclass) naming the code. A code
  seen only in simtrade events is unknown.
- **R5 Envelope:** `{"type": "tick"|"bid_ask", "data": {...}}`. The official fixtures are
  unchanged.
- **R6 Exchange:** the positional `exchange` argument wins over the payload's. Values are
  normalized via `.value`, then `.name`, then `str` (for example `"TSE"`).

## Known minors (deferred by the lead)

- **M1:** the invalid-UTF-8 error reports a chunk-relative byte offset.
- **M2:** pathological input (huge integers, deep nesting, `1e999999`, a lone surrogate) gives a
  traceback instead of the one-line error. It still exits non-zero.
- **M3:** an early-closing pipe (`| head`) on large output prints `BrokenPipeError` noise.
- **M4:** `from_dict` turns a non-string `exchange` into a string, per the plan's R6 fallback. The
  reviewer found nothing actionable.
- **M5:** the CLI tests assert the session rows only partly. The full field set of the common-stock
  2890 row is pinned in `test_book.py`, and the other rows are covered field by field only in the
  reviewer's independent check.
- **M6:** the bid/ask callback allocates a state object that is then discarded (`setdefault`).
- **M7:** an explicit `"tick_type": null` is stored as 0 instead of being rejected.

## Deviations

- The roster had one reviewer, so the second independent review was the coder's
  requesting-code-review subagent.
- No member commits, so the executing-plans commit ranges are empty (`3181e0a..3181e0a`).
  Per-task evidence is the test result plus the file sha256s.
- `--skip-git-repo-check` is a `codex exec`-only flag, so the reviewer was relaunched without it.
- An API interruption at Task 6 Step 2 was resumed from the ledger without rework.
- The Herdr checkpoint hooks were not configured; notes were recorded manually with
  `herdr-context record`.
- Commit path: `codegpt` (the guide's commit tool) is not installed, and the user's Claude settings
  deny `git commit` / `git push` for agents. By the user's choice, the user (not an agent) creates
  this single commit with `git commit` and the lead's prepared message. Before handing over that
  command, the lead verified that the staged tree equals the reviewed tree.

## Evidence location

The local run directory `/workspace/skill-test/superpowers-run/` holds the assignments, the
reports (including `t6-skill-log.md`) and the frozen archives. It is not in the repo.
