---
gmd: "0.1"
id: agent-brief-replay-i1c2
title: "Brief: replay-i1c2, I1.c's second replay (AC-7 / AC-11) on master after the fold and bug-351, before install window 1"
tags: [agent-brief, m-lane, i1c, replay, instructions, window-1]
metadata:
  node_type: brief
  created: 2026-11-29
---

# replay-i1c2: the second replay, before window 1 {#root}

rel: implements -> [[instruction-replay#next]]
rel: depends-on -> [[task-I1.c-first-denies#ac-7]]

The first pass of [[instruction-replay]] ran I1.c's units on GREEN's `6a2f837b` and found nine
pattern bugs, P1-P9. The fold, its later rechecks (fold 4, L320) and bug-351 (L324 (2),
`92386eaf`) have all merged. `#next` names what remains before install window 1: the replay
runs again on the fold's head; each pattern-bug class must fall to 0 while the real classes
keep their counts; and the record is updated. Install window 1 is the user's go, and this replay
is what the go rests on. This is M-lane work: read-only, on copies, and nothing built. {#lead}

## Where {#where}

- **Clone:** `/Volumes/littlebig/refmatrix-replay-i1c2`, detached at master `3935c7a2` (0.88.0
  deployed; 31.4 merged). You may commit your updated record on a branch `replay-i1c2` there;
  the lead merges it.
- **The ring:** a COPY of the dev tree's `/Users/tholley/claude_tools/refmatrix/.refmatrix/stm/*.jsonl`,
  in your scratch dir, under a throwaway root. Read the last 30 days, to now. Never open a store.
- **The code:** the clone's, `PYTHONPATH=<clone>/src` with
  `/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python`. Use `rmx rules replay <unit>
  --days 30` through `python -m refmatrix.cli`, with `REFMATRIX_ROOT` set ONLY for that one
  process, to the throwaway copy's root, never exported in your shell. Classify with
  `instructions.decide`, as `#method` says.

{#where-body}

## The method and the output {#method}

- **The method is the first pass's** (`#method`): unit hits, then `instructions.decide` twice per
  hit (a main-session envelope and a subagent envelope), then the class labels. Run every unit
  the first pass ran, plus every deny or ask unit added since (I1.d's, I1.e's).
- **The record:** update `workflow/measurements/instruction-replay.md` with a new
  `## Second pass` section (anchored), giving:
  - each unit's hits by class at the first pass, and now;
  - P1-P9 and flag-1 each with its count now (the target is 0), and the sha or ruling that
    closed each;
  - any new pattern bug, numbered P10 onward;
  - the real classes, with their counts kept or explained;
  - a verdict line: **ready for window 1** or **not ready**, with the reasons.

  Replace `instruction-replay-hits.jsonl` with the second pass's hits, in the same keys and with
  hashes only. No command text goes into any committed file.

{#method-body}

## Rules and report {#rules}

- **Live stores:** every one is read-only to you. Never run `find /`. Never export
  `REFMATRIX_ROOT`. No raw prompts or commands in any committed file
  (`feedback_no_raw_prompts_in_public_repo`).
- **Orient first:**
  - read [[instruction-replay]] whole;
  - read rulings L288-L290, L320 and L324 in `workflow/ledgers/rulings.md`;
  - read the bug-351 row in `workflow/bug_registry.md`.
- **Lint:** run `python3 tools/gmd/lint.py` on the record; it must show zero errors.
- **Box: 75 minutes.** Report as text:
  - the branch head;
  - the verdict;
  - the per-class table;
  - any new pattern bug, with the unit and the shape (no text).

{#rules-body}
