---
gmd: "0.1"
id: agent-brief-green-265
title: "Brief: green-265 (ch-builder, GREEN of 26.5): rmx memory organise"
tags: [agent-brief, green, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# green-265: GREEN of 26.5 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-265, `ch-builder`. **Kind of work: GREEN of a feature's first build** (26.5,
`rmx memory organise`, approved spec): you make red-265's tests pass and never change them.
Named teammates get no preloaded skills (bug-642): read
`.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`, `lane-verify`, `mutation-loop` and
`ch-builder-local` first. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-green-265`, branch `green-265`: master (this brief's
  commit) with red-265 `1ae6f9aa` merged. `scripts/lane-mini.sh`, else `lane-local.sh`; never
  slot 7.
- **Beside you** (the user, 2026-12-08: "start 26.5 and 34.2 in parallel"): green-342 changes
  `verbs.py`'s push rows, `scan.py`, `supersede.py`, `ingest_gmd.py`; fix-634 changes
  `daemon.py`'s `_op_stats` and `_op_partition_list` and `hub.py`. Stay out of those functions;
  the lead merges in order.

## Read {#read}

- The spec `workflow/plans/plan-26-memory-organisation-tasks/task-26.5-memory-organise-verb.md`
  whole: `#interface`, AC-1..AC-9, `#bounds`, `#interactions`, `#red`, `#files`, `#risks`,
  `#questions`.
- red-265's notes `workflow/implementation_summaries/red-265.md`: each test, its E line, the
  result contract pinned in `tests/memory_organise_support.py`'s docstring, Q1 and Q2, the notes
  for GREEN, AC-9's log.
- ADR-0005 (`#marker`, amended 2026-12-07), ADR 0006 (L1, L2), ADR 0008 (`#budgets`).

## Rulings {#rulings}

- L548-L552, L593 (a file the verb writes declares `gmd: "0.2"`; a file it only moves keeps its
  version); Q312-Q318 = a as the spec's `#questions` records.
- **red-265's questions, ruled as built:** Q1 = a (R7 leaves a writable `<slug>.lock`, exit 1,
  nothing moved); Q2 = a (R9 holds "planned target exists"; "target appears" goes to ch-bsd's
  probe, no seam in `src`). A backup that fails after a successful stage has no RED test: add
  your own test if a real state produces it (an archive path already taken by a directory), else
  name it for the probe.
- **AC-9:** red-265 found bug-202's rows in cliquedb's store, not refmatrix's; the log stands
  and the finding goes to 27.5. Not yours.
- **The wall times** (`#d1-body`) are yours: measure each action on the fixture and report them.
- bug-624 closes with this task (the save-state command names a verb that now exists).

## Build and tests {#tests}

- The files `#files` names, the unsplit `store.py`, `daemon.py` and `verbs.py` included;
  `python -m refmatrix.modgen --write` and `scripts/gen-cli-tree.py` for the generated parts.
- Every RED test passes on a lane at your committed sha: `tests/test_memory_organise.py`,
  `tests/test_save_state.py`, `tests/test_savestate_mtype.py`, `tests/test_global_memory.py`.
  Also once: `tests/test_verb_parity.py`, `tests/test_docs_generated.py`, `tests/test_mod_gates.py`
  and `./scripts/lint-gmd.sh` (zero errors, zero warnings). Re-run only a test that is wrong,
  insufficient, broken or regressed.
- **Mutants** (per `mutation-loop`, each its own sha): each guard `#risks` SA-6 names (the lock,
  the marker, the daemon, the verdict, the archive), the store-from-memdir resolution (AC-1) and
  rollback's per-id compare (AC-5), each killed by the RED test you name.

## Artifact {#artifact}

Branch commits; `workflow/implementation_summaries/green-265.md` (`kind: feature`): per RED row
the change and its test, the tallies and log names, the wall times, the mutation table,
self-audit. Report by SendMessage.

## Hard rules {#hard-rules}

- Read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; never run the verb on a live memory dir (ch-bsd previews a COPY before the
  release); never edit a RED test; no hook, agent definition or instruction text changes.
- Token-conservative: scripts do the work, tallies on screen, full logs to files, targeted reads,
  memory recall at `--k 5`, no subagents, the report written once. Poll anything you run in the
  background inside your turn (bug-487).
- **Orient first:** a recall on memory organise, the memdir layout and the bridge (`--k 5`);
  `scripts/rmx-master context` on `memory_layout`, `handoff.finalize_save_state` and
  `_run_ingest_gmd_body`; a registry search on Family `memory-session` and on bug-213, bug-624;
  name what you found.
- **Bugs you see (L599):** fix nothing outside your files; name each in your report with its
  symptom verbatim.
- **Ask (L562)** where the spec is silent or wrong, with the options and your pick; go on with
  what the answer does not change. **Time box:** as the limits say. Near a limit, ask the lead
  with the shas done, what is left, the amount and why (L558).

limits: tool_calls=700 commits=25 lane_runs=10 active_min=420

## Amendments {#amendments}
- **A1 (green-265's ask, 2026-12-08, L558): one run for the amended tests.** Merge red-265 at
  `86174807` (A2 `03d1b807`, L606: R17's `[subdir-unresolvable]` pair; A3 `0f472636`, L607:
  R8's cut-hook fixture), then run `tests/test_memory_organise.py` and
  `tests/test_savestate_mtype.py` once at that sha. Merge master for this amendment.

limits: tool_calls=700 commits=25 lane_runs=11 active_min=420
- **A2 (green-265's ask, 2026-12-08):** run mutant m8 ("refuse every unplaceable directory",
  `b1bff5c9`, branch `mut-265-m8-refuse-dirs`) against the two R17 `[subdir-unresolvable]` nodes
  only, add it to the mutation table, and report. Then you are done; ch-bsd's pass follows.

limits: tool_calls=720 commits=27 lane_runs=12 active_min=440
- **A4 (2026-12-08, the lead; clone-only, L610): GREEN of bsd-265's round** ([[bsd-265-d48720ad]]:
  265-B1 holds 26.5's merge). Merge red-265's head `bc39dba7` (`/Volumes/littlebig/refmatrix-red-265`,
  branch `red-265`) into `green-265`, then merge master (fix-719 and the 0.94.0 fixes are there)
  and make red-265's four cases pass without changing them:
  1. **265-B1:** the apply's record is what the apply wrote (the backup manifest's sha for a move,
     the bytes `normalise` wrote for a rewrite), never the disk read after the last move, so a
     write made during the apply is kept current or put aside on rollback (spec `#d6-record`).
  2. **265-S1** (the lead's reading of AC-5): the rollback stages the inverse of what the apply
     staged, tracked paths only; its printed commit names only those.
  3. **265-S2:** an interrupt after the backup names the archive and the rollback command on
     stderr (print the backup line before the moves; the docstring's claim then holds).
  4. **265-M7:** the rollback restores the archive's mtime on a file whose bytes already equal it.
  5. **The repo guard** `tests/test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]`,
     newly red on 26.5's own functions (`_organise_lines`, `__enter__`, `_organise_apply`,
     `_organise_rollback`, `_organise_store`): route their hints through a class table as the
     PATTERN hint-route-not-followed says, never by moving the ratchet.
  Runs before your last pass `LANE_GUARDS=0`; your last run, the one the lead merges, takes the
  default (L609); every run in the background (lane-verify 5.0.0). Summary `#a4`. Report once,
  in your final message.

limits: tool_calls=700 commits=40 lane_runs=40 active_min=480
