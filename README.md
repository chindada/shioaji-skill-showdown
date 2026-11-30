# shioaji-skill-showdown

A public comparison of two AI agent skill packs on the same Shioaji-shaped task:

- branch `superpowers`: [obra/superpowers](https://github.com/obra/superpowers)
- branch `mattpocock`: [mattpocock/skills](https://github.com/mattpocock/skills)

`main` holds only the shared specification, fixtures, and run notes. Implementations are produced by agents (Claude Code / Codex) orchestrated in the [Herdr](https://herdr.dev) desktop app, following the team method in [Herdr 多 Agent 開發：Claude Code × Codex 組隊實戰](https://tocandraw.com/ai/2524/) and [chindada/herdr](https://github.com/chindada/herdr).

**Do not put API keys, certificates, or `.env` values in this repository.** The required tests must pass offline, with no live Shioaji login.

## What is Shioaji?

Shioaji is the trading API from SinoPac Securities (永豐金證券). It exposes Taiwan (and, as of v1.8.0, US) market access through native Python bindings (`import shioaji as sj`), an HTTP/SSE server, and a CLI. See [official docs](https://sinotrade.github.io/), [PyPI: shioaji](https://pypi.org/project/shioaji/), and [Sinotrade/Shioaji](https://github.com/Sinotrade/Shioaji).

## Shared task

Read [TASK.md](TASK.md). Implement it on a skill-pack branch using that pack's workflow, then have a reviewer check the result.

## Branches

| Branch | Skill pack | Who writes the code |
| --- | --- | --- |
| `main` | — | Shared spec only (no solution) |
| `superpowers` | obra/superpowers | Agents, not a hand-written solution |
| `mattpocock` | mattpocock/skills | Agents, not a hand-written solution |
