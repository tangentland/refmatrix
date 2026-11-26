---
gmd: "0.1"
id: agent-brief-red-i1b2
title: "RED brief: task-I1.b2 compaction marker, instruction ledger, loaded writer, instructions view"
tags: [agent-brief, red, plan-32, i1, instructions, ledger, compaction]
metadata:
  node_type: brief
  created: 2026-11-26
---

# RED: I1.b2 marker and ledger {#root}

rel: implements -> [[task-I1.b2-marker-and-ledger]]

You are the RED test engineer for [[task-I1.b2-marker-and-ledger]]. Read the spec in full,
then the parts it builds on: [[task-10.3-plan-10-injection-dedup#requirements]] (R1-R4,
f1-f5, AC-1 to AC-6, as amended by the spec's D1-D5), ADR 0007 `#once`, `#ledger`,
`#ledger-row` and `#ledger-writers`, [[task-I1.b-substrate#c-flag]], and
[[task-compaction-as-handoff]] (the handoff ledger that D6 moves onto the shared helper). You
write tests only. You change nothing in `src/`. A GREEN implementer works from your tests in a
separate clone after you report. {#role}

## Where {#where}

- Your clone is `/Volumes/littlebig/refmatrix-i1b2-red`, on branch
  `task-I1.b2-marker-and-ledger` at master `ff16ad49`. Commit there at natural points. Never
  push, and never touch the dev tree.
- Every live store is read-only to you. Look things up with
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master …` or the read-only refmatrix MCP
  tools. Never `find /`, and never export `REFMATRIX_ROOT`.
- Run tests only through
  `scripts/lane-local.sh /Volumes/littlebig/refmatrix-i1b2-red <sha> <log-name> <files…>`, on
  a committed sha. **The Mac mini is unreachable until about 2026-12-01, so do not use
  `lane-mini.sh`.** This machine carries every lane now: run one lane at a time.
- Every background wait has a deadline, and its match pattern cannot match itself. Read the
  lane log yourself once the run's expected time has passed. Don't wait for a notification.

## Tests {#tests}

- Write AC-1 to AC-8 in the files and under the test names the spec gives
  (`tests/test_hook_wiring.py`, `test_hooks_reproducible.py`, `test_context_cost.py`,
  `test_verb_parity.py`, `test_compaction_handoff.py` unchanged). **Extend** these files; do
  not add new ones (CLAUDE.md `#test-discipline` rule 1). Where an AC has 2+ variants, write
  one parametrized test.
- **Through the entry point.** Fire every event the way Claude Code fires it: each generated
  command whose matcher matches, run by `/bin/bash -c` with the envelope on stdin
  (`tests/task21_1_support.py`), in a sandbox project with `instructions` enabled. You may
  also call `mark_compaction` / `last_marker` directly, but only in addition to that, never
  instead of it.
- **Real states only.** Use a real unwritable directory for the failure cases (chmod, and
  restore it in teardown), a real `{` line for unreadable, and the clock knob for the reap.
  Never patch the function under test or a value a guard reads. Fake only process boundaries,
  and each fake gets a row in `workflow/test_mock_registry.md`.
- Use envelope forms from all three kinds of context: a main session, a subagent
  (`agent_id` + `agent_type`), and a teammate (the parent's `session_id` + `agent_id`). Use
  real field names: `source`, `memory_type`, `load_reason`, and the `InstructionsLoaded`
  fields that P3 established (cite the probe record; if P3 is silent on a field, say so in
  your notes rather than invent it).
- No real waits. Daemon-free: risk 5 asks you to fire AC-2 and AC-5 once beside a held
  writer (the lock-hold fixture). Every subprocess call gets a timeout.

## Seen failing {#red}

At your final RED commit, run your tests on the lane and record each one's E line. Every new
test must fail for the reason it names (missing command, missing module, missing entry,
wrong bytes), not because of a fixture error. A test that passes at HEAD is not RED: fix it,
or say why the behaviour already exists.

## Notes for GREEN {#notes}

Write `workflow/review-output/i1b2-red-notes.md`. It should contain:
- a table mapping each test to its AC, its E line at HEAD and what makes it pass;
- the mutation list: spec AC-9's eight, plus any you add, each naming the test it must fail;
- traps: contracts your tests fix that the spec leaves open (a file name, a key order, a
  stderr wording). The lead rules on these before GREEN starts.

## Report {#report}

Report to the lead as text: the RED sha, the lane log name with its fail/pass counts, the
E-line table (it can be summarised by AC), the traps that need a ruling, and anything in the
spec you could not test.
