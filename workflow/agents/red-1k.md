---
gmd: "0.1"
id: agent-brief-red-1k
title: "Brief: red-1k (ch-builder, RED), POP row 1k: the approved 1k spec's tests, R0-c first"
tags: [agent-brief, red, compaction, save-state, recall-state, hooks]
metadata:
  node_type: brief
  created: 2026-11-30
---

# red-1k: the 1k spec's RED tests {#root}

rel: implements -> [[task-1k-compaction-save-state#acceptance]]

You are red-1k, `ch-builder` in the **RED** role for a feature (process v2, L386, L392): you write
the tests and no fix; another `ch-builder` (GREEN) makes them pass and never changes them. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-red-1k`, branch `red-1k`, base master `544f9c30`.
  Lane group B; at most 2 runs at a time; never slot 7.
- **Read:** the approved spec `workflow/plans/task-1k-compaction-save-state.md` (L397) whole, its
  evidence `workflow/measurements/1k-compaction-evidence.md`, rulings L393-L397; the existing
  `tests/test_compaction_handoff.py`; `workflow/measurements/instruction-probes.md` P8 and P1b (how
  envelopes were recorded).
- **R0-c first:** record one real SessionStart envelope each for `resume`, `compact` and `clear` on a
  lane slot, P8-style (a logging hook in a throwaway project), into
  `tests/fixtures/handoff_envelopes/`, ids and paths replaced, every key kept. If headless does not
  fire `resume` (or `compact`), stop that part and tell the lead with what you tried: the lead records
  it interactively (P1b). Commit the fixtures on their own.
- **The tests:** AC-1..AC-14 as the spec writes them, extending `tests/test_compaction_handoff.py`
  (add at the end; build-1j4 is folding that file, so merge master before your report). Through
  the entry users call (the generated hook commands via `/bin/bash -c` on real envelopes, the CLI);
  real states (the sandbox daemon, the lock-hold fixture); fake only registered process boundaries.
  At least one test per decision uses an observed real input. No production code.
- **Seen failing:** commit the tests, run them at that sha on a lane, and record each test's E line;
  each fails for the reason it names (a missing command or entry, not an import error in the file).
- **Artifact:** branch commits; `workflow/implementation_summaries/task-1k-red-notes.md` with R0-c's
  result, one line per test (`<file>::<test> E <error>`), and anything the spec left ambiguous
  (`spec issues:` line). Return your report as text.
- **Hard rules:** read-only against every live store (lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` or the read-only MCP tools); no
  filesystem search from `/`; tests only on a lane at a committed sha; throwaway stores under a short
  `mkdtemp()` root; never this repo's own `.claude/settings*.json` for the probe.
- **Orient first:** a memory recall on "compaction handoff precompact"; context lookups on
  `_precompact_hook`, `write_pulled_handoff`, `gate_status`; a bug-registry search for bug-307,
  bug-308 and the `memory-session` family; name what you found.
- **Time box:** 150 minutes; report when done or blocked (R0-c blocked is a report, not a wait).

## Dispatch {#dispatch}

Dispatched 2026-11-30 ~14:55 PST by the lead (`ch-builder`, RED role).

## Amendments {#amendments}

None yet.
