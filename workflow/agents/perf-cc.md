---
gmd: "0.1"
id: agent-brief-perf-cc
title: "Brief: perf-cc (ch-performance-tuner): the commit check over its budget, reviewed whole for correctness, duplicated work and slow legs before 35.0 D7 adds to it (L555, bug-631)"
tags: [agent-brief, review, performance, rules-check]
metadata:
  node_type: brief
  created: 2026-12-07
---

# perf-cc: the commit check, reviewed whole {#root}

rel: implements -> [[plan-of-plans#queue]]

You are perf-cc, `ch-performance-tuner`. **Kind of work:** a read-only measurement and review. You change no `src/`, no test and no spec; you write one report. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-perf-cc`, branch `perf-cc`, base master (the dispatch names the sha). Measure in this clone and in throwaway git repos only. No lane run is needed; if one is, it goes on `scripts/lane-local.sh` (group B), never slot 7.
- **Why:** the commit check (`rmx rules check` on a commit: pop-in-commit, fixed-is-reachable, seen-failing and the rest) ran past its 3.2 s budget on a merge (bug-631). 35.0 D7 will add a local fetch and a `git merge-tree` to it through `scripts/lint-gmd.sh`. The user's rule (L555): over a limit, review the whole path first (correctness, duplicated work, slow legs), and never drop a function to fit.
- **Read:** bug-631 and bug-630 (fixed-is-reachable's false positive on a branch's merge of master); `src/refmatrix/checks.py`; how the commit hook invokes it (`rmx context "rules check"`, the generated hook entry); `scripts/lint-gmd.sh`; 35.0's `#d7-branch-lint` and `#d7-risks` (`workflow/plans/plan-35-lean-bookkeeping-tasks/task-35.0-gmd-0-2.md`). Find where the 3.2 s budget is set and what reads it.
- **The task:** (1) Time every leg of a commit check on three real shapes in this clone: a plain commit, a merge of master into a branch, and a merge of a branch into master. Use the dev tree's code (`.venv-eval`, `PYTHONPATH=src`) against this clone, never a live store. Name each check's wall time, its git calls and its subprocesses. (2) For each leg, say: is it **correct** (bug-630 and any other wrong answer, with its cause at file:line), is it **duplicated** (the same git call, file read, parse or lint run more than once across checks), and is it **slow** for a reason that can be fixed (process starts, whole-tree work where a diff suffices). (3) Estimate D7's added cost the same way, and what the review's fixes would free for it.
- **Artifact:** `workflow/measurements/commit-check-review-2026-12-07.md` (GMD): the timing table per shape, then findings ranked by the seconds they would save, each with file:line, the fix in one or two lines and whether it changes behaviour. Commit it on your branch; report as text by SendMessage. The lead turns the findings into bug rows (no ids from you).
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools.
- **Orient first:** a memory recall on "over budget review before cutting" and on the commit check's history; a registry search on Family `budget-latency` and the term "rules check"; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=300 commits=4 lane_runs=1 active_min=120

## Amendments {#amendments}
