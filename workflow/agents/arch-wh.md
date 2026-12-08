---
gmd: "0.1"
id: agent-brief-arch-wh
title: "Brief: arch-wh (ch-architect): the specs for row wh's bug-site.py, 36.9 and 36.10"
tags: [agent-brief, spec, 0.94.0, plan-36]
metadata:
  node_type: brief
  created: 2026-12-08
---

# arch-wh: three specs {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-wh, `ch-architect`. **Kind of work:** three task specs, in this order, each with
its RED test list; no `src/`, no test. First read `.claude/skills/spec-lessons/SKILL.md`,
`self-audit` and `ch-architect-local`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-wh`, branch `arch-wh`, base master (the
  dispatch names the sha). No lane run.
- **(1) Row wh, 0.94.0: `workflow/plans/task-wh-bug-site.md`.** `scripts/bug-site.py
  <path>:<line>` prints a whole registry site: `<sha>:<path>:<line> (<qualname>)`, the L1
  literal (the shortest unique run of 1-3 lines in the qualname's body, else the file; the run
  grows around the site, not only down; `locator: ambiguous (<n>)` past 3 lines) and, for Python,
  the L2 structural address; the tidy refuses a new row with no site and proves each line text
  and `pattern:` at its sha; a sweep lists open rows whose literal matches nothing at HEAD as
  L577 withdraw candidates (an L2 hit there reads "changed, candidate", never a located site);
  `introduced by <sha>` becomes a `[[commit:<sha>]]` edge through 35.0's namespaced targets, so
  this task builds after 35.0 merges; site edges wait for 36.9 (L592). Write L1 and L2 so 36.9
  moves them into the engine as the one re-find (ADR 0009 S3), not a copy.
- **(2) 36.9: `workflow/plans/plan-36-context-exposure-tasks/task-36.9-typed-scopes.md`.** Plan
  36's row 36.9 and ADR 0009 `#amend-scope` S1-S8: the topic list, its reader, lint and nodes;
  `[[code:<path>::<qualname>]]` under every verb (a qualname by its leaf and the def's line,
  ambiguous names counted); the one recorder; the fp per type; the MEMORY-RULES text the lead
  applies at its merge.
- **(3) 36.10: `.../task-36.10-code-rel-block.md`.** Plan 36's row 36.10 and S10 Q7 as L588
  answered it (the compact block, its place, ingest from Python and shell comments, the gate,
  drift by git blame).
- **Read:** the rulings L578-L592 (grep their rows in `workflow/ledgers/rulings.md`); ADR 0009
  `#amend-scope`; `locator-forms-2026-12-07#for-bug-site`; 35.0's spec on namespaced targets;
  `.claude/rules/bug-registry.md`; `scripts/bug-registry-tidy.py`; plan 36's rows.
- **Artifact:** the three specs, `metadata.status: drafting`, committed on your branch; each
  ends with its questions for the lead or the user, options and your pick. Report as text by
  SendMessage after each spec, so the lead reviews (1) first.
- **Ask (L562):** where the sources are silent or disagree, ask the lead with options and your
  pick; go on with what the answer does not change.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; lookups via `scripts/rmx-master`. Token-conservative: targeted
  reads, tallies on screen.
- **Orient first:** a recall on bug sites and typed scopes (`--k 5`); name what you found.
- **Time box:** as the limits say; near one, ask the lead (L558).

limits: tool_calls=500 commits=12 lane_runs=1 active_min=240

## Amendments {#amendments}
- **A1 (ask: gap ×9 and scope; spec 1 `task-wh-bug-site.md` at `be573beb`, reviewed by the lead):**
  Q1-Q9 each (a), as picked. The spec is approved at the merge (the lead sets its status and
  adds the POP line then; arch-wh never touches the POP). Build order unchanged: after 35.0
  merges (D6 needs 0.2). The two hand-written sites cut at an inner `"` are the lead's
  (bug-659's literal among them): the sweep's "unprovable at their sha" count names them, and the
  lead rewrites them with `bug-site.py` once it lands.
- **A2 (asks on 36.9 `569f77b1` and 36.10 `40596fee`; the lead):** 36.9 Q1 (a): Family `other`
  takes no mechanism scope. Q3 (a): `%22` and `%25` inside a value, decoded by `pool_sites`;
  35.0's attribute grammar stays as built (green-350 is building it now). The recorder prints
  spaces, and the spec names ADR 0009 S7's comma example as a doc fix the lead makes at the
  merge. Q4 (a), Q5 (a). **Q2 goes to the user** (it changes MEMORY-RULES and 35.0 D1's
  "memory files stay 0.1"); fold the rest and leave Q2's answer open. 36.10 Q1-Q5 each (a); its
  upstream lint commit follows 35.4's `--json` in D6's order. The POP lines stay the lead's at
  the merge (A1). The lead's whole-spec review of 36.9 and 36.10 follows as A3.
