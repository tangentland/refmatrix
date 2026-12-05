---
gmd: "0.1"
id: plan-34-negation
title: "Plan 34: negation with teeth: forget, retract and supersede move to a history only searched on purpose, at near-zero token cost"
tags: [plan, memory, negation, forget, contradiction, supersede, history, token-budget]
metadata:
  node_type: plan
  status: drafting
  created: 2026-12-05
---

# Plan 34: negation {#root}

rel: derives-from -> [[ledger-rulings#rulings]]

> L483, L484 · POP row 1z · drafting: the goals are the user's (L484); ch-architect specs the
> tasks next. The lead writes the plan (L391).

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

The memory dir sits in `~/.claude`'s git repo, but its last commit is 2026-09-06 with 765
uncommitted changes, so git is no history for it today.

## Goals {#goals}

- **G1 Forget persists.** A forget removes the memory from every layer: the file, its store
  rows, vectors, edges, blocks, and the derived surfaces (`MEMORY.md`, the PRIMER, STM rings,
  save-states). The file moves to history (G5), and its content-free history entry (id,
  content hash, date, reason) stops every path that could re-add it: the bridge, sync,
  reingest, import, log replay. Inbound `rel:` edges follow `MEMORY-RULES.md` `#forget`. {#g1}
- **G2 Retraction suppresses.** A retracted memory is held back on every channel and its file
  moves to history; a pull by name returns it with one line naming the retraction. {#g2}
- **G3 Contradictions resolve.** An unresolved `contradicts` pair is never delivered as two
  silent truths: the newer side is delivered with one line naming the other, and resolution
  is asked for at save-state or by the curator, not per prompt. {#g3}
- **G4 Token cost near zero.** Suppression adds nothing; a flag is one line (target: 15
  tokens or fewer); a history entry's text is never injected. Measured on the logged product
  path, as bug-325 was. {#g4}
- **G5 History is only searched on purpose.** Forgotten, retracted and superseded memories
  and folded amendments move to an archive outside every read path and are recorded in a
  history index. Only an explicit history verb or flag searches it; push channels, default
  recall, `rmx context` and every index never return it. {#g5}
- **G6 Amendments fold.** The curator folds each amendment into the memory it amends and
  pushes the amending file to history, so no `amended by:` line is delivered. {#g6}
- **G7 Supersede takes the same path.** A superseded memory moves to history; its successor
  stands alone (L484 interpretation, to confirm). {#g7}

## Constraints {#constraints}

- Decay never removes (`feedback_decay_never_loses_knowledge`); this plan's removal path is
  the audited one that rule allows, triggered only by an explicit forget, retract, supersede
  or fold. Every move to history is counted and printed.
- Every removal is a verb first (CLI and MCP adapt it); subagents stay read-only.
