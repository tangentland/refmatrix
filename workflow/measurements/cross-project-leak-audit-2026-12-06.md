---
gmd: "0.1"
id: cross-project-leak-audit-2026-12-06
title: "Cross-project leak audit, 2026-12-06: 11 stores read on copies; 7 leaks ranked by harm, 4 with a live route, each with its cleanup"
tags: [measurement, audit, partitions, isolation, security]
metadata:
  node_type: measurement
  created: 2026-12-06
---

# Cross-project leak audit, 2026-12-06 {#root}

rel: implements -> [[agent-brief-leak-audit#root]]
rel: evidence-for -> [[bug_registry#registry]]
rel: depends-on -> [[refmatrix/adr-0003-canonical-partition-layout#invariants]]

The user, 2026-12-06: "we need to verify there are no cross project leaks and if htere are,
clean them up". There are leaks. The worst are in the global store: 211 memory rows from five
other projects (one of them a private, non-code directory) are recalled in every project, and
a project with no store of its own still writes into global today. The next is two cliquedb
guardrails compiled into this repo's permissions. Nothing was changed: every cleanup below is
the lead's, backed up, on the user's go (L513). {#summary}

## Method {#method}

Each store on the brief's roster was read from a copy of `.refmatrix/catalog.read.duckdb`
in the scratchpad, opened `read_only=True` under `.venv-eval` (duckdb 1.5.3). Lance tables
were copied too and read with `lance` 6.0.1. Provenance comes from each store's `cli.log`,
`sync.log` and `rmxd.log`, read as files. The only rmx calls were read-only MCP recall
(`rmx_memory_recall`). Every copy was deleted at the end. {#method-lead}

Three stores run no daemon: `cat-herder`, `prep_prolific` and `thiquet`. Their read
snapshots date from 2026-08-26, but their active slot (`catalog.A.duckdb`) was written
2026-12-06 12:27. So the active slot was copied and audited as well. The `cat-herder` snapshot
holds 0 entities; its slot holds 500. The `thiquet` snapshot holds 18,854; its slot holds
22,866. {#method-stale}

## Per-store results {#per-store}

Counts are entities unless a column says otherwise. "Learned" means a grep hit the daemon
folded in (`linkage_evidence.detail` starts `learned from grep`, `protected=1`). {#per-store-lead}

| store | partitions (rows) | stray partition | orphan `partition_id` rows | out-of-root code/doc | foreign memory rows | other |
|---|---|---|---|---|---|---|
| refmatrix | `refmatrix` 194,086; `sessions-refmatrix` 43,416 | - | `pagerank` 29,431 under 2612 | 138 learned | 2 cliquedb guardrails | sessions partition holds 2,651 code + 12 doc + 211 `tracked_files` of the project; 559 code + 1 doc vector rows with no entity |
| global (`~/.refmatrix`) | `global` 69,365 | - | - | 4,739 learned (3,443 doc, 1,296 code) | 211 of 232 | 64,394 concept rows, 40,104 with no link at all; 645 `query/*` concepts |
| atldb | `atldb` 12,575; `sessions-atldb` 0 | empty sessions registration | - | 90 ingested (DataGrip watch root, deliberate); 99 learned | - | - |
| atlftpd | `cat-herder` 0; `atlftpd` 6,013; `sessions-atlftpd` 0 | `cat-herder`; empty sessions registration | - | - | - | - |
| cat-herder (active slot) | `cat-herder` 500 | - | - | - | - | read snapshot 3 months stale |
| cliquedb | `cliquedb` 64,836; `sessions-cliquedb` 37,413 | - | `pagerank` 8,865 under 39 | 1 learned (a refmatrix log) | - | sessions partition holds 302 doc + 261 code + 241 `tracked_files`; 56 doc + 172 memory vector rows with no entity |
| cliquet | `cliquet` 12,904; `sessions-cliquet` 4,479 | - | - | 2 learned | - | - |
| orderly | `orderly` 5,149; `sessions-orderly` 0 | empty sessions registration | - | 1 learned (`~/.claude/settings.json`) | - | - |
| prep_prolific (active slot) | `prolific` 2; `prep_prolific` 0 | the store's rows sit in `prolific` | - | - | - | `.refmatrix` began as a copy of cat-herder's |
| thiquet (active slot) | `global` 0; `thiquet` 19,367; `sessions-thiquet` 3,499 | `global` | - | - | - | - |
| viascope | `viascope` 133,816; `sessions-viascope` 57,343 | - | `pagerank` 77,372 under 3 (the removed `memory-viascope`) | 3 learned, 1 ingested (`~/claude_tools/gmd/lint.py`) | - | sessions partition holds 538 `tracked_files` of the project |

{#per-store-table}

Brief check (7), Lance: every `vectors/<name>` directory matches a partition. No vector row
sits in a partition other than its entity's. `entities.vectors_partition` never differs from
the row's partition. {#check-lance}

Brief check (5), sessions: the two cards behind `rmx session stats`' `refmatrix(2)` are
`session-6fa92c02` and `session-7770da8b`. Both are this project's own transcripts, created
2026-06-25 10:04, with 0 turns and no start or end. Their `project` value,
`Users/tholley/claude/tools/refmatrix`, is the lossy slug decoded back to a path because the
transcript had no `cwd`. This is not a leak. Every other session card is in its own project's
store. {#check-sessions}

Brief check (4), memory sources: no store holds a memory row whose source is a scratch or
probe slug (`-private-tmp-*`, `agents-probes-*`). 22 such directories exist under
`~/.claude/projects/`. {#check-scratch}

## Leaks ranked by harm {#leaks}

### L1. The global store serves other projects' memories to every project {#l1}

- **What:** 211 of the global store's 232 memory rows come from five other projects' memory
  directories. cliquedb has 183 (132 recallable plus 51 `session/recall-state`), `portal` 16,
  a personal non-code directory under `~/Desktop` 5, `claude_tools/gmd` 4, and cat-herder's
  `p20-0` guardrails 3. Only 21 are global's own: 9 feedback rows from 2026-06-20, 5 session
  digests and 7 from the home directory's slug. {#l1-what}
- **Harm:** recall is `--scope both` in the SessionStart hook
  (`memory recall --session-start --k 12 --scope both`) and in the per-prompt hook. So any
  project can be handed these rows: a dense query on a gmd memory's wording returned it from
  global, and the global leg's newest-first list opens with the personal directory's 4 rows.
  Some of those rows hold private, non-work data. All 183 cliquedb rows also exist in
  cliquedb's own store, so removing them from global loses nothing. {#l1-harm}
- **When and how:** cliquedb's rows arrived 2026-07-19 to 07-24 through `rmx memory sync-disk`.
  It was run from a cliquedb worktree with no store (`~/littlebug/cliquedb/p31-hardening`), and
  from cliquedb's slug directory before bug-389 taught `_store_walk` the slug mapping. portal
  and gmd arrived 2026-10-16 and the personal directory 2026-11-16, each through `save-state`
  and its bridge (`ingest-gmd --as-memory`) run in a directory that has no `.refmatrix`.
  {#l1-how}
- **Live:** yes. `discovery.resolve_root` returns `_store_walk(cwd) or user_home()`. A memory
  write from any directory without a store, whether a project never `rmx init`ed, a worktree
  or a clone, lands in global. The last one was 2026-11-16. {#l1-live}
- **Cleanup (after the route is closed, else bug-555 brings rows back on the next bridge):**
  (1) the user decides the store-less policy: refuse memory writes to global from a slug that
  is not the home directory's, or `rmx init` those projects. (2) Back up `~/.refmatrix`
  (`catalog.A.duckdb`, `vectors/global/`, `facts.log`). (3) Select the ids on a fresh copy:
  `SELECT e.id FROM entities e JOIN memory_content mc ON mc.entity_id = e.id WHERE e.kind =
  'memory' AND json_extract_string(mc.metadata, '$.source_path') IS NOT NULL AND
  json_extract_string(mc.metadata, '$.source_path') NOT LIKE
  '/Users/tholley/.claude/projects/-Users-tholley/%'` gives 211 on today's copy. (4) From `~`,
  which resolves to global, run `rmx memory bulk-forget --id … --dry-run`, then again with
  `-y`. (5) Run `rmx vacuum` to drop the anchor concepts left unlinked, among them 32 from
  `ble-sniffer-mqtt`, whose memory rows are already gone. The source files stay on disk.
  {#l1-cleanup}

### L2. Foreign guardrails compile into this repo's permissions (bug-556) {#l2}

- **What:** this store holds `guardrail-two-writers-one-logical-db` and
  `guardrail-coordinator-lane-dispatch`, both from cliquedb's `.claude/projects/.../guardrails/`.
  `.claude/settings.local.json` carries both as `[auto:p20-0]` rules today: a `hard_deny` and an
  `environment` entry. The global store also holds 4 guardrails: cat-herder's 3 and one of
  cliquedb's. {#l2-what}
- **Harm:** another project's rule decides what auto mode allows in this repo. This is the
  authorization laundering bug-556 names. {#l2-harm}
- **When and how:** 2026-07-24 17:17:40, a hook in this repo ran
  `rmx memory sync-disk /Users/tholley/github/atollogy/bdep/cliquedb/.claude/projects/-Users-tholley-enduris-cliquedb/memory/guardrails`
  (`cli.log`, `source: hook`). {#l2-how}
- **Live:** the ingest is not live: `compile_guardrails.py` now seeds only `HERE/guardrails`.
  The compile is live: every SessionStart compiles every guardrail row in the store, wherever
  it came from. {#l2-live}
- **Cleanup:** back up the store and `.claude/settings.local.json`. From the dev tree, run
  `rmx memory bulk-forget --name guardrail-two-writers-one-logical-db --name
  guardrail-coordinator-lane-dispatch --dry-run`, then `-y`. Run the compiler (or start a
  session) and confirm both rules leave `settings.local.json`. No bridge source holds these
  files, so the forget stays done. Global's 4 go with L1. The class fix is plan-34 G10 (L493).
  {#l2-cleanup}

### L3. Session partitions take project rows when a sync runs during a session ingest {#l3}

- **What:** `sessions-refmatrix` holds 2,651 code and 12 doc rows plus 211 `tracked_files`;
  all 2,663 duplicate rows of partition `refmatrix`. `sessions-cliquedb` holds 302 doc and 261
  code plus 241 `tracked_files`. `sessions-viascope` holds 538 `tracked_files` (2026-06-05)
  and no code or doc. {#l3-what}
- **Harm:** this is a partition leak inside one project, not across projects. The rows skew
  the session partition's statistics (ADR-0003 `#isolate`). A deleted file's purge never
  reaches them, so `rmx context` can return symbols of files that are gone (bug-423). {#l3-harm}
- **When and how:** in refmatrix, every minute that wrote to `tracked_files` in partition 68
  (2026-10-14 14:35, 11-09 05:57, 11-10 12:33, 12-01 20:21 with 202 rows) coincides with a
  `session ingest` and a `sync`. On 12-01, `sync --since` ran at 20:21:47 while
  `session ingest` ran until 20:21:49. In cliquedb, `session ingest` ran 01:18 to 01:24 on
  2026-11-09 across three `sync --since` calls; the rows are stamped 01:21 to 01:24 and the job
  logged `in sessions-cliquedb`. The mechanism: `_partition_keeping_yield`
  (`daemon.py:4181`, bug-098's 0.77.1 fix) releases `_store_lock` with the session job's
  partition still bound. `_op_sync_since` (`daemon.py:4694`), `_op_sync_files` and
  `_op_flush_queue` take the lock and bind nothing, so their writes land in
  `sessions-<project>`. The fix kept the cooperative job's own binding but left every unbound
  writer exposed. {#l3-how}
- **Live:** yes. The last write was 2026-12-01, after the 2026-10-08 repair. bug-098 is
  recurring; bug-423 names the old race as the cause, but these rows were written after it.
  {#l3-live}
- **Cleanup (after the class fix: a yield restores the store's own binding before it releases
  the lock, or every write op binds its partition):** back up each store's active slot and
  `vectors/sessions-*`. Run `rmx -p sessions-refmatrix forget --kind code -y` and
  `--kind doc -y` (the 2026-10-08 commands), and the same for `sessions-cliquedb`. The
  `tracked_files` rows in the three session partitions need a partition-scoped delete:
  `rmx vacuum` drops only missing paths. That delete belongs in plan-33's orphans step.
  {#l3-cleanup}

### L4. The global store and project stores hold learned grep hits from outside their roots {#l4}

- **What:** global holds 4,739 learned doc and code rows (2026-09-21 to 10-14). They include
  1,653 from `pytest-of-<user>` temp directories (a test run that reached the live global
  store), 121 under `~/Library/Mail`, 2 under `~/.ssh`, about 100 under other `bdep/` project
  trees and 27 from littlebig clones. Global also holds 645 `query/*` concepts and 40,104
  concepts with no link (most created July and August, before the 0.65.0 memory-only guard).
  Project stores hold a few such rows each. refmatrix has 138, among them cliquedb's
  `rmxd.log`, `/etc/hosts` and `~/.claude/settings.json`. atldb has 99, viascope 3 (2 from a
  refmatrix session's scratch), cliquedb 1, cliquet 2 and orderly 1. {#l4-what}
- **Harm:** only the path, line numbers and the grep pattern are stored (`detail` is
  `learned from grep '<pattern>'`), not file text. `rmx context` and `rmx grep` in global can
  still return these paths to any store-less session. The store also says global is
  memory-only (`partition_kind`, `is_memory_only_root`), and it is not. {#l4-harm}
- **Live:** dormant. `_learn_grep_hits` (`daemon.py:5225`) has no memory-only refusal and no
  check that a hit lies under the store's root. Its three callers (`_op_learn_from_grep`, the
  learn queue drain and the context grep-learn) are gated only by `learning_enabled`, which
  `~/.refmatrix/learn.off` turns off (in place since 2026-10-15). Removing that file reopens
  every route above. {#l4-live}
- **Cleanup:** back up global. From `~`, run `rmx forget --kind doc` and then `--kind code`,
  `--dry-run` first. The rows are `protected`; if `forget` refuses them, `rmx unprotect` them
  first. Then `rmx forget --like 'query/*'` and `rmx vacuum`, which is batched and jetsam-safe
  since 0.23.0. In project stores, forget the listed rows by name. The class fix: refuse a
  learn on a memory-only root and any hit outside the store root, before learning is turned
  back on. {#l4-cleanup}

### L5. Orphan `pagerank` rows under removed partition ids {#l5}

- **What:** refmatrix has 29,431 rows under 2612 (bug-582), viascope 77,372 under 3 and
  cliquedb 8,865 under 39. Each set carries one `computed_at`: 2026-09-04 at 17:45:46,
  18:20:58 and 19:15:01. {#l5-what}
- **How:** each timestamp falls inside that store's `reingest --force` run the same evening
  (`cli.log`: refmatrix ended 17:46:48, viascope 18:23:26, cliquedb 19:15:05). The 2026-11-30
  `reingest --force` left no orphans, so this route is not live. A latent route remains:
  `_op_partition_drop` and `Store.merge_partition` delete no `pagerank`, `derive_stamps` or
  `derive_history` rows. {#l5-how}
- **Harm:** dead weight only. No reader joins a partition id that no longer exists. {#l5-harm}
- **Cleanup:** plan-33's orphans step: one daemon op deletes the rows of every
  `partition_id`-keyed table whose id has no `partitions` row, and a check fails on any that
  remain. Back up each store first. {#l5-cleanup}

### L6. Stray and empty partition registrations {#l6}

- **What and how:** atlftpd holds `cat-herder` with 0 rows. atlftpd's `catalog.A.duckdb` and
  `active` predate its `rmx init` (2026-09-06) and carry cat-herder's dates (birth 2026-08-26
  23:58:00, `active` 2026-08-25 23:49:39), so its `.refmatrix` began as a copy of
  cat-herder's. prep_prolific shows the same: its `cli.log` opens with cat-herder lines, and
  its 2 rows sit in `prolific`, the project's old directory name, while `prep_prolific` is
  empty. thiquet holds `global` with 0 rows, registered 2026-06-20 17:57, the same minute as
  its own partition; the cause was not traced. `sessions-atldb`, `sessions-atlftpd` and
  `sessions-orderly` are registrations with no rows (ADR-0003 invariant 1). {#l6-what}
- **Live:** latent. `Store.with_partition` and `_ensure_partition` register any name on a
  writable store (`-p`, `RMX_PARTITION` or a `.refmatrix/partition` marker), so invariant 2 is
  not enforced. Copying a project directory copies its store. {#l6-live}
- **Cleanup:** `rmx partition drop cat-herder` in atlftpd and `rmx partition drop global` in
  thiquet. Neither has a `vectors/` directory, so the drop does not refuse. Drop the three
  empty session registrations. prep_prolific: `rmx partition merge prolific prep_prolific`, or
  leave its 2 focus summaries. Back up first. {#l6-cleanup}

### L7. Not leaks, recorded so they are not re-counted {#l7}

- cliquedb's and thiquet's rows from `~/enduris/cliquedb` and `~/enduris/thiquet` are the
  same projects before they moved to `bdep/`.
- atldb's 90 `~/DataGripProjects/evolution` rows are a deliberate second watch root
  (`daemon launchctl install --watch-root … --watch-root ~/DataGripProjects/evolution`,
  2026-07-19).
- Vector rows with no entity (refmatrix 560, cliquedb 228, viascope 1) are graph-consistency
  debt, not a cross-project leak.

{#l7-list}

## Order of work {#order}

1. Close the live routes before any delete, or the rows return: L1's store-less policy, L3's
   binding fix and L2's compiler fix (plan-34 G10). L2's two rows can go first, because
   nothing re-ingests them.
2. Back up each store's active slot, its `vectors/` and its `facts.log` before each step.
   Announce it (CLAUDE.md `#permissions`).
3. Then L2, L1, L4, L3, L5 and L6, each through a daemon op or verb, never a direct catalog
   write.
4. Registry: bug-098 becomes `recurring` (or gets a new row) with L3's evidence. bug-423's root
   cause gains the post-repair writes. L1 and L4 each need a row; the lead allocates the ids.

{#order-list}
