---
gmd: "0.1"
id: bug380-notes
title: "bug-380 notes: fix-replay2, the I1.c second replay's fold (P8, P10-P13)"
tags: [review-output, bug-380, i1c, replay, instructions, small-fix]
metadata:
  node_type: notes
  created: 2026-11-29
---

# bug-380 notes (fix-replay2) {#root}

rel: implements -> [[agent-brief-fix-replay2]]
rel: derives-from -> [[instruction-replay#second-new]]

Base master `20435232`, branch `bug-380-replay2-overdeny`. Rulings L341 (2) and (3), L337,
L324 (2). {#lead}

## Orientation {#orient}

- `rmx-master memory recall "deny over-match sandbox temp root fail closed"`: nothing on the
  shapes; the top hit is `feedback_review_clones_cannot_see_dev_tree_failures` (a clone cannot
  see a failure that needs the dev tree's live store), which is why the P11 production-default
  test builds its store in the sandbox and never names the dev tree.
- `rmx-master context` on `_where`, `store_tree`, `FRESH_DIR`, `command_calls`: the store
  holds them as mentions in the I1.c summaries (fold, fold 2, fold 3) and the green-i1c
  brief; no code neighbour beyond `instructions.py`.
- `bug_registry.md`: bug-351 (same file set, `$PWD` for assignment targets, `fixed 4b45b47c`)
  is the model; `generated-config` rows are the hook config, not these units; no row on a
  temp-root store or a resolved variable. Incidental find logged as bug-381 (see
  [[#traps]]).

## P11 mechanism, chosen before the rest {#p11-mechanism}

The temp-root set is `/private/tmp`, `/private/var/folders` and the hook process's `$TMPDIR`,
each resolved with `realpath`. `_where` judges the RESOLVED store tree against it: a store
tree under a temp root is scratch (`store` false, `no-store` true). Two inputs set it, and
neither is the command's own words:

1. **A `decide(..., temp_roots=)` keyword.** `None` (the default) is the production set, read
   from the process that decides. The fixture runner (`_run_one`) passes `()`: a fixture's
   `store: present` is a live store tree, and the runner builds it under `mkdtemp()` only
   because that is where it can build states. `rmx install-hooks --check` runs every local
   unit's fixtures in production (corrected after reading `hooks.py`: `--apply` does not), so
   the runner cannot read the production set, or every `store: present` fire fixture would
   turn into a pass and the check would report them FAILED.
2. **A narrow-only hook-process knob, `RMX_INSTRUCTIONS_SCRATCH_ROOTS`.** Unset: the production
   set. Set: a `:` list; each entry is resolved and kept only when it is at or under a
   production root, so the knob can narrow the set, never widen it (an empty value means no
   scratch root). The dispatch tests go through the generated command in a sandbox under
   `/private/tmp/rmx-*`, a temp root, so every `where: store` fire case there would pass. The
   test sandbox (`tests/sandbox_site/rmx_sandbox.py` `sandbox_env`) sets the knob empty for
   every process of the suite: the sandbox models live trees. This is rule 6's pattern (a
   test-sized knob, ONE test at the real default), not a patched value: the knob is read by
   the production dispatcher, and it can only make a call fire.

ONE entry-point test runs at the production default (knob removed from the hook env): the
sandbox project, a store tree under `/private/tmp`, passes `dev-rmx-live-store` and
`add-all-shared-tree` through the generated PreToolUse command. Its neighbours, with the knob
narrowed to one scratch directory: a store under it passes; a symlink under it to the project
(outside it) still fires (the resolved path); a `TMPDIR=<project>` prefix in the command does
not widen the set. {#p11-why}

## P10 resolution rule {#p10-rule}

In `shell_calls.calls(dispatch=True)`: a variable is resolved for a target (`cd`, `pushd`,
`git -C`, `REFMATRIX_ROOT=`, `--root`) when an assignment-only simple command earlier in the
same command line assigned it, unconditionally, and nothing else binds it:

- the value is a literal absolute path (`~` expanded), `$(mktemp …)` (kept as `$S`, so P5's
  fresh set decides), or a resolved variable plus a literal suffix (`P=$S/p`);
- unconditional: at the top level (no subshell, group, loop, `if` or `case`), not piped, not
  backgrounded, and either the first command of its list (after start, `;` or a newline) or
  reached through `&&` only, in which case it holds only until that list ends or meets `||`;
- once: the line has exactly one `NAME=` word and no bare word `NAME` (`for`, `read`,
  `unset`, `export NAME`, `printf -v` …);
- no `source`, `.` or `eval` call in the line outside a child shell (it could rebind
  anything);
- never inside a child shell (`sh|bash|zsh -c`, a heredoc fed to a shell: the `SUB` group
  marker): a child does not see the parent's unexported variables, so nothing resolved is
  used there (found after GREEN 1, see [[#traps]] trap 1).

Anything else is unresolved and stays fail-closed at the envelope's cwd (P5, L324 (2)).
{#p10-rule-body}

## Traps {#traps}

1. **GREEN 1 let an unsafe call pass, never merged.** `S=<clone>; bash -c 'cd $S && rmx sync'`
   resolved `S` inside the child shell, where an unexported `S` is unset, so the call was
   judged in the clone and passed. Seen while accounting for the one P12 hit GREEN 1 still
   fired (`source` inside `bash -c` had switched resolution off for the whole line). RED 2
   (`3410d780`, lane `bug380-red2`: dev-rmx-live-store fire[76], fire[77], no-store-export
   pass[29]) then GREEN 2 (`2ff1fda4`): the `SUB` marker hides every resolved variable inside a
   child shell, and a `source` there no longer counts.
2. **The fixture runner runs at `--check`, not `--apply`.** The P11 production-default test
   therefore runs `rmx install-hooks --check` with the knob removed and asserts every fixture
   of the three store units holds (kills M5: the runner reading the production set).
3. **The lane's `tmp_path` is under `/private/var/folders` (the slot's `$TMPDIR`), the sandbox
   under `/private/tmp`.** Both are temp roots; the sandbox's empty knob covers both.
4. **P5 is unchanged, as ruled.** Its fresh set is still a whole-line regex, not order-aware:
   `S=<clone>; S=$(cat f); cd $S` is fresh by P5 (one RED case was rewritten to `S=$HOME/x`),
   and `cd $S …; S=$(mktemp -d)` is fresh too. L341 (3) keeps P5 as it was; not tightened.
5. **P12 moves `$PWD` exports onto the `where:` model.** `cd $X && export
   REFMATRIX_ROOT=$PWD/.refmatrix` from a NO-store cwd now passes (it fired as text): the same
   fail-closed-at-cwd every store unit has under L324 (2). From a store cwd it fires. An
   export into a no-store directory passes (it names no live store). The literal, `$(pwd)`,
   `$HOME` and `~` forms keep the text bind.
6. **A `cd` inside a function body still moves `here` for the calls after the definition**,
   as before the fold (`f() { cd /x; }; git add -A` is judged at `/x`). Pre-existing, unchanged.
7. **Mutants are `git stash create` objects** (each mutation applied, the object made, then
   `git checkout -- src/ .claude/triggers/` restored the tree before the next; the tree was
   clean before every lane run, which runs the object in a fresh worktree).
8. **Incidental: bug-381.** RED showed `git -C $X add -A` in the store tree PASSED
   (`fire[30]`): `-C $X` was resolved to `<cwd>/$X`, a missing directory. Fixed in the same
   commit (dispatch mode: `?cd $X`, fail-closed at cwd).

### The ring's hits on the fix {#ring-accounting}

Re-decided in-process on GREEN 2 (the replay's method: main and subagent envelopes, the dev
tree as cwd, paths as they exist now; hashes only):

| shape | hits | now pass | still fire | why the rest fire |
|---|---|---|---|---|
| P8 | 1 | 1 | 0 | |
| P10 add-all-shared-tree | 8 | 6 | 2 | `1dc6aa83db22` a loop variable (`cd $S/$d`); `9110265c54a6` a top-level `. $B/env.sh` before `P=$B/fresh` |
| P10 dev-rmx-live-store | 9 | 3 | 6 | 4 take `PROJ` from a sourced file (`source …realrun.env; cd $PROJ`); 2 bind `P=$1` in a helper (`RX() { P=$1; … }`) |
| P11 | 1 | 1 | 0 | |
| P12 | 6 | 6 | 0 | |
| P13 | 143 | 143 | 0 | |

The 8 P10 hits that still fire are L341 (3)'s "anything else stays fail-closed": a variable
from a sourced file, a positional parameter, a loop variable. {#ring-accounting-body}

## E lines {#e-lines}

RED `a9589709` (lane `bug380-red`, mini rmxtest2: 17 failed, 51 passed); RED 2 `3410d780`
(lane `bug380-red2`: 2 failed) on GREEN 1. Every new case below failed for the reason its
shape names; every must-fire neighbour already fired at RED and still fires. No existing
expectation was changed. GREEN 1 `2a8d19b2`: `bug380-verify-units` 381 passed,
`bug380-verify-rest` 709 passed, 1 skipped. GREEN 2 `2ff1fda4`: see [[#verify]].

| shape | test (case) | E line at RED | at GREEN |
|---|---|---|---|
| P8 | first-denies[test-output-to-file] pass[34]-[36]; [no-skipped-groups] pass[14], pass[15] | `the unit fired on a pass envelope` | hold |
| P10 | first-denies[dev-rmx-live-store] pass[52]-[57]; [add-all-shared-tree] pass[25], pass[26]; dispatch `var-cd-no-store` | `the unit fired on a pass envelope`; `expected nothing, got b'{"hookSpecificOutput": … "deny"` | hold |
| P10, judged as itself | dev-rmx fire[58]-[60]; add-all fire[28], fire[29]; dispatch `var-cd-into-store`, `var-git-C-into-store` | `not denied with the unit's text (stdout '')`; `no deny: stdout empty` | hold |
| P10, child shell (RED 2) | dev-rmx fire[76], fire[77]; no-store-export pass[29] | `not denied with the unit's text (stdout '')`; `the unit fired on a pass envelope` | hold at GREEN 2 |
| P11 | `test_scratch_store_under_a_temp_root[default]` pass[0]-[2]; `[narrowed]` pass[2], pass[3] | `add-all-shared-tree: pass[0] main@proj 'git add -A': the unit fired on a pass envelope` | hold |
| P12 | first-denies[no-store-export] pass[22]-[24] | `the unit fired on a pass envelope` | hold |
| P13 | `test_first_skills_gate[lane-arg-0]`-`[lane-arg-5]` | `delivered ['lane-verify#checklist']; this call is not one of theirs` | hold |
| bug-381 | add-all fire[30]; dispatch `unresolved-git-C` | `not denied with the unit's text (stdout '')`; `no deny: stdout empty` | hold |

{#e-lines-body}

## Mutations {#mutations}

On `2ff1fda4`, one site each, as `git stash create` objects (trap 7), each run on the file of
its killing test (node ids) in the local lane, bounded by `timeout 600`; every one FAILED its
test, none hung. `__pycache__` under `src/` cleared after the batch (0 left). M1, M2 and M4
are the first M1/M2 runs repeated: the first runner ran under `/bin/bash` 3.2 (no associative
arrays) and sent them the wrong node ids; those two logs were deleted and rerun.

| id | site | mutation | killing test (lane log) | E line |
|---|---|---|---|---|
| M1 | `instructions._scratch` | drop the temp-root check (`return False`) | `test_scratch_store_under_a_temp_root[default]` (`bug380-mut-M1`) | `add-all-shared-tree: pass[0] main@proj 'git add -A': the unit fired on a pass envelope` |
| M2 | `instructions._scratch` | judge the unresolved text (`str(tree)`, no `realpath`) | `[default]` pass[2] (the `/tmp/…` spelling) and `[narrowed]` (the `{sr}/link` symlink fires no more) (`bug380-mut-M2`) | `pass[2] main@clone 'cd /tmp/rmx-…/r/1 && git add -A': the unit fired on a pass envelope` |
| M3 | `shell_calls.calls` | drop the P10 resolution (`once = None`) | `first-denies[dev-rmx-live-store]` (`bug380-mut-M3`) | `dev-rmx-live-store: 18 case(s) do not hold` |
| M4 | `lane-verify-gate.md` | un-anchor the lane head (the old pattern: `lane-…sh` after any of `;&( /` or a pipe) | `test_first_skills_gate[lane-arg-0]` (`bug380-mut-M4`) | `lane-arg-0: delivered ['lane-verify#checklist']; this call is not one of theirs` |
| M5 | `instructions._run_one` | the runner reads the production set (`decide([entry], env)`) | `[default]`'s `--check` leg (`bug380-mut-M5`) | `add-all-shared-tree: its fixtures do not all hold at the production default (… fixtures 4/6 ok)` |
| M6 | `instructions._call_target` | drop the `export` root (`_export_root`) | `first-denies[no-store-export]` fire[26] (`bug380-mut-M6`) | `fire[26] main@clone 'cd …/r && export REFMATRIX_ROOT=$PWD/1/.refmatrix': not denied` |
| M7 | `shell_calls.calls` | bug-381 back (`-C $X` resolved against `here`) | `first-denies[add-all-shared-tree]` fire[30], dispatch `unresolved-git-C` (`bug380-mut-M7`) | `fire[30] main@proj 'git -C $X add -A': not denied`; `no deny: stdout empty` |
| M8 | `shell_calls.calls` | every top-level assignment holds for the line (`if True:`) | `first-denies[dev-rmx-live-store]` fire[61] (`bug380-mut-M8`) | `fire[61] main@proj 'true && S=…/clone; cd $S && …': not denied` |
| M9 | `shell_calls._bound_once` | `source` / `.` / `eval` no longer stop resolution | `first-denies[dev-rmx-live-store]` fire[69], fire[70] (`bug380-mut-M9`) | `fire[69] … '. ./env.sh; cd $S …': not denied` |
| M10 | `shell_calls.calls` | the parent's variables visible in a child shell | `first-denies[dev-rmx-live-store]` fire[76], fire[77] (`bug380-mut-M10`) | `fire[76] … "bash -c 'cd $S && …'": not denied` |

{#mutations-body}

## Verify {#verify}

GREEN 1 `2a8d19b2`: `bug380-verify-units` (mini) 381 passed; `bug380-verify-rest` (local)
709 passed, 1 skipped (the `-q` log names no skip). Final: `bug380-verify-units-final` (mini
rmxtest1) on `2ff1fda4`: 381 passed; `bug380-verify-rest-final` (local rmxtest5) on the merge
`6dc51ae8`: 709 passed, 1 skipped. No `src/`, `.claude/` or `tests/` byte differs between
`2ff1fda4` and `6dc51ae8` (master `56ad0ccd` merged by
`scripts/merge-master.sh`: docs only, one registry conflict resolved by keeping bug-380, 381
and 383; the compiled table regenerated and proven). GMD lint at `6dc51ae8`: 0 errors, 0
warnings. {#verify-body}
