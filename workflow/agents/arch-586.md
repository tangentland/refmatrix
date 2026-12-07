---
gmd: "0.1"
id: agent-brief-arch-586
title: "Brief: arch-586 (ch-architect, Opus): bug-586's one-page spec, every daemon write op binds its partition"
tags: [agent-brief, spec, class-fix]
metadata:
  node_type: brief
  created: 2026-12-06
---

# arch-586: spec for bug-586 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-586, `ch-architect`. **Kind: a class fix's spec** (bug-586 recurs bug-098; L516 runs it RED then GREEN,
for 0.93.0). You write the one-page spec with its RED list; no `src/`, no tests. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-586`, branch `arch-586`, base master (the dispatch names the sha).
- **Read:** bug-586, bug-098 (archived; its detail in `workflow/finished/bugs.md`), bug-423;
  `workflow/measurements/cross-project-leak-audit-2026-12-06.md` `#l3`; `src/refmatrix/daemon.py`
  (`_partition_keeping_yield` near 4181, `_op_sync_since`, `_op_sync_files`, `_op_flush_queue`, `with_partition`).
- **The spec** (`workflow/plans/task-bug586-write-ops-bind-partition.md`, one page): the class (a census of every `_op_*`
  that writes, and how each binds its partition today); the rule (every write op binds its own partition; a yield never
  hands the lock over with another partition bound); the RED list, each test through a daemon op on a real test daemon
  with a gate holding the yield open (no real waits, no patched value under test), each with its predicted E line; the
  guard that fails on a new unbound write op (with its planted must-fail case); the post-deploy cleanup of L3's rows
  (`-p sessions-X forget --kind code/doc`, the `tracked_files` delete), named as the lead's live step.
- **Questions:** numbered in the spec, each with options and your recommendation first.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`.
- **Orient first:** `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master context` on `_partition_keeping_yield` and
  `with_partition`; a memory recall on partition binding (`binding` subject); the `spec-lessons` skill; name what you found.
- **Artifact:** the spec committed on your branch (GMD, linted); report as text.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=300 commits=6 lane_runs=0 active_min=120

## Amendments {#amendments}
