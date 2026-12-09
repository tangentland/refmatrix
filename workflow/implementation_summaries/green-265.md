---
gmd: "0.1"
id: green-265
title: "green-265 GREEN summary: task 26.5, rmx memory organise (the verb, its engine, the bridge's root, memdir_of, the named hash clear, save-state's organise line)"
tags: [implementation-summary, green, plan-26, 0.94.0, memory-organise, memory-dir]
metadata:
  node_type: implementation-summary
  kind: feature
  status: green-complete
  created: 2026-12-08
---

# green-265 GREEN summary {#root}

kind: feature

green-265 (`ch-builder`, GREEN of a feature's first build) built task 26.5. The spec is
`workflow/plans/plan-26-memory-organisation-tasks/task-26.5-memory-organise-verb.md`, RED's
notes are `workflow/implementation_summaries/red-265.md` and the brief is
`workflow/agents/green-265.md`. Branch `green-265` starts from master `64b400a5` with red-265
`1ae6f9aa` merged (`4d576e61`). No RED test was changed:
`git diff 4d576e61 -- tests/memory_organise_support.py tests/test_save_state.py
tests/test_savestate_mtype.py tests/test_global_memory.py` is empty. `tests/test_memory_organise.py`
only gained GREEN's own test at the end of the file. {#lead}

## Orient {#orient}

- **Memory recall** ("memory organise verb memory dir layout type folders bridge", k 5):
  `project_memory_bridge_never_ran`, which says the bridge belongs to the writer of the files
  (save-state runs it, so organise runs it too). Nothing on organise itself.
- **Context lookups:** `memory_layout` (`iter_memory_files`, `normalise_savestate_types`,
  `is_organised`, `folder_for_type`); `handoff.finalize_save_state` (it passed no root to the
  bridge, r2 m8); `daemon._run_ingest_gmd_body` (it derives `marker_roots` from the targets,
  bug-213's bound); `discovery.root_from_projects_slug` / `discover_roots` (the caller's root is
  always a candidate); `ingest_gmd.plan_memory_refresh`; `memory_index.write` / `REFUSALS`.
- **Registry,** searched by mechanism and family: bug-213 (`graph-consistency`, open, to 26.5:
  AC-7), bug-624 (`generated-config`, closes with this task), bug-544 (the `type:` outside
  `metadata` shape, placed `by_prefix`). Family `memory-session`: 31 rows, none on a memdir
  mover. {#orient-body}

## Per RED row: the change and its test {#rows}

| R | change | test |
|---|---|---|
| R1, R2, R3 | `memory_organise.check_memdir_path` checks the path as given and never resolves it first. `verbs._organise_store` matches the slug with `discovery.root_from_projects_slug(include_caller=False)`: the global store is `held`; a store that only the caller's root matches is refused with `rmx daemon start`; a slug that matches nothing is `no store`. An explicit `project` or transport `root` (alias `explicit_root`) that names another store is a `VerbArgsError`. `--require-cwd-match` compares with `discovery.store_for_cwd`. | `test_memory_organise.py` R1-R3 |
| R4 | `handoff.bridge_memory_dir(memdir, root)`: `finalize_save_state` passes its `root`. `cli._sync_memory_dir` and `_ingest_gmd_sync` take `root=`, and so do `_store_rw`, `_active_slot_path`, `_bridge_wait_for_active_job` and `_memory_partition_default` (each keeps None = `_root()`). | `test_save_state.py` R4 |
| R5, R6 | `memory_organise.plan` (the `#d3-placement` rows) and `stage` (a copy under the backups dir, `memory_index.write(copy, out=buf)`, the refusal key read from `REFUSALS`). The verb's `_organise_refresh` runs `plan_memory_refresh` over the copy, with a path map from the memdir to the copy. | R5, R6 |
| R7, R8, R9, R10 | `Lock`, `backup` (a manifest, and a member count checked against a full walk), `normalise_savestate_types(apply=True)`, `apply_moves` (`git mv` for tracked files, else `os.replace` with the mtime restored; a vanished source or an existing target is skipped), `write_record`, `write_marker`, `write_index`, `Git.stage` / `Git.summary`. | R7-R10 |
| R11, R12 | The verb's apply runs `require_daemon` before the stage (absent: exit 2; busy: go on). A deferred bridge is carried as `{"deferred": ...}`, and the CLI prints the DEFERRED line and no counts. | R11, R12 |
| R13, R14 | `read_archive` (missing, unreadable or another dir's archive: exit 2) and `rollback` (per id, against the record; aside lines; the marker; the folders). The forced re-bridge of the moved ids. | R13, R14 |
| R15, R16 | `check_findings`. `verbs.organise_save_line` (bounded by the declared check timeout, in a thread); `save_state` puts it on the result before an incomplete raise; `rmx save-state` prints it on stderr. | R15, R16 |
| R17 | `memory_layout.memdir_of` / `MemdirRef`. `ingest-gmd --as-memory` finds each target's memdir and passes it as `marker_roots` (in-process, the daemon op, `--detach`). | `test_savestate_mtype.py` R17 |
| R18 | `Store.clear_memory_gmd_hashes(names)` (`_clear_gmd_content_hashes(con, ids=)`, memory rows only) and daemon op `memory_clear_hashes` (bg pool) clear the hashes of the `mtype_repair` rows before the bridge, counted in `forced`. | R18 |
| R19 | `normalise_errors` = the rewrite entries with an `error`, printed one per line. | R19 |
| R20 | The rollback line is printed after `backup:` and again as the last line, shell-quoted. The lock pid and the marker refusal are both exit 2. | R20 |
| `#d1-storeless` | Nothing in `src`: RED's `_STORELESS_EXEMPT` rows match the verb's `writes`. | `test_global_memory.py` |

{#rows-table}

The twin's rows (`PAIRING`, `CLI_INVOKE`, `SHAPE_DIFFERENCES`) went into `tests/test_verb_parity.py`,
`CLI_MAP` gained the verb, and the mod's generated files and `docs/ARCHITECTURE.md` were
regenerated (`python -m refmatrix.modgen --write`, `scripts/gen-cli-tree.py`). {#rows-generated}

**GREEN's own test** (where RED's set leaves a gap, Q1 = a):
`test_a_backup_that_fails_rewrites_and_moves_nothing`. A dotfile the backup cannot read (mode
000), no move planned (so no staged copy), and a save-state that needs its rewrite: the result
is exit 1, no archive, the rewrite not made, the dir byte-identical. A backup that fails AFTER a
successful stage has no real state here: the archive name carries microseconds and is never
predictable, so ch-bsd's probe takes it. {#own-test}

## Tallies {#tallies}

| log | sha | files | tally |
|---|---|---|---|
| `green-265-r1a.log` | `b90fa561` | `tests/test_memory_organise.py` | 1 failed, 42 passed (420 s) |
| `green-265-r1b.log` | `b90fa561` | `test_save_state`, `test_savestate_mtype`, `test_global_memory`, `test_verb_parity`, `test_docs_generated`, `test_mod_gates` | 2 failed, 349 passed (326 s) |
| `green-265-r2.log` (the verify) | `00cb8ef1` | all seven files above, `--durations=0` | 3 failed, 392 passed (710 s) |
| `green-265-r3.log` (after A2 and A3) | `8850618c` | `test_memory_organise.py`, `test_savestate_mtype.py` | 82 passed (568 s) |

{#tallies-table}

The verify's 3 failures are the same as the first runs': R8 `[flat-cut-index-hook]` and R17
`[subdir-unresolvable-inproc]` / `[-daemon]`. Each is a RED test that conflicts with an existing
rule, and both conflicts were sent to the lead (L562) with options; see [[#spec-issues]].
GREEN's own test passes in r2 (0.35 s). The lead ruled both conflicts as option (a): L606
for R17, which red-265 amended in A2 (`03d1b807`), and L607 for R8, amended in A3
(`0f472636`). `8850618c` merges red-265 `86174807` and master `a20d8a2a`; neither merge changed
`src/`. The run of the two files whose tests changed, at that sha, is green (r3, the one extra
run granted, 11 of 11). {#tallies-note}

## Wall times {#wall-times}

All five actions were run with the dev code on a COPY of refmatrix's live memory dir (550
files, 409 top-level `.md`). The copy sat under a throwaway HOME and RMX_HOME, with a slug that
matches no store, so it ran file-only (no store reads, no bridge):

| action | exit | wall |
|---|---|---|
| preview | 0 | 0.71 s (408 moves, 2 `by_prefix`, `index: ok`) |
| check | 1 | 0.72 s |
| apply | 0 | 1.19 s (408 moved) |
| check after the apply | 0 | 0.27 s |
| rollback | 0 | 0.34 s; the dir is byte-identical to the live one afterwards (`filecmp`, generated sidecars aside) |

{#wall-copy}

The counts match the spec's `#today-live`: 406 typed moves plus 2 by prefix. On the sandbox
fixture, with a store, its daemon and the bridge, `green-265-r2.log`'s `--durations=0` gives
whole-test call times. Each holds a fixture bridge, daemon restarts for fresh row reads, and
then the action or actions. The R15 check cases take 10.0-11.2 s, the R5 preview 10.7 s, the
R1 apply 10.6 s, the R8 apply plus recall plus second apply 7.1-7.3 s, the R13 apply plus
rollback 6.6-7.0 s, the R18 two applies 8.8 s, and the R11 deferred apply plus check plus
bridge 8.3 s. The declared bounds (20 s for preview and check, 600 s for apply and rollback)
hold every action with room, so none was re-declared. {#wall-fixture}

## Mutation table {#mutants}

Each mutant is its own commit, on branch `mut-265-<name>` from `ddb58c9c`. It ran on the mini
lane against its killing test node only.

| mutant | site | mutation | killing test | E | log |
|---|---|---|---|---|---|
| m1 lock | `memory_organise.Lock.__enter__` | no `flock` | R20 `[locked]` | `AssertionError: exit 0` | `green-265-mut-m1-lock.log` (`4dd97a4b`) |
| m2 marker | `memory_organise.read_marker` | an unreadable marker read as absent | R20 `[unreadable-marker]` | `AssertionError: exit 0` | `green-265-mut-m2-marker.log` (`f73c1542`) |
| m3 daemon | `verbs._organise_apply` | a down daemon not refused | R12 | `AssertionError: exit 0` | `green-265-mut-m3-daemon.log` (`79f63e4b`) |
| m4 verdict | `verbs._organise_apply` | the index verdict ignored | R6 | `AssertionError: exit 1` | `green-265-mut-m4-verdict.log` (`b52cbe2c`) |
| m5 archive | `memory_organise.read_archive` | another dir's archive accepted | R14 `[another-memdirs-archive]` | `AssertionError: exit 0` | `green-265-mut-m5-archive.log` (`b5b440cf`) |
| m6 store | `verbs._memory_organise` | the store is the caller's root | R1 `[default]` | `assert PosixPath('.../alpha/.refmatrix') == PosixPath('.../beta/.refmatrix')` | `green-265-mut-m6-store.log` (`33b8b181`) |
| m8 refuse-dirs (A2, L606) | `cli/ingest_cmds._memdirs_of_targets` | every unplaceable directory refused | R17 `[subdir-unresolvable-inproc]`, `[-daemon]` | `AssertionError: an unplaceable directory was refused, not bridged as its own memdir (L606): exit 1` (2 failed) | `green-265-mut-m8-refuse-dirs.log` (`b1bff5c9`, from `8850618c`) |
| m7 record | `memory_organise.rollback` | compared with the archive copy, not the record | R13 `[flat]` | `AssertionError: the re-typed, unedited save-state did not get its archive bytes back` | `green-265-mut-m7-record.log` (`f256d07f`) |
| m9 rewrite-first (mut-265b) | `verbs._organise_apply` | the save-state type rewrites (`memory_layout.normalise_savestate_types(resolved, apply=True)`) run before the backup, so a backup that fails leaves them made | `tests/test_memory_organise.py::test_a_backup_that_fails_rewrites_and_moves_nothing` | `AssertionError: the memory dir changed:` / `savestates/savestate_t1.md: changed` (1 failed) | `green-265-mut-m9-rewrite-first.log` (`5d214021`, from `c1610b90`) |
| m10 caller-route (mut-265b) | `memory_organise.ORGANISE_LINES["caller-store"]` | the line names the pre-ruling route `rmx daemon start` (which registers nothing) instead of `rmx daemon launchctl install` | `tests/test_memory_organise.py::test_every_organise_hint_works[caller-store]` | `AssertionError: ['rmx daemon start']` / `assert ['rmx daemon start'] == ['rmx daemon ...hctl install']` (1 failed, 2 passed: `[daemon-down]` and `[deferred-check]` do not reach this line) | `green-265-mut-m10-caller-route.log` (`3b46d30c`, from `c1610b90`) |

{#mutants-table}

Every mutant failed its killing test (1 failed each; m8 failed 2, its two nodes), so there
are no survivors. m8 was lane run 12, granted in the brief's A2 (`c33b2236`). The compiled
caches were cleared after the batch. {#mutants-note}

m9 and m10 (mut-265b, the lead's brief `agent-brief-mut-265b`, 2026-12-08) give GREEN's two own
tests their E lines: each mutant is its own commit on `mut-265b-<name>` from `c1610b90`, run on the
mini lane against its killing test node only, `LANE_GUARDS=0`; both failed, no survivors. The
node of m10 was the whole parametrized test (its three cases). {#mutants-note-265b}

## Census of sites {#census}

- **The bridge's root** (`_sync_memory_dir`, `_ingest_gmd_sync`): two production callers,
  `handoff.bridge_memory_dir` (save-state and organise, root passed) and `ingest-gmd`
  (none, as before). The waited-job branch and the in-process writer take the same root.
- **`marker_roots`:** the CLI's sync path, `--detach` / `--progress` (`start_bridge_job`) and
  the daemon's `_run_ingest_gmd_body`. `--prestage` and `--dry-run` write no row and judge no
  type, so they are left as they were. `test_every_production_memory_bridge_call_names_its_marker_roots`
  still holds (r1b).
- **`discover_roots(include_caller=)`:** default True, so every existing caller is unchanged;
  only `_organise_store` passes False.

{#census-body}

## Spec issues {#spec-issues}

spec issues:
- **R17 [subdir x unresolvable] (2 ids)** conflicted with the suite. An unmarked dir outside
  `~/.claude/projects` is also how `test_ac1_top_level_hand_typed_savestate_is_stored_as_recall_state`
  bridges. Resolved by L606 (a): an unplaceable FILE is refused; an unplaceable DIR is its own
  memdir. red-265 A2 amended the pair, and AC-7 `#d8-body` says so.
- **R8 [flat-cut-index-hook]** modelled a hand-shortened hook, which
  `memory_index._index_hook_wins` keeps by design (26.1 r3 #s-1). Resolved by L607 (a):
  red-265 A3 rebuilt CUT_HOOK in 26.1 r4's prefix shape, and memory_index.py is untouched.
- **AC-9** is red-265's (the log stands; the finding goes to 27.5), not mine.

{#spec-issues-body}

## A4: the GREEN of bsd-265's round {#a4}

The lead's A4 (`997955a9`; [[bsd-265-d48720ad]], 265-B1 holds the merge). red-265 `bc39dba7`
is merged at `f584169`, then master `d7abc65a` at `f42198c`, then red-265 `36504134` (its
`#a4` notes only; the lead's correction) at `65887c5` (its post-commit
`fixed-is-reachable` note names master's own rows (bug-096 .. bug-719) that the merge
brought in: they are not this branch's). No RED test was changed: `git diff bc39dba7 HEAD --
tests/memory_organise_support.py tests/test_save_state.py tests/test_savestate_mtype.py` is
empty, and `git diff 36504134 HEAD -- tests/test_memory_organise.py` is one hunk, after
RED's last test. {#a4-lead}

| finding | the change | RED's test |
|---|---|---|
| 265-B1 | the record holds what the apply wrote: `normalise_savestate_types` returns the sha of the bytes it writes, `backup` returns its manifest, and `_organise_apply`'s ids take the rewrite's sha, else the manifest's sha of the moved file, never `_file_sha(resolved / now)` | `test_rollback_keeps_a_write_made_during_the_apply` |
| 265-S1 | the record carries `git.added` (the paths the apply's staging put in the index untracked); the rollback takes them out first (`Git.unstage`, `git rm --cached`), stages only paths the index holds, and its commit names only paths git knows (`Git.known`: the index or HEAD); a summary with no path prints no commit command (an empty pathspec would commit the whole index) | `test_rollback_stages_only_what_git_tracked` |
| 265-S2 | the CLI sets a progress sink (`memory_organise.progress_to`) and the apply prints `backup:` and `rollback:` to stderr the moment the archive exists; a record of what the apply WILL write (planned moves with the manifest's sha, planned rewrites with the preview's sha) is written before any write, so the printed rollback of a stopped run restores byte-identical | `test_an_interrupted_apply_names_its_rollback` |
| 265-M7 | `restore_mtimes`: every file whose bytes equal the archive's gets the archive's mtime back, as the rollback's last step, after its own bridge (which regenerates an organised dir's index) | `test_rollback_restores_the_archive_mtime_of_an_unchanged_file` |
| hint census | 26.5's hints print through `memory_organise.ORGANISE_LINES` (`caller-store`, `daemon-down`, `deferred-check`), registered in `_HINT_TABLES`; the lock line names no route (its backticks dropped); GREEN's `test_every_organise_hint_works` plants each class and follows its route as printed | `test_hint_census_ratchet[ratchet]` |

{#a4-table}

**Runs.** `green-265-a4-r1` (`2a1c5649`, `LANE_GUARDS=0`, local slot rmxtest5, with the
census node): 3 failed, 90 passed. S2's rollback kept the rewritten `savestate_s2.md` (no
record existed yet when the run stopped); M7's `.memory_hooks.json` got a new mtime from the
rollback's own bridge after the restore; `test_every_organise_hint_works[caller-store]`
failed on the line's route (see [[#a4-open]]). `green-265-a4-r2` (`88bbd8fb`,
`LANE_GUARDS=0`, rmxtest5): 1 failed, 88 passed; the one is `[caller-store]`.
`green-265-a4-r3` (`b2e3c3b3`, the guarded default, 142 repo guards added, rmxtest5): 1
failed, 1010 passed, 1 xfailed; the one is `[caller-store]`, and `test_hint_census_ratchet` passes. `green-265-a4-final` (`a786dbe9`, guarded): 1 failed, 1 error,
1010 passed, 1 xfailed (the caller-store case's first follow, see [[#a4-caller-store]]). **The run of
record** is `green-265-a4-final2` (`351e3eb0`, the guarded default, 142 repo guards, rmxtest4):
**1011 passed, 1 xfailed**, exit 0. {#a4-runs}

**Census of sites.** B1's mechanism (a record read back from disk after the writes): the ids
(fixed) and `index_shas` after the bridge. The index files are left as they are: they are
derived, the bridge's own regeneration is the write they record, and a rollback that misreads
one restores the archive's index beside the archive's memory files, so no memory content is
lost. S1: `Git.stage` has two callers. The apply's stays as AC-4 step 8 says (the bsd pass
read it as right); the rollback's is fixed. S2: every failure after the backup now follows a
stderr line; before the backup nothing has been written. M7: `_restore` and `_move` already
kept mtimes; the equal-bytes files were the gap, now covered for every archive file. {#a4-census}

**The caller-store route (L562, the lead's ruling (a), 2026-12-08).** The spec
(`#fresh-candidates`) and the line said `rmx daemon start` in the store's dir "registers it";
nothing on that path registers a root, and `discover_roots(include_caller=False)` reads only
launchd plists, the registry and the global store, so r1-r3 failed
`test_every_organise_hint_works[caller-store]` on the line's own route (the re-run was refused
with the same line). The line now names `rmx daemon launchctl install` in the dir (launchd
then supervises the store and runs its `rmx daemon start`, still named in prose, so R3's
"rmx daemon start" holds), and `#fresh-candidates` says so. The case runs that route
through the CLI entry in-process, in the dir the line names, with launchd (a registered
process boundary, `workflow/test_mock_registry.md`) faked as its other tests fake it:
`launchctl.subprocess.run` as a state machine, `LAUNCH_AGENTS_DIR` at the test's HOME and
`RMX_BIN` answering the deployed identity. `launchctl.install`, the identity guard and
discovery's plist reading run for real. A first try with a fake `launchctl` on a child's PATH
(`green-265-a4-final` at `a786dbe9`, guarded: 1 failed, 1 error, 1010 passed, 1 xfailed) was
refused by the test sandbox, which blocks a mutating `launchctl` from any process
(`SandboxViolation ... launchctl bootstrap`, exit 86, and the teardown error for it). The
apply run again resolves gamma and, with no daemon up, is refused by the `daemon-down` line
naming gamma's dir. {#a4-caller-store}

**MEH (recorded here only, L610).** When the rollback's bridge defers, the index
regeneration runs later, after `restore_mtimes`, and moves the sidecars' mtimes again (bytes
equal). The master merge's `fixed-is-reachable` note is g11a-B2's mechanism, fixed on G11a's
branch. {#a4-open}

## Self-audit {#self-audit}

```
SA-1 real:     rmx memory organise <copy of refmatrix's memdir> (preview, --check, --apply,
               --check, --rollback) -> 408 moves, 2 by_prefix, index: ok; apply exit 0;
               check after it clean; rollback leaves the copy byte-identical to the live dir
               (#wall-copy). The fixture runs: green-265-r1a.log, green-265-r1b.log.
SA-10 power:   RED's tests were seen failing at 7ecf78bc (red-265.md #tests). GREEN's own
               test_a_backup_that_fails_rewrites_and_moves_nothing was not run at a
               fix-free commit: the verb did not exist before this branch. Its guard is
               pinned by its assertions (exit 1, no archive, the rewrite not made).
               Mutants m1-m7 each failed their killing test (#mutants).
SA-8 handoff:  a backup that fails after a successful stage -> ch-bsd's probe (#own-test);
               R9's "target appears" -> ch-bsd's probe (spec #risks, Q2 = a); R17 and R8
               conflicts -> L606, L607 (#spec-issues); mutant m8 ("refuse every unplaceable
               directory", A2) killed at b1bff5c9 (#mutants); bug-624 and bug-213 close at the merge (the lead writes the
               registry status with the merge sha).
```

{#self-audit-body}

rel: implements -> [[task-26.5-memory-organise-verb#acceptance]]
rel: depends-on -> [[red-265-notes]]
