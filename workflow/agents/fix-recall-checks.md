---
gmd: "0.1"
id: agent-brief-fix-recall-checks
title: "Small-fix brief: recall-state runs the project's recall checks into its anomalies (L287 (3), POP row PD)"
tags: [agent-brief, small-fix, handoff, recall-state, pop]
metadata:
  node_type: brief
  created: 2026-11-26
---

# fix-recall-checks: L287 (3) {#root}

rel: implements -> [[ledger-rulings#rulings]]
rel: depends-on -> [[agent-operating-rules]]

You are one agent on the small path: write the test, see it fail, write the fix
(`CLAUDE.md#task-completion-workflow` step 3). Follow [[agent-operating-rules]]: waiting, lanes, a
45-minute box, check-ins, and a final report by `SendMessage` before you go idle. {#role}

## Why {#why}

The user, 2026-11-26: "we need the pop current at compaction". The POP had fallen behind the agent
clones, and nothing tied it to compaction. `scripts/pop-drift.py` now names every agent clone head
the POP does not name, and the lead's utilization watch alerts on it. The last gap is the moment
after a compaction. The new instance reads the `compact` handoff file first, and that file is
rendered from `handoff.compose_recall_state`. A drift line has to appear there. {#why-body}

## Build {#build}

- **Where:** `src/refmatrix/handoff.py` `compose_recall_state`, the `anomalies` list. It is reached
  by `rmx recall-state`, by the `rmx_recall_state` verb (`verbs.py`), and so by the SessionStart
  `compact` handoff file. Not save-state: its document is a durable memory, and a drift line there
  goes stale.
- **What:** every regular file in `<project>/.claude/recall-checks/`, in name order, is a check.
  `<project>` is the repo that `compose_recall_state` already resolves.
  - Run each executable one with its cwd at the project root, stdin closed and a per-check timeout
    (3 s). Keep the whole set inside a 5 s budget: a check that does not start in time is skipped
    with a line.
  - Each non-empty stdout line becomes one anomaly, `<check name>: <line>`. Cap it at 20 lines per
    check and 300 characters a line, plus one `<name>: N more lines` line.
  - Each of these is one anomaly line `recall check <name> failed: <reason>`, never a skip
    (`CLAUDE.md#no-silent-failures`): a non-zero exit with no stdout, a timeout, a file that is
    not executable, an OSError.
  - A check that prints nothing adds nothing. Hook text is paid in tokens, so a clean check costs
    0 B.
- **This repo's check:** `.claude/recall-checks/pop-drift`. It is a short `sh` script that execs
  `python3 scripts/pop-drift.py` from the project root. Commit it.
- **Docstring:** say WHY and name L287. Add a deferral row to `workflow/deferral_registry.md`:
  when I1.e builds T4 checks, recall checks fold into `checks/` units bound to the compaction
  events.

{#build-body}

## Tests {#tests}

Extend the existing file, `tests/test_compaction_handoff.py` (or `tests/test_save_state.py`, if
recall-state's anomalies are tested there; read both first). Do not add a new file. Make one
parametrized test through the entry point (`rmx recall-state` on a throwaway store under a short
`mkdtemp()` root, plus the verb) with these cases:

- a check that prints 2 lines (2 anomalies, prefixed);
- a clean check (no anomaly);
- a failing check;
- a check that sleeps past the budget (a test-sized timeout knob, never a real 3 s wait,
  `CLAUDE.md#test-discipline` rule 6);
- a non-executable file;
- no directory.

Every case must be seen failing first. Use 3 targeted mutants, each run only against its killing
test's file:
- drop the extend;
- swallow the failure line;
- ignore the timeout.

{#tests-body}

## Setup and rules {#rules}

- **Clone:** `git clone /Users/tholley/claude_tools/refmatrix /Volumes/littlebig/refmatrix-fix-recall-checks`.
  Branch `task-PD-recall-checks` from `master`. Work only there.
- **Verify set:** the test file, every importer of `handoff.py`, and the nine repo guards. Run it
  through `scripts/lane-local.sh` (group B, already registered) on your final sha, at most 3 runs
  in flight.
- Every live store is read-only to you. Never `find /`, never export `REFMATRIX_ROOT`, never push.
- Add a `workflow/bug_registry.md` row only if you fix a bug along the way. Ask the lead for an
  id.
- **Report:** your shas, the lane logs with their counts, the mutation table, one real run of
  `rmx recall-state` from the dev venv on a sandbox project with a planted drift line, and what
  you could not do.

{#rules-body}
