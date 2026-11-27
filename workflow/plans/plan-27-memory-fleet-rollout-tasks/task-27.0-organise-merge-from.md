---
gmd: "0.1"
id: task-27.0-organise-merge-from
title: "Task 27.0: rmx memory organise --merge-from — fold one memory dir into another, reconciling ids by content"
tags: [task, plan-27, verb, migration, merge, memory-dir]
metadata:
  node_type: task
  status: pending
  plan: plan-27-memory-fleet-rollout
  updated: 2026-11-15
---

# Task 27.0: organise --merge-from {#root}

> Plan: [[plan-27-memory-fleet-rollout]]
> Status: Pending
> Depends on: [[task-26.5-memory-organise-verb]] deployed

rel: part-of -> [[plan-27-memory-fleet-rollout]]
rel: amends -> [[task-26.5-memory-organise-verb]]

## Requirements {#requirements}

The viascope2 fold (27.2) must go through the verb, never a hand-move. That needs a merge mode
in the same verb, CLI and MCP tool.

1. **AC-1: preview.** `rmx memory organise <dest> --merge-from <src>` with no `--apply` lists:
   - each src file and its destination path under dest's type folders;
   - `same_id_identical` (bytes equal after frontmatter normalisation): dropped from src on
     apply;
   - `same_id_differs`: shown with a unified diff, and never applied without
     `--resolve <id>=keep-dest|import-as:<new_id>`;
   - every `[[id]]` or `rel:` target in src that resolves only inside src;
   - every dest file that links an id the merge would rename.
2. **AC-2: backup of BOTH dirs** comes before any change (26.5 AC-3 applied twice; r2 m6).
3. **AC-3: frozen fields survive.** An imported file keeps `created:` and `originSessionId`
   byte-identical. It keeps its `id` byte-identical too, EXCEPT under AC-4's
   `import-as:<new_id>`, which renames the id on purpose. Only `updated:` is bumped, and only on
   files the merge rewrites (r2 m6).
4. **AC-4: renames rewrite edges, under MEMORY-RULES.** For `import-as:<new_id>`:
   - the imported file's `id` becomes `<new_id>`, and it gains
     `rel: supersedes|amends -> [[<old_id>]]`, with the verb chosen by `--resolve` (the user's
     call per the amend/supersede tree);
   - every `[[<old_id>]]` reference inside the imported set is rewritten to `<new_id>`;
   - references in dest are NOT rewritten, because they meant dest's file.
5. **AC-5: the source is tombstoned, not deleted.** On apply, src keeps a `README.md`
   ("merged into <dest> on <date>; backup <tarball>") and its now-empty folders. No file is
   deleted except `same_id_identical` duplicates, and those are in the backup.
6. **AC-6: bridge and recall, into DEST's store (B2).**
   - The store is resolved from DEST's memdir slug, using 26.5 AC-1's resolver on the unresolved
     path. It is never `_root()` or the cwd.
   - SRC's slug (viascope2) resolves to `no store`, so nothing is bridged for src.
   - RED test: run the verb from root A with dest = root B's memdir. Assert:
     - no row lands in A;
     - the imported memories land in B;
     - recall in B for a phrase unique to an imported file returns it.
7. **AC-7: rollback.** `--rollback` takes both tarballs and restores both dirs. It uses 26.5
   AC-7's id-aware rules: a post-merge edit is moved aside and never overwritten, and asides live
   under `~/.refmatrix/backups/`.
8. **AC-8: tracked dirs (S1).** When dest or src is git-tracked (viascope's memdir is, by the
   viascope repo):
   - every import and move is a `git mv`, or a `git add` for cross-repo imports;
   - files are staged, never committed;
   - the verb stops and prints the summary for the user to commit;
   - rollback reverses the staged ops.
9. **AC-9: hooks and prose (B4).**
   - Each imported file's curated hook is read from SRC's `MEMORY.md` (keyed by id, per 26.1
     AC-4) and carried into DEST's index.
   - SRC's hand-written prose lines (viascope2: 12) are carried into DEST's index under a
     `carried from <src>` block. If they do not fit the budget, the merge refuses and names
     them.

