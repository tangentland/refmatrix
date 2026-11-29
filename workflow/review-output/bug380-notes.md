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
   because that is where it can build states. `rmx install-hooks --apply` runs every fixture
   in production, so the runner cannot read the production set, or every `store: present`
   fire fixture would turn into a pass and the compile would refuse the units.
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
- no `source`, `.` or `eval` call anywhere in the line (it could rebind anything).

Anything else is unresolved and stays fail-closed at the envelope's cwd (P5, L324 (2)).
{#p10-rule-body}

## Traps {#traps}

(filled as found)

## E lines {#e-lines}

(filled at RED and GREEN)

## Mutations {#mutations}

(filled after GREEN)
