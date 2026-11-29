---
gmd: "0.1"
id: agent-brief-bsd-h1c1
title: "Brief: ch-bsd r1 on task H1.c1, composition (AC-1 to AC-10), after its rebase onto I1.c"
tags: [agent-brief, ch-bsd, plan-32, h1c, composition]
metadata:
  node_type: brief
  created: 2026-11-29
---

# bsd-h1c1: one ch-bsd pass on H1.c1 {#root}

rel: implements -> [[task-H1.c-composition-and-detection]]
rel: depends-on -> [[agent-brief-red-wave-1126]]

H1.c1 is a large change on a shared path (one composition writer behind `rmx init` and
`install-hooks --apply --roster`, every shipped agent template, the compiled instruction artifacts),
so it gets its one ch-bsd pass (ORCHESTRATION `#task` step 4) now that it has merged I1.c
(`8485195d`) and its 167-file verify set is clean. {#lead}

## The range {#range}

- H1.c1's own change is `8485195d..6299c231` (`8485195d` is master with I1.c merged): 19 src
  files, +1,624 / -194 (cli, compose, hooks, init_agents, instructions, stacks and the 13 agent
  templates). Clone `/Volumes/littlebig/refmatrix-bsd-h1c1`, branch `bsd-h1c1-r1` at `6299c231`.
- Spec `workflow/plans/plan-32-tasks/task-H1.c-composition-and-detection.md`, **H1.c1 only (AC-1 to
  AC-10)**; rulings L229, L234, L241, L271, L277, L281, L287, L292, L310, L318 in
  `workflow/ledgers/rulings.md` (read the dev tree's copy).
- green-h1c1's summary `workflow/implementation_summaries/task-H1.c1-composition.md`, the merge
  `6299c231` commit body (two conflicts: `hooks._install_artifacts` and the prefilter sidecar as a
  `generated` kind; `test_hooks_reproducible._CLASS_CASES`), RED's notes, bug-338's fix
  (`3ee63d80`), and the lane logs in green-h1c1's clone (`h1c1-verify-6299c231-1/2`: 1,679 + 1,928
  passed, bug-297 only). Read the logs; spot-run at most 2.

{#range-body}

## Where to look first {#focus}

- One writer: `rmx init` and `install-hooks --apply --roster …` produce the same files (AC-10). A
  `--force` core replace without a backup is reachable only from a recorded roster (L271). Probe
  both entry points in a fresh sandbox project, and on a project that already has hand-edited
  agent files.
- The merge's sidecar resolution: `.claude/rmx-instructions.prefilter` is generated, rewritten,
  removed when stale on both the composed and uncomposed paths, and checked by the shared
  `hooks.check_sidecar` on both `--check` paths. Plant a stale sidecar and a hand edit, and confirm
  each is caught.
- The 13 agent templates: what each consumer project gets after an install or refresh. I1.d's
  fold (L329 (3)) adds `skills: [bsd-pass, self-audit]` to the ch-bsd template; say whether
  H1.c1's template change and that line will conflict.
- Every failure path is loud (CLAUDE.md `#no-silent-failures`); an install that cannot write a file
  never reports success.

{#focus-body}

## Rules and report {#rules}

- Lane runs only on AC power (`pmset -g batt`); group A, at most 2 runs at a time,
  `--timeout=900`.
- Probes in a throwaway sandbox under `/private/tmp/claude-501/`, never a live store. Never run
  `find /`; never export `REFMATRIX_ROOT`.
- Box: 75 minutes. Return the report as text in the ch-bsd form (verdict, findings by severity
  with SA questions and prior/reach/class for BULLSHIT and GATE, the OPEN rows to add); the lead
  persists it.

{#rules-body}
