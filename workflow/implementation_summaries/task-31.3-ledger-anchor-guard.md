---
gmd: "0.1"
id: impl-task-31-3-ledger-anchor-guard
title: "Task 31.3: the ledger anchor guard (a third lint-gate step) and one gate-tree helper"
tags: [implementation-summary, plan-31, task-31.3, lint, ledger, gmd, bug-242, bug-344]
metadata:
  node_type: implementation-summary
  status: red
  created: 2026-11-29
---

# Task 31.3: the ledger anchor guard {#root}

rel: implements -> [[task-31.3-ledger-anchor-guard]]
rel: depends-on -> [[agent-brief-build-313]]

Small path (L295 (1)): one agent, build-313, wrote the tests and then the fix. Clone
`/Volumes/littlebig/refmatrix-build-313`, branch `task-31.3-ledger-anchor-guard`, base
`09f8ff2b`. {#lead}

## AC-11: the precondition, recorded before GREEN {#ac-11}

The lead's `plan-31 D7` edit (the 15 ids of [[task-31.3-ledger-anchor-guard#d7-ids]]) was
applied on 2026-11-15 (the POP and [[task-31.3-ledger-anchor-guard#r5-done]]). The six edited
ledgers' `updated:` read 2026-11-15 (`2026_10_07`, `2026_10_15_16`, `2026_11_09`,
`2026_11_09b`) and 2026-11-25 (`2026_10_06`, `2026_10_14`, edited again by the B1 F7 fold). All
15 ids are present, each in its own ledger; none was in `workflow/bullshit/IMPRESSION_ANCHORS.md`
at base (bug-344). {#ac-11-edit}

The census at base `09f8ff2b`, 2026-11-29, read-only over the memory dir
(`python3 -I workflow/measurements/task-31.3-ledger-census/ledger_census.py <memdir>/impressions
workflow/bullshit/IMPRESSIONS.md`; full output in
`workflow/review-output/task-31.3/census-base-09f8ff2b.log`). The ledger lines: {#ac-11-census}

```
impression_bsd_ledger_2026_09_14_16.md: dated=22 ok=22 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_09_20.md: dated=8 ok=8 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_10_01.md: dated=15 ok=15 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_10_06.md: dated=13 ok=13 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_10_07.md: dated=23 ok=23 none=0 multi=0 not_at_end=0 other_bullets=9 bad=[]
impression_bsd_ledger_2026_10_14.md: dated=56 ok=56 none=0 multi=0 not_at_end=0 other_bullets=10 bad=[]
impression_bsd_ledger_2026_10_15_16.md: dated=26 ok=26 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_10_19.md: dated=14 ok=14 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_10_20.md: dated=6 ok=6 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_09.md: dated=10 ok=10 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_09b.md: dated=7 ok=7 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_09c.md: dated=2 ok=2 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_09d.md: dated=3 ok=3 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_09e.md: dated=16 ok=16 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_10.md: dated=28 ok=28 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_11_13.md: dated=16 ok=16 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_14_15.md: dated=37 ok=37 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
IMPRESSIONS.md: dated=30 ok=30 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
TOTAL dated=332 ok=332 none=0 multi=0 not_at_end=0 other=29
```

`none=0` on every ledger: 18 ledger docs (17 archives plus the window), 332 dated bullets, all
332 ending in exactly one `{#id}`, the count align-row5 read at `6aae8a2a`. The 29 `other`
bullets are 19 undated top-level ledger bullets (`2026_10_07`, `2026_10_14`) and 10 in four
non-ledger impression memories, which the checker does not select. {#ac-11-reading}
