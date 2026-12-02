---
gmd: "0.1"
id: agent-brief-green-2610
title: "Brief: green-2610 (ch-builder, GREEN, Sonnet): task 26.10, the feedback class map"
tags: [agent-brief, green, plan-26, memory-index]
metadata:
  node_type: brief
  created: 2026-12-02
---

# green-2610: task 26.10, GREEN {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-2610, `ch-builder` in the **GREEN** role for a **feature** (POP row 1f; L377,
L379): make red-2610's tests pass. **Never change a test RED wrote** (the user approved spec and
tests together, L442). An existing test that encodes behaviour the spec changes is the lead's to
edit: send the test, its E line and the requirement, and go on. Your summary declares
`kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-2610`, branch `green-2610`: red-2610's
  tests (`7ccf63db`) with master merged (the approved spec, L440-L442); the dispatch names the
  sha. Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** the approved spec `workflow/plans/plan-26-memory-organisation-tasks/task-26.10-feedback-class-map.md`
  whole (D1-D7, `#red`, the mutants, `#files`); L440 and L441 in `workflow/ledgers/rulings.md`
  (L441 settles RED's 9 issues: `CLASS_MAP_REL` derived from `CLASS_MAPS`; the note line out of
  `render`; the impressions stderr line kept beside it; class lines before unclassified lines;
  R3 global; flat save-state reports on stderr); RED's notes
  `workflow/implementation_summaries/task-26.10-red-notes.md`; the 26.7 summary.
- **Build:** the spec's `#files`: `memory_index.py` (D2's `CLASS_MAPS` and one reader, D3's
  render in both layouts with no age fold for feedback, `check_classes`, the `- index note:` line,
  `successors` in `graph_from_store` and the snapshot, `run`'s `--check`) and `cli/memory_cmds.py`
  if `run` does not carry `--check`. No ADR (arch-1f's), no plan edit (the lead's).
- **Not yours:** `test_no_second_supersedes_mapper_in_src` fails at master (bug-493); leave it,
  name it in your summary.
- **Run:** RED's tests, the tests of every file you touch (`tests/test_memory_index.py`,
  `tests/test_memory_index_char_budget.py`, the save-state and bridge tests that import
  `memory_index`), at your committed sha, on a lane, in the foreground (Bash timeout 600000),
  never `run_in_background` (bug-487). Re-run only what a change touched. Tallies from the log's
  verdict line; failures compared by E line.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-26.10-feedback-class-map.md`
  (what changed, each R row with its test and tally, the mutants killed, the self-audit answers,
  `#open`). Report as text.
- **Hard rules:** read-only against every live store and the live memory dir (`scripts/rmx-master`,
  read-only MCP tools); no filesystem search from `/`; memory dirs under a short `mkdtemp()` root;
  never export `REFMATRIX_ROOT`; commit any edit before switching branches.
- **Orient first:** a memory recall on the memory index, class maps and the bridge; context lookups
  on `memory_index.py`, `supersede.py`, `handoff.py` (`_ss_update_index`), `ingest_gmd.py`
  (`regenerate_memory_index`); a registry search on the memory-session family (bug-398, bug-325,
  bug-421); name what you found.
- **Time box:** 240 active minutes; report when done or blocked.

limits: tool_calls=500 commits=40 lane_runs=12 active_min=240

## Amendments {#amendments}

2026-12-02 (lead): 2 more lane runs: merge red-2610 `24ff7980` (the layout edits), one run of the layout file with RED's files, then the summary (L445).

limits: lane_runs=14
