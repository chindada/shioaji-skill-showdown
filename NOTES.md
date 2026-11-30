# NOTES — mattpocock/skills arm

Skill pack: [mattpocock/skills](https://github.com/mattpocock/skills), read in place from a local checkout at
`255351f0a1d3a3a1b6fcf87200c1110f5e8c5777`. It was not installed as a plugin and is not vendored in this branch.
The evidence below comes from the run records in `/workspace/skill-test/mattpocock-run/` (local, not committed).

## Skills used and how

### grill-me → grilling
- `grill-me` delegates to `grilling`. The coder (t3) grilled the lead (t2), who played the user and answered from
  TASK.md. Facts such as interpreter versions and import layout came from a read-only sub-agent, as the skill
  prescribes.
- 3 rounds, 39 decisions: 38 numbered questions with recommended answers (24 + 8 + 6), plus Q33, settled by the
  lead:
  - round 1: Q1–Q24
  - round 2: Q25–Q32; the lead then settled Q33 from reviewer t5's round-1 check
  - round 3: Q34–Q39
  The lead accepted every recommendation (adding constraints on Q6/Q14/Q20) and declared the frontier empty before
  `grill/summary.md` was written.
- Key decision, Q26 (VWAP units): the official tick has `amount 29900 == close 29.9 × volume 1 × 1000`, so the
  literal TASK.md:129-130 formula mixes NTD per lot with price units. The resolution uses a per-board lot size
  (1000 common, 1 odd-lot) and `vwap == notional / (volume * lot_size)`, recorded as a cited deviation in SPEC.md.
- Other key decisions:
  - the odd-lot board as the interpretation of TASK.md:81 "Track separately" (Q14/Q28)
  - the JSONL envelope `{"type": "tick" | "bid_ask", "data": {...}}` (Q19)
  - a 12-line `testdata/session.jsonl` (SHA-256 `6f34041c…0c86c`) with a worked oracle, e.g. 2890 VWAP 29.94 vs
    last price 29.8 (Q34–Q37)

### to-spec
- Per the user's override, `SPEC.md` at the repo root replaces an issue, with no triage label.
- Seams were confirmed by the lead before writing: S1, the library's public API; S2, the CLI `main(argv)` plus
  exactly one `python -m` subprocess smoke test.
- The spec uses the 7 template sections, with 52 user stories.
- Spec gate (t5): round 1 CHANGES-NEEDED on `30ffd091…7933` (JSON integer vs Decimal decoding; TASK.md:174-175
  delivery constraints), then round 2 CLEAN on `fe03624a…295a`.
- Repairs later added allowed one-clause clarifications. The final SPEC.md SHA-256 is `9819480b…d65c`.

### tdd
- 55 vertical red→green slices, testing only at S1/S2. Each slice's test was written first and logged with its RED
  command, then either the observed failure reason or "NOT OBSERVED" for a guard, then the GREEN suite line:

  | Phase | Slices | RED observed | First-run guards |
  | --- | --- | --- | --- |
  | Initial implementation | 45 | 42 | 3 |
  | Repair c1 | 7 | 3 | 4 |
  | Repair c2 | 3 | 1 | 2 |
  | **Total** | **55** | **46** | **9** |

  The guard tests are recorded honestly as "RED: NOT OBSERVED".
- Example RED from slice 10: `vwap 18.0706… / last 29.9 instead of 29.94 / 29.8`, because odd-lot ticks were mixed
  into the common board.
- Expected values come from TASK.md, the official fixtures and the worked oracle. The only test double is a
  recording fake API.
- Refactoring stayed out of the loop, as the skill requires. It was done as the review stage (R1–R6 after c1),
  with the suite green after each step.
- Final suite: 54 test functions, 123 collected items.

### code-review
- The lead ran `code-review` with two fresh-context, read-only, parallel sub-agents (Standards and Spec) on c1, on
  c2 and on the c3 delta.
- The Codex reviewer (t5) applied the same two axes, plus runtime checks, to each frozen candidate.
- c1 `ec4d87d4…0101` was CHANGES-NEEDED:
  - list fields were not validated; `"bid_price": "31"` printed bid/ask/mid `3` with exit 0
  - a non-string `type` crashed with `TypeError`
  - a Decimal overflow produced a traceback
  - one rule was untested, and there were 7 smells

  These were repaired as F1–F6 plus refactors R1–R6. The regression tests were written first. Failing runs were
  observed for F1 (S1), F2 and F3; F1-CLI, F4, F5 and F6 were first-run guards.
- c2 `5f24c10d…1565`: t5 CLEAN. The lead's Spec axis found that valid-but-pathological JSON (a huge exponent, a
  4301-digit integer, deep nesting) escaped `read_jsonl` as a traceback. This was repaired as G1–G6. A failing run
  was observed for G1; G2 and G3 were first-run guards.
- c3 `3593b6838f1621aeb30c9432873cf51ca155a996dbe3d98789566b33a2ef7514`: t5 CLEAN (123 passed). The lead's delta
  review found only non-blocking nits, which were recorded and not repaired. The author (t3) CONFIRMED the same
  digest.
- The user committed the implementation as `940a78979f4a75a91649986a6cc401e713ae3275` (parent `3181e0a`, tree
  `c0238fae44ad8c103d80ec7cd3bc96c057c25e06`).

## Notices and deviations
- **Superpowers.** No `superpowers:*` skill was used for the task work, from grilling through the commit.
  - During setup-only onboarding, the Codex reviewer t5 explicitly applied superpowers' `using-superpowers` startup
    rule (it read that SKILL.md and its Codex adapter) before assignment 02 prohibited it.
  - In the Claude sessions, a `SessionStart` hook auto-injected that text; it was not followed.
- **One reviewer.** The user authorized one reviewer member (t5, Codex). The second independent review was the
  lead's `code-review` sub-agents (Claude).
- **Python 3.8 was not executed.** No interpreter was available offline. Only a static Python 3.8 grammar check
  (`ast` with `feature_version=(3, 8)`) was run, and it passed.
- **VWAP units deviate from the literal TASK.md formula** by design. See SPEC.md, "Notional and VWAP".
- **Launch.** The authorized Codex argv included `--skip-git-repo-check`, an exec-only flag that interactive codex
  0.166.0 rejects, so the reviewer was relaunched without it. The Claude coder's `CLAUDE_CONFIG_DIR` launch went
  through first-run onboarding, which the lead cleared with the user's authorization.

## Team (Herdr)
- t2 — lead (Claude Code 2.1.332): scope, assignments, answers during grilling, `code-review`, gates. Staged the
  reviewed tree `c0238fae44ad8c103d80ec7cd3bc96c057c25e06`; the user ran `git commit` and `git push` (this Claude
  profile denies `Bash(git commit *)` and `Bash(git push *)`; `codegpt`, which HERDR.md names for commits, is not
  installed).
- t3 — coder and sole checkout editor (Claude Code 2.1.332): grilling, to-spec, tdd, repairs, this file.
- t5 — read-only reviewer (codex-cli 0.166.0): grilling check, spec gate, candidate reviews c1–c3.

## Tests
From the repo root, re-run for this file:

```
$ uv run --offline --no-project --with pytest python -m pytest -q
123 passed in 0.13s                                  # exit 0; CPython 3.11.16, pytest 9.2.0, uv 0.13.9
$ uv run --offline --no-project --python 3.13 --with pytest python -m pytest -q
123 passed in 0.13s                                  # exit 0; CPython 3.13.5 (best effort)
```

No network, no `shioaji` install, no API keys or other credentials are needed. The CLI is
`python -m sjshowdown testdata/session.jsonl [--json]`.
