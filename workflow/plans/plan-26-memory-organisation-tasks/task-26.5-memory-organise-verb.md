---
gmd: "0.1"
id: task-26.5-memory-organise-verb
title: "Task 26.5: rmx memory organise, the one mover of a memory dir's files into ADR-0005's type folders: memdir-resolved store, preview, backed-up apply (git mv where tracked), id-aware rollback, check"
tags: [task, plan-26, verb, memory-dir, migration, backup, rollback, git]
metadata:
  node_type: task
  status: approved
  plan: plan-26-memory-organisation
  kind: feature
  created: 2026-11-09
  updated: 2026-12-07
---

# Task 26.5: `rmx memory organise` {#root}

> Plan: [[plan-26-memory-organisation]] · kind: feature (RED and GREEN apart, L377, L379) ·
> status: approved (L551) · release: **0.94.0** (L548), after plan-35 and plan-33, before CF2's
> GREEN; 29b's split opens 0.95.0 after it (L549); 26.8 stays in 0.98.0 · depends on 26.1-26.4
> (merged) and bug-208's fix (merged before this task's GREEN, Q312) · read at `3b3e4cca`; to `1d082075` only a skill
> template changed under `src/` · rewrites the 2026-11-27 text, archived whole as
> [[task-26.5-memory-organise-verb-2026-11-27]].

