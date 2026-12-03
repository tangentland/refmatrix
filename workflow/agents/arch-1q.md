---
gmd: "0.1"
id: agent-brief-arch-1q
title: "Brief: arch-1q (ch-architect, Opus): the nightly tldr refresh from the hub, a slice of 17.2 (POP row 1q)"
tags: [agent-brief, spec, hub, schedule, tldr]
metadata:
  node_type: brief
  created: 2026-12-02
---

# arch-1q: the nightly tldr refresh from the hub {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-1q, `ch-architect`. You write the one-page spec of a **feature** (POP row 1q, L457): a
slice of plan-17's task 17.2 pulled forward, with its RED test list; a RED agent writes those tests
and a separate GREEN makes them pass, after CF1 merges. You write no `src/` and no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-1q`, branch `arch-1q`, base master (the
  dispatch names the sha).
- **Read:** rulings L457 and Q204 (`workflow/ledgers/`); task 17.2
  (`workflow/plans/plan-17-nightly-store-maintenance-tasks/task-17.2-hub-nightly-tick.md`) and
  plan-17; bug-526, bug-527 in `workflow/bug_registry.md`; `src/refmatrix/scheduler.py`; the
  hub's scheduler start (`hub.py`, `Scheduler`); `cli/ingest_cmds.py` `tldr_warm`; `sync.py`
  `_ingest_tldr`; plan-33 (`workflow/plans/plan-33-consolidation-and-gc.md`) for any hub-side
  job it adds; ADR 0008 if the step calls a daemon verb.
- **Write:** `workflow/plans/plan-17-nightly-store-maintenance-tasks/task-17.2a-hub-tldr-refresh.md`
  (GMD, `status: drafting`, one page, `rel: part-of` plan-17, `rel: derives-from` 17.2). It
  settles: (1) the slice: which parts of 17.2 come now (the tick thread, the time and catch-up,
  one store at a time, single-flight, the pause switch, the report) and which wait; whether it
  replaces or wraps `scheduler.py` (bug-527); (2) the step: `tldr warm` and `tldr semantic
  index` per store, then the ingest through the store's daemon, never a direct `Store()`; skip a
  store whose cache is newer than its newest `.py`; how the hub finds the `tldr` binary under
  launchd (no shell alias; `REFMATRIX_TLDR_BIN`, `~/bin/tldr`); (3) the stores: the hub's known
  roster, never a tree walk; (4) bounds: a per-store timeout, a nice level, a window; a busy
  daemon is not a down one; (5) where a failure is seen (loud: no `/dev/null`; reuse an existing
  surface: `rmx hub status`, telemetry, the SessionStart failure lines); (6) the cache-age report
  for bug-526 (a cache older than its newest `.py` is named somewhere a person reads); (7) the
  external-calls policy: `tldr semantic` loads a model from the local cache only, no download;
  (8) the RED test list through what users call (the hub's tick on a real test hub and daemon
  under a short `mkdtemp()` root; the `tldr` process is the one faked boundary, named for
  `workflow/test_mock_registry.md`), each with the E line it fails with at HEAD; (9) the files
  touched. A choice the rulings leave open is a question, one line each.
- **Lint:** `python3 tools/gmd/lint.py <file>`, then `./scripts/lint-gmd.sh` (exit 0).
- **Artifact:** branch commits; report as text: the spec path and sha, the open questions.
- **Hard rules:** read-only against every live store and the live memory dir (`scripts/rmx-master`
  read verbs, read-only MCP tools); no filesystem search from `/`; no tests run; do not run
  `tldr` or `rmx tldr-warm` on any tree. bug-526: rmx's `calls` / `called_by` edges are stale,
  so take any caller list from `rg -n` over `src/`.
- **Orient first:** a memory recall on the hub, scheduling, nightly maintenance and tldr;
  context lookups on `scheduler.py`, `hub.py`, `ingest_cmds.py`; a registry search on the
  `daemon-concurrency` and `silent-failure` families; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=200 commits=8 lane_runs=1 active_min=90

## Amendments {#amendments}
