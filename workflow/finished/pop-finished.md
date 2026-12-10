---
gmd: "0.1"
id: pop-finished
title: "POP finished items — the index of what left the plan-of-plans"
tags: [workflow, planning, pop, ledger, history]
metadata:
  node_type: index
  created: 2026-11-15
  updated: 2026-11-26
---

# POP finished items {#root}

rel: part-of -> [[plan-of-plans]]
rel: depends-on -> [[orchestration#pop-truth]]

The user, 2026-11-15: "append finished items to a pop-finished.md doc before deleting them from the POP". Since 2026-11-26 (the user, 2026-11-26: "we need a similar organization applied to the pop-finished.md - its too cluttered. Put the \"finished\" docs in a finished folder") the finished items live in this folder, one file per kind, and this file is their index. A finished row is appended whole, under a dated heading, to the file of its kind, and a line is added below, in the same commit that deletes it from the POP or its ledger. {#rule}

| kind | file | what goes there |
|---|---|---|
| questions | [[finished-questions]] (`questions.md`) | a `Q<n>` answered and applied |
| rulings, decisions | [[finished-rulings]] (`rulings.md`) | an `L<n>` or `plan-N D<n>` applied |
| work | [[finished-work]] (`work.md`) | a plan, task, queue row, bug fix or pending-status row finished |
| POP rewrites | [[finished-pop-rewrites]] (`pop-rewrites.md`) | POP wording or a section replaced |
| plans and task specs | `plans/` | a finished plan file with its `-tasks/` folder, or a finished standalone task spec, moved whole by `git mv` |
| POP and release records | `pop/<kind>/` | a finished queue, plan or standalone row, or a shipped release: its record moved whole by `git mv`, id kept (task 35.3, Q306); one `#entries` line appended at the end, `- [[<id>]] — <title>, finished <YYYY-MM-DD>` (for a release, `shipped`) |

{#kinds}

## Entries, oldest first {#entries}

- [[finished-questions#q23-q31]] — Questions answered and applied (Q23-Q31, session 070141d0)
- [[finished-questions#q32-q36]] — Questions answered and applied (Q32-Q36, freeze-triage-3)
- [[finished-questions#q37]] — Question answered and applied (Q37)
- [[finished-pop-rewrites#pop-header-2026-11-15]] — POP header wording replaced on 2026-11-15
- [[finished-work#plans-finished-2026-11-15]] — Plans finished: rows removed from `#plans`
- [[finished-pop-rewrites#plans-replaced-2026-11-15]] — `#plans` intro and rows replaced by the 2026-11-15 rewrite
- [[finished-pop-rewrites#freeze-2026-11-15]] — Freeze list as it stood before the rewrite
- [[finished-pop-rewrites#sequence]] — Sequence rationale (the whole `#sequence` section)
- [[finished-pop-rewrites#status-lifecycle-2026-10]] — Status lifecycle wording replaced on 2026-11-15
- [[finished-work#finished-compiled-2026-11-15]] — Finished work the POP never recorded (compiled 2026-11-15)
- [[finished-pop-rewrites#archive-2026-11-15]] — Bookkeeping done: POP rewrite and archive (2026-11-15)
- [[finished-work#pending-status-applied-2026-11-15]] — Pending-status rows applied by the bookkeeping pass (2026-11-15)
- [[finished-work#pending-status-lead-2026-11-15]] — Pending status applied by the lead (2026-11-15)
- [[finished-questions#q39]] — Question withdrawn (Q39)
- [[finished-work#r1-1-withdrawn]] — Withdrawn queue note (R1.1 contingency, L140)
- [[finished-questions#q38-q41]] — Questions answered and applied (Q38, Q40, Q41)
- [[finished-questions#q42]] — Question answered and applied (Q42)
- [[finished-questions#q43-q44]] — Questions answered and applied (Q43, Q44)
- [[finished-questions#q45]] — Question answered and applied (Q45)
- [[finished-questions#q46]] — Question answered and applied (Q46)
- [[finished-questions#q47]] — Question answered and applied (Q47)
- [[finished-questions#q48]] — Question answered and applied (Q48)
- [[finished-questions#q49]] — Question answered and applied (Q49)
- [[finished-questions#q50]] — Question answered and applied (Q50)
- [[finished-questions#q51]] — Question answered and applied (Q51)
- [[finished-questions#q52]] — Question answered and applied (Q52)
- [[finished-questions#q53]] — Question answered and applied (Q53)
- [[finished-work#plan-6-finished-2026-11-18]] — Plan finished: plan-6 (2026-11-18)
- [[finished-work#queue-finished-2026-11-19]] — Queue rows finished on 2026-11-19, as they stood
- [[finished-work#queue-finished-2026-11-24]] — Queue rows finished on 2026-11-24, as they stood
- [[finished-work#queue-finished-2026-11-30]] — Queue rows finished on 2026-11-30 (L398: bugs-only rows), as they stood
- [[finished-pop-rewrites#l231-bookkeeping-2026-11-24]] — POP bookkeeping by L231, 2026-11-24
- [[finished-work#c1-finished-2026-11-24]] — Queue row finished: C1
- [[finished-work#task-cah-finished-2026-11-24]] — Standalone task finished: compaction as a handoff
- [[finished-work#bugs-300-302-finished-2026-11-24]] — Bug fixes finished: bug-300, bug-301, bug-302
- [[finished-rulings#l206-finished-2026-11-24]] — Ruling finished: L206, the indexer stagger
- [[finished-work#pending-plan31-applied-2026-11-24]] — Pending-status row applied: plan-31
- [[finished-questions#q54-q65]] — Questions answered and applied (Q54-Q65)
- [[finished-pop-rewrites#queue-replaced-l226]] — Queue and release rows replaced by the L226 rewrite, as they stood
- [[finished-pop-rewrites#wording-replaced-l231]] — Wording replaced by L231 (3)
- [[finished-work#queue-finished-2026-11-25]] — Queue rows finished on 2026-11-25, as they stood
- [[finished-work#queue-finished-2026-12-06]] — Queue rows finished on 2026-12-06: 1f (feedback class map, 26.10) and 1p (0904-CF1), shipped in 0.91.0
- [[finished-work#queue-finished-2026-12-06b]] — Queue rows archived on 2026-12-06, second pass: 1g and 1n (shipped in 0.91.0), 1y (measurement done), 5 (plan-24 revision approved); 1u-1x folded into plan-34 (L498)
- [[finished-pop-rewrites#release-plan-pre-mod]] — Release plan replaced by L510 (2026-12-06): the shipped rows R0, 0.86.0-0.88.0 and R2, and the pre-mod grouping R1, R3-R8, as they stood
- [[finished-work#plan-13-retired-2026-12-06]] — Plan retired: plan-13, the cross-partition sweep (L512)
- [[finished-work#release-0920-deployed]] — Release 0.92.0 deployed (2026-12-06): its release-plan row, as it stood
- [[finished-work#release-0930-deployed]] — Release 0.93.0 deployed (2026-12-07): its release-plan row, as it stood
- [[finished-work#queue-finished-2026-12-07]] — Queue row finished on 2026-12-07: 6d (the bus wake, deployed in 0.93.0, live check passed)
- [[finished-pop-rewrites#bug-groups-2026-12-01]] — The open bug groups table (L420, 2026-12-01), retired by row 6b's triage
- [[finished-work#release-0931-deployed]] — Release 0.93.1 deployed (2026-12-07): its release-plan row, as it stood
- [[pop/releases/0.94.0]] — Release 0.94.0, shipped 2026-12-09
- [[pop/releases/0.94.1]] — Release 0.94.1, shipped 2026-12-09

{#entries-list}

## Finished plans and task specs {#plans}

Moved from `workflow/plans/` on 2026-11-26 (the user: "do the plan-task org too"). A plan moves with its `-tasks/` folder once the POP lists it as finished; a live plan keeps its finished tasks beside the live ones. Links are by id, so they still resolve; every path mention was repointed. {#plans-rule}

- [[plan-1-deploy-runtime]] — Deploy runtime: `rmx`, daemons, and hub execute the deploy tree, and say so (3 task specs)
- [[plan-11-helix-phase2-versioned-graph]] — Helix phase 2, Option B — a versioned edge store so the graph has a past tense
- [[plan-12-open-bug-remediation]] — The six open bugs: make the cost knowable, the decay detectable, the bytes trustworthy (6 task specs)
- [[plan-14-grep-learning-measurement]] — Does funnelling grep through rmx actually teach the graph anything? Instrument it, give it an off switch, and replay the corpus against both arms (4 task specs)
- [[plan-24-mod-transport]] — Claude Code integration as a mod: real session identity, in-engine context and observation, the verb host over HTTP, the generated mod surface, distribution, `rmx mcp` retired on the Claude Code path; completed 2026-12-07 (0.92.0, 0.93.0; 10 task specs)
- [[plan-3-verbs-parity]] — Every MCP tool is a verb; CLI and MCP are adapters; parity is a test (7 task specs)
- [[plan-4-daemon-resilience]] — A read never kills the daemon; index corruption is repaired in-band; supervisors never SIGKILL a working daemon (6 task specs)
- [[plan-5-memory-bridge-complete]] — The memory bridge ingests every file, counts what it skips, survives overlap, and is tested for real (3 task specs)
- [[plan-6-deferrals-docs-benchmark]] — No stale deferrals, generated CLI docs, a committed benchmark artifact, registered mocks (5 task specs)
- [[plan-9-context-cost-telemetry]] — Context cost is measured: injected bytes per surface, and who asked (3 task specs)
- [[task-bug178-bulk-write-helper]] — Task bug-178: one bulk-write helper; no executemany reaches DuckDB
- [[task-bug179-lint-ingest-anchor-parity]] — Task bug-179: lint and ingester agree on block anchors
- [[task-bug195-cut-hook-repair]] — Task bug-195: a one-shot, backed-up repair of hook values cut by bug-193
- [[task-bug216-rule-docs-in-graph]] — Task bug-216: GMD rel: edges bind to the doc they cite — bare doc-id targets resolve doc-first, the rule docs reach the graph, and the gate checks both
- [[task-bug300-memory-body-bm25]] — Task bug-300: a memory's body is searchable by BM25, so `memory recall --fuse` fuses something
- [[task-compaction-as-handoff]] — Compaction and /clear as a handoff: PreCompact saves state and shrinks the summary to one line; SessionStart(compact|clear) points at the full recall-state file
- [[task-hook-writes-queue]] — Hook writes enqueue and return: 23.1 R11 pulled forward on an interim spool (bug-309, bug-177)
- [[task-s1-drop-sqlite-backend]] — Task S1: drop the SQLite catalog backend

{#plans-list}
