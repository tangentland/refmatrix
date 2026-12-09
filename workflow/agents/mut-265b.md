---
gmd: "0.1"
id: agent-brief-mut-265b
title: "Brief: mut-265b (ch-builder, a change): see green-265's two own tests fail on a planted mutant, for 26.5's merge"
tags: [agent-brief, change, mutation, 26.5, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# mut-265b: E lines for green-265's two own tests {#root}

You are mut-265b, `ch-builder`. **Kind of work:** a change (evidence only; no `src/` change
lands). 26.5's merge is held by `seen-failing`: two tests green-265 added itself were never seen
failing, and no mutant in its `#mutants` table kills them. green-265 has retired (L612). Read
`.claude/skills/mutation-loop/SKILL.md` and your overlay first. {#lead}

- **Where:** this clone, branch `mut-265b` from green-265's tip `c1610b90`. Mutants on their
  own branches `mut-265b-<name>` from `c1610b90`; only the summary lands on `mut-265b`.
- **The two tests:**
  1. `tests/test_memory_organise.py::test_a_backup_that_fails_rewrites_and_moves_nothing`
     (green-265's summary `#own-test`): plant one mutant in `src/refmatrix/memory_organise.py`
     or `verbs.py` so a failed backup no longer stops the apply (it rewrites or moves anyway).
  2. `tests/test_memory_organise.py::test_every_organise_hint_works` (all its cases): plant one
     mutant that breaks a hint the table registers, e.g. one `ORGANISE_LINES` route printed
     wrong; pick the change a real regression would make.
  Each mutant is one commit. Run only its test node on a lane at the mutant commit,
  `LANE_GUARDS=0`, in the background and watched in the turn. It must FAIL, not hang.
- **Record** in `workflow/implementation_summaries/green-265.md`, as two new rows of its
  `#mutants` table (m9, m10): the site, the mutation, the killing test's full node id, the E line
  copied from the log (never by reference), and the log name with the mutant sha. Commit that on
  `mut-265b`, with the logs. If a mutant survives, say so and stop: do not weaken anything.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`. Restore with `git checkout` in its own command; clear
  `__pycache__` after the batch. Token-conservative, no subagents.
- **Orient first:** read green-265's `#mutants` and `#own-test`. Report once, in your final
  message: the two rows as written, the shas, and the log names.

limits: tool_calls=150 active_min=90

## Amendments {#amendments}
