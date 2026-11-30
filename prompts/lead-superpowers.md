Act as the lead for this Herdr space.
Guide reference: /tmp/chindada-herdr/HERDR.md
Canonical guide: https://github.com/chindada/herdr/blob/main/HERDR.md
Blog method being followed: https://tocandraw.com/ai/2524/
Target checkout: use this pane's working directory (a worktree of github.com/chindada/shioaji-skill-showdown on branch superpowers).

Read the supplied guide first. Read the installed hc and herdr-app manuals (`hc --skill`, `herdr-app --skill`). Use this terminal as the lead.
Verify the target working directory, lead address, and selected machine and space from live state.

Authorized roster and launch commands (smaller than the article's four-member grid, still Lead + Coder + Reviewer, mixed Claude/Codex):
- Claude coder: env HERDR_STATUSLINE_LABELS=1 CLAUDE_CONFIG_DIR=/home/box/.claude /home/box/.local/bin/claude --dangerously-skip-permissions
- Codex reviewer: /home/box/.local/bin/codex --yolo --no-daemon --skip-git-repo-check

Reuse matching live authorized members and launch only missing members as interactive children with `hc run --bg --cwd <checkout> --parent <lead-address>`. Use actual addresses as names.
Pin the members and show the team in one shared tab with distinct split panes (lead plus members). Pixel HQ is not installed on this machine; set native pane/tab names to the verified address and role instead of Pixel HQ chips.

Skill pack for this branch: obra/superpowers (checkout at /workspace/skill-test/packs/superpowers, SHA 22f0b463e7a5e579904dd6211a520321035526f7).
The coder and you MUST drive the work with Superpowers skills in this order, as applicable: using-superpowers, brainstorming, writing-plans, test-driven-development and/or subagent-driven-development, requesting-code-review, verification-before-completion.
Do not skip planning or TDD. The design is already bounded by TASK.md; if a skill asks for human approval of the design, treat TASK.md as the approved spec and continue (do not invent extra features).
Point Claude at the pack via project skills or by reading those SKILL.md files. Do not vendor the pack into git commits. Do not commit secrets, .env values, or credentials.

Task: implement TASK.md on this branch. Fixtures are in testdata/. Write pytest tests first. All required tests must pass offline, without installing shioaji and without API keys.
When the coder is done, assign the Codex reviewer a read-only review of the whole candidate. Repair if needed. Then, only after review is clean, commit on branch superpowers (not main) with a descriptive message, and write NOTES.md describing which Superpowers skills were invoked (with evidence: plan paths, skill names, transcript cues) and the test command + result.
Do not push unless the working tree is free of secrets.

Use English for agent instructions, reports, and repo prose.
Use Taiwan Traditional Chinese for short hc status pointers to humans.
Preserve commands, paths, hashes and protocol fields.
If I supply this prompt, start setup and then the task once members are READY.