## Files to Create / Modify {#files}

- Modify `src/refmatrix/memory_organise.py`, `verbs.py` and `cli.py`.
- Create `tests/test_memory_organise_merge.py`.

## Test Strategy {#test-strategy}

Two throwaway memdirs under one short `mkdtemp()` HOME, a throwaway dest store with a daemon, and
the real CLI plus the MCP verb. Fixtures: one identical overlap, one differing overlap, and one
src-local wikilink chain. Mutation check: skip the src-local link rewrite and the AC-4 chain
assertion goes RED.

## Revision round 1 (2026-11-09) {#rev-round-1}

Answers [[bsd-plan26-27-spec-review-r1-96feccd]].

| finding | change | anchor |
|---|---|---|
| B2 (bridges into the cwd's store) | Store resolved from DEST's memdir; RED from root A | AC-6 |
| S4, S3 (rollback; aside location) | Id-aware rollback; asides under backups | AC-7 |
| S1 (tracked memdirs) | `git mv`/`git add` staged; user commits | AC-8 |
| B4 (hooks and prose) | Src hooks keyed by id; src prose carried or refused | AC-9 |

## Revision round 2 (2026-11-09) {#rev-round-2}

Answers [[bsd-plan26-27-spec-review-r2-8af766a]].

| finding | change | anchor |
|---|---|---|
| m6 (wrong AC citation; `id` claim contradicts `import-as`) | Cites 26.5 AC-3; `id` byte-identical except under `import-as` | AC-2, AC-3 |

## Revision note (2026-11-15, freshness) {#rev-note-fresh}

Re-read at `master` `b2f74b0`. The memory review found this spec ready, to be re-pointed after
29.5. No requirement changes. The plan-wide tables are in
[[plan-27-memory-fleet-rollout#rev-note-fresh]]. Status is unchanged (`pending`).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]

| what | at the build base (after plan-29) | where |
|---|---|---|
| "Modify `src/refmatrix/memory_organise.py`, `verbs.py` and `cli.py`" | `memory_organise.py` is created by 26.5 and does not exist yet; the command lives in `cli/memory_cmds.py` after 29.5 ([[task-29.5-split-giant-modules#r2]]); `verbs.py` is under 29.2's strict gate | [[#files]] |
| AC-8's `git mv` and `git add`, and AC-7's reversal of staged ops | through `gitrun.run_git`; a raw spawn fails the census ([[task-29.3-converge-shapes#slice-a]]) | AC-7, AC-8 |
| AC-6's store resolution | 26.5 AC-1's resolver with its stated candidate set: viascope is supervised and registered, so it resolves from a refmatrix session; viascope2 has no store ([[task-26.5-memory-organise-verb#fresh-candidates]]) | AC-6 |
| AC-6's bridge | a `deferred` bridge has bridged nothing and is reported as such ([[task-26.5-memory-organise-verb#fresh-deferred]]) | AC-6 |
| the test strategy's `mkdtemp()` HOME | `rmx_sandbox.short_root` ([[task-29.4-suite-health#r5]]); the tests start a daemon, so they are tier `daemon` | [[#test-strategy]] |

{#rev-note-fresh-table}

**plan-31.** AC-1 lists "every `[[id]]` or `rel:` target in src that resolves only inside src",
and AC-4 rewrites "every `[[<old_id>]]` reference". Both must find a reference the way the graph
does. 31.6 makes lint and ingest share one resolver and decides which written forms of an id are
legal ([[plan-31-pre-mod-loose-ends#t6]]). AC-1's list and AC-4's rewrite use that resolver's
matching, so a link the gate accepts is a link the rewrite sees. If this task is built before
31.6, it matches the exact id only, which is what the ingester binds today (bug-251), and says
so in its summary. This task edits no derive-pass module. {#rev-note-fresh-plans}
