---
gmd: "0.1"
id: agent-brief-tri-6b
title: "Brief: tri-6b (ch-builder, Sonnet, medium effort): row 6b's registry triage, a script pre-pass by L531's bulk rules, then the unplaced rows under L521's bounds"
tags: [agent-brief, triage, bug-registry, planning]
metadata:
  node_type: brief
  created: 2026-12-06
---

# tri-6b: triage the registry for 0.94.0 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are tri-6b. **Kind of work: planning** (row 6b's triage, L504-L508, L521, L531): you place registry rows; you fix nothing and change no row (the lead applies the table after the user approves it). {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-tri-6b`, branch `tri-6b`, base master (the dispatch names the sha). No test runs.
- **Read:** L504-L510, L513, L521, L531 in `workflow/ledgers/rulings.md`; POP rows 6b, 7, 1o, 3 and `#queue-stale` in `workflow/plan-of-plans.md`; `workflow/releases.md` `#proposed-1-0` (what 0.95.0-0.99.x hold); `workflow/bug_registry.md`'s index table and rows; `.claude/rules/bug-registry.md` (the Families).
- **The frozen list:** every `open`, `recurring` or `reopened` row in `workflow/bug_registry.md` at your base sha; record the count. A row opened later is not yours.
- **Step 1, the pre-pass (a script, no per-row reading):** write `scripts/triage-prepass.py` (stdlib, read-only) that emits one line per frozen row: (Q258) `close fixed <sha>` when its Fix cell or status names a sha `git merge-base --is-ancestor <sha> HEAD` accepts; `close obsolete <path>` when every repo path it names is gone from the tree; (Q259) `route 0.95.0` for `budget-latency`, `route 0.97.0` for `graph-consistency`, `route 0.98.0` for `retrieval-ranking`, each marked `check-consequence` when its symptom names data loss, a lost or deleted row, a wrong answer, a crash, SIGABRT, corrupt or fatal; (Q260) `route row-7` when every named file is code row 7 rewrites (derive the path list from POP row 7 and say it); (Q261) `route 0.99.0-docs` for `docs-process`, marked `check-misleads`; else `unplaced`. Commit it with its output `workflow/review-output/triage-prepass.txt` (and say if review-output is ignored: then commit a copy beside the table).
- **Step 2, the residue (L521's bounds: each row once, one hop, at most 8 tool calls a row, no prior-knowledge research):** the `unplaced`, `check-consequence` and `check-misleads` rows only. For each: live consequence or none (Q262); place it: `fix group <n>` (≤5 rows, one code area, one owner), `fold into <POP row or task>`, a route, a close with evidence, or `0.99.x mop-up`. A row you cannot place in its budget is `unplaced: <why>`, for the lead.
- **Step 3:** the plan-task placement table L504 asks for (every waiting plan task in POP `#plans`: fold into row 7, its own release after row 7, or retire), one line each, from the POP and the plan files only.
- **Artifact:** `workflow/plans/6b-triage.md` (GMD): the counts by placement, the fix groups (rows, area, one-line scope), the routes, the closes with evidence, the unplaced rows, the plan-task table, and the `#queue-stale` and row-3 outcomes (L506, L507). Report as text, with a one-page summary; send it to the lead with SendMessage.
- **Hard rules:** read-only against every live store; no `rmx` write verb; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools.
- **Orient first:** a memory recall on the triage (L521) and the release order; name what you found.
- **Time box:** 180 active minutes; report when done or blocked. Retry a no-verdict classifier call once, then message the lead and wait.

limits: tool_calls=600 commits=10 lane_runs=1 active_min=180

## Amendments {#amendments}
