---
gmd: "0.1"
id: agent-brief-arch-265
title: "Brief: arch-265 (ch-architect): 26.5's spec, rmx memory organise, rewritten to one page against today's tree (the user: memory organise specced and scheduled)"
tags: [agent-brief, spec, plan-26, memory]
metadata:
  node_type: brief
  created: 2026-12-07
---

# arch-265: the 26.5 spec, rewritten {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-265, `ch-architect`. **Kind of work:** a task spec (process v2: one page, scaled, with its RED list). You write no `src/` or test code. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-265`, branch `arch-265`, base master `9496925f`. No test runs.
- **Why now:** the user, 2026-12-07: "we need memory organize specs and scheduled". `rmx memory organise` does not exist (0.93.0: `Usage: rmx memory …`), yet the save-state command and `~/.claude/MEMORY-RULES.md` tell agents it moves memory files (bug-624). Its spec is 1,781 lines, last revised 2026-11-27, before the mod (plan-24), 29.5's `cli/` package and 0.93.0.
- **The task:** rewrite [[task-26.5-memory-organise-verb]] as a one-page spec at this base: the verb that moves a memory dir's files into ADR-0005's type folders, with a preview, a backed-up apply (`git mv` where tracked), an id-aware rollback and a check. Carry every decision the old spec made that still holds (its D rows, the review rows plan-26 `#rev-note-fresh` lists), name each that no longer holds and why, and cut the rest. Verb first, CLI and mod tool as adapters; through the daemon for any store write; read-only against live dirs except through the verb's own apply. Say what 26.8 (the live rollout on refmatrix's dir) and 26.7 need from it, in one line each, and whether bug-220 still folds in.
- **Archive:** move the old spec's full text to `workflow/finished/plans/task-26.5-memory-organise-verb-2026-11-27.md` (its own id, a `rel: superseded-by` back) and write the new one at the old path with the old id, `rel: supersedes` the archived copy, status `drafting`.
- **Read:** the old spec; plan-26 (`#rev-note-fresh`, its 26.5 rows); ADR-0005 (Accepted); `src/refmatrix/memory_layout.py`, the bridge (`ingest_gmd`), `memory_index.py`; 26.2-26.4 as built; bug-220, bug-624; `~/.claude/MEMORY-RULES.md` (read only).
- **Artifact:** both files on your branch; open questions one line each with your recommendation; a one-page summary sent to the lead with SendMessage.
- **Hard rules:** read-only against every live store and every live memory dir; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools.
- **Orient first:** a memory recall on memory organise, ADR-0005 and the memory dir layout; context lookups on `memory_layout.py` and the bridge; a registry search on Family `memory-session`; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=220 commits=10 lane_runs=1 active_min=90

## Amendments {#amendments}

L550 redo (the user, 2026-12-07: "have them redo them. I'm afraid they are dropping important details"): redo the spec in full, complete and concise; the lead's message has the terms.

limits: tool_calls=450 commits=16 active_min=240
