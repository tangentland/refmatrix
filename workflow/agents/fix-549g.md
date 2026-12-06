---
gmd: "0.1"
id: agent-brief-fix-549g
title: "Brief: fix-549g (ch-builder, Sonnet): the bug-fix group bug-549, bug-550, bug-551 (context's direction labels, a non-code hit's file, a section's inbound edges), before 24.6's RED"
tags: [agent-brief, bug-fix, context, plan-24]
metadata:
  node_type: brief
  created: 2026-12-05
---

# fix-549g: three renderer rows, one area {#root}

rel: implements -> [[task-24.6-context-and-observation#bug-group]]

You are fix-549g, `ch-builder`. **Kind: bug-fix group** (adjacent rows, one code area, no major
finding): one agent, **no red run** (L413-L415). The registry rows are the evidence. 24.6's
revision makes these three a prerequisite of its RED (`task-24.6-context-and-observation.md`
`#rev-bugs`, `#bug-group`). Your summary declares `kind: bug fix` on a line of its own. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-fix-549g`, branch `fix-549g`, base master (the
  dispatch names the sha). Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** bug-549, bug-550, bug-551 in `workflow/bug_registry.md`; 24.6 `#rev-bugs` and R10
  (the S form reads the same direction table and location helper);
  `workflow/measurements/relational-context-form-2026-12.md` `#defects` (D1-D3, how they were
  seen); `src/refmatrix/context.py` (`LINKAGE_LABELS` near `:40`, `_concept_rows` near
  `:1199`, `_entity_anchored_rows`, `_single_location` near `:1502`); the PRIMER renderer.
- **Fix the class:** (1) one direction table keyed by (anchor kind, linkage) that every label
  reads, so `CALLS` lists what the anchor calls and `CALLED BY` what calls it for a concept
  anchor as for an entity anchor, and the PRIMER's `calls:` / `called_by:` counts read the same
  way; (2) a non-code content hit prints its path, and its line when known; (3) a section
  anchor (`doc#anchor`) reads its inbound typed edges on the entity side too, so
  `plan-of-plans#queue`'s `implements` / `depends-on` rows come back. No other change.
- **Tests (the lead names them):** in `tests/test_context.py` (extend it; parametrize the
  variants), through `build_context` / `rmx context` on a throwaway store under a short
  `mkdtemp()` root: a function with 2 callers and 1 callee rendered from its concept anchor and
  from its entity anchor (labels agree); a markdown content hit with its `path:line`; a GMD
  doc whose section is the target of `rel: implements` from a second doc, anchored as
  `doc#section`, lists that inbound edge. The PRIMER's direction in its existing test file
  (find it with `rg -n "primer" tests/`). Run them once at your committed sha on the local lane.
- **Artifact:** branch commits; registry rows bug-549..551 updated (`Fix` cell names your sha,
  status stays `open` until the lead merges); `workflow/implementation_summaries/fix-549g.md`
  (what changed, each row's test and tally, the self-audit answers). Report as text.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; caller lists from `rg -n` (bug-526); a test reads no live store.
- **Orient first:** a memory recall on the context renderer and its labels; context lookups on
  `_concept_rows`, `_single_location`, `LINKAGE_LABELS`; a registry search on the
  `retrieval-ranking` family; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=300 commits=12 lane_runs=6 active_min=120

## Amendments {#amendments}
