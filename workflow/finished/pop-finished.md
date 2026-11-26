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

{#entries-list}
