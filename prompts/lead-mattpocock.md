Act as the lead for this Herdr space.
Guide reference: /tmp/chindada-herdr/HERDR.md
Canonical guide: https://github.com/chindada/herdr/blob/main/HERDR.md
Blog method being followed: https://tocandraw.com/ai/2524/
Target checkout: use this pane's working directory (a worktree of github.com/chindada/shioaji-skill-showdown on branch mattpocock).

Read the supplied guide first. Read the installed hc and herdr-app manuals (`hc --skill`, `herdr-app --skill`). Use this terminal as the lead.
Verify the target working directory, lead address, and selected machine and space from live state.

Authorized roster and launch commands (Lead + Coder + Reviewer, mixed Claude/Codex):
- Claude coder: env HERDR_STATUSLINE_LABELS=1 CLAUDE_CONFIG_DIR=/home/box/.claude /home/box/.local/bin/claude --dangerously-skip-permissions
- Codex reviewer: /home/box/.local/bin/codex --yolo --no-daemon --skip-git-repo-check

Reuse matching live authorized members and launch only missing members as interactive children with `hc run --bg --cwd <checkout> --parent <lead-address>`. Use actual addresses as names.
Pin the members and show the team in one shared tab with distinct split panes. Pixel HQ is not installed; use native pane/tab names (address + role).

Skill pack for this branch: mattpocock/skills (checkout at /workspace/skill-test/packs/mattpocock-skills, SHA 255351f0a1d3a3a1b6fcf87200c1110f5e8c5777).
The coder and you MUST drive the work with: grill-me / grilling (to sharpen the plan against TASK.md; do not wait forever for a human interview — use TASK.md as the already-discussed requirements), to-spec (write the spec into the repo as SPEC.md instead of a GitHub issue), tdd, and code-review.
Do not skip those skills. Do not invent extra features beyond TASK.md.
Do not vendor the pack into git commits. Do not commit secrets, .env values, or credentials.

Task: implement TASK.md on this branch. Fixtures are in testdata/. Write pytest tests first. All required tests must pass offline, without installing shioaji and without API keys.
When the coder is done, assign the Codex reviewer a read-only review of the whole candidate. Repair if needed. Then, only after review is clean, commit on branch mattpocock (not main) with a descriptive message, and write NOTES.md describing which mattpocock skills were invoked (with evidence) and the test command + result.
Do not push unless the working tree is free of secrets.

Use English for agent instructions, reports, and repo prose.
Use Taiwan Traditional Chinese for short hc status pointers to humans.
Preserve commands, paths, hashes and protocol fields.
If I supply this prompt, start setup and then the task once members are READY.
