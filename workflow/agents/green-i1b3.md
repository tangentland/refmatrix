---
gmd: "0.1"
id: agent-brief-green-i1b3
title: "GREEN brief: task-I1.b3 the dispatcher; the lead's rulings on RED's 22 traps"
tags: [agent-brief, green, plan-32, i1, instructions, dispatcher]
metadata:
  node_type: brief
  created: 2026-11-26
---

# GREEN: I1.b3 the dispatcher {#root}

rel: implements -> [[task-I1.b3-dispatcher]]
rel: depends-on -> [[agent-brief-green-i1b2#rulings]]

**Dispatch condition:** this brief goes out only after I1.b2 has merged to `master` and the
lead has rebased RED's branch onto that merge. RED's E lines must hold there: each test fails
for I1.b3's own reason. The `test_hook_wiring.py` conflict that trap 18 predicts is the
lead's to resolve at that rebase. {#when}

You are the GREEN implementer for [[task-I1.b3-dispatcher]]. Read:
- the spec: D1-D9, AC-1 to AC-12, and the risks;
- ADR 0007 `#dispatcher` and `#once`;
- the committed probe verdicts in `workflow/measurements/instruction-probes.md`;
- RED's tests at `ca7b44c2` and its notes `workflow/review-output/i1b3-red-notes.md`.

Change `src/` so that RED's failing tests pass. Write no tests, and edit none of RED's. If a
test looks wrong, stop and report it, with the reason. {#role}

## Lead rulings on RED's traps {#rulings}

All 22 traps are accepted as RED wrote them, and they are binding. Four of them need more
than acceptance:

- **Trap 5 (P4's `if`): do not emit `if` in I1.b3.** The shell prefilter is the miss path.
  b0 measured its shell-only median at 3.68 ms, which is inside the band. AC-12 measures the
  generated dispatcher on non-matching envelopes. A median over 10 ms with no `if` goes to
  the user, as the spec's `#for-the-user` says. Do not add `if` to get under 10 ms. {#r-if}
- **Trap 7 (exit 0 on every failure):** D8 rules. The failure is said in exactly one
  `hook_failures.jsonl` row and reported at SessionStart. It never blocks the tool call,
  and it never exits 2 (bug-308). {#r-exit}
- **Trap 17 (AC-8, C13):** `Stm._write_inflight`'s `except OSError: pass` is a silent
  failure on a memory path. Count it, and let it surface through the capture report line,
  under the option. With the option absent, the four capture commands stay byte-identical
  to base. {#r-c13}
- **Trap 21 (git `-C`):** don't widen `cli._git_milestone_calls` (that is bug-318's
  milestone filter). Give the dispatcher its own mover parse, or a shared helper that both
  call, with the milestone filter applied only on the milestone side. {#r-movers}
- **Trap 1 against AC-10's helper (2026-11-26, after GREEN `771204aa`):** D1 and trap 1 win.
  A tool event's entry renders only when a unit's outcome lands on it, so a project with only
  deny units gets no PostToolUse entry, which saves one bash spawn on every tool call.
  `test_packaged_unit_fixtures` fired PostToolUse for every PreToolUse envelope. RED changes it
  to fire PostToolUse only when that entry exists, and pins both rendering cases. GREEN reverts
  the change that rendered both tool entries. {#r-trap1}

## Where and how {#where}

- **Clone:** `/Volumes/littlebig/refmatrix-i1b3-green`. The lead creates it from the rebased
  RED branch.
- **Work rules:** commit at natural points, and never push. Every live store is read-only to
  you; use `scripts/rmx-master` read verbs. Never run `find /`, and never export
  `REFMATRIX_ROOT`.
- **Tests:** only `scripts/lane-local.sh` on a committed sha. The mini is offline, and all
  three local slots may run at once (L270). Put an explicit deadline on every wait, and read
  the logs yourself.
- **The bug-297 failure:** `test_gmd_lint_requires_version` fails on every lane slot for
  environmental reasons. Compare its E lines against master; don't fix it.

## Verify, mutations, measurement, real run {#verify}

1. **Verify set:**
   - RED's files;
   - every importer of a module you changed;
   - the nine repo guards (`test_tmp_root_census`, `test_suite_discipline`,
     `test_docs_generated`, `test_mock_registry_coverage`, `test_deferrals_clean`,
     `test_wallclock_census`, `test_budget_outcome_census`, `test_verb_parity`,
     `test_bug212_r4_red`);
   - `./scripts/lint-gmd.sh`, at 0 errors.
2. **Mutations:** AC-11's list plus RED's additions, each applied alone to the `src/`
   change. Each must make a test FAIL, not hang. Restore with `git checkout` in its own
   command, and clear `__pycache__` after the batch.
3. **AC-12:** run b0's harness against the generated PreToolUse dispatcher command on
   non-matching envelopes. Record the median, p95, floor, load and band in
   `workflow/measurements/instruction-probes.md`.
4. **Risk 1:** a hand run in a sandbox. Paste the deny output, the gate, the once-suppressed
   call, the ledger rows and the SessionStart report.

## Summary and report {#report}

Write `workflow/implementation_summaries/task-I1.b3-dispatcher.md` in GMD. It covers:
- the changes;
- the lane logs;
- the mutation table;
- the AC-12 numbers;
- the real run;
- the self-audit.

Then report to the lead as text: the shas, the pass counts, the mutation table, the AC-12
band, and anything left open.
