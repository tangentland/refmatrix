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
- **A3 (the lead's whole-spec review; 36.9 at `569f77b1`, 36.10 at `40596fee`):** fold each, or
  answer why not. **36.9:** (1) `needs-0.2` for `commit:`/`code:` in a 0.1 doc amends 35.0 D1's
  one exception and SPEC §2: census the 0.1 docs in scope and the memory dir for either form
  outside code spans at the base, and say what each hit becomes (G1 stays green). (2) An `at`
  the resolving repo lacks (a clone's sha before its merge, a rebased-away commit): one rule
  each for lint (`dangling-code` or `code-unchecked`), the bridge (unresolved, or the working
  tree) and its count. (3) `section_fp` on an anchor 35.0 D3 cannot address (B8's refusals):
  absent and counted, or which extent. (4) How unchanged docs on the live stores get
  `section_fp`: name the mechanism (the gmd pass's code hash change re-deriving every doc, or
  another), its scale over the fleet, and the deploy note; otherwise 36.3 compares against
  absent values. (5) The `scope-topics` unit on every commit: the dispatcher's budget (gmd-lint
  overran it today, 2.1 s and 7.2 s); give it a path filter (the list, unit files, a detector's
  file) and a measured bound, and say what happens over it. (6) A global memory (the hub's
  store) with a `code:` scope has no project: the recorder refuses, or the bridge counts it
  unresolved; name which. (7) If Q2 lands (a), a memory at 0.2 meets 35.0's risk 1 (a lead
  paragraph in `key: value` shape after `# Title {#root}` reads as attributes): D8's text or the
  memory lint hook names the check; D8 stays open with Q2. **36.10:** (1) `--code` scans `git
  ls-files` under its roots, never a walk (`eval/datasets/` sits untracked on disk), with one
  `git grep -l -E` prefilter for the `rel:` shapes rather than a read per file. (2) A measured
  bound for `--code` inside the gmd-lint check's budget (same overrun as 36.9 (5)), and what
  the check does over it. (3) Replace on re-ingest: name a block edge's identity (the file
  entity as owner plus a provenance the block writer stamps), so the clear removes only block
  edges (311r6-c-S1's class: a bridge clear took a hand link); C4 adds a hand link on the file
  that survives the edit. (4) Shell look-alikes: how a shell comment is found without a
  tokenizer, and heredoc bodies excluded or named. (5) Blame: any commit touching a block line
  (a reorder, a reformat) becomes its `at` and re-confirms it; state that as intended (or use
  `-w -M`), and C5 adds a reorder case. (6) A file with no shebang and no docstring: lint's
  `code-rel-place` message says what goes on line 1. (7) The `blocks` action's verb-parity row
  names its test.
- **A4 (36.9 Q2, the user, L593, Q346):** **every memory file moves to 0.2** (not only one with
  a `code:` scope). Fold into 36.9: D8's MEMORY-RULES text sets the frontmatter template to
  `gmd: "0.2"` (applied by the lead at the merge, after 0.94.0 deploys 35.0's toolkit and
  bridge); a new D for the migration: a script that bumps a memory dir to 0.2 and first lists,
  per file, every attribute the bump would create (35.0 risk 1), refusing a file until it is
  fixed, run by the lead on this project's memory dir, announced and backed up, with a RED
  test on a real memory copy; the census of every rmx memory writer (save-state, `memory add`,
  organise, compile, the curator) writing 0.2; D3's `needs-0.2` stays. A3 (36.9) item 7
  becomes the migration's refusal.
- **A5 (36.9 Q6, Q7; the lead):** Q6 (a): `migrate_memory.py` gains `--to 0.2`, one tool,
  upstream first. Q7 (a): GMD renderers that write no memory-dir file stay 0.1 (L593 names
  memory files). Record both in `#questions-lead` and commit; the lead then approves and merges
  the three specs, sets their status, adds their POP lines and the "writes 0.2" clause to 36.3's
  and 26.5's rows, fixes ADR 0009 S7's comma example, and runs the migration after 0.94.0's
  deploy.
