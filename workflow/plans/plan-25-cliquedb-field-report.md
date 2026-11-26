---
gmd: "0.1"
id: plan-25-cliquedb-field-report
title: "Plan 25: cliquedb's 2026-11-08 field report — recall that reaches the model, nothing injected on a bare ack, clean STM refs, a helix line said once, and grep's BRE alternation"
tags: [plan, bugs, hooks, memory-recall, scan-prompt, stm, helix, grep, cliquedb, budget]
metadata:
  node_type: plan
  status: in-progress
  created: 2026-11-08
  updated: 2026-11-14
---

# Plan 25: cliquedb field report (bug-164..167) {#root}

**Date:** 2026-11-08 (session 8d9a255f).
**Status:** In progress: 25.1 shipped in 0.83.0 (`d44e359`; D-Q2 waived its order). Approved
2026-11-09 ([[#approval]]); the rest of its build waits on the ordering below. Plan and task specs 25.1-25.4 written; ch-bsd spec review r1 DIRTY 0B/9S/9M
folded in revision round 1 ([[#rev-round-1]]); r2 DIRTY 0B/3S/7M folded in revision round 2
([[#rev-round-2]]); task 25.5 added for bug-174; r3 DIRTY 0B/4S/9M folded in revision round 3
([[#rev-round-3]]); r4-lite confirm DIRTY 0B/1S/5M folded in revision round 4 ([[#rev-round-4]]);
the user folded bug-181 into 25.1 on 2026-11-09, revision round 5 ([[#rev-round-5]]), which
removed the last approval blocker. Revision round 6 (2026-11-13, [[#rev-round-6]]) folds the
plan review's decisions: 25.1 ships alone in 0.83.0 (D-Q2); its revision 8 becomes task 25.1b
(drafting); 25.2 is scored before it is built (L34, L43); 25.3's helix memory resets at 10.3's
marker (L16); 25.4 and 25.5 close as superseded by 16.5 (L42). No `src/` or `tests/` change is
made by this document.
**Location:** `workflow/plans/plan-25-cliquedb-field-report.md`; stage is `metadata.status`.
**Ordering authority:** the user's override [[finished-pop-rewrites#override-2026-11-08]] as amended the
same day by [[finished-pop-rewrites#override-2026-11-08b]]: task 3.7, then plan-26 (memory-layer
organisation), then plan-27 (its fleet rollout), then THIS plan, then plan-24.

rel: depends-on -> [[constitution]]
rel: implements -> [[tdd-governance]]
rel: derives-from -> [[bug_registry#registry]]
rel: implements -> [[finished-pop-rewrites#override-2026-11-08]]
rel: implements -> [[finished-pop-rewrites#override-2026-11-08b]]
rel: depends-on -> [[task-3.7-verb-it-backlog]]
rel: depends-on -> [[plan-26-memory-organisation]]
rel: depends-on -> [[plan-27-memory-fleet-rollout]]
rel: depends-on -> [[task-26.4-savestate-mtype-normalisation]]
rel: related-to -> [[plan-24-mod-transport]]
rel: related-to -> [[task-24.2a-hook-verbs-explicit-session]]
rel: related-to -> [[task-24.6-context-and-observation]]
rel: amends -> [[task-19.1-pack-recall-under-budget]]
rel: amends -> [[task-19.0-stm-cluster-hygiene]]
rel: amends -> [[task-19.5-measure-delivery]]
rel: derives-from -> [[bsd-plan25-spec-r1-2f4a1df]]
rel: derives-from -> [[bsd-plan25-spec-r2-5b8ed15]]
rel: derives-from -> [[bsd-plan25-spec-r3-2f64edb]]
rel: derives-from -> [[bsd-plan25-spec-confirm-r4-lite-cdd6720]]
rel: implements -> [[finished-pop-rewrites#goal-2026-11-09-scope]]
rel: reinforces -> [[feedback_measure_the_path_users_run]]
rel: reinforces -> [[feedback_green_tests_are_not_a_working_command]]
rel: reinforces -> [[feedback_no_raw_prompts_in_public_repo]]
rel: reinforces -> [[feedback_reuse_shared_stoplist]]
rel: depends-on -> [[reference_hook_output_10k_cap]]
rel: specifies -> [[task-25.1-recall-hook-byte-budget]]
rel: specifies -> [[task-25.1b-hook-output-ladder-and-spill]]
rel: specifies -> [[task-25.2-thin-prompt-gate]]
rel: specifies -> [[task-25.3-stm-ref-admission-and-helix-repeat]]
rel: specifies -> [[task-25.4-grep-bre-translation]]
rel: specifies -> [[task-25.5-substring-bre-metas]]

## Context {#context}

cliquedb's session filed five observations on `proj:refmatrix:bugs` (bus `ae9c57ed7f13`) and a
priority order (bus `fb3fefdff19b`). Item 1 (rerank timeout) closed as bug-162 in 0.80.2. The other
four are [[bug_registry#registry]] rows bug-164..bug-167, all `open`. The consumer's verdict is the
reason this plan exists: "I navigated by known paths and direct reads, not rmx_context. The injected
hook context costs tokens on every turn and rarely changes what I do." {#context-lead}

Measured on deployed 0.80.2 against the cliquedb store, read-only (session 8d9a255f):

| bug | what was measured |
|---|---|
| bug-164 | per-prompt recall hook (`hooks.py:331-336`) on "yes next" → 29,151 B, 5 rows, bodies 2.0-8.7 KB plus 430-600 B metadata each; a real question → 16,647 B; SessionStart `--session-start --k 10` → 7,011 B. Over ~10k chars the model gets a ~2 KB preview ([[reference_hook_output_10k_cap]]), so the per-prompt recall effectively never arrives. `savestate_7c4e19d2a8f3` came back with mtype `project`: its FILE is hand-authored with `metadata.type: project` (read 2026-11-08; 4 of cliquedb's savestate files carry it), so the hook-mode `session/*` exclusion cannot see it. |
| bug-165 | "a - next", "yes next", "i - next" get ~500 tokens of unrelated savestate «NEXT» content hits from scan-prompt AND the largest recall payload. Under `terms.STOPWORDS` "yes", "a", "i" are stopwords and "next" is not. |
| bug-166 | (a) refs `S/as.sh`, `s.repla`, `s.count`, `cliquedb.pk`, `pk8a.kitem` in the STM composite. `stm._PATH_RE` = `[\w./-]+\.[A-Za-z]{1,5}` (`stm.py:55`) has no right boundary, so `s.replace(` matches as `s.repla` and `re.search(` as `re.searc`; it runs over the whole Bash command at `cli._tool_event_fields` (`cli.py:2012`) and over prose at `stm._extract_refs` (`stm.py:2006`). (b) helix (`helix.annotate`, `helix.py:307-345`) re-emits `docs/adr32-35_chat_history.md: last worked 2026-06-30 (131d ago)` on nearly every prompt; nothing remembers that a session has already been told. |
| bug-167 | `cli.py:6407-6419` raises `UsageError` (exit 2) on any `\|`, `\(`, `\{` in substring mode. macOS `/usr/bin/grep` (BSD grep 2.6.0-FreeBSD, "GNU compatible") and GNU grep (`/opt/local/bin/ggrep`) both accept `\|`, `\+`, `\?`, `\(…\)`, `\{n\}` in BRE (probed 2026-11-08). |

## Two of these are already specified, and that decides the shape of the plan {#prior-specs}

bug-164 is the problem plan-19 task 19.1 was written for, and bug-166(a) is task 19.0 R1 (bug-104)
reached through a second admission site. Both specs are APPROVED (2026-10-15) and unbuilt. Writing
a second packer or a second command-ref extractor here would be the "two ways to do X" failure
this repo keeps paying for ([[feedback_converge_repeated_shapes]]). So: {#prior-specs-lead}

- **25.1 BUILDS 19.1's packer** under the override, with the deltas in [[#deltas]], instead of
  specifying a new one. 19.1's requirement text is the contract; 25.1 lists which of its
  requirements land here, which are amended, and which stay with 19.1.
- **25.3 BUILDS 19.0 R1's ref admission** (the `stm.command_refs` function and its code-noise
  set) and extends the same predicate to the prose path. 19.0 R0, R2-R7 (subagents, hand-backs,
  typos, the resolver, the fixture, the pre-prompt snapshot) stay with 19.0.
- 19.0, 19.1 and 19.5 carry a revision row NOW (2026-11-09, bsd r1 #m9) naming which of their
  requirements 25.1 / 25.3 realize, so no builder follows their stale text.

### Deltas from plan-19 {#deltas}

| plan-19 text | plan-25 change | why |
|---|---|---|
| 19.1 R1: one `DEFAULT_HOOK_BUDGET_BYTES` (9,500) | one budget module `hook_budget` with 21.1's channel names: `prompt_recall` 4,000 B, `scan_cmd` 5,000 B (= `scan_prompt` 4,500 + `curator_status` 500), `session_start` 9,000 B, `focus_context` 1,500 B, `precompact` 9,000 B (PROVISIONAL, one set, r3 #m7), plus an `EVENT_SPLIT` and a `NON_RMX_RESERVE_BYTES` per event (UserPromptSubmit's four producers; SessionStart's curator status, recall, ingest line and resume `focus context`), set by one of R0's three outcomes per event | UserPromptSubmit shares the model's input with scan-prompt (`--max-tokens 2000` plus a composite) and the focus input hook; a per-event cap would sink a 9,500 B recall. cliquedb asked for "under ~4KB". |
| 19.1 files: the packer in `cli.py` | the packer in a library module the verb calls (`recall_pack.py` over `hook_budget.fit_blocks`); `verbs.memory_recall` takes `max_bytes` / `pack`; the per-prompt hybrid replica-first leg moves INTO the verb so the CLI only renders | the user's override: budgeting is verb-side logic the mod reuses; plan-24's mod calls `rmx_memory_recall` ([[task-24.6-context-and-observation]]) and must get the same pack. |
| 19.1 depends on 19.5 R1 (the probe) | 25.1 R0 RUNS that probe as its first step | 19.5 R1 depends on nothing and was never run (no file under `workflow/measurements/`). |
| 19.1 R2 (subjects) | kept; the mis-typed save-state half of bug-164 is OWNED by [[task-26.4-savestate-mtype-normalisation]] and only re-asserted on the packed path ([[task-25.1-recall-hook-byte-budget#r2b]]) | one owner for the bridge rule; plan-26 lands first |
| 19.0 R1: `command_refs(cmd)` for the tool path | `command_refs(cmd, *, root=None, cwd=None)` (shape-only when `root=None`, the form 19.0's rebuild calls); plus the prose path, a right boundary on `_PATH_RE`, and an existence check for every path-shaped candidate | the junk cliquedb saw comes through both sites |
| (none) | scan-prompt is byte-capped through the same fitter (25.1 R0b) | it reaches 11,555 B on its own (21.1 telemetry) |

## Proposed approach {#approach}

### One principle: the gate and the budget are verbs' business, the hook is an argv {#principle}

Every rule this plan adds is a pure function in a library module, called by the verb layer and by
the CLI twin, never written into `cli.py` or into a hook string:

- the byte budget and the packer: `hook_budget` + `recall_pack` (25.1), reached through
  `verbs.memory_recall`, whose rows now include the root-explicit replica-first leg for EVERY
  caller (hooks, MCP, the interactive CLI: one computation of "which rows"), embedding through
  3.7's `recall.shared_embedder` only when no daemon answers (hub-worker replica → daemon RPC →
  `shared_embedder` on `VerbAbsentError`, as 3.7's graph verbs order it) and never in hook modes,
  which stay hub-only for their 5 s budget;
  every rmx UserPromptSubmit AND SessionStart producer, curator status and resume `focus context`
  included, is fitted by the same `hook_budget.fit_blocks`, budgeted per generated hook command;
- the ack-only gate: `terms.prompt_gate` next to the stoplist it reuses (25.2), called by
  `scan.scan_prompt` (which 24.2a R4's `rmx_scan_prompt` wraps) and by the recall verb's
  prompt trigger;
- the ref admission predicate: `stm.admit_ref` / `stm.command_refs` (25.3), called by both
  extraction sites and the focus rebuild;
- the helix repeat memory and hub rule: `helix` with an explicit session (25.3), the shape 24.2a R2
  requires;
- the BRE translation: one function `grep_dialect.bre_to_py` (25.4) that every grep leg reads.
  **Closed 2026-11-13:** not built. 25.4 and 25.5 are superseded by 16.5 (L42, [[#rev-round-6]]).

When plan-24's mod lands, it calls the same verbs with its own budget (the mod has no 10k cap,
[[plan-24-mod-transport#goals]] G2) and gets the same gate and the same pack. Nothing here is
throwaway shell-surface work. {#principle-tail}

### Ordering and dependencies {#ordering}

**Amended 2026-11-13 ([[#rev-round-6]]).** This order replaces the 2026-11-09 one, which is kept
below as history. It follows the plan review's queue item 4 ([[plan-review-2026-11-13#queue]]).

```
3.7 ──► 26.4 ──► 25.1 (rev 7; ships in 0.83.0; 26.7 / plan-27 order waived, D-Q2)
plan-10 rev 5 reviewed + merged ──► 10.3 ──► 25.1b (ladder, spill, cap; bug-182 R15; plan-2 riders)
                                       └───► 25.3 helix half (R6-R9) ◄── 25.2 (built only if L34's replay passes)
25.3 STM half (R1-R5): no dependency ──► 19.0 remainder (plan-19)
25.2: L34 replay scoring first ──► build, or not built (L43: bug-165 to the T3 backlog, 25.3's helix half drops)
25.4, 25.5: closed, superseded by 16.5 (L42)
```

- **25.1 before 26.7 and plan-27 (the user's waiver, D-Q2).** 25.1's R4 lookup reads both key shapes,
  so the order is waived on the record. 26.7 gains an AC that 25.1's curated-hook lookup survives
  its regroup ([[plan-review-2026-11-13#d-q2]]). Plan-27 still precedes the rest of this plan in the
  queue (items 3 and 4).
- **10.3 before 25.1b and before 25.3's helix half** (L15, L16, L30). 25.1b's spill page and 25.3's
  helix repeat memory both reset at 10.3's compaction marker. 10.3 is the only plan-10 task that
  builds early.
- **25.2 is scored before it is built** (L19, L34). If its gate drops any CAUSED / INFORMED
  labelled use or any R12 explicit use on replay, it is not built (L43).
- **25.3's STM half has no dependency** and always builds. Its helix half follows 25.2 and 10.3,
  and drops with 25.2 if L43 fires (L43; bsd-pop-r4 X2). 19.0's remainder follows the STM half
  only (L41).
- **25.1b and 25.2 are independent** of each other. Both edit `hooks.py` and `verbs.memory_recall`,
  so whichever merges second rebases.

**As approved 2026-11-09 (history; superseded where the amendment above differs):**

```
3.7 ──► plan-26 ──► plan-27 ──► 25.1 ──► 25.2 ──► 25.3 ──► (plan-24)
                                 25.4 (independent of 26/27 and of 25.1-25.3; any slot after 3.7)
```

- **plan-26 / plan-27 before 25.1** (the amendment). 26.4 makes a save-state's mtype
  `session/recall-state` at the bridge, which removes the mis-typed save-state from recall before
  25.1 packs it; 26.7 regroups `MEMORY.md`, which 25.1's pack reads for curated hooks (19.1 R3(b));
  27 migrates cliquedb's dir last, so the live after-check on cliquedb runs on the organised dir.
  25.4 does not touch the memory layer and need not wait for 26/27; the recommendation is still
  to run it in the plan-25 slot so the release that closes cliquedb's report closes all four rows.
  (2026-11-13: waived for 25.1 by D-Q2; 26.4 is merged.)
- **3.7 first** (the override). Its branch (`task-3.7-verb-it-backlog`, clone
  `/Volumes/littlebig/refmatrix-task-3.7`, HEAD `d093f65` read 2026-11-09, base `591a2fb`) touches files this plan
  edits; see [[#overlap]]. Every 25.x branch is cut from `master` AFTER 3.7 merges.
- **25.1 before 25.2.** 25.1 moves the per-prompt rows into the verb, where 25.2's gate lives, and
  both edit the hook generator. 25.2's after-measurement is taken on 25.1's packed payload, so its noise number
  is about the gate, not about an overflow that already hid the noise.
- **25.2 owns the gate helper**; 25.1 does not need it. 25.2's gate decides whether recall RUNS;
  25.1's budget decides how much of what ran is SAID. They compose; neither reads the other's
  constants.
- **25.3 after 25.2** for one reason: both change what scan-prompt emits, and 25.3's helix ACs
  need prompts that pass 25.2's gate (a bare ack no longer reaches helix at all). 25.3's STM half
  has no dependency and may be built in parallel in its own clone.
- **25.4 is independent** (`cli.py` grep block only, plus a new module). It may land in any slot
  after 3.7. **25.5 follows 25.4** (it reuses the translator and the entry point) and carries a
  pre-registered measurement before its index-leg decision. (2026-11-13: both closed, L42.)

### File overlap with task 3.7 (3.7 merges first) {#overlap}

Re-read 2026-11-09 (r3 #m8) by `git diff --numstat 591a2fb d093f65` in the 3.7 clone (branch
`task-3.7-verb-it-backlog`, remedy r4), against master `9bcf464`. 3.7 does not touch `mcp.py`,
`memory_index.py`, `scan.py`, `stm.py`, `helix.py`, `terms.py` or `context.py`. Function bodies
plan-25 edits that are byte-identical on both trees: `_replica_memory_recall`,
`_memory_recall_impl`, `_tool_event_fields`, `_index_may_answer`, `_grep_bare_flags`.

Line positions move, so every `cli.py` / `verbs.py` line in the 25.x specs is master's and is
re-read after 3.7 merges:

| symbol | master `9bcf464` | 3.7 `d093f65` | delta |
|---|---|---|---|
| `cli.grep` | 6324 | 6248 | −76 |
| `cli._index_may_answer` | 6606 | 6530 | −76 |
| `cli._tool_event_fields` | 1992 | 1966 | −26 |
| `cli._replica_memory_recall` | 11347 | 11177 | −170 |
| `cli._memory_partition_default` | 11453 | 11283 | −170 |
| `cli._degrade_or_raise` (nested) | 12340 | 12175 | −165 |
| `cli._RecallCall` | 12837 | 12672 | −165 |
| `verbs.memory_partition` | 376 | 378 | +2 |
| `verbs.memory_recall` | 908 | 1045 | +137 |
| `verbs._memory_recall_rows` | 961 | 1098 | +137 |
| `recall.shared_embedder` | — | 623 | new |
| `discovery.resolve_partition` | — | 284 | new |
| `modelsrv.REQUEST_PROBE_TIMEOUT_S` | — | 81 | new |

| file | 3.7 changes | plan-25 task | conflict risk |
|---|---|---|---|
| `src/refmatrix/hooks.py` (+14 / −3) | `HOOK_ENV` gains the two fork-safety exports; curator `status --drain 2>/dev/null` → `status \|\| true` in the scan-prompt and SessionStart commands, so `curator status` now prints on EVERY prompt in the UserPromptSubmit event and on every SessionStart (both counted in 25.1's per-event `EVENT_SPLIT`) | 25.1 (recall argv), 25.2 (none expected), 25.3 (none) | textual: `HOOK_ENV` also changed on master (bug-163 PATH prefix, 0.80.2) — 3.7's merge resolves that, 25.1 rebases on the result. `install-hooks --check` golden files move twice. |
| `src/refmatrix/cli.py` (+580 / −1,095) | many read commands become verb adapters (`top`, `describe`, `focus *`, `curator`, `recall_cmd`'s embedder path, `scan_prompt_cmd` neighbourhood, `_stamp_derive_pass`) | 25.1 (`memory recall` render / exclusion), 25.2 (`scan_prompt_cmd` envelope → gate), 25.3 (`_tool_event_fields`), 25.4 (grep BRE block) | no hunk of 3.7 touches `_memory_recall_impl`, `_tool_event_fields` or the grep BRE block; `scan_prompt_cmd` is adjacent to a 3.7 hunk. Line numbers in these specs are master's and WILL move. |
| `src/refmatrix/verbs.py` (+1,233 / −57) | `focus` dispatcher, `curator`, `graph`, `session_memories`, `snapshot_read` / `local_write`; its daemonless `graph_recall` / `ann_search` branches embed through `recall.shared_embedder(root)` (3.7 `verbs.py:2336,2361`) | 25.1 (`memory_recall` gains `max_bytes` / `pack`), 25.2 (recall gate) | `memory_recall` itself is not in 3.7's diff; the module grows around it. |
| `src/refmatrix/recall.py` (+565 / −1; 273 → 837 lines) | `shared_embedder` ("THE embedder accessor": hub worker, else a private worker, else ONE cached in-process model), `_process_embed_client`, `_process_inproc_standin` (the bug-171 / bug-173 remedies), `graph_recall`, `ann_search` | 25.1 moves `_replica_memory_recall` here (d5), beside `shared_embedder`, and uses it for interactive / MCP callers (d10) | none textual; SEMANTIC overlap (r3 #s1): one daemonless embed policy with one documented exception (hook modes hub-only). 25.1's RED is taken after 3.7 merges. |
| `src/refmatrix/discovery.py` (+34) | `resolve_partition(root, *, override, cwd)`, "THE project-partition resolver" (`-p` → `$RMX_PARTITION` → cwd marker → store name) | 25.1 reads it only through MCP's `_resolve_root` / `discover_roots` (AC-4 e) | none textual; 25.1's moved leg binds `verbs.memory_partition(root)`, the MEMORY partition, never `resolve_partition` (r3 #m3 b) |
| `src/refmatrix/modelsrv.py` (+14) | `REQUEST_PROBE_TIMEOUT_S` (env `RMX_SHARED_REQUEST_PROBE_TIMEOUT_S`, default 1.0 s), a bounded request-path re-probe | 25.1's hook-mode leg probes the hub worker (`shared_available`) inside the 5 s budget | none textual; 25.1 re-reads the probe bound after the merge and keeps the hook leg's probe ≤ its remaining budget |
| `src/refmatrix/stm.py`, `scan.py`, `helix.py`, `terms.py`, `context.py` | not touched | 25.2, 25.3 | none |
| `workflow/bug_registry.md` (+24) | adds bug-171 and bug-173 (an in-process `Embedder()` per daemonless call, cited in 3.7's `recall.py` and `tests/test_task3_7_remedy_r4.py`) | 25.4 / 25.5 close bug-167 / bug-174; plan-25's rg-fallback note is bug-180 | id collision removed in r3 (#s4): plan-25's row, logged 11 minutes after 3.7's, was renumbered bug-173 → bug-180 on master before 3.7 merges; the merge still conflicts textually at the table tail (append-only, keep both sides) |
| `tests/test_verb_parity.py` (+512 / −8), `tests/transport_guard.py` (+54 / −2) | 3.7 rewrites both | 25.1 / 25.2 add verb params (parity rows) | additive after 3.7 |

### File overlap with plan-26 (plan-26 merges first) {#overlap-26}

Read from the plan-26 task specs' file lists on 2026-11-08 (drafts; re-read at 25.1's start).

| file | plan-26 task | plan-25 task | note |
|---|---|---|---|
| `src/refmatrix/ingest_gmd.py` | 26.2, 26.4 (mtype resolution ~`:943`) | none (25.1 no longer edits it) | 25.1 re-asserts 26.4's rule; no edit |
| `src/refmatrix/memory_index.py` | 26.1, 26.3, 26.7 (index by subject) | 25.1 (export the curated-hook lookup for the pack) | 25.1 reads whatever 26.7 leaves; it must not re-parse `MEMORY.md` itself |
| `src/refmatrix/cli.py` | 26.2 / 26.4 (`_bridge_stats`), 26.5, 26.6 | 25.1, 25.2, 25.3, 25.4 | different functions; line numbers move |
| `src/refmatrix/verbs.py`, `mcp.py` | 26.5 (`memory organise` verb) | 25.1, 25.2 (recall params) | additive |
| `src/refmatrix/handoff.py` | 26.3 (savestates/ subfolder), 26.7 | none | 25.1's fixture places its save-state where 26.3 puts them |
| `src/refmatrix/consolidate.py`, `store.py`, `daemon.py` | 26.6 (subject hygiene), 26.7 | none | 19.1 R2's subject exclusion is independent of 26.6's label quality |

### What this plan will NOT do {#non-goals}

- **No ranking change.** bug-165's noise is attacked by not running retrieval on a thin prompt,
  not by retuning BM25 / rerank. Rerank works again (bug-162); 25.2 measures noise WITH it.
- **No mod work.** The verbs gain parameters the mod will pass; the mod itself is plan-24.
- **No plan-19 completion beyond 19.1 and 19.0 R1.** 19.0 R0, R2-R7, the 19.1 folded riders and
  19.2-19.6 stay in plan-19. (2026-11-13: the 19.1 folded riders #w1c-s2 / #w1c-m4 move to 25.1b,
  D-Q6.) 25.1 lists which 19.1 items it lands (all R1-R8 and their ACs and
  mutations, with the deltas).
- **`# rmx grep fallback via rg`** (cliquedb item 5) is a stderr line (`cli.py:6901`), not stdout;
  it is logged as bug-180 (split from bug-167 on 2026-11-09 as bug-173, renumbered in r3 because
  the task-3.7 branch owns bug-173) and stays open when 25.4 closes
  bug-167. Substring-mode `a.b` (bug-174) is IN scope as task 25.5 (orchestrator 2026-11-09).
  (2026-11-13: 25.4 and 25.5 are closed; bug-167 and bug-174 close when 16.5 lands, L42. bug-180
  stays on the T5 backlog.)
- **No raw cliquedb prompt or memory text is committed.** Every fixture is synthetic, shaped to the
  measured sizes ([[feedback_no_raw_prompts_in_public_repo]]).

## Task list {#tasks}

| task | bug | what | RED on |
|---|---|---|---|
| [[task-25.1-recall-hook-byte-budget]] (rev 7; ships in 0.83.0) | bug-164, bug-181 | probe the cap (three outcomes); per-prompt rows through the verb; pack recall pointers-first after the merge; byte-cap scan-prompt; every UserPromptSubmit producer in one event budget; an MCP `project=` that resolves nothing raises `VerbUnknownProjectError` on every tool (R10, folded r5) | the generated per-prompt argv emits > 10,000 B on the fixture store |
| [[task-25.1b-hook-output-ladder-and-spill]] (added 2026-11-13; approved 2026-11-14, [[#approval-2026-11-14]]) | bug-182; plan-2 r9 #s-2 / #m-4 | 25.1's revision 8 split out (D-Q2): one 9,500 B emitter on every hook command as a counted safety net; a degrade ladder and a per-session spill page; the one `still in play` names line (L15); R0 per-leg scan-prompt timing and, in L44's band, R15 leg bounds; the global leg's reserved share and the two-number degrade line | a producer forced to 20 KB prints > 9,500 B through its generated command |
| [[task-25.2-thin-prompt-gate]] (built only if L34's replay passes) | bug-165 | one ack-only gate: a prompt made only of stopwords / ack words / list markers → scan-prompt and the prompt recall inject nothing; a single content word passes | the generated scan-prompt + recall argvs on "yes next" emit > 0 B of content hits |
| [[task-25.3-stm-ref-admission-and-helix-repeat]] | bug-166 (both halves) | one ref-admission predicate at both extraction sites and the rebuild; helix says a line once per session, never annotates a hub neighbour, and logs every suppression | a replayed `focus hook` envelope stores `s.repla`; a second identical prompt re-emits the helix line |
| [[task-25.4-grep-bre-translation]] (**closed 2026-11-13: superseded by 16.5, L42**) | bug-167 | any backslash-escaped BRE translated once for every grep leg; anything not provably the same language (compile failure, stacked quantifier, locale-inexact class, ANY pattern under a non-UTF-8 locale) to the real grep; differential tests against BSD and GNU grep in two locales | `rmx grep -n 'B0\|group_key' file` exits 2 |
| [[task-25.5-substring-bre-metas]] (**closed 2026-11-13: superseded by 16.5, L42**) | bug-174 | unescaped `. * [ ^ $` read as BRE on the drop-in legs via 25.4's translator; the index leg decided by a pre-registered count of changed real calls | `rmx grep 'a.b' file` misses `axb` |

## Acceptance for the plan {#acceptance}

- bug-164..167 and bug-181 reach `fixed` with the mechanism named, and bug-174 reaches `fixed` or stays open
  with its measured band (25.5 R5), each verified on the deployed build against
  the cliquedb store (read-only, sizes only, nothing copied into the repo) after the release.
- Each task: RED recorded on the generated hook argv or the CLI (the production path), GREEN
  recorded, at least one mutation per new guard that FAILS a test, implementation summary.
- `rmx install-hooks --check` clean; verb parity green (every new verb parameter has its CLI twin).
- The before/after table per hook (bytes per invocation on the frozen fixture store) is in the
  implementation summaries and in `workflow/measurements/plan-25-hook-bytes.md`.
- A bus reply on `proj:refmatrix:bugs` to `ae9c57ed7f13` once deployed (it cites the fallback note
  as bug-180, never bug-173), so cliquedb can verify
  next session (their offer, `fb3fefdff19b`).
- `@ch-bsd` over the plan's commit range, remedied to CLEAN.
- **Amended 2026-11-13 ([[#rev-round-6]]).** The `fixed` list is now: bug-164 (25.1 rev 7, with the
  hard cap in 25.1b), bug-181 (25.1 R10), bug-166's STM half (25.3 R1-R5); bug-165 and bug-166's
  helix half only if L34's replay passes (else both go to the T3 backlog, L43); bug-182 if L44's
  band builds R15 (else the T4 backlog; in O5's split case, bug-182's controllable share is fixed
  by R15 and its row stays open on the T4 backlog for the wait share). bug-167 and bug-174 leave this plan: they close when 16.5
  lands, fixed by its R3 floor (L42). When 16.5 ships, cliquedb is told on `proj:refmatrix:bugs`
  (a reply to `ae9c57ed7f13`) that bug-167 is closed by 16.5 and not by a plan-25 task.
  {#acceptance-amended}

## Open decisions {#open-decisions}

Recorded with a recommendation; each task spec repeats the ones it owns.

| # | decision | recommendation |
|---|---|---|
| q1 | Pull 19.1 / 19.0 R1 forward into plan-25 (build them here) or write independent fixes | pull forward ([[#prior-specs]]); a second packer is the defect shape this repo keeps fixing |
| q2 | Per-prompt recall budget before the probe | 4,000 B provisional (`scan_cmd` 5,000 B = `scan_prompt` 4,500 + `curator_status` 500, r3 #m7); R0's outcome (A / B / C, per event) replaces all of them before GREEN |
| q3 | Fix for mis-typed save-states | settled by plan-26: the bridge normalises (26.4); 25.1 re-asserts on the packed path and adds no second rule |
| q4 | Does the thin-prompt gate also suppress the STM composite | no: the composite is session-derived, not prompt-derived, and keeps its own `--composite-every` cadence; measured in 25.2 AC-5 |
| q5 | `ACK_WORDS` beside the stoplist, and how aggressive the gate is | decided 2026-11-09: `ACK_WORDS` applied IN ADDITION to the stoplist; gate ACK-ONLY prompts only; a single content word or an issue / task number is never gated |
| q6 | Helix repeat memory: sidecar file or derive from `helix.log` | sidecar `stm/<session>.helix.json`, the existing per-session sidecar pattern. **Amended 2026-11-13 (L16):** `stm/<session>.emitted/helix.json`, reset at 10.3's compaction marker ([[task-25.3-stm-ref-admission-and-helix-repeat#rev-round-4]]) |
| q7 | The helix phase-2 criterion's reading after dedupe | decided 2026-11-09: `rendered + suppressed` (both logged), `rendered` reported beside it, until a new pre-registered criterion supersedes it |
| q8 | The hub neighbour behind the repeated helix line | decided 2026-11-09: fixed in 25.3 (R8), not parked |

## Revision round 1 (2026-11-09) {#rev-round-1}

Answers [[bsd-plan25-spec-r1-2f4a1df]] (DIRTY 0B/9S/9M at `2f4a1df`) with the orchestrator's
decisions of 2026-11-09. Every finding is folded; per-task detail is in each spec's own
revision-round-1 table.

| finding | change | anchor |
|---|---|---|
| S1 per-prompt argv never reaches the verb | (a): the replica-first hybrid leg moves into `verbs._memory_recall_rows`; the CLI renders; AC-4 restated with a RED-able replica leg and a named no-daemon error | [[#principle]], [[#deltas]], [[task-25.1-recall-hook-byte-budget#r5]] |
| S2 dropped 19.1 ACs / mutations | all carried into 25.1 (stale subject, span pre-check, global pointer, twelve mutations) | [[task-25.1-recall-hook-byte-budget#rev-round-1]] |
| S3 no per-event branch; scan-prompt overflows | R0 three outcomes; `EVENT_SPLIT` over scan-prompt + recall + focus input + 3.7's `curator status`; scan-prompt byte cap | [[#deltas]], [[#overlap]], [[task-25.1-recall-hook-byte-budget#r0]] |
| S4 false gates | ack-only gate; the bsd's measured false-gate set as must-pass rows; gate rate re-measured | [[#tasks]], q5, [[task-25.2-thin-prompt-gate#rev-round-1]] |
| S5 unkillable boundary mutation | `docs/notes.md5sum` witness; `S/as.sh` as the existence witness | [[task-25.3-stm-ref-admission-and-helix-repeat#rev-round-1]] |
| S6 criterion reading | `rendered + suppressed` | q7, [[task-25.3-stm-ref-admission-and-helix-repeat#r9]] |
| S7 hub neighbour parked | in-plan: 25.3 R8 + AC-9 | q8, [[#tasks]] |
| S8 / S9 BRE coverage and rule errors | trigger on any backslash; full escape set; bracket, word-anchor, `-o`, `-w`/`-x` grouping rules; BSD as authority on `\{,n\}` | [[#principle]], [[task-25.4-grep-bre-translation#rev-round-1]] |
| M1 / M2 / M3 | pointers-only per-prompt pack; `prompt_recall` everywhere; `hooks` map into `pack` | [[task-25.1-recall-hook-byte-budget#rev-round-1]] |
| M4 / M5 / M6 / M7 | `_PATH_RE` users and the `overlap` instrument; failure on the row; resolver reuse; existence check replaces the extension list | [[task-25.3-stm-ref-admission-and-helix-repeat#rev-round-1]] |
| M8 out-of-scope items need rows | bug-167 split: bug-173 (fallback note; renumbered bug-180 in r3), bug-174 (substring `a.b`) logged 2026-11-09 | [[#non-goals]], [[bug_registry#registry]] |
| M9 plan-19 revision rows now | rows added to 19.0, 19.1, 19.5 | [[#prior-specs]] |

## Revision round 2 (2026-11-09) {#rev-round-2}

Answers [[bsd-plan25-spec-r2-5b8ed15]] (DIRTY 0B/3S/7M at `5b8ed15`) with the orchestrator's
decisions of 2026-11-09. Per-task detail is in each spec's revision-round-2 table.

| finding | change | anchor |
|---|---|---|
| S1 MCP / CWD / interactive path | root-explicit `recall.replica_memory_recall(root, …)`; MCP and interactive recall through the verb; `kind=doc` leg owned by 25.1; replica lag accepted | [[#principle]], [[task-25.1-recall-hook-byte-budget#rev-round-2]] |
| S2 budget unit | per generated hook command; every rmx producer hard-capped; non-rmx reserve measured | [[#principle]], [[task-25.1-recall-hook-byte-budget#r0]] |
| S3 BRE rules vs both greps | `-w` word-constituent rule; compile failures and stacked quantifiers untranslatable; locale-aware classes; divergence table | [[#tasks]], [[task-25.4-grep-bre-translation#rev-round-2]] |
| M1 / M2 / M3 | no-daemon hook: exit 0, counted `degraded` (decision d8); body fetch named; 19.1 AC-6 global leg | [[task-25.1-recall-hook-byte-budget#rev-round-2]] |
| M4 `where are we` | not gated; AC-3 row | [[task-25.2-thin-prompt-gate#rev-round-2]] |
| M5 / M6 / M7 | suppressed notes count toward the neighbour cap; p99 over all linked entities; "head" defined | [[task-25.3-stm-ref-admission-and-helix-repeat#rev-round-2]] |
| U6 bug-174 unscheduled | task 25.5 added | [[#tasks]], [[#non-goals]], [[task-25.5-substring-bre-metas]] |

## Revision round 3 (2026-11-09) {#rev-round-3}

Answers [[bsd-plan25-spec-r3-2f64edb]] (DIRTY 0B/4S/9M at `2f64edb`). The report left no user
question: it decided S1, S3 and S4 as the user would, and this fold adopts those decisions (the
rationale is recorded in each task's revision-round-3 table). S4 was folded first, in its own
commit (`9bcf464`), because it had to land before 3.7 merges. Every `src` line cited by the fold
was re-read at master `9bcf464`.

rel: derives-from -> [[bsd-plan25-spec-r3-2f64edb]]

| finding | change | anchor |
|---|---|---|
| S1 moved leg hub-only for every caller vs 3.7's `shared_embedder` | hook modes stay hub-only (5 s budget cannot absorb a 6-33 s spawn / load); interactive and MCP embed through `recall.shared_embedder(root)`; AC-4 (c) hook-only; AC-4 (g) + mutation | [[#principle]], [[#overlap]], [[task-25.1-recall-hook-byte-budget#r5]], [[task-25.1-recall-hook-byte-budget#rev-round-3]] |
| S2 25.4 Unicode classes under `LC_ALL=C` | 25.4 b10: under a non-UTF-8 locale every translated BRE delegates to the real grep; C-locale rows + mutation; 25.5 inherits | [[#tasks]], [[task-25.4-grep-bre-translation#rev-round-3]], [[task-25.5-substring-bre-metas#r2]] |
| S3 25.5 bands cannot decide | source `cli.log` joined to `query.log`; (b) and (c) over M; minimum M ≥ 30; NO-GO by default below it with the counted note; re-measure from `bre_meta_literal` rows | [[task-25.5-substring-bre-metas#r3]], [[task-25.5-substring-bre-metas#r4]] |
| S4 bug-173 collides with 3.7's | plan-25's row renumbered bug-180 (free on master, the 3.7 clone and the bug-178 clone); `bug_registry.md` row in `#overlap`; commit `9bcf464` | [[#non-goals]], [[#overlap]], [[task-25.4-grep-bre-translation#why]] |
| M1 25.5 contract edges | 25.4 AC-4 `a.b` superseded explicitly; help text + docstring rewritten; "explicit PATH arguments"; `-G` parsed so AC-4's `-G` leg is RED | [[task-25.5-substring-bre-metas#rev-round-3]] |
| M2 hooks map keys | id first, then relative path; path-keyed AC-9 case | [[task-25.1-recall-hook-byte-budget#r4]] |
| M3 recorder / partition / A/B switch | existing `classify_outcome` recorder (`outcome: "error"`, `VerbAbsentError`); `verbs.memory_partition(root)`; `RMX_RECALL_REPLICA_FIRST` kept in the moved leg | [[task-25.1-recall-hook-byte-budget#r5]] |
| M4 `project=B` resolution; silent cwd fallback | AC-4 (e) registers B and asserts resolution; the silent fallback in `mcp._resolve_root` logged as bug-181 (open; NOT scheduled by this fold) | [[task-25.1-recall-hook-byte-budget#acceptance]], [[bug_registry#registry]] |
| M5 percentile method | nearest-rank, strict `>`, n recorded; ≥ 200-entity fixture with a unique-max hub | [[task-25.3-stm-ref-admission-and-helix-repeat#r8]] |
| M6 25.2 text | R5's union includes list markers; `what now` relabelled a content-word prompt | [[task-25.2-thin-prompt-gate#rev-round-3]] |
| M7 provisional numbers; plan-19 records | one set (`scan_cmd` 5,000 = `scan_prompt` 4,500 + `curator_status` 500, kept because d9 makes the command the unit); 19.1 `#rev-plan25` R1 row reworded; 19.4 gains `#rev-plan25` | [[#deltas]], q2, [[task-19.1-pack-recall-under-budget#rev-plan25]], [[task-19.4-keep-derived-layers-current#rev-plan25]] |
| M8 `#overlap` stale | re-read at 3.7 `d093f65`: numstat, line deltas, new `discovery.py`, `modelsrv.py` and `bug_registry.md` rows | [[#overlap]], [[#ordering]] |
| M9 SessionStart not covered | R0 probes SessionStart too; reserve and split per event (caveman-activate ~1.2 KB); resume `focus context` byte-capped; AC-12b | [[task-25.1-recall-hook-byte-budget#r0]], [[task-25.1-recall-hook-byte-budget#rev-round-3]] |

## Revision round 4 (2026-11-09) {#rev-round-4}

Answers [[bsd-plan25-spec-confirm-r4-lite-cdd6720]] (DIRTY 0B/1S/5M at `cdd6720`; all 13 r3
findings confirmed closed). N1-N4 and N6 are folded; N5 (bug-181's slot) is NOT, because the user
has not decided whether bug-181 joins 25.1 ([[task-25.1-recall-hook-byte-budget#open-decisions]]
d12). The report allows the N1 fold to be self-verified against it; `approved` waits on the
bug-181 decision only.

rel: derives-from -> [[bsd-plan25-spec-confirm-r4-lite-cdd6720]]

| finding | change | anchor |
|---|---|---|
| N1 (SKETCHY) d10's replica-first order spawns a private worker with the daemon up and the hub down | `"shared"` order: hub-worker replica → daemon RPC → `recall.shared_embedder` replica only on `VerbAbsentError`, matching 3.7 `verbs.py:2321-2336`, `:2357-2361`; d10 reworded; AC-4 (i) + mutation | [[#principle]], [[task-25.1-recall-hook-byte-budget#r5]], [[task-25.1-recall-hook-byte-budget#rev-round-4]] |
| N2 `embedder_policy` in the MCP schema | rides the verb's `**internal` channel like `trace` (`verbs.py:928`; schema skips only `**kwargs`, `verbs.py:136`); AC-7 reworded | [[task-25.1-recall-hook-byte-budget#r5]], [[task-25.1-recall-hook-byte-budget#acceptance]] |
| N3 25.5 join key has no `pid` | ts second + pattern in argv + root + path-less argv; ambiguous excluded and counted (20 unique / 15 ambiguous on 35 rows) | [[task-25.5-substring-bre-metas#r3]] |
| N4 25.5 re-measure trigger | queue line in [[finished-pop-rewrites#queue-bug174-remeasure]] (M ≥ 30 or 2026-12-31); `rmx telemetry --agent-usage` prints the `bre_meta_literal` count | [[task-25.5-substring-bre-metas#r4]], [[task-25.5-substring-bre-metas#rev-round-4]] |
| N5 bug-181 unscheduled | NOT folded: pending the user | [[task-25.1-recall-hook-byte-budget#open-decisions]] |
| N6 UserPromptSubmit provisional sum overflows under (B) | R1 names both events (9,256 B > 8,488 B) | [[task-25.1-recall-hook-byte-budget#r1]] |

## Revision round 5 (2026-11-09) {#rev-round-5}

Folds the user's scope decision of 2026-11-09 ([[finished-pop-rewrites#goal-2026-11-09-scope]]): bug-181
(an MCP `project=` that resolves nothing silently reads the cwd store) joins task 25.1. This
closes r4-lite N5 ([[bsd-plan25-spec-confirm-r4-lite-cdd6720#n5]]) and 25.1's d12. Detail in
[[task-25.1-recall-hook-byte-budget#rev-round-5]].

rel: implements -> [[finished-pop-rewrites#goal-2026-11-09-scope]]
rel: derives-from -> [[bsd-plan25-spec-confirm-r4-lite-cdd6720#n5]]

| finding | change | anchor |
|---|---|---|
| N5 bug-181 unscheduled (user: fold into 25.1) | 25.1 R10: an unresolved `project` raises `VerbUnknownProjectError(VerbArgsError)` naming the discovered stores, on all 28 MCP tools; `project=None` keeps the cwd behaviour; AC-4 (e) R10 legs + a sweep over `mcp.TOOLS`; AC-14 mutation "silent fallback restored" | [[task-25.1-recall-hook-byte-budget#r10]], [[task-25.1-recall-hook-byte-budget#acceptance]] |
| task list / plan acceptance | 25.1's row names bug-181; bug-181 joins the plan's `fixed` list | [[#tasks]], [[#acceptance]] |
| bug-181 registry row | Fix column points at 25.1 R10 / AC-4 (e); status stays open until built | [[bug_registry#registry]] |

## Approval (2026-11-09) {#approval}

`metadata.status: approved` per CLAUDE.md `#plans-pre-written`. Gate checked at `5a4ced8`:
every task in [[#tasks]] has its spec under `workflow/plans/plan-25-cliquedb-field-report-tasks/`
(task-25.1-recall-hook-byte-budget, task-25.2-thin-prompt-gate,
task-25.3-stm-ref-admission-and-helix-repeat, task-25.4-grep-bre-translation,
task-25.5-substring-bre-metas; 5 of 5, each frontmatter `id` equal to its stem, each `pending`).
{#approval-gate}

- **Review basis:** the r4-lite confirm ([[bsd-plan25-spec-confirm-r4-lite-cdd6720]], DIRTY
  0B/1S/5M at `cdd6720`) confirmed all 13 r3 findings closed; N1-N4 and N6 were folded in
  [[#rev-round-4]] (the report allows the N1 fold to be self-verified); N5 was the one item left,
  waiting on the user. {#approval-basis}
- **The last blocker:** the user decided on 2026-11-09 to fold bug-181 into 25.1
  ([[finished-pop-rewrites#goal-2026-11-09-scope]]); folded in [[#rev-round-5]]. {#approval-bug181}
- **What approval does not change:** the build order stays [[#ordering]] (3.7, plan-26, plan-27,
  then 25.1-25.5, before plan-24), and every task still records RED at HEAD after its
  dependencies merge. {#approval-order}
- **Amended 2026-11-13 ([[#rev-round-6]]):** the build order is the amended [[#ordering]]. 25.1
  goes ahead of 26.7 and plan-27 (D-Q2). 25.1b is added and needs its own ch-bsd round and
  `approved` before it builds. 25.2 builds only on L34's pass. 25.4 and 25.5 are closed, superseded
  by 16.5 (L42). Plan-24's D1 hold is superseded (D-Q5), so "before plan-24" now means before
  plan-24's re-plan after the charter decision. Every task still records RED at HEAD after its
  dependencies merge. {#approval-order-amended}

rel: derives-from -> [[bsd-plan25-spec-confirm-r4-lite-cdd6720]]
rel: implements -> [[finished-pop-rewrites#goal-2026-11-09-scope]]

## Revision round 6 (2026-11-13, the plan review's decisions) {#rev-round-6}

Folds [[plan-review-2026-11-13]] (rev 6, `1cf3b9f`): the user's D-Q2, D-Q5 and D-Q6 and the
lead's L15, L16, L19, L24, L34, L39, L42, L43 and L44. Spec text only. Each task's own revision
section carries the detail. {#rev-round-6-lead}

rel: implements -> [[plan-review-2026-11-13#d-q2]]
rel: implements -> [[plan-review-2026-11-13#d-q5]]
rel: implements -> [[plan-review-2026-11-13#d-q6]]
rel: implements -> [[plan-review-2026-11-13#d-q7]]
rel: implements -> [[plan-review-2026-11-13#lead]]
rel: derives-from -> [[bsd-pop-r4-d1614a8#x4]]

| item | change | anchor |
|---|---|---|
| D-Q2: 25.1 ships alone in 0.83.0 | the 26.7 / plan-27 order is waived for 25.1 on the record; `#ordering` and `#approval-order` amended; 25.1's header and its 26.7 edge amended | [[#ordering]], [[#approval-order-amended]], [[task-25.1-recall-hook-byte-budget#rev-dq2]] |
| D-Q2 + L15 + D-Q6 + L39 + L44: revision 8 becomes 25.1b | new task (drafting): R12-R14 / AC-16-AC-18 from the 25.1 branch at `69da299`, with amends to 25.1 R3, R8, R9, AC-9 and AC-14 by name; `depends-on 10.3`; the kind-label clause restated so 10.6 adds labels later (no 10.6 edge); the `still in play` line owned here with two member kinds; R0 per-leg timing and R15 under L44's band; plan-2's #s-2 / #m-4 riders | [[#tasks]], [[task-25.1b-hook-output-ladder-and-spill]] |
| L19, L34, L43: 25.2 | an R0 replay of the gate over the labelled and R12 explicit uses before any build, with L34's bands; the else-branch is pre-decided (not built; bug-165 to the T3 backlog) | [[task-25.2-thin-prompt-gate#rev-round-4]] |
| L16, L43: 25.3 | R7's repeat memory moves to `stm/<session>.emitted/helix.json` and resets at 10.3's marker; the helix half depends on 10.3 and drops with 25.2 if L43 fires; the STM half always builds | q6, [[task-25.3-stm-ref-admission-and-helix-repeat#rev-round-4]] |
| L42, L24, D-Q7, bsd-pop-r4 X4: 25.4 / 25.5 | closed as superseded by 16.5 (its R3 floor; L32). Under the floor nothing of either task remains to build. Their premise, "every agent grep reaches `rmx grep`", was false while `learn.off` exists (L24). bug-167 and bug-174 close when 16.5 lands. The reopen trigger is no longer 25.5 R4's queued re-measure: L49 O-4 moved it to task 16.4's report ([[task-16.4-measurement]], its `#r4-reopen` section; a doc-level link, so master's gate does not depend on merge order). The closing lines in the two task files are written by their owner | [[#tasks]], [[#acceptance-amended]], [[#non-goals]] |
| D-Q5: plan-24 D1 superseded | "before plan-24" reads as before plan-24's re-plan; no plan-25 task waits on the mod | [[#approval-order-amended]] |
| plan acceptance | the `fixed` list amended, and the cliquedb bus reply for bug-167 named | [[#acceptance-amended]] |
| status | plan stays `approved` for 25.1-25.3. 25.1b is `drafting` and needs its own ch-bsd round and `approved` before it builds (the d9co route) | [[#tasks]] |

## Revision round 7 (2026-11-13, ch-bsd joint spec review r1; lead ruling L54) {#rev-round-7}

rel: derives-from -> [[bsd-spec-t3ab-ff1d453-369e0b5]]
rel: implements -> [[plan-review-2026-11-13#lead]]

| finding | change | anchor |
|---|---|---|
| M9 pre-L49 reopen trigger | the bug-174 reopen trigger is task 16.4's report (L49 O-4), not 25.5 R4's re-measure | [[#rev-round-6]] |
| r2 m6 the 16.4 anchor exists only on spec-wave-t56 | the link is doc-level, with the section named in a code span | [[#rev-round-6]] |
| M9 bug-182's split case had no status | under O5's split, R15 fixes the controllable share and bug-182 stays open on the T4 backlog for the wait share | [[#acceptance-amended]] |
| B1, S1-S5, M3-M5 (25.1b), S10 and M4 (25.2) | folded in each task | [[task-25.1b-hook-output-ladder-and-spill#rev-round-1]], [[task-25.2-thin-prompt-gate#rev-round-5]] |

## Approval (2026-11-14, d9co) {#approval-2026-11-14}

| decision | basis | status |
|---|---|---|
| The spec-wave revisions in this file are approved by the lead on the user's pattern (d9co) after ch-bsd bsd-spec-t3ab r4 CLEAN (2026-11-13/14) | `workflow/bullshit/2026-11-14-0015-spec-t3ab-r4.md` (CLEAN, 0B/0S/0M, over `spec-wave-t3a` up to `97dc7fa`) | the plan stays `approved` |

rel: derives-from -> [[bsd-spec-t3ab-r4-451112c-29ad4a5]]
