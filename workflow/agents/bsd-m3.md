---
gmd: "0.1"
id: agent-brief-bsd-m3
title: "Brief: ch-bsd M3 (G32), the m1 r2-lite confirm over the four 21.5 measurement corrections (4b57796..master)"
tags: [agent-brief, ch-bsd, plan-21, task-21.5, measurement-review, g32, m3]
metadata:
  node_type: brief
  created: 2026-11-29
---

# bsd-m3: the G32 confirm-lite {#root}

rel: implements -> [[plan-of-plans#queue]]
rel: depends-on -> [[bsd-215m1-measurements-r1]]

POP row M3 (G32, L36, L54, L128). The m1 round at `4b57796` was DIRTY 13 (2 BULLSHIT, 6 SKETCHY,
5 MEH). Its corrections landed after the audited range and no confirm followed (L36). 25.2's
R0 replay and 21.5 phase M (row 15) wait on this confirm being clean. This is one
**confirm-lite**, read-only: did each m1 finding close as its correction claims, and did the
later edits to these four files introduce anything with a live consequence? It is the M lane,
so it builds nothing and touches no `src/`.
{#lead}

## The range {#range}

- From `4b57796` to master `0d49675c`, over the four measurement files:
  - `workflow/measurements/task-21.5-r12-pilot-2026-11-13.md`;
  - `workflow/measurements/task-21.5-relation-gaps-2026-11-13.md`;
  - `workflow/measurements/task-21.5-term-clique-2026-11-13.md`;
  - `workflow/measurements/task-21.5-usage-weight-2026-11-13.md`.
- The commits on them: `758bca15` and `dd039090` (bug-216), `36f02514` (the m1 fold), `8db3497c`
  and `3ddba556` (the paraphrases), and `ee7c8ecf` (the R12 pilot labels recovered).
- The m1 report: `workflow/bullshit/2026-11-13-1230-215-measurements-4b57796.md`
  (`bsd-215m1-measurements-r1`), with its 13 findings B1, B2 and the S and M rows.
- Work in a read-only clone: `/Volumes/littlebig/refmatrix-bsd-m3`, branch `bsd-m3`, at
  `0d49675c`. You write nothing to it except scratch files, and you never commit.

{#range-body}

## Where to look first {#focus}

- **For each of the 13 m1 findings:** is it closed, and by which edit? Re-derive the number the
  correction states, from the committed fixtures or the archived inputs the file names. Copies
  only, never a live store. Where an input is no longer on disk, say so; never assume.
- **B1:** the GMD `rel:` bare-id binding. It was re-diagnosed by bug-216 rev 2 and fixed in
  bug-216's build. Does the measurement text now say what the product does at master?
- **B2:** the placebo. `4b57796`'s addendum says "s_t separates from neither control nor
  placebo". Does the file's verdict follow from its numbers?
- **`ee7c8ecf`:** the R12 pilot labels recovered (201 pairs). Do the file's claims about the
  recovered set match the committed hashed fixture and manifest?
- **Anything row 15 (21.5 phase M) or 25.2's R0 will read as an input:** a band, a count or a
  verdict that is still wrong.

{#focus-body}

## Rules and report {#rules}

- Every live store is read-only to you. For lookups, use
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb> …` (read verbs) or the
  read-only refmatrix MCP tools. Never run `find /`, and never export `REFMATRIX_ROOT`. Raw
  prompts never go into any file you return (`feedback_no_raw_prompts_in_public_repo`). Quote
  counts and ids only.
- No test lane is needed. If you must run a script, run it on copies, under
  `/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python`, in your scratch dir.
- Orient first, and name what you found:
  - `rmx-master memory recall "21.5 measurement m1 placebo rel gap"`;
  - the bug-216 and bug-219 rows in `workflow/bug_registry.md`.
- **Box: 60 minutes.** Return the report as text, in the ch-bsd form:
  - the verdict;
  - each m1 finding as closed or open, with its evidence;
  - new findings by severity, with the SA question, and prior, reach and class for each
    BULLSHIT and GATE;
  - the OPEN rows to add.

  The lead persists the report.

{#rules-body}
