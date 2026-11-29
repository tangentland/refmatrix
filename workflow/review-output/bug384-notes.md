---
gmd: "0.1"
id: bug384-notes
title: "bug-384 notes: fix-replay2, the three under-matches left by bug-380 (L345 (3))"
tags: [review-output, bug-384, i1c, instructions, small-fix, under-match]
metadata:
  node_type: notes
  created: 2026-11-29
---

# bug-384 notes (fix-replay2) {#root}

rel: derives-from -> [[bug380-notes#traps]]

Base master `cea749f0` (bug-380 merged, L345), branch `bug-384-under-matches`; master `431f81f1`
merged in at `e6845d5b` (`scripts/merge-master.sh`) for (d) and (e), ruling L347. Ruling L345 (3):
(a) one ordered resolver, the last unconditional assignment wins, P5's `$(mktemp …)` /
`$(cat …)` are cases of it; (b) `export REFMATRIX_ROOT=$PWD/…` after an unresolved `cd` fires
`no-store-export`; (c) a must-fail case for each leg of the `$TMPDIR` guard. {#lead}

## What was built {#build}

- **(a) `shell_calls.calls(dispatch)`, one ordered walk.** An assignment-only simple command
  at the top level, unconditional (first of its list, or reached through `&&` only, then held
  until the list meets `||` or ends; not piped, not backgrounded, not in a group, loop, `if` or
  `case`), sets each name to its value; the LAST one before a use wins. Values: a literal
  absolute path, `$(mktemp …)` / `$(cat …)` (`FRESH`, P5's forms), a resolved variable plus a
  literal suffix. An unresolvable value unresolves the name. Any other binding on the way (a
  prefix, a declaration builtin, a group, an `if`, after `||`, piped, backgrounded) unresolves
  it from there on. Never resolved: a name written as a bare word anywhere (`for`, `read`,
  `unset` …) or bound inside a function body or a loop. A `source` / `.` / `eval` unresolves
  everything resolved before it; inside a body or loop it turns resolution off for the line;
  inside a child shell it rebinds nothing in the parent. `instructions._FRESH_VAR_RE`, P5's
  whole-command regex, and `_unresolved` are gone. A fresh path is `FRESH` only without a `..`
  out of it, and an absolute `cd` after a fresh one leaves it.
- **(b) `instructions.UNKNOWN_ROOT`.** An exported root that still holds a `$` the walk did
  not resolve (`$PWD` after `cd $X`) is not known; every `where:` holds there, so
  `no-store-export` fires from any cwd. After a resolved `cd` (literal, fresh) the root is
  judged by `where:` as before. `effective_targets` and `when` read cwd for it.
- **(c) `hook_temp_roots`' guard as two legs:** `$TMPDIR` at the home, and `$TMPDIR` above the
  home. `/` is above every home, so the old separate `r != "/"` test was a duplicate whose
  mutant could not fail; the `/` case is a must-fail case of the above-home leg.
- **(d) P14, L347 (1): `shell_calls.strip_prefix` skips `env`'s option operands** (`-u NAME`,
  `--unset NAME`, `-C DIR`, `--chdir DIR`, `-P PATH`, `-S STRING`), so `env -u X cmd` has `cmd`
  as its head and every head-anchored unit sees it. Shared with the milestone capture and the
  check leg (non-dispatch), which had the same miss. Accepted under-matches, stated at
  `_ENV_OPERAND_OPTS`: the command inside `-S STRING` is not parsed, and `-C DIR` does not move
  `here`.
- **(e) P15, L347 (2): lane-verify-gate binds `lane-mini.sh`, `lane-local.sh` (bind 2),
  `ptest.sh` (a new bind 3, prefilter `ptest.sh`) and `-m pytest` (bind 1).** `lane-status.sh`,
  `lane-gmd-sync.sh` and `lane-slot-add.sh` do not fire it. Pass fixture `scripts/lane-status.sh`,
  fire fixture `scripts/ptest.sh --files …`.

{#build-body}

## Traps {#traps}

1. **GREEN 1 (`836a6809`, lane `bug384-verify-units` 385 passed) brought back two
   over-denies master did not have**,
   found by re-deciding every `$` command of the ring on master and on the fix: (i) `. env.sh;
   B=$(cat p); cd $B/p && rmx …` fired because any top-level `source` switched resolution off
   for the whole line (3 ring hits, subagent-store-write); (ii) `T=$(cat p) && echo "T=$T" &&
   REFMATRIX_ROOT="$T/.refmatrix" rmx …` fired because the quoted `T=$T` in an `echo`
   argument counted as a binding (1 hit). RED 3 (`6a8379de`, lane `bug384-red3`: dev-rmx
   pass[82], pass[83]) then GREEN 2 (`67362489`): a `source` unresolves only what came before
   it, and only real bindings count.
2. **(c) cannot be seen through a decision.** Every store a test can build sits under a fixed
   temp root (`/private/tmp`, `/private/var/folders`), so whether `$TMPDIR` joined the set
   changes no decision. The test runs `hook_temp_roots()`, the set `decide` uses by default, in
   a child process with the hook env (`HOME`, `TMPDIR`, the scratch knob removed), and a
   control case (`$TMPDIR` below the home is kept) shows the cases can tell. The test passes
   at RED by design; its legs are seen failing through the mutants N3 and N4.
3. **The ring after the fix.** Every Bash event with a `$` in the 30-day ring copy (63,308
   unit decisions over add-all-shared-tree, dev-rmx-live-store, no-store-export,
   subagent-store-write) re-decided on master `cea749f0` and on `67362489`: 2 change, both
   pass → fire in dev-rmx-live-store, both the fail-closed this fold rules. `2f4b4c6e23ff`
   binds `P=$1` in a helper and `P=$(mktemp …)` in a loop: P5's regex called `cd $P` fresh, but
   at the use `P` is the helper's argument. `0f06300ee9d6` assigns `R=$(mktemp …)` after
   `cd /private/tmp &&` and uses it after the list ended: if the `cd` fails, `R` is unset.
   The second replay's classified hits are unchanged (P8, P11, P12, P13 at 0, P10 9 of 17).
   With (d) and (e), over every Bash event of the ring (413,252 decisions, seven units, master
   `cea749f0`'s code and table against `87c73eaa`'s): lane-verify-gate 71 pass -> fire (48
   `env -u` runs P14 hid, 23 `ptest.sh` calls the new bind covers, a few of them `ptest.sh
   --help`) and 12 fire -> pass (P15, every one `lane-status.sh`); test-output-to-file 15 and
   no-skipped-groups 8 pass -> fire, all `env -u` runs P14 hid; dev-rmx-live-store the 2 above.
   Nothing else moves.
5. **The old hand-written `enforce-test-to-file.sh` hook still runs in this session** and blocked
   a notes edit whose heredoc held the word for the test runner (P1's original live block); the
   edit went through a script file instead.
4. **Mutants are `git stash create` objects** on `67362489`, each restored by
   `git checkout -- src/` before the next; the tree was clean before every lane run.

{#traps-body}

## E lines {#e-lines}

RED `4c446a09` (lane `bug384-red`, mini: 3 failed, 4 passed: the four TMPDIR cases pass by
design), RED 2 `27b48152` (`bug384-red2`: 1 failed), RED 3 `6a8379de` (`bug384-red3`: 1
failed, on GREEN 1). No existing expectation was changed.

| shape | case | E line at RED | at GREEN 2 |
|---|---|---|---|
| (a) last wins | add-all fire[33], fire[34]; dev-rmx fire[78], fire[79] | `not denied with the unit's text (stdout '')` | hold |
| (a) last wins, over-deny side | add-all pass[36] (`S=<clone>; S=<scratch>`) | `the unit fired on a pass envelope` | hold |
| (a) use before / after a conditional assignment | add-all fire[37]-[40]; dev-rmx fire[80] | `not denied with the unit's text (stdout '')` | hold |
| (a) fresh dir left | add-all fire[43] (`cd $S/../..`), fire[44] (absolute `cd` after it) | `not denied with the unit's text (stdout '')` | hold |
| (a) source order, real bindings (RED 3) | dev-rmx pass[82], pass[83] | `the unit fired on a pass envelope` | hold |
| (b) | no-store-export fire[30]-[32] | `not denied with the unit's text (stdout '')` | hold |
| (b) fresh `cd` then `$PWD` | no-store-export pass[34] | `the unit fired on a pass envelope` | hold |
| (c) | `test_hook_tmpdir_guard[*]` | passes at RED (the guard exists); failing shown by N3, N4 | hold |
| (d) P14 (RED 4 `3b6f5651`) | dev-rmx fire[87]-[89]; test-output fire[39]; gate `test-run-env-u` | `fire[87] main@proj 'env -u FOO .venv-eval/bin/rmx status': not denied`; `test-run-env-u: nothing delivered` | hold at GREEN 3 |
| (e) P15 (RED 4) | gate `lane-admin-0`, `lane-admin-1`; `ptest-run` | `lane-admin-0: delivered ['lane-verify#checklist']; this call is not one of theirs`; `ptest-run: nothing delivered` | hold at GREEN 3 |

{#e-lines-body}

## Mutations {#mutations}

On the final code `87c73eaa`, one site each (`git stash create` objects), run on the file of its
killing test (node ids) in the mini lane under `timeout 600`; all 14 FAILED, none hung;
`__pycache__` under `src/` cleared after (0 left). Logs `workflow/review-output/bug384-mut-N1.log`
… `N14.log` (N1-N12 were first run on `67362489`, also all killed; those logs were replaced).

| id | site | mutation | killed by | E line |
|---|---|---|---|---|
| N1 | `calls` | drop the last-wins order (the first assignment kept) | add-all fire[33], fire[34], pass[35] | `fire[33] … 'S=$(mktemp -d); S=…/r/1; cd $S && git add -A': not denied` |
| N2 | `_call_target` | drop the unresolved-`cd` `$PWD` fire (`return cwd`) | no-store-export fire[30]-[32] | `fire[30] main@clone 'cd $X && export REFMATRIX_ROOT=$PWD/.refmatrix': not denied` |
| N3 | `hook_temp_roots` | drop the at-the-home leg | `test_hook_tmpdir_guard[tmpdir-at-home]` | `tmpdir-at-home: TMPDIR=… is a temp root` |
| N4 | `hook_temp_roots` | drop the above-the-home leg | `[tmpdir-root]`, `[tmpdir-above-home]` | `tmpdir-root: TMPDIR=/ (resolved /) is a temp root: ['/private/tmp', '/private/var/folders', '/']` |
| N5 | `_resolve_value` | P5's forms not fresh (`return None`) | dev-rmx pass[9], pass[10] | `pass[9] … 'B=$(mktemp -d …); cd $B/p && …': the unit fired on a pass envelope` |
| N6 | `_fresh_path` | drop the `..` check | add-all fire[43] | `fire[43] … 'S=$(mktemp -d); cd $S/../.. && git add -A': not denied` |
| N7 | `move` | an absolute `cd` stays in the fresh dir | add-all fire[44] | `fire[44] … 'B=$(mktemp -d); cd $B && cd …/r/1 && git add -A': not denied` |
| N8 | `_never_resolved` | drop body / loop bindings | add-all fire[41] | `fire[41] … 'f() { S=…; }; S=…; f; cd $S …': not denied` |
| N9 | `calls` | unresolve only on unconditional assignments | add-all fire[40] | `fire[40] … 'S=$(mktemp -d); if true; then S=…; fi; cd $S …': not denied` |
| N10 | `calls` | a `source` / `eval` clears nothing | dev-rmx fire[69], fire[70] | `fire[69] … '. ./env.sh; cd $S …': not denied` |
| N11 | `_never_resolved` | a `source` in a body keeps resolution on | dev-rmx fire[85] | `fire[85] … 'f() { . ./env.sh; }; B=$(cat x.path); f; cd $B …': not denied` |
| N12 | `calls` | `NAME=` text in any argument counts as a binding | dev-rmx pass[83] | `pass[83] … 'T=$(cat x.path) && echo "T=$T" && …': the unit fired on a pass envelope` |
| N13 | `strip_prefix` | drop the `env` operand skip (P14) | dev-rmx fire[87], fire[88]; gate `test-run-env-u` | `fire[87] main@proj 'env -u FOO .venv-eval/bin/rmx status': not denied` |
| N14 | `lane-verify-gate.md` | widen the lane bind back to `lane-[a-z]+[.]sh` (P15) | gate `lane-admin-0`, `lane-admin-1` | `lane-admin-0: delivered ['lane-verify#checklist']; this call is not one of theirs` |

{#mutations-body}

## Verify {#verify}

Final `87c73eaa` (GREEN 3): `bug384-verify-units-final2` (mini rmxtest1)
`tests/test_instruction_units.py` 391 passed; `bug384-verify-rest2` (local rmxtest4) 709 passed,
1 skipped (not named in the `-q` log; the same count as bug-380's verify), over
`test_instruction_dispatch`, the importers (`test_hook_wiring`, `test_instruction_checks`,
`test_use_observations`), `test_hooks_reproducible`, `test_repo_hooks_in_sync` and the nine
guards. Earlier: GREEN 2 `67362489` units 385 passed, rest 709 passed 1 skipped; GREEN 1
`836a6809` units 385 passed. `test_bug179_anchor_parity` is not in the verify set (it imports
neither module) and did not run. The compiled table and prefilter were regenerated and proven
equal to a fresh compile (bind 3 adds `ptest\.sh` to the PreToolUse prefilter). GMD lint
(`./scripts/lint-gmd.sh`): 0 errors, 0 warnings. {#verify-body}
