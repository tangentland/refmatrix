---
gmd: "0.1"
id: plan-34-negation
title: "Plan 34: negation with teeth: what is forgotten, retracted or superseded leaves every default surface, at near-zero token cost"
tags: [plan, memory, negation, forget, contradiction, supersede, token-budget]
metadata:
  node_type: plan
  status: drafting
  created: 2026-12-05
---

# Plan 34: negation {#root}

rel: derives-from -> [[ledger-rulings#rulings]]

> L483 · POP row 1z · drafting; questions Q224-Q227 open. The lead writes the plan (L391);
> ch-architect specs its tasks once the questions are answered.

## Why {#why}

Nothing rmx is told to drop actually leaves, and what stays is paid for in tokens (measured
2026-12-05 on this repo's memory dir, 499 files, 1.94 MB):

| Kind | Today | Cost |
|---|---|---|
| Forget | `rmx memory forget` deletes the store row only (`store.py:2893`) | the file stays; the next bridge run (every session start and save-state) re-adds it, file unchanged (scratch-store probe) |
| Supersede | push channels swap in the successor (bug-325, `supersede.py`); pull returns the old memory unmarked | 30 superseded files, 78 KB (4.0%), stay in the dir, the recall pool, 9 class-map lines and 5 `MEMORY.md` mentions |
| Amend | delivered with an `amended by:` line per amendment | 113 amended files; 2 to 4 such lines on each prompt's recall this session |
| Contradict | stored; only `brief.contradicted` counts them | both sides delivered as equal truths |
| Retract | none | a memory cannot say "X is false" and have X held back |
| Links | `rel:` lines are part of the delivered body | 66 KB of `rel:` lines across the dir |

The memory dir sits in `~/.claude`'s git repo, but its last commit is 2026-09-06 with 765
uncommitted changes, so git is no archive for it today.

## Principle {#principle}

**Gone means gone from every default surface.** A forgotten, retracted or superseded memory
is not in the memory dir, the recall pool, `MEMORY.md`, the class maps, the PRIMER, STM or
any injection. Nothing is delivered in its place but the live memory itself: no tombstone
text, no "superseded by" or "retracted by" line on a push. History is reached only by an
explicit history verb, and a pull by name of a gone memory answers in one line. {#gone}

## Goals {#goals}

- **G1 Removal persists.** Forget, retract and supersede share one removal path: the file
  leaves the memory dir (Q224), every store layer is purged (rows, vectors, edges, blocks,
  derived index lines), and a content-free tombstone row in the store (id, content hash,
  date, reason, successor) stops the bridge, sync, reingest, import and log replay from
  re-adding it. Tombstones are never rendered. Inbound `rel:` edges are rewritten per
  `MEMORY-RULES.md` `#forget`. Every removal is counted and printed. {#g1}
- **G2 Retraction is a removal with a reason** (Q225). {#g2}
- **G3 Contradictions cost nothing per prompt** (Q226). {#g3}
- **G4 Delivered bodies carry only content.** `rel:` lines are stripped from injected
  bodies; amendments stop costing a line per delivery (Q227). Measured on the logged product
  path before and after, as bug-325 was. {#g4}

## Constraints {#constraints}

- Decay never removes (`feedback_decay_never_loses_knowledge`); this plan's removal path is
  the audited one that rule allows, triggered only by an explicit forget, retract or
  supersede.
- Every removal is a verb first (CLI and MCP adapt it); subagents stay read-only.

## Questions {#questions}

Q224-Q227 in [[ledger-questions#questions-table]].