rel: part-of -> [[plan-26-memory-organisation]]
rel: supersedes -> [[task-26.5-memory-organise-verb-2026-11-27]]
rel: implements -> [[refmatrix/adr-0005-memory-dir-layout#decision]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering#rule-l1]]
rel: depends-on -> [[refmatrix/adr-0008-two-tier-verb-host#budgets]]
rel: depends-on -> [[task-26.2-bridge-move-safety]]
rel: depends-on -> [[task-26.4-savestate-mtype-normalisation]]
rel: depends-on -> [[plan-27-memory-fleet-rollout#open-questions]]
rel: derives-from -> [[agent-brief-arch-265]]
rel: derives-from -> [[bug_registry#bug-213]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: related-to -> [[task-cf2-generated-config-ahead-of-runtime]]

**Goal.** One verb moves a memory dir's files into ADR-0005's type folders, with a preview, a
backed-up apply (`git mv` where tracked), an id-aware rollback and a check, and is safe to run on
the user's own dir from its deploy. ADR-0005 makes it the only mover
([[refmatrix/adr-0005-memory-dir-layout#consequences]]); the save-state command already tells
agents so, and 0.93.0 has no such command (bug-624, closed by this task). The user, 2026-12-07:
"we need memory organize specs and scheduled", then "put it in 0.94.0" (L548). {#why}

## Today's tree {#today}

Read 2026-12-07; the live dir by listing only.
- **refmatrix's live dir is marked but flat.** The lead placed `.memory-layout` by hand on
  2026-12-04 (L373, L437) as `{"layout": 1}`, with no `organised` or `backup` key. Since then
  save-state writes `savestates/` (6 files) and agents write type folders. 408 memory files
  still sit at the top level: 129 feedback, 189 project, 32 reference, 58 save-states. 2 carry
  `type:` outside `metadata` (bug-544's shape). No name is both at the top and in a folder.
  `~/.claude` tracks 2 of its files (`MEMORY.md`, `project_csn_production_harness.md`) and has
  768 dirty entries. {#today-live}
- **The bridge reads the cwd's store.** `cli._sync_memory_dir(memdir)` reaches
  `_ingest_gmd_sync`, which takes `root = _root()`. `handoff.finalize_save_state` passes no root,
  so an MCP save-state for store B, from a process whose store is A, bridges A (r2 m8 holds).
  ADR 0006 L1 forbids a new import of `refmatrix.cli` outside it; `handoff` is the census's one
  taker of `_sync_memory_dir`. {#today-bridge}
- **The slug resolver** is `discovery.root_from_projects_slug` over `discover_roots()`, which
  still adds the caller's own root. ADR-0005 drops it for this verb
  ([[refmatrix/adr-0005-memory-dir-layout#amend-2026-11-27]], P3). {#today-resolver}
- **The index refusals** are `memory_index.REFUSALS`, raised inside `_write_organised`; nothing
  answers "would it refuse" without writing. The bridge's `forced` term reads 0: nothing forces
  yet. `normalise_savestate_types` returns per-file `error` entries and leaves printing them to
  this verb. {#today-index}
- **Open:** bug-213 (`ingest_gmd._OrganisedDirs` judges a file or subdir target against the
  wrong memdir). Not built: 29.2, 29.3 (write context, `run_git`), 29.6, 31.2, 31.6. {#today-open}

## Scope {#parts}

In: the verb, its CLI and mod adapters, the bridge's `root=`, and bug-213 (AC-7). Out, by
ruling: bug-208, a one-agent bug fix merged before this task's GREEN (Q312); the bug-220
reroute, its own spec released with 31.6 before 26.8's AC-5b (Q313); bug-202's two rows, 27.5's
(Q114 = a). This task edits no `_DERIVE_PASS_MODULES` module (`ingest.py`, `ingest_gmd.py`,
`session_ingest.py`), so its release flips no derive verdict and needs no Q40 reingest.
{#parts-body}

It is built against today's tree: 29.2, 29.3 and 29.6 are not built, so cites are by symbol and
whichever lands second adapts (the bridge's `root=` becomes 29.3 slice h's write context; its git
calls move to 29.3 slice a's helper). {#fresh-plan29}

## Interface {#interface}

### The verb and its adapters {#d1-surface}

`rmx_memory_organise(root, *, memory_dir, action="preview", archive=None, only=None,
require_cwd_match=False, prefer_archive=())` in `verbs.py`; the body is a new engine module,
`memory_organise.py`, which imports nothing from `refmatrix.cli`. `action` is one of `preview`,
`apply`, `rollback` (with `archive`), `check`. The declaration: `writes={"apply", "rollback"}`,
`idempotent_by={"apply": "natural", "rollback": "natural"}` (a repeat finds nothing to move or
restore), `timeouts` 20 s for `preview` and `check` and 600 s for `apply` and `rollback` (the
bridge's 120 s wait plus a full memdir bridge; re-declared from a measured p99 at RED), so the mod
serves the two writes submit-then-poll ([[refmatrix/adr-0008-two-tier-verb-host#budgets]]). It
never opens `Store()`; every store read (`memory_iter`) and write goes through the resolved
store's daemon. {#d1-body}

The CLI `rmx memory organise MEMORY_DIR [--apply | --rollback ARCHIVE | --check] [--only FOLDER]
[--store-from-memdir | --require-cwd-match] [--prefer-archive ID]...` (`cli/memory_cmds.py`)
and the mod tool (generated by `python -m refmatrix.modgen --write`) only parse and render; the
verb's CLI twin joins `verbs.py`'s two twin tables. `--store-from-memdir` is the default mode and
names it for callers such as 26.8 and plan-27. `--only FOLDER` narrows the plan, and an apply
of it, to moves into one folder; the marker, index and bridge steps still run. {#d1-cli}

**The name is fixed (L548).** The command path is `memory organise` and the verb
`rmx_memory_organise`, British spelling, exactly as `templates/commands/save-state.md:60` spells
the route. No `organize` alias. CF2's R10, built after this task in the same release, is the
guard on the spelling. {#d1-name}

**Store-less refusal.** The verb is exempt from `verbs.refuse_storeless_verb_write`, with its
reason in `tests/test_global_memory.py`'s `_STORELESS_EXEMPT`: it never writes a store chosen from
the caller's directory, and a memdir with no store is file-only by design. {#d1-storeless}

### Result and exit codes {#exit-codes}

The result carries: `action`, `memdir` (as given), `resolved` (the symlink target, or the same),
`store` and `partition` (or `no store`, or `held`), `plan` (D3's classes), `prose`, `git`,
`marker`, `index`; after a write also `backup`, `rollback_command`, `moved`, `vanished`,
`appeared`, `normalise_errors`, `bridge` (its counts, or `deferred`, or `error`, or `held`),
`staged` (paths and the commit command); and `status` with `exit`:

| exit | when |
|---|---|
| 0 | preview done; apply or rollback done in an untracked dir; check clean |
| 1 | check findings; a failure after the lock: the backup, a git call, a move, the index write after the moves, the bridge's `error` |
| 2 | refused before any change: the path, the store, `--require-cwd-match`, the daemon down, the lock held, an unreadable marker, a wrong archive |
| 3 | apply or rollback done in a tracked dir: staged, awaiting the user's commit |
| 4 | apply refused by the index verdict |

On MCP and the mod an exit-2 refusal raises `VerbArgsError` (input and store resolution) or
`VerbError` naming the fix (daemon, lock, marker, archive); the rest return the result.
{#exit-codes-body}

## Acceptance criteria {#acceptance}

Each names its tests (the R ids of [[#red]]).

### AC-1. The store comes from the memdir, never the cwd {#d2-store}

- `memory_dir` must be absolute, checked first, before any normalisation, and lie as given
  under `~/.claude/projects/<slug>/`. It is never `.resolve()`d before the lookup (a symlinked
  memdir resolves out of `projects/`). Otherwise exit 2 with "pass the
  `~/.claude/projects/<slug>/memory` path, not its symlink target or a relative path" (r2 m2,
  r3 m10). R2. {#d2-path}
- The slug is matched by `discovery.root_from_projects_slug` against the supervised roots, the
  registry and the global store, never the caller's root; when only the caller's root would
  match, exit 2 naming it and `rmx daemon start` there (P3). A well-formed slug that matches
  nothing is `no store`: files organised, bridge not run, and said. The partition is the
  resolved root's (`verbs.memory_partition(root)`). No new copy of the slug rule (bug-342). R1,
  R3. {#fresh-candidates}
- The home dir's memdir resolves to the global store and is **held**: its files are organised,
  its bridge is not run and the result says `held (plan-27 Q4)`, until 27.1 reports which
  partition it lands in. R3. {#d2-home}
- `--require-cwd-match` refuses (exit 2, both roots named, nothing changed) when the caller's
  store differs. On MCP or the mod, an explicit `root` or `project` naming another store is a
  `VerbArgsError` naming both and nothing runs; the transport's default root is ignored, as the
  cwd is (s11). R1. {#d2-explicit}
- The bridge takes the root: `_sync_memory_dir(memdir, root=)` and `_ingest_gmd_sync(root=)`.
  `finalize_save_state` passes its `root` (r2 m8). The verb reaches the bridge through
  `handoff`, never a new `refmatrix.cli` import (Q317). R1, R4. {#d2-bridge}
- `apply` and `rollback` refuse before the backup (exit 2, `rmx daemon start` named) when the
  resolved store, which their bridge will write, has its daemon down (Q314); `no store` and
  `held` have no bridge and no such check. Busy is not down: AC-4 step 7. R12. {#d2-daemon}

### AC-2. Preview {#d3-preview}

With no flag nothing changes. The plan walks the RESOLVED memdir with `memory_layout`'s one walk
(`iter_memory_files`: no dotfile, dot-dir, `MEMORY.md` or `README.md`) and names, with counts:
- each move `(from, to)`: the folder is `folder_for_type(metadata.type)`; a file with no
  `metadata.type` is placed by its filename prefix and listed `by_prefix` (bug-544's shape);
- `unplaceable`, each with its reason: an unknown type (`folder_for_type` raises), no type and no
  known prefix, a `.md` without GMD frontmatter, a frontmatter the GMD parse refuses (31.1);
  they stay where they are;
- files already in place; the walk's `skipped` paths (symlinked folders, dangling links);
- `type_mismatch` (report-only, [[refmatrix/adr-0005-memory-dir-layout#authority]]);
- `misfiled_savestates`: a `savestate_*` stem outside the top level and `savestates/`, never
  moved (R-264c);
- 26.4's save-state type rewrites (`normalise_savestate_types(apply=False)`);
- `duplicate_ids`; `conflicts` (the target exists with other bytes);
- `mtype_repair`: rows of unmoved files whose stored mtype disagrees with `#authority` (R-264b);
- `moved_legacy`: the rows, other than a file's id row, whose resolved `source_path` equals a
  planned move's from-path (26.2 AC-1b), and `refresh_pending` (26.2's bridge dry-run term),
  both read through the daemon; `n/a` with no store; {#rev-round-5}
- the store and partition (or `no store`, `held`); whether the memdir is a symlink, and its target;
- `git_tracked: <toplevel> <n> of <m>` or `untracked`;
- `prose_lines` and `prose_chars` carried from `MEMORY.md` (26.1 AC-5);
- the marker: `absent`, or its keys;
- `index: ok | refuse(<key>)` (AC-3), with the path of the rendered `MEMORY.md`.

R5.

### AC-3. The index verdict comes first, from memory_index itself {#d4-index}

When moves are planned, the preview copies the resolved dir (dotfiles included) to
`~/.refmatrix/backups/memory-organise/preview-<slug>-<ts>/`, applies the planned moves and the
marker there, and runs `memory_index.write` on the copy. Its refusal key (`REFUSALS`) is the
verdict. The rendered index is kept as `preview-<slug>-<ts>.md` beside the copy, and the copy is
then removed; nothing is written into the memdir. No refusal check is copied, so 26.7's rule and
I1.h's cap reach this verb with no edit (r2 s5, L301). `apply` on `refuse` exits 4 before the
backup and the first move, and the dir is byte-identical. With no move planned there is no copy
and `index` reads `not staged`. R6. {#d4-body}

### AC-4. Apply {#d5-apply}

Under the lock (AC-8), each step runs only after the one before succeeded:
1. AC-3's verdict and AC-1's daemon check. An apply with no move, no type rewrite and a marker
   that already holds `organised` is a no-op: no backup, exit 0. R8.
2. **Backup:** `~/.refmatrix/backups/memory-organise/<slug>-<UTC ts>.tar.gz` of every file under
   the resolved memdir, `MEMORY.md`, sidecars, dotfiles and dot-dirs included. Its member count
   must equal a full `os.walk`'s, not `iter_memory_files`' (M7). A failed backup moves nothing:
   exit 1. Then the rollback command is printed (AC-8). R7.
3. 26.4's `normalise_savestate_types(apply=True)` (R-264d). Each `error` entry (a symlink, a
   file with no frontmatter, an unreadable file, a write or mtime failure) is printed and counted
   in `normalise_errors`; the run goes on, and `--check` stays red on that file. R19.
4. **Moves,** inside the resolved memdir: `git mv` in the owning repo of the resolved path for a
   file `git ls-files` lists, else `os.replace` with the mtime restored. A conflict is never
   overwritten: both stay, listed. A source that vanished or a target that appeared since the
   plan is skipped and listed (`vanished`, `appeared`). A tracked move is never a delete plus an
   untracked file (S1). A failed git call stops the run before its move, exit 1, naming the call
   and the rollback command. R8, R9, R10.
5. **Marker:** written atomically as
   `{"layout": 1, "organised": "<ISO-8601 with offset>", "backup": "<archive>"}`, merged over an
   existing marker's keys ([[refmatrix/adr-0005-memory-dir-layout#amend-2026-12-07]]). An
   unreadable marker, or one with another layout, is never overwritten: it fails AC-8's check
   before the backup. R8, R20.
6. **Index:** `memory_index.write` (the organised renderer). Hooks need no rewrite: an id-keyed
   sidecar keeps its keys, and a path-keyed one (a flat dir's) is read with its id aliases
   before the moves and written id-keyed, so every curated hook survives. A refusal here is a
   bug: printed, exit 1, the rollback command printed. R8.
7. **Bridge** through the resolved daemon. The `mtype_repair` rows go through the hash gate: a
   daemon op clears their `gmd_content_hash` first (Q315), and `forced` counts them; a moved
   file is re-ingested by 26.2's move refresh. The result carries `moved`, `stale_before`,
   `forced`, `moved_legacy` (equal to the preview's), `duplicate_ids`, `mtype_normalised` and the
   embed counts. A bridge `error` leaves the moves, index and marker in place, prints the error
   and `rmx ingest-gmd --as-memory <memdir>` as the re-run, and exits 1. `no store` and `held`
   skip this step, said. R8, R18.
8. **Tracked dir** (any file listed): the index and the marker are staged with the moves; the
   bridge has run; then the staged summary, the count of dirty entries outside the staged paths
   with those under the memdir named, the exact `git -C <toplevel> commit -m '<msg>' -- <paths>`
   (never `-a`), exit 3. The user commits (r2 m5,
   [[refmatrix/adr-0005-memory-dir-layout#git-tracked]]). R10.
{#d5-body}

A deferred bridge has bridged nothing: when `_sync_memory_dir` returns `deferred` (another ingest
job holds the slot past `RMX_BRIDGE_WAIT_S`), the apply prints
`bridge: DEFERRED behind ingest job <id>` with the reason, carries no counts (never zeros),
leaves the exit to the other rules (P4), and `--check` stays red through `refresh_pending` until
a bridge has run (s7). R11. {#fresh-deferred}

Recall proves the apply, not `memory get`: in the resolved root, `rmx memory recall` returns a
phrase unique to a moved save-state, `rmx recall-state` resumes the newest save-state by 26.1's
ordering, and moved files keep their mtimes. R8. {#d5-recall}

### AC-5. Rollback is per id {#d6-rollback}

`--rollback <archive>` first checks the archive: it must exist, open, and belong to this memdir
(its slug and the marker's `backup`, when present, agree); otherwise exit 2. R14. Then it
compares each id's current file, wherever it is, with the archive's copy:

| current vs archive (same id) | action |
|---|---|
| same bytes | back to its archive path, mtime kept (`git mv` where tracked) |
| different bytes (edited or re-saved after the backup) | the current bytes are kept; the archive copy goes to `~/.refmatrix/backups/memory-organise/aside-<slug>-<ts>/<archive path>` with one line `kept current <path>; archive copy set aside at <aside path>`; `--prefer-archive <id>` swaps the two |
| only in the archive | restored to its archive path |
| only now | kept, listed |
| one id at two paths now | a conflict: both untouched, listed |

{#d6-table}

- **Where a kept file lives.** In a rollback to a marked archive it stays at its current path.
  In a rollback to a flat archive (no marker in it) it moves to its archive path with its current
  bytes and mtime: a flat dir keeps save-states at the top level, and a `savestates/` copy beside
  the next top-level save of the same session would trip 26.2's duplicate-id refusal. (arch-265:
  this reconciles AC-7's "keep it at its current path" with 26.3 GREEN's "no `savestates/`
  remains" in the 2026-11-27 text.) {#d6-kept}
- **Non-memory files** (`MEMORY.md`, the sidecars) are restored from the archive only when
  unchanged since the apply and no file was kept away from its archive path; otherwise their
  archive copies go aside with a report line, and the index is regenerated with the organised
  renderer before the marker step, so carried prose survives (r4 m1). When `MEMORY.md` is
  restored it is final and not regenerated. {#impl-notes-r5}
- **The marker** returns to the archive's state: absent there, it moves aside and
  `is_organised` is False (r3 m6); present there, its archived bytes return.
- **Folders** the archive did not hold are removed once empty, `savestates/` included (26.3
  GREEN).
- Then the bridge runs again. In a tracked dir the rollback stages and exits 3.

R13, R14. {#d6-body}

### AC-6. Check, and the save-state line {#d7-check}

`--check` changes nothing. It exits 1 on a file out of place, a misfiled save-state stem
(R-264c), a mis-typed save-state, a duplicate id, an `mtype_repair` row, `refresh_pending > 0`
(with `moved_legacy` on its own line, r5 s1; a deferred or failed bridge shows here) or, when
moves are planned, `index: refuse`. `type_mismatch`, `by_prefix` and `unplaceable` are reported
and do not fail it. R15.

In a marked dir `rmx save-state` prints its one-line `organise --check` summary on stderr, also
when it ends in `SaveStateIncompleteError`; never on `--precompact` (every PreCompact stdout byte
becomes summary text); not under `--no-sync`. In a flat dir it prints nothing (Q318): until
plan-27 every other fleet dir is flat. Save-state never moves a file (plan Q2, L301). R16.
{#d7-body}

### AC-7. bug-213: a file or subdir target is judged against its memdir {#d8-bug213}

`memory_layout.memdir_of(path, *, as_given=None) -> MemdirRef | None` is the one memdir
resolver, returning the memdir and its UNRESOLVED form. It matches, in order: the
`~/.claude/projects/<slug>/memory` shape on the as-given path; the nearest ancestor with a
marker, on either form, read by `is_organised` (so a malformed marker stays a hard error); a
`~/.claude/projects/*/memory` symlink whose target holds the resolved path (one listing per
call). The unresolved form comes from the as-given path, else the symlink. bug-220's spec reuses
it. {#d8-resolver}

`rmx ingest-gmd --as-memory <file|subdir>` keeps each target's as-given form, finds the memdir
with `memdir_of`, and hands it to the call as `marker_roots` (the daemon's `ingest_gmd` op takes
it explicitly), so 26.4's save-state predicate is judged against the real memdir (R-264a). None
is one `Error:` line naming the target. It resolves no store: an explicit `--as-memory` call
writes the store it wrote before ([[refmatrix/adr-0005-memory-dir-layout#store-resolution]]).
`ingest_gmd.py` is not edited. Rows a pre-fix ingest mis-typed are AC-2's `mtype_repair`, fixed
by AC-4 step 7 (R-264b). R17, R18. {#d8-body}

### AC-8. Safe on the user's own dir from the 0.94.0 deploy {#d10-live-safe}

From the deploy any session can run the verb on its own dir, four releases before 26.8 (L548).
Nothing gates it; these make it safe:
- No flag moves nothing; `apply` runs only after AC-3's verdict and AC-4's backup.
- **The rollback is named.** Right after the backup, as the last line, and with any failure
  after the backup, the apply prints `rollback: rmx memory organise <memdir> --rollback
  <archive>`. The marker's `backup` key records the same archive.
- **One run per memdir.** `apply` and `rollback` hold an exclusive lock on
  `~/.refmatrix/backups/memory-organise/<slug>.lock` (outside the memdir), holding the pid; a
  second run exits 2 naming it.
- **The marker is checked first.** An unreadable marker, or one naming another layout, exits 2
  naming the file before the backup (ADR-0005 `#marker-encoding`).
- **A live writer is not overwritten** (AC-4 step 4), and a tracked dir stops at exit 3.

R20. {#d10-body}

## RED tests {#red}

In `tests/test_memory_organise.py` unless named. Task 23.0's sandbox: roots from
`rmx_sandbox.short_root`, daemons the tests own registered with `rmx_sandbox.register_spawn`, no
elapsed-time upper bound in any assertion. The sandbox HOME holds
`.claude/projects/<slug-A>/memory` and `<slug-B>/memory`, each with 2 feedback, 2 project and 3
save-states at the top level, 1 file in `reference/`, 1 in `impressions/`, 1 non-GMD file, 1
with `type:` outside `metadata`, a `MEMORY.md` with one prose line, and a curated hook on one
memory; two throwaway stores with registered daemons; the real CLI and the MCP tool. Nothing is
faked: the read-only backups dir is real mode bits, R11's held job is a real ingest job on B
held open by a gate (rule 6), R12's daemon is stopped, R20's lock is held by a test process.
Verify runs on the lane slots, group B (rule 9). E is the error at `3b3e4cca`.

| # | test | entry point | asserts | E |
|---|---|---|---|---|
| R1 | `test_the_store_comes_from_the_memdir` [default, `--store-from-memdir`, `--require-cwd-match`, explicit project] | CLI in root A on B's memdir; the MCP tool with `project=A` | rows in B, none in A (twice) / exit 2 naming both, nothing changed / `VerbArgsError` naming both, nothing changed | `Error: No such command 'organise'.` / unknown tool |
| R2 | `test_a_memdir_not_given_as_its_projects_path_is_refused` [relative, symlink target, outside `projects/`] | CLI | exit 2 with the fix text; dir and stores unchanged | no such command |
| R3 | `test_an_unregistered_store_is_named_not_found_from_the_cwd` [inside, outside, home memdir] | CLI | inside: exit 2 naming the root and `rmx daemon start`; outside: `no store`, files moved, no rows; home: files moved, `held (plan-27 Q4)`, no rows | no such command |
| R4 | `test_save_state_bridges_the_root_it_was_given` (`test_save_state.py`) | MCP `rmx_save_state`, `root=B`, from a process in A | the save-state's row in B, none in A | the row lands in A (r2 m8) |
| R5 | `test_preview_changes_nothing_and_names_every_class` | CLI | bytes and mtimes unchanged; each AC-2 class named with its count, `by_prefix` and the unplaceable reasons included; `prose_lines`; the rendered `MEMORY.md` under the backups dir only, the copy gone | no such command |
| R6 | `test_apply_refuses_on_the_index_verdict_before_the_backup` | CLI `--apply`, prose at 94% of the budget | exit 4 naming `prose-share`; no archive; dir byte-identical | no such command |
| R7 | `test_a_failed_backup_moves_nothing` | CLI `--apply`, backups dir read-only | exit 1; dir byte-identical | no such command |
| R8 | `test_apply_files_every_memory_and_recall_still_finds_it` [flat with a path-keyed sidecar, flat with no sidecar and a cut index hook, marked-flat, symlinked memdir] | CLI `--apply`, then `rmx memory recall`, `rmx recall-state`, a second `--apply` | files in their folders, mtimes kept; marker keys merged (marked-flat keeps its own); every curated hook on its line, id-keyed (26.7 AC-C), no `…`-ended sidecar value (26.1 r4); every index link resolves; the type rewrite logged between the backup and the bridge (AC-264 d); recall returns a moved save-state's phrase; recall-state names the newest; `moved_legacy` equals the preview's; the second apply is a no-op with no new archive | no such command |
| R9 | `test_apply_never_overwrites_a_conflict` | CLI `--apply` | both files kept, `conflict` listed | no such command |
| R10 | `test_apply_in_a_git_tracked_dir_stages_and_stops` [all tracked, 2 of many tracked] | CLI `--apply` in a `git init` sandbox with dirt outside the memdir | tracked moves staged as renames, no `D` + `??` pair; index and marker staged; bridge counts printed; the commit command has `--` paths, no `-a`; the dirt counted; exit 3 | no such command |
| R11 | `test_a_deferred_bridge_is_said_and_keeps_check_red` | CLI `--apply` with an ingest job held on B, `RMX_BRIDGE_WAIT_S` small | the DEFERRED line, no counts; `--check` exit 1; after one `rmx ingest-gmd --as-memory <memdir>`, exit 0 and the counts equal the preview's | no such command |
| R12 | `test_apply_refuses_when_the_resolved_daemon_is_down` | CLI `--apply`, B's daemon stopped | exit 2 naming `rmx daemon start`; no archive; nothing moved | no such command |
| R13 | `test_rollback_is_per_id` [flat archive, marked archive] | CLI `--rollback` after an apply, a re-saved save-state and one edited feedback memory | edited files keep their new bytes (flat: at their archive paths; marked: where they are), archive copies aside with the line; the rest back with mtimes; the prose line kept; every link resolves; flat: marker aside, `is_organised` False, no `savestates/`; marked: the archived marker bytes; recall-state resumes the re-save; `--prefer-archive` swaps one | no such command |
| R14 | `test_rollback_refuses_an_archive_that_is_not_this_dirs` [another memdir's archive, a missing file] | CLI `--rollback` | exit 2 naming it; nothing changed | no such command |
| R15 | `test_check_fails_on_each_finding_and_writes_nothing` [out of place, misfiled stem, mis-typed save-state, duplicate id, hand-moved file with a legacy row, `mtype_repair`, index refuse, clean] | CLI `--check` | exit 1 naming each (`moved_legacy: 1` on its line); clean: exit 0; bytes unchanged | no such command |
| R16 | `test_save_state_prints_the_organise_line_on_stderr_only` [plain, incomplete, `--precompact`, `--no-sync`, flat dir] (`test_save_state.py`) | `rmx save-state` | stderr / stderr / neither stream / absent / absent | no line |
| R17 | `test_ingest_gmd_as_memory_judges_a_target_against_its_memdir` [file, subdir] x [misfiled project stem, `savestates/` file, unresolvable] (`test_savestate_mtype.py`) | `rmx ingest-gmd --as-memory <target>` | `project`; `session/recall-state`; one `Error:` line; the caller's store written, as before | the misfiled stem stored `session/recall-state` (bug-213) |
| R18 | `test_apply_repairs_sticky_rows_once` | CLI `--apply` on a store holding bug-213's wrong row | preview `mtype_repair: 1`; repaired, `forced: 1`; a second apply repairs 0 | no such command |
| R19 | `test_apply_prints_each_savestate_rewrite_it_could_not_make` [a symlink, no frontmatter, no type line] (`test_savestate_mtype.py`) | CLI `--apply` | the symlink and the bare file named in `normalise_errors`, never skipped silently; the no-type file gains its line, `error` None only for it | no such command |
| R20 | `test_apply_names_its_rollback_and_runs_alone` [named, locked, unreadable marker] | CLI `--apply` | the rollback line after the backup and last, and the marker's `backup` equal to it; with the lock held, exit 2 naming the pid; with an unreadable marker, exit 2 naming it; nothing changed in either | no such command |

{#red-table}

The 26.1 r4 case (a no-sidecar dir with a cut index hook, no `…`-ended sidecar value after the
moves) is R8's second fixture. {#inherit-moved-derived-265}

**Mutants GREEN kills:** the store from `_root()` (R1, R4); `.resolve()` before the lookup (R2);
the caller's root as a candidate (R3); render after the moves (R6); overwrite on conflict (R9);
a move without the mtime (R8); a path-keyed sidecar dropped (R8); `commit -a`, or delete plus
add (R10); deferred read as zeros (R11); an in-process bridge when the daemon is down (R12); a
path-keyed rollback, no aside, the marker kept after a flat rollback, a kept file left in
`savestates/` of a flat dir (R13); the line on `--precompact` or in a flat dir (R16); the
memdir taken from the target (R17); a skipped rewrite not printed (R19); a second run not
refused, the rollback line missing (R20).

## Files {#files}

26.5 merges in 0.94.0, before 29b opens 0.95.0 (L548, L549), so it edits the UNSPLIT `store.py`,
`daemon.py` and `verbs.py`, and 29b's split maps take its new symbols. A 6b group that edits a
file below merges before or after 26.5, never beside it. Symbols at `3b3e4cca`. {#files-why}

| file | symbols | change |
|---|---|---|
| `src/refmatrix/memory_organise.py` | new | plan, stage, apply, rollback, check, lock |
| `src/refmatrix/memory_layout.py` | `memdir_of`, `MemdirRef` (new) | AC-7 |
| `src/refmatrix/verbs.py` (5,473 lines, unsplit) | the verb (new); the two CLI-twin tables | Interface |
| `src/refmatrix/daemon.py` (8,385, unsplit) | `_run_ingest_gmd_body`'s `marker_roots`; one new op in `OPS` | AC-7; AC-4 step 7's scoped hash clear |
| `src/refmatrix/store.py` (9,426, unsplit) | a named-rows form of `Store._clear_gmd_content_hashes` | AC-4 step 7 (Q315) |
| `src/refmatrix/discovery.py` | `root_from_projects_slug` | AC-1: the caller's root left out, for this verb |
| `src/refmatrix/handoff.py` | `finalize_save_state`; the bridge entry the verb calls | AC-1 (r2 m8, Q317) |
| `src/refmatrix/cli/__init__.py` | `_sync_memory_dir`, `_ingest_gmd_sync` | `root=`, `marker_roots` |
| `src/refmatrix/cli/memory_cmds.py`, `cli/ingest_cmds.py` (`ingest_gmd`), `cli/state_cmds.py` (`save_state`) | the command; the as-given form and the memdir; the save-state line | Interface, AC-7, AC-6 |
| `mod/src/generated/*`, `docs/ARCHITECTURE.md` | regenerated | `modgen --write`, `scripts/gen-cli-tree.py` (`tests/test_docs_generated.py` fails on drift) |
| `tests/test_memory_organise.py` (new), `test_save_state.py`, `test_savestate_mtype.py`, `test_global_memory.py` (the exemption) | | R1-R20 |

{#files-table}

Not touched: `ingest.py`, `ingest_gmd.py`, `session_ingest.py` (no derive flip), `memory_index.py`
(AC-3 calls `write`), `mcp.py` (its tools come from `verbs.VERBS`), and
`templates/commands/save-state.md` (its route stays as spelled). {#files-untouched}

## Risks (self-audit) {#risks}

- **SA-5, busy is not absent.** The daemon check refuses only a down daemon; a busy one defers
  the bridge (AC-4), and R11 runs it on a real held job.
- **SA-7, failures are loud.** Every step after the backup prints the rollback command on
  failure; `normalise_errors`, `vanished`, `appeared`, `skipped` and `unplaceable` are counted
  and named. The bridge-`error` branch has no test of its own: it is the save-state bridge's
  existing error path, read through the verb's result.
- **A live writer during an apply** (a save-state, an agent) is unpinned: AC-4 step 4 skips and
  lists, but no test races a writer, since that needs a seam in `src`. ch-bsd probes it with a
  concurrent save-state loop on a large fixture.
- **The verb host.** Under the mod, `apply` runs in the session store's verb host and calls
  another store's daemon for the bridge; it is a submit-then-poll job, so no sync budget is held.
- **Cost on every save.** The save-state line runs `--check` in a marked dir; with no move
  planned it stages no copy (AC-3), so it reads files and the daemon only.
- **26.8's counts can be stale by 0.98.0:** a session may apply refmatrix's dir first. 26.8
  reads the marker's `backup` key before its own AC-0.

## What others need from it {#needs}

- **26.8 (0.98.0):** the released verb to preview, apply and check refmatrix's marked-but-flat
  dir (406 typed moves, 2 by prefix, the 2 tracked files staged, exit 3). Its marker step is done
  (L373). It starts by reading the marker's `backup` key (AC-8), and its AC-5b reingest waits on
  bug-220's spec, not on this task ([[task-26.8-refmatrix-live-rollout#ac-5b]]). {#needs-268}
- **26.7 (built):** only that the moves keep each curated hook on its line (its AC-C under the
  real mover, R8) and that AC-3's verdict is its render, called, never copied. {#needs-267}
- **plan-27 (0.98.0):** each window reads its dir's marker first; a `backup` key means a session
  organised it already. 27.0's `--merge-from` extends this verb. {#needs-27}
- **CF2 (0.94.0, after this merge):** its GREEN keeps `commands/save-state.md:60`, and R10 finds
  the route served; its D3 measurement note "GREEN removes that route" no longer holds
  (arch-cf1b amends it). {#needs-cf2}
- **29b (0.95.0):** its split maps take this task's new symbols in `store.py`, `daemon.py` and
  `verbs.py`. {#needs-29b}
- **bug-220's spec** reuses `memdir_of` (AC-7) and adds no second resolver. {#needs-220}

## Settled questions {#questions}

The user answered all seven with the recommended option, (a): L551, 2026-12-07.

- **Q312 = a, bug-208:** a one-agent bug fix of its own, merged before this task's GREEN, since
  L373's marker made the `savestates/` branch live on 2026-12-04. Not part of 26.5. {#q1}
- **Q313 = a, bug-220:** its own spec, written from the archive's `#bug220-route` with M2's
  answer ([[measurement-m2-cross-partition-rel-2026-11-29#answer]]), released with 31.6 in Q40's
  window (0.98.0) before 26.8's AC-5b. {#q2}
- **Q314 = a:** an apply whose resolved daemon is down is refused before the backup, exit 2
  (AC-1). {#q3}
- **Q315 = a:** wrong-typed rows are re-bridged by a scoped `gmd_content_hash` clear through a
  daemon op, so no derive verdict flips (AC-4 step 7). {#q4}
- **Q316 = a:** ADR-0005 `#marker` is amended
  ([[refmatrix/adr-0005-memory-dir-layout#amend-2026-12-07]]): a bare marker is valid, and the
  verb merges its keys (AC-4 step 5, AC-5). {#q5}
- **Q317 = a:** the bridge stays in `cli`, gains `root=` and is reached through `handoff`; 29.3
  slice h moves it later (AC-1). {#q6}
- **Q318 = a:** save-state's organise line prints only in a marked dir (AC-6). {#q7}

## Anchors kept for older links {#old-anchors}

The 2026-11-27 text is archived whole as [[task-26.5-memory-organise-verb-2026-11-27]]. These
anchors keep older links resolving; each names where its content went.

- bug-220's reroute, and its parts below: bug-220's own spec (Q313). {#bug220-route}
- The cross-store reroute (R-220c): bug-220's spec. {#r-220c}
- `rel:` edges across the twin purge (R-220f): bug-220's spec; M2 answered its probe. {#fresh-rel}
- The derive flip: bug-220's spec, in Q40's window; this task flips none. {#fresh-derive}
- 0.84.0's markdown routing: bug-220's spec. {#fresh-routing}
- The checked opener's refusal in the drain: bug-220's spec. {#fresh-refusal}
- One transport classifier (P5): bug-220's spec. {#fresh-classifier}
- A detached job with failed groups (P6): bug-220's spec. {#fresh-job-error}
- A non-GMD file on the sync route (P10): bug-220's spec. {#fresh-sync-plain}
- The wrap-only caller list: bug-220's spec. {#fresh-callers}
- AC-220's bounds: bug-220's spec; the general test rules are in [[#red]]. {#fresh-bounds}
- bug-202's existence check: 27.5 decides which store owns the two rows (Q114 = a,
  [[task-27.5-cliquedb-at-session-boundary#r-202b-live]]). {#r-202a}
- bug-202's single-file force: 27.5's, if it keeps the rows. {#r-202b}
- bug-202's premise of 2026-11-13: false since 2026-11-27. {#bug202-why}
- bug-202's amendment (Q114 = a): as above. {#bug202-amended}
- Revision round 2 (rollback, the index verdict): AC-5, AC-3. {#rev-round-2}
- Revision rounds 6 and 7, and the 2026-11-15 freshness note: the archive. {#rev-round-6}
- Revision round 7's bug-220 rules: bug-220's spec. {#rev-round-7}
- The freshness revision of 2026-11-15: the archive; its proposals are decided (L138, L162).
  {#rev-note-fresh}
