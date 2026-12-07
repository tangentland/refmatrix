---
gmd: "0.1"
id: plan-26-memory-organisation
title: "Plan 26: the curated memory dir is organised by type in folders; topic comes from derived subjects"
tags: [plan, memory, memory-dir, save-state, recall-state, bridge, compile, subjects, memory-index]
metadata:
  node_type: plan
  status: in-progress
  created: 2026-11-08
  updated: 2026-11-27
---

# Plan 26: memory-layer organisation {#root}

**Date:** 2026-11-08. Revised 2026-11-09, rounds 1 ([[#rev-round-1]]), 2 ([[#rev-round-2]]), 3
([[#rev-round-3]]), 4 ([[#rev-round-4]]) and 5 ([[#rev-round-5]]).
**Status:** Approved (2026-11-09, [[#approval]]). ch-bsd r5 (0B/1S/6M) folded; the r6-lite
confirm closed r5 s1, m2 and m6 (MEH-only, 0B/0S/2M), and its n1/n2 ride in 26.2. Next is
implementation, starting with 26.0.
**Location:** `workflow/plans/plan-26-memory-organisation.md`. This file stays here; its stage is
`metadata.status`.
**Sequencing:** task 3.7 → plan-26 (this plan) → plan-25 (the cliquedb bugs) → plan-24 (the mod).
Set by the user on 2026-11-08 (plan-of-plans `#override-2026-11-08b`). Amended 2026-11-13 by
D-Q2 (25.1 rev 7 ships ahead of 26.7) and the queue in [[plan-review-2026-11-13#queue]]; see
[[#rev-round-6]]. **As of 2026-11-15** the order is the pre-mod freeze's
([[plan-of-plans#freeze]]): plan-29, plan-30 and plan-31 come first, and the rest of this plan
(26.5 → 26.7 → 26.6 R3 → 26.8 → 26.9 ∥ plan-27) is item 5. 26.0-26.4 and 26.6 shipped in 0.82.0.
See [[#rev-note-fresh]].
**Amended 2026-11-27 (spec alignment):** the freshness revision is merged, its proposals are
decided, and 26.5 is built in two parts. See [[#amended-2026-11-27]].
**Successor:** [[plan-27-memory-fleet-rollout]] applies the deployed result to every other
project's memory dir.
**Builds approved work:** tasks 26.6 and 26.7 BUILD the approved plan-19 tasks 19.4 and 19.3.
They do not re-specify them ([[#plan-19]]).

rel: depends-on -> [[constitution]]
rel: implements -> [[tdd-governance]]
rel: derives-from -> [[refmatrix/adr-0002-subject-memory-container]]
rel: realizes -> [[task-19.3-subject-tiered-index]]
rel: realizes -> [[task-19.4-keep-derived-layers-current]]
rel: depends-on -> [[task-23.0-test-sandbox]]
rel: related-to -> [[task-22.1a-provenance-free-classes]]
rel: reinforces -> [[feedback_decay_never_loses_knowledge]]
rel: reinforces -> [[feedback_verify_memory_by_recall_not_get]]
rel: reinforces -> [[feedback_reuse_shared_stoplist]]
rel: reinforces -> [[feedback_go_no_go_ranges_not_predrop]]
rel: reinforces -> [[feedback_converge_repeated_shapes]]
rel: derives-from -> [[bsd-plan26-27-spec-review-r1-96feccd]]
rel: derives-from -> [[bsd-plan26-27-spec-review-r2-8af766a]]
rel: derives-from -> [[bsd-plan26-27-spec-review-r3-696c3cb]]
rel: derives-from -> [[bsd-plan26-27-spec-review-r4-f89e640]]
rel: derives-from -> [[bsd-plan26-27-spec-review-r5-3ded49e]]
rel: related-to -> [[plan-25-cliquedb-field-report]]
rel: motivates -> [[plan-27-memory-fleet-rollout]]
rel: specifies -> [[task-26.0-adr-memory-dir-layout]]
rel: specifies -> [[task-26.1-layout-module-and-index-walk]]
rel: specifies -> [[task-26.2-bridge-move-safety]]
rel: specifies -> [[task-26.3-savestate-subfolder]]
rel: specifies -> [[task-26.4-savestate-mtype-normalisation]]
rel: specifies -> [[task-26.5-memory-organise-verb]]
rel: specifies -> [[task-26.6-compile-subject-hygiene]]
rel: specifies -> [[task-26.7-memory-index-by-subject]]
rel: specifies -> [[task-26.8-refmatrix-live-rollout]]
rel: specifies -> [[task-26.9-impression-patterns]]
rel: specifies -> [[task-26.10-feedback-class-map]]

**Amended 2026-11-27 (spec alignment).** The held freshness revision (`spec-t2-fresh`
`3a4d4309`) is merged (L138, L301), and align-r11-13 read the row-11 specs against `master`
`34607998`. The lead ruled in L301 and the user answered Q112 to Q115. For this plan:
- **The proposals of [[#rev-note-fresh-proposals]] are decided.** P2, P3, P4, P5, P6, P8 and P10
  at the recommendations (L138). P1 is Q40 = a (L162): one forced reingest per store after 31.1,
  31.6 and 26.5, refmatrix's at 26.8. P9 is Q113 = a. P7 (26.9's ledger fold) is ruled at
  26.9's entry rewrite (L301). "None of these is decided" there is history.
- **26.5 is built in two parts** (Q113 = a; it amends L37): the verb with bug-208 and bug-213
  first, the bug-220 reroute second, landing before 26.8's forced reingest
  ([[task-26.5-memory-organise-verb#parts]]). The order is 26.5 part 1 → 26.7 → the 26.6 R3
  residual → 26.8, with 26.5 part 2 released before 26.8's AC-5b.
- **ADR-0005 is Accepted** (P8; [[refmatrix/adr-0005-memory-dir-layout#amend-2026-11-27]]).
- **26.7** takes ADR 0007's index rule as four delta rows and keeps the cap at 24,000; I1.h
  lowers it (Q112 = a; [[task-26.7-memory-index-by-subject#adr-0007-delta]]).
- **26.8** gains the forced-reingest criterion and one approval for three texts (Q40, Q115 = a;
  [[task-26.8-refmatrix-live-rollout#ac-5b]], [[task-26.8-refmatrix-live-rollout#ac-8-three]]).
- **bug-202's two rows** are decided at 27.5, which store owns them first (Q114 = a;
  [[task-26.5-memory-organise-verb#bug202-amended]]).
- **The runner** for a verify set is a lane slot, group B, and a release's full suite runs on
  `rmxtest7` (`#test-discipline` rule 9, L275, L285, L286). [[#rev-note-fresh-plan29]]'s
  "`scripts/ptest.sh`" row reads so.

The gate on the fleet re-derive in [[#user-gates]] is entered: it is Q40's window. The revision
rounds below are history and are not edited. {#amended-2026-11-27}

rel: derives-from -> [[spec-alignment-2026-11-26#rows-11-13]]

## Context {#context}

**User decisions (2026-11-08):**
- The memory dir is organised by TYPE (lifecycle) in folders, never by topic.
- Topics come from derived subjects: `rmx memory compile`, the ADR-0002 subject container, and
  `part-of` edges.
- A memory can belong to several subjects, so subjects cannot be folders.
- The first concrete ask is to move save-states into a `savestates/` subfolder.

**A precedent exists, and it settles the folder names.** viascope's memory dir
(`~/.claude/projects/-Users-tholley-github-atollogy-bdep-viascope/memory`) is a symlink into
`~/at/bdep/viascope/.claude/projects/...`, and git tracks it in the viascope repo: 147 files
([[#git-tracked]]). It already holds 146 memories:

| folder | memories |
|---|---|
| `feedback/` | 65 |
| `project/` | 68 |
| `reference/` | 9 |
| `impressions/` | 3 |
| top level | 1 |

This plan adopts that layout as THE convention and adds one folder:

```text
memory/
├── MEMORY.md            # flat index, not GMD (MEMORY-RULES)
├── .memory_hooks.json   # curated-hook sidecar, keyed by memory id after 26.1
├── feedback/            # metadata.type = feedback
├── project/             # metadata.type = project
├── reference/           # metadata.type = reference
├── user/                # metadata.type = user        (created on first use)
├── guardrail/           # metadata.type = guardrail   (created on first use)
├── impressions/         # metadata.type = impression  (already exists here, cliquedb, cliquet)
└── savestates/          # metadata.type = session/recall-state  (NEW)
```

Naming rules:
- Type folders use singular names, because each names one `metadata.type` value (viascope's
  precedent).
- Lifecycle collections use plural names, because they are machine-written series.
  `impressions/` already exists in three dirs.
- Nothing in this list is a topic.

### What was measured before drafting (2026-11-08) {#measured}

*These are the measurements of 2026-11-08, taken before 26.1-26.4 were built. Their line cites
name the code as it was then and are kept as history; the freshness revision of 2026-11-15 did
not re-point them ([[#rev-note-fresh-cites]]).* {#measured-history}

**The refmatrix memory dir.**
- 291 `.md` files sit at the top level: 170 `project_`, 68 `feedback_`, 40 `savestate_`, 12
  `reference_`. In other words, 40 save-states plus 250 typed files.
- `impressions/` holds 67.
- `MEMORY.md` is 128 lines and folds 125 older project notes.

**Store identity is the frontmatter `id`, not the file path.**
- The bridge calls `store.add_memory(name=doc.doc_id, ...)` at `ingest_gmd.py:956`.
- The memory entity's `path` is NULL.
- The walk is recursive: `collect_gmd_files` uses `rglob`, `ingest_gmd.py:1386`.
- So moving a file never changes which store row it is.

**No code path forgets a moved memory.**
- `Store.vacuum` purges dead `tracked_files` rows, but the bridge never calls `mark_tracked`.
- `sync.purge_path` comes from the watcher, and the watcher drops every hidden segment
  (`watch.is_relevant`, which excludes `.claude`).
- **Corrected 2026-11-10 (ch-bsd 26.2 r1 #b-1):** the watcher is not the only caller. A memdir
  inside a git project under `.claude/` reaches `purge_path` through the post-commit
  `rmx sync --since`, `sync -f` and `sync -i`, and that purge deleted the memory's anchor
  concepts for good. 26.2's remedy makes `purge_path` keep the anchors a memory row's
  `source_path` owns ([[bsd-task-26.2-r1-bridge-move-safety-90abc72#b-1]]).
- No daemon plist points a watch root at a memory dir (all 8 checked).
- So the load-bearing risk is stale state, described next, not loss.

**The bridge itself walks dot-dirs.** `collect_gmd_files` excludes only `MEMORY.md`. ch-bsd
probe r1 #s3: a `.organise-rollback-1/x.md` inside the memdir was ingested.

**A moved file whose content is unchanged keeps its OLD path in the store.**
- The resume hash gate is keyed by NAME: `_existing_hash_for(store, doc.doc_id, ...)`,
  `ingest_gmd.py:44,860`.
- When the hash matches, both passes are skipped.
- The per-anchor `kind=concept` entities keep the old path. They are written with
  `path=str(path)` at `ingest_gmd.py:1033`.
- The memory row's `source_path` also keeps the old path.
- ch-bsd r1 reproduced this on the production CLI.

**The save-state paths are top-level only.**

| site | location | what it does |
|---|---|---|
| writer | `handoff.py:371-373` | writes `memdir / f"savestate_{slug}.md"` |
| reader | `handoff.py:491` | `memdir.glob("savestate_*.md")`, newest by mtime |
| `_ss_recent_memories` | `handoff.py:104` | globs top-level `*.md` ONLY (not `impressions/`) |
| `memory_index.collect` | `memory_index.py:232` | globs `*.md` plus `impressions/*.md` |
| index link | `handoff.py:228` | writes `]({mem_id}.md)` |

- `memory_index` orders save-states by `created`, then mtime. That makes two definitions of
  "newest" ([[task-26.1-layout-module-and-index-walk]] makes it one).

**Latent index wipe in viascope (reproduced by ch-bsd r1).**
- On a copy of viascope's dir, `memory_index.write` turned 157 lines / 61 links into 1 line.
- Nothing has triggered this yet only because viascope has never run a save-state.

**Regeneration drops hand-written index prose.**
- `render` emits only entry lines and pointer lines.
- Non-entry lines that would be lost: viascope 62, cliquedb 29, viascope2 12, cliquet 8.
- Curated hooks are keyed by relative path, so a moved file loses its hook.
- Only refmatrix and the home dir have a `.memory_hooks.json` sidecar.

**Save-state types across the fleet.**
- 126 of 130 are `session/recall-state`.
- The other 4 are cliquedb files an agent wrote by hand with `type: project`.
- Their mtimes are Jun 30 and Jul 26. The real newest cliquedb save-state is Aug 4.

**The live compiled subjects predate the label fix and were never re-compiled.**
- Every `compiled_at` is 1785547502, which is 2026-07-31.
- The stoplist fix shipped in 0.34.0 on 2026-08-25 (`f96fda8`).
- 20 of the 40 live subject rows are names current code cannot produce: 15 `unlabeled_N`,
  plus `from`, `existing`, `feedback`, `fixes`, `memory`.
- `apply_plan` only UNLINKS leaves (`consolidate.py:630-645`).
- Plan-19 already owns the fix (19.4 R5/R6), so this plan builds it ([[#plan-19]]).

**A read-only preview compile today** gives 63 subjects over 341 embedded memories, with 22 left
unclustered.
- Most labels are real handles: `save_state`, `index_corruption`, `daemon_ops`.
- Some are weak words: `separate`, `quiet`, `errors`, `allowed`, `gate`.
- Some are case-split: `Guardrail`/`guardrail`.

### Git-tracked memory dirs (ch-bsd r1 #s1) {#git-tracked}

| memdir | tracked by | files |
|---|---|---|
| viascope (resolved under `~/at/bdep/viascope/.claude/projects/...`) | the viascope repo | 147, including `MEMORY.md` |
| refmatrix | `~/.claude` (a git repo) | 2: `MEMORY.md` and `project_csn_production_harness.md` |
| others | `~/.claude` | Besides the 2 refmatrix files, 93 files are tracked under the deleted `-Users-tholley-enduris-cliquedb` memdir. git shows them as unstaged deletions; all 93 names exist in the bdep-cliquedb memdir. That is pre-existing dirt, and the staged summary names it (26.5 AC-4). |

What tracked status means for this plan:
- A move inside a tracked dir is a `git mv`, staged in the owning repo.
- The user makes the commit. It is never a delete plus an untracked file.
- Rollback in a tracked dir is `git restore`/`git mv` back, not a tarball overwrite.

## Relationship to plan-19 (B1) {#plan-19}

Plan-19 is APPROVED. Its tasks 19.3 ("MEMORY.md grouped by compiled subject, folded by value")
and 19.4 ("scheduled compile, stable unlabeled names, stale subjects marked never reaped") are
unbuilt. None of their markers exist in `src/`: no `cluster_cid`, no `stale_since`, no
`.memory_scores.json`, no `MaintenanceStep`. Plan-26 BUILDS them; it does not restate them.
- [[task-26.6-compile-subject-hygiene]] realizes 19.4.
- [[task-26.7-memory-index-by-subject]] realizes 19.3.

The ONE stale mark is 19.4 R5's `metadata.stale` + `stale_since`. Plan-22's `stale-subject`
audit class ([[task-22.1a-provenance-free-classes#r1]]) keys on it, so stale rows stay visible to
the audit.

| plan-19 requirement | built by | what differs in plan-26 |
|---|---|---|
| 19.4 R1 scheduled compile | 26.6 builds the `memory_compile` op + verb (plan + apply, single-flight, `retries=0`) | Registering the step on 17.2's tick stays with plan-17/19. Task 17.2 is unbuilt, and plan-26 does not wait for it ([[task-26.6-compile-subject-hygiene#plan-19-delta]]). |
| 19.4 R2 index on bridge write | 26.6 | none |
| 19.4 R3 compile regenerates the index | 26.6 (after 26.7) | none |
| 19.4 R4 compile never loses | 26.6 | none |
| 19.4 R5 stale mark, never reaped | 26.6 | The `stale`/`stale_since` mark is used; round 0's `retired_at` is withdrawn. **19.4 AC-4's recall leg** ("absent from `rmx memory recall`, with and without `--include-subjects`") is NOT built here. It needs 19.1 R2, which is built by 25.1 R2/AC-6 after plan-26. 26.6 asserts the mark, `memory get`, the list mark and the index. The recall leg lands with 25.1 (r2 s1). **It landed in 0.83.0**; 26.8 AC-6 asserts it live ([[task-26.8-refmatrix-live-rollout#fresh-recall]]). |
| 19.4 R6 stable unlabeled names (`cluster_cid`) | 26.6 | none (built here or by 19.6, whichever merges first, per 19.4) |
| 19.4 R7 loud | 26.6 | none |
| (new) compile scope | 26.6 | Subjects carry `compiled_scope`, and prune/stale are scope-local. This is B3's fix, needed by 26.9. |
| (new) case-folded labels, pre-registered label grade | 26.6 | not in plan-19 |
| (new) code-hash staleness of the compile | 26.6 | not in plan-19 (S6) |
| 19.3 R1-R8 | 26.7 | Scores: until 19.2 lands, 26.7 runs on 19.3 R7's virtual scores (files only). 19.2 swaps in real scores without touching 26.7. |
| (new) id-keyed hooks, carried prose, content-line shrink guard | 26.1 | 19.3 R6 preserves hooks keyed by path. 26.1 re-keys them by id, so they survive moves (B4). |

**Note for plan-25 (r2 s1).** This is text only; plan-25 files are not edited here. 25.1's
delta must name 19.4 AC-4's recall leg (a stale subject is absent from recall, even with
`--include-subjects`) as its own acceptance. 26.6 deliberately leaves that leg to 25.1, because
recall excludes only `session/*` today (`verbs.py:983`) and `--include-subjects` does not exist
yet. (Both changed with 25.1 in 0.83.0: `verbs.recall_patterns` and `verbs.is_stale_subject`,
`verbs.py:1107-1124` at `b2f74b0`.)

**What plan-19 must record when these land** (by plan-19's owner; plan-19 files are not edited
here):
- 19.3 status `realized by task-26.7`. Residual: the 19.2 score source.
- 19.4 status `realized by task-26.6`. Residual: 17.2 step registration (R1) and AC-2, plus AC-4's recall leg (landed with 25.1 in 0.83.0).
- The plan-of-plans row 19 note.

## Proposed Approach {#approach}

### One convention, one module, one walk {#one-module}

`src/refmatrix/memory_layout.py` holds:
- the folder-to-type table;
- `savestate_dir(memdir)`;
- `iter_memory_files(memdir)`;
- `iter_savestates(memdir)`, with ONE "newest" ordering: frontmatter `updated`, then mtime.
  If the two dates are equal and either side is date-only, mtime decides (r2 s3, r3 m2).
  `created` is never a key.

The bridge's memory walk IS `iter_memory_files`. This was ch-bsd r1 #s3: round 0 left the bridge
on its own `rglob`. The other callers are `handoff.py` ×3 and `memory_index.py`. Dot-dirs, dotfiles
and `README.md` are never memories.

### Only organised dirs see new on-disk behaviour (r2 s2) {#layout-marker}

After 26.8 deploys, every project runs the new `rmx`, but plan-27 backs up the other memdirs
later. (Since 0.82.0 every project already runs 26.1-26.4 and 26.6. The marker gate is what has
kept their dirs unchanged, as designed; 26.8's deploy adds 26.5, 26.7 and 26.6's R3 residual.) So every NEW on-disk behaviour is gated on a marker file, `<memdir>/.memory-layout`. Only
`rmx memory organise --apply` writes that file. It records the ADR-0005 layout version, the
organise date, and the backup tarball. The marker is a dotfile, so it is never a memory.

**Gated behaviours (organised dirs only):**
- save-state writes into `savestates/` and moves a legacy file into it (26.3);
- the new `MEMORY.md` renderer: 19.3 blocks, the carried-prose block, the id-keyed
  `.memory_hooks.json`, the content-shrink and prose guard (26.1, 26.7);
- index regeneration on every bridge write AND on every compile apply (19.4 R2 and R3, 26.6);
- the `source_path`-aware resume gate and its refresh writes (26.2).

**In a dir without the marker, every one of these behaves exactly as at HEAD.** That includes
HEAD's render, HEAD's path-keyed `save_hooks` sidecar write, and HEAD's compaction (r3 s1, m4).
Four changes reach every dir (r4 s1, m3):
- **Readers stay dual.** `iter_savestates`, recall-state and `load_hooks` read both layouts and
  both sidecar key shapes. A reader changes no file.
- **The 26.4 store-row mtype correction** (below).
- **26.1 AC-2: the bridge's memory walk is `iter_memory_files`.** It skips dotfiles, dot-dirs
  and `README.md`. The r4 probe found 0 such `.md` files fleet-wide, so this changes no store
  today.
- **26.1 AC-3: `memory_index.collect` uses `iter_memory_files`.** It only ADDS entries:
  - on every dir flat except for `impressions/`, it is byte-identical to HEAD;
  - in viascope (no marker; 142 nested memories in `feedback/` 65, `project/` 68,
    `reference/` 9) HEAD's render sees about 4 entries, and the new `collect` sees about 146.

  It stays ungated on purpose: gating it would keep the viascope wipe.

**The r2 claim "guards that only refuse apply everywhere" is withdrawn (r3 m4).** With HEAD's
render, every prose line counts as "lost", so an everywhere-guard would refuse every index write
in viascope, cliquedb, viascope2 and cliquet. `_ss_update_index` would meanwhile keep appending
(bug-045's growth). The trade, stated:
- Un-organised dirs keep HEAD's behaviour, INCLUDING its prose-dropping compaction. In viascope
  that means prose loss on a save-state (its 62 prose lines). It is NOT a full wipe: the ungated
  `collect` keeps its 146 entries (r4 s1).
- The protection against both is plan-27 organising each dir, behind its backup.
- Until then, the recovery path is 26.8 AC-0's pre-deploy fleet snapshot of every `MEMORY.md`
  and sidecar.
- viascope has never run a save-state (0 save-states). 27.1 announces "no `rmx save-state` in
  viascope until 27.2" to its sessions.

The 26.4 bridge mtype rule is a store-row correction, not a disk write. It applies everywhere,
because it is what keeps mis-typed save-states out of hook recall.

### Make moving safe before moving anything {#safe-first}

Task 26.2 makes the resume gate compare the stored resolved `source_path` (memories) or
`entities.path` (docs) as well as the hash. A path change re-ingests:
- the row, its links, its vector and its decay record keep their identity;
- only `path`/`source_path` are refreshed;
- every row whose stored `source_path` is the moved file's old path is refreshed in the same
  write, including legacy `memory_sync_disk` rows named by `name:`; they are counted as
  `moved_legacy` (19 in refmatrix's store), and merging or forgetting them is out of scope
  (r5 s1; [[task-26.2-bridge-move-safety#rev-round-5]]);
- no new key is stored (ch-bsd r1 #s5).

Two files claiming one `id` are a counted, named refusal.

### The migration is a verb, never a hand-move {#verb}

Task 26.5 adds `rmx memory organise`, as a verb, a CLI command and an MCP tool.
- **Target store.** Resolved from the memdir's projects slug (`cli.py::_root_from_projects_slug`,
  `:161` at `b2f74b0`, on the UNRESOLVED path). By default the cwd is ignored; with
  `--require-cwd-match` the verb refuses when the cwd's store disagrees (B2; 26.5 AC-1, r2 m3).
  Which roots the slug can match is stated in
  [[task-26.5-memory-organise-verb#fresh-candidates]].
- **Default is preview.**
- **`--apply`:**
  1. backs up first;
  2. moves with `os.replace`, or `git mv` in a tracked dir and then stops for the user's commit;
  3. preserves mtimes;
  4. regenerates `MEMORY.md` without losing prose or hooks (26.1, B4);
  5. bridges into the resolved store through its daemon.
- **`--rollback`** is id-aware and never overwrites a post-backup edit.
- **`--check`** reports and never moves.

Plan 27 runs this same verb on every other dir.

### Save-states first, then every type {#scope-order}

Task 26.3 ships the save-state change. The 26.5 verb handles every type folder. Task 26.8 applies
the full convention to the refmatrix dir, per Q1 (sound for refmatrix per ch-bsd r1).

### Subjects: one compile path, scope-aware; stale is marked, never reaped {#subjects}

Task 26.6 builds 19.4.
- A compile only prunes and marks stale within its own `compiled_scope`, so the memory compile
  and 26.9's pattern compile cannot destroy each other (B3).
- Pattern subjects live in a `pattern_` slug namespace.
- The compile's staleness is a per-pass CODE HASH (`_DERIVE_PASS_MODULES`, `consolidate.py`), not
  the release version. It is kept out of the project partition's derive verdict (S6).

### Ordering against the unmerged task 3.7 (ch-bsd r1 #m9) {#overlap-37}

Task 3.7 lives in a clone at `d02739e`: 54 commits, `cli.py` ±1675, `verbs.py` +1290, still DIRTY
at its r3 at the time of review. It merges first. Re-read the overlap at 26.5's start.
**Closed:** 3.7 merged at `91ddbe0` and shipped in 0.81.0. The overlap that matters at 26.5's
start is now plan-29's ([[task-26.5-memory-organise-verb#fresh-plan29]]).

| file | plan-26 tasks | 3.7 touches? | consequence |
|---|---|---|---|
| `src/refmatrix/verbs.py` | 26.5 (organise verb + parity map), 26.6 (`memory_compile` verb, `rmx_memory` stale listing) | yes (verb backlog) | rebase 26.5/26.6 on 3.7 |
| `src/refmatrix/cli.py` | 26.2 (`_bridge_stats`, `_bridge_wait_for_active_job`), 26.5, 26.6 | yes (not `_sync_memory_dir`/`_bridge_stats`/compile, per ch-bsd r1) | small conflict surface |
| `src/refmatrix/mcp.py` | 26.5 if not generated | possibly | rebase |
| `src/refmatrix/handoff.py`, `memory_index.py`, `ingest_gmd.py`, `consolidate.py`, `memory_layout.py` | 26.1-26.7 | no (per ch-bsd r1) | none |

Further ordering rules:
- 26.9's live step (AC-5) does NOT gate plan-26's close. Plan-25 follows plan-26, and its
  consumer bugs must not wait on a ch-bsd run.
- 25.1 reads the index 26.7 writes, so 26.7 (19.3) closes before 25.1 starts. **Waived for 25.1
  rev 7 by the user, 2026-11-13 (D-Q2, [[plan-review-2026-11-13#d-q2]]):** rev 7 ships in 0.83.0
  ahead of 26.7. 26.7 AC-E proves that 25.1's curated-hook lookup survives the regroup
  ([[task-26.7-memory-index-by-subject#ac-e]]). 25.1b (rev 8) is queued after 10.3 and is not
  waived. {#overlap-25-1-waiver}
- The 26.6 R3 residual is built right after 26.7 and before plan-23's T4 work, so that 23.5
  R9/AC-9 registers on the real compile hold ([[plan-review-2026-11-13#lead]] L1).
  {#overlap-r3-residual}
- 26.9 runs in parallel with plan-27 after 26.8 ([[plan-review-2026-11-13#lead]] L10). Neither
  gates the other: plan-27 depends on 26.8 green, and 26.9 shares no `src/` file with 27.0.
  {#overlap-26-9-plan-27}

### What this plan will NOT do {#non-goals}

- No topic folders. Subjects never become directories.
- No deletion of any memory file, memory row or subject. Stale subjects are marked, and removal
  is only through plan-22's audited path.
- No change to store identity. A memory's id stays its frontmatter `id`.
- No commit in another repo. Tracked moves are staged, and the user commits.
- No change to other projects' memory dirs when 26.8 deploys. Every new on-disk behaviour is
  gated on the `.memory-layout` marker ([[#layout-marker]]), and un-organised dirs keep HEAD
  behaviour until plan-27 organises them, including HEAD's sidecar and compaction. Only the dual
  readers reach every dir (r3 m4: the refuse-only-guard exception is withdrawn). The one store-side change that does reach other projects'
  stores is the 26.4 mtype correction. 26.8 also takes a read-only fleet snapshot (every
  memdir's `MEMORY.md` + sidecar) BEFORE the deploy.
- No hook-payload budgeting (plan-25 bug-164).
- No registration on 17.2's nightly tick (stays with plan-17/19).

## Task list {#tasks}

| task | what | depends on |
|------|------|------------|
| [[task-26.0-adr-memory-dir-layout]] | ADR-0005: type/lifecycle folders; topic via subjects; memdir→store resolution; id-keyed hooks; tracked dirs; the aside location. Proposed MEMORY-RULES text. | none |
| [[task-26.1-layout-module-and-index-walk]] | `memory_layout.py` (also the bridge's walk); index walks every folder; hooks keyed by id; prose carried; content-line shrink guard; one "newest" | 26.0 |
| [[task-26.2-bridge-move-safety]] | moved file refreshed via the existing `source_path`; duplicate id refused and counted | 26.1 |
| [[task-26.3-savestate-subfolder]] | writer → `savestates/`; reader, recents and index with legacy fallback | 26.1 |
| [[task-26.4-savestate-mtype-normalisation]] | a save-state's type comes from its folder/prefix; the rewrite preserves mtime and `updated:` | 26.1, 26.2 |
| [[task-26.5-memory-organise-verb]] | `rmx memory organise`: memdir-resolved store, backup, `git mv` in tracked dirs, id-aware rollback, check. One build again (L551): the verb with bug-213, in 0.94.0 (L548); bug-208 is its own bug fix (Q312) and the bug-220 reroute its own spec (Q313) | 26.1-26.4 |
| [[task-26.6-compile-subject-hygiene]] | BUILDS 19.4, plus compile scope, casefold, label grade, code-hash staleness | 23.0 (done); 19.6's `cluster_cid` if it merges first |
| [[task-26.7-memory-index-by-subject]] | BUILDS 19.3 on virtual scores until 19.2 | 26.1, 26.6 |
| [[task-26.8-refmatrix-live-rollout]] | deploy; measure the one-time re-ingest; back up; organise; re-compile; verify | 26.0-26.7 |
| [[task-26.9-impression-patterns]] | ch-bsd pattern layer on the scoped compile; the R4 procedure goes in the overlay, independently reviewed | 26.6, 26.1 (26.8 for live; does not gate the plan close) |

## Acceptance for the plan {#acceptance}

- **Every task:** RED recorded at HEAD on the production path, using the real CLI or MCP verb in
  task 23.0's sandbox, over a throwaway memory dir and store under a short `mkdtemp()` root (never
  the live store or live memory dir). After 29.4 that root comes from
  `rmx_sandbox.short_root` ([[task-29.4-suite-health#r5]]). GREEN recorded. One mutation per new guard. Implementation
  summary written.
- **Save-states after the live migration:**
  - `rmx recall-state` shows the newest save-state, which is now read from `savestates/`;
  - `rmx memory recall "<phrase unique to a moved save-state>"` returns it.
- **Live refmatrix dir:** `rmx memory organise --check` reports zero drift. The two
  `~/.claude`-tracked moves are staged for the user's commit.
- **Repo gates:** `rmx install-hooks --check` is clean, the verb parity test is green, and GMD lint
  shows zero errors.
- **Review:** `@ch-bsd` over the plan's commit range is remedied to CLEAN. Plan-19's owner has
  recorded [[#plan-19]]'s status lines.

## Open questions (decisions) {#open-questions}

- **Q1: full type-folder convention for refmatrix?** Recommend yes (ch-bsd r1: sound for
  refmatrix). Fleet-wide only after B2/B4/S1 land, which they do in 26.1/26.5.
- **Q2: does `rmx save-state` move new strays?** Settled by ch-bsd r1: **report-only**. Moving
  files under a live session races its writes. Strays are filed by an explicit `organise --apply`.
- **Q3: is the folder authoritative for type?** For `savestates/` only (sound).
- **Q4: who owns save-state type normalisation?** Plan-26 (26.4). Plan-25 already defers to it.
- **Q5: what is the stale mark?** Settled: 19.4 R5's `metadata.stale` + `stale_since`, so
  plan-22's audit sees it.
- **Q6: what shape does the index take?** Settled: defer to 19.3 (live-subject blocks, fold by
  value, hooks preserved), built by 26.7. Round 0's "one header per subject" is withdrawn: 63
  headers would spend a third of the 200-line cap.
- **Q7: ADR first?** Yes (26.0), carrying B2/B4/S1/S3.
- **Q8: who applies the edit to the user-global `~/.claude/MEMORY-RULES.md`?** RECORDED
  (orchestrator, r2; ch-bsd r2 agrees): the user authorises it at 26.8, and 26.0 proposes the
  text. The edit is load-bearing. Until it lands, agents keep writing at the memdir top level,
  which keeps `organise --check` non-zero and can trip 26.2's duplicate-id refusal (26.8 AC-8).
  **DECIDED (user, 2026-11-09): yes** — the user authorises the `MEMORY-RULES.md` edit; it is
  applied at 26.8 with the text 26.0 proposes.

## User gates, collected from the task specs (2026-11-13) {#user-gates}

The consolidated plan runs as a goal that stops at every user step a spec names
([[plan-review-2026-11-13#goal-horizon]], L45). For plan-26, those steps are:

| task | the goal stops for | spec |
|---|---|---|
| 26.5 | none live. bug-202's restore, if R-202a finds the files, runs in 27.5 AC-5 (rev 7) | [[task-26.5-memory-organise-verb#r-202b]] |
| 26.8 | the stop and report if AC-0's `refresh_pending` is over 50 | [[task-26.8-refmatrix-live-rollout#requirements]] AC-2 |
| 26.8 | the go-ahead for `organise --apply` on the live refmatrix dir | AC-4 |
| 26.8 | the user's commit of the staged `git mv`s in `~/.claude` (the verb exits 3) | AC-4 |
| 26.8 | approval of the ADR-0005 Appendix A text and its edit to `~/.claude/MEMORY-RULES.md`; the forget-flow step 5 decision | AC-8 |
| 26.8 | any live `--rollback` (only if AC-5 fails) | AC-9 |
| 26.9 | per-document approval of each pattern doc, and its live AC-5 | [[task-26.9-impression-patterns#ac-5]] |

Proposed on 2026-11-15, and not a gate until it is entered in [[plan-of-plans#decisions]]: the
user's go for the fleet re-derive that 26.5's release makes necessary
([[#rev-note-fresh-proposals]], P1). **Entered (Q40 = a, L162; amended 2026-11-27):** one forced
reingest per store, each with its own go and backup. Refmatrix's is
[[task-26.8-refmatrix-live-rollout#ac-5b]]. 26.8 AC-8's approval covers three texts (Q115 = a).

## Revision round 1 (2026-11-09) {#rev-round-1}

Answers [[bsd-plan26-27-spec-review-r1-96feccd]] (DIRTY 4B/10S/9M). Orchestrator decisions for B1,
B2, B3, B4, S1, and R4 (26.9) were relayed 2026-11-09.

| finding | change | anchor |
|---|---|---|
| B1 (26.6/26.7 re-specify 19.4/19.3) | Plan-26 builds 19.4 and 19.3; `realizes` edges; delta table; plan-19 record list; one `stale` mark | [[#plan-19]], [[#subjects]], [[#tasks]] |
| B2 (verb bridges into the cwd's store) | Store resolved from the memdir slug; mismatch refused | [[#verb]] |
| B3 (scoped compile destroys the other scope) | `compiled_scope`; scope-local prune/stale; `pattern_` namespace | [[#subjects]] |
| B4 (regeneration drops prose and hooks) | Id-keyed hooks, carried prose, content-line guard (26.1) | [[#measured]], [[#tasks]] |
| S1 (git-tracked memdirs) | Tracked dirs inventoried; `git mv`, user commits | [[#git-tracked]], [[#verb]], [[#non-goals]] |
| S2 (rewrite changes "newest") | One "newest" ordering; mtime preserved | [[#one-module]] |
| S3 (bridge walks dot-dirs) | The bridge's walk is `iter_memory_files` | [[#measured]], [[#one-module]] |
| S4 (rollback overwrites edits) | Id-aware rollback | [[#verb]] |
| S5 (second path record; hidden re-ingest) | Gate on the existing `source_path`; one-time cost measured in 26.8 | [[#safe-first]] |
| S6 (version staleness nags; partition verdict) | Code-hash staleness kept out of the partition verdict | [[#subjects]] |
| S9, S10 (26.9) | Fixed in 26.9 | [[task-26.9-impression-patterns#rev-round-1]] |
| M2 (26.8 arithmetic) | "40 save-states plus 250 typed" | [[#measured]] |
| M3 (recents glob misstated) | `handoff.py:104` is top-level only | [[#measured]] |
| M6 (MEMORY-RULES not updated) | Q8; 26.0 proposes the text | [[#open-questions]] |
| M9 (ordering vs 3.7, 26.9, 25.1) | Overlap table; 26.9 live step does not gate close; 26.7 before 25.1 | [[#overlap-37]] |
| Q2/Q5/Q6 verdicts | Taken as written | [[#open-questions]] |
| S7, S8 (plan-27) | Fixed in plan-27 | [[plan-27-memory-fleet-rollout#rev-round-1]] |
| M1, M4, M5, M7, M8 | Per-task | task revision tables |

## Revision round 2 (2026-11-09) {#rev-round-2}

Answers [[bsd-plan26-27-spec-review-r2-8af766a]] (DIRTY 0B/7S/8M). Orchestrator decisions were
relayed on 2026-11-09.

| finding | change | anchor |
|---|---|---|
| s1 (19.4 AC-4's recall leg needs 19.1 R2 = 25.1) | Dropped from 26.6/26.8; recorded as landing with 25.1; note for plan-25 | [[#plan-19]] |
| s2 (the deploy reaches fleet dirs before plan-27's backups) | `.memory-layout` marker gates every new on-disk behaviour; readers dual; non-goal reworded; pre-deploy fleet snapshot | [[#layout-marker]], [[#non-goals]], [[task-26.8-refmatrix-live-rollout#rev-round-2]] |
| s3 ("newest" key) | `updated` (with time of day) then mtime; `created` dropped | [[task-26.1-layout-module-and-index-walk#rev-round-2]], [[task-26.3-savestate-subfolder#rev-round-2]] |
| s4 (rollback contradicts itself) | One per-id rule | [[task-26.5-memory-organise-verb#rev-round-2]] |
| s5 (apply moves, then the index refuses) | Preview renders; apply refuses before the first move | [[task-26.5-memory-organise-verb#rev-round-2]] |
| s7 (26.9 window) | Window in runs; pointer bullets; pre-measured cap | [[task-26.9-impression-patterns#rev-round-2]] |
| s6 (viascope prose) | Plan-27 task 27.2a | [[plan-27-memory-fleet-rollout#rev-round-2]] |
| m1, m2, m3, m4, m5, m7, m8 | Per-task tables | task revision tables |
| m5 (`~/.claude` count) | "2 live + 93 deleted" | [[#git-tracked]] |
| m6 | Plan-27 (27.0) | [[plan-27-memory-fleet-rollout#rev-round-2]] |
| Q8 verdict | Recorded: the user authorises at 26.8, with the reason | [[#open-questions]] |

## Revision round 3 (2026-11-09) {#rev-round-3}

Answers [[bsd-plan26-27-spec-review-r3-696c3cb]].

| finding | change | anchor |
|---|---|---|
| m1 (stale ordering text at line 233) | `updated`, then mtime; date-only tie rule | [[#one-module]] |
| s1, m4 (the marker branch contradicts HEAD's sidecar; the everywhere-guard stops compaction) | Un-organised = HEAD render, HEAD path-keyed sidecar, HEAD compaction; readers dual; r2 "strictly more conservative" withdrawn; the trade and its recovery path stated | [[#layout-marker]], [[#non-goals]] |
| m3 (compile's index regeneration ungated) | 19.4 R3 added to the gated list | [[#layout-marker]] |
| Q-verdicts r3 | All sound or closed; Q8 closed | [[#open-questions]] |

## Revision round 4 (2026-11-09) {#rev-round-4}

Answers [[bsd-plan26-27-spec-review-r4-f89e640]].

| finding | change | anchor |
|---|---|---|
| s1 (the ungated `collect` contradicted "HEAD's render" in viascope) | `collect` and the bridge walk are named as every-dir changes; viascope's trade restated as prose loss on a save-state, not a wipe | [[#layout-marker]] |
| m3 (the every-dir list was short) | Now four entries | [[#layout-marker]] |
| 26 Q8 | Execution-time authorisation at 26.8 (r4 verdict) | [[#open-questions]] |

## Revision round 5 (2026-11-09) {#rev-round-5}

Answers [[bsd-plan26-27-spec-review-r5-3ded49e]] (DIRTY 0B/1S/6M). No user decision was open;
Q8 was decided by the user at 3ded49e.

| finding | change | anchor |
|---|---|---|
| s1 (19 legacy `memory_sync_disk` rows keep the pre-move `source_path`, uncounted) | The move refresh covers every row on the old path in one write; fourth term `moved_legacy`; RED fixture; `--check` includes it; refmatrix expects 19, exact; 27.1 records it per store; merge/forget out of scope ([[feedback_decay_never_loses_knowledge]]) | [[#safe-first]], [[task-26.2-bridge-move-safety#rev-round-5]], [[task-26.5-memory-organise-verb#rev-round-5]], [[task-26.8-refmatrix-live-rollout#rev-round-5]], [[plan-27-memory-fleet-rollout#rev-round-5]] |
| m1 (26.1 AC-9 "all 8 listed") | Implementation note: 7 entry links + the impressions pointer | [[task-26.1-layout-module-and-index-walk#impl-notes-r5]] |
| m2 (26.8 spot-check (b) fails in viascope by design) | Scoped to flat dirs; viascope's expected diff stated | [[task-26.8-refmatrix-live-rollout#rev-round-5]] |
| m3 (term precedence) | Implementation note; 26.8 compares `stale_before` with AC-0's first two terms | [[task-26.2-bridge-move-safety#impl-notes-r5]], [[task-26.8-refmatrix-live-rollout#rev-round-5]] |
| m4 (23.0 does not record sandbox connects) | Implementation note: test-local `sys.addaudithook` on `socket.connect` | [[task-26.2-bridge-move-safety#impl-notes-r5]] |
| m5 (rollback restore branch can restore a dead link) | Implementation note: restore only when no file was kept at a moved path | [[task-26.5-memory-organise-verb#impl-notes-r5]] |
| m6 (3ded49e not carried into plan-27) | Fixed in plan-27 | [[plan-27-memory-fleet-rollout#rev-round-5]] |

## Approval (2026-11-09) {#approval}

Approved on the ch-bsd focused confirm r6-lite at `d396317`
([[bsd-plan26-27-spec-confirm-r6-lite-d396317]]): MEH-only, 0B/0S/2M. r5 s1, m2 and m6 are closed
in text and buildable, and the 19 legacy rows re-probed exact.

rel: derives-from -> [[bsd-plan26-27-spec-confirm-r6-lite-d396317]]

- **n1** (AC-1b's one store write has no primitive at HEAD; the legacy refresh is unlogged) →
  implementation note [[task-26.2-bridge-move-safety#impl-notes-r6]].
- **n2** (`moved_legacy` in the arithmetic; counted beside ANY moved id row, including
  `stale_before`) → AC text in [[task-26.2-bridge-move-safety#requirements]] (AC-1b count, AC-3
  stats split and pre-registered expectation) and [[task-26.2-bridge-move-safety#impl-notes-r6]];
  26.8 AC-0 now records all four terms.
- **26.9 lint** — the `[[impression_bsd_a]]` example placeholders now sit on one line inside
  inline code; content unchanged.
- Every task in [[#tasks]] (26.0-26.9) has its spec under
  `workflow/plans/plan-26-memory-organisation-tasks/`.

## Revision round 6 (2026-11-13): plan-review folds {#rev-round-6}

Answers [[plan-review-2026-11-13#lead]] (L1, L9, L10, L11, L12, L37, L45) and user decision D-Q2
([[plan-review-2026-11-13#d-q2]]), spec gaps G4, G6, G15 and G19. Status is unchanged
(`approved`). The revised task specs go through the lead's ch-bsd round before their own status
moves.

rel: derives-from -> [[plan-review-2026-11-13#lead]]
rel: derives-from -> [[plan-review-2026-11-13#d-q2]]

| row | change | anchor |
|---|---|---|
| D-Q2 / Ca-1 | Waiver of "26.7 before 25.1" for rev 7, recorded; 26.7 AC-E | [[#overlap-25-1-waiver]], [[task-26.7-memory-index-by-subject#rev-round-3]] |
| L1 / Ca-3 | The 26.6 R3 residual follows 26.7 and comes before T4 | [[#overlap-r3-residual]] |
| L9, L37 / Ca-5, Ca-6, X1 | 26.5 gains the bug-208 precondition, the bug-202 existence check, and the bug-220 reroute | [[task-26.5-memory-organise-verb#rev-round-6]] |
| L10 / Ca-7 | 26.9 ∥ plan-27 after 26.8 | [[#overlap-26-9-plan-27]], [[task-26.9-impression-patterns#rev-round-4]] |
| L11, L12 / Ca-4, Ca-9 | Appendix A carries the marker condition; forget step 5 is put to the user at 26.8 AC-8; 26.8 counts re-read | [[task-26.8-refmatrix-live-rollout#rev-round-6]] |
| L45 | User gates collected | [[#user-gates]] |

## Revision round 7 (2026-11-13): bsd-spec-t2 {#rev-round-7}

Answers [[bsd-spec-t2-b5fe2d3]] (DIRTY 0B/4S/7M) with the lead's rulings. Status is unchanged.

rel: derives-from -> [[bsd-spec-t2-b5fe2d3]]

| finding | change | anchor |
|---|---|---|
| s1, s2, s3, m1, m2, m3, m6, m7 | 26.5's bug-220 reroute is rewritten: both path forms; collected, then dispatched outside the writer lock; full `--as-memory` path; loud failure branch; home memdir held per plan-27 Q4. ADR-0005 is made self-consistent | [[task-26.5-memory-organise-verb#rev-round-7]], [[refmatrix/adr-0005-memory-dir-layout#amendments]] |
| s4 | bug-202's live restore moves to 27.5 AC-5; 26.5 keeps the existence check | [[task-26.5-memory-organise-verb#r-202b]], [[#user-gates]] |
| m4, m5 | 26.8 AC bodies state rules; the forget-step false-premise branch | [[task-26.8-refmatrix-live-rollout#rev-round-7]] |

## Approval (2026-11-14, d9co) {#approval-2026-11-14}

| decision | basis | status |
|---|---|---|
| The spec-wave revisions in this file are approved by the lead on the user's pattern (d9co) after ch-bsd bsd-spec-t2 r8 MEH-only (0B/0S/2M), folded at `8ea3230` per L66 with no further round | [[bsd-spec-t2-r8-e3cd4c7]] (over `spec-wave-t2` up to `e3cd4c7`; r1-r7 in the same ledger) | `metadata.status` stays `approved` |

rel: derives-from -> [[bsd-spec-t2-r8-e3cd4c7]]

## Revision note (2026-11-15, freshness) {#rev-note-fresh}

This revision makes the approved T2 specs ready to merge to `master`: tasks 26.5, 26.7, 26.8 and
26.9, the R3 residual of 26.6, ADR-0005 and [[plan-27-memory-fleet-rollout]]. They were approved
on 2026-11-14 on branch `spec-wave-t2` (`0fd8a2f`) and never merged. `master` has moved since
their base (`1cf3b9f`): 0.83.0 shipped bug-212 and bug-216, and 0.84.0 shipped bug-241 and
bug-240, the scan-prompt order and the STM gate.

What was done: {#rev-note-fresh-lead}
- `master` (`b2f74b0`) was merged into the branch, with no conflict.
- Every file, function, line, test name and sha the specs cite was re-read at `b2f74b0`.
- The T2 findings of [[plan-review-fable-2026-11-14-memory]] and
  [[plan-review-fable-2026-11-14-queue]] were folded.
- The interactions with plan-29 and plan-31 were written down.
- No test was run. No `src/` or test file was edited. No store was opened; fleet facts were
  read from files.

Where a fold needs a rule that no ruling or decision records, the spec carries it marked
**proposed**, and it is listed in [[#rev-note-fresh-proposals]]. Status is unchanged
(`approved`).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]
rel: derives-from -> [[plan-review-fable-2026-11-14-queue]]
rel: depends-on -> [[plan-of-plans#freeze]]
rel: depends-on -> [[orchestration#planning]]

### What was folded, by spec {#rev-note-fresh-fold}

| spec | folded | detail |
|---|---|---|
| 26.5 | Memory review s5, s7, s8, s10, s11, s21; 0.84.0's routing; the derive flip; the wrap-only list re-run; plan-29 and plan-31 | [[task-26.5-memory-organise-verb#rev-note-fresh]] |
| 26.6 (R3 residual) | The header says what is merged; the recall leg shipped with 25.1 | [[task-26.6-compile-subject-hygiene#rev-note-fresh]] |
| 26.7 | AC-0 says how the organised copy comes to exist | [[task-26.7-memory-index-by-subject#rev-note-fresh]] |
| 26.8 | Memory review s7, s9, s12; the release procedure; the derive flip; counts re-read | [[task-26.8-refmatrix-live-rollout#rev-note-fresh]] |
| 26.9 | Memory review s22; five conflicts with the live ledger fold, and a proposed reconciliation | [[task-26.9-impression-patterns#rev-note-fresh]] |
| ADR-0005 | The resolver's candidate set stated; Q8 closed; the status change proposed | [[refmatrix/adr-0005-memory-dir-layout#amend-2026-11-15]] |
| plan-27 and 27.0-27.6 | Memory review b3, s7, s8, s9, s13, s21, s30 | [[plan-27-memory-fleet-rollout#rev-note-fresh]] |
| this plan | The order under the freeze; `#measured` marked as history; the verb's default restated; 3.7's overlap closed; the recall leg | [[#measured-history]], [[#verb]], [[#overlap-37]], [[#plan-19]] |
| every spec with a `#q8-b` section | Closed: Q8 = a (D-Q1 final) | the sections |

{#rev-note-fresh-fold-table}

### What was re-read, and what moved {#rev-note-fresh-cites}

Each spec's own note lists its moved cites. In this file:

| cited | at `b2f74b0` |
|---|---|
| `cli.py:113` (`_root_from_projects_slug`) | `cli.py:161` |
| `verbs.py:983` (recall excludes only `session/*`) | recall also hides subjects and never returns a stale one: `verbs.py:1107-1124` |
| [[#measured]]'s cites (`handoff.py:371-373`, `:491`, `:104`, `:228`; `memory_index.py:232`; `ingest_gmd.py:956`, `:1386`, `:44`, `:860`, `:1033`; `consolidate.py:630-645`) | not re-pointed: they record the code of 2026-11-08, before 26.1-26.4 and 26.6 changed it |
| [[#overlap-37]] (3.7 at `d02739e`, unmerged) | merged at `91ddbe0`, 0.81.0 |
| "Sequencing: 3.7 → plan-26 → plan-25 → plan-24" | the freeze's order ([[plan-of-plans#freeze]]) |
| the 33 shas the T2 specs cite | all exist and are reachable from `b2f74b0` |

{#rev-note-fresh-cites-table}

Counts taken for this revision, and how: {#rev-note-fresh-counts}
- **Direct callers.** A syntax-tree walk over `tests/`, `eval/` and `scripts/`, run at
  `b556bf3` and at `b2f74b0` ([[task-26.5-memory-organise-verb#fresh-callers]]): five new files.
- **The memdir.** A directory listing on 2026-11-15: 328 top-level memory files, 83 impressions
  ([[task-26.8-refmatrix-live-rollout#counts-reread-1115]]).
- **The ledger.** `wc`, and a count of bullets and anchors
  ([[task-26.9-impression-patterns#fresh-ledger]]).
- **The fleet.** The LaunchAgents directory (8 daemon labels), the registry file (3 roots), and
  `.refmatrix/` checked at the nine known roots
  ([[task-27.1-fleet-inventory#fresh-registered]]). No tree was walked.

### plan-29: which T2 acceptance criteria move {#rev-note-fresh-plan29}

plan-29 runs first, so every T2 task is built on its result. The detail is in
[[task-26.5-memory-organise-verb#fresh-plan29]] and [[task-26.5-memory-organise-verb#fresh-bounds]].

| plan-29 task | T2 criteria that move | how |
|---|---|---|
| 29.5 (the split) | 26.5 [[task-26.5-memory-organise-verb#files]]; 26.7 and 27.0 files | `cli.py` becomes `cli/memory_cmds.py`, `cli/ingest_cmds.py`, `cli/session_cmds.py` and `cli/__init__.py`. `_root_from_projects_slug` moves to a library module. `daemon.py` and `ingest.py` are not split |
| 29.3 slice h | 26.5 AC-1 ("one bridge parameter") and its mutation | The bridge leaves the CLI and takes its root from a write context. The layering census has an empty allow list, so `memory_organise.py` and `memory_reroute.py` may not import `refmatrix.cli` |
| 29.3 slices a, c, d, e, f, g | 26.5 AC-4, AC-7, R-220c; 27.0 AC-7, AC-8 | Git through `run_git`; handlers classified; one transport classifier; explicit `timeout` and `retries`; the refusal's remedy; one partition default |
| 29.2 | 26.5 files | A new write method joins the writer Protocol; `verbs.py` and `handoff.py` are under the strict gate |
| 29.4 | 26.5 AC-220's bounds, (k), (t); every "short `mkdtemp()` root" in 26.5, 26.7, 26.9, 27.0 | No elapsed-time assertion; ordering checks; daemons registered with the reaper; roots from `rmx_sandbox.short_root`; tiers derived; the runner is `scripts/ptest.sh` |
| 29.6 | Every `file.py:N` in the T2 specs; 26.5's "wrap `run` at `daemon.py:3376`" | Rewritten once to `file.py::symbol`. The cites this revision re-pointed carry their symbol for that pass. The `daemon.py:3376` site holds at `b2f74b0` and gets its owner check after 29.2 and 29.3 |

{#rev-note-fresh-plan29-table}

### plan-31: which T2 acceptance criteria move {#rev-note-fresh-plan31}

plan-31's task specs are in flight on other branches. This is read from the plan only.

| plan-31 task | T2 criteria that move | how |
|---|---|---|
| 31.6 (one wikilink resolver) | 26.5 AC-220 (e) with [[task-26.5-memory-organise-verb#fresh-rel]]; 27.0 AC-1 and AC-4; 27.2 AC-1; 27.2a's converted `rel:` edges | They bind, list or rewrite references. They follow the one resolver and the forms it makes legal. 31.6 also edits `ingest_gmd.py` |
| 31.2 (purge and learned rows) | 26.5 AC-220 (c), (e), (g): "0 twins" | A twin can be protected or carry learned rows. "0 twins" holds only if 31.2's rule lets it go, with its learned rows moved or removed through the audited path |
| 31.1 (non-string frontmatter id) | 26.5 AC-2's `unplaceable`; AC-220 (i)'s injected raise | A refused file is named, not fatal. A list-valued `id:` stops being an input that makes the GMD pass raise |
| 31.3 (ledger bullets carry an anchor) | 26.9 AC-3 | The fold's output must pass the lint |
| 31.4 (standing lint warnings) | none | This revision adds no lint warning class |

{#rev-note-fresh-plan31-table}

### Proposals for the lead {#rev-note-fresh-proposals}

None of these is decided. Each needs a ruling, or a decision entered in
[[plan-of-plans#decisions]], before a spec states it as a rule. Where a spec carries the text
already, it is marked proposed there. The plan-27 items are in
[[plan-27-memory-fleet-rollout#rev-note-fresh-proposals]].

- **P1, for the user: the fleet re-derive after 26.5's release.** 26.5 edits `ingest.py` and
  `ingest_gmd.py`, so its release leaves every store behind code for `ingest`, `semantic`,
  `gmd` and `sessions` ([[task-26.5-memory-organise-verb#fresh-derive]]). It changes stores on
  disk, so it is the user's.
  - (a) One window. 31.1, 31.6 and 26.5 all edit `ingest_gmd.py`. Land the three before one
    forced reingest per store: refmatrix's in 26.8, each other store's in its plan-27 window.
  - (b) Re-derive after each of those releases.
  - (c) Re-derive nothing; stores read behind code until their next forced reingest.

  Recommended: (a). One 63-minute reingest of refmatrix instead of three, and each store is
  touched once, behind the backup plan-27 already takes. {#p1}
- **P2: the twin purge keeps `rel:` edges (R-220f), and the probe it waits on.** The rule and
  its AC legs are in [[task-26.5-memory-organise-verb#fresh-rel]]. Ruling L106 ordered a probe
  of cross-partition `rel:` binding first; no report of it is on `master`. Recommended: accept
  R-220f, and dispatch the probe (one throwaway store, two partitions, one doc with a `rel:` to
  a memory id) before 26.5's RED. {#p2}
- **P3: the cwd's root is not a resolver candidate.**
  [[task-26.5-memory-organise-verb#fresh-candidates]]. Recommended: yes. The answer then does
  not depend on where the caller stands, and an unregistered store is a named error with its
  fix. {#p3}
- **P4: the exit status of an apply whose bridge was deferred.**
  [[task-26.5-memory-organise-verb#fresh-deferred]]. Recommended: L98's rule. A deferral is
  not a failure; the DEFERRED line and a non-zero `--check` carry it. {#p4}
- **P5: "not confirmed" only for a `ReplyTimeout`.**
  [[task-26.5-memory-organise-verb#fresh-classifier]]. Recommended: yes, in
  `classify_transport_error`, which stays the one classifier. It changes that function's words
  for a connect timeout on a write, for its existing callers too. {#p5}
- **P6: a detached job with failed or unconfirmed groups ends `error`.**
  [[task-26.5-memory-organise-verb#fresh-job-error]]. Recommended: yes, by L114's precedent:
  one verdict on the CLI and on the job. {#p6}
- **P7: 26.9's R1, R3 and R4 against the live ledger fold.**
  [[task-26.9-impression-patterns#fresh-ledger]], items (a) to (f). R3 as approved removes the
  ledger's pointer lines, which are its anchors. Recommended: adopt (a) to (f). Within (c), R3's
  run-based window replaces the 50-line count. This rewrites an approved requirement, so it
  wants a ch-bsd look of its own. {#p7}
- **P8: ADR-0005 becomes Accepted at this merge.** Its decision has been deployed since 0.82.0
  (26.1-26.4, 26.6). The 2026-11-13 amendments and the appendix stay marked as not yet built or
  not yet approved. The rows in the ADR overview and in `docs/INDEX.md` change with it.
  Recommended: yes. The edit is three lines and was left for the lead's word. {#p8}
- **P9: split 26.5 (memory review o5; it amends ruling L37).** The review proposed building the
  verb first and the bug-220 reroute second, so that the rollout does not wait on the reroute.
  There is now a second reason: the reroute is the part that edits the derive-pass modules. A
  first half with no such edit could release, and 26.8 could organise refmatrix's dir, with no
  derive flip; the second half would ride P1's window. One thing must be checked first: R-264a
  (bug-213) names `ingest_gmd.py` too, and 26.8 needs R-264b's repair. Recommended: split along
  "edits a derive-pass module or not", once that check says which half R-264 falls in. {#p9}

- **P10: a non-GMD file in a memdir, on the sync route.** A gap in 26.5 as approved, found on
  the re-read: `sync._sync_one` registers it as a plain doc before R-220b's classifier can see
  it ([[task-26.5-memory-organise-verb#fresh-sync-plain]]). Recommended: fold it, with one more
  file in AC-220 (i)'s fixture. {#p10}

### Choices made in this revision {#rev-note-fresh-choices}

1. **Hand re-pointing, against the queue review's "do not hand-repoint".** The review said to
   wait for 29.6's tool. The lead's brief for this revision said to fix the stale cites now.
   Chosen: fix them now, and write each with its symbol, so that 29.6's one pass rewrites them
   and lists none as unresolvable. {#choice-1}
2. **History is not re-pointed.** [[#measured]], ADR-0005's context, the revision tables of
   earlier rounds and the built part of 26.6 keep their cites: they describe the code as it
   was. Each is marked. {#choice-2}
3. **Review findings that state a fact are folded; those that need a new rule are proposed.**
   s7, s8, s9, s11, s12, s13, s22, s30 and b3 follow from shipped behaviour or from the user's
   words and are folded as requirements with their tests. s10, part of s21 and part of s5 need
   a rule, and are P2, P3 and P5. {#choice-3}
4. **26.9 is merged with R3 unresolved.** The conflict is named in the spec and R3 is marked
   not ready for RED. The alternative was to hold 26.9 out of the merge. Chosen: merge, because
   26.9 runs last (after 26.8) and the ruling can come before it. {#choice-4}
