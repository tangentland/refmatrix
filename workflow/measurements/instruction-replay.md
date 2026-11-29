---
gmd: "0.1"
id: instruction-replay
title: "I1.c replay: the sixteen first units over 30 days of real tool events (AC-7, AC-11), first pass"
tags: [measurement, plan-32, i1, instructions, replay]
metadata:
  node_type: measurement
  created: 2026-11-26
  commit: 6a2f837b
  second_pass_commit: 213746e0
  updated: 2026-11-29
---

# I1.c replay, first pass {#root}

rel: evidence-for -> [[task-I1.c-first-denies#ac-7]]
rel: evidence-for -> [[task-I1.c-first-denies#ac-11]]
rel: depends-on -> [[task-I1.b1-units-and-check]]

The lead's replay of I1.c's sixteen units ([[task-I1.c-first-denies]] AC-7, AC-11) on GREEN's
`6a2f837b`, before window 1. **Verdict: not ready to ship.** Nine pattern bugs (P1-P9) go back to
I1.c's fold. The replay runs again on the fold's head, and this record is updated with it. No hit
is unexplained. The second pass (2026-11-29, master `213746e0`) is
[[#second-pass]]: P1-P7 and P9 at 0, P8 and new P10-P13 open, not ready. {#verdict}

## Method {#method}

- **Ring.** A copy of the dev tree's `.refmatrix/stm/*.jsonl`: 73 files, 33,309 tool events, the
  30 days to 2026-11-26. The copy was read under a throwaway root, so no store was opened. The
  user-level ring (`~/.refmatrix/stm`) holds no tool event in the window.
- **Hits.** Hits are counted by `rmx rules replay <unit> --days 30` from the branch's code: the
  unit's tool binds (tool, `match`, `unless`), with each hit given by its sha256 prefix.
- **Classes.** Each hit is then put through `instructions.decide`, the dispatcher's own decision,
  twice: as a main-session envelope and as a subagent envelope.
  - Both envelopes take the dev tree as `cwd`, which a subagent's envelope also carries.
  - `where` is judged on the call's targets (`cd`, `git -C`, a file tool's directory) as they
    exist now.
  - `when` is left out.
- **Labels.** Each hit is then labelled with its class: heredoc body, quoted argument, cut at
  600 characters, not live, or fires live. A hit that fires live is then sorted into real or a
  numbered pattern bug.
- **Files.** Every hit (keys `u` unit, `t` time, `s` session hash, `h` text sha256, `c` class; hashes only) is in
  `workflow/measurements/instruction-replay-hits.jsonl`. No command text is committed, which
  follows the no-raw-text rule for the public repo.

{#method-body}

## Pattern bugs, for the fold {#pattern-bugs}

- **P1 (the dispatcher, `src/`): a `command` pattern matches text the shell does not run.**
  - This covers a heredoc body, a quoted argument, and a `|` inside a quoted regex read as a
    pipe.
  - There are 63 hits across eight units, and one live block on 2026-11-26.
    `enforce-test-to-file.sh` denied the lead's read-only analysis script because its quoted
    regex held the word `pytest`.
  - The fix: match against the command with heredoc bodies and quoted text masked, except a
    heredoc fed to `sh`, `bash` or `zsh`, and the argument of `sh|bash|zsh -c` or `eval`. Those
    are matched as commands, which also closes part of GREEN's flag 5. A quoted assignment value
    is still read as a value (P4).
- **P2 `deploy-from-master`:** `pull --ff-only origin master` passes with `-q` or `--quiet` in
  any order among its flags and with any redirect or pipe after `master`. Ten of its ten live
  hits are the deploy as the lead runs it.
- **P3 `add-all-shared-tree`:** `git add -A`, `--all` or `.` followed by a pathspec passes.
  Bare `add -A`, `add -u` and `commit -a` stay denied.
- **P4 `no-store-export`:**
  - The export bind fires on a value that is a literal path outside a temp root, or that starts
    with `$PWD`, `$(pwd)`, `$HOME` or `~`. It passes another `$VAR` value, or a value under
    `/private/tmp/`, `/tmp/` or `/var/folders/`.
  - The `cp`/`ln` bind fires on a destination that is a literal path outside a temp root.
  - That under-match is stated in the unit: a variable that holds the live path passes.
  - All 18 live hits are sandbox setups or measurement copies, the method `CLAUDE.md` prescribes.
- **P5 (targets):** a `cd` to a variable assigned in the same command from `$(mktemp …)` or
  `$(cat …)` is judged as having no store. Any other unresolved `cd` is judged at the envelope's
  `cwd`, which fails closed. This is the sandbox shape that briefs ask for.
- **P6 (every head that skips assignments):** a `NAME=value` that ends at `;` is an assignment,
  not a command prefix. The optional path before a command may not hold `=`. This affects
  `dev-rmx-live-store`, `subagent-store-write`, `hub-start`, `test-output-to-file` and
  `no-skipped-groups`.
- **P7 `dev-rmx-live-store`:** `--help`, `-h`, `version`, `--version` and `-V` pass, because
  they touch no store.
- **P8 `test-output-to-file`, `no-skipped-groups`:** `pytest --help` and `--version` pass.
- **P9 `version-edit`:** add a `who: subagent` Bash bind for an in-place edit of the version
  line, see [[#version-edit]].
- **GREEN's flag 1, folded with these:** in `commit-before-mutation`, `git`'s
  `not a git repository` reads as not applicable. Every other `git` failure stays counted.

{#pattern-bugs-body}

## Hit classes {#classes}

- **real:** the rule's violation. These stay. The 30-day cost is 14 `git commit -am` or
  `add -u` runs in the dev tree, 9 lead edits of `src/` or `tests/` (a gate), 8 test runs piped
  to a filter, 5 dev-venv `rmx` runs in the dev tree, 4 `--deselect` runs, and 2 `find /` runs.
- **not live:** `where` or `who` passes the call on the live path. These are not hits at
  window 1.
- **unmeasurable:** the ring cuts at 600 characters, so the count is an upper bound.
- **upper bound:** the ring has no agent id and no `when` state.
- **P1 to P8:** the pattern bugs above.

{#classes-body}

## Per unit {#per-unit}

## add-all-shared-tree {#add-all-shared-tree}

scanned 33,309, hits 125.

Verdict by hit class:

- 104 × **not live**: the call acts outside a store tree (a littlebig clone, a sandbox) or the envelope is not the bound agent, so the dispatcher passes it (`where`/`who`, judged by `decide` on the call's targets). e.g. `9a85842a4d95`, `1d8a8d496df1`, `0510e1028747` …
- 14 × **real**: a violation the rule names; the deny (or gate) is right and its `Instead:` line says what to run. e.g. `2b245bf330b3`, `1cd02d67658d`, `6ef1a608e286` …
- 4 × **pattern bug P1**: the match is inside a quoted argument (e.g. a `|` in a quoted regex read as a pipe). e.g. `dcf7db63d893`, `b3649a39ea23`, `ae4fb5cb563e` …
- 3 × **pattern bug P3**: `git add -A <pathspec>`, which stages only the paths named. e.g. `350ae95a8a5a`, `5f5733fe3049`, `8af8d10daf0e`


## deploy-from-master {#deploy-from-master}

scanned 33,309, hits 12.

Verdict by hit class:

- 10 × **pattern bug P2**: the sanctioned deploy pull with `-q` or a redirect after `master`. e.g. `3492407892da`, `4db7089a9c0c`, `b32a825645be` …
- 2 × **pattern bug P1**: the match is inside a heredoc body the shell does not run. e.g. `1f2907ad5865`, `db563390902a`


## deploy-tree-edit {#deploy-tree-edit}

scanned 33,309, hits 0.


## deploy-venv-editable {#deploy-venv-editable}

scanned 33,309, hits 0.


## dev-rmx-live-store {#dev-rmx-live-store}

scanned 33,309, hits 38.

Verdict by hit class:

- 21 × **not live**: the call acts outside a store tree (a littlebig clone, a sandbox) or the envelope is not the bound agent, so the dispatcher passes it (`where`/`who`, judged by `decide` on the call's targets). e.g. `591e91c55c6d`, `4ad19ec577d5`, `4f36722ef3cd` …
- 6 × **pattern bug P6**: an assignment's value (`R=…/.venv-eval/bin/rmx;`) read as a command in command position. e.g. `f1b1c130d6dd`, `7bbb621d369f`, `c7e12bd02803` …
- 5 × **real**: a violation the rule names; the deny (or gate) is right and its `Instead:` line says what to run. e.g. `5912323b1b37`, `4e6f7ba5e57a`, `2623e04916b5` …
- 3 × **pattern bug P7**: `--help` / `version`, which touch no store. e.g. `41083a37e34b`, `0c287025d481`, `01abf4293062`
- 2 × **pattern bug P1**: the match is inside a heredoc body the shell does not run. e.g. `fe2c766a5ece`, `ce935cbbed81`
- 1 × **pattern bug P1**: the match is inside a quoted argument (e.g. a `|` in a quoted regex read as a pipe). e.g. `fef5a4c9c775`


## lead-writes-src {#lead-writes-src}

scanned 33,309, hits 468.

Verdict by hit class:

- 459 × **not live**: the call acts outside a store tree (a littlebig clone, a sandbox) or the envelope is not the bound agent, so the dispatcher passes it (`where`/`who`, judged by `decide` on the call's targets). e.g. `2d43108e9afd`, `2d43108e9afd`, `a2eea7e2f35d` …
- 9 × **real**: a violation the rule names; the deny (or gate) is right and its `Instead:` line says what to run. e.g. `37aece8893ca`, `ca800c64fa21`, `25d005a8f513` …

A gate, not a block: the first call per session is denied with the rule, the retry passes. The count is an **upper bound** (`who: main` is not in the ring).


## no-store-export {#no-store-export}

scanned 33,309, hits 21.

Verdict by hit class:

- 18 × **pattern bug P4**: a sandbox or measurement copy: the value or destination is a temp root or a sandbox variable. e.g. `71f29d42ebca`, `0295aeceb087`, `302e09b73e20` …
- 3 × **pattern bug P1**: the match is inside a heredoc body the shell does not run. e.g. `2191b412a7dd`, `c8551e5932b7`, `7215d6ca9710`


## push-from-deploy {#push-from-deploy}

scanned 33,309, hits 0.


## release-branch-commit {#release-branch-commit}

scanned 33,309, hits 0.


## subagent-store-write {#subagent-store-write}

scanned 33,309, hits 140.

Verdict by hit class:

- 117 × **upper bound**: the ring holds no agent id (and no `when` state), so these are text hits the live `who`/`when` may pass. e.g. `c0cbda69842a`, `1f281bcc1eaf`, `eea6ac2893e7` …
- 9 × **not live**: the call acts outside a store tree (a littlebig clone, a sandbox) or the envelope is not the bound agent, so the dispatcher passes it (`where`/`who`, judged by `decide` on the call's targets). e.g. `0a50c37ecc8f`, `f09935e88de2`, `b6b046a7cb37` …
- 7 × **pattern bug P1**: the match is inside a quoted argument (e.g. a `|` in a quoted regex read as a pipe). e.g. `aa884e9e642c`, `a81c75ed2df7`, `1f9c5824f86b` …
- 7 × **pattern bug P1**: the match is inside a heredoc body the shell does not run. e.g. `be273e5d2f1e`, `b4c6ad7c71a3`, `12bec7367d67` …

The count is an **upper bound**: with no agent id in the ring, every hit is the text of a store write; the sampled hits are the lead's own deploy and hub commands (main), which the unit never denies.


## version-edit {#version-edit}

scanned 33,309, hits 0.

`bind[0].match.new_string` and the Write bind's `content` are **unmeasurable**: the ring stores neither, so those binds are left out of the hit count. Read **by hand** instead (AC-11): the window holds **no** Edit, MultiEdit or Write of `pyproject.toml` or `src/refmatrix/__init__.py` (the ring's last such Edit is 2026-09-06). Git shows 12 version bumps in the window (0.80.2 to 0.86.0), every one by the lead's Bash `sed -i` in the dev tree at release, which this unit does not bind and should not deny. **Gap P9:** a subagent's Bash in-place edit of the version line (`sed -i`, `perl -pi`, a Python write) is not bound; the fold adds a `who: subagent` Bash bind reusing `commit-before-mutation`'s in-place-edit head. The count is an **upper bound** (`who`).


## find-from-root {#find-from-root}

scanned 33,309, hits 2.

Verdict by hit class:

- 2 × **real**: a violation the rule names; the deny (or gate) is right and its `Instead:` line says what to run. e.g. `4cc27a3d5f99`, `25b61ccbec3e`

Both hits are `find / …` from the dev tree.


## hub-start {#hub-start}

scanned 33,309, hits 0.

D4: the second pattern (a repeated `launchctl kickstart -k` of the hub) has **0** calls in the window; the ring's 101 such calls are all before 2026-10-27. It does not ship.


## commit-before-mutation {#commit-before-mutation}

scanned 33,309, hits 1831.

Verdict by hit class:

- 1706 × **upper bound**: the ring holds no agent id (and no `when` state), so these are text hits the live `who`/`when` may pass. e.g. `084bc3de6ba1`, `caf9eeeeaa60`, `1f281bcc1eaf` …
- 125 × **unmeasurable**: the ring cuts the detail at 600 characters, before the `| tee` or redirect the `unless` reads; an upper bound. e.g. `e5b9370c75a8`, `9b3b56f5f163`, `f2e166bee59b` …

The count is an **upper bound** twice over: the ring holds neither the agent (`who: agent:ch-test-engineer`) nor the tree's state at the call (`when: git-dirty`). Every Edit or Write outside `tests/` matched by text. GREEN's flag 1 (a non-repo path counted as a dispatcher failure) is real here: the scratchpad files among these hits would each count one failure; the fold reads `not a git repository` as not applicable.


## no-skipped-groups {#no-skipped-groups}

scanned 33,309, hits 4.

Verdict by hit class:

- 4 × **real**: a violation the rule names; the deny (or gate) is right and its `Instead:` line says what to run. e.g. `34ff30821404`, `6ac09ba616ad`, `73924f46d7eb` …

All four are `--deselect` runs in littlebig clones (R056).


## test-output-to-file {#test-output-to-file}

scanned 33,309, hits 151.

Verdict by hit class:

- 114 × **unmeasurable**: the ring cuts the detail at 600 characters, before the `| tee` or redirect the `unless` reads; an upper bound. e.g. `cca8dc5e5acb`, `0ee6a0173684`, `5d9e8c706363` …
- 22 × **pattern bug P1**: the match is inside a quoted argument (e.g. a `|` in a quoted regex read as a pipe). e.g. `0ab92fac5526`, `6dbbf515e181`, `4b01c133bb38` …
- 8 × **real**: a violation the rule names; the deny (or gate) is right and its `Instead:` line says what to run. e.g. `235900d0a723`, `1ebc23634dab`, `e1c294de5070` …
- 6 × **pattern bug P1**: the match is inside a heredoc body the shell does not run. e.g. `1c358bd2e127`, `209515f6fdb1`, `e30afe17b108` …
- 1 × **pattern bug P8**: `pytest --help`, not a test run. e.g. `9dfff273fd26`


## What the replay cannot see {#limits}

- The ring holds no agent id. Every `who`-bound unit's count is an upper bound.
- The ring holds no git state at the call. `commit-before-mutation`'s `when` is not evaluated.
- The ring holds no `new_string` or `content`. For `version-edit`, see [[#version-edit]].
- Each event's detail is cut at 600 characters, so a long command's `| tee` is not seen: 239 hits.
- `where` is judged on paths as they exist today. A sandbox deleted since then reads as no store,
  which is the live answer for a sandbox.

{#limits-body}

## Next {#next}

1. The P1-P9 and flag-1 fold, RED then GREEN, in I1.c's clones.
2. This replay runs again on the fold's head. Each pattern-bug class must fall to 0, and the
   real classes must keep their counts.
3. This record is updated with that run, and window 1 follows.

{#next-body}

## Second pass {#second-pass}

rel: derives-from -> [[#method]]
rel: evidence-for -> [[task-I1.c-first-denies#ac-7]]
rel: depends-on -> [[agent-brief-replay-i1c2]]

replay-i1c2's replay on master `213746e0` (0.88.0: the I1.c merge `8485195d` with folds 1-4,
bug-351's merge `92386eaf`, I1.d and I1.e), 2026-11-29. **Verdict: not ready for window 1.**
P1-P7 and P9 are at 0 and flag 1 is closed, but P8 keeps its one hit, and the run finds four new
pattern bugs, P10-P13. Every one of them over-denies a harmless call. None lets an unsafe call
pass. {#second-verdict}

### Method, second pass {#second-method}

- **Ring.** A copy of the dev tree's `.refmatrix/stm/*.jsonl` under a throwaway root: 75 files,
  40,363 tool events in the 30 days to 2026-11-29 05:05. The window covers every first-pass hit
  (the earliest is 2026-11-08) plus 2.6 days after the first pass. No store was opened.
- **Hits.** `rmx rules replay <unit> --days 30` through `python -m refmatrix.cli`, with
  `REFMATRIX_ROOT` set on that one process only, gave 6,863 hits. The units came from the
  clone's layers. The classifier calls `instructions.replay` in-process, and its hit set equals
  the CLI's, hash for hash.
- **Classes.** These follow the first pass's method: `decide` runs twice per hit, as a main
  envelope and as a subagent envelope (with each `agent:` type the unit binds), both with the dev
  tree as `cwd`.
  - `when: git-dirty` is left out, as before.
  - `copy-into-worktree` (L290 (3)) is a path state, so it is judged on paths as they exist now,
    as `where` is.
  - A first-pass hit is matched to this pass by unit, time, session hash and text hash, so each
    first-pass class can be followed to its class now.
- **Units.** The sixteen first-pass units, plus the seven `gate` units I1.d added (the 
  first-pass method's treatment of `lead-writes-src`). No `deny` or `ask` unit has been added
  since the first pass. I1.e's units are PostToolUse checks, which neither deny nor ask, so they
  are not replayed.
- **File.** `instruction-replay-hits.jsonl` now holds this pass's 6,863 hits, with the same
  keys and hashes only.

{#second-method-body}

### P1-P9 and flag 1, now {#second-closed}

| class | first pass | now | closed by |
|---|---|---|---|
| P1 heredoc / quoted text | 63 | 0 | `0095d77e` (command view), `364734f5` (per-call match, L290 (2)). 58 of the 63 are no longer hits; 1 is not live; 4 are now `cut at 600` (their own call is a test run cut before its `tee`) |
| P2 deploy pull | 10 | 0 | `0095d77e`, `364734f5` (L290 (1) forms) |
| P3 `add -A <pathspec>` | 3 | 0 | `0095d77e`. Hit `5f5733fe3049` also runs a bare `git add -u`, which now fires as **real** |
| P4 sandbox export / copy | 18 | 0 | `0095d77e` (export rule), `364734f5` (S3, `copy-into-worktree`). 17 are no longer hits and 1 is not live |
| P5 fresh-variable `cd` | (in `decide`) | 0 for `$(mktemp …)` and `$(cat …)` roots | `0095d77e`. The rest is P10 |
| P6 assignment as head | 6 | 0 | `0095d77e` |
| P7 `rmx --help` / `version` | 3 | 0 | `0095d77e`, `72aeda24` (c2-S1, L320 (2)), `4b45b47c` (redirect after help, bug-351) |
| **P8 `pytest --help`** | 1 | **1** | not closed: `9dfff273fd26` is `pytest --help` followed by more arguments. test-output-to-file exempts help only when it is followed by the end, an operator or a redirect, so it does not have c2-S1's "anywhere in the call's words" |
| P9 subagent version bump | gap | bound | `0095d77e`, L289 (6). 12 upper-bound hits; all are the lead's release `sed -i` bumps (2 of them in a sandbox), which pass the lead live |
| flag 1 `not a git repository` | stated | closed | `0095d77e` with its RED case (L289 (2)). The replay leaves `when` out, so the ring cannot measure it |

{#second-closed-body}

### New pattern bugs {#second-new}

- **P10 (targets: a sandbox root held in a variable).** `decide` cannot resolve a `cd $S/…` or a
  `REFMATRIX_ROOT=$P/…` when the variable holds a literal temp path (`S=/private/tmp/…`) or is
  derived from a fresh one (`P=$S/p` after `S=$(mktemp -d …)`, or the body of an `RX() { … }`
  helper). The call is then judged at the envelope's `cwd` and fails closed, as P5 and L324 (2)
  rule ("a `$S` root stays fail-closed").
  - 17 hits: 8 in `add-all-shared-tree` (a `git init` + `git add -A` sandbox) and 9 in
    `dev-rmx-live-store` (the dev rmx on a sandbox store, the method `CLAUDE.md` prescribes).
  - 7 of the 9 are the lead's own real-run sandboxes on 2026-11-26 and 2026-11-29.
  - This is the ruled behaviour, now measured. It needs a ruling: accept the cost as stated, or
    have P5 resolve a literal or derived assignment made earlier in the same command.
- **P11 (`where: store` on a scratch store).** A throwaway store under a temp root
  (`/private/tmp/…/p/.refmatrix`, made by `mkdir`) counts as a store tree, so `git add -A` in a
  fresh `git init` sandbox fires `add-all-shared-tree`. 1 hit, `ed3ec7cbd09d`. Needs a ruling on
  whether a store under a temp root is a shared tree.
- **P12 `no-store-export`: `$PWD` is not expanded.** The export bind matches `$PWD` as text, so
  `cd /private/tmp/… && env -i bash -c '…; export REFMATRIX_ROOT=$PWD/.refmatrix; rmx …'` fires.
  That command exports into a child shell of one process, at a temp root. bug-351 expanded
  `$PWD` to the call's `here` for assignment targets (r4-S1), but not in this bind. 6 hits, all
  one agent's sandbox on 2026-11-28/29. Small fix: the same expansion, and a temp-root `here`
  passes.
- **P13 `lane-verify-gate`: heads not anchored.** The lane bind's `(^|[;&|( /])lane-…[.]sh`
  matches a lane script named as an argument (`cat scripts/lane-local.sh`, `sed -n … `,
  `grep … scripts/lane-local.sh`). The `-m +pytest` alternative matches anywhere in a call's
  words. 143 text hits in 4 sessions. It is a gate that fires once per main session, so the cost
  is a checklist on a read, and that read uses up the session's one delivery before the real
  lane run. Small fix: anchor both at the call's head, as L290 (2) anchors the deny heads.

{#second-new-body}

### Per unit, first pass and now {#second-per-unit}

| unit | first pass | now |
|---|---|---|
| add-all-shared-tree | 125: 104 not live, 14 real, 4 P1, 3 P3 | 174: 148 not live, **17 real**, 8 P10, 1 P11 |
| deploy-from-master | 12: 10 P2, 2 P1 | 2,873: all not live. The bind now covers every state-changing `git` verb, and none ran in the deploy tree |
| deploy-tree-edit | 0 | 0 |
| deploy-venv-editable | 0 | 0 |
| dev-rmx-live-store | 38: 21 not live, 6 P6, 5 real, 3 P7, 3 P1 | 24: 11 not live, **4 real**, 9 P10 |
| lead-writes-src (gate) | 468: 459 not live, 9 real | 544: 529 not live, **15 real** |
| no-store-export | 21: 18 P4, 3 P1 | 12: 6 not live, 6 P12 |
| push-from-deploy | 0 | 17: all not live (the wider `push` bind, all outside the deploy tree) |
| release-branch-commit | 0 | 0 |
| subagent-store-write | 140: 117 upper bound, 9 not live, 14 P1 | 146: 138 upper bound, 8 not live |
| version-edit | 0 (gap P9) | 12: all upper bound (see P9) |
| find-from-root | 2 real | **2 real** |
| hub-start | 0 | 0 |
| commit-before-mutation | 1,831: 1,706 upper bound, 125 cut at 600 | 320: all upper bound. S2 (L290 (6)) binds only the `src/` edits of ch-test-engineer and ch-bsd |
| no-skipped-groups | 4 real | **4 real** |
| test-output-to-file | 151: 114 cut, 28 P1, 8 real, 1 P8 | 199: 158 cut, **40 real**, 1 P8 |
| brief-gate (I1.d) | not built | 16 real, 2 sessions |
| bsd-pass-gate (I1.d) | not built | 0 |
| dispatch-red-green-gate (I1.d) | not built | 16 real, 2 sessions |
| mutation-loop-gate (I1.d) | not built | 464: 281 real, 183 cut, in 11 sessions. Every `sed -i` or `perl -i` outside `tests/` fires it; that is its stated scope |
| lane-verify-gate (I1.d) | not built | 2,011: 1,868 real, 143 P13, in 11 sessions |
| release-deploy-gate (I1.d) | not built | 17: 12 real (8 sessions), 5 not live |
| release-version-gate (I1.d) | not built | 12: 9 real (6 sessions), 3 not live |

A gate fires once per session, so its live cost is its session count, not its hit count. The
`who: main` units remain upper bounds, because the ring holds no agent id. {#second-per-unit-body}

### Real classes, kept or explained {#second-real}

- **add-all-shared-tree 14 → 17.** All 14 are kept. The 3 added are bare `git add -u` calls in
  the dev tree:
  - one in the line the first pass labelled P3 (`5f5733fe3049`);
  - two from 2026-11-26 that the first pass's text match did not hit.
- **dev-rmx-live-store 5 → 4.** Four are kept. The fifth (`5912323b1b37`) is a `rmx … --help`
  piped to `head`, which the first pass counted as real. It was a P7 shape, and it now passes.
- **lead-writes-src 9 → 15.** All 9 are kept. The 6 added are the lead's edits of `src/` and
  `tests/` in the dev tree on 2026-11-29, after the first pass.
- **test-output-to-file 8 → 40.** All 8 are kept. The 32 added are test runs piped through
  `tail`, `grep` or `cut` before their `tee` or `>>` file, from 2026-11-09 to 11-24.
  - Fold 3 (L302; c2-M1, L320 (3)) counts a filter before the file as filtering.
  - The first pass's `unless` read any `| tee` on the line as captured.
  - These are the first pass's "8 test runs piped to a filter" class, now counted in full.
- **find-from-root 2, no-skipped-groups 4:** kept.

{#second-real-body}

### Before window 1 {#second-next}

1. **One small fix (one agent, test then fix):**
   - P8: test-output-to-file and no-skipped-groups take c2-S1's help rule;
   - P12: `$PWD` is expanded to the call's `here` in `no-store-export`;
   - P13: `lane-verify-gate`'s heads are anchored at the call's start.
2. **A ruling on P10 and P11:** accept the sandbox fail-closed as stated, or resolve literal and
   derived sandbox roots and exempt temp-root stores.
3. A re-replay of the five affected units (add-all-shared-tree, dev-rmx-live-store,
   no-store-export, test-output-to-file, lane-verify-gate) on the fix's sha. When P8 and P10-P13
   are at 0 or ruled, window 1 can go.

{#second-next-body}

### Third pass, the five units {#third-pass}

rel: derives-from -> [[#second-method]]
rel: depends-on -> [[ledger-rulings#rulings]]

This pass re-replays the five units [[#second-next]] named, on master `cea749f0` (bug-380's
merge, code `2ff1fda4`), 2026-11-29, under rulings L341 and L345. **Verdict: ready for window
1.** P8, P11, P12 and P13 are at 0. P10's 17 hits split into 9 that now resolve and 8 that are
ruled fail-closed (L345 (2)). Every real class is kept or explained. The pass finds one new
pattern bug, P14, which misses calls it should catch; it blocks no harmless call and was already
in the code before the fold. It also finds one gate over-match, P15, which cost nothing in this
window. Neither is an over-deny, and L341 (1)'s condition for window 1 is met. {#third-verdict}

- **Method.** The same as [[#second-method]], on the same ring copy, with `now` pinned to the
  copy's time (2026-11-29 05:05:30) so the window is the second pass's.
  - `decide` runs at its production default, `temp_roots` = this process's roots (`/private/tmp`,
    `/private/var/folders` and `$TMPDIR`); the scratch-roots knob is unset.
  - The CLI replay and the in-process classifier agree on all 2,184 hits.
  - The hits, hashes only, are in `workflow/measurements/instruction-replay-hits-third.jsonl`.
    `instruction-replay-hits.jsonl` stays the second pass's evidence.

{#third-method}

| unit | second pass | now |
|---|---|---|
| add-all-shared-tree | 174: 148 not live, 17 real, 8 P10, 1 P11 | 174: 155 not live, **17 real**, 2 ruled fail-closed |
| dev-rmx-live-store | 24: 11 not live, 4 real, 9 P10 | 24: 14 not live, **4 real**, 6 ruled fail-closed |
| no-store-export | 12: 6 not live, 6 P12 | 12: all not live |
| test-output-to-file | 199: 158 cut, 40 real, 1 P8 | 198: 158 cut, **40 real** (the P8 hit is no longer a hit) |
| lane-verify-gate | 2,011: 1,868 real, 143 P13 (11 sessions) | 1,776: 1,764 real, 12 P15 (11 sessions) |

{#third-table}

- **The pattern bugs now:**
  - **P8:** 0.
  - **P10:** 9 of 17 resolve (L341 (3)): 6 in add-all-shared-tree and 3 in dev-rmx-live-store
    are now not live. The 8 that still fire are a sourced env file, a helper's `P=$1`, a loop
    variable, or a derive after a `source`. They are **ruled fail-closed** (L345 (2)).
  - **P11:** 0. The scratch store is not live (L341 (2)).
  - **P12:** 0. All 6 are not live.
  - **P13:** 0. The 143 argument hits are no longer hits.
- **New, P14: `env -u NAME` hides the command after it.**
  - The call view drops `env` and its flags, but keeps the `-u` flag's operand as the call's
    first word. So `env -u X <cmd>` presents `X <cmd>`, and no head-anchored pattern matches.
  - It was in the code before the fold (the same call view at `213746e0`). The second pass could
    not see it: `lane-verify-gate`'s unanchored `-m +pytest` matched these calls anyway, and the
    deny units' replay uses the same call view.
  - It reaches every head-anchored deny. On `dev-rmx-live-store`, `env -u REFMATRIX_ROOT
    .venv-eval/bin/rmx …` in the dev tree is a pass that should be a deny (0 such calls in the
    ring).
  - In the ring it hides 32 lane-verify-gate test runs and 1 test-output-to-file deny (1
    session).
  - The fix: the call view skips the operand of `-u` (and of `-C` / `-S` where `env` takes one).
    With that, every head-anchored unit sees the command.
- **New, P15: `lane-verify-gate` fires on `scripts/lane-status.sh`.** That is a status read, not a
  run. 12 hits in 2 sessions, and none was the first gate hit of its session, so it cost nothing
  here. The lead rules it in scope, or the lane bind names the run scripts only.
- **Real classes:**
  - add-all-shared-tree 17, dev-rmx-live-store 4 and test-output-to-file 40 are kept, hash for
    hash.
  - lane-verify-gate goes from 1,868 to 1,764 (−104). Of those, 12 are P15. The other 92 are no
    longer hits:
    - 41 name a lane script or `pytest` only as an argument. They are P13's shape, and the second
      pass's narrower P13 test had labelled them real.
    - 32 are test runs hidden by P14.
    - 19 are `$P -m pytest` or `$PY -m pytest` runs, the variable-head under-match that L289 (4)
      states for P6.
  - No session lost its gate: 11 sessions before, 11 now.

{#third-findings}

- **Window 1.** It goes to the user (L341 (1)). P14 follows as a small fix, since it misses calls
  rather than denying good ones; it should land before a later window adds more head-anchored
  denies. P15 needs a one-line ruling.

{#third-next}
