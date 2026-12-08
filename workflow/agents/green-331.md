---
gmd: "0.1"
id: agent-brief-green-331
title: "Brief: green-331 (ch-builder, GREEN of 33.1): stop no-op writes"
tags: [agent-brief, green, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# green-331: GREEN of 33.1 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-331, `ch-builder`. **Kind of work: GREEN of a feature's first build** (33.1):
you make red-331's tests pass and never change them. Read
`.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`, `lane-verify`, `mutation-loop` and
`ch-builder-local` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-331`, branch `green-331` (master with
  red-331 `2f4375c0` merged; the dispatch names the sha). `scripts/lane-mini.sh`, else
  `lane-local.sh`; never slot 7.
- **Read:** the spec `workflow/plans/plan-33-consolidation-and-gc-tasks/task-33.1-stop-no-op-writes.md`
  as amended (red-331 A1: the committed spool is `facts.log.txn.committed.<size>`; A2: `sync.py`'s
  `_sync_one` keeps an edited plain doc in place through ingest's bug-353 keep path, not a copy);
  red-331's notes `workflow/implementation_summaries/red-331.md` and its brief's amendments A1-A3.
- **Not yours:** R5's `apply_log_delta` case is a strict xfail on bug-247 (31.2); leave it.
- **Tests:** run red-331's four test files and any you add once on a lane at your committed sha;
  every RED case passes (the xfail stays xfailed). Mutate your `src` change per `mutation-loop`
  on the sites the spec's mutant list names.
- **Artifact:** branch commits; `workflow/implementation_summaries/green-331.md` (`kind: feature`,
  per AC the change and its test, the tally and log name, the mutation table, self-audit), the
  AC-6 measurement the spec names. Report by SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; never edit a RED test; no other change. Token-conservative: tallies on screen,
  full logs to files, targeted reads.
- **Orient first:** a recall on facts.log, spools and no-op writes (`--k 5`); a registry search
  on Family `graph-consistency`; name what you found.
- **Ask (L562)** where the spec is silent. **Time box:** as the limits say (L558).

limits: tool_calls=400 commits=15 lane_runs=4 active_min=180

## Amendments {#amendments}
