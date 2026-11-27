---
gmd: "0.1"
id: instruction-replay
title: "I1.c replay: the sixteen first units over 30 days of real tool events (AC-7, AC-11), first pass"
tags: [measurement, plan-32, i1, instructions, replay]
metadata:
  node_type: measurement
  created: 2026-11-26
  commit: 6a2f837b
---

# I1.c replay, first pass {#root}

rel: evidence-for -> [[task-I1.c-first-denies#ac-7]]
rel: evidence-for -> [[task-I1.c-first-denies#ac-11]]
rel: depends-on -> [[task-I1.b1-units-and-check]]

The lead's replay of I1.c's sixteen units ([[task-I1.c-first-denies]] AC-7, AC-11) on GREEN's
`6a2f837b`, before window 1. **Verdict: not ready to ship.** Nine pattern bugs (P1-P9) go back to
I1.c's fold. The replay runs again on the fold's head, and this record is updated with it. No hit
is unexplained. {#verdict}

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
