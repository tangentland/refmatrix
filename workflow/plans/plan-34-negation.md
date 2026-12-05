---
gmd: "0.1"
id: plan-34-negation
title: "Plan 34: negation with teeth: forgetting that persists, retraction, and contradictions resolved, at near-zero token cost"
tags: [plan, memory, negation, forget, contradiction, supersede, token-budget]
metadata:
  node_type: plan
  status: drafting
  created: 2026-12-05
---

# Plan 34: negation {#root}

rel: derives-from -> [[ledger-rulings#rulings]]

> L483 · POP row 1z · drafting; questions Q224-Q226 open. The lead writes the plan (L391);
> ch-architect specs its tasks once the questions are answered.

## Why {#why}

Three ways to say "no" exist in rmx, and none holds (measured 2026-12-05 unless dated):

| Kind | Today | Gap |
|---|---|---|
| Forget | `rmx memory forget` deletes the store row only (`Store.forget_memory`, `store.py:2893`) | the `.md` file stays; the next bridge run (every session start and save-state) re-ingests it, file unchanged (scratch-store probe) |
| Supersede | push channels deliver the live successor (bug-325, `supersede.py`) | pull calls (`rmx context`, `memory get`, MCP recall) return the superseded memory with no mark |
| Contradict | `contradicts` edges are stored and only counted by `brief.contradicted` | delivery never reads them: both sides of an unresolved pair reach the agent as equal truths |
| Retract | none | a memory cannot say "X is false" and have X held back |

## Goals {#goals}

- **G1 Forget persists.** A forget removes the memory from every layer: the file, its store
  rows, vectors, edges, blocks, and the derived surfaces (`MEMORY.md`, the PRIMER, STM rings,
  save-states). A content-free tombstone (id, content hash, date, reason) stops every path that
  could re-add it: the bridge, sync, reingest, import, log replay. Inbound `rel:` edges follow
  `MEMORY-RULES.md` `#forget`. {#g1}
- **G2 Retraction suppresses.** A retracted memory is held back on every channel; a pull by
  name returns it with one line naming the retraction. {#g2}
- **G3 Contradictions resolve.** An unresolved `contradicts` pair is never delivered as two
  silent truths; resolution is asked for at save-state or by the curator, not per prompt. {#g3}
- **G4 Token cost near zero.** Suppression adds nothing; a flag is one line (target: 15
  tokens or fewer); a tombstone's text is never injected. Measured on the logged product path,
  as bug-325 was. {#g4}

## Constraints {#constraints}

- Decay still never removes (`feedback_decay_never_loses_knowledge`); an explicit forget is
  the audited removal path that rule names. Every removal is counted and printed, never silent.
- Forget and retract are verbs first (CLI and MCP adapt them); subagents stay read-only.

## Questions {#questions}

Q224 (what a forget keeps), Q225 (how a retraction is written), Q226 (what delivery does
with an unresolved contradiction), in [[ledger-questions#questions-table]].
