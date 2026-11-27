---
gmd: "0.1"
id: agent-brief-bsd-u1
title: "ch-bsd brief: the one pass on U1 use observations (51dc7c86..7d40e30c)"
tags: [agent-brief, ch-bsd, u1, telemetry, recall, scan-prompt]
metadata:
  node_type: brief
  created: 2026-11-26
---

# ch-bsd: U1, one pass {#root}

rel: implements -> [[task-U1-use-observations]]
rel: depends-on -> [[agent-operating-rules]]

You are ch-bsd for [[task-U1-use-observations]], the change's one pass. U1 is a large change: it
touches the prompt hooks, scan-prompt and prompt recall, a shared path. You follow
[[agent-operating-rules]], with a box of 60 minutes.

- **Branch:** `task-U1-use-observations` in `/Volumes/littlebig/refmatrix-green-u1`. The head is
  `7d40e30c`, and the final `src/` is at `16a9c370`.
- **Range:** `51dc7c86..7d40e30c` (RED from `7134fde9`). Ignore the four GREEN commits made in
  RED's clone before L282: `0443ad0c`, `95421328`, `0ce695c4`, `ddbe8d3c`. They are in the range
  as GREEN's.
- **Clone:** into `/Volumes/littlebig/refmatrix-bsd-u1`. Lane group B is registered for it.

{#role}

## Read {#read}

- The spec: D1-D9, AC-1 to AC-14, the risks.
- [[agent-brief-green-u1]] and its `#rulings`.
- L280, L282 and L283 in `workflow/ledgers/rulings.md`.
- In the clone: GREEN's summary `workflow/implementation_summaries/task-U1-use-observations.md`
  (the mutation table, AC-13 per channel and its conditions, the anomaly) and RED's notes.

{#read-body}

## The builder's claims {#claims}

- RED's 4 files: 164 passed.
- The verify set, 325 files: 4,983 passed. 2 failed: bug-297, and the `test_hub` socket race,
  bug-339.
- 28 of 29 mutants killed; X7 survives and is ruled equivalent.
- AC-13, timed in-process: scan-prompt +5.4 ms p95, prompt recall +17.7 ms p95. The hook-form
  timing is invalid under bug-337.
- D9: rows grow by 159 B.
- The held-out arm is sticky by hash, at 10%, on the dev store only (L252).

{#claims-body}

## Check, at least {#check}

1. **Through the hooks in a sandbox project,** with the dev rmx on the clone's `src` and `rg` on
   PATH. State its presence; bug-337 makes a run without it measure the fallback.
   - Does each delivered item write one event, with the fields D2 and D2b name?
   - Is a held-out item really withheld from the injected text, on both prompt channels, and is it
     never withheld on SessionStart (D4)?
2. **Can the held-out arm leak?**
   - Can it withhold where it must not: another store, the global store, or an agent or MCP
     invocation (M8's routes)?
   - Can it fail to withhold where it must?
   - Is the hash sticky across sessions as D3 says?
3. **`rmx telemetry --use`:** check the classes at report time against D8, including
   already-held and compaction (M13). Does any retrieval path read the observations? The spec says
   none (read by nothing).
4. **Failure paths:** a corrupt `recall-events.jsonl` line, an unwritable log, the cue lookup's
   5 s cap. Is each counted and said (`CLAUDE.md#no-silent-failures`, a memory path)?
5. **bug-326:** the widened capture matcher (Agent, SendMessage, `mcp__refmatrix__.*`) records
   the tool name and no input text.
6. **Your own mutants on the `src/` change,** beyond GREEN's 29, each run against its killing
   test's file only.

{#check-body}

## Rules {#rules}

- Every live store is read-only to you. Use `scripts/rmx-master` read verbs and the MCP tools.
- Never `find /`, never export `REFMATRIX_ROOT`, never push.
- Run tests only through `/Users/tholley/claude_tools/refmatrix/scripts/lane-local.sh`: at most 3
  runs in flight, a deadline on every wait, and a committed sha.
- Report the machine load at any timing you take (`scripts/utilization.py snapshot`).
- Return the report as text by `SendMessage` to the lead: a verdict (GO or DIRTY, with counts),
  the findings by level, and an OPEN.md row for each BULLSHIT, GATE and handed-off SKETCHY.

{#rules-body}
