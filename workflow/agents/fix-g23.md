---
gmd: "0.1"
id: agent-brief-fix-g23
title: "Brief: fix-g23 (ch-builder, two bug fixes): bug-371 (misleading 21.5 measurement docs) and bug-599 (a fresh session's missing transcript read as a nudge failure)"
tags: [agent-brief, bug-fix, 6b, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# fix-g23: bug-371 and bug-599 {#root}

You are fix-g23, `ch-builder`. **Kind of work:** two bug fixes, one agent, no red run (process
in CLAUDE.md `#task-completion-workflow`). They are release 0.94.0's G23 (misleading docs, fixed
before the release) and G14's one row that does not wait for CF2. Read
`.claude/skills/self-audit/SKILL.md` and your overlay first. {#lead}

- **Where:** this clone, branch `fix-g23` from master `bb93a3bc`. Summary
  `workflow/implementation_summaries/fix-g23.md`, with `kind: bug fix` on its own line.
- **First, per `.claude/rules/bug-registry.md`:** could either row be withdrawn? Say so in the
  report if one could.
- **bug-371** (read its row in `workflow/bug_registry.md` and the report it cites,
  [[bsd-m3-g32-confirm-0d49675c]] m3-S3 and m3-M1 to m3-M7): mark or strike each line the
  report names in the four `workflow/measurements/task-21.5-*-2026-11-13.md` files and the
  plan-21 task file the row names, with a dated one-line note naming bsd-m3. Change no verdict
  the stratified control comparison still holds. No test: these are docs.
- **bug-599** (its row): `rmx handoff nudge` writes a `hook_failures.jsonl` row when a fresh
  session's transcript does not exist yet. A missing transcript before the session's first read
  (no `.point` marker yet) is "no rows yet", not a failure; a missing transcript after a read
  stays a failure. Find the existing nudge tests (`rmx-master grep` on `transcript_usage`,
  `nudge`) and add one parametrized test there, through the hook entry, with the two states:
  missing before a first read gives no failure row, missing after one gives a row. Run it once
  at your committed sha.
- **Registry:** fill each row's Files (sha:path:line, qualname, locator), Fix and Guard cells;
  leave Status `open` for the lead to mark at the merge.
- **Tests:** only the test file you change; that one run is your final run and carries the
  repo guards (L609), started in the background and watched in the turn.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`. Token-conservative: targeted reads, `rmx-master` lookups, no
  subagents. Your commit check may say `gmd-lint could not run` (bug-631): run
  `./scripts/lint-gmd.sh` yourself.
- **Orient first:** a memory recall on the nudge and transcript usage; a context lookup on
  `transcript_usage`. Name what you found.
- **Ask (L562)** where a choice is not yours. Report once, in your final message.

limits: tool_calls=300 active_min=150

## Amendments {#amendments}
