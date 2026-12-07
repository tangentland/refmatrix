---
gmd: "0.1"
id: agent-brief-arch-295b
title: "Brief: arch-295b (ch-architect, Opus): revise task-29.5's spec for 29.5b (L509, L531): store.py's split, D17's assessment of daemon.py, verbs.py, ingest.py"
tags: [agent-brief, spec, refactor, plan-29]
metadata:
  node_type: brief
  created: 2026-12-06
---

# arch-295b: the 29.5b spec {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-295b, `ch-architect`. **Kind of work:** a spec revision (process v2: one page, scaled, with its RED or check list). You write no `src/` or test code. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-295b`, branch `arch-295b`, base master (the dispatch names the sha). No test runs.
- **The task:** revise `workflow/plans/plan-29-code-quality-tasks/task-29.5-split-giant-modules.md` for 29.5b (POP row 29b; L355 (b), L509, L510, L531): `store.py` split by concern; D17's assessment of `daemon.py`, `verbs.py` and `ingest.py`, splitting those that pass; tool-made moves (`tools/split_module.py`, `tools/split_maps/`); the full suite equal by E line before and after; the import-direction and size guards (ADR 0006, D3 ~3,000 lines). It runs alone in the quiet window after 6b's fixes merge and after row 6d (the bus wake) merges, before row 7's build: name the files 6d and 0.93.0's fix round change (`verbs.py`, `hub.py`, `daemon.py`, `bus.py`, `stm.py`) and how the split takes them as they will stand.
- **Read:** the current task-29.5 spec and 29.5's first part as built (`cli/` split, `tools/split_maps/cli.json`, its summary); ADR 0006; L355, L509, L510, L531; `workflow/plans/task-6d-bus-wake.md` `#files`; the sizes of the four modules today (`wc -l`).
- **Artifact:** the revised spec on your branch (status `drafting`; the lead approves), with open questions one line each and your recommended answer. Report as text, with a one-page summary; send it to the lead with SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools.
- **Orient first:** a memory recall on 29.5 and the module splits; context lookups on the four modules; name what you found.
- **Time box:** 120 active minutes; report when done or blocked. Retry a no-verdict classifier call once, then message the lead and wait.

limits: tool_calls=250 commits=10 lane_runs=1 active_min=120

## Amendments {#amendments}

L550 redo (the user, 2026-12-07: "have them redo them. I'm afraid they are dropping important details"): redo the spec in full, complete and concise; the lead's message has the terms.

limits: tool_calls=450 commits=16 active_min=240
