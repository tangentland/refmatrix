---
gmd: "0.1"
id: task-26.5-memory-organise-verb-2026-11-27
title: "Task 26.5 as of 2026-11-27 (archived 2026-12-07, superseded by the one-page rewrite): rmx memory organise — memdir-resolved store, preview, backed-up apply (git mv where tracked), id-aware rollback, check"
tags: [task, plan-26, verb, migration, memory-dir, backup, rollback, git, archived]
metadata:
  node_type: task
  status: superseded
  plan: plan-26-memory-organisation
  updated: 2026-12-07
---

# Task 26.5 as of 2026-11-27 (archived) {#root}

**Archived 2026-12-07 (arch-265).** Superseded by [[task-26.5-memory-organise-verb]], the
one-page rewrite against `master` `3b3e4cca`, which says item by item what it carries, changes
or cuts from this text (its `#ledger`). This file is kept whole and unedited below this note:
it is the record the rewrite's ledger and older inbound links point at. Nothing in it is a
requirement any more. {#archived}

rel: related-to -> [[task-26.5-memory-organise-verb]]

> Plan: [[plan-26-memory-organisation]]
> Status: Pending
> Depends on: [[task-26.1-layout-module-and-index-walk]], [[task-26.2-bridge-move-safety]],
> [[task-26.3-savestate-subfolder]], [[task-26.4-savestate-mtype-normalisation]]. Rebase on task
> 3.7's verb changes ([[plan-26-memory-organisation#overlap-37]]). Since rev 6 (2026-11-13):
> [[task-bug216-rule-docs-in-graph]] merged (bug-220's reroute sits on its walker,
> [[#bug220-route]]); bug-208 is fixed inside this task before the marker writer
> ([[#pre-bug208]]).
> Freshness, 2026-11-15 ([[#rev-note-fresh]]): task 3.7 is merged (`91ddbe0`, 0.81.0) and bug-216
> is merged and deployed (`7aed8df`, 0.83.0), so neither is a rebase any more. 0.84.0 moved the
> markdown routing that the reroute sits on ([[#fresh-routing]]). This task is built after plan-29
> ([[plan-of-plans#freeze]]); what that changes is in [[#fresh-plan29]].
> Amended 2026-11-27 ([[#amended-2026-11-27]]): built in two parts, [[#parts]] (Q113 = a).

rel: part-of -> [[plan-26-memory-organisation]]
rel: reinforces -> [[feedback_dry_run_match_real_cost]]
rel: reinforces -> [[feedback_verify_memory_by_recall_not_get]]
rel: reinforces -> [[feedback_store_calls_via_daemon]]
rel: depends-on -> [[task-26.2-bridge-move-safety]]
rel: depends-on -> [[task-bug216-rule-docs-in-graph]]
rel: derives-from -> [[plan-review-2026-11-13#lead]]

**Amended 2026-11-27 (spec alignment).** align-r11-13 read this spec against `master` `34607998`:
master's text plus the held freshness revision `3a4d4309`, which merged first (L138, L301). The lead
ruled in L301 and the user answered Q113 and Q114. What changed, each at its own site:
- the task is built in two parts, the verb with bug-208 and bug-213 first and the bug-220 reroute
  second (Q113 = a; it amends L37): [[#parts]];
- the freshness proposals are decided, so every "proposed" below reads as a rule: P2 to P6 and
  P10 by L138, P1 by Q40 = a (L162), P9 by Q113: [[#fresh-folds]], [[#fresh-derive]];
- the save-state check line is never printed on `--precompact`, goes to stderr elsewhere, and is
  absent under `--no-sync` (L301; L195, L200): AC-8;
- AC-208 gains a PreCompact leg; its part-way write is a registered OS-call fault and its unlink
  leg runs on a real read-only directory (L301): [[#ac-208]];
- bug-202's premise is false today (both files exist); R-202a still runs, and nothing is built
  here for the two rows (Q114 = a): [[#bug202-amended]];
- R-220d's failures on the hook-driven routes go through `Daemon.record_sync_error`, and the
  PostToolUse enqueue mask becomes `_counted` (L301; Q56 = a): [[#r-220d]];
- AC-220 (e) gains a `supersedes` edge bound to a twin (bug-325's reader): [[#ac-220]];
- AC-220 (k) runs against a real held daemon, and the cross-store budget is a knob
  (`#test-discipline` rules 4 and 6): [[#ac-220]];
- AC-3 calls `memory_index`'s refusal checks and never copies them (ADR 0007 `#memory-index`);
- the verify set runs on the lane slots, group B (rule 9, L275, L285, L286): [[#fresh-plan29]];
- the fixture memdir is not flat: [[#test-strategy]];
- cites are read by symbol, and the slug comes from `cctree.slug_for` (bug-342): [[#files]].

The lines in rounds 6 and 14 that say the lead sets `approved` "after a clean ch-bsd round" are
history: no ch-bsd round runs on a spec (L165, L231 (2)). The revision rounds below are not
edited. Still open for the entry rewrite: P7 (26.9's ledger fold) is ruled at this task's entry
(L301). {#amended-2026-11-27}

rel: derives-from -> [[spec-alignment-2026-11-26#rows-11-13]]

## Two parts (amended 2026-11-27; Q113 = a) {#parts}

This task is built and released as two parts of the one spec (the user, 2026-11-27; plan-26 P9).
It amends L37, which folded the reroute into 26.5 as one build. Each part is a large change of
its own: RED and GREEN in separate hands, `src/` mutations, one ch-bsd pass. Nothing here is a
new requirement. The table divides the R and AC lists that the sections below already hold.
{#parts-why}

| | part 1: the verb, bug-208, bug-213 | part 2: the bug-220 reroute |
|---|---|---|
| requirements | AC-1 to AC-9 (the verb), with [[#fresh-deferred]], [[#fresh-project]] and [[#fresh-candidates]]; R-208a to R-208d; R-264a to R-264d; R-220a (`memdir_of`, the resolver R-264a uses); R-202a (the read-only check, logged) | R-220b to R-220e, R-220f ([[#fresh-rel]]), [[#r-220-every-dir]]; the rules in [[#fresh-routing]], [[#fresh-refusal]], [[#fresh-classifier]], [[#fresh-job-error]] and [[#fresh-sync-plain]] |
| acceptance | AC-1 tests (a) to (g); AC-2 to AC-9; AC-208 (a) to (e); AC-264 (a) to (e); AC-202 as amended | AC-220, every case, under [[#fresh-bounds]]; the wrap-only edits of [[#files]] and [[#fresh-callers]] |
| files | `memory_organise.py`, `verbs.py`, the `memory organise` command, `handoff.py`, `memory_layout.py`, `tests/test_memory_organise.py`, `tests/test_savestate_subfolder.py` | `memory_reroute.py`, `ingest_gmd.py`, `ingest.py`, `sync.py`, `daemon.py`, `watch.py`, the CLI drain, `tests/test_ingest_gmd_memdir_route.py` |
| waits on | row 8 (plan-29 released) | part 1 merged; M2's probe ([[#fresh-rel]]); 31.2's twin rule ([[#fresh-plan31]]) |
| release | changes no store. 26.7, the 26.6 R3 residual and 26.8's `--apply` need only this part | lands before 26.8's forced reingest (Q40 = a, L162), the run that purges the twins and re-processes their citers |

{#parts-table}

Rules for the split: {#parts-rules}
- **Inside part 1,** AC-208 is RED and GREEN before AC-4's marker write ([[#pre-bug208-why]]).
- **R-220a sits in part 1** because R-264a and the reroute share the one memdir resolver. Part 2
  adds no second one.
- **The two parts do not overlap on a walk.** Part 1 changes only explicit `--as-memory` targets
  (R-264a). A walk without `--as-memory` behaves as at HEAD until part 2.
- **Derive-pass edits.** Part 2 holds every reroute edit to `ingest.py` and `ingest_gmd.py`.
  Part 1 may still edit `ingest_gmd.py` where R-264a's target resolution lives (P9's open
  check). That opens no second window: 31.1, 31.6 and bug-185 (Q117 = a) have by then left
  every store `behind_code` for `gmd` and `sessions`, and Q40's one reingest per store brings
  them current after both parts. No store is re-derived between the parts.
- **The wrap-only test edits ride part 2,** since `memory_reroute.invocation()` does not exist
  before it. AC-220 is not owed by part 1.
- **26.8** runs its forced-reingest criterion only after part 2 is released
  ([[task-26.8-refmatrix-live-rollout#ac-5b]]).

## Requirements {#requirements}

There is one migration mechanism, and it is a verb: `rmx_memory_organise` in `verbs.py`. The CLI
command `rmx memory organise [MEMDIR]` and the MCP tool are thin adapters over it, and the
verb-parity test covers both. No file is ever moved by hand, here or in plan-27.

1. **AC-1: the target store comes from the memdir, never from the cwd (B2; r2 m2, m3, m8).**
   - **Memdir to store.** A non-absolute memdir argument is REJECTED first, before any
     normalisation, with exit 2 (r3 m10). `.absolute()` of a relative `memory`, run from the slug
     dir, would land under `projects/` and slip through. The accepted absolute path is passed
     unchanged to `cli.py::_root_from_projects_slug` (`:161` at `b2f74b0`; 29.5 moves it to a
     library module, [[#fresh-plan29]]). It is never `.resolve()`d, because
     resolving a symlinked memdir leaves `projects/` and the lookup returns `None`. The partition
     comes from the resolved root's own default.
   - **Bad input is a hard error.** A memdir path that does not lie under
     `~/.claude/projects/<slug>/` exits 2 and names the fix: "pass the `~/.claude/projects/<slug>/memory` path,
     not its symlink target or a relative path". This covers resolved symlink targets and relative
     paths. It never silently becomes `no store` (r2 m2).
   - **One default (r2 m3).** `--store-from-memdir` is THE default for every caller: CLI, MCP,
     plan-27 and 26.8. The resolved root is used, and the cwd is ignored.
     `--require-cwd-match` is the opt-in strict mode. In that mode the verb exits non-zero, naming
     both roots, when the cwd's store (`_root()`) differs.
   - **No store.** `no store` (file-only, bridge not run, said in the output) happens ONLY when a
     well-formed projects slug matches no root.
   - **Which roots can match (freshness 2026-11-15, [[#fresh-candidates]]).** The slug is matched
     against `discovery.discover_roots()`: the supervised roots, the registry, the global store
     and the caller's own root. So "never from the cwd" means that the cwd never overrides a slug
     match. A store that is neither supervised nor registered still resolves only from inside it.
   - **One bridge parameter.** Every store write goes through `_sync_memory_dir(memdir, root=)`,
     a new parameter that is passed to that root's daemon. The MCP save-state bridge gets the same
     fix: `verbs.save_state(root=…)` → `finalize_save_state` passes its `root` to
     `_sync_memory_dir` (`handoff.py::finalize_save_state`, the call at `:670` at `b2f74b0`)
     instead of resolving through `_root()` (r2 m8). After 29.3 slice h the root travels in the
     write context ([[#fresh-plan29]]).
   - **Tests.** Each starts RED at HEAD:
     - (a) default mode, run from root A on root B's memdir: the rows land in B and none in A;
     - (b) `--require-cwd-match` in the same setup: refused, and no rows anywhere;
     - (c) a resolved symlink target outside `projects/`: exit 2 with the fix named;
     - (d) a relative path: exit 2;
     - (e) MCP `rmx_save_state` with `root=B`, called from a process whose cwd store is A: the
       bridge writes B.
     - (f) MCP `rmx_memory_organise` with an explicit `project` (or `root`) that names A, on B's
       memdir: `VerbArgsError` naming both roots, and nothing changes ([[#fresh-project]]).
   - **Mutations.** "Resolve before lookup" turns (c) into a silent `no store` and goes RED.
     "`_root()` in the bridge" turns (a) and (e) RED.
2. **AC-2: preview by default.** With no flag, the verb moves nothing. It returns and prints a
   plan containing:
   - every move `(from, to)`, using `folder_for_type(metadata.type)` with a filename-prefix
     fallback;
   - `unplaceable` files: no type, an unknown type, or non-GMD, each named;
   - `type_mismatch` files;
   - the save-state type rewrites (26.4 AC-3);
   - `duplicate_ids`;
   - `refresh_pending` (26.2 AC-3);
   - `moved_legacy` projected over THIS plan's moves (r5 s1): the rows, other than a file's id
     row, whose resolved `source_path` equals a planned move's from-path (26.2 AC-1b). Read via
     the resolved store's daemon; `no store` reports `n/a`;
   - the resolved store and partition, or `no store`;
   - whether the memdir is a symlink, and its resolved target;
   - `git_tracked: <toplevel>` with a count of tracked files, or `untracked` (S1);
   - `prose_lines` and `prose_chars` carried from `MEMORY.md` (26.1 AC-5);
   - **`index: ok | refuse(<reason>)` (r2 s5).** The preview renders the would-be `MEMORY.md` in
     full, as it would look after the moves and with the marker set, so it uses the new renderer.
     It runs every 26.1 refusal check against that render: the prose budget share and the
     content-shrink guard. The rendered text is written to the backups dir as
     `preview-<slug>-<ts>.md` for review. It is never written into the memdir.

   `--only <folder>` restricts the plan to one folder (plan Q1).
3. **AC-3: the index check, then the backup, then anything else (r2 s5).**
   - **`--apply` refuses BEFORE the backup and before the first move** when the AC-2 render
     would refuse. It exits 4, names the reason (for example `prose 94% of budget`), and changes
     nothing. Fixing the cause (27.2a for viascope) comes first.
   - **The checks are `memory_index`'s own (amended 2026-11-27, L301).** AC-2's render and this
     refusal call the renderer's refusal checks in `memory_index` (the prose budget share and
     the content-shrink guard in `render`). They never copy them. 26.7's amended rule and the
     cap that I1.h lowers (ADR 0007 `#memory-index`, Q112 = a) then reach this verb with no edit
     here.
   - Test: a fixture whose prose is 94% of the budget. `--apply` exits 4 and the dir is
     byte-identical. Mutation: apply-then-render leaves an index of dead links, and the test goes
     RED.
   - **Then the backup:**
   - `--apply` writes `~/.refmatrix/backups/memory-organise/<slug>-<UTC ts>.tar.gz`.
   - The archive holds every file under the RESOLVED memdir: `MEMORY.md`, `.memory_hooks.json`,
     dotfiles and dot-dirs included.
   - The archive's member count is checked against a FULL `os.walk` of the dir that includes
     dotfiles. It is not checked against `iter_memory_files` (ch-bsd r1 #m7).
   - Only after that check passes does anything move. A failed backup moves nothing and exits
     non-zero.
4. **AC-4: moves are atomic, identity-safe, keep mtimes, and respect git (S1).**
   - **Untracked dir.** Each move is an `os.replace` inside the resolved memdir. The mtime is
     preserved (`os.utime` to the prior value).
   - **Tracked dir** (`git -C <memdir> ls-files` lists the file). Each move is a `git mv` in the
     owning repo. A tracked dir runs this sequence (r2 m5):
     1. the moves are staged;
     2. the index is written and staged;
     3. the marker is written and staged;
     4. the bridge runs, and its report is printed;
     5. the verb prints the staged summary and the exact commit command
        (`git -C <toplevel> commit -m '<message>' -- <paths>`). It never suggests `commit -a`.
        Any pre-existing dirt in that repo is named; `~/.claude` has 93 unstaged deletions under
        the gone `-enduris-cliquedb` dir;
     6. the verb exits 3 ("staged; awaiting your commit").

     The user commits. `--apply` in a tracked dir never leaves a delete-plus-untracked pair.
   - **Conflicts.** If the target exists with DIFFERENT bytes, the verb does not overwrite it. It
     lists the pair as a `conflict` and both files stay.
   - **Hooks.** No sidecar key rewrite is needed, because 26.1 keys hooks by id.
   - **Marker.** After the moves, `<memdir>/.memory-layout` is written (r2 s2). It records the
     ADR-0005 version, the date and the backup path. From then on, the new on-disk behaviours
     apply to this dir ([[task-26.1-layout-module-and-index-walk#marker-gate]]).
   - **Index.** `MEMORY.md` is regenerated through `memory_index.write` (now marker-on), which
     carries prose (26.1 AC-5). It cannot refuse at this point, because AC-3 already ran the same
     checks on the same render. A refusal here is a bug: the verb reports it loudly and the
     rollback path applies.
5. **AC-5: the bridge runs through the resolved store's daemon.** The result includes the 26.2
   refresh counts, `duplicate_ids`, `mtype_normalised`, and the embed counts.
   - **One-time forced re-bridge of save-states (r3 m8).** `--apply` re-ingests EVERY save-state
     file in the dir, bypassing the hash gate for those paths only. 26.4's mtype rule therefore
     reaches unchanged mis-typed save-states too. `mtype_normalised` must list them. The result
     reports re-ingested rows split into `moved` / `stale_before` / `forced` (26.2 AC-3; r4 s3),
     plus `moved_legacy` (26.2 AC-1b; r5 s1), which must equal the preview's projected count.
   - **A deferred bridge is not a bridge (freshness 2026-11-15, [[#fresh-deferred]]).** When
     `_sync_memory_dir` returns `deferred` (bug-212 r6), the result says so and carries no
     refresh counts, and `--check` stays non-zero until a bridge has run.
6. **AC-6: recall proves it.** In the throwaway end-to-end test, after `--apply`:
   - `rmx memory recall "<phrase unique to a moved save-state>"`, run in the resolved root,
     returns it;
   - `rmx recall-state` shows the newest save-state by 26.1's ordering;
   - the mtimes of the moved files equal their pre-move values.

   `memory get` alone is not proof.
7. **AC-7: rollback is ONE per-id rule (S4; r2 s4).** `--rollback <tarball>` compares, per
   memory id, the current file (wherever it now lives) with the archive's copy:

   | current vs archive (same id) | action |
   |---|---|
   | same bytes | move it back to its archive path, keeping mtime (`os.replace`, or `git mv` in a tracked dir) |
   | different bytes (edited or re-saved after the backup) | KEEP the current file at its current path. Write the archive copy to `~/.refmatrix/backups/memory-organise/aside-<slug>-<ts>/<archive path>` (never inside the memdir, S3). Print one report line `kept current <path>; archive copy set aside at <aside path>`. `--prefer-archive <id>` swaps the two for that id. |
   | present only in the archive | restore it to its archive path |
   | present only now (new after the backup) | keep it, and list it |
   | same id at two paths now (a duplicate) | list it as a conflict; touch neither |

   - Non-memory files from the archive (`MEMORY.md`, the sidecar) are restored only when they are
     unchanged since apply. Otherwise they go to the aside dir, with a report line.
   - **The marker (r3 m6).** The archive predates the marker, so `.memory-layout` is "present
     only now". When the rollback restores the pre-organise state, the marker is MOVED to the
     aside dir. It is never kept in place, so the dir really returns to HEAD behaviour: no
     `savestates/` writes, HEAD's render and sidecar. The rollback test asserts
     `memory_layout.is_organised(memdir)` is False afterwards. Mutation: keep the marker, and the
     next save-state writes into `savestates/` of a flat dir (RED).
   - **Index after rollback (r4 m1).**
     - If the archive's `MEMORY.md` was restored (unchanged since apply), the index is NOT
       regenerated; the restored file is final.
     - Otherwise the index is regenerated BEFORE the marker is moved aside, still with the
       marker-on renderer. Carried prose therefore survives. A marker-off regeneration would be
       HEAD's prose-dropping render.
     - Then the marker is moved aside, and the bridge is re-run.
   - The fixture includes one hand-written prose line in `MEMORY.md`. The test asserts that the
     prose line is in the live `MEMORY.md` after the rollback.
   - Test: after `--apply`, re-save a save-state, which writes `savestates/<id>.md`, and edit one
     feedback memory. Then roll back. Assert:
     - both edited files are still at their current paths with their new bytes;
     - their archive copies are in the aside dir;
     - every untouched file is back at its archive path;
     - `rmx recall-state` resumes from the RE-SAVED handoff.
   - Mutation: a path-keyed rollback restores the old top-level copy, recall-state resumes the
     old handoff, and the test goes RED.
8. **AC-8: check mode, report-only.**
   - `--check` exits non-zero when any file is out of place, a save-state is mis-typed, a
     duplicate id exists, `refresh_pending > 0`, or `index: refuse`. It changes nothing.
     `refresh_pending` is 26.2's bridge `--dry-run` stat, re-exported here (r2 m4). It
     includes the `moved_legacy` term (26.2 AC-1b; r5 s1), and `--check` prints it on its own
     line, so a legacy row left on a dead path keeps `--check` non-zero.
   - Test (r5 s1): a marker-on fixture with a legacy row on `a/x.md` (26.2's AC-1b fixture), the
     file moved by hand to `b/x.md` with no bridge. `--check` exits non-zero and reports
     `moved_legacy: 1`. After one bridge it exits 0. At HEAD there is no such term and the
     legacy row is invisible (RED).
   - `rmx save-state` prints a one-line `organise --check` summary but never moves a file (plan
     Q2, ch-bsd r1 verdict: report-only). The line also prints when save-state ends in
     `SaveStateIncompleteError` (bug-212 r5; [[#fresh-project]]).
   - **Amended 2026-11-27 (L301; C1's rulings L195 and L200).** The line is never printed on
     `rmx save-state --precompact`: the generated PreCompact entry runs
     `rmx save-state --precompact --no-sync`, and every PreCompact stdout byte becomes summary
     text. On every other save-state it goes to stderr, never stdout. Under `--no-sync` it is
     absent, because no bridge ran. Test: a `--precompact` save prints no check line on either
     stream, and a plain save prints it on stderr. Mutation: printing it on `--precompact`.
9. **AC-9: fail closed on a live store.** The verb never opens `Store()` itself.

## Files to Create / Modify {#files}

- Create `src/refmatrix/memory_organise.py`: plan, apply, rollback, check, store resolution.
- Modify `src/refmatrix/verbs.py`: the verb and its parity-map entry.
- Modify `src/refmatrix/cli.py`: the `memory organise` command; a `_sync_memory_dir(memdir,
  root=)` parameter.
- **Amended 2026-11-27 (L301; bug-342).** A projects slug is derived only through
  `cctree.slug_for`; this task adds no further copy of the slug rule. The line cites in this
  spec are read by symbol: `cli.py`, `handoff.py`, `daemon.py`, `verbs.py` and `store.py` moved
  after `b2f74b0`, while `ingest.py`, `ingest_gmd.py`, `sync.py`, `watch.py`, `memory_layout.py`
  and `discovery.py` are unchanged since. Which part edits which file is in [[#parts-table]].
- Modify `src/refmatrix/handoff.py` (`finalize_save_state`, `:636`; the bridge call at `:670`)
  and `verbs.save_state`: pass
  `root` through to the bridge (r2 m8).
- `src/refmatrix/mcp.py` needs no edit: its tool table is generated from `verbs.VERBS`
  (`mcp.py::_verb_tool`). The command's twin joins the two CLI-twin tables in `verbs.py`
  (`:3395`, `:3440` at `b2f74b0`).
- Regenerate the CLI tree in `docs/ARCHITECTURE.md` with `scripts/gen-cli-tree.py`;
  `tests/test_docs_generated.py` fails on drift
  ([[feedback_family_list_misses_generated_checks]]).
- Create `tests/test_memory_organise.py`.
- Rev 6 (2026-11-13):
  - Modify `src/refmatrix/handoff.py` (`compose_save_state`, `:539-633` at `b2f74b0`): bug-208's
    atomic write,
    its error text and the `created:` source ([[#pre-bug208]]). Extend
    `tests/test_savestate_subfolder.py`; register the part-way-failure monkeypatch in
    [[test_mock_registry]].
  - Modify `src/refmatrix/memory_layout.py`: `memdir_of(path)`, the one memdir resolver shared by
    R-264a and bug-220 ([[#bug220-route]]).
  - Modify `src/refmatrix/ingest_gmd.py` (`collect_gmd_files`, `ingest_gmd_paths`: collect the
    `rerouted` groups) and `cli.py`:
    - `ingest-gmd` keeps each target's as-given form;
    - the root group `main` opens the invocation and registers the drain with
      `ctx.call_on_close`. The drain prints the five R-220d counts and sets the exit code.
      `_store()` / `_store_rw()` register their Store on the context object, and the drain's
      same-store leg reuses it (rev 11, x2, x4);
    - a daemon route prints the counts and `job_id`s from the op result;
    - prestage gets its `rerouted` line.

    Create `src/refmatrix/memory_reroute.py` (queue and drain, R-220c) and
    `tests/test_ingest_gmd_memdir_route.py` (rev 10).
  - Modify `src/refmatrix/daemon.py`:
    - the op/job boundaries open `memory_reroute.invocation()` and drain it in `try/finally`,
      each in its worker thread:
      - the `run` callable that `Daemon._handle` submits to the pool (`daemon.py:3376`);
        `_handle` itself opens none;
      - ONE wrap in `_run_detached_job`, which `ingest_path_start` reaches, and which the
        `ingest_gmd_start` runner reuses;
      - the `flush_queue_async` runner thread;
      - the watcher flush iteration.

      Job runners flip to `done` after their drain. No drain at a lock yield or release (rev 11
      x1; rev 12 y1, y5);
    - the internal same-store memory-job start that takes the parent job object, with its
      single-use guard exemption;
    - `_op_ingest_gmd_start` ignores parent/exempt keys;
    - `call` raises `ReplyTimeout` after the send (rev 10, w1, w2, w4).
  - Modify `src/refmatrix/watch.py` (rev 14, M1, L66): `run_watcher`'s flush opens and drains
    its own invocation on every flush. `Debouncer._safe_fire` re-raises `NoInvocationError`.
  - Modify `src/refmatrix/ingest.py`: `_ingest_path_inner` needs no dispatch code, because
    `ingest_gmd_paths` queues (rev 10). The `ingest_gmd_paths` fallback was `ingest.py:1356-1368`
    at `4b4b96e`. At `b2f74b0` it is `_ingest_markdown_gmd`'s handler (`ingest.py:1518-1540`),
    which already prints and counts its failures (L112, 0.84.0). This task makes it skip memdir
    files through `memdir_of` and re-raise `NoInvocationError` ([[#fresh-routing]]; rev 9, u2). Modify `src/refmatrix/sync.py` only to pass
    the `rerouted` result up.
  - Only if R-202a finds bug-202's files: `ingest-gmd --as-memory --force-rebridge <file>` on the
    single-file bridge ([[#r-202b]]); the live restore is 27.5's. Amended 2026-11-27 (Q114 = a):
    not built in this task ([[#bug202-amended]]).
  - Create `workflow/review-output/26.5-bug202-existence.log` ([[#bug202-restore]]).
  - **Wrap only, no assertion change (rev 13, z1, L64).** Each direct call site below gains one
    `with memory_reroute.invocation():` and nothing else. The list was enumerated with `git grep`
    at the bug-216 head `b556bf3` (`task-bug216-rule-docs-in-graph`). Re-run the grep at 26.5's
    RED; any new direct caller joins the list. Re-run on 2026-11-15 at `b2f74b0`, after bug-216
    and bug-241 merged: five more files ([[#fresh-callers]]).
    - Flagless `ingest_gmd_paths(` calls:
      - `tests/test_bug216_binding.py`, `test_bug216_rel_landing.py`,
        `test_bug216_replay_fidelity.py`, `test_bug216_rev4.py`, `test_bug216_surfaces.py`;
      - `tests/test_derive_history.py`, `test_derive_stamp.py`, `test_derive_surface.py`;
      - `tests/test_memory_bridge.py`, `test_rank_modifiers.py`,
        `test_bug111_repair_dead_concept_links.py` (its flagless calls only),
        `test_ingest_gmd_root_rel_mirror.py`.

      Calls whose `as_memory=True` sits on a continuation line are checked by hand and excluded.
    - Direct `_op_ingest_gmd` / `_op_ingest_path` / `_op_sync_*` calls from the test thread:
      - `tests/test_bug216_hidden_no_pollution.py` (the X1 pins), `test_bug216_rev4.py`,
        `test_bug216_rule_docs_e2e.py`;
      - `tests/test_ingest_partition_yield_race.py`, `test_memory_only_guard.py`.
    - Direct `ingest_path(` callers:
      - `tests/test_bug216_rule_docs_e2e.py`, `test_context_rerank_off_the_writer_lock.py`,
        `test_derive_stamp.py`, `test_ingest_adr.py`, `test_ingest_graphify.py`,
        `test_ingest_markdown.py`, `test_ingest_progress.py`, `test_memory_only_guard.py`;
      - `tests/test_read_path_partition_and_budget.py`,
        `test_rerank_degrades_are_surfaced.py`, `test_rerank_warning_routes.py`,
        `test_sync_and_extras.py`, `test_verb_parity.py`.
    - Direct `_sync_paths` / `sync_files` / `sync_since` / `flush_queue` callers:
      - `tests/test_bug216_binding.py`, `test_bug216_rev4.py`, `test_bug216_rule_docs_e2e.py`,
        `test_lance_drop_failures_loud.py`, `test_memory_only_guard.py`;
      - `tests/test_sync_and_extras.py`, `test_sync_semantic_bulk.py`, `test_v2_features.py`.
    - Eval harnesses, wrapped at their entry point:
      - `eval/production/csn_code.py` (the production benchmark path; its corpus is code-only,
        but it is wrapped so the boundary matches production);
      - `eval/run_graphify_eval.py`;
      - `eval/spike_hypertree/m6_placement_write.py`.
    - `scripts/`: no direct caller at `b556bf3`.
    - Editing bug-216's merged pin tests is named here as this task's change, and it is wrap only
      (AC-220 (f)). It is not a change to bug-216's assertions.

## Test Strategy {#test-strategy}

The end-to-end harness runs in task 23.0's sandbox. A short `mkdtemp()` root holds:
- `HOME/.claude/projects/<slug-A>/memory` and `<slug-B>/memory`, each a refmatrix-shaped flat dir
  with 2 feedback, 2 project and 3 savestate memories, plus 1 non-GMD file. Amended 2026-11-27
  (L301): the live dir is no longer flat, so each fixture also holds one file already in
  `reference/` (the class map's shape, `reference/reference_impression_classes.md`) and one in
  `impressions/`. The plan counts both as in place;
- two throwaway projects, each with its own daemon;
- the real CLI and the MCP verb.

Cases:
- the wrong-cwd case (AC-1);
- a symlinked memdir;
- a git-tracked memdir (a `git init` in the sandbox), where the verb stops before the commit;
- a conflict;
- a failed backup (backup dir made read-only);
- the rollback with post-backup edits.

Mutation checks:

| mutation | test that goes RED |
|---|---|
| resolve the store with `_root()` | AC-1 |
| overwrite on conflict | the conflict case |
| restore without the aside step | AC-7 |
| `shutil.move` without `utime` | the AC-6 mtime assertion |

## Revision round 1 (2026-11-09) {#rev-round-1}

| finding | change | anchor |
|---|---|---|
| B2 (bridges into the cwd's store) | Store resolved from the memdir slug; mismatch refused; RED from root A on B's memdir | AC-1 |
| B4 (regeneration drops prose and hooks) | Relies on 26.1's id-keyed hooks, carried prose and content guard | AC-4 |
| S1 (git-tracked memdirs) | Preview reports `git_tracked`; `git mv`; stop for the user's commit | AC-2, AC-4, AC-7 |
| S2 (mtime) | Moves and rewrites preserve mtime; asserted | AC-4, AC-6 |
| S3 (aside inside the memdir) | Asides under `~/.refmatrix/backups/` | AC-7 |
| S4 (rollback overwrites edits) | Id-aware rollback | AC-7 |
| M7 (member count) | Counted against a full walk including dotfiles | AC-3 |
| Q2 verdict (report-only) | save-state prints the check and never moves | AC-8 |
| M9 (rebase on 3.7) | Header dependency | header |

## Revision round 2 (2026-11-09) {#rev-round-2}

Answers [[bsd-plan26-27-spec-review-r2-8af766a]].

| finding | change | anchor |
|---|---|---|
| s4 (rollback steps contradict; the test fails either way) | One per-id table: unchanged → restored; changed after backup → kept in place, archive copy set aside with a report line; same-id pairs listed; the test asserts the re-saved handoff wins | AC-7 |
| s5 (apply moves, then the index refuses) | The preview renders the index and runs every refusal check; `--apply` exits 4 before the backup and the first move; mutation | AC-2, AC-3, AC-4 |
| s2 (marker) | `--apply` writes `.memory-layout` | AC-4 |
| m2 (resolved or relative memdir means silent `no store`) | Hard error (exit 2) naming the fix; `.absolute()`, never `.resolve()`; mutation | AC-1 |
| m3 (one flag, two meanings) | `--store-from-memdir` is THE default everywhere; `--require-cwd-match` opt-in; both tested | AC-1 |
| m5 ("stops" undefined; `~/.claude` dirty) | Defined sequence ending in exit 3; exact commit command; never `commit -a`; pre-existing dirt named | AC-4 |
| m8 (MCP save-state bridge resolves through `_root()`) | `_sync_memory_dir(memdir, root=)` passed from `verbs.save_state` via `handoff.py:435`; test (e) | AC-1 |
| m4 (field of a later command) | `refresh_pending` comes from 26.2's bridge dry-run; re-exported | AC-8 |

## Revision round 3 (2026-11-09) {#rev-round-3}

Answers [[bsd-plan26-27-spec-review-r3-696c3cb]].

| finding | change | anchor |
|---|---|---|
| m10 (`.absolute()` is a no-op on accepted input; relative input slips through) | Reject non-absolute first; pass unchanged; never `.resolve()` | AC-1 |
| m6 (rollback leaves `.memory-layout` behind) | Marker moved aside on rollback; `is_organised` False asserted; mutation | AC-7 |
| m8 (mtype rule reaches only re-ingested files) | `--apply` forces a one-time re-bridge of all save-states | AC-5 |

## Revision round 4 (2026-11-09) {#rev-round-4}

Answers [[bsd-plan26-27-spec-review-r4-f89e640]].

| finding | change | anchor |
|---|---|---|
| m1 (rollback regenerated the index marker-off and dropped prose) | Skip the rebuild when the archive's `MEMORY.md` is restored; otherwise rebuild before the marker is moved aside; prose line asserted | AC-7 |
| s3 (stats split) | `moved` / `stale_before` / `forced` reported | AC-5 |

## Implementation notes (r5) {#impl-notes-r5}

- **m5, the rollback restore branch.** AC-7 restores the archive's `MEMORY.md` only when it is
  unchanged since apply AND no file was kept at a moved path (no "different bytes → KEEP" row
  fired for a file whose current path differs from its archive path). Otherwise the restored
  index would link the archive path of a file that still lives at `feedback/x.md`, so the index
  is regenerated (marker-on, before the marker goes aside), as in AC-7's second branch. The
  AC-7 test already edits a feedback memory, so it takes the regenerate branch; it also asserts
  every link in the post-rollback `MEMORY.md` resolves to a file. Raised by
  [[bsd-plan26-27-spec-review-r5-3ded49e]].

## Revision round 5 (2026-11-09) {#rev-round-5}

Answers [[bsd-plan26-27-spec-review-r5-3ded49e]].

rel: derives-from -> [[bsd-plan26-27-spec-review-r5-3ded49e]]

| finding | change | anchor |
|---|---|---|
| s1 (legacy rows on the old path uncounted; `--check` clean over them) | Preview projects `moved_legacy`; apply reports it and must match; `--check` includes it, with a RED case | AC-2, AC-5, AC-8 |
| m5 (restore branch can restore a dead link) | Restore only when no file was kept at a moved path; else regenerate | [[#impl-notes-r5]] |

## Inherited from ch-bsd 26.1 r4 (2026-11-10) {#inherit-261-r4}

rel: depends-on -> [[task-26.3-savestate-subfolder#inherit-moved-derived]]

The organiser's moves rely on 26.3's id fallback for derived hooks of moved files; 26.5's move
tests include a no-sidecar dir with a cut index hook and assert no `…`-ended sidecar value.
{#inherit-moved-derived-265}

## Inherited from 26.3 GREEN (2026-11-10) {#inherit-263-green}

rel: derives-from -> [[impl-task-26.3-savestate-subfolder]]

**Rollback moves `savestates/` back.** A dir whose marker is moved aside but which still holds
`savestates/<id>.md` would make a fresh top-level save look "shadowed" by the stale subfolder
copy (26.3's walk rule), so `recall-state` would resume from the older copy. **AC:** after
`memory organise --rollback`, no `savestates/` folder remains (its files are back at the top
level, byte-identical), and a following save + `recall-state` reads the new save. Mutation:
rollback leaves `savestates/` in place — killed. {#inherit-rollback-savestates}

## Inherited from ch-bsd 26.4 r1 (2026-11-13) {#inherit-264-r1}

[[bsd-task-26.4-r1-savestate-mtype-1caf3df#b-1]] found two 26.4 hand-offs to this task with no
acceptance criterion here; they are anchored now (lead decision, as the user would: anchor the
deferral rather than widen 26.4).

rel: derives-from -> [[bsd-task-26.4-r1-savestate-mtype-1caf3df]]

- **R-264a (bug-213, file/subdir targets).** `rmx ingest-gmd --as-memory <target>` where the target is
  a FILE or a SUBDIR inside a memory dir resolves the memory dir first — the nearest ancestor with a
  `.memory-layout` marker, else the `~/.claude/projects/<slug>/memory` shape, else ONE loud refusal
  naming the target — and applies the save-state predicate relative to that memory dir, exactly as a
  memdir bridge would. {#r-264a}
- **R-264b (sticky rows).** Rows already mis-typed by a pre-fix file/subdir ingest are repaired:
  `organise --apply` (and the forced re-bridge) re-evaluate the stored mtype of every memory row
  whose file is a `savestate_*` stem OUTSIDE the top level and `savestates/`, bypassing the
  content-hash gate for those rows only; repairs are counted and printed. {#r-264b}
- **R-264c (misfiled stems).** `organise --check` names every `savestate_*` stem outside the top level
  and `savestates/` as misfiled, whatever its type (`project/savestate_x.md` typed project included).
  {#r-264c}
- **R-264d (sequence).** In AC-4's apply sequence, 26.4's `normalise_savestate_types(apply=True)`
  runs after the backup and before the forced re-bridge, and the backup covers the files it rewrites.
  {#r-264d}
- **AC-264.** (a) RED both directions: a file target and a subdir target holding a misfiled
  `feedback/savestate_x.md` (typed project) store `project`; a real `savestates/` file via a subdir
  target stores `session/recall-state`; an unresolvable target refuses in one `Error:` line. (b) A
  store holding the sticky wrong row (built at 26.4's head) is repaired by `organise --apply`; a
  second run repairs nothing. (c) `--check` lists `project/savestate_x.md`. (d) The apply log shows
  the rewrite between backup and bridge. (e) 26.4's s-1 pins ride here: symlink refusal, a bare file
  with no frontmatter (error entry, never a silent skip), a file with no type line (insert happens,
  `error` stays None only when it did). {#ac-264}

## Revision round 6 (2026-11-13): plan-review folds {#rev-round-6}

Answers [[plan-review-2026-11-13#lead]] rows L9 and L37, spec gaps G4 and G15
([[plan-review-2026-11-13#spec-gaps]]). Evidence: [[pop-2026-11-13-contra-a]]
Ca-5 and Ca-6, [[bsd-pop-r1-c56782f#m4]], and the bug-202, bug-208 and bug-220 rows of
[[bug_registry#registry]]. Status is unchanged (`pending`); the lead sets `approved` after a clean
ch-bsd round.

rel: derives-from -> [[plan-review-2026-11-13#lead]]
rel: derives-from -> [[plan-review-2026-11-13#spec-gaps]]
rel: derives-from -> [[bsd-pop-r1-c56782f]]

| row | change | anchor |
|---|---|---|
| L9 / Ca-5 (bug-208 has no AC anywhere) | bug-208 is a precondition inside this task, with its own requirements and AC, recorded GREEN before AC-4's marker write | [[#pre-bug208]] |
| L9 / Ca-6, bsd-pop-r1 M4 (bug-202's restore points at files nobody found) | Existence check first. If found: restore with an anchor-set check. If not: bug-202's restore note closes with the reason | [[#bug202-restore]] |
| L37 / X1 (bug-220, doc walk mints `kind=doc` memories) | Classification by location, route never refuse, one resolver shared with R-264a; own requirement and AC | [[#bug220-route]] |
| Q8 open (brief rule) | Lines that change under Q8 b named | [[#q8-b]] |

## Precondition: bug-208, the atomic save-state write (2026-11-13) {#pre-bug208}

rel: derives-from -> [[bsd-task-26.3-r2-remedy-39bfc4a]]

bug-208 ([[bsd-task-26.3-r2-remedy-39bfc4a#s-1]]): `handoff.compose_save_state` writes
`savestates/<id>.md` with `Path.write_text` (`handoff.py:471` at `1cf3b9f`; `:608` at `b2f74b0`), which truncates
first. A write that fails part-way (ENOSPC, EIO) leaves a truncated folder copy with a fresh
mtime. The walk ranks that copy newest and skips the intact top-level copy that the error message
says was kept. The row's status reads "fix before 26.5 ships the marker writer": no live dir
takes the `savestates/` branch until this task's `--apply` writes `.memory-layout`. So AC-208 is
RED and GREEN before AC-4's marker write is recorded GREEN, and the commit order shows it.
{#pre-bug208-why}

- **R-208a (s-1) atomic write.** The save-state is written to a temp file in `target.parent` and
  `os.replace`d onto `target`, keeping the file mode (impression `imp-atomic-write-changes-mode`).
  It calls the existing atomic-write helper (`memory_index._atomic_write_text`, bug-199), moved to
  one shared place if needed, never a second copy ([[feedback_converge_repeated_shapes]]). That
  helper's temp is `tempfile.mkstemp(prefix=f"{name}.", suffix=".tmp")`, and the helper unlinks it
  on failure. A temp left by a hard crash ends in `.tmp`, not `.md`, so the memory walk never reads
  it as a memory (rev 7, bsd-spec-t2 m2). {#r-208a}
- **R-208b (m-2) the error tells the truth.** When the legacy top-level file was moved into
  `savestates/` before the write failed, the error says so (the legacy file was moved to
  `savestates/<id>.md` with its content intact). The CLI prints it, and the MCP verb raises it as a
  `VerbError`. {#r-208b}
- **R-208c (m-1) `created:` from the kept copy.** In a flat dir that holds `savestates/`, the
  writer takes `created:` from the copy the walk keeps: the `savestate_pair` lookup is no longer
  guarded by the marker (`handoff.py:432` at `1cf3b9f`; `:567` at `b2f74b0`). {#r-208c}
- **R-208d (m-3) killing tests** for the three remedy behaviours that are unpinned at HEAD. Each
  message branch of the newer-copy removal gets its own test. The `SaveStateWriteError` →
  `VerbError` conversion is tested through the MCP verb, not only through the CLI. The
  `remove_failed` catch is tested with the unlink made to fail. {#r-208d}
- **AC-208.** Each part starts RED at HEAD, in task 23.0's sandbox: {#ac-208}
  - (a) **Part-way failure.** A write that raises after some bytes are written (the monkeypatch
    is registered in the mock registry):
    - fresh-top pair: `rmx recall-state` returns the kept top-level copy byte-identical, and no
      truncated `savestates/<id>.md` exists;
    - fresh-folder pair: the folder copy is byte-identical to its pre-save bytes.
  - (b) The error after a moved-legacy failure names the move (R-208b), on the CLI and on the MCP
    verb.
  - (c) A flat fresh-folder pair: the next save's `created:` equals the kept copy's (R-208c).
  - (d) The three R-208d tests.
  - (e) **PreCompact leg (amended 2026-11-27, L301; L200).** `_precompact_hook` catches a failed
    save and exits 0. So the part-way failure also runs through
    `rmx save-state --precompact --no-sync`: the prior save-state is byte-identical afterwards,
    `FAILED` and the reason are on stderr, stdout is empty, and the exit is 0.
  - **How the faults are made (amended 2026-11-27, L301; `#test-discipline` rule 4).** (a)'s
    part-way write is a fault on the OS write call, registered in [[test_mock_registry]] as an
    OS-call fault. It is a process-boundary-style fault, never a patch of `compose_save_state` or
    of the write helper under test. (d)'s unlink leg runs on a real read-only directory, with no
    patch.
  - Mutations, each killed:
    - an in-place `write_text` kills (a);
    - dropping the move clause kills (b);
    - restoring the `if organised` guard kills (c);
    - letting the raw `OSError` through kills (d)'s MCP leg;
    - collapsing the newer-copy removal's two message branches into one kills (d)'s message
      tests (rev 7, m3);
    - deleting the `remove_failed` catch, so the failed unlink raises, kills (d)'s unlink test
      (rev 7, m3).
    - swallowing the failed write on `--precompact` with no `FAILED` line kills (e).
- Rows R-208b and R-208c are MEH findings that the bug-208 row names in its symptom but not in its
  fix column. They ride here because they touch the same function (kept by lead ruling
  2026-11-13, T2-O3; [[#lead-rulings-2026-11-13]]).

## bug-202's two anchor sets: check existence first (2026-11-13) {#bug202-restore}

The bug-202 row says two memories lost ALL their anchors: `guardrail-coordinator-lane-dispatch`
and `guardrail-two-writers-one-logical-db`. It says restoring them "needs a forced re-bridge
(26.5 AC-5's force input)". AC-5's force input covers save-states only (Ca-6).
[[bsd-pop-r1-c56782f#m4]] found no file with either id under `~/.claude/projects`,
`~/claude_tools` or `~/github`. The rows themselves still exist in refmatrix's store: on
2026-11-13, `rmx context guardrail-coordinator-lane-dispatch` returned its body. The only
`guardrail-*` memory files on disk are in cliquedb's memdir, and neither id is among them. That
memdir's `MEMORY-process.md` still links both ids at
`~/enduris/cliquedb/.claude/projects/-Users-tholley-enduris-cliquedb/memory/guardrails/<id>.md`, a
path that no longer exists (read 2026-11-13). {#bug202-why}

**Amended 2026-11-27 (spec alignment; Q114 = a).** The premise above is false today. Both files
exist at their rows' `source_path`, inside cliquedb's in-repo memdir, and the missing directory
cited above is not where they live. So R-202a still runs first and is logged, and its expected
branch is R-202b, not R-202c. What changes is the build: this task builds no `--force-rebridge`
for them. The two rows sit in refmatrix's store while their files sit in cliquedb's memdir, so
27.5 decides first which store owns them
([[task-27.5-cliquedb-at-session-boundary#r-202b-live]]). If they belong, 27.5 builds and runs
the single-file force that R-202b describes. If they do not, the act is the audited forget.
AC-202's R-202b line then reads: the log names the branch and hands the decision to 27.5; no
sandbox test is owed here. {#bug202-amended}

- **R-202a: existence check, read-only, run first.** At the start of this task, for each id: {#r-202a}
  - read the row through refmatrix's daemon (`rmx memory get <id>`) and record its
    `metadata.source_path`;
  - test that path as written and as resolved;
  - if it is absent, run a scoped search for a GMD file whose frontmatter `id` equals the id. The
    search covers `~/.claude/projects/*/memory` and the repo roots in
    [[plan-27-memory-fleet-rollout#survey]], skips `_frameworks_and_libraries`, and never starts
    from `/` ([[feedback_never_search_from_root]]).

  Every command and result goes to `workflow/review-output/26.5-bug202-existence.log`.
- **R-202b: found → the restore moves to 27.5 (rev 7, lead ruling on bsd-spec-t2 s4).** This task
  runs no live restore and no organise apply for bug-202. If R-202a finds the files, 26.5 builds
  only the single-file force: `rmx ingest-gmd --as-memory --force-rebridge <file>` passes the named
  file through AC-5's hash-gate bypass on the bridge's single-file path (R-264a resolution), counts
  it under `forced` and names it. It is tested in task 23.0's sandbox: an unchanged file with its
  anchor concepts removed regains them, by name and count (RED without the flag). The live
  restore, of those two named files only, is
  [[task-27.5-cliquedb-at-session-boundary#r-202b-live]]. If R-202c applies, nothing is built.
  {#r-202b}
- **R-202c: not found → no restore.** The bug-202 row's restore note is closed with the reason:
  the files are gone (see the R-202a log); the rows keep their bodies; and the anchors cannot be
  rebuilt from a file that does not exist. The rows are not forgotten
  ([[feedback_decay_never_loses_knowledge]]). {#r-202c}
- **AC-202.** {#ac-202}
  - The log exists. For each id it names the `source_path`, the existence result and the branch
    taken.
  - For R-202b, the sandbox anchor-set test passes; the live check is 27.5's.
  - For R-202c, the bug-202 row's note carries the reason and the log path.

## bug-220: a memory file is classified by where it lives (2026-11-13; rev 7) {#bug220-route}

rel: depends-on -> [[task-bug216-rule-docs-in-graph#r2]]

bug-220: a doc walk lands every memory file as `kind=doc` in the project partition. The doc walk
can be `rmx ingest-gmd <memdir>` without `--as-memory`, or any walk whose root covers a memory
dir. The result is a second node per memory, of the wrong kind, invisible to recall's kind
filter, with its `rel:` edges bound to the twin. The user (2026-11-13): "we should have a way to
bridge memories into the graph as they are sometimes relevant". So the fix routes the file and
never refuses it ([[plan-review-2026-11-13#x1]]). L37 folds it here because this task owns the
memdir resolver (R-264a) and the marker reader. Rev 7 answers [[bsd-spec-t2-b5fe2d3]] s1, s2, s3,
m3, m6 and m7. {#bug220-why}

- **R-220a: one memdir resolver, both path forms (rev 7, s1).**
  `memory_layout.memdir_of(path, *, as_given=None) -> MemdirRef | None`. `as_given` is the path as
  the caller received it, before any `.resolve()`. It returns the memdir and its UNRESOLVED form,
  found by the first of these that matches: {#r-220a}
  - the `~/.claude/projects/<slug>/memory` shape on the as-given path;
  - the nearest ancestor that holds a `.memory-layout` marker, on either form, read through
    `is_organised` (so a malformed marker is still a hard error, [[refmatrix/adr-0005-memory-dir-layout#marker-encoding]]);
  - the resolved path matched back to a `~/.claude/projects/*/memory` symlink whose target is that
    memdir (one listing of `~/.claude/projects` per walk). This is how a walk that only sees
    resolved paths (sync, the watcher, `ingest-gmd`'s `resolved = [Path(t).resolve() …]`) still
    finds viascope's symlinked memdir under its slug;
  - else `None`.

  Whichever branch matched, the marker branch included, the memdir's UNRESOLVED form comes from
  the as-given path when there is one, else from the symlink map (rev 8, bsd-spec-t2-r2 n1). The
  CLI keeps each target's as-given form beside its resolved form and passes it in. The
  unresolved form is the only one ever given to the store resolver ([[refmatrix/adr-0005-memory-dir-layout#store-resolution]]:
  never `.resolve()`). A memdir with no unresolved form (no as-given
  projects path, no symlink to it) has no slug, so it is no-store (R-220c). R-264a's resolver IS this function plus its loud
  refusal on `None`. There is no second copy.
- **R-220b: classification follows location; collect, never ingest in place.** In
  `collect_gmd_files` / `ingest_gmd_paths` with `as_memory=False`, every file whose `memdir_of`
  is not `None` is taken out of the doc set and COLLECTED, grouped by memdir, into the call's
  `rerouted` result. It is never ingested inside the doc ingest. No caller flag can mint a
  `kind=doc` row for such a file. The memory-side exclusions apply when the group is bridged
  (`iter_memory_files`: dot-dirs, dotfiles, `MEMORY.md`, `README.md`).
  `ingest-gmd --prestage` (without `--as-memory`) uses the same walk. Its result and its CLI line
  carry a `rerouted` count with the names, in the same shape as bug-216 R6b's `ignored` /
  `ignored_paths`. Prestage dispatches nothing (rev 8, n4). {#r-220b}
- **R-220c: queue during the walk, drain at one place per context, outside the writer lock,
  never waiting on another store (rev 7 s3; rev 8 t1; rev 10 w1, lead rulings).** The `rerouted`
  groups are dispatched only AFTER the walking store's ingest has returned and its writer lock
  (`d._store_lock`) is released. Each dispatch is a separate op, never nested under a held lock
  (the bug-085 class), and no dispatch waits for another store's ingest. {#r-220c}
  - **One queue per invocation, drained at the op/job boundary (rev 10 w1; rev 11 x1-x4, lead
    rulings; replaces rev 9's per-route dispatcher list and rev 10's lock-exit drain).** No route
    dispatches by itself, so a route list can never go stale:
    - **Queue.** `ingest_gmd_paths` (with `as_memory=False`) splits out the memdir files and
      calls `memory_reroute.enqueue(groups, *, walking_root)` as soon as they are collected,
      before the doc ingest, so a later raise cannot lose them. It never dispatches.
      `collect_gmd_files` drops nothing: prestage counts its `rerouted` files by `memdir_of`.
      Every caller of `ingest_gmd_paths` is covered by that one call.
    - **Per invocation, never global (x1).** The queue lives in a `contextvar`-scoped context
      that the op or job boundary opens (`memory_reroute.invocation()`). There is no silent
      process-wide queue.
    - **The invocation check fires on every call (rev 12, y4, L63).** `ingest_gmd_paths`
      (`as_memory=False`) checks for an open invocation on EVERY call, with or without memdir
      files, and raises `memory_reroute.NoInvocationError` naming the caller. So an unwrapped
      route fails on its first walk, not only once a memdir appears. `_ingest_path_inner`'s
      fallback `except Exception:` (`ingest.py:1356` at `4b4b96e`; `_ingest_markdown_gmd`'s,
      `ingest.py:1518`, at `b2f74b0`) re-raises
      `NoInvocationError` and never degrades it to doc registration.
    - **Migration of direct callers (rev 13, z1, L64).** A direct library caller (a test, an eval
      harness, a script) opens the invocation itself, with one explicit
      `with memory_reroute.invocation():` at each direct call site. A small test helper that
      returns that context manager is allowed.
      - No autouse fixture and no `conftest.py` ever opens an invocation implicitly. That would
        hand every in-thread call a boundary and mask the missing-boundary class that AC-220 (n)
        and (r) exist to catch. AC-220 (t) is the guard.
      - Eval harnesses wrap at their entry point, the same boundary the production path has (the
        benchmark path IS the production path).
      - The affected files are listed in [[#files]] as "wrap only, no assertion change".
    - **Nested invocations are independent (rev 12, y5, L63).** An inner `invocation()` owns its
      own queue and drains it at its own exit. The outer one drains only what was enqueued
      outside any inner scope. Nothing an inner scope enqueued is drained twice or by the
      outer.
    - **Daemon boundaries (x1; rev 12 y1, y5, L63).** Each boundary opens the invocation and
      drains it in `try/finally`, in the thread where the work runs. `ThreadPoolExecutor.submit`
      does not copy `contextvars`, so each threaded body opens its own. The boundaries are:
      - **synchronous ops:** the pool-submitted callable. `Daemon._handle` wraps `run` before
        `target_pool.submit(run, self, args)` (`daemon.py:3376`), so the invocation opens and
        drains INSIDE the worker where the handler runs. `_handle` itself, on the connection
        thread, opens none. The drain result rides back on `run`'s return into the reply;
      - **detached jobs:** ONE wrap in `_run_detached_job`, which covers every job submitted
        through it, `ingest_path_start` included (its runner IS `_run_detached_job(…, lambda:
        _op_ingest_path(d, args))`). The `ingest_gmd_start` runner, which submits its own
        `_runner` to `bg_pool`, opens the same wrap. The wrap is one helper, named once;
      - the `flush_queue_async` runner thread (`rmxd-async-flush`, `daemon.py:3542`);
      - each flush iteration of the daemon's watcher loop (`Daemon._start_watcher`,
        `daemon.py:3095`).

      The drain NEVER runs at a lock yield or release. `d._store_lock` is a `_FairLock` with no
      depth or owner, and `ingest_gmd_paths` yields it between files
      (`_partition_keeping_yield`, `RMX_INGEST_YIELD_EVERY`). Since 0.84.0 the markdown pass of
      `ingest_path` yields it too, per doc (`ingest.py::_CommitWindow.boundary`; the cadence is
      `ingest.gmd_doc_yield_every`, default 1; L112, L114). The drain result goes on that op's
      reply, that job's record and the daemon log. Because the drain sits in `finally`, an op
      that raises after its enqueue still dispatches and counts its groups, and the error stays
      loud.
    - **CLI boundary (x2).** The root click group (`main`, `cli.py:953`) opens the invocation in
      its callback and registers the drain with `ctx.call_on_close`. Click runs that on every
      exit: normal return, `ClickException`, `ctx.exit(n)`, `sys.exit(n)`, and under `CliRunner`.
      The drain prints the R-220d counts on stderr, and on `rerouted_failed` /
      `rerouted_unconfirmed` makes the exit non-zero unless the command is already exiting
      non-zero. In-process routes are covered by construction: `_sync_in_process` (all three
      branches), `rmx ingest`, `tldr-warm` / `graphify-warm` (`cli._ingest`) and
      `rmx ingest-gmd`.
    - **The standalone `rmx watch` flush is its own boundary (rev 14, M1, L66).** Its flush runs on
      the Debouncer thread (`watch.py::run_watcher`'s `flush`, `:161-164`), not in the click context's thread, so the root
      invocation never reaches it. `run_watcher`'s flush callback opens and drains its own
      `memory_reroute.invocation()` UNCONDITIONALLY on every flush, like the daemon watcher.
      `Debouncer._safe_fire` (`watch.py:133-137`) catches and prints sync errors today. It now
      RE-RAISES `NoInvocationError`: a missing boundary is a code defect, and it fails loudly
      instead of turning into a printed line and a loop that keeps running. Every other sync
      error keeps today's handling.
    - **Never two Stores open at once on one root (x4; rev 12 y3, L63).** That is the
      invariant, the bug-105 class. A Store the invocation opens (`_store()` / `_store_rw()`) is
      registered on the click context object.
      - If that Store is still open at drain time, the drain's same-store leg REUSES it, and
        does not close it (whoever closes it today still does).
      - If it is already closed, the drain opens its own Store with `_store_rw()` and closes it
        in the drain callback's `finally`. This is the `ingest-gmd` no-daemon route, where 26.2's
        finally-close (`cli.py::_ingest_gmd_sync`, `:11013-11023`) has released DuckDB's lock, and that close stays. A
        sequential reopen is legitimate.
      - The drain never opens a Store while another is open on the same root.
      - `_store_rw()` can refuse (a git-tracked catalog, bug-212). In the drain that is
        `rerouted_failed` for the group, never a second error ([[#fresh-refusal]]).

      A CLI route that only talked to a daemon opened no Store and enqueued nothing, so its queue
      is empty by construction.
    - **The job reads `done` only after its own drain (rev 9 v1, kept).** A job's runner flips its
      record to `done` only after its boundary drain has written the result onto the record. The
      drain is synchronous and never waits on another store, so this stays bounded. A
      `--detach` / `--progress` client, or `ingest-status`, that sees `done` also sees the
      reroute result.
    - **Informative only.** The routes that reach `ingest_gmd_paths` are tabled in
      [[#reroute-routes]]. The table is not a dispatcher list. AC-220 (n) runs every row.
  - **The library module.** `src/refmatrix/memory_reroute.py` holds `invocation()`, `enqueue`,
    `drain(*, same_store) -> counts`, the store resolution (below), the held/no-store branches
    and the cross-store leg. The boundary supplies the same-store leg (`same_store`): the daemon
    passes its internal memory-job start (below), and the CLI passes
    `_ingest_gmd_in_process(<the invocation's open Store>, …, as_memory=True)`. The library never
    imports `cli.py`.
  - **The `ingest_path` fallback (rev 9, u2).** When `ingest_gmd_paths` raises inside
    `_ingest_path_inner`, the existing fallback (`ingest.py:1356-1368` at `4b4b96e`; `_ingest_markdown_gmd`'s handler,
    `ingest.py:1518-1540`, at `b2f74b0`) upserts every GMD path as `kind=doc`. It now skips every
    file for which `memdir_of` is not `None` (no twin is minted), and it keeps the `rerouted`
    groups collected before the raise. Its per-file failures are printed and counted since 0.84.0
    (L112, `gmd_pass_failed`), and its bare `except: pass` is already gone
    ([[claude#no-silent-failures]]; [[#fresh-routing]]).
  - **The store is the memdir's own** (lead ruling T2-O1). It is resolved from the memdir's
    unresolved form (R-220a) by a NON-raising variant of AC-1's resolver, which returns
    `store | no_store | held`. AC-1's raising resolver stays the organise verb's.
  - **Cross-store (memdir → store B, the walk wrote A).** One detached job per memdir: the
    `ingest_gmd_start` op on B's daemon (`daemon.py::_op_ingest_gmd_start`, `:3889`), with `as_memory=True` and
    `partition` = B's memory partition, taken from B's resolved root's own default (AC-1; rev 9,
    v3: without it the rows land in B's bound code partition). It uses `daemon.call(…,
    retries=0)` with a short timeout (a named constant, at most 2 s). B's `job_id` goes on A's
    result and op record.
    - **The mechanism (rev 10, w4).** `daemon.call` raises a typed `ReplyTimeout` when the request
      was SENT and the reply did not arrive in time. Connect and send failures keep their existing
      exceptions. `ReplyTimeout` subclasses the exception `daemon.call` raises for a timeout
      today, so every existing `except` clause behaves as before. The helper maps `ReplyTimeout`
      to `rerouted_unconfirmed` and everything else to `rerouted_failed`. It reads the type
      through `verbs.classify_transport_error` and keeps no classifier of its own
      ([[#fresh-classifier]]).
    - A failure BEFORE the request is sent (no socket, refused, connect timeout) is
      `rerouted_failed`.
    - A timeout AFTER the request is sent, waiting for the start reply, is `rerouted_unconfirmed`:
      B may have registered the job (rev 9, v2). It is named with the memdir, B's root and B's
      `job_id` when the reply carried one, plus the text "job may be running on B; check
      `rmx ingest-status` in B's root". The helper tells the two apart by the exception type
      (`ReplyTimeout`), never by guessing. Nothing waits for B's job: there is no
    synchronous `ingest_gmd` call, no `ingest_gmd_status` polling and no
    `_bridge_wait_for_active_job`. The same rule holds on every route, CLI included. B's own job
    runs the full `--as-memory` body: drain, index regeneration, marker-gated writes. This
    replaces rev 6's `_sync_memory_dir(memdir, root=B)` route, which waited on B
    (bsd-spec-t2-r2 t1); the T2-O1 ruling (B is the memdir's own store) stands.
  - **Same store (memdir → A).** The group goes through A's FULL `--as-memory` path as its own
    job: at the parent's boundary, so after the parent's doc ingest has returned, and before the
    parent job flips to `done` (rev 10 w3; rev 11 x1). That includes the memory-vector drain and the index regeneration,
    which `daemon.py:3798`/`:3813` gate on `args.get("as_memory")` (bug-065: without the drain,
    rows are durable but invisible to recall). On the CLI's no-daemon route it is
    `_ingest_gmd_in_process(…, as_memory=True)`, the CLI's own store, as today.
  - **The daemon's same-store start is internal (rev 10, w2; lead ruling).** In the daemon, the
    drain starts the memory job by an in-process FUNCTION CALL into the job runner (the same body
    `_op_ingest_gmd_start` registers), passing the parent job OBJECT. It is never an OPS socket
    op, and never an `args` key.
    - The parent job object carries a single-use exemption from A's single-active-ingest guard.
      It applies only after the parent's doc ingest has returned: it is armed at the parent's
      boundary drain, never before (rev 11, x1). The call consumes it, and a second use is
      refused.
    - Nothing a socket client sends can reach the exemption: `_op_ingest_gmd_start` ignores any
      parent or exempt key and applies the guard as today.
    - A drain with no parent job (an op that runs no job) has no exemption. If another job is
      active, the group is `rerouted_failed` with the reason.
  - **B absent, busy or refusing.** This is never a silent drop ([[claude#no-silent-failures]]):
    - A's ingest still completes and its result stands;
    - each such memdir is counted under `rerouted_failed` and named with B's root and the reason:
      `ingest already active` (busy), the refusal text, or "no daemon for <B root>: start B's
      daemon (`rmx daemon start`)" (absent, rev 8, n5);
    - on the CLI this goes to stderr and the exit is non-zero after A's result is printed. A
      `rerouted_unconfirmed` group is printed the same way, and also makes the exit non-zero,
      because its outcome is unknown;
    - in the daemon it goes onto the op record and the daemon log.
    - No route ever opens B's store in-process, CLI included (store access routes through
      daemons, rev 8, n5). The CLI's OWN store keeps today's no-daemon behaviour. The memdir's own
      bridge (SessionStart, save-state) is the next route for a failed group.
    - A same-store job that cannot start because A already has an active ingest is counted the
      same way, with the reason.
  - **No store.** A well-formed slug that matches no root, or a marker dir with no slug form, is
    file-only ([[refmatrix/adr-0005-memory-dir-layout#store-resolution-walk]], amended 2026-11-13 for
    this walk only). Its files are
    taken out of the doc set, ingested nowhere, and counted and named as `rerouted_no_store` with
    the fix text. The walk continues.
  - **The home memdir is held (rev 7, m7).** A memdir whose slug maps to HOME's `~/.refmatrix`
    (`-Users-tholley`, the hub's global store) is NOT dispatched. It is counted and named as
    `rerouted_held` with the reason "plan-27 Q4: what the home dir bridges into is unchanged until
    27.1 reports" ([[plan-27-memory-fleet-rollout#open-questions]]). 27.1's answer lifts the hold.
  - **The calling store's own twin.** A `kind=doc` row in the WALKING store at a rerouted path
    (left by an earlier doc walk) is purged by the walking store's ingest through `purge_entity`, as the `--as-memory` doc drop
    does (`ingest_gmd.py:1468-1496` at `b2f74b0`), on every branch: same-store, cross-store,
    no-store, held and failed. The twin is keyed on the PATH, in both forms, whatever its name,
    and no `rel:` edge is lost with it ([[#fresh-rel]]).
- **R-220d: counted and named.** The result carries `rerouted_to_memory`, `rerouted_no_store`,
  `rerouted_held`, `rerouted_failed` and `rerouted_unconfirmed` (rev 9), each listing its files or memdirs (the first 20, plus
  the count). The CLI prints them. A daemon walk records them on its op record. **Amended 2026-11-27
  (L301; Q56 = a):** the watcher flush and `flush_queue_async` have no caller to reply to. The way
  in is the PostToolUse enqueue, then Stop's flush. On those routes a `rerouted_failed` or
  `rerouted_unconfirmed` group is recorded through `Daemon.record_sync_error`, and AC-220 asserts
  that the next `flush_queue` exits 1 and names it. The PostToolUse enqueue entry in `hooks.py`
  loses its `2>/dev/null || true` mask and is generated through `_counted`. {#r-220d}
- **R-220e: after bug-216's prune, never before.** The reroute runs AFTER `should_ignore`
  ([[task-bug216-rule-docs-in-graph#r2]]). A path the doc walk prunes, such as a dot-dir, is never
  reached and so is never rerouted. bug-216's X1 pins stay green: {#r-220e}
  - no entity under a dot-dir on a doc route;
  - `.claude/PROJECT_PROFILE.md` lands once, as `kind=doc`;
  - a memdir under `.claude` still lands as `kind=memory` through the bridge.
- **Every dir (rev 7, s2).** The reroute is store-side and is not marker-gated. The only file
  write it can cause is the memory path's `MEMORY.md` regeneration in an organised dir, and that
  write is already marker-gated. [[refmatrix/adr-0005-memory-dir-layout#marker]] lists the reroute among the every-dir
  behaviours, scoped to walks without `--as-memory`. An explicit `--as-memory` call keeps its
  current store behaviour and its refusals (R-264a). {#r-220-every-dir}
- **AC-220.** Each case starts RED at HEAD, in task 23.0's sandbox, with the real CLI, re-read
  against bug-216's merged walker before RED. Cases (a), (g) and (h) each run on two routes: A's
  daemon up (the daemon body dispatches; the test waits for the dispatched job ids through
  `ingest_gmd_status` before asserting), and A's daemon down (the CLI's no-daemon route
  dispatches). B's state is per case. {#ac-220}
  - **Bounds (rev 9, u1; [[feedback_mutation_must_fail_not_hang]]).** No case may hang:
    - every call from the test to A, CLI or op, has a timeout of at most 10 s;
    - every job-id wait has a stated deadline (30 s) and fails with the job's last status;
    - every gate auto-releases at its own deadline (at most 20 s) and in `finally`;
    - teardown stops each daemon with a timeout, and kills one that does not stop within it;
    - a mutation that makes A wait on B must FAIL by A's call timing out within 10 s, never by
      deadlock;
    - before any bounded call, the fixture pre-warms the embedding model, or uses the sandbox's
      cached model worker, so the bounds measure the dispatch and not a cold model load (rev 10,
      w5);
    - built after 29.4, none of these is an assertion on elapsed time ([[#fresh-bounds]]).
  - (a) `rmx ingest-gmd <memdir>` without `--as-memory`, over a fixture memdir under
    `HOME/.claude/projects/<slug>/memory`. The fixture holds 2 feedback memories, 1 save-state,
    `MEMORY.md` and a dot-dir file. Expected:
    - 0 `kind=doc` rows with a path under the memdir;
    - 3 `kind=memory` rows, the save-state stored as `session/recall-state`;
    - `rerouted_to_memory: 3` printed, with the names;
    - no row for the dot-dir file or for `MEMORY.md`;
    - on the daemon-up route, run once more as `rmx ingest-gmd --detach`: the first status that
      reads `done` already carries the reroute counts and job ids (rev 9, v1);
    - `rmx memory recall "<phrase unique to a rerouted feedback memory>"` returns it, so the
      vectors are present (s3).
  - (b) The same on a FILE target and on a SUBDIR target (`feedback/`): the same classification.
    These share R-264a's fixtures.
  - (c) A marker-on dir outside the projects shape (a throwaway dir with a valid
    `.memory-layout`, not a symlink target of any projects memdir). The walking store A is seeded
    with a HEAD-built `kind=doc` twin of one of its files. It is recognised by the marker branch,
    so no `kind=doc` row is minted. No store resolves, so its files are counted and named under
    `rerouted_no_store`, no memory row lands anywhere, and A's twin is purged.
  - (d) A doc walk over a root that holds `docs/x.md` and a memdir: `docs/x.md` stays `kind=doc`,
    and only the memdir's files reroute.
  - (e) A store that holds a `kind=doc` twin from a HEAD-built doc walk: after the next walk there
    are 0 twins and one `kind=memory` row per file. The seed holds both twin shapes and a `rel:`
    edge bound to the twin ([[#fresh-rel]]). Amended 2026-11-27 (L301): the seed also holds a
    `supersedes` edge bound to a twin. After the walk and the memory job that edge points at the
    `kind=memory` row, so `supersede.py`'s reader (bug-325) finds the successor on the push
    channels.
  - (f) The bug-216 family, the X1 pins included, re-runs green with only the invocation wrap
    added (rev 13, z1, L64). The diff to those files adds `with memory_reroute.invocation():`
    lines and nothing else, and no assertion changes.
  - (g) Cross-store (T2-O1): `rmx ingest-gmd <B's memdir>` run from root A, with no
    `--as-memory`, A seeded with a HEAD-built twin, and B's daemon up. The result carries B's
    `job_id`. After that job completes, the memories are in B as `kind=memory`, in B's memory
    partition (read through B's daemon; rev 9, v3), and recall in B returns one. A holds no row for them (the twin is purged), and the CLI's exit is 0. On A's
    daemon-up route the CLI makes no dispatch call of its own: B's job registry shows exactly one
    job.
  - (g2) The same, with B faulted deterministically (rev 8, n2), on both of A's routes:
    - B busy: B holds an active ingest job, so `ingest already active`;
    - B absent: B has no daemon, so the reason carries the `rmx daemon start` remedy, and B's
      catalog files are not opened (their mtimes are unchanged).

    In both: A's doc ingest completes, `rerouted_failed: 1` names B's root and the reason, the
    CLI exits non-zero with the reason on stderr, and A still holds no twin.
  - (h) A symlinked memdir (viascope's shape: `HOME/.claude/projects/<slug>/memory` → a target
    outside `projects/`), marker-off and marker-on, passed as the symlink path. The memories land
    in the slug's store. A sync walk that reaches the resolved target also finds the slug, through
    the symlink map.
  - (i) The sync and ingest_path routes (m6; rev 8, t2; rev 9, u2). The fixture memdir is a plain dir inside A's project tree,
    outside any dot-dir, so the walker reaches it. It is the TARGET of a
    `HOME/.claude/projects/<slug>/memory` symlink, so the sync walk finds its slug through the
    symlink map. It runs twice:
    - slug → A (the same-store branch);
    - slug → B (the cross-store branch, B up).

    Each run goes through A's daemon twice: once as `_sync_paths` (the sync op), and once as
    `rmx ingest <project root>` (`_op_ingest_path`). On both, the files reroute as in (a) and the
    counts land on the op record. An `ingest_path` leg with `ingest_gmd_paths` made to raise (a
    registered test-side fault) mints no `kind=doc` twin for the memdir files, keeps the
    `rerouted` groups and counts the fallback's failures (the shipped `gmd_pass_failed` count,
    which rerouted files are not part of; [[#fresh-routing]]). An audit hook on `d._store_lock` and on the dispatcher records each dispatch
    and the lock state at that moment. It asserts at least one dispatch was observed per run and
    that the lock was not held at any of them.
  - (k) In-daemon cross-store (rev 8, t1; rev 9, u1). A sync-op walk in A reaches the (i)
    fixture mapped to B. B is served IN THE TEST PROCESS (a threaded `serve_forever`), so its gate
    is a test-side monkeypatch of B's job body, registered in [[test_mock_registry]],
    never a `src/` flag. A is a real daemon.
    **Amended 2026-11-27 (L301; `#test-discipline` rules 4 and 6):** B is a real daemon in its
    own process too. Its held and busy states come from the real held-writer harness
    (`tests/held_writer.py` today, T0.9 (c)'s `hold_writer()` once that kit lands), never from a
    patched job body or a B served in the test process. RED names the real state that delays
    B's start reply for the slow-reply leg. The cross-store dispatch budget (2 s by default) is
    a knob the test sets small, and one test keeps the real default.
    - B up: B's job is held at its start by the gate. A's op returns within the 10 s call bound,
      with B's `job_id` on its record, while B's job is still gated. After the gate opens, the
      rows appear in B within the 30 s job deadline.
    - B slow to reply (rev 9, v2): B's start reply is held past the 2 s budget by a second gate on
      the reply. The group is `rerouted_unconfirmed`, not `rerouted_failed`, and is named with
      the "job may be running on B" text.
    - B absent: `rerouted_failed` with the remedy on A's op record and daemon log, and B's catalog
      files are not opened (their mtimes are unchanged).
    - B busy (an active ingest job on B): `rerouted_failed` with `ingest already active`, and A's
      op returns without waiting.
  - (j) The home memdir (m7): a walk that reaches `HOME/.claude/projects/-<home-slug>/memory`
    dispatches nothing and reports `rerouted_held` with the plan-27 Q4 reason.
  - (m) The exemption is internal and single-use (rev 10, w2). While a job is active on A:
    - a socket `ingest_gmd_start` carrying that job's id under any parent or exempt key
      (`parent_job`, `exempt`, `parent`) is refused with `ingest already active`;
    - in-process, a second exempt start from the same parent job object is refused.
  - (n) Every route drains exactly once (rev 10, w1). The test is parametrized over every OPS name
    and every CLI in-process entry point that reaches `ingest_gmd_paths`:
    - OPS: `sync_files`, `sync_since`, `flush_queue`, `flush_queue_async`, `ingest_path`,
      `ingest_path_start`, `ingest_gmd`, `ingest_gmd_start`;
    - CLI in-process: `rmx sync` (the `sync_since`, `flush_queue` and `sync_files` branches of
      `_sync_in_process`), the standalone `rmx watch` flush, `rmx ingest`, `tldr-warm`,
      `graphify-warm` and `rmx ingest-gmd`.

    Each runs on a fixture with one rerouted file and asserts exactly one dispatch, observed
    through the drain's audit hook. The daemon rows also include the daemon watcher thread's
    flush and the `flush_queue_async` runner thread (rev 11, x3).

    A second check asserts the list is complete. It runs a call-graph walk (AST or `tldr`, as
    bug-216 R2 enumerates its walkers) seeded from `daemon.OPS`, the CLI command tree, and every
    `threading.Thread(target=…)` and `_bg_pool.submit(…)` site, following lambda bodies. It fails
    on any path to `ingest_gmd_paths` whose entry is missing from the parametrization. **It must
    be shown to fail (x3):**
    - a fixture plants an OPS entry that reaches `ingest_gmd_paths` and is missing from the
      parametrization, and the scan fails on it;
    - a fixture plants a route that enqueues outside any open invocation, and `enqueue` raises
      ([[feedback_clean_corpus_hides_a_dead_gate]]).
  - (o) `ReplyTimeout` (rev 10, w4), against a test socket server:
    - one that accepts, reads the request and never replies raises `ReplyTimeout`;
    - a refused connection does not;
    - a connect that times out does not.
  - (p) Interleaving (rev 11 x1; rev 12 y2, L63). The setup forces Y to run inside X's yield
    window:
    - X is an `ingest_gmd` op walking its own rerouted files, with `RMX_INGEST_YIELD_EVERY=1` (the
      default since 0.84.0).
    - X's gate sits IN its yield window: a registered test-side patch of
      `_partition_keeping_yield`'s sleep for X's thread, between the `release()` and the
      re-`acquire()` (`daemon.py:3575-3579`). It never sits in per-file processing, which runs
      under the lock. The gate has the Bounds deadline and releases in `finally`.
    - Y is a `sync_files` op over its own (i)-shaped fixture, whose slug maps to store B (rev 13,
      z2, L64). Y's group is a cross-store dispatch, so X's active ingest job cannot refuse it.
      Y is not an ingest job, so the single-active guard never refuses Y itself.

    Then:
    - Y's reply arrives while X's gate is still closed. This is asserted, so the interleave is
      proven, not assumed;
    - each op's reply (and X's job record) carries exactly its own groups;
    - each group is dispatched once;
    - an audit hook timestamps the starts: no same-store memory job starts before its parent's
      doc ingest has returned.
  - (q) Raise after enqueue (rev 11, x2):
    - CLI: a command whose walk enqueued a group, then raises `ClickException` (and, as a second
      run, calls `ctx.exit(2)`), run under `CliRunner`. The group is still dispatched and its
      count printed on stderr, the original error is printed, and the exit is non-zero.
    - CLI, refused opener: the case in [[#fresh-refusal]].
    - Daemon: a synchronous op and a detached job that each raise after the enqueue. The
      boundary's `finally` dispatches the group, and the reply / job record carries both the
      error and the reroute result.
      - **The synchronous carrier (rev 13, z3, L64).** On an error, the `run` wrap attaches the
        drain result to the raised exception (an attribute, e.g. `exc.reroute`) before
        re-raising. `Daemon._handle`'s `except` (`daemon.py:3394-3395` at `4b4b96e`; `:3394-3396` at
        `b2f74b0`) copies it
        into the `{"ok": False, …}` reply as `reroute`. The leg asserts that the error reply
        carries `reroute` with the group's counts.
      - The detached job writes it onto the job record, next to the error.
  - (r) The invocation check (rev 12, y4, L63):
    - `ingest_gmd_paths(as_memory=False)` called outside any invocation, over a batch with NO
      memdir files, raises `NoInvocationError`;
    - a planted `ingest_path` route with no invocation raises `NoInvocationError` out of
      `_ingest_path_inner`, rather than the fallback degrading the batch to doc rows (0 `kind=doc`
      rows written).
  - (s) Nested invocations (rev 12, y5, L63). An inner `invocation()` inside an outer one, each
    with its own rerouted group: the inner drain dispatches only the inner group, at the inner
    exit, and the outer drain dispatches only the outer group. Each group is dispatched once.
  - (t) No implicit invocation in test plumbing (rev 13 z1, L64; rev 14 M2, L66). It has two
    parts:
    - **The check:** a test with no fixture parameters asserts `memory_reroute.current() is None`
      in its body. Every autouse fixture in the suite's `conftest.py` files applies to it, so a
      fixture that opens an invocation, generator fixtures included (`with invocation(): yield`),
      is open while the body runs, and the assertion fails.
    - **Must-fail proof:** a `pytester` case plants a `conftest.py` with an autouse generator
      fixture that does `with memory_reroute.invocation(): yield`, runs the same fixture-less
      test, and asserts it FAILS ([[feedback_clean_corpus_hides_a_dead_gate]]).

    The rev-13 AST leg and its "afterwards" check are dropped. The "afterwards" check could not
    fail on a generator fixture.
  - (u) The standalone `rmx watch` flush (rev 14, M1, L66). `run_watcher` is driven with a
    `stop_event` over an (i)-shaped fixture, and a file in the memdir is touched:
    - the flush on the Debouncer thread reroutes it, and its own drain dispatches once (audit
      hook);
    - a planted flush callback that walks with no invocation makes `_safe_fire` re-raise
      `NoInvocationError`, which the test sees through a `threading.excepthook` capture. It is
      never only printed.
  - (l) Prestage (n4): `rmx ingest-gmd --prestage <root>` over a root holding the (a) memdir
    reports `rerouted: 3` with the names on its result and its CLI line, dispatches nothing, and
    stages no `kind=doc` row for them.
  - Mutations, each killed:
    - dropping the reroute kills (a);
    - rerouting before `should_ignore` kills (f) (an entity appears under a dot-dir);
    - a second resolver copy for R-264a that ignores the marker kills (c) and AC-264 (a);
    - dropping the printed count kills (a)'s count assertion;
    - landing rerouted files in the calling store kills (g);
    - ingesting a no-store memdir's files into the calling store kills (c);
    - passing the resolved form to the store resolver kills (h) (marker-on) and (i) (rev 8, n1);
    - dropping the symlink map kills (h)'s sync leg and (i) (rev 8, n1);
    - skipping the memory-vector drain on the same-store branch kills (a)'s recall leg;
    - running the reroute only on the in-process path kills the daemon-up run of (a);
    - dispatching under the writer lock kills (i)'s audit assertion;
    - swallowing B's error kills (g2);
    - waiting on B's ingest (a synchronous `ingest_gmd` call, status polling, or
      `_bridge_wait_for_active_job`) kills (k)'s B-up leg, which fails by A's call timing out
      within 10 s while the gate is still closed; the gate's own deadline then frees B (rev 8, t1;
      rev 9, u1);
    - dropping the `rerouted` result on the `ingest_path` route kills (i)'s `ingest_path` leg
      (rev 9, u2);
    - letting the `ingest_path` fallback upsert memdir files kills (i)'s fallback leg (rev 9, u2);
    - flipping the job to `done` before writing the dispatch result kills (a)'s daemon-up
      `--detach` check, which reads the counts from the first `done` status (rev 9, v1);
    - counting a post-send timeout as `rerouted_failed` kills (k)'s slow-reply leg (rev 9, v2);
    - omitting B's memory partition kills (g)'s partition assertion (rev 9, v3);
    - opening B's store in-process when B has no daemon kills (k)'s and (g2)'s B-absent legs (the
      mtimes change) (rev 8, t1, n5);
    - the CLI dispatching again on A's daemon-up route kills (g)'s one-job assertion (rev 8, t1);
    - dropping prestage's `rerouted` count kills (l) (rev 8, n4);
    - draining on lock release or yield (rev 10's design) kills (p) (rev 11, x1);
    - skipping the drain at the op/job boundary kills (n)'s OPS rows and (i) (rev 10, w1);
    - draining only on success kills (q) (rev 11, x2);
    - a global process-wide queue, or a silent no-op `enqueue` without an invocation, kills
      (n)'s must-fail fixture and (p) (rev 11, x1, x3);
    - the CLI drain opening a Store while the command's Store is still open kills (q)'s CLI leg.
      A test guard counts CONCURRENT open Stores per root, and fails above 1. The `ingest-gmd`
      no-daemon run, where 26.2 has already closed the Store, passes it with one sequential
      reopen (rev 11 x4; rev 12 y3);
    - opening the invocation in `_handle` instead of inside the submitted `run` makes every daemon
      row of (n) raise `NoInvocationError` (rev 12, y1);
    - a global queue that still requires an open invocation kills (p): Y's drain takes X's groups
      (rev 12, y2);
    - checking the invocation only when there are groups kills (r)'s first leg; the fallback
      swallowing `NoInvocationError` kills (r)'s second (rev 12, y4);
    - joining an inner invocation to the outer one kills (s) (rev 12, y5);
    - an autouse conftest generator fixture that opens an invocation kills (t)'s fixture-less
      check, and the `pytester` case proves it (rev 13 z1; rev 14 M2);
    - dropping the per-flush invocation in `run_watcher` kills (u)'s first leg (the flush
      raises) (rev 14, M1);
    - `_safe_fire` swallowing `NoInvocationError` as it does other sync errors kills (u)'s second
      leg (rev 14, M1);
    - dropping the drain result from `_handle`'s error reply kills (q)'s synchronous daemon leg
      (rev 13, z3);
    - mapping Y's fixture to A kills (p)'s "dispatched once" assertion, because X's active job
      refuses Y's same-store group (rev 13, z2);
    - skipping the drain on CLI exit (a result-callback drain) kills (n)'s CLI rows, the
      no-daemon runs of (a) and (g), and (q) (rev 10 w1; rev 11 x2);
    - dropping dispatch from `_op_flush_queue_async` (its runner thread opens no invocation)
      kills (n)'s `flush_queue_async` row, because `enqueue` raises (rev 10 w1; rev 11 x1);
    - reading the exemption from `args` kills (m)'s socket leg (rev 10, w2);
    - not consuming the exemption kills (m)'s second-start leg (rev 10, w2);
    - raising `ReplyTimeout` on a connect timeout kills (o) (rev 10, w4).
    - skipping the twin purge on the cross-store or no-store branch kills (g) and (c);
    - dropping the twin purge entirely kills (e);
    - dispatching the home memdir kills (j).

## Lines that change under Q8 b (2026-11-13) {#q8-b}

**Closed 2026-11-13: Q8 = a, as amended by Q9 (D-Q1 is final,
[[plan-review-2026-11-13#d-q1]]).** Save-states and digests stay in the store and in memory
recall. No line below changes. The list is kept as the record of what Q8 b would have changed.
{#q8-b-closed}

As written while Q8 was open ([[open-questions]]): this spec holds under Q8 a or c, where
save-states stay bridged as `session/recall-state` rows. Under Q8 b (save-states and digests kept out at ingest), these
lines change:

- AC-5's one-time forced re-bridge of save-states, and its `forced` stat, are no longer a
  re-ingest. What replaces them (removing the existing save-state rows) belongs to the held G22
  spec, and any live purge goes through plan-22's audited path (D-Q1).
- R-264b's sticky-row repair has no save-state rows left to repair.
- AC-6's first bullet (`rmx memory recall` returns a moved save-state) is replaced by
  `rmx recall-state` alone.
- R-220b: a rerouted save-state is skipped and counted, not ingested.
- AC-220 (a): "the save-state stored as `session/recall-state`" becomes "the save-state is
  skipped and counted" (rev 7, m1).
- AC-264 (a): the `savestates/` leg ("stores `session/recall-state`") becomes "stores no row"
  (rev 7, m1).
- AC-2's file-side save-state type rewrites (26.4 AC-3) do NOT change: they are file edits.

## Lead rulings (2026-11-13) {#lead-rulings-2026-11-13}

The spec-wave report's open items, ruled by the lead on the user's pattern (correct first, reuse
existing infrastructure, route never refuse). Folded above; no hold remains.

| item | ruling | anchor |
|---|---|---|
| T2-O1 (bug-220's store when the memdir resolves elsewhere) | (b): the memdir's own store; AC-220 (g). Rev 7: dispatched after the lock is released. Rev 8: reached by a detached `ingest_gmd_start` on B, not `_sync_memory_dir`'s synchronous call | [[#r-220c]], [[#ac-220]] |
| T2-O2 (per-file force input for bug-202) | (a): `--force-rebridge`, extending AC-5's force input; built only if R-202a finds the files. **Superseded in rev 7** (lead, bsd-spec-t2 s4): it rides the single-file bridge (`ingest-gmd --as-memory --force-rebridge <file>`), not an organise apply, and the live restore is 27.5's | [[#r-202b]] |
| T2-O3 (bug-208 m-1/m-2 scope) | Keep R-208b and R-208c | [[#pre-bug208]] |
| T2-O4 ("same marker gate") | The reroute is ungated and reuses the marker reader inside `memdir_of`; the ADR-0005 amendment stands | [[#r-220a]], [[#r-220-every-dir]] |
| T2-O5 (forget step 5 vs the decay rule) | Unchanged: the user decides at 26.8 AC-8; ADR-0005 A.2 states the tension | [[task-26.8-refmatrix-live-rollout#requirements]] |

## Revision round 7 (2026-11-13): bsd-spec-t2 {#rev-round-7}

Answers [[bsd-spec-t2-b5fe2d3]] (DIRTY 0B/4S/7M), with the lead's rulings on s1-s4 and m7. Status
is unchanged (`pending`).

rel: derives-from -> [[bsd-spec-t2-b5fe2d3]]

| finding | change | anchor |
|---|---|---|
| s1 (the walk sees only resolved paths; viascope's symlinked memdir keeps bug-220) | `memdir_of` matches both forms: the as-given path, and a resolved path mapped back through the `~/.claude/projects/*/memory` symlinks; the store resolver only ever gets the unresolved form; AC-220 (h) symlinked memdir, marker-off and marker-on; mutation "resolve before `memdir_of`" | [[#r-220a]], [[#ac-220]] |
| s2 (ADR-0005 holds two rules for one input; "writes no file" is false) | Non-raising resolver variant for the walk only; the file-only carve-out is scoped to the flagless walk; `--as-memory` keeps its behaviour and refusals; the every-dir reason is restated as "store-side; its only file write is marker-gated" | [[#r-220c]], [[#r-220-every-dir]], [[refmatrix/adr-0005-memory-dir-layout#amendments]] |
| s3 (cross-store call under the writer lock; same-store rows get no vectors; no failure branch) | Rerouted files are collected, then dispatched after the doc ingest returns and the lock is released, each as a separate op; same-store goes through the full `--as-memory` path (drain, index); B busy/unreachable counted, named, non-zero, A completes; daemon-up and daemon-down runs; recall leg; lock-audit case; `daemon.py` in Files | [[#r-220c]], [[#r-220d]], [[#ac-220]], [[#files]] |
| s4 (the restore was a full organise apply, out of order, maybe in another project's dir) | 26.5 keeps R-202a/R-202c; the found branch builds only the single-file `--force-rebridge <file>` (sandbox-tested); the live restore of the two named files moves to 27.5 | [[#r-202b]], [[task-27.5-cliquedb-at-session-boundary#r-202b-live]] |
| m1 (Q8 b misses AC-220 (a), AC-264 (a)) | Added | [[#q8-b]] |
| m2 (R-208a contradicted the reused helper's temp naming) | Restated to the helper's `<name>.*.tmp`, unlinked on failure, never read by the walk | [[#r-208a]] |
| m3 (mutation gaps) | AC-208 (d) gains two mutations; AC-220 (c)/(g) are seeded with a HEAD-built twin; twin-purge mutations named | [[#ac-208]], [[#ac-220]] |
| m6 (no sync-route case) | AC-220 (i) through `_sync_paths` on a marker memdir | [[#ac-220]] |
| m7 (the home memdir would reroute into the hub's global store) | Held per plan-27 Q4 (`rerouted_held`) until 27.1 reports; AC-220 (j) | [[#r-220c]], [[#ac-220]] |

## Revision round 8 (2026-11-13): bsd-spec-t2 r2 {#rev-round-8}

Answers [[bsd-spec-t2-r2-091dec9]] (DIRTY 0B/2S/6M; all r1 findings closed) with the lead's
rulings. Status is unchanged (`pending`).

rel: derives-from -> [[bsd-spec-t2-r2-091dec9]]

| finding | change | anchor |
|---|---|---|
| t1 (in-daemon cross-store still waited on B; two dispatch owners; helper module unnamed; no in-daemon AC) | Cross-store starts a detached `ingest_gmd_start` on B with `retries=0` and a short connect timeout, and never waits. The daemon body is the one dispatcher on every daemon route, and the CLI dispatches only on its no-daemon route. New `memory_reroute.py`. AC-220 (k) covers B up/absent/busy; mutations "waits on B" and "opens B in-process" | [[#r-220c]], [[#ac-220]], [[#files]] |
| t2 (case (i) was vacuous: a slugless marker dir is no-store) | (i)'s memdir is the target of a projects symlink; it runs same-store and cross-store; at least one dispatch observed; no dispatch under the lock | [[#ac-220]] |
| n1 (the (h) mutation survived; the marker branch's unresolved form) | Every branch takes its unresolved form through the as-given path or the symlink map; mutations "resolved form to the store resolver" and "drop the map" | [[#r-220a]], [[#ac-220]] |
| n2 (the chmod fault may not fault) | (g2) faults B by a held ingest job (busy) or no daemon (absent), on both of A's routes | [[#ac-220]] |
| n4 (prestage dropped rerouted files uncounted) | Prestage carries `rerouted` with names (the bug-216 R6b shape); AC-220 (l) | [[#r-220b]], [[#ac-220]] |
| n5 (the CLI's no-daemon leg opened B in-process) | No route opens B in-process. B absent is `rerouted_failed` with the `rmx daemon start` remedy. The CLI's own store keeps today's behaviour | [[#r-220c]] |

## Revision round 9 (2026-11-13): bsd-spec-t2 r3 {#rev-round-9}

Answers [[bsd-spec-t2-r3-abbe45f]] (DIRTY 0B/2S/3M; all r2 findings closed) with the lead's
rulings, which take the reviewer's recommendations. Status is unchanged (`pending`).

rel: derives-from -> [[bsd-spec-t2-r3-abbe45f]]

| finding | change | anchor |
|---|---|---|
| u1 (unbounded waits; the "waits on B" mutation deadlocked) | AC-220 bounds: test calls to A at most 10 s, job waits 30 s with the last status, gates auto-release at most 20 s and in `finally`, bounded teardown. (k)'s B served in the test process with a registered test-side gate. The mutation fails by timeout | [[#ac-220]] |
| u2 (the `ingest_path` route collected rerouted files with no dispatcher; its fallback minted twins) | Every dispatcher named, `ingest_path` and the sync ops included. `_ingest_path_inner` returns the groups. The fallback skips memdir files and counts its failures. (i) gains `ingest_path` and fallback legs | [[#r-220c]], [[#ac-220]], [[#files]] |
| v1 (`done` before the dispatch result) | The dispatch result is written before the job flips to `done`. The job's own same-store start is exempt from the single-active guard | [[#r-220c]], [[#ac-220]] |
| v2 (a slow reply read as a failure) | A post-send timeout is `rerouted_unconfirmed` (named, with the job id when known, exit non-zero); a pre-send failure stays `rerouted_failed`. (k) slow-reply leg | [[#r-220c]], [[#ac-220]] |
| v3 (B's memory partition not passed) | The cross-store start passes B's memory partition; (g) asserts the rows land there | [[#r-220c]], [[#ac-220]] |

## Routes that reach `ingest_gmd_paths` (informative; cites re-read at `b2f74b0`) {#reroute-routes}

This table is not a dispatcher list. Every route below is covered by the queue and its drain
([[#r-220c]]), and AC-220 (n) runs each one. Source: [[bsd-spec-t2-r4-15b2f25#w1]].

| context | route | reaches `ingest_gmd_paths` via | drained at |
|---|---|---|---|
| daemon | `sync_files`, `sync_since` | `sync._sync_paths` (`sync.py:287`; its `ingest_gmd_paths` call at `:372`) | the pool-submitted `run` wrap's `finally` |
| daemon | the daemon's own watcher (`Daemon._start_watcher` → `sync_files`, `daemon.py:3095`) | `_sync_paths` | each flush iteration's `finally` |
| daemon | `flush_queue` | `syncmod.flush_queue` → `_sync_paths` | the pool-submitted `run` wrap's `finally` |
| daemon | `flush_queue_async` (the Stop/SubagentStop hook route; runner thread `rmxd-async-flush`, `daemon.py:3542`) | `syncmod.flush_queue` → `_sync_paths` | the runner thread's `finally` |
| daemon | `ingest_path` | `_ingest_path_inner` or `_ingest_tree` → `_ingest_markdown_gmd` (`ingest.py:1457`; the call at `:1515`) | the pool-submitted `run` wrap's `finally` |
| daemon | `ingest_path_start` (its runner IS `_op_ingest_path` under `_run_detached_job`, `daemon.py:3976`) | `_ingest_markdown_gmd` | `_run_detached_job`'s `finally` |
| daemon | `ingest_gmd` | `_run_ingest_gmd_body` | the pool-submitted `run` wrap's `finally` |
| daemon | `ingest_gmd_start` | `_run_ingest_gmd_body` on `bg_pool` | the runner's `finally`, through the same wrap `_run_detached_job` uses |
| CLI in-process | `_sync_in_process`: the `sync_since`, `flush_queue` and `sync_files` branches (`cli.py::_sync_in_process`, `:9000-9062`) | `_sync_paths` | root `ctx.call_on_close` |
| CLI in-process | standalone `rmx watch` (`watch.run_watcher` → `sync_files`, on the Debouncer thread) | `_sync_paths` | each flush's own invocation, opened unconditionally in `run_watcher`'s flush (rev 14) |
| CLI in-process | `rmx ingest`, `tldr-warm`, `graphify-warm` (shared `cli._ingest`, `cli.py:587-619`) | `ingest_path` | root `ctx.call_on_close` |
| CLI in-process | `rmx ingest-gmd` (no daemon) | `_ingest_gmd_in_process` | root `ctx.call_on_close` |

**Re-read 2026-11-15 at `b2f74b0`.** The table was drawn at `4b4b96e`; its cites are re-pointed
above. Three things changed under it ([[#fresh-routing]]): {#reroute-routes-reread}
- every `ingest_path` over a tree that holds markdown now reaches `ingest_gmd_paths`, on the
  cached routes too (bug-241). At `4b4b96e` only the tree pass did;
- `rmx reingest` runs `ingest`, `ingest-gmd --as-memory` and `session ingest` by `ctx.invoke`
  inside ONE root invocation (`cli.py:8470`), so its walks share one CLI drain;
- `rmx ingest <FILE>` no longer reaches anything: a file target is refused before a store opens
  (bug-240, `ingest.refuse_file_target`). AC-220 (b)'s file leg is `ingest-gmd`'s, as written.

AC-220 (n)'s scan is what keeps this list honest; the three lines above are what it should find.

## Revision round 10 (2026-11-13): bsd-spec-t2 r4 {#rev-round-10}

Answers [[bsd-spec-t2-r4-15b2f25]] (DIRTY 0B/2S/3M; U1, V2 and V3 closed) with the lead's
rulings. Status is unchanged (`pending`).

rel: derives-from -> [[bsd-spec-t2-r4-15b2f25]]

| finding | change | anchor |
|---|---|---|
| w1 (the dispatcher list missed `flush_queue`, `flush_queue_async` and the CLI in-process sync/watch/warm routes) | Design change: `ingest_gmd_paths` queues on one per-process queue. It is drained at the outermost `d._store_lock` exit (daemon) and at the top-level command wrapper's exit (CLI). The per-route list becomes an informative table. AC-220 (n) runs every route and checks the list is complete; three mutations | [[#r-220c]], [[#reroute-routes]], [[#ac-220]] |
| w2 (the V1 exemption was untested and socket-reachable) | The same-store start is an in-process function call with the parent job object, carrying a single-use exemption; socket keys are ignored. AC-220 (m); mutations "read from args" and "not consumed" | [[#r-220c]], [[#ac-220]] |
| w3 (stale "after the doc op's job has closed") | Now "after the lock is released, before the parent flips to `done`" | [[#r-220c]] |
| w4 (failed vs unconfirmed needed an unnamed `daemon.call` change) | `daemon.call` raises a typed `ReplyTimeout` after the send, subclassing today's timeout; listed in Files; AC-220 (o) | [[#r-220c]], [[#files]], [[#ac-220]] |
| w5 (cold model load inside the bounds) | The fixture pre-warms the model, or uses the sandbox's cached worker, before any bounded call | [[#ac-220]] |

The lead's ruling says the daemon drain runs "after the job record closes". Read literally, that
contradicts V1 (`done` only after the dispatch result). This text kept V1: the drain ran at the
lock exit, and the runner flipped the job to `done` after the drain had written its result. That
was flagged to the lead. **Superseded by rev 11:** the lock-exit drain point was itself wrong
(x1). V1 is kept at the op/job boundary.

## Revision round 11 (2026-11-13): bsd-spec-t2 r5 {#rev-round-11}

Answers [[bsd-spec-t2-r5-e05f3a1]] (DIRTY 0B/2S/2M; W2-W5 closed) with the lead's corrected
rulings. The lead records x1 as its own error in the W1 ruling. Status is unchanged (`pending`).

rel: derives-from -> [[bsd-spec-t2-r5-e05f3a1]]

| finding | change | anchor |
|---|---|---|
| x1 (the lock-exit drain fired at every cooperative yield, on a queue every holder shared) | The queue is per invocation (a `contextvar` opened at the boundary), and `enqueue` outside one raises. The drain runs in `try/finally` at the op/job boundary (OPS handler, `_run_detached_job` and the start runners, the `flush_queue_async` runner thread, the watcher flush iteration), never at a yield or release. `done` comes after the job's own drain. The exemption is armed only after the parent's doc ingest returns. New AC-220 (p) interleaves two ops; mutation "drain on lock release" | [[#r-220c]], [[#reroute-routes]], [[#ac-220]] |
| x2 (no exception-path drain; the result callback skips exceptions) | The CLI drain is a root `ctx.call_on_close`, which runs on every exit and under `CliRunner`. New AC-220 (q): raise-after-enqueue on the CLI and in the daemon; mutation "drain only on success" | [[#r-220c]], [[#ac-220]] |
| x3 ((n)'s scan was unproven and missed non-OPS threads) | Seeds include `Thread(target=…)` and `_bg_pool.submit(…)` sites, following lambdas; rows for the watcher and the async-flush runner; must-fail fixtures (a planted OPS route, and a planted enqueue outside an invocation) | [[#ac-220]] |
| x4 (the CLI same-store leg had no Store, or would open a second one) | The drain reuses the invocation's registered Store, and never opens a second Store on one root in one process. A daemon-only CLI route has an empty queue | [[#r-220c]], [[#files]] |

Also removed: a stale duplicate "library helper" bullet left over from rev 8.

## Revision round 12 (2026-11-13): bsd-spec-t2 r6, lead rulings L63 {#rev-round-12}

Answers [[bsd-spec-t2-r6-9589fa3]] (DIRTY 0B/2S/3M; X1-X3 closed) under the lead's rulings
[[plan-review-2026-11-13#lead]] L63. Status is unchanged (`pending`).

rel: derives-from -> [[bsd-spec-t2-r6-9589fa3]]
rel: derives-from -> [[plan-review-2026-11-13#lead]]

| finding | change (L63) | anchor |
|---|---|---|
| y1 (the named OPS boundary was the connection thread, not the pool worker) | The invocation opens and drains INSIDE the pool-submitted `run` (`daemon.py:3376`); `_handle` opens none. Mutation: opening it in `_handle` | [[#r-220c]], [[#files]], [[#reroute-routes]], [[#ac-220]] |
| y2 ((p) could pass without interleaving) | X's gate sits in its yield window (`_partition_keeping_yield`, between release and re-acquire); Y is a `sync_files` op; Y's reply is asserted to arrive while the gate is closed. Mutation: a global queue | [[#ac-220]] |
| y3 (Store reuse vs 26.2's close-in-finally; the guard counted opens) | The invariant is never two Stores open at once per root. Reuse the Store if it is still open, else open and close its own; 26.2's close stays; the guard counts concurrent opens | [[#r-220c]], [[#ac-220]] |
| y4 (the fallback swallowed the no-invocation raise; the raise only fired with groups) | `NoInvocationError` on every call, groups or not; the fallback re-raises it. AC-220 (r) | [[#r-220c]], [[#ac-220]] |
| y5 (nesting undefined) | Inner invocations are independent and drain their own groups at their own exit. `_run_detached_job` is the one detached-job wrap, which `ingest_path_start` reaches and the `ingest_gmd_start` runner reuses. AC-220 (s) | [[#r-220c]], [[#ac-220]] |

## Revision round 13 (2026-11-14): bsd-spec-t2 r7, lead rulings L64 {#rev-round-13}

Answers [[bsd-spec-t2-r7-41ebe1e]] (DIRTY 0B/1S/2M; Y1-Y5 closed) under the lead's rulings
[[plan-review-2026-11-13#lead]] L64. Status is unchanged (`pending`).

rel: derives-from -> [[bsd-spec-t2-r7-41ebe1e]]
rel: derives-from -> [[plan-review-2026-11-13#lead]]

| finding | change (L64) | anchor |
|---|---|---|
| z1 (every-call `NoInvocationError` with no migration rule) | Keep the every-call check. One explicit `with memory_reroute.invocation():` per direct call site, and never an autouse/conftest fixture. Every affected file (at bug-216 head `b556bf3`, re-grepped at RED) is listed as "wrap only, no assertion change"; eval harnesses wrap at their entry. AC-220 (f) reworded; new (t) guards against implicit invocations, with a must-fail fixture | [[#r-220c]], [[#files]], [[#ac-220]] |
| z2 ((p)'s Y same-store group is refused while X's job runs) | Y's fixture maps to store B | [[#ac-220]] |
| z3 (no carrier for the drain result on an error reply) | The `run` wrap attaches the result to the raised exception; `_handle`'s `except` (`daemon.py:3394-3395`) copies it into the `{"ok": False}` reply as `reroute`; (q) asserts it | [[#ac-220]] |

## Revision round 14 (2026-11-14): bsd-spec-t2 r8, lead ruling L66 {#rev-round-14}

Answers [[bsd-spec-t2-r8-e3cd4c7]] (MEH-only, 0B/0S/2M; Z1-Z3 closed; the approval bar is met)
under the lead's ruling [[plan-review-2026-11-13#lead]] L66. By that ruling there is no further
ch-bsd round: the lead sets `approved` on this fold. Status is unchanged here (`pending`).

rel: derives-from -> [[bsd-spec-t2-r8-e3cd4c7]]
rel: derives-from -> [[plan-review-2026-11-13#lead]]

| finding | change (L66) | anchor |
|---|---|---|
| M1 (the `rmx watch` flush runs on the Debouncer thread; `_safe_fire` swallows errors) | `run_watcher`'s flush opens and drains an invocation unconditionally on every flush. "If long-lived" and the root-drain claim are dropped from the routes table. `_safe_fire` re-raises `NoInvocationError`. AC-220 (u) with two mutations; `watch.py` in Files | [[#r-220c]], [[#reroute-routes]], [[#ac-220]], [[#files]] |
| M2 ((t)'s "afterwards" check cannot fail on a generator fixture) | (t) is a fixture-less test asserting `memory_reroute.current() is None` (autouse fixtures apply to it), plus a `pytester` must-fail case with a planted `with invocation(): yield` autouse fixture. The AST leg is dropped | [[#ac-220]] |

## Approval (2026-11-14, d9co) {#approval-2026-11-14}

| decision | basis | status |
|---|---|---|
| The spec-wave revisions in this file are approved by the lead on the user's pattern (d9co) after ch-bsd bsd-spec-t2 r8 MEH-only (0B/0S/2M), folded at `8ea3230` per L66 with no further round | [[bsd-spec-t2-r8-e3cd4c7]] (over `spec-wave-t2` up to `e3cd4c7`; r1-r7 in the same ledger) | `metadata.status` stays `pending`, which means approved to build within the records above |

rel: derives-from -> [[bsd-spec-t2-r8-e3cd4c7]]

## Freshness folds (2026-11-15) {#fresh-folds}

What moved under this spec between its base (`1cf3b9f`) and `master` `b2f74b0` (0.84.0), and what
[[plan-review-fable-2026-11-14-memory]] asked of it. Each item names the AC that receives it. An
item marked **proposed** states a rule that no ruling or decision records yet. Those are listed
for the lead in [[plan-26-memory-organisation#rev-note-fresh-proposals]] and are not decided
([[plan-of-plans#decisions]]). **Amended 2026-11-27: they are decided.** P2 (R-220f), P3, P4, P5,
P6 and P10 are rules, at the recommendations (L138). P1 is Q40 = a (L162). P9 is Q113 = a
([[#parts]]). Every "proposed" below reads as a rule. M2's probe is still unrun, so part 2's RED
still waits on it ([[#fresh-rel]]). No test was run for this section, and no `src/` or test file was
edited.

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]
rel: derives-from -> [[plan-review-fable-2026-11-14-queue]]
rel: depends-on -> [[plan-of-plans#freeze]]
rel: depends-on -> [[orchestration#pop-truth]]

### Markdown is GMD-routed on every ingest (bug-241, 0.84.0) {#fresh-routing}

At the spec's base, `ingest_path` reached `ingest_gmd_paths` only through `_ingest_tree`, which
runs only when no tldr cache answers. Since `b11e5e5`, `ingest.py::_ingest_markdown_gmd`
(`:1457`) is the one routing, and both `_ingest_tree` (`:1426`) and `_ingest_path_inner`
(`:528`) call it. Three consequences for this task:

- **The every-call check reaches more callers.** `rmx ingest`, `tldr-warm`, `graphify-warm`,
  `rmx reingest` and the `ingest_path` / `ingest_path_start` ops now reach `ingest_gmd_paths`
  on any tree that holds markdown, the live refmatrix tree included. The wrap-only list grows
  ([[#fresh-callers]]).
- **The fallback is already loud.** It is `_ingest_markdown_gmd`'s `except Exception`
  (`ingest.py:1518-1540`). Since L112 it prints, adds the files it covered to
  `s.gmd_pass_failures`, and the op returns `gmd_pass_failed` / `gmd_pass_error`. The CLI then
  prints one `Error:` line and exits 1, and an `ingest_path_start` job ends `error`
  (`ingest.gmd_pass_failure_message`, L114). What rev 9 (u2) still changes in it:
  - memdir files are skipped through `memdir_of` and are not registered as plain docs;
  - they are not counted in `gmd_pass_failed`: they were rerouted, not failed;
  - the groups collected before the raise are kept;
  - `NoInvocationError` is re-raised before the fallback runs.

  AC-220 (i)'s fallback leg and (r)'s second leg are read against this function.
- **A twin has two shapes.** Before 0.84.0 a tree with a tldr cache registered markdown as a plain
  doc row named by its relative path. A GMD doc walk names the row by the doc id. The
  `--as-memory` doc drop that R-220c cites matches the id AND the path
  (`ingest_gmd.py:1468-1496`), so it misses the first shape. R-220c's own words are "a `kind=doc`
  row at a rerouted path", so the twin purge is keyed on the path alone, in both its forms. AC-220
  (e)'s seed plants both shapes.

### A deferred bridge has bridged nothing (memory review s7) {#fresh-deferred}

Since bug-212 r6 (ruling L98, merged `cc061f4`), `_sync_memory_dir` returns
`deferred = {job, reason}` with `error` unset and no stats when another ingest job still holds
the single-active slot after `RMX_BRIDGE_WAIT_S` (120 s) (`cli.py::_bridge_wait_for_active_job`,
`:11186`). The word appeared in no T2 spec.

- **AC-5 receives it.** An `--apply` whose bridge is deferred prints
  `bridge: DEFERRED behind ingest job <id>` with the reason. Its result carries `deferred` and no
  refresh counts, never zeros. The moves, the index and the marker stand.
- **AC-8 keeps it visible.** `--check` then exits non-zero through `refresh_pending` until a
  bridge has run.
- **Test (RED at base: there is no verb).** An apply while a held ingest job runs on the resolved
  store, with `RMX_BRIDGE_WAIT_S` set low: the deferred line, no counts, `--check` non-zero.
  After the job ends, one `rmx ingest-gmd --as-memory <memdir>`: `--check` exits 0 and the
  counts equal the preview's.
- **Mutation.** Reading `deferred` as success (zero counts printed) turns the test RED.
- **Proposed: the exit status.** L98 ruled that a deferral is not a failure. By that precedent
  the apply's exit follows its other rules (0, or 3 in a tracked dir), and the DEFERRED line and
  the non-zero `--check` carry the news. The alternative is an exit code of its own.

26.8 and plan-27 read a deferred bridge as "not proven" and re-run it
([[task-26.8-refmatrix-live-rollout#fresh-deferred]]).

### The checked opener can refuse (memory review s8) {#fresh-refusal}

`_store_rw()` (`cli.py:245`) refuses a git-tracked catalog with a `ClickException` since
bug-212 (`store.refuse_tracked_catalog_open`; rulings L72 and L82). R-220c's CLI drain calls it
in the close callback when the invocation's Store is already closed.

- A refusal there is `rerouted_failed` for that group, with the refusal text as the reason. The
  drain goes on to the next group and sets the exit as for any `rerouted_failed`. It never
  leaves the close callback as a second error.
- **AC-220 (q), CLI leg, gains the case.** The CLI's own store has a git-tracked catalog and no
  daemon, and a walk enqueued a same-store group. Expected: `rerouted_failed: 1` naming the
  refusal, the group's files in no store, and the catalog file's mtime unchanged.
- **Mutation.** Letting the `ClickException` out of the callback loses the count and turns the
  case RED.
- The reason printed is whatever `refuse_tracked_catalog_open` says at the build base. Its
  per-caller remedy is bug-232's, which 29.3 slice f owns ([[task-29.3-converge-shapes#slice-f]]).
- The organise verb's own bridge meets the same refusal through `_sync_memory_dir`, as `error`.
  AC-9 holds unchanged.

### The twin purge must not lose `rel:` edges (memory review s10; proposed) {#fresh-rel}

- **What is true at `b2f74b0`.** bug-216 R6 binds a bare `[[id]]` target doc-first
  (`ingest_gmd.py::_resolve_target_eid`, `:490-523`: `doc`, then `memory`, then `concept`). In
  a store that holds a twin, a `rel:` edge written to a memory id points at the twin.
  `purge_entity` removes the twin's links on both sides, and nothing re-pends them
  (`store.py:6860` clears pending rows by source only). The citing docs are unchanged, so the
  hash gate skips them. The edge is not written again until a forced reingest clears the hashes.
- **R-220f (proposed).** The twin purge loses no `rel:` edge. After the walk and the rerouted
  group's bridge, each edge that pointed at the twin is one of two things:
  - an edge to the `kind=memory` row, when that row is in the walking partition;
  - a `pending_refs` row with the same source, linkage and target name, when it is not, or not
    yet.

  The result counts both (`rerouted_rel_rebound`, `rerouted_rel_pending`). The mechanism is the
  implementer's: re-pend from the edge's evidence before the purge, or clear the citers' content
  hash so the walk re-processes them. {#r-220f}
- **AC-220 (e), (g) and (c) gain a leg.** The seeded store holds a project doc with
  `rel: related-to -> [[<memory id>]]` bound to the twin.
  - (e), same store: after the walk and the memory job, the edge's target is the memory row.
  - (g) and (c), cross-store and no-store: one pending row, and no edge to a dead id.
- **Mutation.** A purge with no re-pend drops the edge count, and the leg goes RED.
- **Open, and why it is proposed.** L106 ordered one probe first: does a project doc's `rel:` to
  a memory id bind across partitions (memory D3,
  [[plan-review-fable-2026-11-14-memory#memory-d3]])? No record of the probe exists on
  `master`. refmatrix's own store keeps memory in the project partition
  ([[plan-review-2026-11-13#d-q1]], Q9), so the same-partition leg is the live case here. "Stays
  pending" for the other leg is the conservative reading, and the probe confirms or changes it.
  This task's RED waits for the probe's report.

### `rmx_memory_organise` and the MCP `project` argument (memory review s11) {#fresh-project}

25.1 R10 shipped in 0.83.0 (bug-181). On an MCP call `root` wins, `project` resolves a registered
store or raises `VerbUnknownProjectError`, and neither falls back to the cwd
(`mcp.py::_resolve_root`, `:63`). AC-1 says the organise verb's store is the memdir's.

- **Rule.** On `rmx_memory_organise`, an explicit `root` or `project` is the caller's statement
  of the target store. When it names a store other than the one the memdir resolves to, the
  tool returns a `VerbArgsError` that names both, and nothing runs. With neither given, the
  transport's cwd fallback is ignored, as on the CLI.
- **AC-1 test (f), RED at base.** `project=A` with B's memdir: `isError`, both roots named, no
  row and no file change anywhere. `project=B`: the same result as (a).
- **Mutation.** Ignoring an explicit `project` turns (f) RED.
- **AC-8, the save-state line.** Since bug-212 r5 (ruling L95) a save-state whose promote or
  bridge failed raises `SaveStateIncompleteError` after the handoff is written. The CLI renders
  what was written, prints the error and exits 1 (`cli.py:14124-14132`). The one-line
  `organise --check` summary prints on that path too: it reports files on disk, which the failed
  bridge did not change. Test: a save-state whose bridge fails still prints the line. Mutation:
  printing it only on the success path.

### The resolver's candidate set (memory review s21; part proposed) {#fresh-candidates}

- **What is true at `b2f74b0`.** `_root_from_projects_slug` matches the slug against
  `discovery.discover_roots()` (`discovery.py:115`): the launchd-supervised roots, the registry
  cache, the global store, and the caller's own root (`_cwd_root`: `REFMATRIX_ROOT`, else the
  nearest `.refmatrix/` above the cwd). So AC-1's "never from the cwd" was false as written. A
  store that is neither supervised nor registered resolves only when the caller stands in it.
- **It is live.** On 2026-11-15 there are 8 supervised labels and 3 registry roots. Two fleet
  stores are in neither set: `bdep/cat-herder` and `bdep/thiquet`. From a refmatrix session
  their memdirs resolve to `no store`, and the bridge is skipped with no error.
- **Stated now, in AC-1.** The candidate set, and that the cwd never overrides a slug match.
- **Proposed rule.** The cwd's own root is not a candidate. When the slug matches no supervised
  or registered root and the cwd's root would match it, the verb exits 2 and names the root and
  the fix: `rmx daemon start` in that root, which registers it.
  - Test (g), RED at base: an unregistered store with the verb run from inside it exits 2 with
    the fix. Run from outside, it reports `no store`.
  - Mutation: counting the cwd root as a candidate turns the inside run into a silent success.
- **Who catches the outside case.** plan-27 does, before any apply. 27.1 AC-6 lists a
  disagreement between this resolver and the computed mapping as an anomaly, and 27.4 starts the
  store's daemon before that dir's preview ([[task-27.4-quiet-dir-migrations#fresh-daemon-first]]).
- R-220c's non-raising variant uses the same set. An unregistered store B is
  `rerouted_no_store` there: counted, named, ingested nowhere.

### One transport classifier (memory review s5; part proposed) {#fresh-classifier}

`verbs.classify_transport_error` (`verbs.py:239`) is documented as the one place a `daemon.call`
exception becomes words and a type. 29.3 slice d makes the typed classifier the only route gate,
and slice e puts an explicit `timeout` and `retries` on every daemon call
([[task-29.3-converge-shapes#slice-d]], [[task-29.3-converge-shapes#slice-e]]).

- `daemon.call` raises `ReplyTimeout` (rev 10, w4). That is a transport fact: `call` already
  tracks whether the request was sent (`daemon.py:634-683`, `sent`).
- R-220c's cross-store helper classifies nothing itself. It calls
  `classify_transport_error(..., write=True)` and maps the result: absent to `rerouted_failed`
  with the `rmx daemon start` remedy, "not confirmed" to `rerouted_unconfirmed`, anything else
  to `rerouted_failed`.
- **Proposed detail.** The classifier says "not confirmed" only for a `ReplyTimeout`. Today it
  says it for every timeout under `write=True`, a connect timeout included, where nothing was
  sent. The change makes its words true for its existing write callers as well.
- AC-220 (o) is unchanged. (k)'s legs assert the counter and the classifier's words.

### A detached job with failed groups (proposed) {#fresh-job-error}

L114 made `_run_detached_job` end a job `error` when its body returned but did not do what was
asked (`daemon.py:3929`, the `failure=` hook), with one wording on the CLI and on the job. Rev 9
(v1) says a job reads `done` after its drain, whatever the drain found.

- **Proposed.** A job whose drain holds `rerouted_failed` or `rerouted_unconfirmed` groups ends
  `error`, with the sentence the CLI prints, and keeps its result and reroute counts beside it.
  A drain with only `rerouted_to_memory`, `rerouted_no_store` or `rerouted_held` ends `done`.
  That is the CLI's rule (non-zero exit on those two counts) applied to the job.
- AC-220 (a)'s `--detach` leg is unaffected. (g2)'s daemon-up route would read `error`.

### This task's release flips four derive verdicts (proposed user gate) {#fresh-derive}

- **Fact.** This task edits `ingest.py` and `ingest_gmd.py`. `_DERIVE_PASS_MODULES`
  (`store.py:889`) hashes those two files, as raw bytes, for the passes `ingest`, `semantic`,
  `gmd` and `sessions`. Once the release that carries this task is deployed, every store in the
  fleet reads `behind_code` for those passes, in `rmx daemon status` and in the hub, until it is
  re-derived with `rmx reingest --force`.
- **Cost.** refmatrix's forced reingest took 63 minutes on 0.84.0 (bug-252).
- **Why it is partly real work.** For a store that holds twins, the forced reingest is also what
  purges them and re-processes their citers. For a store that holds none it changes nothing in
  the graph.
- **What does not avoid it.** 29.2's normalised-AST hash (plan-29 D4, option c): these are code
  changes.
- **The procedure.** [[orchestration#release]] step 4 gives a release that flips a derive its
  own user go. No T2 spec named this one.
- **Proposed.** The lead puts to the user how the fleet is brought current, as a decision that
  changes stores on disk. The options are in
  [[plan-26-memory-organisation#rev-note-fresh-proposals]]. Until it is decided, 26.8 AC-0
  records each store's derive status before the deploy and 26.8 AC-1 names the flip
  ([[task-26.8-refmatrix-live-rollout#fresh-derive]]).
- **Decided (amended 2026-11-27; Q40 = a, L162).** One forced reingest per store, after 31.1,
  31.6 and this task have all landed: refmatrix's at 26.8
  ([[task-26.8-refmatrix-live-rollout#ac-5b]]), each other store's in its plan-27 window. Part 2
  ([[#parts]]) carries the reroute's derive-pass edits and lands before that reingest.

No other T2 task edits a derive-pass module: 26.6's R3 residual and 26.7 touch `daemon.py`,
`memory_index.py`, `handoff.py` and the CLI; 26.9 adds `bsd_fold.py`; 27.0 touches
`memory_organise.py`, `verbs.py` and the CLI.

### The wrap-only list, re-run (2026-11-15) {#fresh-callers}

- **Method.** A syntax-tree walk over `tests/`, `eval/` and `scripts/` for calls named
  `ingest_gmd_paths` with no literal `as_memory=True`, and for calls named `_op_ingest_gmd`,
  `_op_ingest_gmd_start`, `_op_ingest_path`, `_op_ingest_path_start`, `_op_sync_files`,
  `_op_sync_since`, `_op_flush_queue`, `_op_flush_queue_async`, `ingest_path`, `_ingest_tree`,
  `_ingest_markdown_gmd`, `_sync_paths`, `sync_files`, `sync_since` and `flush_queue`.
- **Check of the method.** Run at `b556bf3` it gives every file in [[#files]], and two more
  that the list rightly leaves out, because their trees hold no markdown and so never reach
  `ingest_gmd_paths`: `tests/test_ingest_pseudo.py` and `tests/test_ingest_sql.py`.
- **New at `b2f74b0`, five files.** Each joins the list as wrap only:
  - `tests/test_bug216_remedy_r1.py` (flagless `ingest_gmd_paths`, a direct `_op_*` call,
    `ingest_path`, and the sync functions);
  - `tests/test_bug216_remedy_r2.py` (`ingest_path` and a sync function);
  - `tests/test_bug216_remedy_r3.py` (flagless `ingest_gmd_paths`);
  - `tests/test_bug241_r2_l112.py` and `tests/test_bug241_r3_l114.py` (`ingest_path`).
- **What the walk cannot see.** `tests/test_bug212_r1_remedy.py` calls `sync.sync_since` and
  `sync.sync_files` from a child script held in a string (`:424`, `:426`). It is checked by
  hand at RED.
- **`scripts/` and `eval/`.** No new direct caller. `scripts/check-gmd-parity.py` names
  `ingest_gmd_paths` only with `as_memory=True`.
- The rule of [[#files]] stands: the walk is re-run at this task's RED, and a new direct caller
  joins the list.

### A non-GMD file in a memdir, on the sync route (proposed) {#fresh-sync-plain}

Found while re-reading `sync.py`; it is a gap in the spec as approved, not something that moved.

- R-220b classifies inside `collect_gmd_files` and `ingest_gmd_paths`. `sync.py::_sync_one`
  (`:235-284`) sends a file there only when it is `.gmd`, or `.md` with `gmd:` frontmatter
  (`:269-273`). Any other `.md` takes the plain branch and is upserted as `kind=doc`
  (`:275-284`), without ever reaching the classifier.
- So a memory-dir file with no GMD frontmatter, reached by a sync walk, still lands as a doc
  row. Memdirs hold such files (27.5 counts 6 in cliquedb's). The walk reaches a memdir only
  when it sits outside every dot-dir, which is AC-220 (i)'s fixture shape and is rare live.
- **Proposed.** `_sync_one` asks `memdir_of` before its GMD test. A memdir file never takes the
  plain branch: it joins the rerouted group, and the bridge then skips and names it as non-GMD,
  as it does today. AC-220 (i) gains one non-GMD file and asserts 0 `kind=doc` rows for it.

### AC-220's bounds after 29.4 {#fresh-bounds}

29.4 R3 ([[task-29.4-suite-health#r3]]) is built before this task. Under it a test asserts no
upper bound on elapsed time, and a wall-clock census fails a new one. AC-220's bounds are read
this way:

- **Call timeouts and job deadlines are hang guards (class A).** They are arguments passed to
  the call or the wait, and the test asserts the outcome. They are not `elapsed < N`
  assertions. The spec's 10 s, 30 s and 20 s are upper limits on those guards.
- **"A returns while B is gated" is an ordering check (class C).** (k)'s B-up leg and (p)
  already assert that the reply arrived while the gate was closed. No clock is read.
- **The "waits on B" mutation fails on the ordering check.** If A waits, the gate's own deadline
  frees B, A then returns, and "A's reply arrived while the gate was closed" is false. It does
  not have to time out, and it never deadlocks.
- **(k)'s slow-reply leg controls its side of the budget.** The test holds B's reply until A's
  dispatch has given up, so the 2 s budget decides nothing by chance.
- **Daemons the tests own are registered with the reaper.** A fixture that owns a daemon,
  (k)'s in-process B included, registers it (`rmx_sandbox.register_spawn`) and has no kill
  logic of its own. A daemon still serving at session end fails the run
  ([[task-29.4-suite-health#r4]]).
- **Roots.** Throwaway roots come from `rmx_sandbox.short_root`
  ([[task-29.4-suite-health#r5]]). A new `mkdtemp(dir="/tmp")` fails the tmp-root census.
- **Tier.** Both new test files spawn daemons, and (t) uses `pytester`, so `tier_of` puts them
  in `daemon` with no edit to `tests/tiering.py` ([[task-29.4-suite-health#r1]]).

### What plan-29 changes for this task {#fresh-plan29}

plan-29 runs first (ruling L104; [[plan-of-plans#freeze]]), so this task's base holds 29.4,
29.5, 29.2, 29.3 and 29.6. What moves:

| plan-29 | what it changes here | where |
|---|---|---|
| 29.5 split ([[task-29.5-split-giant-modules#r2]]) | "Modify `cli.py`" in [[#files]] becomes four files: `cli/memory_cmds.py` (the `memory organise` command), `cli/ingest_cmds.py` (`ingest-gmd`, prestage, the sync and warm routes), `cli/session_cmds.py` (the save-state check line) and `cli/__init__.py` (the root `main`, `_store`, `_store_rw`). `daemon.py` and `ingest.py` are not split | [[#files]] |
| 29.5 phase 0b ([[task-29.5-split-giant-modules#r2b]]) | `_root_from_projects_slug` moves to a library module and stays bound in `cli`. `memory_organise.py` and `memory_reroute.py` import it from there | AC-1, R-220c |
| 29.5 and 29.3 slice h ([[task-29.3-converge-shapes#slice-h]]) | `_sync_memory_dir` leaves the CLI for the engine and takes its root from a write context. AC-1's "`_sync_memory_dir(memdir, root=)`" becomes "the context carries the memdir's resolved root", and its mutation becomes "the context built from the cwd's root". The layering census then has an empty allow list, so neither new module may import `refmatrix.cli`. The CLI hands in the same-store leg, as R-220c already says | AC-1, R-220c |
| 29.2 ([[task-29.2-mypy-gate#r5]]) | A write method that a command or a verb reaches through `_store(write=True)` joins the writer Protocol, with its proxy method and its daemon op. The gate holds `verbs.py` and `handoff.py` at zero errors | [[#files]] |
| 29.3 slice a ([[task-29.3-converge-shapes#slice-a]]) | AC-4's and AC-7's git calls (`ls-files`, `mv`, `restore`) go through `gitrun.run_git`. A raw spawn fails the census | AC-4, AC-7 |
| 29.3 slice c ([[task-29.3-converge-shapes#slice-c]]) | Every new broad handler in the two new modules is surfaced, or justified in the gate's form | R-220c |
| 29.3 slices d, e, f, g | [[#fresh-classifier]]; explicit `timeout` and `retries` on the cross-store call (rev 8 already has `retries=0`); [[#fresh-refusal]]; a new op takes its partition default from the one function | R-220c |
| 29.4 | [[#fresh-bounds]]; the verify set runs on the lane slots, group B (`scripts/lane-local.sh` or `lane-mini.sh`; `#test-discipline` rule 9, L275, L285), and a release's one full suite on `rmxtest7` (L286). Amended 2026-11-27 (L301); it read "through `scripts/ptest.sh`" | AC-220, test strategy |
| 29.6 ([[task-29.6-citation-and-pin-repoint#r3]]) | Every `file.py:N` here is rewritten to `file.py::symbol`. "Wrap `run` at `daemon.py:3376`" is a named location-bound requirement there: it holds at `b2f74b0`, and its owner re-reads it after 29.2 and 29.3 | [[#files]], R-220c |

{#fresh-plan29-table}

### What plan-31 changes for this task {#fresh-plan31}

plan-31's task specs are in flight on other branches. This is read from the plan
([[plan-31-pre-mod-loose-ends]]) only.

- **31.6, one wikilink resolver ([[plan-31-pre-mod-loose-ends#t6]]).** [[#fresh-rel]]'s rebind
  leg depends on how a bare id binds. AC-220 (e) names the resolver by role, not by line, and
  is re-read once 31.6 says which forms are legal. 31.6 also edits `ingest_gmd.py`, so it flips
  the `gmd` verdict as this task does ([[#fresh-derive]]).
- **31.2, purge and learned evidence ([[plan-31-pre-mod-loose-ends#t2]]).** It changes what
  `purge_path` and `purge_entity` do with protected learned rows, in `store_removal.py` after
  29.5. A twin can be protected or carry learned rows. AC-220 (c), (e) and (g) say "0 twins":
  that holds only if 31.2's rule lets the twin go, with its learned rows moved to the memory row
  or removed through the audited path with a manifest (plan-31 D14's shape,
  [[plan-of-plans#decisions]]). Whichever of the two tasks is built second states the case.
- **31.1, a non-string frontmatter id ([[plan-31-pre-mod-loose-ends#t1]]).** After it, a
  list-valued `id:` no longer makes `ingest_gmd_paths` raise. AC-220 (i)'s fault is a registered
  test-side patch, so it is unaffected, provided RED does not pick that input as its real one.
  AC-2's `unplaceable` list then also names a file whose frontmatter is refused at parse time.

## Revision note (2026-11-15, freshness) {#rev-note-fresh}

This revision makes the approved spec ready to merge to `master`. It was approved on 2026-11-14
on branch `spec-wave-t2` (`0fd8a2f`) and never merged. Every file, function, line, test name and
sha it cites was re-read at `master` `b2f74b0` (the code under the merge of `spec-wave-t2` with
`master`). The T2 findings of the two 2026-11-14 reviews are folded. The plan-wide tables, the
plan-29 and plan-31 summary and the proposals are in
[[plan-26-memory-organisation#rev-note-fresh]]. Status is unchanged (`pending`).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]
rel: derives-from -> [[plan-review-fable-2026-11-14-queue]]
rel: depends-on -> [[orchestration#planning]]

### What was folded {#rev-note-fresh-fold}

| source | change | where |
|---|---|---|
| memory review s7 | A deferred bridge is reported, carries no counts and keeps `--check` non-zero; the exit status is proposed | AC-5, AC-8, [[#fresh-deferred]] |
| memory review s8 | A refusal of `_store_rw()` in the drain is `rerouted_failed`; a (q) case | R-220c, AC-220 (q), [[#fresh-refusal]] |
| memory review s10, memory D3 | The twin is keyed on the path; R-220f and its AC legs are proposed and wait for L106's probe | R-220c, AC-220 (e), [[#fresh-rel]] |
| memory review s11 | An explicit MCP `project` or `root` that disagrees with the memdir's store is a `VerbArgsError`; the save-state check line prints on the incomplete path | AC-1 (f), AC-8, [[#fresh-project]] |
| memory review s21 | AC-1 states the candidate set; excluding the cwd's root is proposed | AC-1, [[#fresh-candidates]] |
| memory review s5, p29-3 | One classifier; `run_git` | R-220c, [[#fresh-classifier]], [[#fresh-plan29]] |
| memory review p29-5, p29-4 | The library home of the two private calls; the reaper and the bounds | [[#fresh-plan29]], [[#fresh-bounds]] |
| memory review gap (bug-240) | A file target of `rmx ingest` is refused since 0.84.0; no route to add | [[#reroute-routes-reread]] |
| memory review n1 | Q8 is closed: Q8 = a | [[#q8-b]] |
| queue review p29-3 | Each re-pointed cite carries its symbol, and 29.6 rewrites them once | [[#fresh-plan29]] |
| 0.84.0 (bug-241, L112, L114) | The fallback's new home and what is left to change in it; two twin shapes; the job `error` precedent (proposed) | [[#fresh-routing]], [[#fresh-job-error]] |
| [[orchestration#release]] step 4 | The derive flip is named; its user gate is proposed | [[#fresh-derive]] |

{#rev-note-fresh-fold-table}

### What was re-read, and what moved {#rev-note-fresh-cites}

Everything not listed was re-read and holds: every sha (33 checked, all reachable from
`b2f74b0`), `daemon.py:3376`, `daemon.py:3095`, `daemon.py:3575-3579`, every test file named in
[[#files]], the three eval harnesses, and the `memory_layout` and `memory_index` names. The
revision tables of rounds 1 to 14 are history and keep their cites.

| cited | at `b2f74b0` |
|---|---|
| `cli.py:113` (`_root_from_projects_slug`) | `cli.py:161` |
| `cli.py:859` (`main`) | `cli.py:953` |
| `cli.py:10729` (26.2's finally-close) | `cli.py::_ingest_gmd_sync`, `:11013-11023` |
| `cli.py:8763-8808` (`_sync_in_process`) | `cli.py:9000-9062` |
| `cli.py:510-525` (`cli._ingest`) | `cli.py:587-619` |
| `handoff.py:435` (the bridge call) | `handoff.py:670`, in `finalize_save_state` (`:636`) |
| `handoff.py` ~`:428-483` (`compose_save_state`) | `:539-633`; the `write_text` at `:608`, the marker guard at `:567` |
| `ingest.py:1356-1368` and `:1354` (the fallback, in `_ingest_tree`) | `ingest.py::_ingest_markdown_gmd`, `:1457`; the call at `:1515`, the handler at `:1518-1540` |
| `ingest_gmd.py:1376` (the doc drop) | `ingest_gmd.py:1468-1496`; it now matches the id and the path |
| `daemon.py:3536` (`rmxd-async-flush`) | `daemon.py:3542` |
| `daemon.py:3790` / `:3805` (the `as_memory` gates) | `daemon.py:3798` / `:3813` |
| `daemon.py:3858` (`ingest_gmd_start`) | `daemon.py::_op_ingest_gmd_start`, `:3889` (`:3858` is `_op_ingest_gmd`) |
| `daemon.py:3950` (the `ingest_path_start` submit) | `daemon.py:3976` |
| `daemon.py:3394-3395` (`_handle`'s `except`) | `daemon.py:3394-3396` |
| `sync.py:308` (`_sync_paths`) | `sync.py:287`; its `ingest_gmd_paths` call at `:372` |
| `watch.py:155-158`, `:127-131` | `watch.py:161-164`, `:133-137` |
| "rebase on task 3.7"; "bug-216 may move again before it merges" | both merged: `91ddbe0`, `7aed8df` |
| "`mcp.py`, if its tool table is not generated" | it is generated from `verbs.VERBS`; no edit |
| "the generated CLI-tree doc, if there is one" | `docs/ARCHITECTURE.md`, by `scripts/gen-cli-tree.py`, gated by `tests/test_docs_generated.py` |
| `RMX_INGEST_YIELD_EVERY=1` in AC-220 (p) | the default since 0.84.0 (`ingest.gmd_doc_yield_every`) |
| the wrap-only list "at `b556bf3`" | five more files at `b2f74b0` ([[#fresh-callers]]) |
| `[[CLAUDE#no-silent-failures]]` | `[[claude#no-silent-failures]]`: the ingester binds the exact id (bug-251) |
| code spans of the mock registry, the contra-a report, the bug registry, ADR-0005's anchors and the r8 report | links |

{#rev-note-fresh-cites-table}
