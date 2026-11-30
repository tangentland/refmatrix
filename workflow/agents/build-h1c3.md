---
gmd: "0.1"
id: agent-brief-build-h1c3
title: "Brief: build-h1c3, H1.c3 practice packs (D9-D14, AC-16..22), the composition owner (L370), early ch-bsd look after the test-first commit (L369)"
tags: [agent-brief, ch-builder, h1c, compose, practice, deploy-path]
metadata:
  node_type: brief
  created: 2026-11-30
---

# build-h1c3: practice packs {#root}

rel: depends-on -> [[agent-brief-build-h1c2]]

You are the composition area's builder for this release (L370): H1.c3 now, and any fold or
finding in compose / the install path while you live. One path (L355): you write the tests and
the change, each test seen failing first by its E line; the lead reads the diff. H1.c3 is a
critical path (L357): its D14 line is printed by the SessionStart dispatcher entry (hook
runtime) and it writes project trees through `install-hooks` / `rmx init` (deploy path). So,
under L369, the tests come first and **you stop after the test-first commit**: the lead runs an
early ch-bsd look at the spec plus those tests, scoped to this task, and sends you its findings
as acceptance criteria. Then you build. One ch-bsd pass on the code follows before the merge.
{#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-h1c3`, branch `task-H1.c3-practice`, base master
  `a91039ba` (lane group A). Commit only there. Merge master in with
  `scripts/merge-master.sh <clone>` when master moves, after `git -C <clone> fetch origin` and
  a fast-forward of the clone's local `master` (bug-402: the script does not fetch).
- **Do not edit `src/refmatrix/cli.py`**: 29.5 moves it into a package in parallel (its window,
  R9). If c3 needs a CLI change, stop and report.

{#where-body}

## What to build {#build}

- The spec: [[task-H1.c-composition-and-detection#c3]] (D9 to D14) and
  [[task-H1.c-composition-and-detection#ac-c3]] (AC-16 to AC-22), plus the `#files` rows for c3
  (`practices.py` new, `instructions.py`, `hooks.py`, `templates/practices/tdd/stance.md`, this
  repo's `CLAUDE.md` stance region, the named test files). Read the whole H1.c file first.
- The notes of the builders before you: `workflow/implementation_summaries/task-H1.c1-composition.md`
  and `task-H1.c2-replace-safely.md` (its `#fold-confirm-2` census of hint texts and bug-401's
  fixture helpers `version_above` / `newer_pair` in `tests/instruction_units_support.py`: never
  plant an absolute version of a real template).
- **Fold bug-400** (yours as the area owner): `hooks._check_git_hooks`' missing-`commit-msg` line
  names `--apply --force`; plain `--apply` writes it. The line names `install-hooks --apply`, and
  a test follows the hint on a project missing `commit-msg` beside a local-edit copy that must
  survive (PATTERN hint-route-not-followed's class fix: every hint you add or touch is followed
  by a test in each project kind where it prints).
- Extend existing test files (CLAUDE.md `#test-discipline`); each guard has a planted must-fail
  case. Any new template file gets its `VERSIONS.json` row via `scripts/template-versions.py
  --append`; `tests/test_hooks.py::test_template_versions` guards it.

{#build-body}

## Steps {#steps}

1. Orient (below). 2. Write every AC's test, commit, run them on a lane and record each E line
(the tests fail for the reason they name). 3. **Stop and report** the test-first sha and the E
lines; wait for the lead's message with the early look's ACs. 4. Build, test, verify set.
5. Summary and report.

{#steps-body}

## Rules and report {#rules}

- **Orient first:** a memory recall on practice packs / compose / install-hooks hints, context
  lookups on `compose.py`, `hooks.py`, `instructions.py`, and a bug-registry search by mechanism
  (`generated-config` family; bug-387, bug-391..394, bug-400, bug-401). Name what you found.
- Read-only against every live store; lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools; never export `REFMATRIX_ROOT`; never run `rmx sync/ingest/memory add|forget/daemon/hub`;
  never search the filesystem from `/`. A dev-code `install-hooks` / `rmx init` runs only in your
  clone or a throwaway project, with a throwaway HOME and `REFMATRIX_ROOT` unset. Avoid
  `cd "$VAR"` (a window-1 ask stalls a background agent until the user answers).
- Tests only through `scripts/lane-mini.sh` / `lane-local.sh` (group A) on committed shas, at
  most 2 in flight, never slot 7. Verify set: the H1.c test files, every importer of a module you
  change, the nine repo guards and `test_template_versions`. Lane notices often do not reach
  agents: watch your log files yourself with a deadline. `./scripts/lint-gmd.sh` with
  `RMX_DEV_PYTHON`: 0/0.
- Write `workflow/implementation_summaries/task-H1.c3-practice.md` (GMD) with the self-audit
  answers (`self-audit` skill). Bug rows only under ids the lead gives.
- Report as text (your final message, and at the step-3 stop): head sha, each AC with its test
  and seen-failing E line, verify tallies with log names, open items. Box: 60 minutes to the
  step-3 stop; 180 minutes for the build after it.

{#rules-body}

## Amendments {#amendments}

**Amendment 1, 2026-11-30T10:50Z (sent by SendMessage).** Release 0.90.0 is NO-GO
([[bsd-0900-r1-e01aaa82]]). Its B2 is in your area (L370), so you own the fix. It holds the
release. Do it as a separate release-fix branch while the early look at your test-first commit runs.

- **Where:** clone `/Volumes/littlebig/refmatrix-fix-0900-b2`, branch `fix-0900-b2`, base master
  `4cb2d13a`, lane group A. Commit only there. Keep `task-H1.c3-practice` untouched in its own
  clone.
- **The defect (B2, bug-406):** `install-hooks --check` prints "drift .git/hooks/<name>: carries
  the refmatrix marker, but this version renders no such hook (remove it, or rmx install-hooks
  --apply --force)" (hooks.py:1462-1465, `_check_git_hooks`). `--apply --force` leaves the hook,
  and `--check` stays red in both project kinds. It is PATTERN hint-route-not-followed's 4th
  sighting. bsd's probe is `probe_githints.py` in
  `/private/tmp/claude-501/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/scratchpad/bsd0900/`.
- **AC-B2a:** the route works. Either `--apply --force` removes a marked hook this version does
  not render (backed up first, as every forced replace is), or the line names the route that does.
- **AC-B2b, the class:** one hint-following test whose cases are derived from every class
  `_check_git_hooks` can print, in both project kinds. Each case follows the printed route
  literally and asserts the line turns current. A new class that prints no followed route must
  fail it, and the must-fail case is planted. bug-400 (the missing-`commit-msg` line names
  `--apply --force`; plain `--apply` writes it) folds into this test and its fix. In H1.c3, drop
  or keep your bug-400 test when you merge master, as you judge.
- **AC-B2c:** extend the PATTERN's class fix to every function that prints a hint (bsd's
  impression `imp-class-fix-per-function-is-a-hand-list`). The lead adds no other check; your test
  is the guard.
- Write bug rows bug-406 (B2) and bug-400 (fixed), with the M8 columns. Run the verify set
  (`tests/test_install_commands_user_level.py`, `tests/test_hooks.py`,
  `tests/test_hooks_reproducible.py`, the importers, the nine guards) on a committed sha, with at
  most 2 lanes in flight. Report the head sha, each AC with its seen-failing E line, and the
  tallies. Box: 60 minutes. Then return to H1.c3 when the early look's ACs reach you.

**Amendment 2, 2026-11-30T11:30Z (sent by SendMessage).** D14's `practice: none` line needs the
SessionStart envelope's `source`, which only `cli.rules_fire` reads. Ruling (d): build and test
`instructions.practice_lines(root, raw)` now; keep AC-22/AC-29's end-to-end cases red under a
strict xfail naming 29.5's merge; after 29.5 merges, fetch, merge master and add the ~5-line call
in the `cli/` member that holds `rules_fire` (removing the xfail). H1.c3 merges after 29.5. Not
(a) a `cli.py` edit now (29.5's window, R9), (b) a change inside the mechanical move, or (c) a
second, silent SessionStart path. Summary anchor `#wiring-after-295`.

**Amendment 3, 2026-11-30T12:07Z (sent by SendMessage).** Master is red on a repo guard since the
fix-0900-b2 merge `1ff29294`: `tests/test_plan7_10_remedy_r4.py::test_no_test_reinterprets_a_loaded_code_object_against_an_edited_file`
names `test_hooks_reproducible.py` (75c4acde's `_inspect.getsource(hooks_mod)`, line 1155;
`fix0900-verify-m1.log`). The guard is outside the nine, so b2's verify set missed it. Fix on branch
`fix-getsource-b2` off master in the fix-0900-b2 clone: read the source as the guard says; lane-run
the guard and `test_hooks_reproducible.py` at the committed sha; bug row **bug-416** (Family
`test-isolation`). It holds 0.90.1; H1.c3 pauses for it.
**Cancelled minutes later:** fix-0900 had already folded the same fix (`110315d0`, verified by
`fix0900-guardfold.log`, 145 passed) before this reached it, so its fold stands, fix-0900 fills
in the bug-416 row, and H1.c3 resumes.

**Amendment 4, ~2026-11-30T15:17Z (sent by SendMessage): 29.5 merged.** 29.5 is merged on master (d9a48a37): cli.py is now the cli/ package (core in cli/__init__.py, commands in cli/*_cmds.py); the window is released. Your D14 change (AC-22/AC-29, the `practice: none` line on startup/resume) goes in now: fetch, fast-forward local master to d9a48a37, scripts/merge-master.sh, then put the change in the member that owns the command, with its test through the CLI. A member reaches core names as `_cli.<name>` (never `from refmatrix.cli import`, never `global` on a core name); each member under 3,000 lines. Then the verify set on the merged sha.

**Amendment 5, ~2026-11-30T19:17Z (sent by SendMessage): Q144 answered.** L376, then L377/L379 (master affc5a1a): the user restored the RED/GREEN split here, and the packaged tdd practice keeps its split as shipped. AC-30's tdd stance teaches RED and GREEN in separate hands (for a change to source code the agent that writes the tests never makes them pass; the RED tests are part of the spec, approved with it; GREEN never changes a spec test without a ruling). AC-26 / bug-407: no packaged change and no local supersede; bug-407 closes as "ruled: the split stands (L376)". The in-flight build finishes on its current path (L378). Follow-up: "source code" (not src/) is right for the packaged stance; keep it.

{#amendments-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-30T02:36 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `abuild-h1c3-5a009f56c862e5f8` | ch-builder (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-abuild-h1c3-5a009f56c862e5f8.jsonl` |

{#dispatch-body}
