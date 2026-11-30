---
gmd: "0.1"
id: agent-brief-green-1k
title: "Brief: green-1k (ch-builder, GREEN), POP row 1k: make RED's 28 tests pass, never change them"
tags: [agent-brief, green, compaction, save-state, recall-state, hooks]
metadata:
  node_type: brief
  created: 2026-11-30
---

# green-1k: the 1k feature, GREEN {#root}

rel: implements -> [[task-1k-compaction-save-state#acceptance]]

You are green-1k, `ch-builder` in the **GREEN** role for a feature (process v2, L386, L392). RED
(red-1k) wrote the tests with the spec; you write the code that makes them pass. **You never modify
RED's tests or fixtures** (`tests/test_compaction_handoff.py`'s RED additions,
`tests/fixtures/handoff_envelopes/`); a test you think is wrong is a report to the lead, not an edit.
You may add your own tests. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-1k`, branch `green-1k`, base RED's head
  `b233db04` (master `b04b01f2` merged in). Lane group B; at most 2 runs at a time; never slot 7.
- **Read:** the approved spec `workflow/plans/task-1k-compaction-save-state.md` (L397) whole and
  its evidence `workflow/measurements/1k-compaction-evidence.md`; rulings L393-L397; RED's notes
  `workflow/implementation_summaries/task-1k-red-notes.md` (each test's E line, R0-c, spec issues).
- **Build:** D1-D10 as the spec writes them: PreCompact starts the bridge as a detached job after
  the save (`--no-sync` goes); `rmx handoff nudge` on PostToolUse and UserPromptSubmit with the
  `.nudged` / `.point` markers and the `compaction_nudge` channel; the save-state command's
  "Triggered run" paragraph; `recall-state --handoff` on `compact|clear|resume` with D9's blocks in
  order and D10's budget; the generated hook config (`hooks.py`), never hand-edited. No hook commits
  or deploys.
- **Tests:** RED's 28 and any you add, at your committed sha, on a lane; nothing else (no importer
  sweep, no full suite). Every RED test passes; quote the tally line.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-1k-compaction-save-state.md`
  with the three self-audit questions, a `spec issues:` line, and `git diff --stat b233db04..HEAD --
  tests/test_compaction_handoff.py tests/fixtures/handoff_envelopes/` showing only additions of
  your own (or none). Return your report as text.
- **Hard rules:** read-only against every live store (lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` or the read-only MCP tools); no
  filesystem search from `/`; tests only on a lane at a committed sha; throwaway stores under a short
  `mkdtemp()` root.
- **Orient first:** a memory recall on "compaction handoff precompact bridge"; context lookups on
  `_precompact_hook`, `write_pulled_handoff`, `gate_status`, `hooks._add_instruction_entries`; a
  bug-registry search for bug-307, bug-308 and the `memory-session` family; name what you found.
- **Time box:** 180 minutes; report when done or blocked.

## Dispatch {#dispatch}

Dispatched 2026-11-30 ~16:00 PST by the lead (`ch-builder`, GREEN role).

## Amendments {#amendments}

None yet.
