---
gmd: "0.1"
id: agent-brief-arch-354
title: "Brief: arch-354 (ch-architect): the 35.4 spec, the section verb (0.94.0, first)"
tags: [agent-brief, spec, plan-35]
metadata:
  node_type: brief
  created: 2026-12-07
---

# arch-354: the 35.4 spec, the section verb {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-354, `ch-architect`. **Kind of work:** a task spec (process v2: one page, scaled, with its RED list). You write no `src/` or test code. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-354`, branch `arch-354`, base master `3bec9ab7`. No test runs.
- **Why now (L534, the user 2026-12-07: "can we write the specs?"):** 35.4 is built first in 0.94.0 to cut the tokens of every bookkeeping edit; 35.0's spec is approved (L536).
- **The task:** spec [[plan-35-lean-bookkeeping]]'s 35.4: read and replace one GMD section by `<doc-id>#<anchor>`, a verb first (`verbs.py`), the CLI and the mod tool as thin adapters (the parity test), lint-checked on write, on 35.0's section extent and write contract (`tools/gmd/section.py`). [[task-1s-gmd-section-verb]] (approved L468, POP row 1s) is the same item: take its decisions where 35.0 has not replaced them (35.0's extent rule supersedes 1s's Q-g, L524), and say which of its ACs carry over, change or drop. Say how a write reaches a doc in a clone versus the dev tree (the daemon's re-ingest), and what a concurrent edit gets.
- **Read:** `task-35.0-gmd-0-2.md` (approved; `#found-1s`); `task-1s-gmd-section-verb.md`; plan-35 `#rules`; L466, L468, L524, L534, L536; `verbs.py`'s verb registry and one existing write verb with its CLI and mod twins; `mod/`'s tool registration.
- **Artifact:** `workflow/plans/plan-35-lean-bookkeeping-tasks/task-35.4-section-verb.md` on your branch (status `drafting`; the lead approves), its open questions one line each with your recommendation; do not edit the plan file; a one-page summary sent to the lead with SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools. arch-353 specs 35.3 beside you: share nothing but 35.0.
- **Orient first:** a memory recall on the section verb and GMD 0.2; context lookups on `verbs.py`'s registry and `tools/gmd/`; name what you found.
- **Time box:** 75 active minutes; report when done or blocked.

limits: tool_calls=180 commits=10 lane_runs=1 active_min=75

## Amendments {#amendments}

L550 redo (the user, 2026-12-07: "have them redo them. I'm afraid they are dropping important details"): redo the spec in full, complete and concise; the lead's message has the terms.

limits: tool_calls=450 commits=16 active_min=240
