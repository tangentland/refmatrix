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
> status: approved (L551; redone in full under L550 and L552) · release: **0.94.0** (L548),
> after plan-35 and plan-33, before CF2's GREEN; 29b opens 0.95.0 after it (L549); 26.8 stays in
> 0.98.0 · depends on 26.1-26.4 (merged) and fix-208 (merged before this task's GREEN, Q312) ·
> code read at master `54dc52da` · the 2026-11-27 text is archived whole as
> [[task-26.5-memory-organise-verb-2026-11-27]]; [[#ledger]] accounts for every item of it.
> **L593 (2026-12-08):** a memory file this task writes declares `gmd: "0.2"`; a file it only
> moves keeps its version (36.9 D9 migrates the dir).

rel: part-of -> [[plan-26-memory-organisation]]
rel: supersedes -> [[task-26.5-memory-organise-verb-2026-11-27]]
rel: implements -> [[refmatrix/adr-0005-memory-dir-layout#decision]]
rel: depends-on -> [[refmatrix/adr-0005-memory-dir-layout#amend-2026-12-07]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering#rule-l1]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering#rule-l2]]
rel: depends-on -> [[refmatrix/adr-0008-two-tier-verb-host#budgets]]
rel: depends-on -> [[task-26.2-bridge-move-safety]]
rel: depends-on -> [[task-26.4-savestate-mtype-normalisation]]
rel: depends-on -> [[plan-27-memory-fleet-rollout#open-questions]]
rel: derives-from -> [[agent-brief-arch-265]]
rel: derives-from -> [[bug_registry#bug-213]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: related-to -> [[task-cf2-generated-config-ahead-of-runtime]]
rel: related-to -> [[task-29.5-split-giant-modules]]

**Goal.** One verb moves a memory dir's files into ADR-0005's type folders, with a preview, a
backed-up apply (`git mv` where tracked), an id-aware rollback and a check, and is safe to run on
the user's own dir from its deploy. ADR-0005 makes it the only mover
([[refmatrix/adr-0005-memory-dir-layout#consequences]]); the save-state command already sends
agents to it, and 0.93.0 has no such command (bug-624, which this task closes). The user,
2026-12-07: "we need memory organize specs and scheduled", then "put it in 0.94.0" (L548). {#why}

## Today's tree {#today}

Read 2026-12-07; the live dir by listing only.
- **refmatrix's live dir is marked but flat.** The lead placed `.memory-layout` by hand on
  2026-12-04 (L373, L437) as `{"layout": 1}`, with no `organised` or `backup` key; ADR-0005
  accepts that marker (`#amend-2026-12-07`). Since then save-state writes `savestates/` (6 files)
  and agents write type folders. 408 memory files still sit at the top level: 129 feedback, 189
  project, 32 reference, 58 save-states. 2 carry `type:` outside `metadata` (bug-544's shape). No
  name is both at the top and in a folder. `~/.claude` tracks 2 of its files (`MEMORY.md`,
  `project_csn_production_harness.md`) and has 768 dirty entries. {#today-live}
- **The bridge reads the cwd's store.** `cli._sync_memory_dir(memdir)` reaches
  `_ingest_gmd_sync`, which takes `root = _root()`; `handoff.finalize_save_state` passes no root,
  so an MCP save-state for store B, from a process whose store is A, bridges A (r2 m8 holds).
  ADR 0006 L1 forbids a new import of `refmatrix.cli` outside it (`handoff` is the census's one
  taker of `_sync_memory_dir`), and L2's ratchet forbids a new engine import of `verbs`.
  {#today-bridge}
- **The slug resolver** is `discovery.root_from_projects_slug(path)` over `discover_roots()`,
  which adds the caller's own root (`_cwd_root`). {#today-resolver}
- **The reusable pieces.** `memory_index.REFUSALS` (raised inside `_write_organised`; nothing
  answers "would it refuse" without writing); `ingest_gmd.plan_memory_refresh(store, paths,
  path_map=)`, the bridge's own path-aware classifier run read-only (26.2 AC-3); `load_hooks`,
  which aliases a path key to its file's id or stem; `normalise_savestate_types`, which returns
  per-file `error` entries for this verb to print; `Store._clear_gmd_content_hashes(con)`, the
  partition-wide clear `rmx reingest --force` uses; `verbs.snapshot_read`, the verb-layer reader;
  `verbs.require_daemon`; and `memory_index._atomic_write_text`, which fix-208 (`b2010159`)
  makes every save-state write use. The bridge's `forced` term reads 0: nothing forces yet.
  {#today-index}
- **Open:** bug-213 (`ingest_gmd._OrganisedDirs` judges a file or subdir target against the
  wrong memdir). Not built: 29.2, 29.3, 29.6, 31.2, 31.6. {#today-open}

## Scope {#parts}

In: the verb, its CLI and mod adapters, the bridge's `root=`, bug-213 (AC-7), and bug-202's
read-only existence check (AC-9). Out, by ruling: bug-208 (fix-208, Q312); the bug-220 reroute,
its own spec released with 31.6 before 26.8's AC-5b (Q313); bug-202's restore, 27.5's (Q114 = a
moved the build of `--force-rebridge` there, not the check; L-265-1). This task edits no `_DERIVE_PASS_MODULES`
module (`ingest.py`, `ingest_gmd.py`, `session_ingest.py`), so its release flips no derive
verdict and needs no Q40 reingest. {#parts-body}

It is built on today's tree: 29.2, 29.3 and 29.6 are not built, so cites are by symbol, and
whichever lands second adapts (the bridge's `root=` becomes 29.3 slice h's write context; the
git calls move to slice a's helper). {#fresh-plan29}

## Interface {#interface}

### The verb {#d1-surface}

```python
@verb("rmx_memory_organise", ..., writes={"apply", "rollback"},
      timeouts={"preview": 20.0, "check": 20.0, "apply": 600.0, "rollback": 600.0},
      idempotent_by={"apply": "natural", "rollback": "natural"})
def memory_organise(root: Path, *, memory_dir: str,
                    action: Literal["preview", "apply", "rollback", "check"] = "preview",
                    archive: str | None = None, only: str | None = None,
                    require_cwd_match: bool = False,
                    prefer_archive: list[str] | None = None) -> dict
```

- `action` rather than flags, so the declaration states which actions write and how a repeat is
  told (24.2a R14): a repeated apply finds nothing to move and a repeated rollback nothing to
  restore. `archive` is required for `rollback` and refused otherwise (`VerbArgsError`).
- **Layering.** The verb in `verbs.py` resolves the store, makes every daemon call and sequences
  the steps; a new engine module, `memory_organise.py`, does the file work (plan, stage, backup,
  moves, marker, records, rollback, lock) and imports neither `refmatrix.cli` (L1) nor
  `refmatrix.verbs` (L2's ratchet holds no entry for it). The bridge is reached through
  `handoff`, the census's one taker of `_sync_memory_dir` (Q317).
- It never opens `Store()`. Store reads go through `verbs.snapshot_read`; store writes go through
  the resolved store's daemon (the bridge and AC-4's hash-clear op).
- `timeouts`: preview and check fit the mod's 25 s synchronous budget; apply and rollback hold a
  backup, every move and a full bridge (its `RMX_BRIDGE_WAIT_S` wait included), so the mod runs
  them submit-then-poll ([[refmatrix/adr-0008-two-tier-verb-host#budgets]]). RED records each
  action's wall time on the sandbox fixture and on a copy of refmatrix's dir; GREEN re-declares
  any bound the measurement contradicts (`feedback_measure_slow_before_mechanism`).
{#d1-body}

### The CLI and the mod {#d1-cli}

`rmx memory organise MEMORY_DIR [--apply | --rollback ARCHIVE | --check] [--only FOLDER]
[--store-from-memdir | --require-cwd-match] [--prefer-archive ID]... [--json]` in
`cli/memory_cmds.py`, a thin adapter that renders the result; its twin joins `verbs.py`'s two
CLI-twin tables and `tests/test_verb_parity.py` covers it. `MEMORY_DIR` is required.
`--store-from-memdir` is the default mode and is named so 26.8 and plan-27 can pass it.
`--only FOLDER` narrows the plan, and an apply of it, to moves into one table folder; the marker,
index and bridge steps still run. The mod tool is generated (`python -m refmatrix.modgen
--write`); `mcp.py` needs no edit, its tools come from `verbs.VERBS`. {#d1-cli-body}

**The name is fixed (L548).** The command path is `memory organise` and the verb
`rmx_memory_organise`, British spelling, exactly as `templates/commands/save-state.md:60` spells
the route; no `organize` alias. CF2's R10 is the guard. {#d1-name}

**Store-less refusal.** `(rmx_memory_organise, "apply")` and `(…, "rollback")` join
`tests/test_global_memory.py`'s `_STORELESS_EXEMPT`, with the reason: "its store comes from the
memory dir, never the caller's directory; a memory dir with no store is organised file-only".
`writes_memory` is not edited. {#d1-storeless}

**Printed commands run as printed.** Every command the verb prints (the rollback line, the
bridge re-run, the commit command, `rmx daemon start`) has its paths shell-quoted, as
`memory_index.REFUSALS` does, and R20 runs the rollback line exactly as printed. {#d1-printed}

### Result and exit codes {#exit-codes}

The result carries `action`, `memdir` (as given), `resolved`, `store` and `partition` (or
`no store`, or `held`), `plan` (AC-2's classes), `prose`, `git`, `marker`, `index`; after a
write also `backup`, `record`, `rollback_command`, `moved`, `vanished`, `appeared`,
`normalise_errors`, `forced`, `bridge` (its counts, `deferred`, `error`, `held` or `no store`),
`staged`; and `status` with `exit`:

| exit | when |
|---|---|
| 0 | preview done; apply or rollback done in an untracked dir; check clean |
| 1 | check findings; a failure after the backup: a git call, a move, the record, the marker, the index write after the moves, the bridge's `error` |
| 2 | refused before any change: the path, the store, `--require-cwd-match`, the daemon down, the lock held, an unreadable marker, a wrong archive, `archive` with the wrong action |
| 3 | apply or rollback done in a tracked dir: staged, awaiting the user's commit |
| 4 | apply refused by the index verdict |

A failed backup is exit 1 with nothing moved. On MCP and the mod an exit-2 refusal raises
`VerbArgsError` (the path, the store, the archive, the action) or `VerbError` naming the fix
(the daemon, the lock, the marker); the rest return the result. {#exit-codes-body}

## Acceptance criteria {#acceptance}

Each criterion says why, and names its tests (the R ids of [[#red]]).

### AC-1. The store comes from the memdir, never the cwd {#d2-store}

- **The path.** `memory_dir` must be absolute (checked first, before any normalisation) and be,
  as given, `~/.claude/projects/<slug>/memory`. It is never `.resolve()`d before the lookup,
  because a symlinked memdir (viascope's) resolves out of `projects/` and would match no slug.
  A relative path, a resolved symlink target, the slug dir itself or a subdir of the memdir exits
  2 with "pass the `~/.claude/projects/<slug>/memory` path, not its symlink target or a relative
  path" (r2 m2, r3 m10). A subdir is refused because organising `feedback/` as if it were the
  memdir would move files inside it. R2. {#d2-path}
- **The candidates.** The slug is matched by `discovery.root_from_projects_slug` against the
  supervised roots, the registry and the global store, never the caller's root (P3,
  ADR-0005 `#amend-2026-11-27`): `discover_roots` gains an `include_caller=True` keyword that this
  verb passes as False, and the slug rule stays the one in `discovery` (bug-342). When only the
  caller's root would match, exit 2 naming it and `rmx daemon launchctl install` there, which
  makes it launchd-supervised and so a candidate (`rmx daemon start` registers nothing: the
  lead's ruling (a) on green-265's L562 question, 2026-12-08); without that, a store neither
  supervised nor registered would resolve only when the caller stands in it. A well-formed slug matching nothing is `no store`: files organised, bridge not
  run, and said. The partition is the resolved root's (`verbs.memory_partition(root)`). R1, R3.
  {#fresh-candidates}
- **The home memdir is held.** The home dir's memdir resolves to the global store, whose files
  plan-27 Q4 says to organise without changing what they bridge into until 27.1 reports. So its
  files are organised and its bridge is not run, with `bridge: held (plan-27 Q4)`. R3. {#d2-home}
- **The cwd never decides.** `--require-cwd-match` refuses (exit 2, both roots named, nothing
  changed) when the caller's store (`discovery.store_for_cwd`) differs. On MCP or the mod an
  explicit `root` or `project` naming another store is a `VerbArgsError` naming both, and nothing
  runs; one naming the memdir's own store runs exactly as the default does; the transport's
  default root is ignored, as the cwd is (s11). R1. {#d2-explicit}
- **The bridge takes the root.** `_sync_memory_dir(memdir, root=None)` and
  `_ingest_gmd_sync(…, root=None)` gain the keyword (None keeps today's callers unchanged);
  `handoff.finalize_save_state` passes its `root`, which fixes r2 m8 for every MCP save-state;
  the verb passes the resolved root through `handoff`. R1, R4. {#d2-bridge}
- **Writes need the daemon.** `apply` and `rollback` call `verbs.require_daemon(root)` before
  the backup when a bridge will run: absent is exit 2 naming `rmx daemon start` (Q314), so the
  bridge never falls back to an in-process writer and nothing is half done; busy proceeds, and the
  bridge may defer (AC-4). `no store` and `held` skip the check. R12. {#d2-daemon}

### AC-2. The plan and the preview {#d3-preview}

With no flag nothing changes. The plan walks the RESOLVED memdir with `iter_memory_files` (the
one walk: no dotfile, dot-dir, `MEMORY.md` or `README.md`; its `skipped` list is named). Each
file gets the first row that matches:

| file | plan | why |
|---|---|---|
| an id another file also claims | `duplicate_ids`, both stay | 26.2 refuses both rows; moving one cannot say which is real |
| a `savestate_*` stem at the top level | to `savestates/` | `#authority`: a legacy top-level save-state is a `session/recall-state` |
| a `savestate_*` stem in a folder other than `savestates/` | `misfiled_savestates`, stays | R-264c: report-only, never re-typed or moved |
| in `savestates/` | in place | the folder is authoritative; 26.4 rewrites its type |
| unknown `metadata.type`; no type and no known prefix; no GMD frontmatter; a frontmatter the GMD parse refuses (31.1) | `unplaceable`, stays, with its reason | `folder_for_type` raises on a type it cannot place; a guess is a hand-move |
| no `metadata.type`, a known prefix (`feedback_`, `project_`, `reference_`, `user_`, `guardrail_`, `impression_`) | to that folder, listed `by_prefix` | bug-544's shape: placed, and the type gap stays visible |
| in its own table folder | in place | |
| in another table folder | `type_mismatch`, stays | `#authority`: every folder but `savestates/` is report-only |
| at the top level or in a folder outside the table | to `folder_for_type(type)` | the ADR-0005 layout |
| a planned target that exists with other bytes | `conflicts`, both stay | never overwrite |

{#d3-placement}

The preview also names, with counts:
- 26.4's save-state type rewrites (`normalise_savestate_types(apply=False)`);
- `mtype_repair`: memory rows of unmoved files whose stored mtype disagrees with `#authority`
  for their file (R-264b), read through `verbs.snapshot_read`;
- `moved_legacy` and `refresh_pending`: what the apply's bridge will refresh, computed by
  `plan_memory_refresh` over AC-3's staged copy with a `path_map` from the resolved memdir to
  the copy, so the projection is the bridge's own classifier over this plan's moves (26.2 AC-1b;
  `moved_legacy` counts the rows, other than a file's id row, whose resolved `source_path` is a
  planned move's from-path); `n/a` with no store; {#rev-round-5}
- the store and partition (or `no store`, `held`); whether the memdir is a symlink, and its
  target;
- `git_tracked: <toplevel> <n> of <m>` or `untracked`, from the owning repo of the resolved path;
- `prose_lines` and `prose_chars` carried from `MEMORY.md` (26.1 AC-5);
- the marker: `absent`, or its keys;
- `index: ok | refuse(<key>) | not staged` (AC-3), with the path of the rendered `MEMORY.md`.

R5.

### AC-3. The index verdict comes first, from memory_index itself {#d4-index}

When moves are planned, the preview copies the resolved dir (dotfiles included) to
`~/.refmatrix/backups/memory-organise/preview-<slug>-<ts>/`, applies the planned moves, type
rewrites and marker there, and runs `memory_index.write(copy, out=<buffer>)`. Its refusal key
(`REFUSALS`) is the verdict, because a render that would refuse after the moves would leave an
index of dead links (r2 s5). The rendered index is kept as `preview-<slug>-<ts>.md` for review,
the copy is removed, and nothing is written into the memdir. No refusal check is copied, so
26.7's rule and I1.h's cap reach this verb with no edit (L301). `apply` on `refuse` exits 4
before the backup and the first move; the dir is byte-identical. With no move planned there is no
copy and `index` reads `not staged`. R6. {#d4-body}

### AC-4. Apply {#d5-apply}

Before any change, under AC-8's lock: the marker check (AC-8), the plan (AC-2), the verdict
(AC-3) and the daemon check (AC-1). An apply with no move, no type rewrite, no `mtype_repair`
row and a marker that already holds `organised` is a no-op: no backup, exit 0. Then each step
runs only after the one before succeeded:

1. **Backup** (AC-8): the archive and its manifest; the rollback command is printed. A failed
   backup moves nothing: exit 1. R7.
2. **Type rewrites:** `normalise_savestate_types(apply=True)` (R-264d: after the backup, which
   covers the files it rewrites). Each `error` entry (a symlink, no frontmatter, an unreadable
   file, a write or mtime failure) is printed and counted in `normalise_errors`; the run goes on,
   since the bridge stores those rows by `#authority` anyway, and `--check` stays red on the file.
   R19.
3. **Moves,** inside the resolved memdir, creating a table folder on first use: `git mv` in the
   owning repo for a file `git ls-files` lists, else `os.replace` with the mtime restored (S2).
   A source that vanished or a target that appeared since the plan is skipped and listed
   (`vanished`, `appeared`): a save-state or an agent may write during the run, and neither is
   overwritten. A tracked move is never a delete plus an untracked file (S1). A failed git call
   stops the run before its move, exit 1, naming the call and the rollback command (fail closed
   on every git call). R8, R9, R10.
4. **Record:** `<archive>.applied.json` beside the archive holds the sha256 of every file the
   apply moved or rewrote, at its new path. AC-5 reads it to tell "unchanged since the apply"
   from "edited after it".
5. **Marker:** written with `memory_index._atomic_write_text` (the one atomic-write helper) as
   `{"layout": 1, "organised": "<ISO-8601 with offset>", "backup": "<archive>"}`, merged over an
   existing marker's keys, which are kept (ADR-0005 `#amend-2026-12-07`). R8.
6. **Index:** `memory_index.write(memdir)`, the organised renderer. Hooks need no rewrite:
   `load_hooks` aliases a path key to its file's id or stem, so a moved file keeps its curated
   hook, and the organised write keys the sidecar by id (26.1 AC-4). A refusal here is a bug,
   since AC-3 ran the same render: printed, exit 1, the rollback command printed. The record
   gains the sha256 of `MEMORY.md` and the sidecars. R8.
7. **Bridge** through the resolved daemon. First the `mtype_repair` rows go through the hash
   gate: a new daemon op clears their `gmd_content_hash` (Q315), and `forced` counts them; a
   moved file needs no force, since 26.2's path-aware refresh re-ingests it now that the marker
   is on. Then `_sync_memory_dir(memdir, root=)`. The result carries `moved`, `stale_before`,
   `forced`, `moved_legacy` (equal to the preview's), `duplicate_ids`, `mtype_normalised` and
   the embed counts. A bridge `error` leaves the moves, index and marker in place, prints the
   error and `rmx ingest-gmd --as-memory <memdir>` as the re-run, and exits 1. A hash-clear op
   that times out is `forced: not run`, said, and the bridge still runs; `--check` stays red on
   those rows. `no store` and `held` skip this step, said. R8, R18.
8. **Tracked dir** (any file listed): the index, the marker and the rewritten files are staged
   with the moves; then the staged summary, the count of dirty entries outside the staged paths
   with those under the memdir named, the exact `git -C <toplevel> commit -m '<msg>' -- <paths>`
   (never `-a`), exit 3. The user commits (r2 m5,
   [[refmatrix/adr-0005-memory-dir-layout#git-tracked]]). R10.

The rollback command is printed again as the last line. {#d5-body}

**A deferred bridge has bridged nothing.** When `_sync_memory_dir` returns `deferred` (another
ingest job held the slot past `RMX_BRIDGE_WAIT_S`), the apply prints
`bridge: DEFERRED behind ingest job <id>` with the reason, carries no counts (never zeros) and
leaves the exit to the other rules, since a deferral is not a failure (P4, L98); `--check` stays
red through `refresh_pending` until a bridge has run (s7). R11. {#fresh-deferred}

**Recall proves the apply, not `memory get`.** In the resolved root, `rmx memory recall`
returns a phrase unique to a moved save-state, `rmx recall-state` resumes the newest save-state
by 26.1's ordering, and moved files keep their mtimes. R8. {#d5-recall}

### AC-5. Rollback is per id {#d6-rollback}

`--rollback <archive>` runs under AC-8's lock, and refuses (exit 2) before any change when the
archive is missing, unreadable or another dir's (its manifest's memdir and resolved path must
equal this call's), or when a bridge will run and the daemon is down. R14. It then compares
each id's current file, wherever it is, with the apply's record (for a file the apply did not
touch, with its archive copy):

| current file (same id) | action |
|---|---|
| unchanged since the apply (equal to the record) | the archive's bytes go back to the archive path, mtime kept (`git mv` where tracked) |
| changed after the apply (edited or re-saved) | its current bytes are kept (where: below); the archive copy goes to `~/.refmatrix/backups/memory-organise/aside-<slug>-<ts>/<archive path>` with one line `kept current <path>; archive copy set aside at <aside path>`; `--prefer-archive <id>` swaps the two for that id |
| only in the archive | restored to its archive path |
| only now (new after the apply) | kept, listed |
| one id at two paths now | a conflict: both untouched, listed |

{#d6-table}

- **Why the record.** A save-state the apply re-typed differs from its archive copy without
  anyone editing it; compared with the archive it would read as "edited" and stay re-typed.
  With no record (an apply that died before step 4), the comparison is with the archive copy and
  every difference is kept current: the safe direction, since nothing written after the backup
  is lost. {#d6-record}
- **Where a kept file lives.** In a rollback to a marked archive it stays at its current path.
  In a rollback to a flat archive (no marker in it) it moves to its archive path with its current
  bytes and mtime: a flat dir keeps save-states at the top level, and a `savestates/` copy beside
  the next top-level save of the same session would trip 26.2's duplicate-id refusal. This
  reconciles the archived AC-7 ("keep it at its current path") with 26.3 GREEN's "no
  `savestates/` remains". {#d6-kept}
- **Non-memory files** (`MEMORY.md`, the sidecars): restored from the archive only when equal
  to the record and no file was kept away from its archive path; otherwise their archive copies
  go aside with a line, and the index is regenerated with the organised renderer BEFORE the
  marker step, so carried prose survives (r4 m1). A restored `MEMORY.md` is final. {#impl-notes-r5}
- **The marker** returns to the archive's state: absent there, it moves aside, so
  `is_organised` is False and the dir has HEAD's behaviour back (r3 m6); present there, its
  archived bytes return.
- **Folders** the archive did not hold are removed once empty, `savestates/` included (26.3
  GREEN).
- **The bridge** runs with every file the rollback moved forced through the hash gate (AC-4's
  op): after a flat rollback the bridge's path-aware refresh is off (ADR-0005 `#marker`), so
  without the force their rows would keep the folder `source_path` and `refresh_pending` would
  never reach 0. A deferred bridge reads as in AC-4.
- In a tracked dir the rollback stages its moves and restored files and exits 3, as AC-4 step 8.

R13, R14. {#d6-body}

### AC-6. Check, and the save-state line {#d7-check}

`--check` changes nothing and exits 1 on: a file the plan would move, a misfiled save-state stem
(R-264c), a mis-typed save-state, a duplicate id, an `mtype_repair` row, `refresh_pending > 0`
from `plan_memory_refresh` over the dir as it is (with `moved_legacy` on its own line, r5 s1; a
deferred or failed bridge shows here), or, when moves are planned, `index: refuse`.
`type_mismatch`, `by_prefix` and `unplaceable` are reported and do not fail it, since none is a
file the verb would move. 26.8 and plan-27 use `--check` as their gate. R15.

**The save-state line** (Q318). In a marked dir the save-state verb's result carries
`organise`, a one-line summary from the check without its index verdict (no copy is staged on a
save), and `rmx save-state` prints it on stderr, also when it ends in
`SaveStateIncompleteError` (the files on disk are what it reports); never on `--precompact`,
whose stdout becomes summary text (L195, L200); not under `--no-sync`. In a flat dir there is no
line: until plan-27 every other fleet dir is flat, and the line would send agents to organise a
dir no plan window has reached. A check that fails or passes its 20 s bound makes the line read
`organise: not checked (<reason>)` and never fails the save. Save-state never moves a file (plan
Q2: moving under a live session races its writes). R16. {#d7-body}

### AC-7. bug-213: a file or subdir target is judged against its memdir {#d8-bug213}

`memory_layout.memdir_of(path, *, as_given=None) -> MemdirRef | None`, with
`MemdirRef(memdir: Path, unresolved: Path | None)`, is the one memdir resolver. It matches, in
order: the `~/.claude/projects/<slug>/memory` shape on the as-given path; the nearest ancestor
holding a marker, on either form, read by `is_organised` (so a malformed marker stays a hard
error); a `~/.claude/projects/*/memory` symlink whose target holds the resolved path (one
listing per call). The unresolved form comes from the as-given path, else the symlink; a memdir
with neither has no slug. bug-220's spec reuses this function and adds no second resolver.
{#d8-resolver}

`rmx ingest-gmd --as-memory <file|subdir>` keeps each target's as-given form, finds the memdir
with `memdir_of`, and hands it to the call as `marker_roots` (the CLI's in-process path, and the
daemon's `ingest_gmd` op, which takes an explicit `marker_roots` before deriving it from
`targets`). 26.4's save-state predicate is then judged against the real memdir (R-264a). None is
one `Error:` line naming the target. It resolves no store: an explicit `--as-memory` call writes
the store it wrote before ([[refmatrix/adr-0005-memory-dir-layout#store-resolution]]).
`ingest_gmd.py` is not edited. Rows a pre-fix ingest mis-typed are AC-2's `mtype_repair`,
repaired by AC-4 step 7 (R-264b). R17, R18. **L606 (the lead, 2026-12-08, green-265's ask):** "None" refuses a FILE target only; a directory `memdir_of` cannot place is its own memdir, as before (an unmarked directory outside `~/.claude/projects` cannot be told from a top-level memdir), and R17's `[subdir x unresolvable]` cases assert that. {#d8-body}

### AC-8. Backup, lock and safety on the user's own dir {#d10-live-safe}

From the 0.94.0 deploy any session can run the verb on its own dir, four releases before 26.8
(L548). Nothing gates it; these make it safe:
- **The lock.** `apply` and `rollback` hold an exclusive non-blocking `flock` on
  `~/.refmatrix/backups/memory-organise/<slug>.lock` (outside the memdir), with the holder's pid
  written in it; a second run exits 2 naming the pid. A dead holder's lock is released by the
  kernel. Preview and check take no lock.
- **The marker is checked first.** An unreadable marker, or one naming another layout, exits 2
  naming the file before the backup and is never overwritten (`#marker-encoding`).
- **The backup.** `~/.refmatrix/backups/memory-organise/<slug>-<UTC ts>.tar.gz` (dir mode 0700,
  archive 0600), holding every file under the resolved memdir (`MEMORY.md`, the sidecars,
  dotfiles and dot-dirs included) and a manifest (`memdir` as given, `resolved`, `created`, the
  marker's bytes or `absent`). Its member count must equal a full `os.walk`'s, not
  `iter_memory_files`' (M7). Backups and asides live outside every memdir, where the bridge
  never reads them (S3). The verb never deletes an archive.
- **The rollback is named.** After the backup, as the last line, and with any failure after the
  backup, the apply prints `rollback: rmx memory organise <memdir> --rollback <archive>`; the
  marker's `backup` key records the same archive.
- **No flag moves nothing,** and a tracked dir stops at exit 3, so nothing is committed for the
  user.

R7, R20. {#d10-body}

### AC-9. bug-202's existence check, read-only {#d11-bug202}

bug-202 left two rows in refmatrix's store, `guardrail-coordinator-lane-dispatch` and
`guardrail-two-writers-one-logical-db`, with all their anchors lost. Whether their files exist
decides whether 27.5 restores them, and 27.5 AC-5 runs only if this check found the files, so
this task runs it, at its start, as the archive and plan-26 (`#rev-round-7`, s4) keep it
(L-265-1). It writes nothing to any store or memory dir. {#r-202a-why}

- **The check.** For each id: read the row with `scripts/rmx-master memory get <id>` (a read
  verb against the live store) and record its `metadata.source_path`; test that path as written
  and as resolved; if it is absent, search for a GMD file whose frontmatter `id` equals the id,
  over `~/.claude/projects/*/memory` and the repo roots in
  [[plan-27-memory-fleet-rollout#survey]], skipping `_frameworks_and_libraries` and never from
  `/`. {#r-202a-check}
- **The log.** Every command and its result goes to
  `workflow/review-output/26.5-bug202-existence.log`, which names, per id, the `source_path`, the
  existence result and the branch taken.
- **Found (expected: on 2026-11-27 both files sat at their rows' `source_path`, in cliquedb's
  in-repo memdir):** the log hands the decision to 27.5, which settles which store owns the rows
  and, if they belong, builds and runs the single-file `--force-rebridge`
  ([[task-27.5-cliquedb-at-session-boundary#r-202b-live]]). Nothing is built or restored here.
- **Not found:** the bug-202 row's restore note is closed with the reason and the log path; the
  rows keep their bodies and are not forgotten (`feedback_decay_never_loses_knowledge`).

Its evidence is the log, read by the lead at the merge; there is no pytest, since it reads the
live store. RED runs it and commits the log. {#d11-body}

## Bounds {#bounds}

| call | bound | on expiry |
|---|---|---|
| preview, check (the verb) | 20 s declared | the mod's sync answer; the CLI's own timeout |
| apply, rollback (the verb) | 600 s declared, re-measured at RED | submit-then-poll on the mod |
| each `git` call | 30 s | fail closed: exit 1 before the next move |
| the hash-clear op | 30 s, `retries=0`, `write=True` | `forced: not run`, said; the bridge still runs |
| the bridge | `_sync_memory_dir`'s: the ingest call plus `RMX_BRIDGE_WAIT_S` (120 s) | `deferred`, said |
| snapshot reads | inside the action's deadline (`snapshot_read`) | the action's own error |
| the save-state line | the check's 20 s | `organise: not checked (<reason>)` |

{#bounds-table}

## Interactions {#interactions}

- **fix-208 (Q312).** It merges first. It makes every save-state write go through
  `memory_index._atomic_write_text`, editing `handoff.compose_save_state` and `memory_index.py`
  (its branch, `b2010159`). This task edits `handoff.finalize_save_state` in the same file and
  writes its marker and records with the same helper: GREEN bases on fix-208's merge, with no
  second atomic-write helper. {#ix-208}
- **CF2 (L548).** Its GREEN starts after this merge. R10 then resolves
  `commands/save-state.md:60`'s `rmx memory organise` against the release's manifest (`rmx
  version --json --cli`, built by CF2) and finds it served, and bug-624 closes with this task.
  CF2's D3 note "GREEN removes that route" no longer holds (arch-cf1b amends it). The lines this
  verb prints are runtime output, outside CF2's walk; [[#d1-printed]] holds them. {#needs-cf2}
- **29b (0.95.0).** Its split maps take this task's symbols: the verb to `verbs_memory`, the
  named-rows hash clear to `store_derive`, the op to `daemon_ops_catalog`, `marker_roots` with
  `_run_ingest_gmd_body` to `daemon_ops_ingest`. Its row naming `writes_memory` for 26.5 is
  stale: this task adds a `_STORELESS_EXEMPT` entry and does not edit `writes_memory`.
  `memory_organise.py` is a new file under the ceiling census and imports no `verbs`. {#needs-29b}
- **6b's fix groups.** A group editing a file in [[#files]] merges before or after this task,
  never beside it. {#ix-6b}
- **26.7 (built).** The moves keep each curated hook on its line (26.7 AC-C under the real mover,
  R8), and AC-3's verdict is 26.7's render, called, never copied. {#needs-267}
- **26.8 (0.98.0).** It previews, applies and checks refmatrix's marked-but-flat dir (406 typed
  moves, 2 by prefix, the 2 tracked files staged, exit 3) with `--store-from-memdir`. Its marker
  step is done (L373); it starts by reading the marker's `backup` key, since a session may have
  applied first, and its AC-5b reingest waits on bug-220's spec, not on this task
  ([[task-26.8-refmatrix-live-rollout#ac-5b]]). {#needs-268}
- **plan-27 (0.98.0).** Each window reads its dir's marker first: a `backup` key means a session
  organised it already. 27.0's `--merge-from` extends this verb. 27.5 AC-5 reads AC-9's log and
  runs only if the files were found; its line "the single-file bridge that 26.5 built" is stale,
  since Q114 = a put that build in 27.5. {#needs-27}
- **bug-220's spec** reuses `memdir_of` (AC-7). {#needs-220}

## RED tests {#red}

In `tests/test_memory_organise.py` unless named. Task 23.0's sandbox: roots from
`rmx_sandbox.short_root`, every daemon a test owns registered with `rmx_sandbox.register_spawn`,
no elapsed-time upper bound in any assertion, the real CLI and the MCP tool. The sandbox HOME
holds `.claude/projects/<slug-A>/memory` and `<slug-B>/memory`, each with 2 feedback, 2 project
and 3 save-states at the top level (one hand-typed `project`), 1 file in `reference/`, 1 in
`impressions/`, 1 non-GMD file, 1 with `type:` outside `metadata`, 1 with an unknown type, a
`project` file in `feedback/`, a `savestate_*` stem in `feedback/`, a file in `topics/` (outside
the table), two files sharing one id, a `MEMORY.md` with one prose line, and a curated hook on
one memory; two throwaway stores with registered daemons. Nothing is
faked: the read-only backups dir is real mode bits, R11's held job is a real ingest job on B held
open by a gate (rule 6), R12's daemon is stopped, R20's lock is held by a test process. Verify
runs on the lane slots, group B (rule 9). E is the error at master `54dc52da`.

| # | test | entry point | asserts | E |
|---|---|---|---|---|
| R1 | `test_the_store_comes_from_the_memdir` [default, `--store-from-memdir`, `--require-cwd-match`, explicit other project, explicit own project] | CLI in root A on B's memdir; the MCP tool with `project=A`, then `project=B` | rows in B, none in A (twice) / exit 2 naming both, nothing changed / `VerbArgsError` naming both, nothing changed / the default's result: rows in B, none in A | `Error: No such command 'organise'.` / unknown tool |
| R2 | `test_a_memdir_not_given_as_its_projects_path_is_refused` [relative, symlink target, outside `projects/`, the slug dir, a subdir] | CLI | exit 2 with the fix text; dir and stores unchanged | no such command |
| R3 | `test_an_unregistered_store_is_named_not_found_from_the_cwd` [inside, outside, home memdir] | CLI | inside: exit 2 naming the root and `rmx daemon start`; outside: `no store`, files moved, no rows; home: files moved, `held (plan-27 Q4)`, no rows | no such command |
| R4 | `test_save_state_bridges_the_root_it_was_given` (`test_save_state.py`) | MCP `rmx_save_state`, `root=B`, from a process in A | the save-state's row in B, none in A | the row lands in A (r2 m8) |
| R5 | `test_preview_changes_nothing_and_names_every_class` | CLI, then `--json` | bytes and mtimes unchanged; every row of the placement table hit by the fixture, with its count; `prose_lines`; `moved_legacy` and `refresh_pending` projected; the rendered `MEMORY.md` under the backups dir only, the copy gone | no such command |
| R6 | `test_apply_refuses_on_the_index_verdict_before_the_backup` | CLI `--apply`, prose at 94% of the budget | exit 4 naming `prose-share`; no archive; dir byte-identical | no such command |
| R7 | `test_a_failed_backup_moves_nothing` | CLI `--apply`, backups dir read-only | exit 1; dir byte-identical | no such command |
| R8 | `test_apply_files_every_memory_and_recall_still_finds_it` [flat with a path-keyed sidecar, flat with no sidecar and a cut index hook, marked-flat, symlinked memdir] | CLI `--apply`, then `rmx memory recall`, `rmx recall-state`, a second `--apply` | files in their folders, mtimes kept; the `type_mismatch` and `duplicate_ids` files where they were; marker keys merged (marked-flat keeps its own); every curated hook on its line, id-keyed (26.7 AC-C), no `…`-ended sidecar value (26.1 r4); every index link resolves; the type rewrite logged between the backup and the bridge (AC-264 d); recall returns a moved save-state's phrase; recall-state names the newest; `moved_legacy` equals the preview's; the second apply is a no-op with no new archive | no such command |
| R9 | `test_apply_never_overwrites_a_conflict` [planned target exists, target appears] | CLI `--apply` | both files kept; `conflict` / `appeared` listed | no such command |
| R10 | `test_apply_in_a_git_tracked_dir_stages_and_stops` [all tracked, 2 of many tracked] | CLI `--apply` in a `git init` sandbox with dirt outside the memdir | tracked moves staged as renames, no `D` + `??` pair; index, marker and rewrites staged; the bridge counts printed; the commit command has `--` paths, no `-a`; the dirt counted; exit 3 | no such command |
| R11 | `test_a_deferred_bridge_is_said_and_keeps_check_red` | CLI `--apply` with an ingest job held on B, `RMX_BRIDGE_WAIT_S` small | the DEFERRED line, no counts; `--check` exit 1; after one `rmx ingest-gmd --as-memory <memdir>`, exit 0 and the counts equal the preview's | no such command |
| R12 | `test_apply_refuses_when_the_resolved_daemon_is_down` | CLI `--apply`, B's daemon stopped | exit 2 naming `rmx daemon start`; no archive; nothing moved | no such command |
| R13 | `test_rollback_is_per_id` [flat archive, marked archive] | CLI `--rollback` after an apply, a re-saved save-state and one edited feedback memory | edited files keep their new bytes (flat: at their archive paths; marked: where they are), archive copies aside with the line; a re-typed but unedited save-state gets its archive bytes back, not set aside; the rest back with mtimes; the prose line kept; every link resolves; flat: marker aside, `is_organised` False, no `savestates/`, `refresh_pending: 0`; marked: the archived marker bytes; recall-state resumes the re-save; `--prefer-archive` swaps one | no such command |
| R14 | `test_rollback_refuses_an_archive_that_is_not_this_dirs` [another memdir's archive, a missing file, `archive` with `action=apply`] | CLI; the MCP tool for the last | exit 2 naming it; nothing changed | no such command |
| R15 | `test_check_fails_on_each_finding_and_writes_nothing` [a file to move, misfiled stem, mis-typed save-state, duplicate id, hand-moved file with a legacy row, `mtype_repair`, index refuse, only reported classes, clean] | CLI `--check` | exit 1 naming each (`moved_legacy: 1` on its line); reported classes alone and clean: exit 0; bytes unchanged | no such command |
| R16 | `test_save_state_prints_the_organise_line_on_stderr_only` [plain, incomplete, `--precompact`, `--no-sync`, flat dir, MCP verb] (`test_save_state.py`) | `rmx save-state`; MCP `rmx_save_state` | stderr / stderr / neither stream / absent / absent / `organise` in the result | no line |
| R17 | `test_ingest_gmd_as_memory_judges_a_target_against_its_memdir` [file, subdir] x [misfiled project stem, `savestates/` file, unresolvable] x [daemon up, down] (`test_savestate_mtype.py`) | `rmx ingest-gmd --as-memory <target>` | `project`; `session/recall-state`; one `Error:` line; the caller's store written, as before | the misfiled stem stored `session/recall-state` (bug-213) |
| R18 | `test_apply_repairs_sticky_rows_once` | CLI `--apply` on a store holding bug-213's wrong row | preview `mtype_repair: 1`; repaired, `forced: 1`; a second apply repairs 0 | no such command |
| R19 | `test_apply_prints_each_savestate_rewrite_it_could_not_make` [a symlink, no frontmatter, no type line] (`test_savestate_mtype.py`) | CLI `--apply` | the symlink and the bare file named in `normalise_errors`, never skipped silently; the no-type file gains its line, its `error` None | no such command |
| R20 | `test_apply_names_its_rollback_and_runs_alone` [named, locked, unreadable marker] | CLI `--apply`; the printed rollback line run in a shell | the rollback line after the backup and last, equal to the marker's `backup`, and running it as printed restores the dir; with the lock held, exit 2 naming the pid; with an unreadable marker, exit 2 naming it; nothing changed in either | no such command |

{#red-table}

The 26.1 r4 case (a no-sidecar dir with a cut index hook: no `…`-ended sidecar value after the
moves) is R8's second fixture: its hook is a prefix of the derived hook plus `…` on a line too short for the whole (L607; a `…`-ended hook that is not such a prefix is the user's edit, kept by 26.1 r3 `#s-1`). {#inherit-moved-derived-265}

**Mutants GREEN kills:** the store from `_root()` (R1, R4); `.resolve()` before the lookup (R2);
the caller's root as a candidate (R3); render after the moves (R6); overwrite on conflict (R9);
a move without the mtime (R8); a `type_mismatch` file moved (R8); `commit -a`, or delete plus
add (R10); deferred read as zeros (R11); an in-process bridge when the daemon is down (R12); a
path-keyed rollback, no aside, comparison with the archive instead of the record, the marker kept
after a flat rollback, a kept file left in `savestates/` of a flat dir, no force after a flat
rollback (R13); the line on `--precompact` or in a flat dir (R16); the memdir taken from the
target (R17); a skipped rewrite not printed (R19); a second run not refused, the rollback line
missing or not runnable (R20).

## Files {#files}

26.5 merges in 0.94.0, before 29b opens 0.95.0 (L548, L549), so it edits the UNSPLIT `store.py`,
`daemon.py` and `verbs.py`. Symbols at master `54dc52da`. {#files-why}

| file | symbols | change |
|---|---|---|
| `src/refmatrix/memory_organise.py` | new | the engine half: plan, stage, backup and manifest, moves, record, marker, rollback, lock; no `cli` or `verbs` import |
| `src/refmatrix/memory_layout.py` | `memdir_of`, `MemdirRef` (new) | AC-7 |
| `src/refmatrix/verbs.py` (unsplit) | `rmx_memory_organise` (new); `save_state` (the `organise` summary); the two CLI-twin tables | the verb half: resolution, daemon calls, sequencing; AC-6 |
| `src/refmatrix/daemon.py` (unsplit) | `_run_ingest_gmd_body`'s `marker_roots`; one new write op in `OPS` (bg pool), clearing named rows' GMD hashes | AC-7; AC-4 step 7, AC-5 |
| `src/refmatrix/store.py` (unsplit) | `_clear_gmd_content_hashes` gains a named-rows form (`ids=`, memory rows only, the same `(cleared, skipped)` return) | AC-4 step 7 (Q315) |
| `src/refmatrix/discovery.py` | `discover_roots(include_caller=True)`, `root_from_projects_slug` | AC-1 |
| `src/refmatrix/handoff.py` | `finalize_save_state`; the bridge entry the verb calls | AC-1 (r2 m8, Q317) |
| `src/refmatrix/cli/__init__.py` | `_sync_memory_dir`, `_ingest_gmd_sync` | `root=`, `marker_roots` |
| `src/refmatrix/cli/memory_cmds.py` | `memory organise` (new) | the adapter |
| `src/refmatrix/cli/ingest_cmds.py` | `ingest_gmd` | the as-given form; AC-7 |
| `src/refmatrix/cli/state_cmds.py` | `save_state` | AC-6's line |
| `mod/src/generated/*`, `docs/ARCHITECTURE.md` | regenerated | `modgen --write`; `scripts/gen-cli-tree.py` (`tests/test_docs_generated.py` fails on drift) |
| `tests/test_memory_organise.py` (new), `test_save_state.py`, `test_savestate_mtype.py`, `test_global_memory.py` (`_STORELESS_EXEMPT`) | | R1-R20 |
| `workflow/review-output/26.5-bug202-existence.log` (new) | | AC-9's log |

{#files-table}

Not touched: `ingest.py`, `ingest_gmd.py`, `session_ingest.py` (no derive flip),
`memory_index.py` (AC-3 and AC-4 call `write` and `_atomic_write_text`), `mcp.py`, and
`templates/commands/save-state.md` (its route stays as spelled). {#files-untouched}

## Risks (self-audit) {#risks}

- **SA-1, ran it for real.** The fixture has refmatrix's shapes (marked-flat, a type folder in
  use, a `type:` outside `metadata`); before the release, ch-bsd runs the preview on a COPY of
  refmatrix's live dir, read-only, and compares its counts with [[#today-live]].
- **SA-3, callers.** `_sync_memory_dir` and `_ingest_gmd_sync` gain a keyword with a None
  default, so their callers are unchanged; `test_every_production_memory_bridge_call_names_its_marker_roots`
  covers the new call.
- **SA-4, the whole path is bounded:** [[#bounds]].
- **SA-5, busy is not absent.** The daemon check refuses only an absent daemon; a busy one defers
  the bridge, and R11 runs that on a real held job.
- **SA-6, each guard can fire,** on a real state: the lock (R20), the marker (R20), the daemon
  (R12), the verdict (R6), the archive (R14).
- **SA-7, failures are loud.** Every failure after the backup prints the rollback command;
  `normalise_errors`, `vanished`, `appeared`, `skipped`, `unplaceable` and `forced: not run` are
  counted and named. The bridge-`error` branch has no test of its own: it is the save-state
  bridge's existing error path, read through the result.
- **SA-8, nothing on paper.** bug-220's spec has no owner yet; 26.8's pre-L548 lines need its
  next pass ([[#needs-268]]).
- **SA-9, the number measures the claim.** `moved_legacy` and `refresh_pending` come from the
  bridge's own classifier on the staged plan, and R8 and R11 compare them with the bridge's
  counts.
- **A live writer during an apply** is unpinned: step 3 skips and lists, but no test races a
  writer, which needs a seam in `src`. ch-bsd probes it with a save-state loop against an apply
  on a large fixture.
- **The verb host.** Under the mod, apply runs in the session store's verb host and calls another
  store's daemon for the bridge, as `rmx_save_state` already does; it is a submit-then-poll job,
  so it holds no sync budget.
- **Cost on every save.** The save-state line runs the check without its verdict: a walk, a
  frontmatter parse per file and one snapshot read, inside 20 s.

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

## Ledger: the 2026-11-27 text, item by item {#ledger}

Everything below the archived text's header is carried unless this list drops or moves it, with
the reason. Older links into this id land on the line that names their anchor.

Carried, where it lives now: AC-1 (with s11, s21 and P3) → AC-1; AC-2 (S1, r2 s5, r5 s1) →
AC-2; AC-3 (M7, L301's "call, never copy") → AC-3, AC-8; AC-4 (S1, S2, r2 s2, r2 m5) → AC-4;
AC-5 (r3 m8, r4 s3) → AC-4 step 7; AC-6 → AC-4's recall paragraph; AC-7 (S3, S4, r2 s4, r3 m6,
r4 m1, r5 m5) → AC-5; AC-8 (plan Q2, r2 m4, L301) → AC-6; AC-9 → Interface; R-264a-d and AC-264
(a)-(e) → AC-2, AC-4, AC-7, R17-R19; R-220a → AC-7; the test strategy and mutation table → RED;
26.3 GREEN's rollback rule → AC-5; plan-29's 29.3 slice a (git calls) and slice h (the bridge's
root) → [[#fresh-plan29]]; plan-31's 31.1 (refused frontmatter) → AC-2; R-202a, R-202c and AC-202's log → AC-9
(L-265-1). {#ledger-carried}

Changed, with the reason:
- **The forced re-bridge** covered every save-state; it now covers the `mtype_repair` rows,
  through a hash clear instead of a new ingest input (Q315), because a moved save-state is
  re-ingested by 26.2's refresh and the clear edits no derive-pass module. {#ledger-force}
- **Rollback compares with the apply's record,** not the archive copy, because a save-state the
  apply re-typed would otherwise read as edited (AC-5). {#ledger-record}
- **A kept file in a flat-archive rollback** moves to its archive path (AC-5), which reconciles
  the old AC-7 with 26.3 GREEN; **a flat rollback forces its moved files,** a step the old text
  lacked, without which their rows keep dead paths. {#ledger-flat}
- **The marker:** "only `--apply` writes it" and "rollback moves it aside" became L373's bare
  marker plus Q316's merge (ADR-0005 `#amend-2026-12-07`). {#ledger-marker}
- **The save-state line** prints only in a marked dir (Q318), and its check skips the verdict.
- **`--store-from-memdir`** is a mode of the verb, named by its CLI flag; plan-29 and plan-31's
  base assumptions became today's tree ([[#fresh-plan29]]).
- **New, not in the old text:** the home memdir held (plan-27 Q4); the placement table's rows for
  duplicate ids and `type_mismatch` (both stay); the subdir refusal; the archive check (R14); the
  lock; the manifest and the record; the no-op apply; the `action` argument and exit-code table;
  the bounds; the store-less exemption; the risks.

Moved out or dropped, with the reason:
- **bug-208** (R-208a-d, AC-208, the precondition): fix-208, merged first (Q312). {#ledger-208}
- **Part 1 / part 2 and their rules** (Q113): superseded, since 26.5 is one build without the
  reroute (Q313).
- **The bug-220 reroute** (R-220b-f, `#r-220-every-dir`, AC-220 (a)-(u), the routes table):
  bug-220's own spec (Q313). {#bug220-route}
- The cross-store reroute (R-220c): bug-220's spec. {#r-220c}
- `rel:` edges across the twin purge (R-220f, P2): bug-220's spec; M2 answered its probe.
  {#fresh-rel}
- The derive flip (P1): none here (no derive-pass module edited); bug-220's lands in Q40's
  window. {#fresh-derive}
- 0.84.0's markdown routing: bug-220's spec. {#fresh-routing}
- The checked opener's refusal in the drain: bug-220's spec; this verb never opens a store
  in-process. {#fresh-refusal}
- One transport classifier (P5): bug-220's spec. {#fresh-classifier}
- A detached job with failed groups (P6): bug-220's spec. {#fresh-job-error}
- A non-GMD file on the sync route (P10): bug-220's spec. {#fresh-sync-plain}
- The wrap-only caller list: bug-220's spec, whose queue it served. {#fresh-callers}
- AC-220's bounds: bug-220's spec; the general test rules are in [[#red]]. {#fresh-bounds}
- bug-202's existence check (R-202a): **carried, not moved** (L-265-1, the lead): Q114 = a moved
  only the build of the force, and 27.5 AC-5 runs on this check's result. It is AC-9. The
  redo's first ledger sent it to 27.5; that was wrong. {#r-202a}
- bug-202's single-file force (R-202b) and its sandbox test: 27.5 builds and runs it if the rows
  belong in refmatrix's store (Q114 = a; the archive's `#bug202-amended`), so nothing is built
  here. {#r-202b}
- bug-202's premise of 2026-11-13 (no file found): false since 2026-11-27; AC-9 records the
  current facts. {#bug202-why}
- bug-202's amendment (Q114 = a): carried as AC-9's two branches. {#bug202-amended}
- The lead rulings of 2026-11-13: T2-O1 → bug-220's spec; T2-O2 → 27.5; T2-O3 → fix-208; T2-O4
  → AC-7 (`memdir_of` reads the marker through `is_organised`); T2-O5 → 26.8 AC-8.
- Q8 b: closed on 2026-11-13 (Q8 = a); nothing changes. P7 → 26.9; P8 → done (ADR-0005
  Accepted); P9 → Q313.
- Revision rounds 1-14, the approvals, the freshness note and the 2026-11-27 amendment:
  revision history, which a spec does not keep (L550); each rule they made is in the carried
  list. Round 2's rollback and verdict rules: AC-5 and AC-3. {#rev-round-2}
- Rounds 6 and 7 and their tables: history; their bug-220 rules go to bug-220's spec.
  {#rev-round-6}
- Round 7's bsd-spec-t2 answers: history. {#rev-round-7}
- The freshness revision of 2026-11-15: history; its proposals are decided (L138, L162).
  {#rev-note-fresh}
