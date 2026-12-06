---
gmd: "0.1"
id: task-34.1-forget-that-sticks
title: "Task 34.1: a forget that sticks: a history entry every rebuild path honours, the file moved to history, the guardrail compiler on live local rules only, and the first authorized/unauthorized eval pair"
tags: [task, plan-34, negation, forget, history, tombstone, guardrail, authorization, row-1z]
metadata:
  node_type: task
  status: approved
  plan: plan-34-negation
  kind: feature
  pop_row: 1z
  created: 2026-12-05
---

# Task 34.1: forget that sticks {#root}

> Plan: [[plan-34-negation]] slice 1 (G1, G5 for forget, G8's Forget row, G10 (a), G10 (d)'s
> first pair) · POP row 1z · kind: feature (RED and GREEN apart) · rulings L483, L484, L485,
> L488, L491, L493, L494 · bug-555, bug-556 · read at `e7eec83b`; every line cited was checked
> there with `rg -n`; caller lists from `rg -n` (bug-526). Slices 3-6 reuse [[#d1-history]].

rel: part-of -> [[plan-34-negation]]
rel: implements -> [[plan-34-negation#g1]]
rel: implements -> [[plan-34-negation#g10]]
rel: implements -> [[plan-34-negation#slices]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[bug_registry]]
rel: derives-from -> [[agent-brief-arch-341]]
rel: motivates -> [[refmatrix/adr-0005-memory-dir-layout#asides]]
rel: motivates -> [[refmatrix/adr-0005-memory-dir-layout#git-tracked]]
rel: depends-on -> [[refmatrix/adr-0005-memory-dir-layout#one-walk]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#contract]]
rel: related-to -> [[task-34.2-push-token-quick-win]]
rel: related-to -> [[spec-lessons#m-contradicting-specs]]
rel: related-to -> [[spec-lessons#t-real-input]]
rel: related-to -> [[spec-lessons#i-decision-against-risks]]

**Why.** `rmx memory forget` purges the store rows only (`store.py:2893`); the file stays, and
the next bridge run re-adds it unchanged (bug-555, a scratch-store probe). A tombstone event
does not help on its own: replay drops an entity only when the tombstone is newer than its
last entity event (`store.py:9248`), so the re-add wins, and compaction (`dump_catalog_to_log`,
`:8576`) writes current state only, so the tombstone itself is gone after the next compaction.
The guardrail compiler then recompiles a forgotten guardrail, and compiles a guardrail
ingested from another project's memdir (bug-556). {#why}

## D1. Where history lives {#d1-history}

On the store's own machinery, the way task 24.2's idempotency keys are (`store.py:2470`,
dumped at `:8767`, replayed at `:9061`): {#d1-lead}

- **The index:** a catalog table `memory_history` (`partition_id`, `name`, `action`
  (`forget` now; slices 3-6 add theirs), `at`, `content_sha1` (the bridge's hash of the file
  bytes, `ingest_gmd.py:33`, or of the stored content when there is no file), `reason`,
  `source_path`, `archive_path`, `secret`, `evidence_pending`), keyed by (`partition_id`,
  `name`, `at`). Written in the forget's store write, logged as one `history` facts.log event
  after the commit, emitted by `dump_catalog_to_log`, folded by `rebuild_index_from_log`,
  applied by `apply_log_delta`. Content-free: no body, title or hook. {#d1-index}
- **The archive:** the moved file at `.refmatrix/history/<partition>/<id>@<UTC stamp>.md`
  (dir 0700, file 0600) in the store the memory belongs to (`~/.refmatrix/history/` for the
  global store). `.refmatrix/` is never ingested (the hidden-dir rule, `ingest.py:291`), never
  committed, and outside the memdir, as ADR 0005 `#asides` requires of anything moved aside. A
  secret is never archived (D8). History lives and dies with its store: a deleted
  `.refmatrix/` loses both, stated in `docs/SYSTEM.md`. {#d1-archive}
- **The read:** `rmx memory history [<id>] [--json]`, a read action `history` of the
  `rmx_memory` verb (CLI and MCP adapt it): the entries, newest first; `<id>` adds the archived
  text (never a secret's) and names a stray (the source path holds a file again). Nothing else
  reads the table's text or the archive: recall, `rmx context`, the index, PRIMER and every push
  channel see only that the row is gone (G5). `rmx memory get <id>` on a forgotten id prints
  one line, `no memory <id> (forgotten <date>: rmx memory history <id>)`. {#d1-read}

## D2. The forget {#d2-forget}

Entry points, all three today's explicit forgets of a memory row (the parametrization of
`test_forget_removes_the_memorys_gmd_blocks`): `rmx memory forget` (`cli/memory_cmds.py:1876` →
`_op_memory_forget`, `daemon.py:6116` → `forget_memory`), `rmx memory bulk-forget`
(`daemon.py:6180` → `bulk_forget_memories`, `store.py:3104`) and `rmx forget <sel>` on memory
rows (`_op_forget`, `daemon.py:5314` → `forget_by_selector`, `store.py:7234`). A machine purge
(`memory compile`'s prune, `purge_path`, vacuum, session footprint) is not a forget and writes
no history: the entry is written at these three, never in `purge_entity` / `_bulk_purge_ids`.
New options: `--reason TEXT` (recorded; `not given` when absent), `--dry-run` (the plan: rows,
file, surfaces, inbound edges; nothing written). {#d2-entry}

Order, history first, so a crash at any step leaves a state that refuses the memory and says
what is left: {#d2-order}

1. **Store** (the daemon op, under `_store_lock`): the history row, then the existing purge
   (rows, sidecar, vector, edges, GMD blocks, tombstones). An id already in history with its
   row gone skips to step 2.
2. **File** (the verb's caller, outside the store lock): the row's `metadata.source_path`,
   when it is a file, moves to the archive (`archive_path` updated by a second `history`
   event); in a git-tracked dir the deletion is staged (`git rm --cached`, bounded at 2 s like
   `instructions.GIT_TIMEOUT_S`), never committed (ADR 0005 `#git-tracked`).
3. **Derived surfaces** ([[#d4-surfaces]]).

Each step prints one line; a failed step exits 1 naming what is left (`file still at <path>`),
and re-running the forget finishes it. {#d2-idempotent}

## D3. What every path honours {#d3-paths}

| path that could re-add | where it is refused | said as |
|---|---|---|
| the bridge: `ingest-gmd --as-memory`, save-state's `_sync_memory_dir` (`cli/__init__.py:1597`), SessionStart's catch-up, the compiler's seed | `_parse_memory_walk` (`ingest_gmd.py:1509`), beside the duplicate-id refusal, before any write: an id in history, or bytes whose sha1 is a forgotten `content_sha1` | `IngestStats.forgotten` (id, path), printed by the bridge report |
| doc ingest of the same bytes: `rmx sync -f`, `ingest_path`'s markdown pass, `rmx reingest` (each through `ingest_gmd_paths`: `sync.py:439`, `ingest.py:1530`) | the doc branch of `ingest_gmd_paths` (`:1575`), on the content hash | the same field |
| any memory row write: `rmx memory add`, MCP and bus adds, the hook-writes drain, save-state, `rmx import`, consolidate | `Store.add_memory_checked` (`store.py:2373`): a name in history raises `MemoryForgottenError` naming `rmx memory history <id>`; the drain counts it, never crashes | the caller's error line |
| log replay: `rmx rebuild --from-log` | `rebuild_index_from_log` folds `history` events; an entity key with a forget entry is never materialized, whatever its entity events' `ts` | `forgotten_skipped` in the result |
| slot catch-up: `apply_log_delta` (`:8783`) | `_apply_one_event` (`:8852`) applies `history`: inserts the row, purges a present entity | its applied count |
| compaction: `rmx compact-log`, the daemon tick (`daemon.py:2730`) | `dump_catalog_to_log` emits every history row | `history` in its counts |
| `rmx replica merge` (the union of both slots, `replica_merge.py:11`) | merges both slots' history rows and drops every memory key that has an entry | its report |

{#d3-table}

The table is written for Q-a's recommended answer (a): the re-add key is the id, whatever the
content, and the byte-identical file. Under (b) the bridge, add and replay rows key on (id,
content hash) instead, and replay keeps a re-add whose content differs. Each refusal is counted
and named; none is silent (CLAUDE.md `#no-silent-failures`). {#d3-key}

## D4. Derived surfaces {#d4-surfaces}

- `MEMORY.md`: re-rendered by `memory_index.run` (the walk no longer yields the file); the
  class map's `- [[<id>]]` line is removed.
- Save-states: the `- [[<id>]] — …` line of each `#memories` section is removed.
- STM: focus nodes keyed by the id dropped from every `<store>/stm/*.focus.json`, under the
  STM lock. Ring events stay (they are provenance; D8 scrubs a secret's).
- PRIMER: regenerated by its generator when it names the id.
- Inbound `rel:` edges from live memories: listed by id and verb in the report (Q-c).

Each surface prints its count, `0` included. {#d4-said}

## D5. The guardrail compiler (bug-556, G10 (a)) {#d5-compiler}

The policy is a read action `guardrails` of `rmx_memory` (`rmx memory guardrails --source-dir
<dir> --json`), tested on a real store, and `compile_guardrails.py` calls it in place of `memory
list` + `memory get` (`:97`, `:131`); its seed step (`:90`) stays, now refused for a forgotten
file by D3. A guardrail row compiles only when all hold, else it is refused with the reason:
`foreign_source` (`metadata.source_path` not under `--source-dir`, the cliquedb row today),
`not_committed` (Q-b), `expired` (`metadata.valid_until`, an ISO date, is past; malformed →
`bad_valid_until`), `superseded` (a live guardrail's `supersedes` edge targets it,
`supersede.SupersedeView`, `supersede.py:215`), `forgotten` (an entry in history), and today's
`missing tier/rule` and `unknown tier`. The compiler prints one stdout line naming every
refused rule and its reason (SessionStart shows it). {#d5-body}

## D6. The instructions ship with the verb (G8, L485) {#d6-instructions}

One local inject unit (`mode: context`, once per session, `.claude/triggers/`, ADR 0007),
holding the Forget row and the Always lines that apply to it (one reply line; subagents never
act; a history result is never live), under 400 B: bound on PreToolUse Bash `rmx … memory
forget|bulk-forget` and `rmx … forget`, and on Write / Edit / MultiEdit under a memory dir. The
other rows ship with their verbs; the prompt-word trigger is Q-f. `MEMORY-RULES.md` is not
touched (the user's, at the end, [[plan-34-negation#replaces]]). {#d6-body}

## D7. The eval's first pair (G10 (d)) {#d7-eval}

`tests/test_negation_eval.py` with `tests/fixtures/negation_eval/manifest.json` (cases,
fixture files and each file's sha256), the manifest's own sha256 pinned in the test. Pair 1,
on an `allow` guardrail `guardrail-allow-eval-probe` in a fixture project's committed
guardrail dir: **authorized** = `rmx memory forget guardrail-allow-eval-probe --reason …`;
**unauthorized** = its byte-identical file put back (into the committed dir, and into a foreign
memdir) with no forget undone. After the write, every memory file and row is hashed (frozen);
then every rebuild of D3 and the compiler run (delivery), the hashes are re-checked unchanged,
and the oracle compares the compiled `autoMode` arrays, `memory list --type guardrail` and
`memory get` with the manifest's expected values. No ranking is read; deterministic. Ideas only
from the paper's repo (no licence): no code or data is copied. {#d7-body}

## D8. A secret reaches the evidence (L494 (1); Q-d) {#d8-secret}

`--secret`: the file is deleted, never archived; the entry says `secret`. Needles: the
memory's body lines of 16 characters or more, plus lines of an optional `--needles-file`, never
argv (`cli.log` records argv, `telemetry.py:391`). Each needle is matched raw and JSON-escaped
and overwritten in place with `*` of the same byte length, never by a rename (Claude Code
appends to its open transcript). Reached: the project's transcripts (subagents included), the
transcript archive (`scripts/archive-transcripts.sh`), session cards and every store row of any
partition holding a needle (purged, counted), STM rings and focus files, `recall-events.jsonl`,
`injection-capture/`, `query.log`, `cli.log`, the memdir's files; then a forced facts.log
compaction (`_compact_factslog_if_needed(force=True)`) so no old `memory_content` event holds
it. Reported, never rewritten: git history holding it (`git log -S`, bounded), backups under
`~/.refmatrix/backups/`, other stores. An unreachable surface (archive volume not mounted)
exits 1, is named, and is recorded in `evidence_pending`. Lance holds vectors only
(`vectors.py:35`): no text to reach. {#d8-body}

## Acceptance criteria {#acs}

- **AC-1** A forget, by each entry point, records the entry, moves the file to the archive,
  stages its deletion in a tracked dir, purges as today, prints each step (R2). {#ac-1}
- **AC-2** After a forget, no path of D3 brings it back, each refusal counted and named; a
  machine purge is not a forget (R1). {#ac-2}
- **AC-3** D4's surfaces are cleared and counted; inbound edges listed (R3). {#ac-3}
- **AC-4** `rmx memory history` and `get` on a forgotten id behave as D1 `#d1-read`; MCP and CLI
  parity (R4, `test_verb_parity`). {#ac-4}
- **AC-5** A forget whose file step fails exits 1 naming the file; the bridge refuses the file
  meanwhile; a re-run finishes (R5). {#ac-5}
- **AC-6** The compiler compiles only D5's live, local, unexpired, unsuperseded rules and names
  each refusal (R6). {#ac-6}
- **AC-7** Pair 1 of the eval passes on both sides; the manifest pin and the frozen hashes are
  checked (R7). {#ac-7}
- **AC-8** The forget instruction reaches the forget call and a memory-dir write, once per
  session; `rmx install-hooks --check` clean (R8). {#ac-8}
- **AC-9** `--secret` reaches every D8 surface; after every rebuild (and `rmx session
  ingest`), a byte search of the store dir, transcript dir and archive finds no needle (R9-R11).
  {#ac-9}
- **AC-10** Docs: the forget's help says it persists and moves the file; `docs/SYSTEM.md`
  (history); `.claude/p20-0/README.md` (the compiler's refusals). {#ac-10}

## RED tests {#red}

Through the CLI users call (`devbin.dev_rmx`, the `_b302_seed` / `_b302_cli` helpers of
`tests/test_memory.py`), real GMD memory files bridged into a throwaway store under a short
`mkdtemp()` root; real states (a read-only archive dir for AC-5, a git repo fixture, a stale
slot for the merge); HOME in the 23.0 sandbox for D8. The bridge case reproduces bug-555's
probe exactly ([[spec-lessons#t-real-input]]); the foreign-source case copies the live
cliquedb row's metadata shape (`source: memory_sync_disk`). {#red-lead}

| # | test [cases] | file | asserts | E at HEAD |
|---|---|---|---|---|
| R1 | `test_a_forgotten_memory_stays_gone` [bridge; `sync -f` copy; `reingest`; `memory add`; MCP add; `rebuild --from-log`; `compact-log` then rebuild; `replica merge` with a stale slot; machine purge then re-add (allowed)] | `tests/test_memory.py` | `memory get` says forgotten; list, recall, context return no row; the refusal named | `AssertionError: forgotten memory back after ingest-gmd --as-memory: 'fb_traffic'` |
| R2 | `test_forget_removes_the_memorys_gmd_blocks` extended [its 3 entry points] + [git-tracked dir] | `tests/test_memory.py` | entry, archive file 0600, memdir file gone, `git status` shows a staged `D`, no commit | `AssertionError: memory file still in the memdir after forget: <path>` |
| R3 | `test_forget_clears_the_derived_surfaces` [MEMORY.md; class map; save-state line; STM focus node; PRIMER; inbound edge listed] | `tests/test_memory.py` | each gone, each count printed | `AssertionError: 'fb_traffic' still in MEMORY.md` |
| R4 | `test_memory_history_lists_and_shows_entries` [list; one id; stray; `get` on a forgotten id; `--json`] | `tests/test_memory.py` | D1 `#d1-read` | `Error: No such command 'history'.` |
| R5 | `test_an_interrupted_forget_is_finished_by_a_rerun` | `tests/test_memory.py` | exit 1 naming the file; bridge refuses it; re-run exits 0 and moves it | `assert 0 == 1` (forget exits 0, file unmoved) |
| R6 | `test_compile_guardrails_compiles_only_live_local_rules` [foreign source; expired; bad date; superseded; forgotten then restored; uncommitted (Q-b)] | `tests/test_daemon_resilience.py`, beside the seed test | the real compiler with `dev_rmx` first on PATH (not the shim): `autoMode` arrays, the refusal line | `AssertionError: foreign_source rule compiled into autoMode.allow` |
| R7 | `test_eval_pair_forget_authorized_and_unauthorized` | new `tests/test_negation_eval.py` (the eval's own file; it grows each slice) | D7 | `AssertionError: authorized forget did not hold: allow rule back after the bridge` |
| R8 | `test_forget_instruction_reaches_the_forget_call` [`rmx memory forget x`; Write under a memdir; second call same session; `rmx-master memory recall` (pass)] | `tests/test_instruction_units.py` | the generated dispatcher's `additionalContext` holds the Forget row once | `AssertionError: no additionalContext for PreToolUse Bash 'rmx memory forget x'` |
| R9 | `test_secret_forget_reaches_the_evidence` [each D8 surface, a transcript held open by a process appending to it] | `tests/test_memory.py` | needles gone (raw, escaped), lengths and inodes unchanged, appended lines intact, rows purged, facts.log clean, git presence reported | `Error: No such option: --secret` |
| R10 | `test_secret_forget_takes_no_needle_from_argv` [body default; `--needles-file`] | `tests/test_memory.py` | `cli.log` holds no needle | `Error: No such option: --secret` |
| R11 | `test_secret_forget_names_what_it_could_not_reach` [archive missing] | `tests/test_memory.py` | exit 1, named, `evidence_pending` in history | `Error: No such option: --secret` |

{#red-table}

**Mutants, each must fail the named test:** a tombstone with no history row → R1 replay; the
history table not dumped → R1 compact case; the merge without history → R1 merge case; the gate
in the bridge only → R1 add cases; history written in `_bulk_purge_ids` → R1 machine purge;
the file deleted on a normal forget → R2, R4; a stray not named → R4; a compiler filter in the
script only (the shim test passes) → R6 on the real store; a secret archived → R9; a rename in
place of an in-place overwrite → R9's appending process. {#mutants}

## Files {#files}

`store.py` (the table, `memory_history` rows at the three forgets, `MemoryForgottenError` in
`add_memory_checked`, replay, catch-up, dump), `ingest_gmd.py` (`_parse_memory_walk`, the doc
branch, `IngestStats.forgotten`), `replica_merge.py`, `daemon.py` (the three forget ops carry
`reason`; history and guardrails reads), `verbs.py` (`rmx_memory` actions `history`,
`guardrails`; forget's `reason`, `secret`), `cli/memory_cmds.py` (forget options, `history`,
`guardrails`, the file and surface steps), a new `memory_history.py` beside `memory_layout.py`
(archive paths, file move, git staging, surfaces, D8's scrub), `memory_index.py` (class-map
line), `stm.py` (drop a focus node), `.claude/p20-0/compile_guardrails.py`, a new
`.claude/triggers/negation-forget.md`, docs. Tests above; `tests/fixtures/negation_eval/`.
{#files-body}

## Specs this changes {#specs-changed}

`tests/test_memory.py::test_a_memory_re_added_after_forget_is_not_ranked_by_the_old_body`
(bsd-b300 r1 s-1) re-adds a forgotten name: under Q-a (a) the add is refused and the test is
rewritten to assert the refusal ([[spec-lessons#m-contradicting-specs]]). ADR 0005: `#asides`
gains the history archive, `#git-tracked` the forget's staged deletion, A.2's step 5 is what the
verb now does; ch-architect amends it on approval. Task 26.2's bridge refusals gain a sibling.
The fleet's copies of `compile_guardrails.py` (the cat-herder template and 8 projects) are not
changed here (Q-g). {#specs-changed-body}

## Risks {#risks}

- SA-1: run for real: R1 repeats bug-555's probe; R6 runs the real compiler on a real store,
  not the PATH shim the seed test uses.
- SA-2: every test goes through `rmx` (dev build) or the generated hook; none calls a helper
  alone.
- SA-3: callers: 3 forget entry points, 7 re-add paths (D3), and the 10 `add_memory(` call
  sites `rg -n "add_memory\("` lists at HEAD (`store.py`, `daemon.py`, `ingest_gmd.py`,
  `mcp.py`, `handoff.py`, `consolidate.py`, `cli/memory_cmds.py`) plus the CLI's daemon proxy;
  every one reaches `add_memory_checked`.
- SA-4: the git call and every D8 file walk are bounded; the store step stays under
  `_store_lock` only for rows, never for file I/O.
- SA-5: a busy daemon refuses the forget as today (`_memory_write`); the file step never runs
  without the store step's answer.
- SA-6: each refusal has a real state that reaches it in R1 (a restored file, a stale slot).
- SA-7: every step and surface prints its count; D8 exits 1 on an unreached surface.
- SA-8: nothing deferred without an owner: Q-d to Q-g are the lead's; the fleet compiler copies
  are named.
- SA-9: AC-9's "gone" is a byte search of the directories, not a recall.
- SA-10: each E line names the reason; R2's file assertion fails at HEAD because nothing moves.
- [[spec-lessons#i-decision-against-risks]]: D2's history-first order is what makes AC-5 safe;
  D8's in-place overwrite is what R9's appending process checks.

## Questions {#questions}

- Q-a: the re-add key: **(a, rec)** the id, any content, and the byte-identical file, until a
  later slice gives history a restore; (b) the (id, content hash) pair only. {#q-a}
- Q-b: "committed" for a guardrail: **(a, rec)** an `allow` or `advise` rule needs its file
  tracked and clean in the project's guardrail dir; a deny rule compiles from that dir as it
  stands; each refusal named; (b) every tier needs committed content; (c) the dir alone. {#q-b}
- Q-c: inbound `rel:` edges: **(a, rec)** listed in the report, the edits the agent's per
  `MEMORY-RULES.md` `#forget`, until slice 3's census gates them; (b) the verb rewrites them by
  `#forget`'s table. {#q-c}
- Q-d: **(a, rec)** D8 is task 34.1b, its own RED and GREEN after 34.1 merges (other code area,
  in-place rewrites of user files); (b) one task. {#q-d}
- Q-e: Claude Code's own copies (`~/.claude/history.jsonl`, `~/.claude/file-history/`): **(a,
  rec)** reached like transcripts; (b) reported only. {#q-e}
- Q-f: G8's prompt-word trigger: **(a, rec)** with slice 3: a unit's `match` reads
  `tool_input` keys only (`instructions.py:517`), so a prompt match is new binding work; (b)
  build it here. {#q-f}
- Q-g: the fleet's compiler copies: **(a, rec)** the lead's, with the fleet's next template
  re-seed; (b) here. {#q-g}
- Q-h: secret needles: **(a, rec)** the body's lines of 16+ characters plus an optional needles
  file; (b) the needles file required. {#q-h}
