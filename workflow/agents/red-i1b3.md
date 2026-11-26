---
gmd: "0.1"
id: agent-brief-red-i1b3
title: "RED brief: task-I1.b3 the dispatcher (prefiltered entries, deny and gate, inject once, cap channels, counted failures)"
tags: [agent-brief, red, plan-32, i1, instructions, dispatcher]
metadata:
  node_type: brief
  created: 2026-11-26
---

# RED: I1.b3 the dispatcher {#root}

rel: implements -> [[task-I1.b3-dispatcher]]
rel: depends-on -> [[agent-brief-green-i1b2#rulings]]

You are the RED test engineer for [[task-I1.b3-dispatcher]]. Read the spec in full, then:
- ADR 0007 `#dispatcher` and `#once`, plus every anchor the spec cites;
- [[task-I1.b0-probes#verdicts]] and the committed verdicts in
  `workflow/measurements/instruction-probes.md` (P1, P2, P4, P5 decide modes);
- [[task-I1.b1-units-and-check]] (merged: units, compiler, `--check`);
- [[task-I1.b2-marker-and-ledger]]: its RED tests and notes are already in your branch, and its
  GREEN is being written in parallel.

You write tests only, and change nothing in `src/`. {#role}

## Base: built on I1.b2's contracts, not its code {#base}

Your clone is `/Volumes/littlebig/refmatrix-i1b3-red`, on branch `task-I1.b3-dispatcher` at
`d73aa094`. That commit is I1.b2's RED (`8ae277c2`, tests plus
`workflow/review-output/i1b2-red-notes.md`) with master merged in. I1.b2's `src/` does not
exist yet. Your tests use its contracts as RED and the lead fixed them:
- `stm.last_marker(root, session, agent_id=None)`;
- the `<store>/instructions/ledger.jsonl` row keys (D7, and traps 3-5);
- the `instructions` option of `install-hooks`;
- the clock knob `RMX_INSTRUCTIONS_NOW`.

Read [[agent-brief-green-i1b2#rulings]]. Where I1.b3 needs an I1.b2 function, call it
through the entry point that I1.b2 builds. Your tests then fail at your base for two reasons
(both I1.b2's and I1.b3's code are missing), which is expected. In your E-line table, mark
which tests would still fail once I1.b2 has merged; that must be all of them, for I1.b3's own
reason. The lead rebases you onto I1.b2's merge before GREEN starts, and you re-run RED there.

## Where and how {#where}

- Commit at natural points. Never push, and never touch the dev tree.
- Every live store is read-only to you. Use `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master …`
  or the read-only MCP tools. Never `find /`, and never export `REFMATRIX_ROOT`.
- Run tests only through `scripts/lane-local.sh /Volumes/littlebig/refmatrix-i1b3-red <sha>
  <log-name> <files…>`, on a committed sha. The mini is offline. Up to three local slots may
  run at once (L270).
- Every background wait has a deadline, and its match pattern cannot match itself. Read the
  lane log yourself.

## Tests {#tests}

- Write AC-1 to AC-10 in the files and test names the spec gives. **Extend** existing files
  (CLAUDE.md `#test-discipline` rule 1); a behaviour with 2+ variants is one parametrized test.
- **Through the entry point.** Fire every event the way Claude Code fires it: each generated
  command whose matcher matches, run by `/bin/bash -c` with the envelope on stdin
  (`tests/task21_1_support.py`), in a sandbox project with the units compiled.
- **Real states only.** Use a real read-only directory, a real missing compiled table, and a
  shim `rmx` or `git` first on PATH (a process boundary; register it in
  `workflow/test_mock_registry.md` if it is new). Never patch the function under test or a
  value a guard reads.
- Use the main-session, subagent and teammate envelope forms.
- No real waits: AC-9's sleeping `git` uses a test-sized budget knob. Every subprocess call
  gets a timeout.
- AC-12 is a measurement, not a test. Name it in your notes as GREEN's to run.

## Seen failing, notes, report {#red}

At your final RED commit, run your tests on the lane and record each test's E line. Every new
test must fail for the reason it names, never because of a fixture error.

Write `workflow/review-output/i1b3-red-notes.md` with:
- the E-line table (test, AC, E line, what makes it pass, and whether it still fails after
  I1.b2);
- the mutation list: AC-11's mutations plus any you add, each naming the test it must fail;
- the traps: contracts your tests fix that the spec leaves open, for the lead to rule on.

Report to the lead as text: the RED sha, the lane log and its counts, the E lines by AC, the
traps, and anything you could not test.
