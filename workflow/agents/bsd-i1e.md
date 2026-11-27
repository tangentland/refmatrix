---
gmd: "0.1"
id: agent-brief-bsd-i1e
title: "Brief: ch-bsd r1 on task I1.e, the first checks (T4), before its rebase and merge"
tags: [agent-brief, ch-bsd, plan-32, i1e, checks]
metadata:
  node_type: brief
  created: 2026-11-27
---

# bsd-i1e: one ch-bsd pass on I1.e {#root}

rel: implements -> [[task-I1.e-first-checks]]
rel: depends-on -> [[agent-brief-red-i1e]]

I1.e is a large change on a shared path (generated git hooks, the PostToolUse dispatcher, a new
check runner), so it gets its one ch-bsd pass (ORCHESTRATION `#task` step 4) before it rebases
onto I1.c and I1.d. {#lead}

## The range {#range}

- Base: master `7446afae` (the merge base). Head: green-i1e's `a7e2bca5` (tested sha `11d11cf0`;
  `a7e2bca5` adds only the summary). Clone `/Volumes/littlebig/refmatrix-bsd-i1e`, branch
  `bsd-i1e-r1`.
- Spec `workflow/plans/plan-32-tasks/task-I1.e-first-checks.md`; rulings L248, L249, L304, L306,
  L307, L314, L318, L319 in `workflow/ledgers/rulings.md` (read the dev tree's copy).
- GREEN's summary `workflow/implementation_summaries/task-I1.e-first-checks.md`, the AC-9 record
  `workflow/measurements/instruction-check-replay.md`, RED's notes
  `workflow/review-output/i1e-red-notes.md`, and the mutant logs `i1e-green-mut*`, `i1e-l314-mut`,
  `i1e-l319-mut-*`, `i1e-m10table-mut` in both clones. Read the logs; spot-run at most 2.

{#range-body}

## Where to look first {#focus}

- The commit-msg hook stops real commits once window 2 installs it: probe it in a throwaway git
  repo through `rmx install-hooks --apply --instructions` (staged, `-a`, amend, merge `--no-ff`,
  a release version line), with `rmx` off PATH, with a check that times out, with a held writer.
- The PostToolUse leg judges HEAD after a `git commit` / `git merge` call in a clone without the
  hook; the matcher (L319) and its cost.
- `rmx rules check` with no `.refmatrix` (L306: says so on stderr), `rmx rules builtin` as 29.1's
  contract (L296 (6)).
- The seven builtins against real history: the replay's counts and the three window-2 items
  (seen-failing, self-audit-section, gmd-lint) — is each a real miss or a check defect?
- Every failure path is loud (CLAUDE.md `#no-silent-failures`): a check that cannot run never
  passes a commit.

{#focus-body}

## Rules and report {#rules}

- Group A lanes, at most 2 runs at a time; queue waits do not count against the box (L318).
- Every live store is read-only to you. Never run `find /`; never export `REFMATRIX_ROOT`.
- Box: 75 minutes. Return the report as text in the ch-bsd form (verdict, findings by severity
  with SA questions and prior/reach/class for BULLSHIT and GATE, the OPEN rows to add); the lead
  persists it.

{#rules-body}
