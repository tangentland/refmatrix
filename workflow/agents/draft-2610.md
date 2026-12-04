---
gmd: "0.1"
id: agent-brief-draft-2610
title: "Brief: draft-2610 (ch-builder, Sonnet): 26.10 D6 steps 1-2, the draft feedback class map and its validation on copies"
tags: [agent-brief, data, memory, feedback-map]
metadata:
  node_type: brief
  created: 2026-12-04
---

# draft-2610: the draft feedback class map {#root}

rel: implements -> [[plan-of-plans#queue]]

You are draft-2610, `ch-builder` with a **data brief** (L379's one-agent case; bug-535): 26.10's
D6 steps 1 and 2. You write no `src/` and no test. 0.91.0 (which ships 26.10's reader, render
and check) is deployed. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-draft-2610`, branch `draft-2610`, base master
  (the dispatch names the sha).
- **Read:** the spec `workflow/plans/plan-26-memory-organisation-tasks/task-26.10-feedback-class-map.md`
  whole (D1 the map's shape, D3, D4 the check, D6, D7); L375, L440-L442 in
  `workflow/ledgers/rulings.md`; Q188, Q192, Q195 in `workflow/ledgers/questions.md`; the model
  map `reference/reference_impression_classes.md` in the memory dir.
- **Step 1, the draft:** copy the live memory dir
  `~/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory/` to a short `mkdtemp()` root
  and read only the copy (129 `feedback_*` files today). Take every `amends` / `supersedes` edge
  from the files' `rel:` lines and from `scripts/rmx-master` read verbs. Write D1's map: about 10
  classes, every feedback memory in exactly one (superseded ones too), a successor ranked above
  its target within a class. Commit it under `workflow/measurements/feedback-classes-2026-12/`
  (Q192: ids and class names only) with a table of classes, counts and one line per class on
  what joins it.
- **Step 2, validate on copies:** place the draft and `.memory-layout` on the copy (never the
  live dir); copy the dev tree's `.refmatrix/catalog.read.duckdb` beside it; write the index with
  your clone's `src` (`PYTHONPATH=<clone>/src`, the dev tree's `.venv-eval/bin/python -m
  refmatrix.memory_index`), 26.7 AC-S1's method. Record: `--check` exit (with the ranking leg),
  `--check-reach`, MEMORY.md chars before and after (cap 24,000; live is 25,221), the feedback
  section's chars, lessons shown per class, every finding. Also the flat render (no marker).
- **Artifact:** branch commits; `workflow/measurements/feedback-classes-2026-12/README.md` (the
  map's table, the step-2 numbers, the open calls for the user). Report as text, with the class
  table for the user's review (D6 step 3).
- **Hard rules:** read-only against every live store and the live memory dir; nothing written
  outside your clone and your `mkdtemp()` root; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; no `rmx` write verb from any shell.
- **Orient first:** a memory recall on the feedback class map and the impression classes; name
  what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=300 commits=8 lane_runs=1 active_min=120

## Amendments {#amendments}

**2026-12-04, the lead: L373's marker check on a copy (the map is live per L475).** Copy the
live memory dir again (it now holds `reference/reference_feedback_classes.md` and bug-544's
fix) to a short `mkdtemp()` root, place `.memory-layout` on the COPY, and with `HOME` pointed at
a scratch home whose `.claude/projects/<slug>/memory` is that copy, run the writes save-state
makes there: the handoff file (where it lands in a marked flat dir, and whether a top-level copy
is moved or removed), the index write, and the 26.1 guards (`rmx memory index --check`,
`--check-reach`, and the layout checks 26.1 names). Use your clone's `src` with the dev tree's
`.venv-eval/bin/python`, on a store copy; never the live dir or a live store. Report every file
the marked run would create, move or remove, the chars, and each check's exit. {#amend-marker}

limits: tool_calls=300 commits=8 lane_runs=1 active_min=180
