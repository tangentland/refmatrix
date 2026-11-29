---
gmd: "0.1"
id: agent-brief-fix-replay2
title: "Brief: fix-replay2, the I1.c second replay's fold (P8, P10-P13; bug-380) before install window 1"
tags: [agent-brief, small-fix, i1c, replay, instructions, window-1, bug-380]
metadata:
  node_type: brief
  created: 2026-11-29
---

# fix-replay2: the second replay's over-denials {#root}

rel: implements -> [[instruction-replay#second-next]]
rel: depends-on -> [[agent-brief-fix-351]]

You are fix-replay2. This is a small fix (ORCHESTRATION `#task`, L165), done as fix-351 was: you
write the tests first, see them fail, then write the fix. The second replay
([[instruction-replay#second-pass]]) found five shapes that deny a harmless call: P8 and P10-P13.
None of them lets an unsafe call pass, and none of your fixes may: **no fire fixture turns into a
pass, and no existing fire test goes green on the deny side.** Install window 1 waits on this
fold and a re-replay of the five units. {#lead}

## Where {#where}

- **Clone:** `/Volumes/littlebig/refmatrix-fix-replay2`, branch `bug-380-replay2-overdeny`, base
  master `20435232` (L341 and the replay record merged).
- **Commits:** on that branch only. Never write in the dev tree or another clone.
- **Merging master in:** `scripts/merge-master.sh <clone>` (V1) regenerates
  `.claude/rmx-instructions.json` and its prefilter. Never hand-merge them.

{#where-body}

## Read first {#read}

- [[instruction-replay#second-pass]] whole (`workflow/measurements/instruction-replay.md`), and
  its `#pattern-bugs` for P5. The hit hashes for each shape are in
  `instruction-replay-hits.jsonl` (hashes only; the ring has the text, see [[#ring]]).
- Rulings in `workflow/ledgers/rulings.md`: L288-L290, L320, L324 and **L341** (yours).
- The bug-351 row in `workflow/bug_registry.md` and [[agent-brief-fix-351]]: same file set,
  same method.
- Code:
  - `src/refmatrix/instructions.py`: `_where`, `store_tree`, `FRESH_DIR` and the `$`
    assignment / `cd` resolution (P5, c2-M2, r4-S1's `$PWD`), the fixture runner
    (`_build_state`, `_run_one`);
  - `src/refmatrix/shell_calls.py`: the parsed `Call`;
  - the units: `.claude/triggers/{add-all-shared-tree,dev-rmx-live-store,no-store-export,
    lane-verify-gate}.md` and `src/refmatrix/templates/practices/tdd/triggers/` (test-output-to-file,
    no-skipped-groups). Find each unit's source with `rmx-master context <unit-id>`; a generated
    copy is regenerated, never edited.
- Tests: `tests/test_instruction_dispatch.py`, `tests/test_instruction_units.py`,
  `tests/instruction_units_support.py`.

{#read-body}

## What to build {#build}

1. **P8.** `test-output-to-file` and `no-skipped-groups` take c2-S1's help rule (L320 (2)):
   `--help` anywhere in the call's own words passes, as `dev-rmx-live-store` does. Hit
   `9dfff273fd26` is `pytest --help` followed by more arguments.
2. **P12.** `no-store-export` expands `$PWD` / `${PWD}` to the call's own directory, as
   bug-351 did for assignment targets (r4-S1). The expanded root is then judged by `where:` like
   any other, so a temp-root `here` passes under (4).
3. **P13.** `lane-verify-gate`'s heads are anchored at the call's start, as L290 (2) anchors
   the deny heads: `lane-….sh` and `-m pytest` in command position only. `cat`, `sed -n`,
   `rg`, `grep` or `git diff` naming a lane script do not fire it.
4. **P11 (L341 (2)).** A store tree whose **resolved** path is under a temp root
   (`/private/tmp`, `/private/var/folders`, and the hook process's `$TMPDIR`, each resolved) is a
   scratch store: `where: store` is false and `where: no-store` is true. A temp symlink to the dev
   tree resolves to the dev tree and stays a store.
   - **The trap:** the fixture runner (`_run_one`) and the dispatch tests build their states under
     `mkdtemp()`, so a naive check turns every `store: present` fire fixture into a pass. Choose
     the mechanism that keeps fire fixtures modelling a live tree (for example a `decide`
     parameter the fixture runner passes, or a fixture key) and say which you chose, and why, in
     your notes **before** building the rest. Keep ONE entry-point test at the production default
     proving a temp-root store passes `dev-rmx-live-store` and `add-all-shared-tree`.
   - The temp-root set is read from the hook process, never from the command's own words: a
     `TMPDIR=/Users/… cmd` prefix in the command does not widen it.
5. **P10 (L341 (3)).** A variable used in a target (`cd $S/…`, `git -C $S`, `--root $S/…`,
   `REFMATRIX_ROOT=$P/…`, including inside a function body defined in the same command) resolves
   when the same command assigned it earlier, unconditionally, from:
   - a literal absolute path;
   - `$(mktemp …)` (FRESH_DIR, as P5);
   - a resolved variable plus a literal suffix (`P=$S/p`).

   The resolved path is judged as itself: `S=<dev tree>; cd $S && git add -A` still fires.
   Anything else (an assignment from an earlier call, inside an `if`, from `$(cat …)` other than
   P5's case, from another variable that did not resolve) stays fail-closed at the envelope's
   cwd, as now.

Each shape gets its tests in the existing files (extend, don't add; parametrize the variants),
through the generated PreToolUse command by `/bin/bash -c` with the envelope on stdin, plus unit
fixtures where the unit file carries them. Every replay hit of P8, P10-P13 has a case shaped like
it (your own text, never the ring's), and each fire side keeps or gains a must-fire neighbour.

{#build-body}

## The ring, for shapes only {#ring}

To see a hit's shape, copy the dev tree's `.refmatrix/stm/*.jsonl` to your scratch dir and look
the hash up there. Never commit command text from the ring, and never open a store
(`feedback_no_raw_prompts_in_public_repo`).

{#ring-body}

## Rulings you need {#rulings}

- **L341:** (1) this fold, then the re-replay; (2) P11 as in [[#build]] item 4; (3) P10 as in
  item 5; (4) red-i1g is paused and re-dispatched from your merge, so no other instruction-chain
  task is in flight beside you.
- **L337:** only BULLSHIT and GATE hold a merge; you may update an expectation your fix made stale
  without a ruling, quoting the E line before and after; log an incidental defect yourself as
  bug-381.
- **L324 (2):** a `$S` root that does not resolve stays fail-closed. L341 (3) narrows which
  roots are unresolved; it does not reverse that rule.

{#rulings-body}

## Hard rules {#hard-rules}

- **Read-only against every live store:** lookups through
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools. Never export `REFMATRIX_ROOT`. Never search from `/`.
- **Tests:** in a lane slot on a committed sha (`scripts/lane-mini.sh` first, then
  `scripts/lane-local.sh`); at most 2 runs at a time; never slot 7. The verify set is your test
  files, every importer of `instructions.py` and `shell_calls.py`, `test_hooks_reproducible`,
  `test_repo_hooks_in_sync`, and the nine repo guards (the `lane-verify` skill lists them). Run
  `./scripts/lint-gmd.sh` with `RMX_DEV_PYTHON` set to the dev tree's `.venv-eval/bin/python`.
- **Seen failing:** each new test fails at your RED commit for the reason its shape names; quote
  the E line.
- **Mutations:** on your `src/` change, one site at a time, restored with `git checkout -- src/`
  in its own command, `__pycache__` cleared after the batch. At least: drop the temp-root check;
  drop the resolved-path step (judge the unresolved text); drop the P10 resolution; un-anchor
  P13's head. Each must fail a test, not hang.

{#hard-rules-body}

## Orient first {#orient}

Name what each found, in your notes:
- `rmx-master memory recall "deny over-match sandbox temp root fail closed"`;
- `rmx-master context` on `_where`, `store_tree`, `FRESH_DIR` and `command_calls`;
- `workflow/bug_registry.md` on the families `generated-config` and `silent-failure`, and on
  "fail closed", "sandbox" and "PWD".

{#orient-body}

## Artifact and report {#artifact}

- Commits on your branch; `workflow/review-output/bug380-notes.md`, force-added: the P11
  mechanism and why, the E-line table (one row per shape), the mutation table, the traps.
- A bug-380 row in `workflow/bug_registry.md` (Family, Prior, Guard per the rule file).
- Report to the lead by `SendMessage`, as text: head sha, verify tally with log names, E lines,
  mutation table, open items. The lead merges; the replay agent re-replays the five units on the
  merge.
- **Box:** 90 minutes from dispatch. Report when done or as soon as you are blocked (the P11
  mechanism is the likeliest block: report it rather than guess).

{#artifact-body}
