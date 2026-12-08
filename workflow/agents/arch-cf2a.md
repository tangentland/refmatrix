---
gmd: "0.1"
id: agent-brief-arch-cf2a
title: "Brief: arch-cf2a (ch-architect): amend CF2's spec with 680-B1's two cases before its RED"
tags: [agent-brief, architect, 0.94.0, cf2]
metadata:
  node_type: brief
  created: 2026-12-08
---

# arch-cf2a: CF2's spec takes 680-B1's two cases {#root}

rel: implements -> [[task-cf2-generated-config-ahead-of-runtime]]
rel: derives-from -> [[bsd-680-fc495c90#b1]]

You are arch-cf2a, `ch-architect`. **Kind of work:** a spec amendment to an approved class fix
(CF2 = 0930-CF1's class fix, L545), before its RED is dispatched; no code, no lane run. Read
`.claude/skills/spec-lessons/SKILL.md` and your overlay `ch-architect-local` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-cf2a`, branch `arch-cf2a` from master
  `f91aaeee`.
- **Read:** `workflow/plans/task-cf2-generated-config-ahead-of-runtime.md` whole (its D-sections,
  its RED list, `#failure-schema`, its build order); `workflow/bullshit/bsd-680-fc495c90.md`
  `#b1` (the two cases, "For CF1's class fix"); the PATTERN file
  `workflow/bullshit/2026-12-07-pattern-generated-config-ahead-of-runtime.md`; the deployed
  surfaces 680-B1 names (`cli/admin_cmds.py` `rules_builtin`, `checks.py` `run_builtin`,
  `instructions.py` `_post_checks`, `load_checks`) at master.
- **The amendment (the ruling, from the POP row 6b cell):** CF2 takes both of 680-B1's cases:
  1. `rmx rules builtin <unknown name>` exits as "could not start" (126 or 127; you pick one and
     say why), so the check reads `could not run`, never `fail`, when the table is ahead of the
     runtime.
  2. The compile step (`install-hooks`, the instruction compile) refuses a check unit whose
     builtin the running `rmx` lacks, naming the unit and the builtin.
  Fit each into CF2's existing D-sections and failure schema (a `skew` row?) rather than a new
  mechanism; add each to the RED list with the entry point users call (the commit check through
  `rmx rules check`, the compile through `rmx install-hooks`), the state that makes it fail at
  master, and its E line. Say where 680-B1's own site fix (`template-versions` merging in the
  0.94.0 deploy step) meets these tests, if at all.
- **Artifact:** the amended spec committed on your branch (`metadata.updated`, an `{#amend-680b1}`
  note naming what changed), `./scripts/lint-gmd.sh` exit 0; a report by SendMessage to
  `team-lead`: the sections changed, the new RED rows, any question for the lead.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`. Token-conservative: targeted reads, memory recall at `--k 5`, no subagents,
  the spec edited once.
- **Orient first:** a memory recall on generated config ahead of runtime; a context lookup on
  `run_builtin` and `rules_builtin`; a registry search on the `generated-config` family. Name what
  you found in the report.
- **Ask (L562)** where your sources are silent or disagree. Near a limit, ask the lead with what
  is done, what is left, the amount and why.

limits: tool_calls=150 commits=5 lane_runs=1 active_min=90

## Amendments {#amendments}
- **A1 (2026-12-08, the lead):** the dispatch's `lane_runs=0` trips bug-548 (the deployed parser
  takes only a positive integer, and a bad line disables the agent's rules); the line below
  restates the limits with `lane_runs=1`, and the dispatch line is changed to match (an
  amendment's line alone leaves the dispatch line's problem standing). You still run no lane.

limits: tool_calls=150 commits=5 lane_runs=1 active_min=90
