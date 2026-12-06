---
gmd: "0.1"
id: agent-brief-leak-audit
title: "Brief: leak-audit (ch-security-auditor): a read-only audit of cross-project leaks across every rmx store"
tags: [agent-brief, audit, partitions, isolation]
metadata:
  node_type: brief
  created: 2026-12-06
---

# leak-audit: cross-project leaks {#root}

rel: implements -> [[plan-of-plans#queue]]

You are leak-audit, `ch-security-auditor`. **Kind:** a read-only measurement (no `src/`, no
fix). The user, 2026-12-06: "we need to verify there are no cross project leaks and if htere are,
clean them up". You find and size them; the lead cleans up (live writes are the lead's, backed
up, on the user's go; L513). {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-leak-audit`, branch `leak-audit`, base `41730bbb`.
- **A leak:** data that came from project A sitting in project B's store, in a store or partition
  that is not A's, or in the global store (memory-only by rule); or a live path that routes it.
- **Stores (the roster; never a tree walk):** `/Users/tholley/claude_tools/refmatrix`,
  `~/.refmatrix` (global), and `/Users/tholley/github/atollogy/bdep/` + `atldb`, `atlftpd`,
  `cat-herder`, `cliquedb`, `cliquet`, `orderly`, `prep_prolific`, `thiquet`, `viascope`.
- **Checks, per store, on a copy of its `.refmatrix/catalog.read.duckdb` in your scratchpad,
  opened `read_only=True` under `.venv-eval` (delete each copy when done):** (1) partitions not
  the store's own (seen: `cat-herder` in atlftpd, `global` in thiquet); (2) rows in any
  `partition_id`-keyed table whose id has no `partitions` row (bug-582: 29,431 `pagerank` rows
  under 2612 in refmatrix); (3) entities and `tracked_files` whose path lies outside the store's
  root; (4) memory rows whose source is another project's `~/.claude/projects/<slug>/memory/`,
  or a scratch or probe dir (`-private-tmp-*`, `agents-probes-*`); (5) session cards whose
  session belongs to another project (`rmx session stats` here shows `refmatrix(107),
  refmatrix(2)`: name the two); (6) the global store: any non-memory row, and memory rows by
  source project; (7) Lance tables under `.refmatrix/vectors/` with no matching partition;
  (8) compiled guardrails sourced from another project (bug-556).
- **Per leak:** store, table, rows, origin project, when (timestamps), how it got there (git log,
  `sync.log`, `facts.log`), whether the path is still live, and the cleanup: the daemon op or
  verb, what to back up first, and the order.
- **Read:** bug-556, bug-581, bug-395, bug-582, bug-583 in `workflow/bug_registry.md`; ADR 0003
  (`docs/adr/0003-canonical-partition-layout.md`); `src/refmatrix/discovery.py`, `store.py`'s
  partition code.
- **Orient first:** a memory recall on partitions and cross-project isolation; context lookups on
  `discovery.resolve_root`, `store_name`, `with_partition`, `memory_partition`; a registry search
  on families `graph-consistency` and `memory-session`; name what you found.
- **Artifact:** `workflow/measurements/cross-project-leak-audit-2026-12-06.md` (GMD; lint it with
  `python3 tools/gmd/lint.py`), committed on your branch: a table per store, then the leaks
  ranked by harm, each with its cleanup. Report as text: a one-page summary, leaks first.
- **Hard rules:** read-only against every live store: copies only; `rmx` read verbs only
  (`partition list`, `session stats`, `memory list`, `context`, `query`); no `sync`, `ingest`,
  `forget`, `partition` writes, `daemon` or `hub` commands; never open a live catalog; never
  export `REFMATRIX_ROOT`; no filesystem search from `/`; no project content sent off-machine.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=300 commits=6 lane_runs=0 active_min=120

## Amendments {#amendments}
