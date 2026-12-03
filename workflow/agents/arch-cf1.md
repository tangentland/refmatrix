---
gmd: "0.1"
id: agent-brief-arch-cf1
title: "Brief: arch-cf1 (ch-architect, Opus): 0904-CF1's spec, a hook-path report reaches a surface (POP row 1p)"
tags: [agent-brief, spec, class-fix, hooks, silent-failure]
metadata:
  node_type: brief
  created: 2026-12-02
---

# arch-cf1: 0904-CF1's spec, a hook-path report reaches a surface {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-cf1, `ch-architect`. You write the one-page spec of a **class fix** (POP row 1p; L429,
L456), run as a feature: its RED test list included; a RED agent writes those tests next and a
separate GREEN makes them pass. You write no `src/` and no test. It holds the next release. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-cf1`, branch `arch-cf1`, base master (the
  dispatch names the sha).
- **Read:** the pattern `workflow/bullshit/2026-12-01-PATTERN-scan-hook-stderr-not-a-surface.md`
  (`#class-fix` is the scope); `workflow/bullshit/OPEN.md` rows 0904-CF1, 0904-B2, i1b3-r1-S3;
  rulings L429, L445, L456; bug-256, bug-268, bug-333, bug-497 in `workflow/bug_registry.md`; the
  sites: `cli/scan_cmds.py` `scan_prompt_cmd`, `verbs.scan_prompt`, `scan.scan_prompt`, the recall
  hook path (`memory recall` in hook mode), `switches.say_hook_report` (B2's site fix), the
  `hook_failures.jsonl` writer and its SessionStart report (`instructions.py` near
  `HOOK_FAILURES_REL`, `hooks.py` `_counted`), `telemetry.py`'s hook-failure reader;
  bug-497's two reports in `memory_index.py` (task-26.10 spec D4, D5, R10).
- **Write:** `workflow/plans/task-cf1-hook-report-surface.md` (GMD, `status: drafting`, one
  page). It settles: (1) the census: every `err=True` / `file=sys.stderr` report on the
  scan-prompt and recall hook paths and bug-497's two, each with its file:line; (2) ONE helper
  that records such a report where a surface prints it, reusing what exists (`say_hook_report`,
  `hook_failures.jsonl` and its SessionStart report, `rmx telemetry --context`), no new log
  unless none fits, and bug-333's no-reap, no-lock gap if the helper writes that file; (3) the
  surface that prints it and its byte cost (a hook's text is paid in tokens: no duplicate line);
  (4) the check: a guard on the stated rule with a planted must-fail case (CLAUDE.md
  `#test-discipline` rule 5); (5) the RED test list through the entry points users call (the
  generated hook command with its `2>/dev/null || true`, the CLI, the verb) on stores under a
  short `mkdtemp()` root, each naming the E line it fails with at HEAD; (6) the files touched
  (no `daemon.py` or `store.py` unless the census forces it). A choice the rulings leave open is
  a question, one line each.
- **Lint:** `python3 tools/gmd/lint.py <file>`, then `./scripts/lint-gmd.sh` (exit 0).
- **Artifact:** branch commits; report as text: the spec path and sha, the open questions.
- **Hard rules:** read-only against every live store and the live memory dir (`scripts/rmx-master`
  read verbs, read-only MCP tools); no filesystem search from `/`; no tests run.
- **Orient first:** a memory recall on hook-path reports, stderr and silent failures; context
  lookups on `scan_cmds.py`, `switches.py`, `instructions.py`, `memory_index.py`; a registry
  search on the `silent-failure` family; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=200 commits=8 lane_runs=1 active_min=90

## Amendments {#amendments}

- 2026-12-02 (bug-526): the store's `calls` / `called_by` edges come from a tldr cache built 2026-08-28. Do not take a caller list from `rmx neighbors`, `rmx query "calls:..."` or `rmx_graph`; build the census of call sites with `rg -n` over `src/` and say so in the spec.
