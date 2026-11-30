---
gmd: "0.1"
id: agent-brief-build-h1c2
title: "Brief: build-h1c2, H1.c2 replace safely (D7 per-file versions, D8 four classes, backup before replace; AC-11 to AC-15)"
tags: [agent-brief, h1c, compose, instructions, one-path]
metadata:
  node_type: brief
  created: 2026-11-29
---

# build-h1c2: replace safely {#root}

rel: implements -> [[task-H1.c-composition-and-detection#c2]]

Queue item 2 (L355). One path (L355 (c)): you write the tests and the change, each test seen
failing first by its E line; the lead reads the diff; the changed area's tests pass on a lane;
merge. This change writes files in project trees through `install-hooks`, the deploy path
(L357), so it gets one ch-bsd pass before it merges; the lead dispatches that. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-h1c2`, branch `task-H1.c2-replace-safely`, base master
  `1aca423b` (lane group A). Commit only there. Merge master in with
  `scripts/merge-master.sh <clone>` when master moves (it regenerates the compiled files).

{#where-body}

## What to build {#build}

The spec is [[task-H1.c-composition-and-detection#c2]] (D7, D8) and its acceptance criteria
[[task-H1.c-composition-and-detection#ac-c2]] (AC-11 to AC-15). Read the whole H1.c file first:
c1 is merged, and its summary and the bsd-h1c1 report are the notes of the agent before you.

- Neither `templates/VERSIONS.json` nor `scripts/template-versions.py` exists yet: you create
  them. Seed `VERSIONS.json` with one row per packaged file at its current version and
  `source_sha`. Where git shows a file's earlier released body at a different version, add that
  row too. In particular, bsd-pass r4 (`f874e9a5`, the user's text) moved `bsd-pass` 1.0.0 →
  2.0.0, `agents/ch-bsd.md` 1.0.0 → 2.0.0 and `commands/ch-bsd.md` 1.0.0 → 1.0.1, so an
  installed 1.0.0 copy reads `stale`.
- `compose._decide` already keeps the project's own `id:` on a forced write (bug-387,
  `bd268a45`). The D8 helper must keep that: a `--force` replace of a local edit backs up,
  then writes with `keep_id`.
- One helper for agents, commands, rules, skills, a git hook with no marker, and `CLAUDE.md`
  (D8): no second copy of the class logic.
- Extend the existing test files the ACs name (`tests/test_hooks.py`,
  `tests/test_hooks_reproducible.py`, `tests/test_install_commands_user_level.py`,
  `tests/test_repo_hooks_in_sync.py`); no new per-round files. Each guard has a planted
  must-fail case (AC-11 names three).
- The `install-hooks --apply` of this checkout must stay `--check` clean afterwards (AC-15).

{#build-body}

## Rules and report {#rules}

- **Orient first:** a memory recall on compose / install-hooks / versions, a context lookup on
  `compose.py`, `hooks.py` and `instructions.py`, and a bug-registry search by mechanism
  (`generated-config` family; bug-387, the h1c1 rows). Name what you found.
- Read-only against every live store; lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools; never export `REFMATRIX_ROOT`; never run `rmx sync/ingest/memory add|forget/daemon/hub`;
  never search the filesystem from `/`. A dev-code `install-hooks` runs only in your clone or a
  throwaway project, with a throwaway HOME and `REFMATRIX_ROOT` unset.
- Tests through `scripts/lane-mini.sh` (group A) on committed shas, at most 2 at once, never
  slot 7. Verify set: the four files above, `tests/test_composition.py`,
  `tests/test_instruction_units.py`, every importer of a module you change, and the nine repo
  guards (the `lane-verify` skill). `./scripts/lint-gmd.sh` with `RMX_DEV_PYTHON`: 0/0. Read a
  background run's log yourself after its expected time.
- Write `workflow/implementation_summaries/task-H1.c2-replace-safely.md` (GMD) with the
  self-audit answers (the `self-audit` skill).
- Report as text by SendMessage to `team-lead`: head sha, each AC with its test and its
  seen-failing E line, verify tallies with log names, open items. Box: 150 minutes; report when
  done or as soon as you are blocked.

{#rules-body}

## Amendments after dispatch {#amendments}

The lead's messages to this agent after its brief, verbatim, oldest first.

### Amendment 1, 2026-11-30T00:09:21.727Z {#amendment-1}

```text
Lead, rulings on your five readings (8bd73f2e): all five accepted. One follow-up, because the misleading-docs rule (bsd-pass #docs) applies: choice 1 contradicts the literal text. ADR 0007 :272 ("out of sync (the source is the current version and a generated part differs)") and the H1.c spec's D7/D8 read as if the stamp's rmx version were a generated part. Add one dated sentence to each, in place: ADR 0007 #dist-version (after "names a pending major.") and task-H1.c #d8: "A copy whose `installed_from` names the current template sha is current, whichever rmx release wrote it: the stamp's rmx version is provenance, not a class input (H1.c2, 2026-11-29)." Also add a sentence for choice 2 (user-level save/recall-state: classed and printed, not failed) to #d8. Commit, run the repo lint gate (0/0), and send me the head. No lane rerun for docs. Then stand by: a ch-bsd pass reviews this branch next (deploy path, L357).
```

### Amendment 2, 2026-11-30T00:53:26.733Z {#amendment-2}

```text
Lead: bsd-h1c2's pass is DIRTY 2B/4S/2M, persisted on master as workflow/bullshit/2026-11-29-1630-h1c2-r1-cf013d9a.md (a356121a). Read it whole; its probe scripts are in /private/tmp/claude-501/-Users-tholley-claude-tools-refmatrix/9080ba4d-61da-4124-82a9-4e5d897eb977/scratchpad/h1c2/ (read only, do not write there). Merge master into your branch with scripts/merge-master.sh first. Fix all of these in the branch, each test seen failing first by its E line, class fixes as the report gives them:
- B1 = bug-391: one function for every forced write in compose.decide that keeps the copy's generated parts (adopt/keep_id for every kind with an `id:`, core and overlay included) and names `dropped` for every branch that rewrites a `skills:` line (LOCAL_EDIT and core). decide's core branch must read id/skills-only differences as current, the same as template_copy_class: one classifier. A test through `rmx init --force` on an uncomposed project asserts the own id and a named dropped preload, plus the composed LOCAL_EDIT sibling. Plus a check that fails when a backup=True write is built from raw `data` outside that function.
- B2 = bug-392: the user-level pair goes through preflight_targets (decide + Backup) with every other target, before any write, so a failed backup is a clean BackupFailed exit 1 and nothing is replaced. Plus a census check that fails when an install/init writer writes a target the preflight did not see. It is the PATTERN file's class fix (workflow/bullshit/2026-11-29-PATTERN-write-outside-the-preflight.md). AC-14's file stays passing.
- S1 (docs, before the merge): `.claude/skills/release-deploy/SKILL.md` step 6 becomes `--check`, then `--apply`, then read each remaining `local edit` diff, then `--apply --force` only for the edits being dropped (backups in `~/.refmatrix/backups/instructions/`). #d8 and the user-level `--check` line say `install-hooks --apply --force` replaces the user-level pair too.
- S2 = bug-393: seed 0.88.0's same-version rows so a pristine 0.88.0 copy reads stale, not local edit (the 7 files the report names). The script gets a way to add a non-last same-version row.
- S3: add `test_hooks.py::test_template_versions` to the lane-verify skill's guard list (I updated the memory).
- S4 = bug-394: per D8, `--check` prints an unmarked git hook as `local edit` with the --force line (and fails, as D8 says everything but current and local does). If that turns every consumer with its own post-commit red, say so with the count and stop for my ruling instead.
- M1: drop the duplicated hint. M2: a stale user-level copy is refmatrix's own, so plain `--apply` / `rmx init` replace it, as D8's "--apply writes what is missing, out of sync or stale" says (no --force needed); keep the backup.
Write the bug-391..394 rows (all columns). Then the verify set (your 52 files + the new tests + the nine guards + test_template_versions), lint 0/0, and report: head, the E lines, tallies. Box: 120 minutes.
```

### Amendment 3, 2026-11-30T02:37:23.219Z {#amendment-3}

```text
Lead: bsd-h1c2's confirm on ad9d1675 closed B1 and B2, and is NO-GO on one new BULLSHIT, B3 (persisted at master 4ffa77b6: workflow/bullshit/2026-11-29-1630-h1c2-r1-cf013d9a.md #b3). Your stale user-level `--check` line (compose.class_lines, user-level STALE branch) and #d8 say `rmx install-hooks --apply` writes the stale pair. In an uncomposed project it does not: probe f-U6, exit 0, 0 lines, still stale. That is the second sighting of S1's misleading-docs defect, so BULLSHIT by rule. My ruling is fix (a), text, because uncomposed install-hooks deliberately writes no commands:
1. Name the route per project kind on that line, in #d8, and in the summary's #choices (which still says "only `rmx init` or `--force` writes them"): composed is `install-hooks --apply` or `rmx init`; uncomposed is `rmx init`. Every user-level line that hints at a command must name the one that works in that project kind.
2. The class fix: one test that follows every user-level `--check` hint, in a composed and an uncomposed sandbox, runs the named command, and asserts the line turns current. It must be seen failing first, at ad9d1675, on the uncomposed case.
3. Fold the two MEH, both one-liners: the refusal names the command actually typed (`rmx init`, not `rmx install-hooks:`). In an uncomposed project the dropped-preload hint must not tell the user to edit a packaged skill's SKILL.md; say "keep it in a project skill under .claude/skills/" or whatever the real route is.
Then a focused run (the six H1.c files + the new test), lint 0/0, and report the head. No full verify rerun: text plus one test.
```

{#amendments-body}

### Amendment 4, 2026-11-30 (after the restart; the re-dispatch prompt) {#amendment-4}

```text
Lead: bsd-h1c2's confirm on 5a68dac9 is NO-GO: B3 is not closed (report #confirm-2 in
workflow/bullshit/2026-11-29-1630-h1c2-r1-cf013d9a.md; OPEN h1c2-c-B3 updated, h1c2-c2-S1 new;
PATTERN bsd-pattern-hint-route-not-followed, its 3rd sighting). Fix, test first, closing the class:
(1) compose.class_lines' OUT_OF_SYNC branch names the per-kind route when user_level is true
(composed: install-hooks --apply or rmx init; uncomposed: rmx init), like the stale and
local-edit branches; (2) test_every_user_level_hint_works derives its classes from every class
user_level_lines can print (not installed, stale, local edit, out of sync), not a hand list, in a
composed and an uncomposed sandbox, and follows each hint literally until the line reads current
(plant out of sync with `skills: [x]` after `model: inherit`); (3) h1c2-c2-S1: a user-level
command's drop hint is the backup route (no bind text, never `who: agent:<command>`), in both
kinds; compose._forced's composed=kind != 'core' is the cause; (4) #d8, the summary's #choices and
#fold-confirm say what is now true. The probes: the lead's scratchpad probe_b3.py / probe_oos.py
(see the re-dispatch prompt for the path). Then the verify set (#resume-point) on the new head.
No further ch-bsd round (bsd-pass: one confirm by probe on a fix): the class test and the lead's
re-run of the two probes are the proof.
```

### Amendment 5, 2026-11-30T08:47Z {#amendment-5}

```text
Lead: your shard notices did not reach you; I read the logs (b94b7250). A: 712 passed, 1 skipped,
exit 0. B: 2 failed, 1832 passed, 1 xpassed, exit 1: both are bug-282's mini-only owner-walk pair
(test_mcp_session_pointer, E `assert 0 == 2`), the same as the base 90058036. C: lane-mini exit 5:
ssh dropped at 00:24 after ~10 tests, no exit line (RUN STATE UNKNOWN), no pytest on the mini.
Re-run shard C once (local lane if the mini keeps dropping). Probes: bsd-h1c2's two scripts re-run
by the lead against the clone at b94b7250: all 12 hint routes turn current in both kinds (uncomposed
out-of-sync via `rmx init`), the drop hint names the backup, no agent bind. No mutants (L355's one
path has no mutation loop). When C has a tally, report with the tallies (read from the logs) and
stop. Watch C's log yourself with a deadline.
```

### Amendment 6, 2026-11-30T09:23Z {#amendment-6}

```text
Lead: C2 landed: h1c2-c2verify-b94b7250-C2.log 1 failed, 1835 passed, exit 1. The one failure is
test_instruction_checks.py::test_registry_rule_waits_for_window_two (AC-13: bug-registry.md paths:
False, instructions option on: True): not yours. Master has failed it since window 1's install
(18d3ae80) turned the instructions option on; I logged bug-399 and marked it xfail(strict=True) on
master 9880f650 (lane bug399-xfail: 1 xfailed). Your verify set is complete: A green, B bug-282's
pair only, C2 bug-399 only. Write those tallies (read from the logs) into the summary's runs and
self-audit lines, commit, ./scripts/lint-gmd.sh, and report. Nothing else to run. I merge after.
```

## Resume point at save time (2026-11-29 23:40 PST) {#resume-point}

**Paused clean** at head `5a68dac9` on `task-H1.c2-replace-safely`; no lane run in flight; its
report is in the lead's transcript (2026-11-30T07:36Z). The chain since `ad9d1675`: `c0eca769`
master merged; `05212dc4` the five units master's 0.89.1 edited at 1.0.0 (find-from-root,
hub-start, commit-before-mutation, no-skipped-groups, test-output-to-file) bumped to 1.0.1 with
rows (the lead accepts: a text change is a patch, L241); `8c5fea6f` B3's test (seen failing at
`4a293e7e` = `ad9d1675` + the test, log `h1c2-b3red-4a293e7e`, 4 failed for B3's reason and the
two MEHs); `123b9f66` the fix; `9fdfe033` the inventory test reads the five versions; `5a68dac9`
the summary's `#fold-confirm`. Runs: `h1c2-b3-focused-123b9f66` 698 passed, 1 skipped, 5 failed
(the intended 1.0.1 bumps); `h1c2-b3-iu-9fdfe033` 410 passed. Lint 0/0.

Left, for a fresh agent of the same type re-dispatched from this file, after bsd-h1c2's confirm
says GO: the verify set on the head (three shards on the mini: the six H1.c files, the importers
of compose, hooks, init_agents, instructions and cli, the support-module importers, the nine repo
guards and `test_template_versions`; the shard file lists were in the old session's scratchpad
`h1c2/shardB.txt` and `shardC.txt`, rebuild them if gone). Compare with the last full run on
`90058036` (694 / 1580 / 1936 passed, bug-282's two known failures) by E line. Report as text.

{#resume-point-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-30T00:02 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `abuild-h1c2-93f118b31f81a2e7` | general-purpose (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-abuild-h1c2-93f118b31f81a2e7.jsonl` |

{#dispatch-body}
