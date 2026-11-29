---
gmd: "0.1"
id: i1c-red-notes
title: "I1.c RED notes for GREEN: tests by AC, E lines at the RED sha, mutations, traps"
tags: [red-notes, plan-32, i1, instructions, deny, units]
metadata:
  node_type: report
  created: 2026-11-26
  author: red-i1c
---

# I1.c RED notes {#root}

rel: depends-on -> [[task-I1.c-first-denies]]
rel: depends-on -> [[agent-brief-red-wave-1126]]
rel: depends-on -> [[i1b3-red-notes]]

**Current RED: `84a37478`, rebased onto I1.b3's fold head `94c6c95e` (L279)**; lane `workflow/review-output/i1c-red-84a37478.log`, 5 files: 51 failed, 270 passed, 1 skipped (the 49 below plus `test_deny_who_where[relative-into-store]` and `[relative-out-of-store]`). Against the pre-rebase run the normalised E lines differ only by the new MultiEdit fire case and the relative cases: the fold's B1 marker and B2 sort changed none. Before the rebase: RED tests at `4bcfb675` (first commit `409842b8`; L278 (8)'s relative cases added at
`2dd54ca1`, lane `i1c-red-2dd54ca1.log`: 51 failed, 107 passed on the two RED files) on branch `task-I1.c-first-denies` (clone
`/Volumes/littlebig/refmatrix-red-i1c`, base `610fd70b` = master `51dc7c86` + I1.b3 GREEN
`7b6c8bef`). Tests only; nothing in `src/` changed. Lane logs (`scripts/lane-local.sh`):
`workflow/review-output/i1c-red-5bedf8b0.log` (5 files: 49 failed, 180 passed, 1 skipped, the
pinned clone-only skip of `test_repo_hooks_in_sync.py`) and `i1c-red-409842b8.log` (the two RED
files: 49 failed, 103 passed). Every pre-existing test passes at the RED sha. {#where}

A scratch branch (`scratch-i1c-mutations`, never to merge) holds reference units for all sixteen
and a D3 clause, written only to prove the tests can pass and to run the mutation pass. There
every test passes but `test_replay_record_covers_first_denies[record]` (the lead's replay
record): `workflow/review-output/i1c-scratch-1e3d70ce.log`, 1 failed, 232 passed; after L278 (8), `i1c-scratch-4f9c745b.log` (two RED files): 1 failed, 168 passed. The
reference units are not GREEN's; GREEN writes its own. {#scratch}

## Tests and E lines by AC {#e-lines}

All in `tests/test_instruction_units.py` unless named. The E lines are from
`i1c-red-5bedf8b0.log`.

| test | AC | E line at RED | passes when |
|---|---|---|---|
| `test_first_denies_fire_and_pass[<16 units>]` | #units, AC-2, AC-4, AC-5 (deny half), risks 3 and 6, M2 | `<uid>: N case(s) do not hold:` then `<uid>: not in the compiled table: no unit file at …` and, per fire case, `fire[i] <form>@<dir> '<call>': not denied with the unit's text (stdout '')` and `want one \`denied\` row of <uid>, got []`. No pass case fails at RED. | the unit exists in its layer and, through the generated dispatcher, denies every fire case (one `denied` row, `gated` for the gate) and delivers on no pass case, with no counted failure |
| `test_first_denies_inventory[<16 units>]` | AC-1 (layer), AC-8, D2, risk 3, risk 4, AC-3 / AC-4 shape | `<uid>: no unit file at <layer path>/<uid>.md (layer L\|T\|P)` | the file is at its layer path; deny (gate: inject, every bind `mode: gate`) on PreToolUse; `census` names the row; packaged units carry `metadata.version: 1.0.0`; every bind has a prefilter; compiled text <= 600 B with an `Instead:` line; AC-3's three `repo:` fixtures; AC-4's `cd ` fire and pass for the two Bash units |
| `test_practice_tdd_pack` | D2 | `D2: no …/templates/practices/tdd/practice.md` | `practice.md`, id `practice-tdd`, an anchor per unit, slots `test-run` and `proof` named, `H1.d` named for the unfilled slots, lint clean |
| `test_this_checkouts_local_units[<11 local units>]` | AC-1 (local) | `<uid>: want one local unit file in …/.claude; found []` | the unit file in `.claude/triggers/`; the checkout's whole local layer compiles; every fixture passes the runner and the generated command |
| `test_lead_writes_src_gate_passes_on_the_retry` | AC-6 | `lead-writes-src is not in the compiled table` | first Edit of the store tree's `src/` denied with the text, the retry prints nothing, ledger `gated`, `suppressed_once` |
| `test_replay_record_covers_first_denies[record]` | AC-7, AC-11 | `AC-7: no replay record at …/workflow/measurements/instruction-replay.md` | the lead's record in the pinned shape (trap 15); the three `planted-*` cases pass at RED and prove the check fails |
| `tests/test_instruction_dispatch.py::test_deny_who_where[file-tool]` | AC-10, M1 | `AssertionError: no deny: stdout empty; stderr ''` | D3: an Edit with `cwd` in the store tree and the file in a no-store dir is denied |
| `test_deny_who_where[file-tool-reverse]` | AC-10, M1 | `file-tool-reverse: expected nothing, got b'{… "permissionDecision": "deny" … dispatch-deny-edit-no-store …'` | the reverse passes |
| `test_deny_who_where[file-tool-write-new-dir]` | AC-10 (trap 4) | `AssertionError: no deny: stdout empty; stderr ''` | a Write into a directory that does not exist yet is judged at its nearest existing ancestor |
| `test_deny_who_where[relative-into-store]` | D3, L278 (8) | `AssertionError: no deny: stdout empty; stderr ''` (log `i1c-red-2dd54ca1.log`) | a relative `inner/pyproject.toml` from a no-store `cwd` whose `inner/` is a store tree is joined to `cwd` and denied |
| `test_deny_who_where[relative-out-of-store]` | D3, L278 (8) | `relative-out-of-store: expected nothing, got b'{… "deny" … dispatch-deny-edit-store …'` | `../…/elsewhere/pyproject.toml` from the store tree is joined, NORMALISED, and passes |
| `test_deny_who_where[relative-in-store]`, `[relative-no-store]` | D3, L278 (8) | pass at RED: with the file in `cwd`, joining and reading `cwd` agree. They are L278's named pair and kill O4 (`relative-no-store`) | stay green |

AC-2's seen-failing list is the first row's E lines: at RED every fire case of every unit goes
through the generated command and is not denied. AC-5's second half
(`test_enforce_entries_follow_scripts_on_disk`) and AC-9's `--check`
(`test_repo_hooks_in_sync.py`) are existing tests; GREEN regenerates
`.claude/rmx-instructions.json` and its prefilter sidecar. {#e-lines-notes}

### Pre-existing tests changed {#changed}

The packaged units compile into every project, so six pieces of the I1.b1 / I1.b3 tests had
to change before GREEN can ship one. All of them pass at RED and on the scratch branch:

- `test_apply_compiles_local_units`: the compiled ids are the local samples plus exactly the
  packaged units.
- `tests/test_hooks_reproducible.py::test_check_compiled_file_absent`: runs on a release that
  ships no unit (`build_overlay_site(strip_packaged=True)`); a zero-unit project exists only
  there now.
- `tests/test_hook_wiring.py::_tool_entries_follow_the_units`: counts the package's own delivery
  events. With packaged denies, "a context-unverified project renders no PreToolUse entry" is
  no longer observable in a real project.
- After the rebase onto the fold (which carries H1.b's stack-gated pack cells, compiled only
  where their stack is): `test_apply_compiles_local_units` asserts every local sample is
  compiled and every other compiled id is a packaged unit, and
  `test_hooks_reproducible.py::test_check_classes[sidecar-stale-removed]` runs on a release that
  ships only the one packaged rule (`_overlay_rule_only`), since packaged denies keep the
  sidecar live in every project.
- `_through_the_command` (AC-10 harness): a `pass` envelope proves THIS unit does not fire (its
  text absent, no delivery row of its id); another compiled unit may deliver on the same call.

{#changed-list}

## Mutations {#mutations}

Each mutant got its own branch (`mut-<name>`), cut from the scratch base `1e3d70ce` (the
reference units plus the D3 clause). Each was restored by `git checkout` back to that base, and
`__pycache__` was cleared after the batch. Each mutant ran `tests/test_instruction_units.py`
and `tests/test_instruction_dispatch.py` on the lane, with logs at
`workflow/review-output/i1c-mut-<name>.log`. The base fails only
`test_replay_record_covers_first_denies[record]` (the lead's record), so that test is left out
of the kill lists. There are no survivors. {#mut-how}

| # | mutation (alone) | killed by (`test_instruction_units.py` unless named) |
|---|---|---|
| M1 | the D3 file-tool clause removed (`where` / `when` read `cwd`) | `test_deny_who_where[file-tool]`, `[file-tool-reverse]`, `[file-tool-write-new-dir]` (dispatch); `test_first_denies_fire_and_pass[lead-writes-src]`, `[version-edit]`, `[commit-before-mutation]`. RED's HEAD is this mutant. |
| M2a | `deploy-from-master`: `unless` (`pull --ff-only origin master`) removed | `test_first_denies_fire_and_pass[deploy-from-master]`, `test_this_checkouts_local_units[deploy-from-master]` |
| M2b | `test-output-to-file`: `--collect-only` dropped from `unless` | `test_first_denies_fire_and_pass[test-output-to-file]` |
| M2c | `add-all-shared-tree`: `where: store` removed | `test_first_denies_fire_and_pass[add-all-shared-tree]`, `test_this_checkouts_local_units[add-all-shared-tree]` |
| M2d | `subagent-store-write`: `who: subagent` removed | `test_first_denies_fire_and_pass[subagent-store-write]`, `test_this_checkouts_local_units[subagent-store-write]` |
| M2e | `release-branch-commit`: the boundary after `release` removed | `test_first_denies_fire_and_pass[release-branch-commit]`, `test_this_checkouts_local_units[release-branch-commit]` |
| M2f | `no-skipped-groups`: `\bnot\b` loosened to `not` | `test_first_denies_fire_and_pass[no-skipped-groups]` (`-k test_notify_on_save`) |
| M2g | `lead-writes-src`: `who: main` removed | `test_first_denies_fire_and_pass[lead-writes-src]`, `test_this_checkouts_local_units[lead-writes-src]` |
| M2h | `commit-before-mutation`: `when: git-dirty` removed | `test_packaged_unit_fixtures[commit-before-mutation/pass[0]]`, `[…/pass[1]]`, `test_first_denies_fire_and_pass[commit-before-mutation]` |
| M2i | `version-edit`: the `^\s*` line anchor dropped | `test_first_denies_fire_and_pass[version-edit]` (`target-version`) |
| O1 | `_who`: `agent:<type>` accepts any agent | `test_first_denies_fire_and_pass[commit-before-mutation]` (pass[11], another agent type); also `[deploy-tree-edit]` (a counted failure) |
| O2 | `_when`: `git status` without the pathspecs | `test_packaged_unit_fixtures[commit-before-mutation/pass[1]]`, `test_first_denies_fire_and_pass[commit-before-mutation]` (only tests/ dirty) |
| O3 | D3 without the nearest-existing-ancestor walk | `test_deny_who_where[file-tool-write-new-dir]` (dispatch), `test_first_denies_fire_and_pass[lead-writes-src]`, `test_this_checkouts_local_units[lead-writes-src]` |
| O4 | D3 resolves a relative `file_path` against the process cwd | `test_packaged_unit_fixtures[dispatch-deny-edit-no-store/fire[0]]`, `[…/pass[0]]`, `test_this_checkouts_local_units[lead-writes-src]`, `[version-edit]` |
| O4b | the same, rerun on the L278 (8) cases (`i1c-mut-O4b-d3-relative-to-process.log`) | `test_deny_who_where[relative-no-store]`; `test_packaged_unit_fixtures[dispatch-deny-edit-store/fire[0]]`, `[…/pass[0]]`, and the `dispatch-deny-edit-no-store` pair |
| O9 | the `cwd` join left unnormalised (`<cwd>/../../x`): `store_tree` walks its `..` parents back into the store tree. The first scratch D3 had exactly this bug (`i1c-scratch-fc084a02.log`). | `test_deny_who_where[relative-out-of-store]` |
| M3 | `version-edit`: MultiEdit dropped from its tool (L279, T19) | `test_first_denies_fire_and_pass[version-edit]` fire[9] (`i1c-mut-M3-ve-no-multiedit.log`) |
| O10 | `_input_matches` reads no key inside `edits[*]` (the scratch's MultiEdit support) | `test_first_denies_fire_and_pass[version-edit]` fire[9] (`i1c-mut-O10-no-edits-lookup.log`) |
| O5 | `_input_matches` ignores `unless` | 10 tests, among them `test_first_denies_fire_and_pass[deploy-from-master]`, `[test-output-to-file]`, `[commit-before-mutation]` |
| O6 | the gate's once entry never suppresses | `test_lead_writes_src_gate_passes_on_the_retry`; I1.b3's `test_gate_once[*]` |
| O7 | `--root X` not followed | `test_first_denies_fire_and_pass[dev-rmx-live-store]`; I1.b3's `test_deny_who_where[root-flag-no-store]` |
| O8 | a leading `cd X &&` not followed | `test_first_denies_fire_and_pass[dev-rmx-live-store]`, `[subagent-store-write]`, `[add-all-shared-tree]`, `test_this_checkouts_local_units[add-all-shared-tree]`, `[subagent-store-write]`; I1.b3's cd / git-C cases |

Mutants after GREEN: M2 is a contract on GREEN's units. Each RED case holds whatever pattern
GREEN writes, and `test_this_checkouts_local_units` / `test_packaged_unit_fixtures` add GREEN's
own fixtures. One more finding from the scratch run: a natural lookahead mistake in the
reference units (`(?=.*~/refmatrix)\bgit…` unanchored) let `cd ~/refmatrix && git push` and
`cd ~/refmatrix && git merge …` through. The fire cases caught it. {#mut-after}

## Traps for the lead {#traps}

Contracts the tests fix where the spec leaves a choice. Each is RED's reading; the lead rules.

1. **The packaged units compile into every project** ([[#changed]]). Four pre-existing pieces
   change so GREEN can ship packaged units without editing tests. One property is lost: with
   packaged denies, no real project can show "a context-unverified unit renders no PreToolUse
   entry". {#t-packaged}
2. **A pass is per unit.** `test_first_denies_fire_and_pass` and `_through_the_command` require
   that THIS unit does not fire on a pass call (its text absent, no `denied` / `gated` /
   `asked` / `injected` row of its id). They do not require that nothing fires: the spec's own
   R001 pass, `.venv-eval/bin/python -m pytest`, is a fire of R047. {#t-per-unit}
3. **Ruled L278 (8): D3 resolves a RELATIVE `file_path` against the envelope's `cwd`,** and
   the joined path must be normalised (`os.path.normpath` or `resolve`), or a `../` path
   walks back into the tree it left (O9). Cases `test_deny_who_where[relative-*]`, unit
   `dispatch-deny-edit-store`. Claude Code always sends
   an absolute path, so this matters only for fixtures. Without it, a file tool's `where` /
   `when` state cannot be written as a fixture: the state directory is a temp dir, and a static
   absolute path cannot name it. `dispatch-deny-edit-no-store` uses relative paths. Mutant O4
   (resolving against the process cwd) shows whether a test pins this. {#t-relative}
4. **D3 judges a missing directory at its nearest existing ancestor.** This covers a Write that
   creates `src/<new package>/mod.py`. Without it, `store_tree` sees no directory, the call is in
   "no store", and the lead's gate never fires on a new module. Pinned by
   `test_deny_who_where[file-tool-write-new-dir]` and by `lead-writes-src` fire[4]. {#t-ancestor}
5. **AC-4 for file tools cannot be written as a fixture.** A fixture has one state directory,
   so it cannot hold both "cwd in the store tree" and "file in a clone". RED pins the pair
   behaviourally instead (`test_first_denies_fire_and_pass`, where an index counts the unit's
   whole case list: lead-writes-src fire[3] / pass[9], version-edit fire[2] / pass[5],
   commit-before-mutation fire[3] / fire[4] / pass[13]). The
   inventory checks AC-4's fixture shape only for the two Bash units, where `cd ..` / `cd .`
   from a `store: present` state can express it. Options for the lead: accept the behavioural
   pin, or extend the runner (for example a second state directory). {#t-ac4-files}
6. **`commit-before-mutation`'s `when` covers the whole repo.** An Edit in `src/refmatrix/` fires
   when `README.md` at the repo top is modified. A `when` judged in the file's directory
   (D3) with plain relative pathspecs sees only that subtree, so the unit needs top-anchored
   pathspecs (the scratch unit uses `:(top)` and `:(top,exclude)tests/`). Pinned by fire[0],
   fire[3] and fire[4]. The test paths literal is `tests/` (D2). {#t-when-top}
7. **Deploy-tree and dev-tree spellings.** The cases use `~/refmatrix`, `/Users/tholley/refmatrix`
   and `/Users/tholley/claude_tools/refmatrix` literally (the live events' forms), with
   `/Users/tholley/refmatrix-old/…` as a boundary near miss. A local unit may be user-specific.
   Risk 3's gap stands: a session started inside the deploy tree is not covered. {#t-paths}
8. **Every bind carries a prefilter** (inventory). A bind without one sets its event's
   prefilter to "every call", and every PreToolUse call then starts Python (I1.b3 D2). {#t-prefilter}
9. **The R047 and R048 units must not match `pytest` inside a path.** Lane temp roots are
   `/private/tmp/pytest-of-rmxtestN/…`. On the first scratch run, a `\bpytest\b` pattern denied
   the existing `test_deny_who_where[cd-mkdtemp]`, `[root-flag-no-store]` and
   `[env-root-no-store]` calls. Pass cases `ls /private/tmp/pytest-of-…` and
   `ls --ignore=… /private/tmp/pytest-of-…` pin this. The same false positive blocked RED's own
   shell command through today's `enforce-test-to-file.sh`. {#t-pytest-word}
10. **R003's verb list.** Any `rmx daemon …` or `rmx hub …` subcommand fires for a subagent
    (`rmx hub stop` is a fire case). `rmx memory compile` without `--apply` and
    `rmx context "daemon restart"` pass, and so does `scripts/rmx-master context …`
    (`rmx-master` is not `rmx`). A teammate (an `agent_id`) counts as a subagent. {#t-r003}
11. **R001 is who-any and follows the target.** It fires for a subagent too, and from a clone
    with `REFMATRIX_ROOT=<store>/.refmatrix` (the census's "cwd or REFMATRIX_ROOT") or
    `cd <store> &&`. The deployed `rmx sync` in the store tree passes. {#t-r001}
12. **R011 reads "other than `pull --ff-only origin master`" exactly.** `pull --ff-only origin
    <branch>` and `pull origin master` fire; `cd ~/refmatrix && git pull --ff-only origin master`
    passes. {#t-r011}
13. **R030 includes `git commit --all`** (risk 3: "`git commit -a` and `--all` are both covered").
    `git add ./src/x` and `git commit --amend` pass. {#t-r030}
14. **AC-8 applies to all sixteen.** `lead-writes-src` is an inject (a 2,000 B limit at compile),
    but the inventory holds it to 600 B and an `Instead:` line too. {#t-ac8-gate}
15. **The replay record's shape** (`test_replay_record_covers_first_denies`): one section per unit
    anchored `{#<unit id>}`, with `scanned <n>` and `hits <n>`. A section with hits names a
    sha256 prefix of 12+ hex and a `verdict`. `version-edit` names `new_string` and `content`
    as unmeasurable and says the Edits and Writes were read "by hand". The four who-bound or
    stateful units say "upper bound". {#t-record}
16. **`practice.md` names `H1.d`** as the task that fills the unfilled slots, and lints clean. {#t-practice}
17. **AC-10's test ids.** The spec names `test_deny_who_where[file-tool]`; RED adds
    `[file-tool-reverse]` and `[file-tool-write-new-dir]`. {#t-ids}
18. **A counted failure is not a pass.** Every case also requires that `hook_failures.jsonl`
    gains no row: a `when:` state that could not be read allows the call, and that must not
    pass as "did not fire". {#t-no-failure}
19. **`version-edit` is keyed on the version line in `new_string` / `content`, and (L279,
    amended) in each MultiEdit `edits[*].new_string`.** `target-version` and `requires-python`
    edits pass; a version line in `cli.py` passes; a MultiEdit of the version line fires
    (fire[9]) and one of `requires-python` passes (pass[10]). A match key is read at the top of
    `tool_input` today, so GREEN extends `decide` to look inside `edits[*]` (the scratch does it
    in `_input_matches`; O10 drops it). {#t-version}

## Not tested {#not-tested}

- AC-9's "no rule text is removed" (the lead reads the diff). `install-hooks --check` is
  `test_repo_hooks_in_sync.py`, and it fails until GREEN regenerates
  `.claude/rmx-instructions.json` and the prefilter sidecar.
- D4 (`hub-start`'s second pattern depends on the replay), D5 and risk 1 (the window-1 commit
  and the lead's three provoked denials), and AC-7 / AC-11 beyond the record's shape (the
  replay itself is the lead's).
- The `slot` of a practice unit: the unit format has no `slot` key, so only `practice.md`
  names it.

{#not-tested-list}

## The fold (L288 P1-P9, GREEN's flag 1) {#fold}

rel: depends-on -> [[instruction-replay#pattern-bugs]]

The cases are at `7331d5b7` (first commit `3afb4bc8`), on GREEN `6a2f837b` plus master
`774fa534`, merged. All but the `test_commit_before_mutation_git_state` pair are cases in
`_FIRST_DENY_CASES`, so `test_first_denies_fire_and_pass[<unit>]` lists each failing case by
index.

- `i1c-fold-red-units.log` (`tests/test_instruction_units.py`): 10 failed, 193 passed.
  - The failures are `test_first_denies_fire_and_pass` for dev-rmx-live-store,
    subagent-store-write, no-store-export, deploy-from-master, add-all-shared-tree,
    version-edit, test-output-to-file, no-skipped-groups and commit-before-mutation, plus
    `test_commit_before_mutation_git_state[no-repo]`.
- `i1c-fold-red-rest.log` (dispatch, hooks_reproducible, hook_wiring, repo_hooks_in_sync):
  153 passed, 1 skipped (the pinned one).

{#fold-runs}

| case (unit, index at 7331d5b7) | fails at 6a2f837b? | kills |
|---|---|---|
| P1 pass: `cat <<EOF` / `python3 - <<EOF` bodies, quoted `grep -E 'x\|…'` (dev-rmx pass[18],[19]; ssw pass; tof pass; nsg grep pass) | yes (fired) | GREEN today: no masking |
| P1 fire: `bash -c "…"`, `eval "…"` (dev-rmx fire[20],[21]; ssw fire[27]; tof fire[15],[16]; nsg fire[12]) | yes (not denied) | the fold masking a shell's `-c` / `eval` argument as quoted text |
| P1 fire: a heredoc fed to `bash` / `sh` (dev-rmx fire[22], ssw, tof) | no (guard) | a mask over every heredoc body, the shell-fed one included |
| P1 / P4 fire: `export REFMATRIX_ROOT="<live path>"` | no (guard) | a mask over quoted assignment values |
| P2 pass: `pull -q --ff-only …`, `--ff-only -q`, `--quiet … > /dev/null` (dfm pass[10]-[12]) | yes | GREEN today; an `unless` that drops the flag order |
| P2 fire: `pull -q origin master …` (dfm) | no (guard) | `-q` read as a pass without `--ff-only` |
| P3 pass: `add -A`, `--all`, `.` plus a pathspec (aas pass[15]-[17]) | yes | GREEN today |
| P3 fire: `git add -u` (aas fire[18]) | yes (not denied) | GREEN today does not bind `-u` |
| P3 fire: `git add -A && git commit …` | no (guard) | a pathspec read across `&&` |
| P4 pass: `$SANDBOX`, `/private/tmp/…`, `cp -R … $B/`, `cp -R … /private/tmp/…` (nse pass[9]-[12]) | yes | GREEN today |
| P4 fire: `$(pwd)`, `$HOME`, `~`, quoted live path | no (guard) | "any `$` value passes" |
| P5 fire: `cd $DEV && .venv-eval/bin/rmx sync` (dev-rmx fire[11]) | yes (not denied) | an unresolved `cd` read as no target (GREEN today) |
| P5 pass: `B=$(mktemp …); cd $B/p && …`, `B=$(cat …); cd $B && …` | no (guard) | failing closed on a mktemp / cat variable as well |
| P6 pass: `R=/x/.venv-eval/bin/rmx; $R init` (dev-rmx pass[12]), `T=/x/.venv-eval/bin/pytest; echo $T` (tof pass[17]), `R=/x/bin/rmx; echo $R` (ssw) | yes, dev-rmx and tof | a head that allows `=` in its path prefix |
| P7 pass: `rmx --help`, `-h`, `version`, `--version`, `-V` (dev-rmx pass[13]-[17]) | yes | GREEN today |
| P8 pass: `pytest --help`, `-m pytest --version` (tof pass[18],[19]); `pytest --help` (nsg) | tof yes; nsg no (guard) | GREEN today |
| P9 fire: a subagent's `sed -i` on pyproject's version line, `perl -pi` on `__init__.py` (ve fire[11],[12]) | yes (not denied) | no Bash bind (GREEN today); a bind on the wrong file |
| P9 pass: the main session's `sed -i` in the store tree; a subagent's `sed -i` on `cli.py` | no (guard) | the Bash bind missing `who: subagent`; a bind on any file |
| flag 1 pass: a tester's Edit / `sed -i` outside any repo (cbm pass[14],[15]) and `test_commit_before_mutation_git_state[no-repo]` | yes (counted a failure) | `not a git repository` counted (GREEN today) |
| flag 1: `test_commit_before_mutation_git_state[corrupt-config]` (one failure counted) | no (guard) | every git failure read as not applicable |

{#fold-map}

### Fold traps for the lead {#fold-traps}

1. **The test sandbox is under `/private/tmp`.** P4's temp-root exemption would have turned the
   existing fires that name `{proj}` into passes, so those fires now use the
   `/Volumes/littlebig/…` and live literal paths. A relative destination such as `./.refmatrix`
   in a temp cwd cannot be pinned as a fire here. RED's reading: a relative destination is
   judged after resolving it against `cwd`. {#ft-tmp}
2. **The 200-char cause cap** cuts a `when:` failure row after the git command and path, so the
   row never shows which git error occurred. Flag 1's counted case asserts only that one
   failure row names the unit. Option: put git's stderr first. {#ft-cap}
3. **`bash -c "…"` and `eval "…"` are not denied today.** Quoted text is already invisible to
   GREEN's heads, so P1 has to unmask these as well as mask the others. {#ft-unmask}
4. **P6 is an accepted under-match.** `R=…/.venv-eval/bin/rmx; $R init` does run the dev rmx,
   and it passes. The same holds for P4's "a variable that holds the live path". {#ft-p6}
5. **P1 passes a heredoc fed to `python3 -`** even when that Python shells out. P5 recognises
   only a variable assigned in the same command. {#ft-p1-python}
6. **P9's Bash bind is who-only.** A subagent's `sed -i` of the version line fires in any tree;
   the lead's main-session `sed -i` passes. {#ft-p9}

{#fold-traps-body}

## The fold, batch 2 (L290: bsd-i1c r1) {#fold2}

rel: depends-on -> [[bsd-i1c-r1-6a2f837b]]

Cases are at `b4d801e3`, on the same base as batch 1 (GREEN `6a2f837b` plus master `774fa534`).

| lane log | files | result |
|---|---|---|
| `i1c-fold2-red-units.log` | `tests/test_instruction_units.py` | 13 failed, 192 passed |
| `i1c-fold2-red-rest.log` | the other four files | 155 passed, 1 skipped (the pinned skip) |

The 13 failures are `test_first_denies_fire_and_pass` for 12 units (deploy-venv-editable,
push-from-deploy and find-from-root are new) plus `test_commit_before_mutation_git_state[no-repo]`.
G1-G3 pass at the base, as they must: GREEN already expands `~`, returns None and reads the
matched values. They are judged by the replayed bsd mutants (#fold2-x). {#fold2-runs}

| case (unit, index at b4d801e3) | fails at 6a2f837b? | kills |
|---|---|---|
| B1 pass: `pull --ff-only origin master 2>&1 \| tail -3`, `pull -q --ff-only … && git log …`, the `/Users/tholley/refmatrix` spelling (dfm pass[14]-[16]) | yes | GREEN today; an `unless` anchored at the line's end |
| M5 pass: `cd ~/refmatrix && git pull --ff-only … && cd ~/claude_tools/refmatrix && git push origin master:main` (push-from-deploy pass[8], dfm) | push yes | a `cd` judged across the whole line (GREEN today) |
| M4 fire: `git -C "$HOME/refmatrix" push`, `git --git-dir=~/refmatrix/.git push` (pfd fire[6],[7]); `cd ~/refmatrix && .venv/bin/pip install -e ~/claude_tools/refmatrix` (dve fire[6]) | yes | GREEN today: a path spelling not matched |
| S1 pass: the `git commit -F - <<'EOF'` body naming `git add -A` / `find / -name x` (aas pass[20], ffr pass[10]); `git commit -m "… -name … -la"` (aas pass[21]); `ps -axo … \| grep -E 'python.*(pytest\|-m pytest)'` (tof pass[20]) | yes | matching over the raw text, not per parsed call (GREEN today) |
| M2 fire: `pytest -q 2>&1 \| tail -5; ls > out.txt` (tof fire[21]) | yes | an `unless` judged over the whole line, not the pytest call |
| M3 fire: `pytest -m 'not slow' …` (nsg fire[13]) | yes | a deselect bind that misses `-m 'not …'` |
| S3 fire: `rsync -a .refmatrix/ <clone>/.refmatrix/` (nse fire[5]) | yes | `rsync` left out of the bind |
| S3 fire: `cp -R .refmatrix <clone>/`, `cp -r … <clone>/`, `ln -s … <clone>/.refmatrix` | no (guard) | a work-tree test that passes a clone |
| S3 pass: `cp -a .refmatrix /Volumes/littlebig/backup/x`, `cp -a … <scratch>/backup`, `cp -Rp $L/vectors $R/.refmatrix/` (nse pass[6]-[8]) | yes | GREEN today; P4's temp-root rule in place of S3's work-tree rule |
| S2 fire: a ch-bsd `src/` edit and Write while another `src/` file is dirty (cbm fire[4],[5]) | yes | `who` limited to ch-test-engineer |
| S2 pass: a `src/` edit with only README.md dirty, a second edit of the only dirty `src/` file, the tester's own notes, a registry Write while the notes are dirty (cbm pass[6]-[9]) | yes | dirtiness read outside `src/`, or counting the edited file itself |
| S2 pass: a ch-implementer `src/` edit while `src/` is dirty | no (guard) | `who: subagent` |
| G1 `test_file_target_edges[home-expanded]` | no (guard) | X6 (`expanduser` dropped) |
| G2 `test_file_target_edges[relative-no-cwd]` | no (guard) | X11 (joined to `os.getcwd()`) |
| G3 `dispatch-deny-multiedit-unless` fixtures, in `test_packaged_unit_fixtures` | no (guard) | X2 (`unless` over every value of the key) |

{#fold2-map}

### The bsd mutants, replayed on RED {#fold2-x}

Each of bsd's diffs was applied to `b4d801e3` on its own branch and run against the file that
holds its killing case:

| mutant | branch / sha | lane log | result |
|---|---|---|---|
| X6 | `mut-red-X6` `274c71e7` | `i1c-mut-bsd-X6.log` (dispatch) | killed: `test_file_target_edges[home-expanded]` (1 failed, 53 passed) |
| X11 | `mut-red-X11` `dae9bfef` | `i1c-mut-bsd-X11.log` (dispatch) | killed: `test_file_target_edges[relative-no-cwd]` (1 failed, 53 passed) |
| X2 | `mut-red-X2` `65f0aff9` | `i1c-mut-bsd-X2.log` (`test_packaged_unit_fixtures`) | killed: `test_packaged_unit_fixtures[dispatch-deny-multiedit-unless/fire[0]]` (1 failed, 92 passed) |

{#fold2-x-body}

### Batch 2 traps for the lead {#fold2-traps}

1. **"Another `src/` file" excludes the file being edited.** A second edit of the one dirty
   `src/` file passes (cbm pass[7]), so a mutant that edits the same file twice is not denied.
   The ruling's "file by file" commit covers it. {#f2t-another}
2. **GREEN's own `commit-before-mutation` fixtures live in `src/refmatrix/templates/`.** RED
   writes no `src/`, so S2's reshape of the unit's fixtures is GREEN's. RED reshaped its table
   and the inventory's AC-3 shape: the fire's dirty path is now under `src/`. {#f2t-fixtures}
3. **S3 reads the filesystem.** "A destination inside a git work tree other than the source's"
   is judged at dispatch time. A destination that does not exist yet (`/Volumes/littlebig/backup/x`
   on the lane) passes. A clone that is not cloned yet is still unseen. {#f2t-s3-fs}
4. **`cp -Rp $L/vectors $R/.refmatrix/`** has unresolved variables on both sides. RED pins it
   as a pass, the ruling's "scratch store". An unresolved destination therefore passes here,
   unlike P5's fail-closed `cd`. {#f2t-s3-vars}
5. **G1 creates a directory under the hook's HOME** (the sandbox home) and removes it after the
   call. {#f2t-g1-home}

{#fold2-traps-body}

## GREEN's fold survivors (0095d77e) {#fold3}

These cases are at `2779c591`, written against green-i1c's three survivors on
`tests/test_instruction_units.py`. Each ran on a check branch that merges RED with GREEN's
`fmut-*` branch:

| survivor | case | lane log | result |
|---|---|---|---|
| C1 (cause back in the old order) | `test_commit_before_mutation_git_state[corrupt-config]` now asserts `commit-before-mutation: git exit 128: fatal: bad config line` in the row's stderr | `i1c-fold3-mut-C1.log` | killed (1 failed, 1 passed) |
| V5 (`$( … )` in double quotes not read) | dev-rmx-live-store fire[23], `echo "synced: $(.venv-eval/bin/rmx sync)"`. GREEN's suggested `X="$(…)"` (fire[22]) does NOT kill it, because an assignment value is read by its own path. | `i1c-fold3-mut-V5b.log` (`i1c-fold3-mut-V5.log` shows fire[22] alone surviving) | killed (1 failed) |
| W1 (`_when`'s fresh-dir branch removed) | commit-before-mutation pass[20], `B=$(mktemp -d); cd $B && sed -i '' 's/a/b/' x.py` from a src-dirty store tree, with no failure counted | `i1c-fold3-mut-W1.log` | killed (pass[20] counted a failure) |

**Fold 3 (L302, bsd-i1c confirm-lite on `22c1a652`).** These cases are at `751a0e66`, merged
with green's `22c1a652`. Its `src/` is byte-identical to `4760aeca`, so the run on `751a0e66` is
the run on `4760aeca`.

| item | case | at `4760aeca` (`i1c-fold6-red-on-4760aeca.log`) | kills |
|---|---|---|---|
| c-B1 | test-output-to-file pass[22]-[25]: `( pytest … ) 2>&1 \| tee x.log`; `{ echo sha; pytest …; } > x.log 2>&1`; `for … do pytest …; done 2>&1 \| tee x.log`; `(time pytest …) 2>&1 \| tee x.log \| tail -15` | fails (the unit fired) | a redirect read on the pytest call only, never on its enclosing group |
| c-B1 | test-output-to-file fire[26]: `( pytest … \| tail -5 ) > x.log` | holds (guard) | a group redirect that excuses a filter inside it |
| c-B2 | dev-rmx-live-store pass[25], pass[26]: `.venv-eval/bin/rmx install-hooks --help 2>&1 \| sed -n 1,40p`, `.venv-eval/bin/python -m refmatrix.cli install-hooks --help` | fails (the unit fired) | help read only right after the head |
| c-B2 | pass[24] `rmx install-hooks --help`; fire[27] `.venv-eval/bin/rmx install-hooks --apply` | holds (guard) | help excusing the subcommand itself |
| M-2 | dev-rmx-live-store fire[22], fire[23]; test-output-to-file fire[27] `echo "result: $(pytest -q …)"` | holds | mutant **M2s** (`_segments`' `$( )`-inside-double-quotes walk disabled, `mut-M2s-no-dq-segments` `6865e41c`): killed, all three not denied (`i1c-fold6-mut-M2s.log`) |

**Fold 3 survivor H2 (green `2aef28ec`).** H2 reads the help exception (`-h` / `--help`) anywhere
in the call's text, pipeline included. The killing case is dev-rmx-live-store fire[28],
`.venv-eval/bin/rmx sync 2>&1 | sort -h` from the store tree, at `8ed09594`.
- On RED merged with `f3mut-H2-help-anywhere-in-line`: 1 failed, fire[28] not denied, so H2 is
  killed (`i1c-fold7-mut-H2.log`).
- On green's head: 1 passed (`i1c-fold7-on-green.log`).

On GREEN's head `0095d77e`, `i1c-fold3-on-green-0095d77e.log` shows 7 failed, 198 passed. Every
failure is a batch-2 (L290) case: S2, S3, M2, M3, M4, M5, and S1's `-name … -la` message.
GREEN had not built batch 2 at that sha. The new cases pass there:
`i1c-fold3-green-devrmx.log` (1 passed), and pass[20] is not among the failures. {#fold3-body}

## GREEN's batch-2 survivors (4760aeca) {#fold4}

These cases are at `c3a099bb`. Each was checked on a check branch that merges RED with
green-i1c's `f2mut-*` branch:

| survivor | case | lane log | result |
|---|---|---|---|
| B1 (the pull exception's end anchor dropped) | deploy-from-master fire: `git -C ~/refmatrix pull --ff-only origin master task-x` (a second ref merges task-x) | `i1c-fold4-mut-B1.log` | killed (1 failed) |
| S3b (a destination in the same work tree read as a fire) | no-store-export pass: `cp -R .refmatrix ./store-backup` from the store tree, a git work tree | `i1c-fold4-mut-S3b.log` | killed (1 failed) |

On green's head, `i1c-fold4-on-green.log` shows both unit tests passing (2 passed). {#fold4-body}

## W1 again, under S2 (4760aeca) {#fold5}

Under S2, commit-before-mutation's Bash bind needs a `src/` path, so pass[20]
(`… sed -i … x.py`) no longer reaches `when`. The new pass[21],
`B=$(mktemp -d); cd $B && sed -i '' 's/a/b/' src/x.py`, run by a tester from the src-dirty store
tree, must count no failure. It is at `2ca4544e`.
- On RED merged with `f2mut-W1-fresh-when`: `i1c-fold5-mut-W1.log` shows 1 failed. pass[21]
  counted a failure, so W1 is killed.
- On green's head: `i1c-fold5-on-green.log` shows 1 passed.

{#fold5-body}

## L312: Y7 rewritten per call {#l312}

This case is at `77a9ee34`, on green's integration merge `360e7b2f` (master `d14c2be7`). L290 (2)
governs. In `tests/test_instruction_dispatch.py::test_where_follows_the_matched_command`:
- `[span-operator-into-store]` is now the ERE `zapstore --all` on
  `cd {proj} && zapstore --all && ls`, fired from the no-store dir: deny.
- A new pass twin, `[span-operator-matches-no-call]`: the ERE `zapstore --all && ls`, same line,
  matches no call, so nothing fires.
- The comment and the docstring cite L312. The Y8 cases are unchanged.

| run | result |
|---|---|
| on green's merged code (`i1c-l312-red.log`) | 1 failed, 3 passed. Both span cases pass; the one failure is the Y8 case `[assignment-into-store]`, which green is fixing in `src/`. |
| on mutant `b268a006` (branch `mut-L312-where-on-cwd`, never merged), a matched call's `where` judged on `cwd` (`i1c-l312-mut-where-on-cwd.log`) | 2 failed, 2 passed. `[span-operator-into-store]` fails (no deny), so it kills the mutant; the second failure is the same Y8 case. |

{#l312-body}

## L313: the bare-command leg pinned {#l313}

These cases are at `728d424d`, on green's Y8 fix `67bd8bc0`. A call's text is its assignment
words plus its command words; the bare leg matches the command words alone, so a head-anchored
ERE still matches behind a leading assignment. Two fire cases pin it:
- push-from-deploy fire[8]: `GIT_SSH_COMMAND=ssh git -C ~/refmatrix push`;
- add-all-shared-tree fire[19]: `GIT_AUTHOR_NAME=lead git add -A`.

| run | result |
|---|---|
| on green's `67bd8bc0` (`i1c-l313-red.log`) | 2 passed |
| on mutant `2f012ccc` (branch `mut-L313-no-bare-leg`, never merged), `_command_hits` matching the full text only (`i1c-l313-mut-no-bare-leg.log`) | 2 failed: both cases not denied, so the mutant is killed |

{#l313-body}

## Fold 4 (L320, bsd-i1c c2 on `9a5de452`) {#fold4-l320}

These cases are at `36763d9c`, run on `9a5de452`'s `src/` in `i1c-fold8-red.log` (the four unit
tests). Each fire case below fails there with "not denied with the unit's text":

| item | case | E line at `36763d9c` |
|---|---|---|
| c2-B1 | find-from-root fire[10] `f() { find / -name x; }; f` | not denied |
| c2-B1 | add-all-shared-tree fire[20] `g() { git add -A; }; g`; fire[21] `function g { git add -A; }; g` | not denied (both) |
| c2-B1 | dev-rmx-live-store fire[29] `RX() { .venv-eval/bin/rmx sync; }; RX` | not denied |
| c2-B1 control | find-from-root fire[11], the multi-line function | holds |
| c2-S1 | dev-rmx-live-store fire[30] `.venv-eval/bin/rmx grep -h store_lock src/` | not denied |
| c2-S1 | pass[31] `.venv-eval/bin/rmx memory recall -h`; pass[32] `… grep store_lock src/ --help` | hold (guards) |
| c2-M1 | test-output-to-file fire[27] `{ pytest -q; } 2>&1 \| tail -5 \| tee x.log` | not denied |
| c2-M2 | dev-rmx-live-store fire[33] `REFMATRIX_ROOT=$X .venv-eval/bin/rmx sync` (store tree, X unset) | not denied |

{#fold4-l320-body}

Green's three notes on its fold-4 build `72aeda24` are pinned at `1a75b2a2`:
- dev-rmx-live-store fire[34] `REFMATRIX_ROOT="$(pwd)/.refmatrix" .venv-eval/bin/rmx sync`: a
  quoted `$( )` keeps the assignment word whole.
- pass[35] `REFMATRIX_ROOT=$(mktemp -d) …` and pass[36] `--root $(mktemp -d)`: a direct mktemp
  root is fresh.
- test-output-to-file fire[28] `pytest -q | tail -5 | tee x.log` and pass[29]
  `pytest -q 2>&1 | tee x.log | tail -1`: only the first stage counts.

Runs:
- On `9a5de452`'s `src/` (`i1c-fold9-red.log`, 2 failed): the new fires fire[34] and fire[28]
  are not denied, beside the fold-4 fires above. The two passes hold there already (guards).
- On RED merged with green's head (`4a0c982f`, which holds `72aeda24`; `i1c-fold9-on-green.log`):
  4 passed across dev-rmx-live-store, test-output-to-file, find-from-root and add-all-shared-tree.
