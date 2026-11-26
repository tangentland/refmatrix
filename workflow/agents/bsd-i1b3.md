---
gmd: "0.1"
id: agent-brief-bsd-i1b3
title: "ch-bsd brief: the one pass on I1.b3 the dispatcher (5beefdd8..7b6c8bef)"
tags: [agent-brief, ch-bsd, plan-32, i1, instructions, dispatcher]
metadata:
  node_type: brief
  created: 2026-11-26
---

# ch-bsd: I1.b3, one pass {#root}

rel: implements -> [[task-I1.b3-dispatcher]]

You are ch-bsd for [[task-I1.b3-dispatcher]], the large change's one pass. Branch
`task-I1.b3-dispatcher` in `/Volumes/littlebig/refmatrix-i1b3-green`, final `7b6c8bef`.

**Range:** `src/` against master `5f1a93ce`, which holds I1.b2 merged with its fold. The branch
merged that master at `95a6e30a`, so `git diff 5f1a93ce...7b6c8bef -- src tests` is I1.b3's
own change. The GREEN commits start at `fa673178`.

**Clone:** into `/Volumes/littlebig/refmatrix-bsd-i1b3`, and work there. {#role}

## Read {#read}

- The spec: D1-D9, AC-1 to AC-12, the risks.
- ADR 0007 `#dispatcher` and `#once`.
- `workflow/measurements/instruction-probes.md`, the probe verdicts and `#dispatcher-cost`.
- [[agent-brief-green-i1b3#rulings]]; its `#r-trap1` ruling is L273.
- In the clone:
  - GREEN's summary `workflow/implementation_summaries/task-I1.b3-dispatcher.md` (the mutation
    table, AC-12, the risk-1 real run);
  - RED's notes `workflow/review-output/i1b3-red-notes.md`.

{#read-body}

## The builder's claims {#claims}

- RED's 5 files plus `test_task25_1_recall_budget`: 471 passed.
- Verify, 67 files at `34c293dc`: 1804 passed, plus 1 RED fixture failure since fixed
  (bug-331).
- After the master merge: 775 passed.
- 30 of 30 mutants killed.
- AC-12: miss-path median 4.47 ms against the 10 ms band, so no `if`.
- Risk 1: deny, gate, once, miss, subagent `cd` movers, an old rmx exiting 2 and a non-UTF-8
  envelope, each at exit 0 with one counted row.

{#claims-body}

## Check, at least {#check}

1. **Through the generated commands in a sandbox project,** with the dev rmx on the clone's
   `src`.
   - Main, subagent and teammate envelopes: deny, gate, once, post-fallback context, the
     prefilter miss.
   - Does a failure ever block a tool call, or exit 2 (bug-308)?
   - Is every failure counted in `hook_failures.jsonl` and said at SessionStart?
2. **Does the prefilter under-match or over-match a real envelope?** Include JSON escaping in
   commands, multi-line commands, `git -C`, `cd X &&`, `--root`, `REFMATRIX_ROOT=`. Check the
   mover parse against bug-318's milestone filter (trap 21).
3. **Once:** the key (session, agent, unit, sha), the reset after a compaction marker, and
   parallel hooks.
4. **C13 (trap 17):** the counted `_write_inflight` failure surfaces under the option, and the
   four capture commands are byte-identical with the option absent.
5. **GREEN's open items:** rate each.
   - (a) `hook_failures.jsonl` is never reaped. The shell wrapper appends without the ledger
     flock, and `.hook_failures.reported.json` stores row counts.
   - (b) The SessionStart report has no budget channel.
   - (c) Write and Agent calls are judged on the envelope's `cwd`.
6. **Your own mutants on the `src/` change,** beyond GREEN's 30.

{#check-body}

## Rules {#rules}

- Every live store is read-only to you. Use `scripts/rmx-master` read verbs and the MCP tools.
- Never `find /`, never export `REFMATRIX_ROOT`, never push.
- Run tests only through `/Users/tholley/claude_tools/refmatrix/scripts/lane-local.sh` (six
  slots) on a committed sha. Put a deadline on every wait.
- Return the report as text: a verdict (GO or DIRTY, with counts), the findings by level, and
  an OPEN.md row for each BULLSHIT, GATE and handed-off SKETCHY.

{#rules-body}
