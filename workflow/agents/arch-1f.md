---
gmd: "0.1"
id: agent-brief-arch-1f
title: "Brief: arch-1f (ch-architect, Opus): task 26.10, the feedback class map (POP row 1f)"
tags: [agent-brief, spec, plan-26, memory-index]
metadata:
  node_type: brief
  created: 2026-12-02
---

# arch-1f: task 26.10's spec, the feedback class map {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-1f, `ch-architect`. You write the one-page spec of a **feature** (POP row 1f, pulled in
by L437): its RED test list included (L377); a RED agent writes those tests next, a separate GREEN
makes them pass (L379). You write no `src/` and no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-1f`, branch `arch-1f`, base master (the
  dispatch names the sha).
- **Read:** rulings L372, L373, L375, L377, L379, L437 (`workflow/ledgers/rulings.md`); the 26.7
  spec `workflow/plans/plan-26-memory-organisation-tasks/task-26.7-memory-index-by-subject.md` and
  its summary `workflow/implementation_summaries/task-26.7-memory-index.md`; ADR 0007
  `#memory-index`; `src/refmatrix/memory_index.py` (`CLASS_MAP_REL`, `_read_class_map`,
  `_class_map`, `_render_entries`, the marker-gated 19.3 render); the impressions map
  `~/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory/reference/reference_impression_classes.md`
  (read only); `workflow/bullshit/OPEN.md` rows 267-S1 and 0904-CF1; bug-398 in
  `workflow/bug_registry.md`; `~/.claude/MEMORY-RULES.md`.
- **Write:** `workflow/plans/plan-26-memory-organisation-tasks/task-26.10-feedback-class-map.md`
  (GMD, `status: drafting`, one page). It settles: (1) the map's path and shape (L375: about 10
  classes; a successor ranked above the rule it amends or supersedes, edges from `supersede.py`,
  bug-325); (2) one class-map reader keyed by kind, no copy; (3) the render in organised and flat
  dirs: no age fold for feedback (267-S1), the `MEMORY.md` budget (bug-398); (4) the check that
  fails on an unclassified feedback memory: its entry point and where it reports; (5) the fallback
  for an unreadable map: stderr on the hook path reaches no one (0904-CF1); (6) the one-time
  classification of the 125 feedback memories: drafted in a clone, the user reviews class names,
  the lead writes the live file after a backup; (7) the RED test list, through save-state's index
  write and the SessionStart render, on memory dirs under a short `mkdtemp()` root; (8) the order:
  1f merges, then L373's marker step. A choice the rulings leave open is a question, one line each.
- **Lint:** `python3 tools/gmd/lint.py <file>`, then `./scripts/lint-gmd.sh` (exit 0).
- **Artifact:** branch commits; report as text: the spec path and sha, the open questions.
- **Hard rules:** read-only against every live store and the live memory dir (`scripts/rmx-master`
  read verbs, read-only MCP tools); no filesystem search from `/`; no tests run.
- **Orient first:** a memory recall on the memory index, class maps and feedback folding; context
  lookups on `memory_index.py`, `memory_layout.py`, `supersede.py`; a registry search on the
  `memory-session` family (bug-398, bug-325, bug-421); name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=200 commits=8 lane_runs=1 active_min=90

## Amendments {#amendments}
