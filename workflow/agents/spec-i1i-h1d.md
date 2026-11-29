---
gmd: "0.1"
id: agent-brief-spec-i1i-h1d
title: "Brief: spec-i1i-h1d, one-page task specs for I1.i (the context-effectiveness review) and H1.d (the first stack packs), P lane"
tags: [agent-brief, plan-32, i1, i1i, h1, h1d, spec, p-lane]
metadata:
  node_type: brief
  created: 2026-11-29
---

# spec-i1i-h1d: two one-page specs {#root}

rel: implements -> [[plan-32-retriage-2026-11-24#i1-tasks]]
rel: implements -> [[plan-32-retriage-2026-11-24#h1-tasks]]

L232 says the five queue items after the one in flight always hold an approved spec. In group A,
I1.v is in flight. Next come I1.g, I1.f and H1.c2/H1.c3, which are approved. I1.i and H1.d have
no spec. Write both, each **one page** and just in time (L165), on the P lane: no tests and no
code. The lead approves them, or brings the questions to the user.
{#lead}

## Where {#where}

- Write in the dev tree's paths, but **in your own clone**:
  `/Volumes/littlebig/refmatrix-spec-i1i-h1d`, branch `spec-i1i-h1d`, base `1a5c975a`. Commit
  there only. The lead merges.
- The two files:
  - `workflow/plans/plan-32-tasks/task-I1.i-context-review.md`;
  - `workflow/plans/plan-32-tasks/task-H1.d-first-packs.md`.

  Both are GMD, in the form of the other plan-32 task specs (frontmatter `gmd: "0.1"`, id, title,
  tags, `metadata.status: drafting`, `{#anchor}` on every heading, `rel:` edges for every
  citation). Lint each with `python3 tools/gmd/lint.py <file>` (zero errors).

{#where-body}

## Read first {#read}

- The POP rows I1.i and H1.d in `workflow/plan-of-plans.md` (`#queue`), with every ruling they
  cite.
- `docs/adr/0007-instruction-architecture.md`: `#composition`, `#distribution`, `#always-on`,
  and the context-review sections.
- `workflow/plans/plan-32-tasks/retriage-2026-11-24.md`: `#i1-tasks` and `#h1-tasks`.
- The neighbour specs, for form and for the contracts these build on:
  - `task-I1.e-first-checks.md` (I1.i's two checks run on I1.e's runner, Q81 = a);
  - `task-I1.b2-marker-and-ledger.md` (the instruction ledger I1.i reads);
  - `task-H1.b-stack-neutral-cores.md` and `task-H1.c-composition-and-detection.md` (the pack
    format, `detect:`, the slot contract and the practice parameters H1.d's packs supply).
- `workflow/plans/task-U1-use-observations.md` (U1's `recall-events.jsonl` fields, which I1.i
  reads).
- The rulings, in `workflow/ledgers/rulings.md`: L224, L225, L228, L229, L249, L337; and the
  questions in `workflow/ledgers/questions.md`: Q63, Q81.

{#read-body}

## What each spec holds {#shape}

On one page: why; the requirements (R-numbered, each traced to a ruling or to an ADR anchor);
the acceptance criteria (each through an entry point: a CLI, MCP or verb call, or an
install/compose run); the mutation rows on the `src/` change; the files; the size (small or
large, by the ORCHESTRATION rule); its waits; and an **open-questions** section. Any decision a
ruling has not made goes there as a lettered option with your recommendation first. Never decide
it in the text.

- **I1.i:**
  - the read-only verb `rmx review context`, with its CLI and MCP adapters (verb first, parity
    tested);
  - what it reads: the instruction ledger, the recall events, the roster bands, the PRIMER read,
    the always-on bytes, and the active practice with its amendments;
  - `workflow/context-reviews.md` and its row skeleton;
  - the SessionStart review-due line;
  - the two checks as units on I1.e's runner.

  Its first run is I1.h's before-reading. A low PRIMER reading opens an improvement task; it
  never cuts (L224).
- **H1.d:**
  - the packs `python`, `shell`, `postgres`, and `node` with `node-express`, in that order
    (L228);
  - each pack's `detect:`, its cells, and the practice parameters it supplies (python first,
    L229);
  - the stack-term guard's must-fail case per pack.

  Small each.

{#shape-body}

## Hard rules {#hard-rules}

- You are read-only against every live refmatrix store. For lookups, use
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb> …` (read verbs) or the
  read-only refmatrix MCP tools. Never run `find /`, and never export `REFMATRIX_ROOT`. Run no
  tests.
- Orient first, and name what you found:
  - `rmx-master memory recall "context review instruction ledger PRIMER"`;
  - `rmx-master memory recall "stack pack detect python shell postgres node"`;
  - a `workflow/bug_registry.md` search on `generated-config`.
- **Box: 75 minutes.** Return a short report as text: the head sha, each spec's size and waits,
  and the open questions with your recommendations.

{#hard-rules-body}
