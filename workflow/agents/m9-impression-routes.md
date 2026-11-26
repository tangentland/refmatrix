---
gmd: "0.1"
id: agent-brief-m9-impression-routes
title: "Brief: M9, classify ch-bsd impressions by self-audit question and replay three routes on M7's misses (Q95 = a, L264)"
tags: [agent-brief, measurement, m-lane, ch-bsd, impressions, reachability]
metadata:
  node_type: brief
  created: 2026-11-25
---

# M9: make ch-bsd impressions reachable {#root}

rel: implements -> [[plan-of-plans#questions]]
rel: derives-from -> [[exploration-prior-knowledge]]
rel: depends-on -> [[self-audit#questions]]

**Why.** The user (Q95 = a): impressions should reach authors. M7 found they do not: the
`MEMORY.md` renderer folds all 84 into one line, recall on a brief's task wording finds 3 of 13
retrieval-miss priors, and no impression links to the code it was found in. {#why}

## Part A: the class map (feeds R3, the index lines) {#part-a}

For each of the 84 impression files under
`~/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory/impressions/` (a ledger bundle
counts once, by its dominant class, and lists its bullets' classes too), assign the self-audit
question it would have answered (`workflow/SELF_AUDIT.md` `#questions`: SA-1 … SA-8), or
`other` with a two-word label. Rank within each class by how often reports cite the impression
(`grep -c` of its id and `imp-` anchors across `workflow/bullshit/*.md`). Output
`workflow/measurements/impression-routes-2026-11-25/classes.jsonl`
(`{id, class, ledger_bullet_classes?, citations, title}`) and, per class, the top five ids. The
lead writes the tags into the memory files; you write nothing in the memory dir.

## Part B: replay the routes on M7's misses {#part-b}

On the 13 agreed retrieval misses and the 7 agreed salience misses of
[[exploration-prior-knowledge]] (`labels-a.jsonl`, `labels-b.jsonl`, agreed rows only):

- **R1 file-keyed:** would a `found-in` edge from the prior impression to the files named in its
  originating report have matched a file the author's brief named (or the branch's diff
  touched)?
- **R2 class-keyed:** would injecting the titles of the impressions in the classes that matter for
  the author's role (implementer: SA-2, SA-3, SA-7; test engineer: SA-1, SA-6; architect: SA-8,
  SA-3; take the role from the report) have included the prior?
- **R3 index:** would ~8 class lines with the top five per class (from Part A, built only from
  impressions dated before each finding's base) have named the prior?

Report reach per route (counts with Wilson intervals, and the union), the bytes each route would
inject at agent start, and which misses no route reaches. Pre-register the bands (which route is
worth building) before computing. Non-impression priors (bug rows, CLAUDE.md, memories) are
reported separately: R1 applies to bug rows through their `File(s)` column.

## Rules {#rules}

As M4 and M7 ([[agent-brief-m7-prior-knowledge#rules]]): read-only, copies only, nothing raw in
the repo (ids, counts, titles of impressions are repo-safe), never the dev tree, never push. Work
in `/Volumes/littlebig/refmatrix-m4` on a branch `m9-impression-routes` from the dev tree's
`master`. Write `docs/architecture/explorations/impression-routes.md`. Report the
pre-registration sha, the final sha, Part A's per-class counts and top five, and one line per
route.
