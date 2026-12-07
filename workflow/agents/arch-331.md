---
gmd: "0.1"
id: agent-brief-arch-331
title: "Brief: arch-331 (ch-architect): the specs of plan-33's 33.1 (stop no-op writes) and 33.2 (telemetry retention), for 0.94.0 (L535)"
tags: [agent-brief, spec, plan-33, storage]
metadata:
  node_type: brief
  created: 2026-12-07
---

# arch-331: the 33.1 and 33.2 specs {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-331, `ch-architect`. **Kind of work:** two task specs (process v2: one page each,
with its RED list). You write no `src/` or test code. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-331`, branch `arch-331`, base master (the
  dispatch names the sha). No test runs.
- **Why now (L535):** the user moved plan-33 forward with plan-35: no-op writes make about 85% of
  `facts.log` growth and the compaction that holds `_store_lock` 17 s twice a day; logs never
  rotate. 33.1 and 33.2 are built first in 0.94.0.
- **The task:** spec [[plan-33-consolidation-and-gc]]'s 33.1 (an unchanged entity upsert writes
  nothing; a re-ingest writes only the difference of a doc's edge set, to the catalog and
  `facts.log`; acceptance measured on a copy of the dev store; bug-515, bug-517) and 33.2
  (`cli.log`, `query.log`, `recall-events.jsonl` onto `jsonl_ledger` with a daily rollup;
  `rmxd.log` and the launchd stderr logs capped; `hook_failures.jsonl` on `jsonl_ledger` with both
  writers; bug-518, bug-519, bug-333, part of bug-524; and bug-609, the wake's one `cli.log` row
  per wait, L535), under L449-L451 and L454's windows (Q200: 60 days, a daily rollup kept).
- **Read:** plan-33 (`#numbers`, `#policy`, `#steps`, `#questions`);
  `workflow/measurements/consolidation-inventory-2026-12-02.md`; the registry rows named;
  `src/refmatrix/jsonl_ledger.py`, the store's upsert and edge-write paths, `telemetry.py`.
- **Artifact:** the specs at `workflow/plans/plan-33-consolidation-and-gc-tasks/task-33.1-*.md`
  and `task-33.2-*.md` on your branch (status `drafting`; the lead approves), open questions one
  line each with your recommendation; a one-page summary sent to the lead with SendMessage.
- **Hard rules:** read-only against every live store (measure on a copy, read-only, under
  `.venv-eval`); no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through
  `scripts/rmx-master` or the read-only `mcp__rmx__*` tools.
- **Orient first:** a memory recall on facts.log growth, no-op writes and log retention; context
  lookups on the upsert path and `jsonl_ledger`; name what you found.
- **Time box:** 120 active minutes; report when done or blocked. Retry a no-verdict classifier
  call once, then message the lead and wait.

limits: tool_calls=250 commits=10 lane_runs=1 active_min=120

## Amendments {#amendments}

L550 redo (the user, 2026-12-07: "have them redo them. I'm afraid they are dropping important details"): redo the spec in full, complete and concise; the lead's message has the terms.

limits: tool_calls=450 commits=16 active_min=240
