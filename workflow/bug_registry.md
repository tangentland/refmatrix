---
gmd: "0.1"
id: bug_registry
title: "Bug Registry — known bugs, root causes, and fixes"
tags: [process, bugs, governance]
metadata:
  node_type: registry
---

# Bug Registry {#root}

Curated log of bugs encountered and fixed — sibling to the mock and deferral registries. Where
[[test_mock_registry]] classifies test-side mocks and [[deferral_registry]] tracks deferred
functionality, this registry captures **bugs**: what broke, why, and the fix — so the same mistake
is not re-derived across sessions. Managed the same way (curated, classified, GMD-linted);
`@ch-gap-master` keeps it current, `@ch-bsd` mines it for recurring cheap-fix patterns.

rel: part-of -> [[test_mock_registry]]

## When to log {#when}

The threshold is LOW — when in doubt, log it. Log an entry whenever:

- The user reports an error, bug, or problem ("doesn't work", "broken", "shows wrong X").
- A test, build, lint, or type check fails, or a runtime/import/type/syntax error occurs.
- You fix something that was broken, or change error-handling / validation logic.
- You edit the same file more than twice to get one thing right (a signal it was a bug).

**Before fixing:** search this registry first — the fix may already be known. If `rmx` is present,
`rmx memory search "<symptom>"` also surfaces past occurrences.

## Status {#status}

| Status | Meaning |
|--------|---------|
| `open` | Reproduced, not yet fixed |
| `fixed` | Fix landed + verified |
| `recurring` | Seen again after a prior fix — needs a durable/root fix |
| `withdrawn` | Judged not worth fixing (L577): `withdrawn: <reason>; reopen if <what would show it matters>`. Archived like `closed` |

## Registry {#registry}

One line per open bug; the ID links to its section in [[#details]]. Fixed and closed bugs are in [[#archived]]. Append a new bug as a row of [[#new]] (11 columns, last in this file); `scripts/bug-registry-tidy.py` folds it in. {#registry-how}

| ID | Opened | Release | Summary | Status | Fix | Seen | Family | Guard |
|----|----|----|----|----|----|----|----|----|
| bug-055 | 2026-09-20 | - | [An eval measured "the deployed path" through a store daemon running unknown,…](#bug-055) | open | - | 1 | daemon-concurrency | - |
| bug-075 | 2026-10-06 | - | [GMD section text that ranking reads is the section's first 8 body lines, capped at 500…](#bug-075) | open | - | 1 | retrieval-ranking | - |
| bug-086 | 2026-10-07 | - | [rmx grep on the GLOBAL store (~/.refmatrix) counts ~700 of its 1,087 relative learned…](#bug-086) | open | - | 1 | retrieval-ranking | - |
| bug-096 | 2026-10-08 | - | [rmx reingest --force on the refmatrix store (0.77.0, 2026-10-08 01:09-01:39) printed…](#bug-096) | fixed `7220124b` | `7220124b` | 1 | silent-failure | `tests/test_reingest.py::test_reingest_exits_1_naming_each_failed_step` |
| bug-097 | 2026-10-08 | - | [rmx embed / the reingest embed pass / the as-memory drain fail with Error: timed out…](#bug-097) | open | - | 1 | budget-latency | - |
| bug-099 | 2026-10-14 | - | [A SIGKILL of the daemon mid-drain of the grep learn queue loses the drained batch…](#bug-099) | open | - | 1 | other | - |
| bug-100 | 2026-10-14 | - | [With two Claude sessions on one project, scan-prompt's STM enrichment…](#bug-100) | open | - | 1 | daemon-concurrency | - |
| bug-102 | 2026-10-14 | - | [_GREP_VALUE_FLAGS treats --context as taking a space-separated value, but BSD grep 2.6.0…](#bug-102) | open | - | 1 | retrieval-ranking | - |
| bug-103 | 2026-10-14 | - | [A background subagent's tool calls are recorded into the PARENT session's STM: during…](#bug-103) | fixed `84960a77` (tests `8ca6ce09`, `ad3aaa2e`; merged with fix-g4 after bsd-331's confirm) | - | 2 | memory-session | - |
| bug-104 | 2026-10-14 | - | [STM focus admits truncated identifiers from the agent's own inline scripts as concepts:…](#bug-104) | fixed `84960a77` (tests `8ca6ce09`, `ad3aaa2e`; merged with fix-g4 after bsd-331's confirm) | - | 2 | memory-session | - |
| bug-106 | 2026-10-14 | - | [Grep-learn evidence is written with a plain INSERT and no key: two identical learns…](#bug-106) | open | - | 1 | graph-consistency | - |
| bug-107 | 2026-10-14 | - | [Protected grep-learned rows are deleted outside plan-22's audited path: sync's GMD…](#bug-107) | open (scheduled →…) | - | 1 | graph-consistency | - |
| bug-119 | 2026-10-15 | - | [A facts.log line that is not valid JSON is dropped without a count or a log line by both…](#bug-119) | open | - | 1 | silent-failure | - |
| bug-120 | 2026-10-15 | - | [A LEGACY (pre-0.78.3, kindless) edge event resolves to different concept kinds on the…](#bug-120) | open (no production caller of…) | - | 1 | graph-consistency | - |
| bug-121 | 2026-10-15 | - | [bug-117 residue: on a facts.log written before 0.78.3, the legacy rule rebuilds DOC-held…](#bug-121) | open | - | 1 | graph-consistency | - |
| bug-123 | 2026-10-15 | - | [Store.rebuild_entities_indexes swallows a CHECKPOINT error with a bare except Exception:…](#bug-123) | open | - | 1 | silent-failure | - |
| bug-124 | 2026-10-15 | - | [replica merge never copies the derived tables (derive_, pagerank, coref_resolutions,…](#bug-124) | open | - | 1 | other | - |
| bug-136 | 2026-10-19 | - | [Store(read_only=True) on a store with NO snapshot silently resolves to the WRITER's own…](#bug-136) | open | - | 1 | daemon-concurrency | - |
| bug-165 | 2026-11-08 | - | [Bare-ack prompts ("a - next", "yes next") get ~500 tokens of unrelated savestate «NEXT»…](#bug-165) | open | - | 1 | retrieval-ranking | - |
| bug-167 | 2026-11-08 | - | [rmx grep -n "B0/group_key" file → Error: grep: BRE escape '/' is not supported (pass -E…](#bug-167) | open | - | 2 | retrieval-ranking | - |
| bug-169 | 2026-11-08 | - | [.venv-eval/bin/rmx install-hooks --apply --force in the dev tree (2026-11-08) →…](#bug-169) | open | - | 1 | generated-config | - |
| bug-180 | 2026-11-09 | - | [Every rmx grep call in cliquedb printed # rmx grep fallback via rg (cliquedb item 5, bus…](#bug-180) | open | - | 1 | graph-consistency | - |
| bug-182 | 2026-11-09 | - | [scan-prompt --timeout 5 (the UserPromptSubmit hook) overruns its 5 s: on 2026-11-08/09,…](#bug-182) | open | - | 1 | budget-latency | - |
| bug-185 | 2026-11-09 | - | [The live store's longest _store_lock holds are GMD re-ingests, not the sync --since runs…](#bug-185) | open | `7aed8df` | 1 | budget-latency | - |
| bug-186 | 2026-11-09 | - | [A facts.log replay drops entity_links tf weights the catalog holds: on the direct GMD…](#bug-186) | open | - | 1 | graph-consistency | - |
| bug-194 | 2026-11-10 | - | [Under load (~108), daemon.call(root, "ingest_gmd_status", timeout=10) raised…](#bug-194) | open | - | 1 | budget-latency | - |
| bug-201 | 2026-11-10 | - | [rmx sync (daemon route) never shows its (daemon) suffix: console.print(f"...…](#bug-201) | open | - | 1 | graph-consistency | - |
| bug-203 | 2026-11-10 | - | [With a daemon up, rmx sync -i <path> sends purge_path to the read-only replica, because…](#bug-203) | open | - | 1 | daemon-concurrency | - |
| bug-210 | 2026-11-10 | - | [Follow-ups from ch-bsd 26.2 r3 ((bsd-task-26.2-r3-remedy-b8f920a)) (MEH, merged GO):…](#bug-210) | open | - | 1 | silent-failure | - |
| bug-213 | 2026-11-11 | - | [rmx ingest-gmd --as-memory given a FILE or a SUBDIR of the memdir misjudges the 26.4…](#bug-213) | open | - | 1 | graph-consistency | - |
| bug-218 | 2026-11-13 | - | [reinforcement.py reads reinforces/contradicts edges reversed: it treats…](#bug-218) | open (suspected — channel is off…) | - | 1 | graph-consistency | - |
| bug-219 | 2026-11-13 | - | [linkage_evidence rows outlive the edges and entities they describe: of 36,121 rel:…](#bug-219) | open | - | 2 (2026-12-02, perf-consolidate C2: 1,912,593 of 2,192,643 evidence rows orphaned, 87.2%; 46,040 concept-side orphans survive `vacuum`) | graph-consistency | - |
| bug-220 | 2026-11-13 | - | [A memory dir ingested WITHOUT --as-memory (rmx ingest-gmd <memdir>, or any doc walk…](#bug-220) | open | - | 1 | graph-consistency | - |
| bug-221 | 2026-11-13 | - | [Re-ingesting a GMD doc whose rel: line CHANGED (e.g. derives-from → related-to) keeps…](#bug-221) | open | - | 1 | graph-consistency | - |
| bug-222 | 2026-11-13 | - | [rmx grep rejects a pattern that begins with - even after --: printf 'an---n' / rmx grep…](#bug-222) | open | - | 1 | retrieval-ranking | - |
| bug-223 | 2026-11-13 | - | [Store.content_rank's reinforcement boost (the RMX_BOOST_REINFORCE block, store.py…](#bug-223) | open | - | 1 | silent-failure | - |
| bug-226 | 2026-11-13 | - | [A daemon-down rmx reingest prints rmx: warning: memory-partition probe failed (… Binder…](#bug-226) | open | `1919764` | 1 | daemon-concurrency | - |
| bug-233 | 2026-11-14 | - | [The STM digest's git milestones carry the wrong diffstat and the wrong label. Session…](#bug-233) | fixed `84960a77` (tests `8ca6ce09`, `ad3aaa2e`; merged with fix-g4 after bsd-331's confirm) | - | 2 | memory-session | - |
| bug-234 | 2026-11-14 | - | [rmx query returns an empty set, with no message, for a term whose concept does not…](#bug-234) | open | - | 1 | silent-failure | - |
| bug-236 | 2026-11-14 | - | [PQL Difference(a, b, c) and Xor(a, b, c) silently drop every argument after the second…](#bug-236) | open | - | 1 | retrieval-ranking | - |
| bug-237 | 2026-11-14 | - | [Query cost: every DSL NOT rebuilds the whole partition's id set (SELECT id FROM entities…](#bug-237) | open | - | 1 | budget-latency | - |
| bug-243 | 2026-11-14 | - | [The installed scan-prompt hook (--rank ppr) rebuilds the whole adjacency on EVERY…](#bug-243) | open (scheduled →…) | - | 1 | budget-latency | - |
| bug-246 | 2026-11-14 | - | [len() of a pyroaring BitMap64 fragment counts every container (2.9 ms on the live…](#bug-246) | open (scheduled (plan-30 30.5,…) | `6676f39` | 1 | budget-latency | - |
| bug-247 | 2026-11-14 | - | [A rebuild from facts.log brings back purged evidence of a file that still exists:…](#bug-247) | open (scheduled →…) | - | 2 | graph-consistency | - |
| bug-248 | 2026-11-14 | post-mod | [Store.transaction() rolls back the catalog only: facts.log events appended inside it and…](#bug-248) | open (deferred: post-mod under…) | - | 2 | graph-consistency | - |
| bug-251 | 2026-11-14 | - | [After 0.84.0's forced reingest the AC-6 recount (2026-11-15,…](#bug-251) | open | - | 1 | graph-consistency | - |
| bug-259 | 2026-11-15 | - | [dump_catalog_to_log (facts.log compaction) leaves orphan evidence out of the new log…](#bug-259) | open | - | 2 (2026-12-02, perf-consolidate C2: 1,912,593 of 2,192,643 evidence rows orphaned, 87.2%; 46,040 concept-side orphans survive `vacuum`) | graph-consistency | - |
| bug-260 | 2026-11-15 | - | [_apply_event_body does not apply rel_evidence_clear, so a replica keeps rel: evidence…](#bug-260) | open | - | 1 | graph-consistency | - |
| bug-261 | 2026-11-15 | - | [atlftpd's .refmatrix/ is untracked and NOT ignored (catalogs, STM rings, the helix…](#bug-261) | open | - | 1 | generated-config | `test_git_hooks_and_store_guard.py` (bug-261 tests) |
| bug-262 | 2026-11-15 | - | [_apply_event_body does not apply pending_refs_clear either (bug-260's sibling):…](#bug-262) | open | - | 1 | graph-consistency | - |
| bug-263 | 2026-11-15 | post-mod | [Removal manifests under .refmatrix/removal/ have no retention: nothing prunes them…](#bug-263) | open (post-mod) | - | 1 | other | - |
| bug-265 | 2026-11-15 | - | [Store.link_part_of writes part-of edges (memory → memory, from subject_ memories) with…](#bug-265) | open | - | 1 | graph-consistency | - |
| bug-266 | 2026-11-15 | post-mod | [The .sh twin: a protected learner doc row sits beside the ingest's code row for the same…](#bug-266) | open (post-mod) | `7ceedb4` | 1 | other | - |
| bug-281 | 2026-11-15 | - | [rmx grep without ripgrep counts a symlink's hits as 0: on the mini (no rg on PATH)…](#bug-281) | open | - | 1 | test-isolation | - |
| bug-282 | 2026-11-15 | - | [test_mcp_session_pointer::test_owner_is_the_nearest_claude_ancestor_when_claude_pid_is_un…](#bug-282) | open | - | 1 | test-isolation | - |
| bug-289 | 2026-11-18 | - | [No test runs the hub's own lifecycle: nothing starts a real Hub.run(), serves through it…](#bug-289) | open | - | 1 | test-isolation | - |
| bug-291 | 2026-11-18 | - | [tests/test_grep_flags.py:160,243-294 swaps sys.stdin by plain assignment (_sys.stdin =…](#bug-291) | open | - | 1 | test-isolation | - |
| bug-298 | 2026-11-19 | - | [tests/test_models_offline.py::test_the_hub_constant_is_restored fails on the local lane…](#bug-298) | recurring | `d6c2a36a` | 2 | test-isolation | - |
| bug-305 | 2026-11-23 | - | [56 of the 213 tier_unit test files spawn a process or connect to a unix socket at…](#bug-305) | open | - | 1 | other | - |
| bug-306 | 2026-11-23 | - | [memory recall --fuse --rerank skipped its rerank on 2 of 120 LongMemEval questions with…](#bug-306) | open | - | 2 | budget-latency | - |
| bug-312 | 2026-11-24 | - | [tests/test_task25_1_recall_budget.py::test_ac4d_rows_parity_replica_on_and_off(replica-on…](#bug-312) | open | `83a1adbf` | 5 | graph-consistency | - |
| bug-313 | 2026-11-24 | - | [content_rank(kinds=('memory','doc')) (and --kinds memory,doc) misses doc bodies: a doc's…](#bug-313) | open | - | 1 | graph-consistency | - |
| bug-314 | 2026-11-24 | - | [A memory written by plain rmx memory add (not a GMD file through the bridge) has no…](#bug-314) | open | - | 1 | retrieval-ranking | - |
| bug-315 | 2026-11-24 | - | [After bug-301, content_terms still keeps a sentence-final period: '… in Tokyo.' →…](#bug-315) | open | - | 1 | retrieval-ranking | - |
| bug-317 | 2026-11-24 | - | [A plain rmx memory dedup on the live dev catalog would fold 403 body-term concepts into…](#bug-317) | open | - | 1 | graph-consistency | - |
| bug-320 | 2026-11-25 | - | [rmx save-state --commit runs git add -A (src/refmatrix/cli.py save-state, _ss_sh(("git",…](#bug-320) | open | - | 1 | memory-session | - |
| bug-322 | 2026-11-25 | - | [After a deploy, the hub did not restart on the version handshake within 90 s (0.85.0 and…](#bug-322) | open | - | 3 | daemon-concurrency | - |
| bug-323 | 2026-11-25 | - | [rmx memory recall "<phrase>" --k 3 misses a memory whose body holds the phrase verbatim,…](#bug-323) | open | - | 1 | retrieval-ranking | - |
| bug-324 | 2026-11-25 | - | [enforce-test-to-file.sh blocks a command that only READS a test log whose name contains…](#bug-324) | open | - | 1 | generated-config | - |
| bug-327 | 2026-11-25 | - | [tests/test_task3_6_r9_remedy.py::test_no_site_words_a_daemon_transport_error_itself…](#bug-327) | open | - | 1 | silent-failure | - |
| bug-333 | 2026-11-26 | - | [ch-bsd i1b3 r1 S3 (2026-11-26): <store>/stm/hook_failures.jsonl is never reaped and sits…](#bug-333) | fixed `47f8baf2` (33.2: hook_failures rotates through the ledger helper under its lock; bsd-0940 closed i1b3-r1-S3) | - | 1 | silent-failure | prose-only |
| bug-337 | 2026-11-26 | - | [lead, 2026-11-26, while measuring load: /usr/bin/grep -rnHiF -e Used <root> at 100% CPU…](#bug-337) | open | - | 1 | budget-latency | prose-only |
| bug-342 | 2026-11-26 | - | [red-h1c1, 2026-11-26 (while fixing bug-338): the hook render does not call…](#bug-342) | open | - | 1 | memory-session | prose-only |
| bug-343 | 2026-11-26 | - | [align-row5, 2026-11-26 (spec alignment, row 5): save-state's lint leg returns standing…](#bug-343) | open | - | 1 | silent-failure | prose-only |
| bug-350 | 2026-11-27 | - | [green-311r6, 2026-11-27 (31.1 R6, F6): purge_entity's tracked_files delete never runs:…](#bug-350) | open | - | 1 | graph-consistency | - |
| bug-354 | 2026-11-29 | - | [bsd-311r6's confirm-lite on the R6 fold (((bsd-311r6-c-b780f4a4)) c-S1), from reading…](#bug-354) | open | - | 1 | memory-session | - |
| bug-371 | 2026-11-29 | - | [bsd-m3 (G32 confirm-lite, ((bsd-m3-g32-confirm-0d49675c)) m3-S3, m3-M1 to m3-M7): claims…](#bug-371) | fixed `e9de4112` | fix-g23 `e9de4112` | 1 | docs-process | prose-only |
| bug-372 | 2026-11-29 | - | [probe-m2 (M2, ((measurement-m2-cross-partition-rel-2026-11-29)) C2c, C2e): a project…](#bug-372) | open | - | 1 | graph-consistency | prose-only |
| bug-373 | 2026-11-29 | - | [probe-m2 (M2, #incidental): for one unresolved rel: line the ingest report says…](#bug-373) | open | - | 1 | other | - |
| bug-385 | 2026-11-29 | - | [bsd-311 r1 M1 (((bsd-311-r1-2a88057d))): the lint skips a refused doc's own ((…)) and…](#bug-385) | open | - | 1 | other | prose-only |
| bug-386 | 2026-11-29 | - | [bsd-311 r1 M2 (((bsd-311-r1-2a88057d))): rmx ingest on a previously ingested doc that is…](#bug-386) | open | - | 1 | graph-consistency | prose-only |
| bug-390 | 2026-11-29 | - | [bsd-0890 r1 S4 (2026-11-29): an asked ledger row (instructions._row) carries no…](#bug-390) | open | - | 1 | other | prose-only |
| bug-395 | 2026-11-29 | - | [bsd-0890's confirm on 3d7f3102 (C1, OPEN 0890-c-C1, 2026-11-29): a subagent whose cwd is…](#bug-395) | open | - | 1 | other | prose-only |
| bug-396 | 2026-11-29 | - | [the lead, 2026-11-29 20:10 PST: build-h1c2 (a background subagent) sat 88 min on one…](#bug-396) | open | - | 1 | budget-latency | prose-only |
| bug-397 | 2026-11-29 | - | [the lead, 2026-11-29 20:09 PST: scripts/utilization.py watch reports slots: 1:busy ……](#bug-397) | fixed `1856ee8d` | - | 2 | other | `test_agent_limits.py::test_snapshot_reads_a_slot_busy_only_for_lane_work` |
| bug-399 | 2026-11-30 | - | [tests/test_instruction_checks.py::test_registry_rule_waits_for_window_two fails on…](#bug-399) | open | - | 1 | docs-process | test_instruction_checks.py::test_regist… |
| bug-402 | 2026-12-01 | - | [agent-defs' report (2026-11-30): scripts/merge-master.sh merged the clone's local…](#bug-402) | open | - | 1 | docs-process | prose-only |
| bug-423 | 2026-12-01 | - | [D23's count at 29.5's merge (2026-11-30): after src/refmatrix/cli.py left the tree and…](#bug-423) | open | - | 1 | graph-consistency | prose-only |
| bug-426 | 2026-11-30 | - | [bsd-267 M2 (((bsd-267-257fe8f6#m2))): _op_memory_index_graph's writer fallback…](#bug-426) | open | - | 1 | daemon-concurrency | prose-only |
| bug-429 | 2026-11-30 | - | [bsd-267 M5 (((bsd-267-257fe8f6#m5))): AC-B3's "commit still lands" leg is not asserted…](#bug-429) | open | - | 1 | budget-latency | prose-only |
| bug-440 | 2026-12-01 | - | [The dev-tree merge gate fails…](#bug-440) | open | - | 1 | test-isolation | prose-only |
| bug-442 | 2026-12-01 | - | [bsd-h1c3 (partial, S2): an amended or superseding practice unit is compiled with its…](#bug-442) | open | - | 1 | silent-failure | prose-only |
| bug-445 | 2026-12-01 | - | [bsd-h1c3 (partial, MEH): a timed-out check exception test kills only sh and leaks the…](#bug-445) | open | - | 1 | budget-latency | prose-only |
| bug-448 | 2026-11-30 | - | [The 0.90.1 deploy's git merge --ff-only in ~/refmatrix (2026-11-30) ran the deploy…](#bug-448) | recurring | - | 3 | generated-config | prose-only |
| bug-449 | 2026-11-30 | - | [After the 0.90.1 deploy the global store reports "derive(global): gmd derived by code…](#bug-449) | open | - | 1 | memory-session | prose-only |
| bug-450 | 2026-11-30 | - | [POP row 4b (the builder and runner agent definitions, 0.90.0, deployed in 0.90.1) left…](#bug-450) | open | - | 1 | other | prose-only |
| bug-451 | 2026-11-30 | - | [The full suite takes ~90 min on the full-suite slot (full-0901 1:34:29; build-1j4's base…](#bug-451) | open | - | 1 | budget-latency | prose-only |
| bug-453 | 2026-11-30 | - | [The 1j4 merge (831a59b6, a test fold that moved 100 files' tests into 37 feature files)…](#bug-453) | open | - | 1 | generated-config | prose-only |
| bug-454 | 2026-11-30 | - | [seen-failing passes a row of test_foo and AC-3 (short name, file in its section) and a…](#bug-454) | fixed `28b5a304` | `a3f9edca` | 1 | test-isolation | `tests/test_instruction_checks.py::test_builtin[seen-failing/test-named-in-table-row-ac-cell]` and its 3 siblings |
| bug-455 | 2026-11-30 | - | [seen-failing reports "names no error" for a line naming its mutant and log (b6551c53…](#bug-455) | open | - | 1 | docs-process | prose-only |
| bug-458 | 2026-11-30 | - | [bug-424/425/427/428/430/433/434/435 read open though fixed in 8982e089; bug-388 reads…](#bug-458) | open | - | 1 | docs-process | prose-only |
| bug-459 | 2026-11-30 | - | [RMX_SS_GRAPH_TIMEOUT_S=abc raises ValueError: could not convert string to float: 'abc'…](#bug-459) | open | - | 1 | budget-latency | prose-only |
| bug-460 | 2026-11-30 | - | [After the 0.90.1 deploy's serial rmx reingest --force (2026-11-30,…](#bug-460) | open | - | 1 | graph-consistency | prose-only |
| bug-463 | 2026-11-30 | - | [The fourth save-state of session 32c160d3 (2026-11-30, rmx save-state after 67441679)…](#bug-463) | open | - | 1 | silent-failure | prose-only |
| bug-465 | 2026-12-01 | - | [Row 1m's AC-11 probe (green-1m, a real claude -p foreground agent): all 6 calls counted,…](#bug-465) | open | - | 1 | other | tests/test_agent_limits.py (background… |
| bug-468 | 2026-12-01 | - | [the process texts still say a bug fix's brief NAMES its tests and the agent writes them…](#bug-468) | withdrawn: L613 (the user, 2026-12-08) rules that the lead writes no tests, so the texts' 'the brief names any test, the agent writes it' is the rule and L418's wording this row asked for is superseded; reopen if a ruling gives the lead a bug fix's tests again | - | 1 | docs-process | prose-only |
| bug-469 | 2026-12-01 | - | [merging master into a task clone trips fixed-is-reachable on bug-registry rows the merge…](#bug-469) | fixed `a3f9edca` | `a3f9edca` | 5 | generated-config | `tests/test_instruction_checks.py::test_builtin[fixed-is-reachable/branch-into-master-sha-off-history]` |
| bug-471 | 2026-12-01 | - | [24.0's hook-cost harness (green-240's runs, 2026-12-01) wrote into the user's LIVE…](#bug-471) | open | `5ae44cea` | 2 | test-isolation | prose-only |
| bug-483 | 2026-12-01 | - | [bug-476's fix (03ad49cf) writes <store>/curator_said/<session>.sha once per session that…](#bug-483) | open | - | 1 | other | prose-only |
| bug-484 | 2026-12-01 | - | [green-242a's summary (#open, 2026-12-01): tools/split_maps/cli.json still lists under…](#bug-484) | open | - | 1 | docs-process | prose-only |
| bug-485 | 2026-12-01 | - | [green-242's census (task 24.2 GREEN, 2026-12-01): embed_start, ingest_path_start,…](#bug-485) | open | - | 1 | daemon-concurrency | prose-only |
| bug-486 | 2026-12-01 | - | [merging green-242 (task 24.2, 2026-12-01): the commit hook's seen-failing named 5…](#bug-486) | withdrawn: seen once (2026-12-01) and 0.93.0, 0.93.1 and 0.93.2 passed without a second sighting (L599); reopen if a merge's report again names only some of its problems | - | 1 | docs-process | prose-only |
| bug-488 | 2026-12-01 | - | [full-0904 (ch-runner, brief limits: … lane_runs=1) started the one full-suite run its…](#bug-488) | open | chg-lc `2eb6b3b2` (0.94.0, row lc) | 4 | other | tests/test_agent_limits.py::test_at_the_lane_limit_only_a_further_lane_start_is_denied |
| bug-492 | 2026-12-01 | - | [the session start after a /clear (2026-12-01) said rmx handoff: 70 compaction hook…](#bug-492) | recurring | - | 3 | generated-config | tests/test_hook_wiring.py::test_agent_c… |
| bug-493 | 2026-12-02 | - | [red-2610's lane run red-2610-base-supersedes at 2afb9323 (master ac5c4b26 under it):…](#bug-493) | fixed `25905d66` | fix-g8 `25905d66` | 1 | test-isolation | tests/test_memory_index.py::test_no_second_supersedes_mapper_in_src |
| bug-495 | 2026-12-02 | - | [rmx rules check: gmd-lint fail (commit check, commit 6f9e79f): (dangling-doc)…](#bug-495) | open | `db820132` | 1 | docs-process | prose-only |
| bug-501 | 2026-12-02 | - | [measured by perf-slowverbs, workflow/measurements/slow-verbs-2026-12-02.md (branch…](#bug-501) | open | - | 1 | silent-failure | prose-only |
| bug-502 | 2026-12-02 | - | [bsd-fix499 (workflow/bullshit/2026-12-02-bsd-fix499-e929ccac.md #fix-list), fix list…](#bug-502) | open | - | 1 | budget-latency | prose-only |
| bug-503 | 2026-12-02 | - | [bsd-fix499 (workflow/bullshit/2026-12-02-bsd-fix499-e929ccac.md #fix-list), fix list…](#bug-503) | open | - | 1 | budget-latency | prose-only |
| bug-504 | 2026-12-02 | - | [bsd-fix499 (workflow/bullshit/2026-12-02-bsd-fix499-e929ccac.md #fix-list), fix list…](#bug-504) | open | - | 1 | graph-consistency | prose-only |
| bug-505 | 2026-12-02 | - | [bsd-fix498 (workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md) or fix-498's summary…](#bug-505) | open | - | 1 | silent-failure | prose-only |
| bug-506 | 2026-12-02 | - | [bsd-fix498 (workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md) or fix-498's summary…](#bug-506) | open | - | 1 | budget-latency | prose-only |
| bug-508 | 2026-12-02 | - | [bsd-fix498 (workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md) or fix-498's summary…](#bug-508) | open | - | 1 | graph-consistency | prose-only |
| bug-509 | 2026-12-02 | - | [bsd-fix498 (workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md) or fix-498's summary…](#bug-509) | open | - | 1 | daemon-concurrency | prose-only |
| bug-510 | 2026-12-02 | - | [bsd-fix498 (workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md) or fix-498's summary…](#bug-510) | open | - | 1 | daemon-concurrency | prose-only |
| bug-511 | 2026-12-02 | - | [bsd-fix498 (workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md) or fix-498's summary…](#bug-511) | open | - | 1 | daemon-concurrency | prose-only |
| bug-514 | 2026-12-02 | - | [green-244's summary #open item 4: the mod's callVerb picks a route mode from…](#bug-514) | open | - | 1 | other | prose-only |
| bug-515 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c1 (C1):…](#bug-515) | open | - | 1 | budget-latency | prose-only |
| bug-516 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c3 (C3):…](#bug-516) | open | - | 1 | budget-latency | prose-only |
| bug-517 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c4 (C4):…](#bug-517) | open | - | 1 | budget-latency | prose-only |
| bug-518 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c5 (C5):…](#bug-518) | open | - | 1 | budget-latency | prose-only |
| bug-519 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c6 (C6):…](#bug-519) | open | - | 1 | budget-latency | prose-only |
| bug-520 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c7 (C7):…](#bug-520) | open | - | 1 | budget-latency | prose-only |
| bug-521 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c8 (C8):…](#bug-521) | open | - | 1 | memory-session | prose-only |
| bug-522 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c9 (C9):…](#bug-522) | open | - | 1 | docs-process | prose-only |
| bug-523 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c10 (C10):…](#bug-523) | open | - | 1 | other | prose-only |
| bug-524 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c11 (C11):…](#bug-524) | open | - | 1 | daemon-concurrency | prose-only |
| bug-525 | 2026-12-02 | - | [perf-consolidate workflow/measurements/consolidation-inventory-2026-12-02.md #c12 (C12):…](#bug-525) | open | - | 1 | budget-latency | prose-only |
| bug-526 | 2026-12-02 | - | [the lead, asked "do you use rmx to find the callers of functions?": rmx query…](#bug-526) | open | - | 1 | graph-consistency | prose-only |
| bug-527 | 2026-12-02 | - | [read while answering Q204 (a nightly tldr refresh from the hub): Scheduler._run starts…](#bug-527) | open | - | 1 | silent-failure | prose-only |
| bug-529 | 2026-12-02 | - | [arch-1q (17.2a spec, Q-c), confirmed by the lead in ingest._ingest_path_inner:…](#bug-529) | open | - | 1 | graph-consistency | prose-only |
| bug-530 | 2026-12-02 | - | [arch-1q (17.2a spec, finding 2): scheduler.load_schedule returns {} for an unreadable…](#bug-530) | open | - | 1 | silent-failure | prose-only |
| bug-531 | 2026-12-02 | - | [the user's rmx tldr-warm . --semantic (2026-12-02 17:44): during tldr semantic index the…](#bug-531) | open | - | 1 | other | prose-only |
| bug-536 | 2026-12-03 | - | [bsd-0910's release pass (((bsd-0910-fb4ae5f9))): verbs_host.py marks a class-None write…](#bug-536) | open | - | 1 | daemon-concurrency | prose-only |
| bug-537 | 2026-12-03 | - | [bsd-0910's release pass (((bsd-0910-fb4ae5f9))): fix-487's open_agents takes 0.47-0.59 s…](#bug-537) | open | - | 1 | budget-latency | prose-only |
| bug-538 | 2026-12-03 | - | [green-0910b1 (0910-B1's GREEN) read it: daemon._read_with_fallback closes the snapshot…](#bug-538) | fixed `a4ace0b0` | - | 1 | silent-failure | tests/test_read_path_partition_and_budget.py::test_a_failed_… |
| bug-541 | 2026-12-04 | 0.91.0 | [after fseventsd was restarted (L473, Q219), rmx stats --stale listed…](#bug-541) | open | fix-541 | 2 | graph-consistency | `test_stats_stale_lists_an_edited_doc_until_its_sync` |
| bug-543 | 2026-12-04 | 0.91.0 | [draft-2610: the store holds four legacy feedback rows beside the proper ids…](#bug-543) | open | - | 1 | memory-session | prose-only |
| bug-548 | 2026-12-04 | - | [SessionStart: "rmx rules: dispatcher failed 11 times ... rules fire PreToolUse:…](#bug-548) | fixed `25905d66` | fix-g8 `25905d66` | 3 | other | tests/test_agent_limits.py::test_a_limits_line_of_zero_or_a_bad_value_keeps_the_rules_running |
| bug-552 | 2026-12-07 | - | [estimate_tokens (chars / 4) estimates 11,111 tokens for the five prose renderings that…](#bug-552) | open | - | 1 | budget-latency | prose-only |
| bug-553 | 2026-12-04 | - | [rmx verb run rmx_context --session s --json with the daemon absent exits 4…](#bug-553) | open | - | 1 | other | prose-only |
| bug-554 | 2026-12-05 | - | [rmx graphify-warm <path> runs graphify <path>; graphify 0.7.16's main() answers error:…](#bug-554) | open | - | 1 | other | prose-only |
| bug-555 | 2026-12-05 | - | [rmx memory forget <id> on a file-backed memory is undone by the next bridge run: in a…](#bug-555) | open | - | 1 | memory-session | prose-only |
| bug-556 | 2026-12-05 | - | [The guardrail compiler (.claude/p20-0/compile_guardrails.py, every SessionStart) turns…](#bug-556) | open | - | 1 | memory-session | prose-only |
| bug-558 | 2026-12-05 | - | [Two headless probe sessions with the 24.5 mod (lead-245 7231e746) stalled mid-turn for…](#bug-558) | open | - | 1 | daemon-concurrency | prose-only |
| bug-559 | 2026-12-05 | - | [24.5 GREEN: the lane's test_mod_gates.py failure message held only the last 2,500…](#bug-559) | open | - | 1 | test-isolation | prose-only |
| bug-560 | 2026-12-07 | - | [arch-248's census (24.8 #rev-2026-12-06 rows 8, 9): .mcp.json is committed with an…](#bug-560) | open | - | 1 | generated-config | prose-only |
| bug-568 | 2026-12-06 | - | [bsd-0920 M1: the mod runs in series what the shell ran in parallel (prompt: observe 25 s…](#bug-568) | open | - | 1 | budget-latency | prose-only |
| bug-575 | 2026-12-07 | - | [green-0920o (d05f67d3): red-0920's mod/tests/outbox.test.ts outbox across stores…](#bug-575) | open | - | 1 | other | mod/tests/outbox.test.ts (the test… |
| bug-576 | 2026-12-06 | - | [confirm-0920 S1: bug-574's survivor check misses a line only in notes staged in the…](#bug-576) | open | - | 1 | docs-process | prose-only |
| bug-577 | 2026-12-06 | - | [confirm-0920 S2: no test fails when replay's save drops ifVersion (mutant O1, scratch…](#bug-577) | open | - | 1 | test-isolation | prose-only |
| bug-578 | 2026-12-06 | - | [confirm-0920 M1: attachContext (rules.ts:146-151) adds context to a {deny} answer: an…](#bug-578) | open | - | 1 | other | prose-only |
| bug-579 | 2026-12-06 | - | [confirm-0920 M2: the rules.ts:15-16 header says a held context is "never dropped…](#bug-579) | open | - | 1 | docs-process | prose-only |
| bug-580 | 2026-12-06 | - | [confirm-0920 (pre-existing): the rules leg allows on TransportUndialable…](#bug-580) | open | - | 1 | daemon-concurrency | prose-only |
| bug-581 | 2026-12-06 | - | [confirm-0920 (pre-existing): the outbox's caps (outbox_max_entries, the byte cap) count…](#bug-581) | open | - | 1 | silent-failure | prose-only |
| bug-582 | 2026-12-06 | - | [the lead, 2026-12-06, reading a copy of this store's catalog for memory-viascope…](#bug-582) | open | - | 1 | graph-consistency | prose-only |
| bug-583 | 2026-12-06 | - | [the lead, 2026-12-06: memory-viascope is in no fleet store (rmx partition list in all 9…](#bug-583) | open | - | 1 | docs-process | prose-only |
| bug-585 | 2026-12-06 | - | [leak-audit L4: the global store holds 4,739 learned grep rows from outside any store…](#bug-585) | open | - | 1 | memory-session | prose-only |
| bug-586 | 2026-12-06 | - | [bug-098 recurring (leak-audit L3): project rows land in session partitions: refmatrix…](#bug-586) | recurring | - | 2 | daemon-concurrency | tests/test_ingest_partition_yield_race.… |
| bug-589 | 2026-12-06 | - | [full-0920 and full-0910:…](#bug-589) | open | - | 2 | budget-latency | prose-only |
| bug-590 | 2026-12-06 | - | [scripts/utilization.py watch exits 3 every run on agent fix-0920b idle for 312 min on a…](#bug-590) | open | - | 1 | other | prose-only |
| bug-592 | 2026-12-06 | - | [the 0.92.0 live check's session (8ff1cca5, 2026-12-06 16:27): SessionStart…](#bug-592) | open | - | 2 | other | prose-only |
| bug-595 | 2026-12-06 | - | [arch-586's spec (Q246 q7, L522): a live rename of a partition that a daemon job holds…](#bug-595) | open | - | 1 | daemon-concurrency | prose-only |
| bug-596 | 2026-12-06 | - | [merging a ch-bsd report fails seen-failing (decb2c61): "a surviving mutant is recorded…](#bug-596) | withdrawn: does not reproduce at G11a's merge `4eea323f`: its seen-failing passes `decb2c61` (the first sighting, bsd-0930's report) and `a3cc04d2` (bsd-g11a's report); reopen if a report merge stops on its own finding again | - | 2 | docs-process | prose-only |
| bug-599 | 2026-12-06 | - | [the lead's recall-state, session 14886357 (2026-12-06): hook_failures.jsonl handoff…](#bug-599) | fixed `4b5b851c` | fix-g23 `4b5b851c` | 2 | other | tests/test_compaction_handoff.py::test_nudge_missing_transcript_is_a_failure_only_after_the_first_read |
| bug-602 | 2026-12-06 | - | [arch-6d (2026-12-06): scripts/merge-master.sh /Volumes/littlebig/refmatrix-arch-6d…](#bug-602) | open | - | 1 | docs-process | prose-only |
| bug-603 | 2026-12-06 | - | [fix-601's census (2026-12-06): helix.py swallows OSErrors silently: build_index's cache…](#bug-603) | fixed `a4ace0b0` | - | 1 | silent-failure | tests/test_helix.py::test_an_unreadable_… |
| bug-607 | 2026-12-07 | - | [bsd-0930b plan-24-S4 (2026-12-07): task-24.0's R4 AFTER run (once 24.6 deploys) is not…](#bug-607) | open | - | 1 | docs-process | prose-only |
| bug-608 | 2026-12-07 | - | [bsd-0930b 6d-M1 (2026-12-07): the wake's echo filter reads only the origin columns,…](#bug-608) | open | - | 1 | other | prose-only |
| bug-609 | 2026-12-07 | - | [bsd-0930b 6d-M2 (2026-12-07): the wake writes one hub cli.log row per wait, about 4,100…](#bug-609) | open | - | 1 | budget-latency | prose-only |
| bug-614 | 2026-12-07 | - | [fix-605's mini run (2026-12-07): tests/test_mod_gates.py fails 8 tests on the mini lane…](#bug-614) | fixed `2e139aaa` | - | 2 | test-isolation | prose-only |
| bug-615 | 2026-12-07 | - | [arch-331's facts.log count (2026-12-07, 33.1 Q-c): a concept's description is…](#bug-615) | open | - | 1 | graph-consistency | prose-only |
| bug-616 | 2026-12-07 | - | [arch-331's 33.1 Q-d (2026-12-07): a Lance vector delete inside a transaction() that…](#bug-616) | open | - | 1 | graph-consistency | prose-only |
| bug-624 | 2026-12-07 | - | [arch-cf1b's no-noise walk for CF2 (2026-12-07, at 72228fa5): rmx memory organise named…](#bug-624) | open | - | 1 | generated-config | prose-only (CF2 R10 when merged) |
| bug-627 | 2026-12-07 | - | [after-240 (24.0's AFTER run, 2026-12-07): the mod's turn-end summarize, rmx_focus, has a…](#bug-627) | open | - | 1 | budget-latency | prose-only |
| bug-628 | 2026-12-07 | - | [after-240 (24.0's AFTER run, 2026-12-07): the mod's health tick calls rmx_store_identity…](#bug-628) | open | - | 1 | budget-latency | prose-only |
| bug-629 | 2026-12-07 | - | [after-240 (24.0's AFTER run, 2026-12-07): with the mod's classes stood down, the largest…](#bug-629) | open | - | 1 | budget-latency | prose-only |
| bug-631 | 2026-12-07 | - | [arch-350's 35.0 D7 spec, 2026-12-07 (corrected by arch-350): on the merge of 8985f393 in…](#bug-631) | open | `215cd81f` | 2 | budget-latency | tests/test_instruction_checks.py::test_… |
| bug-632 | 2026-12-07 | - | [arch-331's 33.1 spec (Q-d, 2026-12-07): a Lance vector delete made inside a…](#bug-632) | open | - | 1 | graph-consistency | prose-only |
| bug-633 | 2026-12-07 | - | [fix-626 (2026-12-07): _read_with_fallback(private=True) still waits on the writer lock…](#bug-633) | open | - | 1 | daemon-concurrency | prose-only |
| bug-634 | 2026-12-07 | - | [fix-626 (2026-12-07): other cli-pool ops wait on the writer lock with no bound and run…](#bug-634) | fixed `62517c4b` | - | 2 | daemon-concurrency | tests/test_daemon_liveness.py::test_no_… |
| bug-643 | 2026-12-07 | - | [bsd-0931 M1 (2026-12-07): handoff.py:497-503: a failed flat-index line replace prints…](#bug-643) | open | - | 1 | memory-session | prose-only |
| bug-644 | 2026-12-07 | - | [bsd-0931 M2 (2026-12-07): the bug-208 guard SAVE_STATE_WRITERS names six functions and…](#bug-644) | open | - | 1 | memory-session | prose-only |
| bug-645 | 2026-12-07 | - | [bsd-0931 B2 (2026-12-07): L559 changed the ch-bsd pass rules and named ORCHESTRATION,…](#bug-645) | open | - | 2 | docs-process | prose-only |
| bug-647 | 2026-12-07 | - | [fix-642 open item 2 (2026-12-07): an uncomposed project whose agent definition carries a…](#bug-647) | open | - | 1 | generated-config | prose-only |
| bug-648 | 2026-12-07 | - | [bsd-0931, seen not rated (2026-12-07): tests/conftest.py:449-451, the repo_guard…](#bug-648) | fixed `0252af4f` | `0252af4f` | 1 | docs-process | prose-only |
| bug-649 | 2026-12-07 | - | [red-0931's census (2026-12-07, Q3): scripts/merge-master.sh:62-68 finds the dev…](#bug-649) | open | - | 1 | test-isolation | prose-only |
| bug-650 | 2026-12-07 | - | [green-0931's verify run green0931-verify (2026-12-07):…](#bug-650) | open | - | 2 | generated-config | tests/test_hooks.py::test_packaged_temp… |
| bug-651 | 2026-12-07 | - | [green-0931 open item 3 (2026-12-07): scripts/check-generated.sh's install-hooks --check…](#bug-651) | open | - | 1 | generated-config | prose-only |
| bug-652 | 2026-12-07 | - | [arch-350's census of rel: readers (2026-12-07, 35.0 risk 17):…](#bug-652) | open | - | 1 | silent-failure | prose-only |
| bug-653 | 2026-12-07 | - | [the lead's merge of wd-6b (bf890713, 2026-12-07): seen-failing failed on…](#bug-653) | open | - | 1 | other | prose-only |
| bug-657 | 2026-12-07 | - | [full-0931 at 822fe07e (2026-12-07): progress stalled at ~70% from 15:30 to 16:05 inside…](#bug-657) | open | - | 1 | budget-latency | prose-only |
| bug-658 | 2026-12-07 | - | [fix-pins (a teammate dispatched after 0.93.1's deploy), 2026-12-08T00:47:00Z:…](#bug-658) | open | - | 1 | generated-config | prose-only |
| bug-659 | 2026-12-07 | - | [the lead, 2026-12-07, answering the user's question whether the call graph is in the…](#bug-659) | open | - | 1 | graph-consistency | prose-only |
| bug-660 | 2026-12-07 | - | [window 1's review (the lead, 2026-12-07, ((window1-review-2026-12-07#asks))):…](#bug-660) | open | - | 1 | generated-config | `tests/test_instruction_units.py::test_scratch_store_under_a_temp_root[narrowed]`, `test_first_denies_fire_and_pass[dev-rmx-live-store]` |
| bug-661 | 2026-12-07 | - | [window 1's review (((window1-review-2026-12-07#asks))): deploy-from-master asked on 4…](#bug-661) | open | - | 1 | generated-config | `tests/test_instruction_units.py::test_deploy_fast_forward_to_master` |
| bug-662 | 2026-12-07 | - | [window 1's review (((window1-review-2026-12-07#asks))): add-all-shared-tree asked on git…](#bug-662) | open | - | 1 | generated-config | `tests/test_instruction_units.py::test_scratch_store_under_a_temp_root[narrowed]`, `test_first_denies_fire_and_pass[add-all-shared-tree]` |
| bug-663 | 2026-12-07 | - | [window 1's review (((window1-review-2026-12-07#asks))): test-output-to-file asked on 4…](#bug-663) | open | - | 1 | generated-config | `tests/test_instruction_units.py::test_first_denies_fire_and_pass[test-output-to-file]`, the unit's fixtures |
| bug-664 | 2026-12-08 | - | [fix-cc-m (2026-12-08, re-merge of fix-cc, its summary #a1-remerge):…](#bug-664) | open | - | 1 | generated-config | prose-only |

## Details {#details}

### bug-055 {#bug-055}

- **Opened:** 2026-09-20
- **Release:** -
- **Symptom:** An eval measured "the deployed path" through a store daemon running unknown, unsupervised, pre-0.66.3 code: `rmx daemon status` on `/Volumes/littlebig/memaware` read `code: unknown (ping carries no code path) [UNVERIFIED]`, `supervised: no`, while the run was being reported as 0.72.4. Restarting that daemon moved `scan-prompt` from hit@20 0.433 / MRR 0.230 to **0.444 / 0.257** — the eval had been reporting numbers for a version it did not run
- **Files:** `eval/memaware/retrieval_eval.py`, `eval/memaware/paths.py` (and every harness that shells out to `rmx` against a non-fleet store)
- **Root cause:** A benchmark store outside the supervised fleet keeps whatever daemon was last started by hand. The CLI routes through it, so the deploy the operator just verified (`rmx version -v`, `rmx hub status`) describes the FLEET, not the store under test. Nothing in the harness asserts the serving daemon's version, and `[UNVERIFIED]` is printed but not read
- **Fix:** OPEN — proposed: the Layer A / production harnesses assert the serving daemon's `code:` path and version before scoring, and REFUSE to score against `[UNVERIFIED]` or a version that is not the one under test. Same class as the fleet-wide version handshake (0.64.4) but for eval stores. Recorded in `eval/memaware/REPORT.md#remeasure-stale-daemon`
- **Status:** open 2026-09-20
- **Tags:** eval, daemon, deploy, measurement, unverified
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-075 {#bug-075}

- **Opened:** 2026-10-06
- **Release:** -
- **Symptom:** GMD section text that ranking reads is the section's first 8 body lines, capped at 500 chars — a section's body past line 8 is invisible to every text-scoring stage. Found by the 2026-10-06 co-location spike: on cliquedb (sections 2.6–31 KB), all 40 `lines`-construction losses had the gold section at low or ZERO query co-location because the verbatim query line sat past the cut; reading the full section from the file turned −40 into +19/−1 (`eval/spikes/2026-10-06-loc-coloc/`, `tldr_diag.log`, `cliq_grid3.log`)
- **Files:** `src/refmatrix/ingest_gmd.py:1004-1007` (`tldr = (title + body_lines[:8])[:500]`); consumers `src/refmatrix/embedder.py` `_extract_concept` (dense embed text for anchors) and `src/refmatrix/reranker.py` `collect_rerank_docs` → `window_doc` (bug-032's query-anchored window can only window inside those 500 chars)
- **Root cause:** `tldr` was introduced as a display/summary head and then reused as the ranking BODY (project_bodies_and_rerank_tuning gave anchors their `tldr` as section text) without lifting the cap
- **Fix:** not fixed. Options: store the full section body (or its line span `meta.line`→next heading, already recorded) and have `_extract_concept`/rerank read the span; keep `tldr` as the display head
- **Status:** open
- **Tags:** gmd, ranking, rerank, dense, truncation
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-086 {#bug-086}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** `rmx grep` on the GLOBAL store (`~/.refmatrix`) counts ~700 of its 1,087 relative learned rows `unreadable` on every read: `grep_evidence` resolves a relative row against `base = self.root.parent` (= `$HOME`), but those rows were learned relative to whatever project root the learner had at the time.
- **Files:** `src/refmatrix/store.py` (`grep_evidence`, `base=self.root.parent`); the global store's learned `query/*` evidence
- **Root cause:** `base` is right for a project store and wrong for the global one, whose relative rows carry no record of the root they were relative to (no provenance column on `linkage_evidence`). Filed by ch-bsd r5 #s-1 / r6 #s-3.
- **Fix:** NOT FIXED. User decision 2026-10-07 (memory `project_global_relative_rows_repair`): AFTER the remedy deploys, a tested daemon op with a backup and a dry run rewrites the 476 rows that verify uniquely to absolute paths and forgets the other 611. The provenance gap is the subject of the grep-learning validation task.
- **Status:** open (decided, scheduled after deploy)
- **Tags:** grep, global-store, learned-rows, provenance
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-096 {#bug-096}

- **Opened:** 2026-10-08
- **Release:** -
- **Symptom:** `rmx reingest --force` on the refmatrix store (0.77.0, 2026-10-08 01:09-01:39) printed `reingest done — 4/6 steps ok` with `✗ 2/5 memory — ingest already active: job cea984e3231b` and `✗ 4/5 embed — timed out`, and EXITED 0; cliquedb likewise (`5/6 steps ok`, embed timed out, exit 0). A fleet loop (`workflow/review-output/reingest-0.77.0-*.log`) read every store as done.
- **Files:** `src/refmatrix/cli/__init__.py` (`src/refmatrix/cli.py` before the 29.5 split) (`reingest`, the summary after `reingest done`)
- **Root cause:** The command counts and prints failed steps but never turns a failed step into a non-zero exit; the ✗ lines are the only signal.
- **Fix:** `reingest` ends in one `Error: reingest: <k> of <n> step(s) failed: <label> (<detail>); …` line on stderr and exit 1 when any step failed, after its ✓/✗ list and coverage lines; a pass ending in a non-zero `SystemExit` / `click.exceptions.Exit` counts as failed (fix-g1, `7220124b`). Census (SA-3): `rmx session ingest` printed `raw link FAILED` and exited 0 (it is reingest's step 3) → exit 1 after indexing; `rmx sync --stale` stopped mid-batch with a yellow line and exit 0, and swallowed an enqueue failure → `Error:` naming the stop and the enqueue outcome, exit 1; `rmx sync` and `rmx ingest` already exit 1 on a refused or failed pass; `rmx partition audit` already exits 1. Remedy run then: the failed passes were re-run by hand (`rmx ingest-gmd --as-memory`, `rmx embed`).
- **Status:** fixed `7220124b`
- **Tags:** cli, reingest, exit-code, silent-failure
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard `tests/test_reingest.py::test_reingest_exits_1_naming_each_failed_step`

### bug-097 {#bug-097}

- **Opened:** 2026-10-08
- **Release:** -
- **Symptom:** `rmx embed` / the reingest embed pass / the as-memory drain fail with `Error: timed out` (daemon: `op embed raised: TimeoutError('timed out')`) on a loaded host: 2026-10-08 03:51, load average 14.6, the hub's shared embed worker took ~0.3 s/row (32 rows: 11.4 s), so a 256-row batch needs ~75 s against `SHARED_OP_TIMEOUT_S` = 45 s. The same pass ran 58 batches at ~15 s/batch two hours earlier.
- **Files:** `src/refmatrix/cli.py` (`embed`, default `--batch 256`), `src/refmatrix/ingest_gmd.py` (`MEMORY_EMBED_BATCH`), `src/refmatrix/daemon.py` (`SHARED_OP_TIMEOUT_S`)
- **Root cause:** The batch size is a constant and the op timeout is a constant; neither reads the worker's measured cost, so a slower worker turns every batch into a timeout and the pass makes NO progress.
- **Fix:** OPEN — fix: size the batch from the embed worker's per-row cost (the rerank role already reports `cost_s_per_doc`) so a batch fits well inside the op timeout, or halve-and-retry on a timeout. Workaround used: `rmx embed --batch 64`.
- **Status:** open
- **Tags:** embed, timeout, shared-worker, load
- **Prior:** -
- **Seen:** 1 · family budget-latency · guard -

### bug-099 {#bug-099}

- **Opened:** 2026-10-14
- **Release:** -
- **Symptom:** A SIGKILL of the daemon mid-drain of the grep learn queue loses the drained batch silently and uncounted (plan-23 spec r1 #b-2, read at 3104a81; not yet reproduced by a probe).
- **Files:** `src/refmatrix/learn_queue.py` (`read_rotated`)
- **Root cause:** `read_rotated` unlinks the rotated `*.draining` file BEFORE any entry is applied, and no code recovers an orphaned `*.draining` on start.
- **Fix:** Planned: plan-23 task 23.1 R3 (exactly-once drain; decided 2026-10-14 as d2a: the drain offset commits in the SAME DuckDB transaction as the batch, [[plan-review-2026-10-14]]).
- **Status:** open
- **Tags:** learn-queue, crash, silent-loss, plan-23
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-100 {#bug-100}

- **Opened:** 2026-10-14
- **Release:** -
- **Symptom:** With two Claude sessions on one project, scan-prompt's STM enrichment (`RMX_SCAN_ENRICH_STM`, on by default) and the MCP/CLI session resolver can seed one session's prompt with the OTHER session's focus (plan-21 spec r1, read at 3104a81; not yet reproduced).
- **Files:** `src/refmatrix/stm.py:127` (`latest_session`), `src/refmatrix/scan.py:517`, `src/refmatrix/verbs.py:519`
- **Root cause:** The session is resolved as the newest STM ring by mtime instead of from the hook envelope's `session_id` / `CLAUDE_CODE_SESSION_ID`.
- **Fix:** Open. Plan-21 21.1 R5 is to carry the envelope session; the resolver fix itself has no owner yet.
- **Status:** open
- **Tags:** stm, session, scan-prompt, concurrency, plan-21
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-102 {#bug-102}

- **Opened:** 2026-10-14
- **Release:** -
- **Symptom:** `_GREP_VALUE_FLAGS` treats `--context` as taking a space-separated value, but BSD grep 2.6.0 takes its value only with `=`; `rmx grep --context PAT file` would consume `PAT` as the context value (found by the plan-16 revision-5 author's live check; not exercised by any test).
- **Files:** `src/refmatrix/cli.py:5540` (`_GREP_VALUE_FLAGS`)
- **Root cause:** The value-flag set was written from the long-option names, not from grep's actual parsing.
- **Fix:** Planned: plan-16 revision 5 deletes `_GREP_VALUE_FLAGS` for 16.1's one flag table with a value-flag column (16.5 R4).
- **Status:** open
- **Tags:** grep, drop-in, flags, plan-16
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-103 {#bug-103}

- **Opened:** 2026-10-14
- **Release:** -
- **Symptom:** A background subagent's tool calls are recorded into the PARENT session's STM: during the 2026-10-14 decision-log ch-bsd review, its `sed -n 2418,2490p src/refmatrix/daemon.py` and `python3 - <<EOF … glob.glob(…)` calls appear in session db80475a's ring, and the scan-prompt composite's lead topic became `glob.glob, m.group, re.findi, re.searc …` (frozen: `workflow/review-output/stm-export-db80475a-20261014.jsonl`).
- **Files:** the PostToolUse `rmx focus hook` path (`src/refmatrix/cli.py` `focus_hook`, `src/refmatrix/stm.py`)
- **Root cause:** Subagent hook events carry the parent's session id, and nothing separates them by agent.
- **Fix:** fix-g4 (`84960a77`): the field is the envelope's `agent_id` (real payloads: the lead's ring of 2026-12-08 carries `origin: agent:agreen-350-796466370da30bbb` on green-350's `0b8b0dc` commit, and 1,980 of its first 2,791 lines, from 16 agents, so tagged), so the 2026-12-01 'teammates carry no agent id' reading no longer holds; the leak was the readers. Every reader of the lead's focus takes only its own lines (`stm.is_own_event`: `origin` absent or `parent`): `Stm.record` admits no agent line into the focus graph, `rebuild_focus` skips them, `handoff._focus_digest` reads `Stm.own_events()`, `verbs._focus_context` (milestones, dialogue, last_line) and `_focus_topics` skip them, and `events_n` uses the same predicate; `input` and `say` lines of an agent carry its `origin` too. The ring keeps every line (full provenance)
- **Status:** in fix: branch fix-g4 at `84960a77`, `fixed` once the lead merges it (reopened 2026-12-01: 28 events of the agent-team teammates red-242 and red-242a landed in the lead's ring; seen again 2026-12-08: green-350's `0b8b0dc` and bsd-331's work in the lead's digest)
- **Tags:** stm, subagent, focus, composite, plan-19
- **Prior:** -
- **Seen:** 2 · family memory-session · guard `tests/test_stm.py::test_an_agents_events_stay_out_of_the_leads_focus_and_digest` (teammate and subagent, shell and verb)

### bug-104 {#bug-104}

- **Opened:** 2026-10-14
- **Release:** -
- **Symptom:** STM focus admits truncated identifiers from the agent's own inline scripts as concepts: 68 heredoc tool events in session db80475a contributed `r.get` (32), `re.searc` (21), `collections.Count` (18), `glob.glob` (16), `json.loads` (13), `s.repla` (10), `m.group` (10); they label and lead `rmx focus topics` clusters.
- **Files:** `src/refmatrix/stm.py` (`_extract_refs`, `is_junk_ref`)
- **Root cause:** Refs are extracted from the whole tool `detail`, heredoc/`-c` script bodies included, and the junk-shape filter does not cover dotted stdlib/local-variable heads.
- **Fix:** fix-g4 (`84960a77`): a Bash call's refs are read from `stm_capture.command_ref_text(cmd)`, the command's words (`shell_calls.segments`, heredoc bodies skipped) less an interpreter's inline-script argument (`python* -c`, `node -e/-p`, `perl/ruby -e`, `osascript -e`; a shell's `-c` argument is read the same way, two levels deep); `stm._PATH_RE` ends at the word's end (`(?!\w)`), so no ref is ever a 1-5 letter cut of a longer name (`s.repla`, `sys.path.inser`). Withdraw considered: no (seen twice, it led the lead's focus topics)
- **Status:** in fix: branch fix-g4 at `84960a77`, `fixed` once the lead merges it (seen twice: the second sighting is session 67d35b17's STM digest, 2026-12-08, whose top concepts were `s.repla`, `s.count`, `collections.Count`, `sys.path.inser` from the lead's inline scripts; L599: fix now)
- **Tags:** stm, focus, extraction, stoplist, plan-19
- **Prior:** -
- **Seen:** 2 · family memory-session · guard `tests/test_stm_tool_detail.py::test_an_inline_scripts_body_is_not_a_ref_source` (7 cases)

### bug-106 {#bug-106}

- **Opened:** 2026-10-14
- **Release:** -
- **Symptom:** Grep-learn evidence is written with a plain INSERT and no key: two identical learns produce duplicate `linkage_evidence` rows (probe on a tmp store: 4 rows from 2 learns), while plan-23's spec declared the learn apply `idempotent=True`. A replayed drain segment would duplicate rows.
- **Files:** `src/refmatrix/daemon.py` (`_learn_grep_hits` :4295), `duckdb_catalog.py` (`linkage_evidence` DDL :162, no key)
- **Root cause:** The evidence table has no uniqueness key and the learn path does not insert-if-absent.
- **Fix:** Open. Spec owner: plan-23 (23.1: evidence write insert-if-absent, or window-scoped replay); existing duplicates are plan-22's to audit.
- **Status:** open
- **Tags:** grep-learn, evidence, idempotence, plan-23, plan-22
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-107 {#bug-107}

- **Opened:** 2026-10-14
- **Release:** -
- **Symptom:** Protected grep-learned rows are deleted outside plan-22's audited path: sync's GMD legacy-row purge removes them when a `.md` file is edited, `purge_path` when a file is ignored or deleted, and `vacuum` then deletes the orphaned `linkage_evidence` with no log event. In this repo's `facts.log` (parsed read-only, ch-bsd plan-16/22 r3 #s-5, 2026-10-14) 241 of 710 learned entities sit on GMD docs and 26 have already been purged 47 times. 16.6's provenance rows would be orphaned silently.
- **Files:** `src/refmatrix/sync.py` (GMD legacy purge, `purge_path`), `src/refmatrix/store.py` (`purge_path`, `vacuum`)
- **Root cause:** The purge and vacuum paths predate learned rows and treat every row under a file as derived from that file; learned rows are not. The approved ADR-0004 `#a14-removal-scope` does not list these paths.
- **Fix:** Open. Needs the user's classification of each path (derived cleanup with manifest / listed exception / plan-22 entry point); then a plan-22 task.
- **Status:** open: scheduled → plan-31-pre-mod-loose-ends (P31); task 31.2 with bug-247 (28,164 orphaned learned evidence rows measured 2026-11-14); scope widened by d9p: the non-GMD sync path purge_path on a changed file also deletes learned rows; 22.6 R4 keeps them on any edit
- **Tags:** learned-rows, sync, vacuum, removal, adr-0004, plan-22
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-119 {#bug-119}

- **Opened:** 2026-10-15
- **Release:** -
- **Symptom:** A facts.log line that is not valid JSON is dropped without a count or a log line by both replay paths: a rebuild (`rmx rebuild --from-log`) and the rotation delta replay report success and every other counter, and the lost event is invisible (ch-bsd plan-23/17 r8 `#ns17-r8-1`, 2026-10-15; read at HEAD `23ad703`)
- **Files:** `src/refmatrix/store.py` (`Store.rebuild_index_from_log` `:7936-7940`; `Store.apply_log_delta` `:7751-7754`)
- **Root cause:** Both loops wrap `json.loads(line)` in `except json.JSONDecodeError: continue` ("Tolerate stray lines (e.g. from a botched manual edit)"). The returned dicts carry `events_replayed` / `applied` / `skipped_unresolved` and bug-117's `*_unresolved` / `*_skipped_dead`, but no bad-line count, so a torn or corrupt line (a crash mid-append, a bad restore) rebuilds a catalog short by that event with exit 0. A no-silent-failures violation on a memory path (CLAUDE.md `#no-silent-failures`). Pre-existing; plan-17's 17.4 restore verify cannot see it, only 17.4's own parse probe can.
- **Fix:** Planned: both paths count each unparseable non-empty line (`lines_unparseable`, with the first offending byte offset) in their return dict and log one line naming the count; `rmx rebuild --from-log` prints it, and `rmx rebuild --from-log` exits non-zero when it is above 0. plan-17's restore verify does not wait on this fix: task-17.4 R6 step 3 (revision round 8) checks the rebuild against its own strict fold, which fails on a non-JSON line. A test writes one torn line between two valid events and requires the count to be 1 and the rebuild to hold both valid events. Scope (2026-10-15, d9bu): `apply_log_delta` (the rotation delta replay) is RETIRED as uncalled, so the fix lands in `rebuild_index_from_log` only: a torn FINAL line is reported as `tail_torn_bytes` with exit 0; a corrupt INTERIOR line is counted and exits non-zero (17.4 R6).
- **Status:** open
- **Tags:** rebuild, facts-log, replay, silent-failure, memory-path
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-120 {#bug-120}

- **Opened:** 2026-10-15
- **Release:** -
- **Symptom:** A LEGACY (pre-0.78.3, kindless) edge event resolves to different concept kinds on the two replay paths: `apply_log_delta`/`_replay_concept` resolves over LIVE catalog kinds, `rebuild_index_from_log` over every LOGGED kind (tombstoned included), so after plan-22 tombstones they diverge (ch-bsd plan-16/22 r8 #m-3)
- **Files:** `src/refmatrix/store.py` (`_replay_concept`, `apply_log_delta`, `rebuild_index_from_log`)
- **Root cause:** Two callers of `resolve_legacy_kind` fed different kind sets.
- **Fix:** Planned (d9bu): retire `apply_log_delta` / `_apply_one_event` / `_apply_event_body` (no production caller); task 16.6 owns the deletion. The rebuild stays the one replay path.
- **Status:** open (low: no production caller of the incremental path)
- **Tags:** replay, legacy, edge-records, bug-117, plan-16, plan-22
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-121 {#bug-121}

- **Opened:** 2026-10-15
- **Release:** -
- **Symptom:** bug-117 residue: on a facts.log written before 0.78.3, the legacy rule rebuilds DOC-held rows onto a same-name `concept` — cliquedb copy: 10 covering names (21 store-wide) exist as both doc and concept, 47 dead ids carry 121 rows a rebuild would bring back on the wrong kind (plan-16/22 r8 revision re-measure, 2026-10-15)
- **Files:** `src/refmatrix/edge_records.py` (`resolve_legacy_kind`), `store.py` rebuild
- **Root cause:** A kindless legacy event cannot say which kind held the row; the counted rule picks `concept`.
- **Fix:** Planned: plan-22 counts it as `legacy_misresolved` and 22.2 `_row_op_c_kinds` logs a concept-keyed op where the rule would mis-resolve (d9bs); a facts.log compaction (the dump re-emits every row with its kind) removes the legacy case per store.
- **Status:** open
- **Tags:** replay, legacy, bug-117, cliquedb, plan-22
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-123 {#bug-123}

- **Opened:** 2026-10-15
- **Release:** -
- **Symptom:** `Store.rebuild_entities_indexes` swallows a CHECKPOINT error with a bare `except Exception: pass` (plan-18 round-2 revision, read at HEAD `store.py:~3899`, 2026-10-15)
- **Files:** `src/refmatrix/store.py` (`rebuild_entities_indexes`)
- **Root cause:** A maintenance CHECKPOINT failure is discarded silently on the index-repair path (CLAUDE.md no-silent-failures).
- **Fix:** Planned: plan-18 18.3 R8 moves the site onto `_catalog_hold` (`repair_entities`); the failure is logged and returned, never passed.
- **Status:** open
- **Tags:** silent-failure, checkpoint, plan-18
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-124 {#bug-124}

- **Opened:** 2026-10-15
- **Release:** -
- **Symptom:** `replica merge` never copies the derived tables (`derive_*`, `pagerank`, `coref_resolutions`, `pair_index`): a merged catalog comes out with them EMPTY (pre-existing; found by the bugs-112-113-118 implementer, 2026-10-15)
- **Files:** `src/refmatrix/replica_merge.py` (`merge_slots` table list)
- **Root cause:** The merge copies an explicit table list built for the core schema; tables the Store creates later are not in it.
- **Fix:** Planned: before any frozen-slot recovery, either copy every table present in both slots (by catalog introspection) or re-derive after merge and say so; a parity test over `duckdb_tables()`.
- **Status:** open
- **Tags:** replica-merge, derive, recovery, bug-113
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-136 {#bug-136}

- **Opened:** 2026-10-19
- **Release:** -
- **Symptom:** `Store(read_only=True)` on a store with NO snapshot silently resolves to the WRITER's own primary catalog (`catalog.duckdb` / the active slot) and attaches it read-only as `rmx_ro`; any long-lived holder of such a handle reproduces bug-135's `StaleDuckDBInstanceError … already attached by database "rmx_ro"` on the next in-process writer open (ch-bsd plan-3 r10 #answers-2, 2026-10-19)
- **Files:** `src/refmatrix/store.py` (read-only path resolution), callers `search.cached_replica`, `cli._reader_store`, `cli._read_store`
- **Root cause:** The enabler bug-135's fix left in place: 1919764 made `search.cached_replica` (the process-lifetime cache) refuse a non-replica file, at bug-135's measured cause; the read-only open still falls back to the writer's file when no `catalog.read.duckdb` exists, so the hazard is one new long-lived caller away
- **Fix:** Owner: plan-23 task 23.5 (read path) — rider: a read-only open with no snapshot either fails with the read-worded error or opens a closed-after handle; never a cached attach of the writer's file. Not in plan-3's scope beyond task 3.6 #r10-amend S1's closed-after, never-cached detector
- **Status:** open (rider on 23.5: [[task-23.5-read-path-and-holder-bounds#bug136-rider]], present on master since the 0.80.1 release merge of wave0-spec-reviews 19cd05f; ch-bsd plan-3 r11 #m-2)
- **Tags:** duckdb, read-path, replica, bootstrap, plan-23
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-165 {#bug-165}

- **Opened:** 2026-11-08
- **Release:** -
- **Symptom:** Bare-ack prompts ("a - next", "yes next") get ~500 tokens of unrelated savestate «NEXT» content hits (cliquedb item 2)
- **Files:** `src/refmatrix/scan.py` scan-prompt content path
- **Root cause:** Content leg runs on any prompt; stopword-thin prompts match savestate boilerplate
- **Fix:** — (proposed: skip injection below 2 non-stopword terms, reusing `scan._PROMPT_STOPWORDS`)
- **Status:** open
- **Tags:** scan-prompt, noise, stopwords, cliquedb
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-167 {#bug-167}

- **Opened:** 2026-11-08
- **Release:** -
- **Symptom:** `rmx grep -n "B0|group_key" file` → `Error: grep: BRE escape '\|' is not supported (pass -E for ERE, or -F for a literal match)`; GNU and macOS BSD grep both accept `|` in BRE (cliquedb item 5; reproduced 2026-11-08). Also every OTHER backslash escape is silently literal in substring mode: `rmx grep 'foo\.py'` prints the literal `foo\.py` line and misses `foo.py`; `a\+b`, `\bab`, `ab\b` match nothing (bsd-plan25-spec-r1, 2026-11-09). Split 2026-11-09: the `# rmx grep fallback via rg` line is bug-180 (first logged as bug-173); substring `a.b` is bug-174
- **Files:** `src/refmatrix/cli.py` rmx grep (`:6407-6419` guard; `-w`/`-x` wrapping `:6450-6453`)
- **Root cause:** Substring mode has no BRE reading: the guard rejects five escapes and every other escape is matched literally
- **Fix:** — (planned: task-25.4, translate any backslash-escaped BRE once before every leg; untranslatable → the real grep)
- **Status:** open
- **Tags:** grep, bre, drop-in, cliquedb
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family retrieval-ranking · guard -

### bug-169 {#bug-169}

- **Opened:** 2026-11-08
- **Release:** -
- **Symptom:** `.venv-eval/bin/rmx install-hooks --apply --force` in the dev tree (2026-11-08) → `RuntimeError: refusing to write the user-global hooks dir /Users/tholley/.claude/hooks from a foreign tree … (bug-008)`, AFTER `.claude/settings.json` had already been rewritten: 18+/37−, every rmx command regenerated but the search-hook entries (PostToolUse `Grep` → `grep-tool-teach.sh`, the PreToolUse guard) GONE, and `rmx-hooks.json` flags not recorded. The live session ran with no search hooks until `git checkout -- .claude/settings.json`
- **Files:** `src/refmatrix/hooks.py` (`install`: `_install_claude_hooks` writes before `install_search_hooks` runs its bug-008 guard), `src/refmatrix/search_hooks.py:493`
- **Root cause:** `install()` is not atomic: the Claude block is rewritten (dropping the search entries, which the search step re-adds) and THEN the search step refuses. A refusal mid-install leaves a half-written settings file that `--check` reports as drift and that silently disables the grep rewrite + teach
- **Fix:** Proposed: run the bug-008 foreign-tree check (and any other refusal) BEFORE the first write, or build the full settings document in memory and write once at the end
- **Status:** open
- **Tags:** hooks, install-hooks, atomicity, bug-008, settings
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-180 {#bug-180}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** Every `rmx grep` call in cliquedb printed `# rmx grep fallback via rg` (cliquedb item 5, bus `ae9c57ed7f13`: "Is the index path ever taken for plain literals?"). The line is stderr only (`cli.py:6901`, `err=True`); stdout bytes are unaffected
- **Files:** `src/refmatrix/cli.py` `_grep_rg_fallback`
- **Root cause:** Not established: either the index never answers plain literals in that store, or the note prints on index misses that are the norm there; split out of bug-167 on 2026-11-09 so closing bug-167 does not close it silently. Renumbered from bug-173 on 2026-11-09 (plan-25 r3 #s4): the task-3.7 branch logged an unrelated bug-173 (an in-process `Embedder()` per daemonless call) eleven minutes earlier
- **Fix:** — (measure the index-answer share per store with plan-14's `answered_by` field before deciding)
- **Status:** open (reopened 2026-12-01: L420 closed it in error; the line is an f-string split across two lines, `cli/grep_cmds.py:1189`, and still prints on every `rmx grep`)
- **Tags:** grep, fallback, index, cliquedb
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-182 {#bug-182}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** `scan-prompt --timeout 5` (the UserPromptSubmit hook) overruns its 5 s: on 2026-11-08/09, 36 of 101 runs took over 5 s and 24 over 10 s (p50 3.3 s, p95 13.9 s), most outside any writer contention ([[bsd-plan23-1-2-freshness-9bcf464#p-scan]]; bug-116's overrun shape; first logged inside bug-177, split out 2026-11-09)
- **Files:** `src/refmatrix/cli.py` (`scan_prompt_cmd`: `--timeout` option `:9391`, passed as `rerank_timeout=` `:9449` at `9901589`)
- **Root cause:** `--timeout` bounds only the shared-worker rerank (documented as such); every other leg (replica read via `_replica_read`, BM25, composite, grep floor) is unbounded. Not a writer-lock wait (it reads the lock-free replica), so plan-23 does not own it ([[task-23.1-queue-and-drain#non-goals]]). Which leg spends the time is NOT yet measured
- **Fix:** — (planned: first a per-leg timing on the production hook path recorded in `query.log`; then decide a whole-command wall bound, or rename `--timeout` to `--rerank-timeout`. In the pre-plan-24 queue ([[finished-pop-rewrites#goal-2026-11-09]]) as the half of bug-177's original scope that 23.1 R11 does not cover; a hook-budget item beside plan-25, not inside it)
- **Status:** open
- **Tags:** hooks, scan-prompt, timeout, latency, bug-116, bug-177
- **Prior:** `impression_bsd_partial_bound_guard#partial-bound-fact` / unknown-transcript / check-gap
- **Seen:** 1 · family budget-latency · guard -

### bug-185 {#bug-185}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** The live store's longest `_store_lock` holds are GMD re-ingests, not the `sync --since` runs they were blamed on ([[bsd-plan23-3-5-freshness-62a2465#p-holder]], 2026-11-09). Each of that day's four longest sync windows (87.4 s, 71.7 s, 94.2 s, 53.9 s) starts at a commit that touches `workflow/bullshit/IMPRESSIONS.md`; in each, exactly one sync has `touched ≥ 1` (the watch flush or the first `sync --since`) and every other has `touched=0` (a waiter). Profiled on an APFS clone of the read catalog (`sync_files`, [[bsd-plan23-3-5-freshness-62a2465#p-gmd-cost]]; `workflow/review-output/bsd-probe-sync-impr.log`, `bsd-probe-sync-spec.log`): `IMPRESSIONS.md` (41 KB, 219 anchors) **39.5 s** in one hold, 854 single-row `upsert_entity` at 41 ms + 211 single-row `add_concept` at 124 ms; the 23.5 task spec (88 KB, 53 anchors) 19.2 s (414 + 165); a `.py` file with `semantic=True` 2.9 s (already bulk). The ingest-gmd job holds the same way per document between its every-10-docs yields: `ingest-progress pass1 1/1 … elapsed=29s` for one session card (2026-11-08 23:59:16)
- **Files:** `src/refmatrix/ingest_gmd.py` (`ingest_gmd_paths`: pass 1's doc/node `store.upsert_entity`, pass 2's wikilink `store.add_concept` + `store.link`), `src/refmatrix/sync.py` (`_sync_paths` calls it at `:254` inside its one outer transaction), `src/refmatrix/daemon.py` (watch `_flush`, `_op_sync_*`, `_op_flush_queue*`, `_op_ingest_gmd` hold `_store_lock` around it)
- **Root cause:** `ingest_gmd_paths` writes every node entity and every mentioned-anchor concept ONE ROW AT A TIME under the writer lock: bug-093's per-row shape, on the path its 0.76.3 bulk fix skipped (the Python semantic pass went to `bulk_upsert_entity` / `_bulk_add_concepts`; GMD never did). Hold time grows with anchor count. Earlier attribution to agent `sync` runs named the WAITER ([[task-23.1-queue-and-drain#facts]] round 11, corrected)
- **Fix:** — (planned: [[task-bug185-bulk-gmd-ingest]], nodes + concepts + mention links written in bulk on bug-178's `backend.bulk_write`, lands after bug-178 and plan-26; then [[task-23.3-sync-between-file-yield#r1]] makes each GMD document its own `bounded_steps` step and its AC-4b asserts flat statements per hold) **Order (L3, recorded 2026-11-14):** depends on bug-216, now merged (`7aed8df`) and live in 0.83.0 — bug-216 wins over bug-185 R2, and bug-185 gets a freshness revision against the post-bug-216 tree (R6 precedence: bare id doc-first, anchor concept-first) BEFORE its RED (plan-review G8).
- **Status:** open
- **Tags:** writer-lock, gmd, ingest-gmd, sync, performance, bug-093, bug-177, bug-178, per-row
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-186 {#bug-186}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** A facts.log replay drops `entity_links` tf weights the catalog holds: on the direct GMD ingest path (`_op_ingest_gmd`, the CLI fallbacks, `ingest.py:1203`) node `findings` with body `Findings findings here. See [[#findings]]` leaves catalog weight **3.0** on `mentions findings → d1#findings`, facts.log holds exactly ONE `link` event for that key with weight **None**, and a replay gives **None** ([[bsd-bug185-spec-r1-da67220#p-semantics]], `workflow/review-output/bsd-bug185-r1-probe-semantics.log`, 2026-11-09)
- **Files:** `src/refmatrix/store.py` (`Store.bulk_link`'s `newly_added_for_log`, `:~4814-4887` at `a16b29e`; `rebuild_index_from_log`'s `link_state` fold, `:~8020-8027`), `src/refmatrix/ingest_gmd.py` (pass 2: per-row `store.link("mentions", …)` before `bulk_link(link_batch, update_weight=True)`)
- **Root cause:** (a) `bulk_link(update_weight=True)` writes the incoming weight to an ALREADY-SET bit (`ON CONFLICT … DO UPDATE`) but logs only newly added bits, so a weight change on an existing bit never reaches facts.log; on the direct path the per-row `link(None)` sets the bit first (and logs `None`), then `link_batch` sets 3.0 silently. Under `_sync_paths` the per-row link is buffered and lands after `link_batch`, so that context replays correctly. (b) Read from code, not yet observed live: the `rebuild_index_from_log` fold is last-event-wins by `ts` with the event's weight, while the catalog keeps a stored weight when a later `link()` passes `None` (`link()` logs every call, `None` included), so any `link(w)` followed by `link(None)` replays as `None`; the per-event replay (`_apply_event_body`) calls `link()` and is not affected
- **Fix:** — (planned, owner [[task-bug185-bulk-gmd-ingest#r6]], decided in its revision round 1: fixed IN bug-185 because (a) is a few lines in `bulk_link`, the call that task routes every GMD link through, and its replay-fidelity contract [[task-bug185-bulk-gmd-ingest#r3]] (c) cannot pass without it; (a) log a `link` event for each existing-bit row given a non-null weight in `update_weight` mode; (b) the fold keeps the prior weight on a `None`-weight `link` event, `unlink` still resets; RED/GREEN in [[task-bug185-bulk-gmd-ingest#ac-8]])
- **Status:** open
- **Tags:** facts-log, replay, rebuild, bulk-link, weight, gmd, ingest-gmd, bug-185
- **Prior:** `project_session_0710#rootcause` / unknown-transcript / check-gap
- **Seen:** 1 · family graph-consistency · guard -

### bug-194 {#bug-194}

- **Opened:** 2026-11-10
- **Release:** -
- **Symptom:** Under load (~108), `daemon.call(root, "ingest_gmd_status", timeout=10)` raised `JSONDecodeError: Unterminated string … char 49071` instead of returning or timing out: the reply frame arrived cut at ~49 KB, so `test_bridge_waits_for_an_active_job_on_the_same_target` failed with a decode error (26.1 follow-up GREEN run, 2026-11-10; not reproduced at load ~50)
- **Files:** `src/refmatrix/daemon.py` (`call` read loop / framing), `src/refmatrix/cli.py` (`_bridge_wait_for_active_job`)
- **Root cause:** unmeasured: a partial read is parsed as a whole frame (likely a read deadline or short `recv` treated as end of frame)
- **Fix:** read until the frame terminator/length is complete or raise a transport timeout classified by `classify_transport_error`; pin with a test that serves a large status reply in slow chunks
- **Status:** open
- **Tags:** daemon, transport, framing, load, memory-bridge
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-201 {#bug-201}

- **Opened:** 2026-11-10
- **Release:** -
- **Symptom:** `rmx sync` (daemon route) never shows its `[daemon]` suffix: `console.print(f"... (touched={r['touched']}) [daemon]")` and `console.print(f"[green]flush {tag}[/] [daemon]")` — rich parses `[daemon]` as a markup tag and drops it, so a reader cannot tell the daemon route from the in-process one (found by red-262r1 writing 26.2 r1's b-1 tests, 2026-11-10)
- **Files:** `src/refmatrix/cli.py` (`sync` command, daemon branch ~8653, ~8657)
- **Root cause:** literal square brackets in a rich `console.print` f-string are markup; same family as the plans 7-10 r3 renderer blocker (console.print ate `[[wikilinks]]`)
- **Fix:** escape the literal (`\\[daemon]` or `rich.markup.escape`) or pass `markup=False`; test: CliRunner `rmx sync` on a throwaway daemon asserts `[daemon]` in the output
- **Status:** open
- **Tags:** cli, rich, markup, sync, output
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-203 {#bug-203}

- **Opened:** 2026-11-10
- **Release:** -
- **Symptom:** With a daemon up, `rmx sync -i <path>` sends `purge_path` to the read-only replica, because the daemon-writer proxy has no `purge_path` (found by green-262r1 building 26.2 r1, 2026-11-10; pre-existing, not reproduced live)
- **Files:** `src/refmatrix/cli.py` (`sync -i` daemon route), the daemon-writer proxy
- **Root cause:** the proxy exposes no `purge_path`, so the call falls through to the replica
- **Fix:** route `purge_path` through a daemon op (`_store(write)`), never the replica; test: `rmx sync -i` with a throwaway daemon up purges on the writer
- **Status:** open
- **Tags:** sync, daemon, purge, replica
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-210 {#bug-210}

- **Opened:** 2026-11-10
- **Release:** -
- **Symptom:** Follow-ups from ch-bsd 26.2 r3 [[bsd-task-26.2-r3-remedy-b8f920a]] (MEH, merged GO): (m3-1) a whole-batch sync failure re-queues every drained path, unpinned (mutation RQ survives 49/49) and unbounded — a path that fails deterministically rides every later batch and blocks the project's syncs (fleet logs: 1 async-flush failure since 2026-06, a DuckDB FatalException, none in 7 days); (m3-2) with no daemon and no launchd, `--async` flushes in the Stop/SubagentStop/SessionStart foreground, and its help still says "No-op without a running daemon"; (m3-3) a clean watch flush over unrelated files clears the `watch` record while the refused path is never retried (the watcher has no queue); (m3-4) `rmx sync --stale` reports a refusal as "daemon stopped" in yellow, exit 0, with a pre-existing `except Exception: pass` around its enqueue; (m3-5) the refusal text names no remedy
- **Files:** `src/refmatrix/sync.py` (~:150-155), `src/refmatrix/cli.py` (`sync --async` help ~:8711, `_sync_stale._bail`), `src/refmatrix/daemon.py` (watch clear), `src/refmatrix/store.py` (`MemoryOwnershipError` text)
- **Root cause:** remedy scope: each is a gap the r2 remedy left, not a regression of a tested contract
- **Fix:** (1) pin the re-queue with a test and bound it: retry a whole-batch failure once per path, then quarantine the path that fails alone, named on the record; (2) fix the help; optionally enqueue + say "no daemon: queued, not flushed" instead of flushing in the hook; (3) the watcher puts refused paths on `dirty.queue`; (4) tell a refusal from a dead daemon, word it, exit 1, count a failed enqueue; (5) append "repair the row's metadata or `rmx memory forget <name>`"
- **Status:** open
- **Tags:** sync, loud-failure, queue, hooks, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-213 {#bug-213}

- **Opened:** 2026-11-11
- **Release:** -
- **Symptom:** `rmx ingest-gmd --as-memory` given a FILE or a SUBDIR of the memdir misjudges the 26.4 save-state predicate in both directions (found by red-264 probing 26.4 at `3831499`, 2026-11-11; logs `workflow/review-output/plan26/26.4-flag-probe.log` + `26.4-flag-probe-converse.log` on the 26.4 branch `1caf3df`, each with its probe source appended so it reruns as written; they reach master with 26.4's merge): `<memdir>/feedback/savestate_misfiled.md` (or target `<memdir>/feedback`) typed `project` is stored as `session/recall-state` and counted in `mtype_normalised`; `<memdir>/savestates/handoff_cq.md` (or target `<memdir>/savestates`) stays `project`. Targeting the memdir itself is correct
- **Files:** `src/refmatrix/ingest_gmd.py` (`_OrganisedDirs`), `src/refmatrix/memory_layout.py` (`is_savestate_path`), `src/refmatrix/cli.py` (`ingest-gmd`)
- **Root cause:** `_OrganisedDirs` drops a non-dir root and treats a subdir root as the memdir, so `is_savestate_path(memdir, path)` is evaluated against the wrong memdir; in an un-organised dir nothing names the real memdir
- **Fix:** resolve the memdir for a file/subdir target: nearest `.memory-layout` ancestor, else the `~/.claude/projects/<slug>/memory` shape (ADR-0005 #store-resolution), else refuse loudly naming the ambiguity; RED tests for both directions on file and subdir targets. Lead decision 2026-11-11: deferred to 26.5 (organise already resolves the memdir from the projects slug). Fleet paths (save-state, SessionStart, rebuild, daemon jobs) target the memdir and are clean; exposure is an operator running ingest-gmd on one file or folder
- **Status:** open (→ 26.5)
- **Tags:** memory, bridge, savestate, plan-26, ingest-gmd Sticky (ch-bsd 26.4 r1, 2026-11-13): the wrong row outlives the next memdir bridge (hash gate) and 26.5's forced re-bridge; anchored as 26.5 #r-264a/#r-264b/#ac-264.
- **Prior:** `task-26.4-savestate-mtype-normalisation#requirements` / brief / salience-miss
- **Seen:** 1 · family graph-consistency · guard -

### bug-218 {#bug-218}

- **Opened:** 2026-11-13
- **Release:** -
- **Symptom:** `reinforcement.py` reads `reinforces`/`contradicts` edges reversed: it treats `entity_links.concept_id` as the reinforced TARGET c and `entity_id` as the source memory m (docstring: Σ over m -reinforces-> c; decay on `entities.created_at` of `el.entity_id`), but the only writer (the GMD ingester, `rel: m reinforces -> c`) stores (entity_id = c, concept_id = m). The signal therefore lands on the reinforcing memory's id and decays by the target's age
- **Files:** `src/refmatrix/reinforcement.py` (`reinforcement_scores`, `reinforcement_components`), `src/refmatrix/store.py:5607`
- **Root cause:** found 2026-11-13 while diagnosing bug-216 (direction of `store.link(verb, src, tgt)`)
- **Fix:** swap the join (signal on `entity_id`, decay on the `concept_id` source's created_at), plus the memory-only source filter noted on bug-216; a RED test that ingests a real `rel: reinforces` line and reads the signal on its TARGET
- **Status:** open: suspected — channel is off by default (`RMX_REINFORCE_ALPHA=0`, `RMX_BOOST_REINFORCE` unset), so no live ranking is affected; needs a RED test
- **Tags:** reinforcement, linkages, direction
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-219 {#bug-219}

- **Opened:** 2026-11-13
- **Release:** -
- **Symptom:** `linkage_evidence` rows outlive the edges and entities they describe: of 36,121 `rel:` evidence rows in the refmatrix store, 24,698 name a source entity that no longer exists, 7,752 a missing target, 25,760 have no matching `entity_links` row; 682 of 3,131 authored `rel:` lines with an evidence row have no live edge (ch-bsd bsd-215m1 #s6, 2026-11-13)
- **Files:** `src/refmatrix/store.py` (`add_evidence`, purge / re-ingest paths), `src/refmatrix/ingest_gmd.py`
- **Root cause:** not measured; likely entities replaced on re-ingest (new ids) without their evidence rows being purged
- **Fix:** purge evidence with the entity / edge it belongs to (one helper on every purge path); any evidence-based count joins a live edge with both entities present (bug-216 R8)
- **Status:** open
- **Tags:** linkages, evidence, purge, ingest
- **Prior:** `none` / n/a / novel
- **Seen:** 2 (2026-12-02, perf-consolidate C2: 1,912,593 of 2,192,643 evidence rows orphaned, 87.2%; 46,040 concept-side orphans survive `vacuum`) · family graph-consistency · guard -

### bug-220 {#bug-220}

- **Opened:** 2026-11-13
- **Release:** -
- **Symptom:** A memory dir ingested WITHOUT `--as-memory` (`rmx ingest-gmd <memdir>`, or any doc walk whose root covers a memory dir) lands every memory file as `kind=doc` in the project partition: a second node per memory, wrong kind, invisible to `rmx memory recall`'s kind filter, with its `rel:` edges bound to the doc twin. Nothing refuses or reroutes it; the only cleanup is a LATER `--as-memory` ingest of the same path (`ingest_gmd.py:1376` purges the prior `kind=doc` row "typical: a previous `rmx ingest-gmd` without --as-memory"). Surfaced 2026-11-13 by the 26.1 AC-2 vs bug-216 R2 conflict (`test_ac2_doc_ingest_keeps_its_own_walk` doc-walks a memdir); the user's condition on that ruling: hidden-dir and memory files must not pollute the graph through incorrect classification
- **Files:** `src/refmatrix/ingest_gmd.py` (`collect_gmd_files`, `ingest_gmd_paths`), `cli.py` `ingest-gmd`, `memory_layout.py`
- **Root cause:** the doc walk has no notion of a memory dir; classification is chosen by the caller's flag, not by where the file lives
- **Fix:** open — proposed (user 2026-11-13: "we should have a way to bridge memories into the graph as they are sometimes relevant", so ROUTE, never refuse): classification follows the file's location, not the caller's flag; a GMD file inside a memory dir (ADR-0005 marker or `~/.claude/projects/*/memory`) reached by ANY walk is ingested through the memory path (`kind=memory`, memory partition rules, dot-dirs and index files skipped as `iter_memory_files` does), counted and named as rerouted; a doc walk never mints a `kind=doc` twin of a memory
- **Status:** open
- **Tags:** memory, classification, ingest-gmd, graph-pollution, bug-216, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-221 {#bug-221}

- **Opened:** 2026-11-13
- **Release:** -
- **Symptom:** Re-ingesting a GMD doc whose `rel:` line CHANGED (e.g. `derives-from` → `related-to`) keeps the OLD typed edge in `entity_links` while bug-216's per-file evidence clear removes its evidence: the catalog holds a stale `rel` edge with no evidence row, which the bug-216 R8 recount (evidence-joined) never sees. Observed by `red-216` while writing bug-216 R13's RED (`f79dab1`, clone `refmatrix-bug216`, test fixture v1→v2 of doc `a`); the facts.log replay reproduces the stale edge, so replay fidelity (AC-14) holds and hides it. Mirror image of bug-219 (evidence outliving edges)
- **Files:** `src/refmatrix/ingest_gmd.py` (pass 2 `rel:` writes), `store.py` (`clear_rel_evidence`, link/unlink)
- **Root cause:** a GMD re-ingest ADDS the current `rel:` edges and clears evidence per file, but never removes the doc's prior `rel:` edges that the new text no longer states
- **Fix:** open — owner: bug-185's freshness revision (L3): R1's per-document pass-2 writes take replace semantics for the doc's own `rel:` edges (unlink what the new text no longer states, logged as facts.log events, both replay paths), RED on the v1→v2 fixture
- **Status:** open
- **Tags:** gmd, linkages, rel, re-ingest, stale-edge, bug-216, bug-185, bug-219
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-222 {#bug-222}

- **Opened:** 2026-11-13
- **Release:** -
- **Symptom:** `rmx grep` rejects a pattern that begins with `-` even after `--`: `printf 'a\n---\n' | rmx grep -c -F -- '---'` → `Error: grep: no PATTERN given`, exit 2 (also `-- '--x'`); `/usr/bin/grep` matches (count 1). `-- 'b-c'` works. Seen 2026-11-13 on deployed 0.82.0, reading a pipe (the stdin filter leg)
- **Files:** `src/refmatrix/cli.py` (`rmx grep` argv parsing, the stdin leg)
- **Root cause:** the argv parser treats a token starting with `-` as a flag even after the `--` end-of-options marker, so the pattern slot stays empty
- **Fix:** open — owner task 16.5 R2 (piped stdin execs the real grep; `_grep_stdin` deleted), T5; interim none
- **Status:** open
- **Tags:** grep, drop-in, argv, double-dash, plan-16
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-223 {#bug-223}

- **Opened:** 2026-11-13
- **Release:** -
- **Symptom:** `Store.content_rank`'s reinforcement boost (the `RMX_BOOST_REINFORCE` block, `store.py` ~5600-5625 at `e48a2be`) is wrapped in `except Exception: pass`: any failure in reading reinforcement edges or computing the boost is swallowed, and ranking silently runs without the leg — no count, no log line. Found by spec-t56 while specifying bug-218 (2026-11-13), which reads the same `reinforces`/`contradicts` edges
- **Files:** `src/refmatrix/store.py` (`content_rank`)
- **Root cause:** a bare broad except around a ranking leg (CLAUDE.md `#no-silent-failures`; the reinforcement edges are memory-derived)
- **Fix:** open — owner bug-218's spec (new requirement): the leg's failure is counted and surfaced (stderr / the ranking's degrade line), with a test that a raising reader is reported, not silent
- **Status:** open
- **Tags:** silent-failure, ranking, reinforcement, memory, bug-218
- **Prior:** `feedback_no_silent_failures#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-226 {#bug-226}

- **Opened:** 2026-11-13
- **Release:** -
- **Symptom:** A daemon-down `rmx reingest` prints `rmx: warning: memory-partition probe failed (… Binder Error: Unique file handle conflict: Cannot attach "rmx_ro" …)`: the CLI's own read-write Store holds the catalog while the memory-partition probe tries to ATTACH the same file read-only. Seen by red-216 on 2026-11-14 in an in-process reingest on a throwaway store (bug-216 L86 pin); reported as any-store, daemon-down. The probe's answer is lost, so which memory partition the pass targets falls to its default
- **Files:** the memory-partition probe path used by `reingest` (verbs/cli `memory_partition`), `store.py` attach
- **Root cause:** two opens of one DuckDB file in one process: the writer and a read-only ATTACH
- **Fix:** the probe reuses the open writer Store when one is held (or runs before it opens); a test: daemon-down reingest on a throwaway store prints no probe warning and targets the right memory partition
- **Status:** open — same family as bug-135 (fixed `1919764` for `memory add`: `verbs.memory_partition`'s replica-first probe caches the writer's primary file as a replica); check whether reingest's probe reaches the same `search.cached_replica` path before fixing, and if so this is a recurrence on a route the bug-135 fix did not cover
- **Tags:** reingest, memory-partition, duckdb, attach, daemon-down, bug-135-family
- **Prior:** `bug_registry#bug-135` / brief / salience-miss
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-233 {#bug-233}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** The STM digest's git milestones carry the wrong diffstat and the wrong label. Session a9b75923's `rmx recall-state` (2026-11-14) shows `git commit: ef8b38c … [1 file changed, 20 insertions(+), 10 deletions(-)]`, the same stat on `dea70a0` and `4df863d`; the real stats are 3 files +7/-4, 1 file +4/-2 and 23 files +1888/-3. Test output and status lines are filed as milestones: `git checkout: 1 failed, 7 passed in 17.30s`, `git commit: M  workflow/implementation_summaries/…`, `git commit: exit 0` **Seen 2 (2026-11-24, 0.85.0 C1 live compaction):** the same junk milestones (`git commit: 1`, `git checkout: ?? .venv-eval`, `git commit: gmd lint: …`, wrong diffstats) fill ~70% of the C1 handoff file's milestone section; the file is 58,110 B, over the Read tool's 25k-token page, so the post-compaction pull takes two reads (the gate lifts on the first, per `#rr-read`)
- **Files:** `src/refmatrix/cli.py` `focus_hook` (~2274), `_GIT_MILESTONE_RE` / `_git_milestone_subcmd` (~1994), `_git_diff_summary` (~2014)
- **Root cause:** Read from the code, NOT reproduced: (1) the diffstat is `git show --stat HEAD` in the hook's `cwd`, not in the repo the command acted on (`git -C <path>`, `cd <clone> && git …`, a subagent's clone), so every such commit gets the session folder's HEAD stat; (2) the regex matches a git subcommand anywhere in a compound command and the label takes the first line of the WHOLE command's output. Subagent commits appearing in the parent's digest at all is bug-103
- **Fix:** fix-g4 (`84960a77`, test fix `f85aac0a`): (1) the milestone reader parses in the dispatcher's mode (`shell_calls.calls(..., dispatch=True)`), so `c=<clone>; git -C $c merge` resolves to the clone (the plain mode read `<cwd>/$c`, the cause of today's `merge (ref state unreadable: RuntimeError)` lines), an unresolved variable is `?cd $X`, and an `sh -c` argument's git calls are read; (2) a call whose move cannot be shown (repo unknown, ref state unreadable after or before, no PreToolUse record) is NO milestone: one `milestone-unreadable` row in the pointer-error log (in `STM_HOOK_REASONS`, so recall-state counts it) and one stderr line, and the call stays on the timeline as its tool event; (3) every git read of the capture goes through `stm_capture._git_read`, which raises: `_git_diff_summary`, `_git_commit_rationale` and `_git_added_comments` caught every exception and answered empty; a failed head, diff, rationale or comments read is counted the same way (a head that cannot be read leaves the label the subcommand alone). The label was already git's own line and the diffstat the acted-on repo's since bug-318; the tests now pin both for `-C`, `cd` and a variable
- **Status:** in fix: branch fix-g4 at `84960a77`, `fixed` once the lead merges it (seen 2026-11-14, 2026-11-24, and 2026-12-08: `merge (ref state unreadable: RuntimeError)`, `commit (ref state unreadable: RuntimeError)` in session 67d35b17's digest)
- **Tags:** stm, focus, milestone, git, digest
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family memory-session · guard `tests/test_stm_rationale_capture.py::test_the_milestone_is_the_acted_on_repos_line_and_diffstat`, `::test_an_unverifiable_git_call_is_counted_and_said_never_a_milestone`, the `pytest …; git checkout --` case of `::test_non_moving_or_quoted_git_is_not_a_milestone`

### bug-234 {#bug-234}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** `rmx query` returns an empty set, with no message, for a term whose concept does not resolve or whose LINKAGE name does not exist. With the documented gap pattern (`docs/SYSTEM.md`: `defines:X AND NOT mentions:X`, `specifies:X AND NOT defines:X`), a typo in the second term or its linkage (`mention:X`) yields every match of the first term, reported as a gap. Found reviewing an external model's assessment of `query.py` (2026-11-14); read from the code, not reproduced
- **Files:** `src/refmatrix/query.py` `_row` (~261: `if not cids: return BitMap()`), `_term_bitmap` (~246); `src/refmatrix/store.py` `load_bitmap` (~4977: an unknown linkage's empty fragment returns an empty bitmap)
- **Root cause:** No resolution check: an unresolved concept and an unknown linkage are both read as "no members"
- **Fix:** Proposed: collect unresolved concepts and unknown linkages during evaluation and surface them (CLI stderr warning naming each term; `unresolved` in the daemon / MCP result); `--strict-terms` to make it an error; RED: a typo'd second term in `A AND NOT B` is named, and an unknown linkage is named
- **Status:** open
- **Tags:** query, dsl, pql, silent-failure, cli, mcp
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-236 {#bug-236}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** PQL `Difference(a, b, c)` and `Xor(a, b, c)` silently drop every argument after the second (`args[0] - args[1]`, `args[0] ^ args[1]`), while `Intersect` / `Union` fold all of them. In the DSL, `Op`'s comment lists `diff` / `xor` and `_eval` has branches for them, but the parser never builds either: dead code. Found reviewing an external model's assessment of `query.py` (2026-11-14); read from the code, not reproduced
- **Files:** `src/refmatrix/query.py` `_PQLEvaluator._call` (~464-467), `Op` (~166), `QueryEngine._eval` (~226-231)
- **Root cause:** Arity never checked for the binary PQL functions; the DSL kept evaluator branches its grammar cannot reach
- **Fix:** Proposed: fold `Difference` left-to-right (a − b − c) or refuse more than two args with a message; `Xor` folds; either use the dead `diff` branch (see bug-237) or remove it; RED: a three-arg `Difference` is not silently two-arg
- **Status:** open
- **Tags:** query, pql, dsl, arity, dead-code
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-237 {#bug-237}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** Query cost: every DSL `NOT` rebuilds the whole partition's id set (`SELECT id FROM entities WHERE partition_id=?` into a BitMap) on each evaluation, so the documented `A AND NOT B` pays a full entity scan where `A − B` needs none; `topn` (PQL `TopN`) loads every bitmap of every linkage on each call. `_universe` also reaches the store through its private `_connect()`. Found reviewing an external model's assessment of `query.py` (2026-11-14); read from the code, not reproduced
- **Files:** `src/refmatrix/query.py` `_eval` `not` (~222), `_universe` (~234), `topn` (~326)
- **Root cause:** NOT is complement-against-universe even when it is the right operand of AND; no cached universe; topn scans the matrix
- **Fix:** Proposed: rewrite `X AND NOT Y` to `X − Y` at parse time (the dead `diff` op), keep the universe only for a bare leading NOT, cache it per engine; a `Store.partition_entity_ids()` method instead of `_connect()`; measure `topn` on the live store before changing it
- **Status:** open
- **Tags:** query, performance, dsl, layering
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-243 {#bug-243}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** The installed scan-prompt hook (`--rank ppr`) rebuilds the whole adjacency on EVERY prompt: `ppr.rank_related_for_prompt` (ppr.py:269) calls `build_adjacency` directly, bypassing `cached_adjacency`. Measured 2026-11-14 on a read-only copy: 1322 ms med per prompt (n=18 real seed sets), against 8.4 ms over a warm CSR with identical outputs 18/18. Live scan-prompt p50 2818 ms, p90 13042 ms, 389 prompts/week. The npz disk tier would not rescue it: keyed on facts.log size, a write fell between 365 of 390 consecutive prompts
- **Files:** `src/refmatrix/ppr.py:269` (also `:211`, `enrich.py:126`, `net.py:139` bypass the cache); `pagerank.py` `cached_adjacency`; report `workflow/measurements/bitmap-materialisation-2026-11-14/REPORT.md`
- **Root cause:** The per-prompt rerank needs dict methods (`overlay_prompt_clique`, `seed_coverage`) that the cached CSR does not have, so it builds the dict-of-dicts itself. UNMEASURED, open: whether a purge or merge can change the graph without growing facts.log, which would make the npz tier serve a stale graph
- **Fix:** Proposed (report #recommendation 1-3): vectorised CSR build (1559 → 506 ms, identical edges); a dict-API adapter so the hook reads a CSR kept in daemon memory and rebuilt off-lock per write batch; `load_bitmap` range-mask fix (6.9 ms → 24 µs per row). Needs a plan task; not scheduled
- **Status:** open: scheduled → task-30.4-daemon-adjacency-ppr-op (P30); plan-30 drafting 2026-11-14: 30.1 adapter, 30.2 vectorised build, 30.4 daemon-held adjacency + `ppr_rank` op; the open facts.log question is task 30.0
- **Tags:** performance, scan-prompt, ppr, adjacency, cache, hook-latency
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-246 {#bug-246}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** `len()` of a pyroaring `BitMap64` fragment counts every container (2.9 ms on the live `mentions` fragment, every call) and is used as an "is it empty" guard: `Store.load_bitmap` pays it on every row read (with a 3.3 ms per-call 2^32 range mask: 6.5 ms per row against 30 µs for a seek + bounded read, 123,448/123,448 rows identical), and `Store.link_many` calls `len(frag)` twice to compute a count it already holds as `len(newly_added)`. Measured 2026-11-14 by spec-30 on a read-only copy (`workflow/measurements/plan-30-load-bitmap-2026-11-14/` on branch `plan-30-materialisation` @ `a169c17`)
- **Files:** `src/refmatrix/store.py` `Store.load_bitmap` (~4977), `Store.link_many`
- **Root cause:** A cardinality call used as an emptiness test, plus a mask rebuilt per call; the perf-bitmap report's "iterator 2.80 ms" figure was this guard
- **Fix:** Scheduled: plan-30 task 30.5 (stateless seek + bounded read; drop the `len()` guards). `link_many`'s sole `src/` caller at `6676f39` is `rmx import`, so its cost is rare in practice
- **Status:** open: scheduled (plan-30 30.5, drafting)
- **Tags:** performance, bitmap, pyroaring, load_bitmap, plan-30
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-247 {#bug-247}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** A rebuild from `facts.log` brings back purged evidence of a file that still exists: `purge_entity` logs `unlink` + `tombstone` and nothing for the evidence it deletes; `rebuild_index_from_log` replays every `evidence` event whose two ends are alive at the end of the log, and a file changed in place is purged and re-created under the same name, so all its old evidence returns. Found 2026-11-14 by spec-29-7 (task 29.7 spec `#f1`, branch `spec-29-7-learned-rekey` @ `a63d120`)
- **Files:** `src/refmatrix/store.py` `purge_entity`, `rebuild_index_from_log` (~9180)
- **Root cause:** bug-107's "evidence dropped with no log event", seen from the replay side: the catalog and the log disagree about purged evidence
- **Fix:** Open. The fix belongs with bug-107 (an evidence-drop event, or a replay rule keyed on entity identity rather than name)
- **Seen again** 2026-12-08 by red-331 (33.1 R5, `tests/test_rebuild_from_log.py`, lane red-331-825664a2): the slot catch-up `Store.apply_log_delta` (`607b1f7e:src/refmatrix/store.py:9002`, "if op == \"evidence\":") replays evidence the catalog deleted (an old `Related:` row, a removed `rel:` line's evidence): the same missing evidence-drop event, on a path that runs live; the case is `xfail(strict=True, reason="bug-247")` until 31.2's fix.
- **Status:** open: scheduled → plan-31-pre-mod-loose-ends (P31); task 31.2 with bug-107
- **Tags:** facts-log, replay, evidence, purge, bug-107
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family graph-consistency · guard -

### bug-248 {#bug-248}

- **Opened:** 2026-11-14
- **Release:** post-mod
- **Symptom:** `Store.transaction()` rolls back the catalog only: `facts.log` events appended inside it and bitmap bits set in memory by `link` are not undone, so a rolled-back transaction leaves log events and dirty bitmap bits for rows the catalog never committed. Every caller has it, `_learn_grep_hits` and `_sync_paths` among them. Found 2026-11-14 by spec-29-7 (task 29.7 spec `#f2`, rollback probe `workflow/review-output/spec-29-7-rollback-probe.log` on its branch) **Seen 2 (2026-11-24, green-hwq):** the C2 hook-writes drain (`hook_writes.py`, a new `transaction()` caller) inherits it; noted in the task-hook-writes-queue summary
- **Files:** `src/refmatrix/store.py` `Store.transaction`, `_log_event(s)`, `link`
- **Root cause:** The log and the bitmap cache are written eagerly, outside DuckDB's transaction
- **Fix:** Open. Needs a design: buffer log events and bitmap mutations per transaction and publish on commit
- **Status:** open: deferred: post-mod under the pre-mod freeze (plan-of-plans#post-mod); review 2027-02-15
- **Tags:** transaction, rollback, facts-log, bitmap, consistency
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family graph-consistency · guard -

### bug-251 {#bug-251}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** After 0.84.0's forced reingest the AC-6 recount (2026-11-15, `recount-0.84.0-refmatrix.log`) leaves 37 authored `rel:` lines `target_unresolved`: `CLAUDE: 29`, `bug-registry: 6`, `system_design_review: 2`, all of which pass `./scripts/lint-gmd.sh` with 0 errors **Extent measured by arch-31b (2026-11-15): 107 `rel:` lines in 47 files** — the lint resolves them by stem (82), project prefix (19) or fold (6); on the store 37 are `target_unresolved`, 62 bound to a same-named path-less concept (the recount's whole `other_concept: 62`), 8 `stale` (the recount's whole `stale: 8`)
- **Files:** `tools/gmd/lint.py` (`_norm_id` L385, stem binding L749) vs the ingester's wikilink target resolution (`src/refmatrix/ingest_gmd.py`)
- **Root cause:** Two resolvers disagree. The lint resolves a `[[doc]]` target by frontmatter id, by filename stem, and by a normalized id (lowercase, `-` = `_`); the ingester binds the exact `id:` only. `[[CLAUDE#…]]` (id `claude`, stem `CLAUDE`), `[[system_design_review…]]` (id `refmatrix/system_design_review`, stem matches) and `[[bug-registry#registry]]` (id `bug_registry`) lint clean and land nowhere. The `gmd parity` check compares parses, not target resolution
- **Fix:** One resolver shared by lint and ingest (GMD spec: doc-id = frontmatter id or filename stem; whether the lint's case/dash folding stays is a decision), or the lint fails what ingest cannot bind. Graph correctness: admitted under the freeze as plan-31 task 31.6 (Q30 a, user, 2026-11-15)
- **Status:** open → scheduled: plan-31 31.6 (P31)
- **Tags:** gmd, ingest, lint, parity, graph-correctness
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-259 {#bug-259}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** `dump_catalog_to_log` (facts.log compaction) leaves orphan evidence out of the new log with no record, a third unlogged drop beside vacuum step 3; vacuum step 3 checks only the entity side, never the concept side (34,451 evidence rows with no concept on the dev store copy) (arch-31b, 31.2 spec, 2026-11-15)
- **Files:** `src/refmatrix/store.py` (`dump_catalog_to_log`, vacuum)
- **Root cause:** removal paths that drop evidence without a manifest or event; the orphan check is one-sided
- **Fix:** folds into plan-31 31.2 (invariants: evidence exists only while both ends exist; catalog == rebuild) (L132)
- **Status:** open → scheduled: plan-31 31.2
- **Tags:** evidence, compaction, vacuum, silent-drop, bug-247
- **Prior:** `none` / n/a / novel
- **Seen:** 2 (2026-12-02, perf-consolidate C2: 1,912,593 of 2,192,643 evidence rows orphaned, 87.2%; 46,040 concept-side orphans survive `vacuum`) · family graph-consistency · guard -

### bug-260 {#bug-260}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** `_apply_event_body` does not apply `rel_evidence_clear`, so a replica keeps `rel:` evidence the writer cleared (read, not probed; arch-31b, 31.2 spec, 2026-11-15)
- **Files:** `src/refmatrix/store.py` / replay (`_apply_event_body`)
- **Root cause:** the replay's event switch lacks the clear event
- **Fix:** folds into plan-31 31.2 (catalog == rebuild); RED probes it first (L132)
- **Status:** open → scheduled: plan-31 31.2
- **Tags:** replica, replay, evidence, rel
- **Prior:** `task-bug216-rule-docs-in-graph#r13` / brief / salience-miss
- **Seen:** 1 · family graph-consistency · guard -

### bug-261 {#bug-261}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** atlftpd's `.refmatrix/` is untracked and NOT ignored (catalogs, STM rings, the helix index); the default branches of cliquet, atldb and prep_prolific still lack the `.refmatrix/` ignore line (bsd-31a, 2026-11-15, read-only `git status` / `git check-ignore`). A `git add -A` or `rmx save-state --commit` there would commit the live store and the STM rings
- **Files:** the fleet repos' `.gitignore` (outside this repo); `src/refmatrix/handoff.py` (`save-state --commit` = `git add -A`)
- **Root cause:** a fourth repo of the bug-214 class: the per-repo ignore was never added (atlftpd) or sits on unmerged branches (cliquet, atldb, prep_prolific)
- **Fix:** the user adds `.refmatrix/` to atlftpd's `.gitignore` and merges the ignore branches in the other three (their repos); defence in depth: refmatrix writes a `.gitignore` (`*`) inside every `.refmatrix/` it creates (a candidate fold for 31.5's capture-dir rule, B1)
- **Fix (fix-261, 2026-12-09, the defence in depth as the whole fix):** `store.ensure_store_gitignore` writes `.refmatrix/.gitignore` (a comment line and `*`) into a store dir named `.refmatrix` that lacks one, and leaves a file with other rules alone, saying so; called by `rmx init` (`d4886b25:src/refmatrix/cli/ingest_cmds.py:186` (`init`) "_gi_state, _gi_line = ensure_store_gitignore(store_root)"), every daemon start (`d4886b25:src/refmatrix/daemon.py:2001` (`Daemon.serve_forever`) "_gi_state, _gi_line = ensure_store_gitignore(self.root)": the rmxd.log line, and stderr for `differs` / `failed`) and `install-hooks --apply` (`d4886b25:src/refmatrix/hooks.py:1421` (`install`) "_gi_state, _gi_line = ensure_store_gitignore(refmatrix_root)": a plan line), so 0.94.0's deploy relaunch covers every fleet store. Fleet repos' own `.gitignore` files are not touched; files already tracked under `.refmatrix/` stay tracked (viascope's checked-out branch: CLAUDE.md and PRIMER.md; cliquet `main` 19 files, prep_prolific `master` 10). Fleet table in [[impl-fix-261#fleet]]
- **Status:** fixed `d4886b25` (fix-261, merged for 0.94.0: every `.refmatrix/` ignores itself, written by `rmx init`, each daemon start and `install-hooks --apply`; the deploy relaunch reaches every fleet store; files a branch already tracks stay tracked)
- **Tags:** fleet, gitignore, privacy, save-state, bug-214
- **Prior:** `impression_bsd_plist_set_is_the_unit#how` / not-reached / check-gap
- **Seen:** 1 · family generated-config · guard `tests/test_git_hooks_and_store_guard.py::test_rmx_init_makes_a_store_dir_git_never_adds`, `::test_an_existing_store_dir_gets_its_gitignore_and_a_differing_one_is_kept`

### bug-262 {#bug-262}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** `_apply_event_body` does not apply `pending_refs_clear` either (bug-260's sibling): bsd-31b's probe saw a replica after `apply_log_delta` hold 4 `rel:` rows where the writer holds 2, `skipped_unresolved` 2 = `rel_evidence_clear` + `pending_refs_clear`
- **Files:** `src/refmatrix/store.py` (replay `_apply_event_body`)
- **Root cause:** the replay's event switch lacks both clear events
- **Fix:** folds into plan-31 31.2 with bug-260 (S4; AC-12 RED by the probe)
- **Status:** open → scheduled: plan-31 31.2
- **Tags:** replica, replay, gmd, pending-refs
- **Prior:** `task-bug216-rule-docs-in-graph#r13` / brief / salience-miss
- **Seen:** 1 · family graph-consistency · guard -

### bug-263 {#bug-263}

- **Opened:** 2026-11-15
- **Release:** post-mod
- **Symptom:** Removal manifests under `.refmatrix/removal/` have no retention: nothing prunes them (bsd-31b r1 B2)
- **Files:** `src/refmatrix/` removal / vacuum manifests
- **Root cause:** written by 31.2's one-manifest-per-batch rule; no retention policy anywhere
- **Fix:** post-mod (freeze rule: nothing live breaks; disk growth is bounded by removal frequency)
- **Status:** open: post-mod
- **Tags:** removal, manifest, retention
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-265 {#bug-265}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** `Store.link_part_of` writes `part-of` edges (memory → memory, from `subject_*` memories) with no evidence row; callers `cli.py:1904`, `consolidate.py:798`, `daemon.py:5534`; owned by plan-26's organisation, so an unowned evidence-less producer (arch-31b / bsd-31b S7, 2026-11-15)
- **Files:** `src/refmatrix/store.py` (`link_part_of`)
- **Root cause:** a structural write path that predates the evidence-per-edge rule
- **Fix:** no behaviour change pre-mod: 31.6 records it as the second entry of `UNOWNED_REL_PRODUCERS` (bug-185 R10's census), so the stale-edge unlink never removes its edges (L145)
- **Status:** open → scheduled: plan-31 31.6 (census entry)
- **Tags:** edges, evidence, part-of, producer-census
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-266 {#bug-266}

- **Opened:** 2026-11-15
- **Release:** post-mod
- **Symptom:** The `.sh` twin: a protected learner `doc` row sits beside the ingest's `code` row for the same file (8 pairs on the dev store; arch-31b, 31.2 census, 2026-11-15)
- **Files:** `src/refmatrix/` learner (`edge_records.learner_kind` after 31.2) and the ingest kind for shell files
- **Root cause:** the learner and the ingester disagree on a shell file's kind
- **Fix:** named and counted in plan-31 31.2's census, not fixed there (arch-31b, `7ceedb4`); a fix that merges the twin rows changes entities, so post-mod by the freeze rule (nothing live breaks)
- **Status:** open: post-mod
- **Tags:** learned-rows, kind, twin, entities
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-281 {#bug-281}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** `rmx grep` without ripgrep counts a symlink's hits as 0: on the mini (no `rg` on PATH) `test_grep_fixed_and_file_lists::test_a_symlink_and_its_target_stay_two_rows` fails `['alias.txt:0', 'a.txt:3'] == ['alias.txt:3', 'a.txt:3']`; passes here (ripgrep 15.1.0) — **2026-11-29:** ripgrep is now installed on the mini (rg 16), so no lane runs the no-rg branch any more; the test passes there for the wrong reason until it forces the no-rg branch itself
- **Files:** `src/refmatrix` grep fallback (no-rg branch); the test is not gated on rg
- **Root cause:** the no-rg branch follows or counts symlinks differently from the rg branch; a real product difference on any host without ripgrep, not only a lane artefact (to be confirmed)
- **Fix:** none yet; owner T0.9 part (c): confirm, then fix the no-rg branch (or declare rg a dependency)
- **Status:** open
- **Tags:** grep, symlink, ripgrep, mini
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-282 {#bug-282}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** `test_mcp_session_pointer::test_owner_is_the_nearest_claude_ancestor_when_claude_pid_is_unset` and `::test_owner_walk_reaches_claude_through_a_deep_chain` fail on the mini lane only (`assert 0 == 2`), pass on the old lane at the same sha (`83125cc`)
- **Files:** `tests/test_mcp_session_pointer.py`, the owner walk in `src/refmatrix`
- **Root cause:** not diagnosed: the tests appear to depend on the host's process ancestry (a `claude` ancestor), which an ssh-launched lane does not have
- **Fix:** none yet; owner T0.9 part (c): make the test build its own ancestry (rule 4) or fix the walk
- **Status:** open
- **Tags:** test-isolation, mcp, mini
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-289 {#bug-289}

- **Opened:** 2026-11-18
- **Release:** -
- **Symptom:** No test runs the hub's own lifecycle: nothing starts a real `Hub.run()`, serves through it and stops it. `tests/test_bug129_hub_pidfile.py` calls the real `Hub.run` only on its stand-down paths (a hub that loses the port, or starts inside a live hub's startup, exits before its model workers start); `tests/test_task4_6_r5_remedy.py` only records the call; the bus tests use `_MiniHub` (real `Bus`, real `Hub._op_bus_*`, real socket path, no lifecycle). Found by green-t04 while re-anchoring the `_MiniHub` registry row (L186, 2026-11-18)
- **Files:** `src/refmatrix/hub.py` (`Hub.run`), tests
- **Root cause:** coverage gap, not an observed failure: the hub's start/serve/stop path (model workers, watchdog, bus, socket binding, graceful stop) is exercised only live
- **Fix:** open: a headless real `Hub.run()` child test (start, one bus round trip, one model call, stop) on a short `mkdtemp()` root; candidate for the T0.9 (c) kit or W1, whichever lands first
- **Status:** open
- **Tags:** hub, coverage-gap, tests
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-291 {#bug-291}

- **Opened:** 2026-11-18
- **Release:** -
- **Symptom:** `tests/test_grep_flags.py:160,243-294` swaps `sys.stdin` by plain assignment (`_sys.stdin = io.StringIO(...)`) and never restores it, so later tests in the same process read a stale stdin; and the T0.4 R4.2 boundary guard cannot see a plain-assignment swap (`os.kill = fake`), a loop-variable attribute name (`for n in ('run','Popen'): monkeypatch.setattr(subprocess, n, f)`), a subscript chain (`sys.modules['refmatrix.daemon'].subprocess`) or keyword-only `setattr(target=…)` (bsd-t04 confirm-lite MEH-b, 2026-11-18; static AST sweep: the stdin assignments are the only in-tree instance, and the file is registered through its monkeypatch row 238)
- **Files:** `tests/test_grep_flags.py`, `tests/test_mock_registry_coverage.py`
- **Root cause:** raw assignment bypasses monkeypatch's restore; the guard scans calls, not `ast.Assign` targets
- **Fix:** open: the stdin swaps go through `monkeypatch.setattr(sys, "stdin", …)`; the guard treats an `ast.Assign` to a boundary attribute like a `setattr`, with the two missed shapes added to `_SEEN`; an isolated-agent small fix (T1 lane)
- **Status:** open
- **Tags:** tests, isolation, guard, stdin
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-298 {#bug-298}

- **Opened:** 2026-11-19
- **Release:** -
- **Symptom:** `tests/test_models_offline.py::test_the_hub_constant_is_restored` fails on the local lane (slot rmxtest1, the file run alone: 1 failed, 14 passed, 1 skipped) at base `1fadfb61` and at S1 `7d9cdca8` alike: `assert constants.HF_HUB_OFFLINE is want` / `AssertionError: assert False is True` (found by green-s1, 2026-11-19; logs `s1-green-base-offline.log`, `s1-green-tip-offline.log` in the S1 green clone)
- **Files:** `tests/test_models_offline.py`; `huggingface_hub.constants`
- **Root cause:** test-side. The `no_network` fixture deleted `HF_HUB_OFFLINE` BEFORE the first import of `huggingface_hub.constants`, so under `HF_HUB_OFFLINE=1` the constant was born False; the monkeypatch restore was correct (it restored False), and the test compared it to the env var (True). Production `enforce_offline()` is correct (a mutation making it a no-op turns `test_a_load_leaves_the_hub_in_offline_mode...` red)
- **Fix:** `041d2a80`: import the constants at collection and capture the ambient value; the test asserts the constant equals it (removing the fixture's restore turns it red). 125 passed, 1 skipped across the offline/discipline files, both with and without `HF_HUB_OFFLINE`
- **Status:** **recurring** (2026-11-24 release gate at `d6c2a36a`, full suite: `assert constants.HF_HUB_OFFLINE is _AMBIENT_HUB_OFFLINE` / `AssertionError: assert True is False` — the inverse of the original E line; the file alone passes. Cross-file leak: an earlier test file flips the module constant to True (production's `enforce_offline`, the cache-only rule working) after this file's collection-time snapshot. Marked `xfail(strict=False)` for R0; durable fix: snapshot at this module's first test, and find the leaking file)
- **Tags:** tests, models, offline, hf-hub, local-lane, mini-lane
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

### bug-305 {#bug-305}

- **Opened:** 2026-11-23
- **Release:** -
- **Symptom:** 56 of the 213 `tier_unit` test files spawn a process or connect to a unix socket at runtime (an audit hook over `-m tier_unit`, bsd-294a r1 s-2): e.g. `test_kwic.py` spawns rg, `test_bus.py` connects to `rmxd.sock` and `hub.sock`, `test_launchctl_label.py` spawns through `deployed_rmx`
- **Files:** `tests/tiering.py` (`tier_of`)
- **Root cause:** `tier_of` classifies by static source reads only; runtime spawns and socket connects are invisible to it. Safety holds (AC-12's live-touch guard fails the run, confirmed by bsd), so the cost is misclassification, not a live write
- **Fix:** a socket connect to a daemon/hub socket moves a file to the daemon tier; a plain tool spawn (rg, git) stays unit. Owner: T1 (the tier layout work), not 29.4a's merge (L197)
- **Status:** open
- **Tags:** test-tiers, classification, 29.4a
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-306 {#bug-306}

- **Opened:** 2026-11-23
- **Release:** -
- **Symptom:** `memory recall --fuse --rerank` skipped its rerank on 2 of 120 LongMemEval questions with ONE caller (fold-t06 r2 re-run, 2026-11-24, `--workers 1`): `# rmx: warning: rerank skipped: TimeoutError: timed out; hits unreranked`, exit 0; both calls returned in about 2.0 s; seen again in fold-t06 r3 (recall-fuse-rr alone, `--workers 1`, 02:30:57Z-02:36:07Z): 1 of 120 (`6b168ec8`, 1,904 ms vs median 2,121 ms), same text (fuse --rerank median 2.46 s, p90 3.87 s), so they did not wait out the 30 s rerank budget
- **Files:** `src/refmatrix/recall.py` / `reranker.py` (the `RERANK_PROBE_S` probe), the hub's shared rerank worker
- **Root cause:** inferred, not measured: the 1 s probe to the hub's shared rerank worker (one process serving the fleet) times out under fleet load and the call falls back to dense; the fallback is warned on stderr, so not silent, but a reranked result is not guaranteed even with one caller
- **Fix:** measure first: probe latency and the worker's queue depth when it skips; then size the probe or queue the call (no change to the probe default without a measurement)
- **Status:** open
- **Tags:** rerank, hub, shared-worker, probe, latency
- **Prior:** `impression_bsd_cost_measured_idle#root` / unknown-transcript / check-gap
- **Seen:** 2 · family budget-latency · guard -

### bug-312 {#bug-312}

- **Opened:** 2026-11-24
- **Release:** -
- **Symptom:** `tests/test_task25_1_recall_budget.py::test_ac4d_rows_parity_replica_on_and_off[replica-on]` fails on master: `assert ['fx_mem_06',...] == ['fx_mem_10',...]` / `At index 0 diff: 'fx_mem_06' != 'fx_mem_10'` — identically at master `749608ce` and on the C1 branch `4784cdd5`, side by side on a quiet machine (green-cah, 2026-11-24 00:47 PST; `workflow/review-output/cah-ac4d-master.log`)
- **Files:** `src/refmatrix/recall.py` (replica path) or the 25.1 fixture
- **Root cause:** not caused by tonight's merges: the same E line at the 0.84.0 release commit `cab0a7dc` (lane, `ac4d-at-0840.log`) and at `643f9628` (before bug-301), so it predates 0.84.0's deploy or depends on the date (a time-relative fixture is a suspect, not measured); the replica-on recall ranks the fixture's rows differently from the verb
- **Fix:** `xfail(strict=False, reason="bug-312 (flaky)")` on the replica-on case (lead, 2026-11-24, before R0's full suite; first strict in `83a1adbf`, made non-strict when green-cah's final batch at `76b6cf5e` PASSED it, so it is intermittent and a strict xfail would make the gate flaky); bisect and fix after 0.85.0
- **Status:** open
- **Tags:** recall, replica, parity, ordering
- **Prior:** `none` / n/a / novel
- **Seen:** 5 · family graph-consistency · guard -

### bug-313 {#bug-313}

- **Opened:** 2026-11-24
- **Release:** -
- **Symptom:** `content_rank(kinds=['memory','doc'])` (and `--kinds memory,doc`) misses doc bodies: a doc's body words hang off its GMD block nodes (`kind=concept`), which a kinds list without `concept` filters out — the same shape bug-300 fixed for memories (bsd-b300 r1 m-2, 2026-11-24)
- **Files:** `src/refmatrix/store.py` (`content_rank`)
- **Root cause:** bug-300's block credit is scoped to `memory` by L199; docs were never in that scope
- **Fix:** extend the L199 credit to `doc` under the same rule (kinds excludes `concept`), with the same unchanged-caller pins; untracked until now
- **Status:** open
- **Tags:** bm25, gmd-blocks, docs, retrieval
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-314 {#bug-314}

- **Opened:** 2026-11-24
- **Release:** -
- **Symptom:** A memory written by plain `rmx memory add` (not a GMD file through the bridge) has no `mentions` postings, so the BM25 leg of `memory recall --fuse` cannot see it at all (bsd-b300 r1 observation, 2026-11-24)
- **Files:** `src/refmatrix/store.py` (`add_memory`), `cli.py` (`memory add`)
- **Root cause:** `memory add` writes the entity and its body but never runs the concept/mention extraction that ingest does
- **Fix:** extract mentions for an added memory's body (the same path ingest uses), with a test through `rmx memory add` then a fused recall
- **Status:** open
- **Tags:** memory, bm25, mentions, add
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-315 {#bug-315}

- **Opened:** 2026-11-24
- **Release:** -
- **Symptom:** After bug-301, `content_terms` still keeps a sentence-final period: `'… in Tokyo.'` → `'tokyo.'`, which never resolves to the concept `tokyo` (bsd-b300 r1 observation, 2026-11-24)
- **Files:** `src/refmatrix/terms.py`
- **Root cause:** bug-301's strip set `?!,;:()[]{}"'` left `.` out on purpose to keep `refmatrix.store`, `a.b_c` intact; a TRAILING `.` was not separated from an internal one
- **Fix:** strip a trailing `.` (internal `.` kept), extend bug-301's parametrized cases with `Tokyo.` and `a.b.`
- **Status:** open
- **Tags:** terms, tokenizer, bm25
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-317 {#bug-317}

- **Opened:** 2026-11-24
- **Release:** -
- **Symptom:** A plain `rmx memory dedup` on the live dev catalog would fold 403 body-term concepts into their memories (3,826 edges) — found by fix-302's dry run on a read-only copy while adding the orphan-block repair (2026-11-24); nobody has run it live
- **Files:** `src/refmatrix/` (`memory dedup`)
- **Root cause:** not yet read: whether folding GMD body-term concepts into their memory is dedup's intent or a side effect of how it matches; until then the orphan repair is its own `--orphan-blocks` step that runs no fold
- **Fix:** read dedup's fold rule against ADR-0003/0005 and decide; never run a plain `memory dedup` on a live store until then
- **Status:** open
- **Tags:** memory, dedup, gmd-blocks
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-320 {#bug-320}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** `rmx save-state --commit` runs `git add -A` (`src/refmatrix/cli.py` save-state, `_ss_sh(["git", "add", "-A"], repo)`), so a save-state while agents or another session edit the shared tree commits their unfinished work under a save-state message (rule R029; memory `feedback_save_state_commit_adds_all`)
- **Files:** `src/refmatrix/cli.py` (save-state `--commit`)
- **Root cause:** the commit step stages the whole tree, not the session's own changes
- **Fix:** stage only this session's Edit-family paths from its STM ring plus save-state's own files; list every other dirty path on stderr as not staged; never `-A` (L242, Q79)
- **Status:** open
- **Tags:** save-state, git, shared-tree, stm
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard -

### bug-322 {#bug-322}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** After a deploy, the hub did not restart on the version handshake within 90 s (0.85.0 and 0.85.1); the lead restarted it by hand (`rmx hub stop` + one `launchctl kickstart`, then `rmx hub relaunch-fleet`). Raised by I1.a C8 (`workflow/review-output/i1a-memory-edits.md#c8-registry`)
- **Files:** `src/refmatrix/hub.py` (version handshake)
- **Root cause:** not measured: the handshake either does not trigger a self-restart or its check interval exceeds 90 s
- **Fix:** measure what the handshake does on a version change (one deploy, watch `rmx hub status` + the hub log); until then ORCHESTRATION `#release` step 3 restarts the hub explicitly
- **Status:** open (seen again at 0.86.0, 2026-11-25: hub STALE after relaunch-fleet; stop + one kickstart)
- **Tags:** hub, deploy, handshake
- **Prior:** `none` / n/a / novel
- **Seen:** 3 · family daemon-concurrency · guard -

### bug-323 {#bug-323}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** `rmx memory recall "<phrase>" --k 3` misses a memory whose body holds the phrase verbatim, right after the bridge stored it: 4 of 7 I1.a AC-8 phrases missed ("inert at the shim", "names every file that differs", "relaunch-fleet version handshake 90 s", "SKETCHY earns no second round"); `memory get` shows each body with the text, and a longer topical query ranks `feedback_rmxgrep_plain_env_is_standing` first (-36.9). 2026-11-25, lead
- **Files:** recall ranking (`verbs.memory_recall` / reranker)
- **Root cause:** not measured: short distinctive phrases lose to topical neighbours; exact-phrase evidence is not weighted
- **Fix:** measure: per phrase, is the memory in the candidate set before rerank, and where does it rank; then an exact-substring boost or lexical leg if the candidate is present but sunk
- **Status:** open
- **Tags:** recall, ranking, memory
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-324 {#bug-324}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** `enforce-test-to-file.sh` blocks a command that only READS a test log whose name contains `pytest` (`cd workflow/review-output && wc -l < pytest-085-gate.log; tail -n 25 …`): "BLOCKED: capture test output to a file (do not run tests inline)." 2026-11-25, lead
- **Files:** `.claude/hooks/enforce-test-to-file.sh` (cat-herder baseline hook)
- **Root cause:** the runner match `\bpytest\b` treats `-` as a word boundary, so `pytest-085-gate.log` reads as a runner; the read-only exclusion only applies when the command STARTS with cat/grep/wc/…, not after a `cd … &&`
- **Fix:** match an invocation (`-m pytest`, a `pytest` command word), not a substring of a path; or exclude tokens followed by `-`/`.`; ship in the template (H1)
- **Status:** open
- **Tags:** hooks, cat-herder, false-positive
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-327 {#bug-327}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** `tests/test_task3_6_r9_remedy.py::test_no_site_words_a_daemon_transport_error_itself` failed on the bug-325 branch (`e7bd45d5`, lane b325-verify): "these handlers word a store-daemon transport error themselves" naming `cli.py:15912`, `cli.py:15917`, `daemon.py:2452`, `daemon.py:4749`, `reranker.py:449`, `verbs.py:637`, `verbs.py:2672`, none of them changed; it passes on master. 2026-11-25, lead
- **Files:** `tests/transport_guard.py` (`Corpus.__init__`: `self.fns.update(f)` over every module)
- **Root cause:** the guard keys functions by BARE NAME across all of `src/`: a new module's `SupersedeView._load` overwrote another module's `_load` in `fns`, the overwriting one reaches a dial wrapper, so `_load` became a "wrapper" and the fixed point flooded (some 600 names). The same collision can also REMOVE a real wrapper (a later same-named non-dialling function replaces it) and hide a true second classifier: a false negative the guard cannot see
- **Fix:** not fixed: bug-325 renames its method (`_load` → a unique name); the guard needs module-qualified keys (or a per-name union with the overwrite direction tested both ways), with a planted collision in each direction as its must-fail cases
- **Status:** open
- **Tags:** tests, guard, transport, name-collision, false-negative
- **Prior:** `impression_bsd_resolve_is_not_an_identity#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-333 {#bug-333}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** ch-bsd i1b3 r1 S3 (2026-11-26): `<store>/stm/hook_failures.jsonl` is never reaped and sits outside the `jsonl_ledger` helper; under a persistent failure (an old rmx after a rollback, an unwritable stm/) it grows one row per matching tool call, and `failure_report` reads the whole file at every SessionStart
- **Files:** `src/refmatrix/instructions.py` `failure_report`, the generated wrapper in `hooks.py`
- **Root cause:** I1.b3 wrote the failure ledger as a bare append (the shell wrapper has no lock) and keys its reported state by row count, so any reap would shift the counts
- **Fix:** open: reap under the helper at report time, store a byte offset instead of row counts, change the wrapper and the report together; small fix after I1.b3 merges
- **Status:** fixed `47f8baf2` (33.2, 2026-12-09; bsd-0940 closed i1b3-r1-S3)
- **Tags:** hooks, ledger, growth, instructions
- **Prior:** `task-I1.b2-marker-and-ledger#d6` / brief / salience-miss
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-337 {#bug-337}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** lead, 2026-11-26, while measuring load: `/usr/bin/grep -rnHiF -e Used <root>` at 100% CPU for ~7 s per call under green-u1's AC-13 scan-prompt timing, whose root holds only a 1.5 GB `.refmatrix/` catalog copy; the process ran with `PATH=/usr/bin:/bin`
- **Files:** `src/refmatrix/context.py` `_grep_backstop`
- **Root cause:** with `rg` on PATH the floor skips hidden dirs (`.refmatrix`, `.git`, `.venv-eval`) by rg's defaults; without it the fallback `grep -rnHiF` reads the whole tree (every catalog slot, Lance files, logs) and filters by extension and `.refmatrix_ignore` only on the output. A hook launched with a PATH missing `/opt/local/bin` (the Herdr `bash -l` case) takes the fallback on every prompt, bounded only by the 15 s backstop timeout. **Measured the same day by green-u1:** hook-form scan-prompt calls on the catalog copy each waited 15-75 s in 15 s steps, one backstop timeout per floor call, before and after U1 alike, so a hook that takes the fallback can stall a prompt for over a minute
- **Fix:** open: the fallback passes `--exclude-dir` for hidden dirs and the ignore set, or walks the file list `should_ignore` allows; a test runs the floor with `rg` hidden from PATH over a root holding a large `.refmatrix/` and asserts no catalog file is read. Small fix, group B
- **Status:** open
- **Tags:** context, grep-floor, scan-prompt, latency, path
- **Prior:** `feedback_hook_exit_127_check_launcher_path` / injected / salience-miss
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-342 {#bug-342}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** red-h1c1, 2026-11-26 (while fixing bug-338): the hook render does not call `cctree.slug_for`; `handoff.default_memory_dir` (`src/refmatrix/handoff.py:52`) carries its own copy of the slug rule (`/` and `_` to `-`). The two agree today
- **Files:** `src/refmatrix/handoff.py`
- **Root cause:** a second copy of the memory-dir slug rule in `src/`, the bug-254 class: a change to one copy silently splits the memory dir the hooks bake in from the one recall reads
- **Fix:** open: `default_memory_dir` calls `cctree.slug_for`, and a guard test asserts the hook-baked slug equals `cctree.slug_for` for a path holding `/`, `_` and `.`; small, group B
- **Status:** open
- **Tags:** slug, memory-dir, handoff, hooks, duplication
- **Prior:** `bug-254` / unknown-transcript / check-gap
- **Seen:** 1 · family memory-session · guard prose-only

### bug-343 {#bug-343}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** align-row5, 2026-11-26 (spec alignment, row 5): save-state's lint leg returns standing warnings on every save. On `savestate_fd45323ccbb8` that was 11 warn lines, 2,639 B: one `unknown-memory-type` and ten single-file `dangling-doc`. The CLI prints the last stdout line (`cli.py:14562-14566`); the MCP verb returns the whole stdout (`verbs.py:1806`)
- **Files:** `src/refmatrix/handoff.py`, `src/refmatrix/verbs.py`, `src/refmatrix/cli.py`
- **Root cause:** save-state's single-file lint of the new save-state reports warnings that the single-file mode always raises (`dangling-doc` for every cross-doc link) and the enum gap 31.4 R3 closes; nothing filters the known single-file classes, and the verb hands all of it to the agent, which pays for it in tokens
- **Fix:** open: the lint leg reports errors and counts warnings by class (one line), never the warn lines; 31.4's enum line removes the `unknown-memory-type` one; small, group B
- **Status:** open
- **Tags:** save-state, lint, tokens, mcp
- **Prior:** `feedback_hook_text_is_paid_in_tokens` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-350 {#bug-350}

- **Opened:** 2026-11-27
- **Release:** -
- **Symptom:** green-311r6, 2026-11-27 (31.1 R6, F6): `purge_entity`'s `tracked_files` delete never runs: it runs after the `entities` row is deleted and selects by it, so the semantic pass's re-stamp is the only thing that keeps `tracked_files` right (why R6's mutation 23 cannot be observed)
- **Files:** `src/refmatrix/store.py` (`purge_entity`)
- **Root cause:** the `tracked_files` delete reads the entity row after the row's own delete
- **Fix:** not fixed: order the delete before the entity delete, or select by path; a test that purges an entity with no later semantic pass and reads `tracked_files`
- **Status:** open
- **Tags:** store, purge, tracked-files, dead-code
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-354 {#bug-354}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-311r6's confirm-lite on the R6 fold ([[bsd-311r6-c-b780f4a4]] c-S1), from reading the code: `rmx memory link m mentions X` (or titles, aliases, lead) is cleared when m.md is next edited and bridged
- **Files:** `src/refmatrix/daemon.py` `_op_memory_link`, `src/refmatrix/cli.py` (memory link's local path)
- **Root cause:** `memory link` calls `add_concept` / `link` with `protected=False` and has no pin and no `--no-protect`, so under L328 (the pin is the provenance for body links) its link is indistinguishable from a GMD body link; base's `purge_path` cleared it the same way
- **Fix:** L330 (3): `rmx memory link` pins as `rmx link` does, with `--no-protect` for parity; a case through the CLI and MCP: a memory link survives an edited bridge
- **Status:** open
- **Tags:** memory, link, protect, r6
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard -

### bug-371 {#bug-371}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-m3 (G32 confirm-lite, [[bsd-m3-g32-confirm-0d49675c]] m3-S3, m3-M1 to m3-M7): claims the 21.5 m1 corrections withdrew by cross-reference still stand in the text (the relation-gaps title and `#combos` / `#shortlist` / `#gmd-gap`; term-clique `#verdict` gives the voided placebo as a reason; usage-weight `#verdict` "trustworthy"), plus seven count and wording slips (an unmeasured "mostly cancelled", 86 vs 84 rows, ~4x vs 6.75x, two `rel:` evidence populations unnamed, "all of the signal" for main loop only, 0.35 precision applied beyond its sample)
- **Files:** `bb93a3bc:workflow/measurements/task-21.5-relation-gaps-2026-11-13.md:4` (`title`) "title: "Relation gaps for relevance matching (2026-11-13): code-structure 2-hop and GMD-provenance combos beat chance; GMD rel: gap = bare doc-id targets bound to a same-named concept (bug-216)""; `bb93a3bc:workflow/measurements/task-21.5-relation-gaps-2026-11-13.md:53` (`#combos`) "mentions>.called_by< + mentions>.defines< 2.7% (38/1,396, control 0.8%). The GMD-provenance"; `bb93a3bc:workflow/measurements/task-21.5-relation-gaps-2026-11-13.md:76` (`#gmd-gap-correction`) "> first): 67.4% of 5,431 `rel:` evidence rows land path-less, ≥ 1,909 of them on a doc that IS ingested."; `bb93a3bc:workflow/measurements/task-21.5-relation-gaps-2026-11-13.md:87` (`#gmd-gap`) "amends 250, implements 102). The strongest combos above ride derives-from / related-to / part-of,"; `bb93a3bc:workflow/measurements/task-21.5-relation-gaps-2026-11-13.md:106` (`#shortlist`) "2-3× chance; refmatrix only); GMD-provenance combos on derives-from with related-to / part-of"; `bb93a3bc:workflow/measurements/task-21.5-relation-gaps-2026-11-13.md:108` (`#shortlist`) "- **Derive:** the missing GMD `rel:` edges (67-81% never reach `entity_links`; highest leverage,"; `bb93a3bc:workflow/measurements/task-21.5-term-clique-2026-11-13.md:107` (`#verdict`) "- Term overlap: **no** — below the control after stratification, placebo equal or higher, CAUSED 0/40."; `bb93a3bc:workflow/measurements/task-21.5-term-clique-2026-11-13.md:108` (`#verdict`) "- (1) memory subjects: **no** — O/E 0.57, placebo DiD 0; cannot fire in cliquedb."; `bb93a3bc:workflow/measurements/task-21.5-term-clique-2026-11-13.md:110` (`#verdict`) "- (3) store communities: **no** — the +5 pt raw lift is item composition (O/E 0.97, placebo above real, CAUSED 0/40)."; `bb93a3bc:workflow/measurements/task-21.5-term-clique-2026-11-13.md:81` (`#not-signal`) "2. **Placebo** (same item and prior context vs activity from a random prompt of another session),"; `bb93a3bc:workflow/measurements/task-21.5-term-clique-2026-11-13.md:172` (`#review-m1`) "real session's later work carries the item's new terms ~4× more than another session's"; `bb93a3bc:workflow/measurements/task-21.5-usage-weight-2026-11-13.md:68` (`#verdict`) "The binding constraint is evidence (93 / 15 trustworthy used units; 3 / 1 in control). If wanted,"; `bb93a3bc:workflow/measurements/task-21.5-usage-weight-2026-11-13.md:90` (`#addendum-placebo`) "prompt of another session (prompt-term exclusion from the real prompt — a milder form of the term-clique placebo bias, mostly cancelled by the ratio of ratios), per arm; difference-in-differences as a"; `bb93a3bc:workflow/measurements/task-21.5-usage-weight-2026-11-13.md:115` (`#review-m1`) "whose labelled precision is 0.35 [0.19, 0.54] ([[bsd-215m1-measurements-r1#s3]]). The binding"; `bb93a3bc:workflow/measurements/task-21.5-r12-pilot-2026-11-13.md:14` (`#root`) "Run by `lbl-215` at the user's direction (pilot first, approval track kept: pilot before"; `bb93a3bc:workflow/measurements/task-21.5-r12-pilot-2026-11-13.md:66` (`#by-leg`) "- **match_on:** `bash_name` 0 CAUSED of 46, C+I 1/46 = 0.02 [0.00, 0.11] (main loop 0/23 [0, 0.14] — meets R12's per-stratum drop rule); `bash_path` C 5/75, C+I 11/75 = 0.15 [0.08, 0.24], main loop C+I 9/26 = 0.35 [0.19, 0.54] — all of the signal; `path` / `name` / `mcp_name` were absent from the sample (none of the 121 sampled headline pairs used them)."; `bb93a3bc:workflow/measurements/task-21.5-r12-pilot-2026-11-13.md:123` (`#recovered-counts`) "them (19:30-19:33 UTC). Files A and D are byte-identical to `lbl-215`'s own printout of them (86"; `bb93a3bc:workflow/plans/plan-21-agent-context-usage-tasks/task-21.5-tool-used-signal.md:938` (`#r12`) "CAUSED+INFORMED pairs, [[measurement-task-21.5-r12-pilot-2026-11-13#by-leg]]); if it is"
- **Root cause:** a correction withdrew claims by pointing at them from a new section and left the original sentences, titles included, standing; nothing checks that every anchor a correction voids is marked
- **Fix:** fix-g23 `e9de4112`: each line the report names is struck (`~~…~~`) or corrected in place with a dated note naming bsd-m3 and its finding anchor (m3-S3: the relation-gaps title, `#combos`, `#shortlist`, `#gmd-gap`, term-clique `#verdict`'s placebo reasons and `#not-signal` item 2, usage-weight `#verdict` "trustworthy"; m3-M1 to m3-M7: "not measured", the repeated phrase, 84 data rows, 4.3× / 6.75×, the 5,431 unit beside bug-219's 36,121, "main-loop signal" in the pilot and row 15 rev 4, the 0.35 precision's `bash_path`-only scope); no verdict changed, each rests on the stratified control comparison. m3-S2 ("bug-216 (suspected)", the phase-2 rerun) is its own open finding, not touched
- **Status:** open
- **Tags:** measurement, 21.5, docs, correction, g32
- **Prior:** `bsd-215m1-measurements-r1` / read / check-gap
- **Seen:** 1 · family docs-process · guard prose-only (docs; no check that a correction's voided anchors are marked)

### bug-372 {#bug-372}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** probe-m2 (M2, [[measurement-m2-cross-partition-rel-2026-11-29]] C2c, C2e): a project doc's `rel: related-to -> [[<memory id>]]` whose memory row is in another partition binds to a path-less **concept** of the same name in the citer's partition when one exists (a prose mention mints it), not to the memory and not pending; a pending row turns into that concept bind on the citer's next re-process
- **Files:** `src/refmatrix/ingest_gmd.py` (`_resolve_target_eid`, `:490-523`)
- **Root cause:** the bare-id lookup is `doc`, then `memory`, then `concept`, each scoped to the citer's partition; a memory outside it misses, and the concept leg catches a same-named concept (bug-216's class, a mis-bind, across partitions)
- **Fix:** open: 31.6's one resolver (R1/R4) and 26.5 part 2's R-220f (L339) decide the cross-partition outcome; the (g) leg seeds or asserts the concept case
- **Status:** open
- **Tags:** gmd, rel, partitions, memory, misbind, m2
- **Prior:** `bug_registry#bug-216` / read / check-gap
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-373 {#bug-373}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** probe-m2 (M2, `#incidental`): for one unresolved `rel:` line the ingest report says `unresolved refs: 2` and lists the line twice, the second time with doubled brackets around the target
- **Files:** `src/refmatrix/ingest_gmd.py` (`:2147`, `:2189`)
- **Root cause:** the unresolved line is appended once per wikilink and again as the whole target string
- **Fix:** open: report-text only, no edge affected; fold into 31.6's ingest-side change
- **Status:** open
- **Tags:** gmd, report, ingest
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-385 {#bug-385}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-311 r1 M1 ([[bsd-311-r1-2a88057d]]): the lint skips a refused doc's own `[[…]]` and `rel:` reference checks (`main._ingest` returns before `docs[key] = doc` when `type_refused`), though 31.1 R3 says its other checks still run
- **Files:** `tools/gmd/lint.py` (upstream `~/claude_tools/gmd/lint.py`)
- **Root cause:** the refusal keeps the doc out of the id table, and `resolve_refs` walks only that table
- **Fix:** not built: 31.6's entry (it changes the same upstream lint), after 29.5 (L349)
- **Status:** open
- **Tags:** lint, gmd, refusal, 31.1
- **Prior:** `task-31.1-frontmatter-type-refusal#r3` / read / check-gap
- **Seen:** 1 · family other · guard prose-only

### bug-386 {#bug-386}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-311 r1 M2 ([[bsd-311-r1-2a88057d]]): `rmx ingest` on a previously ingested doc that is now refused keeps its old rows and ids (better than `#r2-row`'s "absent") but writes the refused version's markdown record: with a list `id:` a twin `docs/a.md` row appears and is purged on alternate runs; with a list `title:` the record lands on `adoc`
- **Files:** `src/refmatrix/ingest.py`, `src/refmatrix/ingest_gmd.py`
- **Root cause:** the markdown pass runs on a file the GMD pass refused; `markdown_doc_name` falls back to the relpath for a list id
- **Fix:** not built: spec text `#r2-row` and the markdown pass, at 31.6's entry, after 29.5 (L349)
- **Status:** open
- **Tags:** ingest, gmd, refusal, 31.1
- **Prior:** `task-31.1-frontmatter-type-refusal#r2-row` / read / check-gap
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-390 {#bug-390}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-0890 r1 S4 (2026-11-29): an `asked` ledger row (`instructions._row`) carries no `tool_use_id` and no outcome for the user's answer, so L351's exit count (7 days, zero wrongful blocks the user did not approve) can only be built by hand from transcripts, joined on session and time
- **Files:** `src/refmatrix/instructions.py` (`_row`)
- **Root cause:** the ledger row was designed for deny / inject outcomes; an `ask`'s outcome is the user's answer, which happens after the hook returns, in the transcript
- **Fix:** a row field (`tool_use_id`) plus a script that joins `asked` rows to the transcript's approve or deny; owner: window 1's install step, before day 7. The join script is built without the field (2026-12-01): `scripts/stats-window1-asks.py` matches each row by session, agent, tool and time (day 3: 10 asks, all joined but the synthetic live check); the row field stays open
- **Status:** open
- **Tags:** instructions, ask, ledger, window-1, l351
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-395 {#bug-395}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-0890's confirm on `3d7f3102` (C1, OPEN 0890-c-C1, 2026-11-29): a subagent whose cwd is inside `~/.claude/projects/<slug>/` gets no ask for a dev-tree store write: `cd ~/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory && rmx ingest-gmd --as-memory .` and `… && rmx sync` both pass `subagent-store-write`. 0 such writes in 30 days of real calls
- **Files:** `src/refmatrix/instructions.py` (`store_tree`, `_where`)
- **Root cause:** `cli._root` (through `discovery.resolve_root`) resolves a projects-slug cwd to that project's store, while `where: store` judges with `store_tree`, which walks up for a `.refmatrix`, skips the home store and knows no slug mapping, so it finds no store there; bug-389 put `discovery.resolve_root` behind `where: user-store` only
- **Fix:** not built: `where: store` asks `discovery.resolve_root(target)` and holds for a non-scratch project store (one resolver for both specs); owner: after 0.89.0
- **Status:** open
- **Tags:** instructions, where-store, projects-slug, subagent, resolver
- **Prior:** `project-profile#corpus` / injected / salience-miss
- **Seen:** 1 · family other · guard prose-only

### bug-396 {#bug-396}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** the lead, 2026-11-29 20:10 PST: build-h1c2 (a background subagent) sat 88 min on one Bash call. The ledger row at 18:42:00 shows `outcome: asked`, unit `dev-rmx-live-store`, agent `abuild-h1c2-3fa6cb9d979ca8d8`. The command never started (no process, no mktemp dir). The call was `P=$(mktemp -d …); cd $P && git init … ; R init --force` with `R` = the dev venv's rmx under a throwaway `HOME`/`RMX_HOME` and `-u REFMATRIX_ROOT`
- **Files:** `src/refmatrix/instructions.py` (`_call_target`, the L360 unresolved-target rule); `.claude/triggers/dev-rmx-live-store.md`
- **Root cause:** L360 made a target after an unresolved `cd $X` unknown, so `where: store` asks: the over-ask on mktemp scratch work that bsd-0890's confirm counted (11 of 15 new asks) and L360 accepted. Its cost was counted as a prompt. From a background subagent it is a stall with no deadline: the agent waits until the user answers, and the lead can neither see the prompt nor answer it (0890-r1-S1's open question, the first real case)
- **Fix:** not built: (a) a `cd` to a variable assigned by `$(mktemp -d …)` earlier in the same command resolves to a scratch dir (the common shape); (b) the window-1 L-row says a subagent ask stalls it until answered; owner: window 1's batched over-ask fix (L351)
- **Status:** open
- **Tags:** instructions, ask, subagent, stall, unresolved-target, window-1
- **Prior:** `bsd-0890-r1-0e02f931#s1` / read / check-gap
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-397 {#bug-397}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** the lead, 2026-11-29 20:09 PST: `scripts/utilization.py watch` reports `slots: 1:busy … 7:busy` with `runs 0` and no test process anywhere
- **Files:** `c4c19c2e:scripts/utilization.py:139` (`classify`) "return \"tests\"   # everything a slot user runs is lane work (rmx CLIs and daemons the tests spawn)"; `c4c19c2e:scripts/utilization.py:175` (`lanes`) "if m and classify(p) == \"tests\":"
- **Root cause:** introduced by `75e83650`. `classify` returns `tests` for every process a slot user owns. Each `rmxtest<N>` keeps idle macOS per-user agents alive for days (`distnoted`, `cfprefsd`, `lsd`, `trustd`, `secd`, `containermanagerd`, ages 3 to 14 days), so every slot always reads busy and the slot column carries no signal
- **Fix:** fix-g9 `1856ee8d` (on branch `fix-g9`): `lane_pids` walks each process's ppid chain to a `lane-local.sh` / `lane-mini.sh` process; `classify(p, lane)` reads a slot user's process as `tests` only when it is in that set or is a python / rmx process, else `slot-agent`; `sample` computes the set once for every `classify` call (the cpu tally, the hogs, `lanes`' busy and has-test-descendant reads)
- **Status:** fixed `1856ee8d`
- **Tags:** utilization, lanes, slots, classify
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family other · guard `tests/test_agent_limits.py::test_snapshot_reads_a_slot_busy_only_for_lane_work`

### bug-399 {#bug-399}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** `tests/test_instruction_checks.py::test_registry_rule_waits_for_window_two` fails on master since `18d3ae80`: `AssertionError: AC-13: bug-registry.md paths: False, instructions option on: True` (seen in H1.c2's verify shard C2 on `b94b7250`, the lead, 2026-11-30; master's files give the same E)
- **Files:** `tests/test_instruction_checks.py`, `.claude/rmx-hooks.json`, `.claude/rules/bug-registry.md`
- **Root cause:** AC-13 coupled "the rule has `paths:`" to "the instructions option is on", because the window-2 commit was to do both (ADR-0007 `#removal-order`, L234). L351 installed window 1 live in ask mode, which turned the option on in `18d3ae80` while the rule correctly keeps no `paths:` until window 2; the install commit did not run this test
- **Fix:** `xfail(strict=True, reason="bug-399")` (lead, 2026-11-30): window 2's install gives the rule `paths:`, the test then XPASSes and fails strict, and that commit re-keys AC-13 to window 2's own marker
- **Status:** open (xfail strict; re-key at window 2, POP row 3)
- **Tags:** instructions, window-2, stale-premise, ac-13
- **Prior:** `refmatrix/adr-0007-instruction-architecture#removal-order` / read / check-gap
- **Seen:** 1 · family docs-process · guard `test_instruction_checks.py::test_registry_rule_waits_for_window_two` (strict xfail)

### bug-402 {#bug-402}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** agent-defs' report (2026-11-30): `scripts/merge-master.sh` merged the clone's local `master`, stale at `d1a2a811`, not the dev tree's; caught only by comparing shas
- **Files:** `scripts/merge-master.sh`
- **Root cause:** the script merges the clone's own `master` ref without a fetch from the dev tree (its `origin`), so a clone whose local `master` lags merges an old master silently and its verify runs against it
- **Fix:** open: the script fetches `origin master` and merges `origin/master` (or refuses when the local ref lags), with a test on a clone whose local master is behind. Small, group B
- **Status:** open
- **Tags:** merge-master, clones, stale-ref
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-423 {#bug-423}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** D23's count at 29.5's merge (2026-11-30): after `src/refmatrix/cli.py` left the tree and the sync ran, the dev-tree store still holds 255 `code` entities on that path in partition 68 (`sessions-refmatrix`) and its `tracked_files` row there (and the `pysem:` row in partition 4); the sync purged only partition 4's 439
- **Files:** `src/refmatrix/sync.py` (`purge_path` on a deleted path), `src/refmatrix/store.py`
- **Root cause:** bug-098's writer-side partition race (fixed 0.77.1) left project rows in the sessions partition (2,658 code + 401 doc then); a deleted file's purge runs in the project partition only, so those rows never leave, and `rmx context` can still return symbols of a file that no longer exists
- **Fix:** open: a one-time cleanup of partition 68's project-tree rows (backed up, announced), or a purge that reaches every partition tracking the path; L371's `reingest --force` at 0.90.0's deploy is checked first for whether it clears them. **Leak-audit 2026-12-06:** the root cause above is stale: the race is live (bug-586)
- **Status:** open
- **Tags:** partition, purge, sessions, stale-rows
- **Prior:** `bug_registry#bug-098` / read / check-gap
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-426 {#bug-426}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 M2 ([[bsd-267-257fe8f6#m2]]): `_op_memory_index_graph`'s writer fallback (partition not yet in the replica) waits on `_store_lock` with no server-side bound; a bounded client leaves a pool thread stuck per call
- **Files:** `src/refmatrix/daemon.py` (`_op_memory_index_graph`)
- **Root cause:** the deadline is the client's only
- **Fix:** open: build-267: a server-side bound on the fallback's lock wait
- **Status:** open
- **Tags:** memory-index, daemon, lock
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-429 {#bug-429}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 M5 ([[bsd-267-257fe8f6#m5]]): AC-B3's "commit still lands" leg is not asserted (and cannot hold in [hung] or [down]); no busy-pool case; the graph read may spend the whole deadline before the promote
- **Files:** `tests/test_memory_index.py`, `src/refmatrix/handoff.py`
- **Root cause:** the deadline is shared by the graph read and the rest of save-state
- **Fix:** open: build-267: assert the commit leg where it can hold; the graph read gets a share of the deadline
- **Status:** open
- **Tags:** memory-index, save-state, budget
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-440 {#bug-440}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** The dev-tree merge gate fails `tests/test_repo_hooks_in_sync.py::test_this_checkout_is_composed_and_current` on any merge that bumps a packaged template: "this checkout's artifacts are not current ... stale .claude/agents/ch-bsd.md 2.0.1 -> 3.0.0 (pending major)" and "drift .claude/rmx-instructions.json is out of sync with its units" (merge-gate-038976b1, the fix-bsd-rules merge, 2026-11-30)
- **Files:** `tests/test_repo_hooks_in_sync.py` (`test_this_checkout_is_composed_and_current`), `scripts/ptest.py` (`mode_merge_gate`)
- **Root cause:** the test `git clone --shared`s the repo, which checks out the committed HEAD (the pre-merge commit while `git merge --no-commit` is in progress), but imports `compose`/`hooks` and the packaged templates from the working tree, which holds the merge: HEAD's 2.0.1 copy is judged against the merge's 3.0.0 template
- **Fix:** open: clone the index state (or a temp commit of the merge) when MERGE_HEAD exists, or have the merge gate run this test after a scratch commit; until then this one failure in a merge gate is read against the committed merge by a re-run on the single lane
- **Status:** open
- **Tags:** tests, merge-gate, devtree, false-positive
- **Prior:** `feedback_review_clones_cannot_see_dev_tree_failures#root` / injected / check-gap
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-442 {#bug-442}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** bsd-h1c3 (partial, S2): an amended or superseding practice unit is compiled with its `{{param}}` unfilled and no error: the probe compiles `"match": {"command": "^{{test-runner}}( |$)"}` with prefilter `{{test-runner}}`
- **Files:** `src/refmatrix/practices.py:367,437,448-452`
- **Root cause:** `by_pack` is built before the supersede/amend step; the fill walks `by_pack` only, so the merged unit and a local superseding unit are never filled and the unfilled-parameter check never runs on them
- **Fix:** open: fill after the supersede/amend step, over every unit with `needs:`; latent until H1.d gives a stack `supplies:`; one agent (a bug fix), test first
- **Status:** open
- **Tags:** practices, parameters, silent
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-445 {#bug-445}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** bsd-h1c3 (partial, MEH): a timed-out check exception test kills only `sh` and leaks the process group (`start_new_session=True`); exception tests run serially against the shared deadline, so a slow one leaves later checks "could not run"
- **Files:** `src/refmatrix/checks.py:300,391`
- **Root cause:** the timeout kills the direct child, not its session's group
- **Fix:** open: kill the process group on timeout; one agent
- **Status:** open
- **Tags:** checks, timeout, process-group
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-448 {#bug-448}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** The 0.90.1 deploy's `git merge --ff-only` in `~/refmatrix` (2026-11-30) ran the deploy tree's post-merge rules check, and `gmd-lint` failed it: "a linted GMD doc the store ingest excludes, by pattern `refmatrix` in /Users/tholley/.refmatrix/.refmatrix_ignore" for `.claude/PROJECT_PROFILE.md` and two eval READMEs
- **Files:** the deploy tree's git hooks; `~/.refmatrix/.refmatrix_ignore`; the gmd-lint check
- **Root cause:** the deploy tree is a checkout with the rules check's git hooks, and the global store's ignore pattern `refmatrix` matches the deploy tree's path, so every doc there reads as excluded
- **Fix:** open: the rules check skips the deploy tree (it is not a working tree), or its hooks are not installed there
- **Status:** recurring
- **Tags:** deploy, generated-config, lint
- **Prior:** `none` / n/a / novel
- **Seen:** 3 · family generated-config · guard prose-only

### bug-449 {#bug-449}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** After the 0.90.1 deploy the global store reports "derive[global]: gmd derived by code that has since CHANGED — re-derive with `rmx reingest --force`", but that command run from `~` walks `/Users/tholley` as a repo tree; the store's 232 memories have no source path, and its ~3,443 doc and ~1,296 code entities come from the era its daemon watched `$HOME` (`/private/var/folders/...` 1,653, `~/Library/Mail` 121, the pnpm store, bdep repos 667)
- **Files:** `~/.refmatrix` (global store), `cli` reingest / the derive-stamp notice
- **Root cause:** the stale-derive notice names one remedy for every store, but the global store is memory-only (`.refmatrix_ignore`: "The global store is memory-only"), so its remedy walks the wrong tree; the `$HOME`-watch leftovers were never purged
- **Fix:** open: the notice names a remedy that fits a memory-only store (or none), and a curated purge of the non-memory entities (announced, backed up), the user's call
- **Status:** open
- **Tags:** derive, global-store, memory
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-450 {#bug-450}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** POP row 4b (the builder and runner agent definitions, 0.90.0, deployed in 0.90.1) left one check undone: `scripts/agent-isolated.sh --agent ch-builder` was never probed, so whether an isolated ch-builder run loads its definition, overlay and preloaded skills is unverified
- **Files:** `scripts/agent-isolated.sh`; `.claude/agents/ch-builder.md`
- **Root cause:** the row merged on its in-session use (full-0900, the builders) and the isolated path was not exercised
- **Fix:** open: one probe run of `agent-isolated.sh --agent ch-builder` on a lane slot, its loaded skills read from the transcript; slated for release 0.90.2 (L398)
- **Status:** open
- **Tags:** agents, lanes
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-451 {#bug-451}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** The full suite takes ~90 min on the full-suite slot (full-0901 1:34:29; build-1j4's base profile 57:33 + 53:43 in two halves) against process v2's 45-minute budget (L386); folding and cutting will not close it: the cut files cost 157 s, while 5,018 s sit in tests over 0.5 s, spread over ~1,600 tests that each start a daemon (0.5-5 s), and `tests/test_instruction_units.py` alone takes 820 s (build-1j4's profile, 2026-11-30)
- **Files:** the suite (`tests/`), `scripts/lane-local.sh` (FULL mode), the sandbox daemon fixtures
- **Root cause:** a daemon per test and a serial runner; the budget assumed the bloat was the cost
- **Fix:** open: three levers, measured before chosen: the sharded runner on slot 7 (`LANE_RUNNER=ptest`, build-1j4's second full run measures it), a shared daemon or model worker per sandbox session, and `test_instruction_units.py`'s 820 s
- **Status:** open
- **Tags:** tests, budget, lanes
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-453 {#bug-453}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** The 1j4 merge (`831a59b6`, a test fold that moved 100 files' tests into 37 feature files) failed `seen-failing`: "tests/test_verb_daemon_states.py::test_memory_partition_never_guesses_past_an_unreadable_catalog is added in this merge and is not named with its E line" and four more, all moved tests, none new
- **Files:** `src/refmatrix/checks.py` (`builtin_seen_failing`)
- **Root cause:** the check reads a test whose node id is new as an added test; a fold or rename moves tests without changing their bodies, and the check cannot tell
- **Fix:** open: a test whose body (or name) exists at the base under another file is a move, not an addition; slated 0.90.3
- **Status:** open
- **Tags:** checks, tests, fold
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

### bug-454 {#bug-454}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** seen-failing passes a row of `test_foo` and `AC-3` (short name, file in its section) and a row of `tests/test_x.py::test_foo` and `AC-3` with 0 problems (bsd-0902 B1, `f1probe.log`)
- **Files:** `src/refmatrix/checks.py` (`_short_row_error`, `_error_text`)
- **Root cause:** with no `E` cell the row's last other cell counts as the error
- **Fix:** green-g11a (G11a, RED red-g11a `5bf64711`, `24f57528`): first `b8ed1112` (an `E` cell or a cell naming a failure), which bsd-g11a B1 found too narrow for the project's own E column; A2 `a3f9edca`, `e9b6bc81`: a row's error is read by its column (`_table_error`: the cell under a header naming `E` or `error`, an `E …` cell, or `E …` after the name in its own cell), so an AC id or a description is no error and RED notes' E columns are read (L314 (3)); a prose E follows the node and `E line(s)` is no E (S1); bare or emphasised `pass` is no error (S2); renamed / strict-xfail count only with a reason, never negated. Replayed: 33.1, 35.4, 34.2, 35.0's merges (green-g11a `#a2`); mutants A2 mA-mI killed. A3 `28b5a304`, `fd95100f` (L611, bsd-g11a pass 2): a backticked `E …` inside a cell and a cell starting like pytest's E line also count (green-353's result cell, plan 24's `exact at base`); only `xfail(strict=True` exempts (C-S1); the unit text says notes copy each E line, never by reference. 150-merge replay vs base: 19 new stops, all true, 0 false (green-g11a `#a3`)
- **Status:** open (fix `b8ed1112`, A2 `a3f9edca`, A3 `28b5a304` on green-g11a; `fixed` at the lead's merge)
- **Tags:** checks, seen-failing, rule-7
- **Prior:** `bug_registry#bug-418` / read / salience-miss
- **Seen:** 1 · family test-isolation · guard `tests/test_instruction_checks.py::test_builtin[seen-failing/test-named-in-table-row-ac-cell]`

### bug-455 {#bug-455}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** seen-failing reports "names no error" for a line naming its mutant and log (b6551c53 `test_every_install_writer_is_preflighted`, mutant 2cb81ea4; bsd-0902 S1)
- **Files:** `src/refmatrix/checks.py` (`_names_mutant_and_log`); `workflow/implementation_summaries/process-v2-texts.md:175`
- **Root cause:** the exception needs the mutant in the repo and the log committed; review-output is gitignored and mutants live in clones
- **Fix:** open: accept the mutant sha, log name and quoted E line; a form for plant-proven guards; correct the summary; due before window 2
- **Status:** open
- **Tags:** checks, seen-failing, mutant
- **Prior:** `process-v2#bookkeeping` / read / salience-miss
- **Seen:** 1 · family docs-process · guard prose-only

### bug-458 {#bug-458}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bug-424/425/427/428/430/433/434/435 read open though fixed in 8982e089; bug-388 reads not on master though fixed in 0.90.1; bug-437 moot (bsd-0902 S4)
- **Files:** `workflow/bug_registry.md`
- **Root cause:** a fix merged through another task never touches its row
- **Fix:** open: correct the statuses; a release-time list of open rows whose sha is reachable; slated 0.90.2
- **Status:** open
- **Tags:** registry, docs, release
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-459 {#bug-459}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** `RMX_SS_GRAPH_TIMEOUT_S=abc` raises `ValueError: could not convert string to float: 'abc'` on any `rmx` command (bsd-0902 M1)
- **Files:** `src/refmatrix/handoff.py:401`
- **Root cause:** `float()` at import
- **Fix:** open: a validated parse as `checks.check_timeout_s()`
- **Status:** open
- **Tags:** save-state, knob
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-460 {#bug-460}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** After the 0.90.1 deploy's serial `rmx reingest --force` (2026-11-30, `workflow/review-output/reingest-0901-run.log`), cliquet, viascope and cliquedb exit 0 and their main partitions read clean, but each sessions partition still reads "derive[sessions-<repo>]: gmd derived by code that has since CHANGED" / "never stamped — whether the graph matches the running code is UNKNOWN" and "derive coverage[sessions-<repo>]: never stamped: embed"
- **Files:** `cli` reingest / the derive-stamp notice; the sessions partitions
- **Root cause:** not measured: `reingest --force` does not re-derive or stamp the sessions partition, or the notice reads a stamp the sessions path never writes; same notice-vs-remedy shape as bug-449
- **Fix:** open: find which command stamps a sessions partition; make the notice name it, or make `reingest --force` cover it
- **Status:** open
- **Tags:** reingest, derive, sessions, notice
- **Prior:** `bug_registry#bug-449` / read / salience-miss
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-463 {#bug-463}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** The fourth save-state of session 32c160d3 (2026-11-30, `rmx save-state` after `67441679`) wrote `savestate_32c160d3bbbe.md` and promoted its digest, then "memory bridge FAILED ... FileNotFoundError: [Errno 2] No such file or directory" with no path; a rerun of `rmx ingest-gmd --as-memory` on the same dir at 0.90.2 exited 0 (465 rows reachable)
- **Files:** `handoff.save_state`'s bridge call, `ingest_gmd` (unmeasured)
- **Root cause:** not reproduced: a file in the memory dir moved or vanished during the walk (this session wrote memories and the index around then), or a temp path; the error text drops the filename, so the failing path is unknowable after the fact
- **Fix:** open: the bridge's error names the path (`e.filename`) and the file it was walking; a vanished file is counted and skipped, not fatal
- **Status:** open
- **Tags:** memory, bridge, save-state, error-text
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-465 {#bug-465}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** Row 1m's AC-11 probe (green-1m, a real `claude -p` foreground agent): all 6 calls counted, never denied; its brief's `limits:` lines never apply while it runs, only the class defaults
- **Files:** `src/refmatrix/agent_limits.py`, the launch ledger (`agent_ledger`, written by PostToolUse(`Agent`))
- **Root cause:** a foreground agent's launch row is written when its `Agent` call returns, after the agent has finished, so the limits step finds no brief for it during the run
- **Fix:** open: a launch producer at PreToolUse(`Agent`) or SubagentStart that carries the prompt (envelopes unprobed)
- **Status:** open
- **Tags:** agents, limits, ledger, foreground
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_agent_limits.py` (background only)

### bug-468 {#bug-468}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** the process texts still say a bug fix's brief NAMES its tests and the agent writes them (the generated practice stance in CLAUDE.md: 'the brief names any test, the agent runs it once'; process-v2, dispatch-red-green, ch-builder), against L418 (the lead writes them)
- **Files:** `src/refmatrix/templates/practices/tdd/` (practice.md, skills/dispatch-red-green), `workflow/plans/process-v2.md`, the ch-builder definition
- **Root cause:** L418 (2026-12-01) amended L413/L414 after the texts were rendered
- **Fix:** reword to 'the lead writes and commits any test on the fixer's branch; the fixer never writes or changes a test'; re-render with install-hooks
- **Status:** withdrawn: L613 (the user, 2026-12-08) rules that the lead writes no tests, so the texts' 'the brief names any test, the agent writes it' is the rule and L418's wording this row asked for is superseded; reopen if a ruling gives the lead a bug fix's tests again
- **Tags:** process, tdd, separation-of-duties, l418
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-469 {#bug-469}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** merging master into a task clone trips `fixed-is-reachable` on bug-registry rows the merge brought in from master, not rows the branch wrote (red-240 at its L417 merge; green-241 named bug-062, 063, 067, 118, 183, 209, 330, 351), 2026-12-01
- **Files:** the `fixed-is-reachable` check (`src/refmatrix/checks.py`)
- **Root cause:** the check judges every registry row the merge commit's diff touches against its first parent, so rows that came from master look new to the branch
- **Fix:** green-g11a (G11a): `b8ed1112` judged the rows a branch-side parent carries; A2 `a3f9edca` (bsd-g11a B2): only a merge landing on the trunk has a branch side (its parents after the first); off the trunk none, so a RED/GREEN merge after one side merged a newer master, or a clone of a clone merging dev master, judges only what the merge itself writes (bug-630's rule). Cases `branch-into-master-sha-off-history`, octopus and RED-through-GREEN stop; RED's five off-trunk shapes and `master-into-branch-stale-local-master` pass; bsd-g11a's four real branch-internal merges replayed (stop at `92b08e4b`, pass at A2). red-g11a (2026-12-08): master already holds bug-630's fix `215cd81f` for the master-into-branch side; every 2026-12-08 sighting is deployed 0.93.2 (`c7977350`) without it
- **Status:** recurring (fix `b8ed1112`, A2 `a3f9edca` on green-g11a; `fixed` at the lead's merge)
- **Tags:** checks, merge, bug-registry
- **Prior:** `none` / n/a / novel
- **Seen:** 7 (green-353, 2026-12-08: its merge of master `66ca03b3`; green-354, 2026-12-08: its merge of master `f960b5d3`, the same bug-614 line; red-353, 2026-12-08: its merge of master `1b97c3f2` read bug-614 "newly read fixed in a commit that is not on master"; red-353 `b9f3130a` and green-353 `5be4fe80`, 2026-12-08: their merges of master `72ba2ec4` named bug-689; G11a dispatches after 35.3 merges, `checks.py` serialised) · family generated-config · guard `tests/test_instruction_checks.py::test_builtin[fixed-is-reachable/branch-into-master-sha-off-history]`

### bug-471 {#bug-471}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** 24.0's hook-cost harness (green-240's runs, 2026-12-01) wrote into the user's LIVE state: 450 fixture rows in `~/.refmatrix/recall-events.jsonl` (session `0f8e7d6c`); this Claude process's session pointer `~/.refmatrix/by-pid/4576.json` (so `rmx save-state` wrote a 0-event `savestate_0f8e7d6c1111` into the memory dir and the store); and five `~/.claude/projects/-private-*hc-*/memory/` dirs, still created after the RMX_HOME fix (last 03:31)
- **Files:** `eval/hook_cost/harness.py`
- **Root cause:** the harness isolated the project store (REFMATRIX_ROOT) and, after its first run, RMX_HOME, but never HOME: the generated hooks' save-state and memory paths resolve under the real `~/.claude/projects`; RED's guard checked only the project and dev-tree stores
- **Fix:** part fixed (RMX_HOME, `5ae44cea`); open: the harness runs with a throwaway HOME (models.sock and the rmx binary reached by absolute path), and a guard that a run leaves `~/.refmatrix` and `~/.claude/projects` unchanged. Cleaned by the lead (backups in `/Volumes/littlebig/refmatrix-backup-bug471-20261201-085514/`): the 450 rows removed, the pointer repaired, the bogus save-state deleted and forgotten, the five dirs moved
- **Status:** open
- **Tags:** eval, hooks, live-store, isolation
- **Prior:** `project-profile#corpus` / brief / check-gap
- **Seen:** 2 · family test-isolation · guard prose-only

### bug-483 {#bug-483}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** bug-476's fix (`03ad49cf`) writes `<store>/curator_said/<session>.sha` once per session that sees a curator line, and nothing removes them (found in the lead's review of fix-hooknoise, 2026-12-01)
- **Files:** `src/refmatrix/cli/hub_cmds.py` (`_curator_line_already_said`)
- **Root cause:** per-session state with no reap; a few hundred bytes per session, unbounded over months
- **Fix:** open: reap files older than the session retention when the line is written (as the STM rings are), counted on stderr
- **Status:** open
- **Tags:** curator, state, reap
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-484 {#bug-484}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** green-242a's summary (`#open`, 2026-12-01): `tools/split_maps/cli.json` still lists under `focus_cmds` the eight helpers 24.2a GREEN moved to `src/refmatrix/stm_capture.py` (they are imported back into `focus_cmds`)
- **Files:** `tools/split_maps/cli.json`
- **Root cause:** the map records task 29.5's split; a later move of a member's helpers out of the CLI package has no step that updates it
- **Fix:** open (a change, L425 (3), after 24.2a merges): the map names the helpers' new home, or records that the map is 29.5's history and is not kept current
- **Status:** open
- **Tags:** split-map, cli, 24.2a
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-485 {#bug-485}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** green-242's census (task 24.2 GREEN, 2026-12-01): `embed_start`, `ingest_path_start`, `subject_upsert`, the `rmx_memory` writes, `memory_compile`, `denotes_link` and the matrix writes are dialled through `verbs._call` without `write=True`; on the CLI and MCP a timeout on one of them is answered "busy" (`VerbBusyError`), never "not confirmed", though the write may have landed
- **Files:** `src/refmatrix/verbs.py` (the dial sites of those verbs)
- **Root cause:** `write=True` was set per call site as writes were added; 24.2's `VerbNotConfirmedError` (R6) reads it, and nothing checks that a `writes` verb's dial carries it (24.2's host maps it for HTTP callers only)
- **Fix:** open: every dial a `writes` verb makes passes `write=True`, with a structural check beside R12 (b) that a `writes` verb's `_call` sites do
- **Status:** open
- **Tags:** verbs, write, not-confirmed, 24.2
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-486 {#bug-486}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** merging green-242 (task 24.2, 2026-12-01): the commit hook's `seen-failing` named 5 unnamed tests, then 5 different ones after the lead added those, though RED's notes (`task-24.2-red-notes.md` `#tests`) carry an E line for all 48; three amends, and the full list had to be rebuilt by a script from the notes
- **Files:** `src/refmatrix/checks.py` (`builtin_seen_failing`, the hook's report), `.claude/agents` RED brief text
- **Root cause:** the report shows the first 5 problems only; a notes row naming a test as `..._suffix` (a short form RED uses for a long name after the first), or a row whose file is named only as "parity file", is not matched
- **Fix:** open: the report says how many problems there are and names all (or writes the list to a file); the RED notes rule says one full test name per row or cell entry; or the check reads `..._` as the cell's first name's prefix
- **Status:** withdrawn: seen once (2026-12-01) and 0.93.0, 0.93.1 and 0.93.2 passed without a second sighting (L599); reopen if a merge's report again names only some of its problems
- **Tags:** checks, seen-failing, notes, merge
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-488 {#bug-488}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** full-0904 (ch-runner, brief `limits: … lane_runs=1`) started the one full-suite run its brief allowed, in the background, and the next call was denied: `LIMIT lane_runs 1/1`; it could not poll the log and, told to stop the run (L431), could not kill it (`pkill -TERM -P 97441; kill -TERM 97441` denied). The lead killed it. Raised to `lane_runs=2`, the agent's next run (the change set) put it at 2/2 at once, the same lock
- **Files:** `src/refmatrix/agent_limits.py` (the stop at a limit), `.claude/skills/brief/SKILL.md` (item 8), `workflow/agents/full-0904.md`
- **Root cause:** the limit stops the agent when the count REACHES N (L403: at a limit every tool but SendMessage is denied), and a lane run is counted when it starts, so the Nth run can never be watched; a background run (the only way to wait past 10 min) is left unattended. The lead's brief gave a one-run runner `lane_runs=1`
- **Fix:** chg-lc `2eb6b3b2` (L590, POP row lc): at the `lane_runs` limit `agent_limits.Step.begin` denies only a call that starts a lane run (`_lane_reason`: the limit, `n/max`, the brief, the raise request); polls, reads, kills, edits and commits pass and are counted, so a brief's `lane_runs` is the runs the agent needs. The brief skill's item 8 says so (2.3.2) and the lead memory `feedback_runner_lane_limit_plus_one` (the runs + 1 rule) retires with it (the lead's: a memory write)
- **Status:** open
- **Tags:** agent-limits, lane, runner, brief
- **Prior:** `none` / n/a / novel
- **Seen:** 4 · family other · guard tests/test_agent_limits.py::test_at_the_lane_limit_only_a_further_lane_start_is_denied (was prose-only; seen again twice 2026-12-07 by wd-6b: at `lane_runs` 1/1 and 2/2 every tool but SendMessage was denied, Edit included, so the agent could neither fix its test nor commit its summary; and 2026-12-07 by fix-pins at 2/2, the lead having briefed the runs it needed, not plus one, after A1 added a run)

### bug-492 {#bug-492}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** the session start after a /clear (2026-12-01) said `rmx handoff: 70 compaction hook failures since 2026-11-30T17:28:42-08:00 (last: UserPromptSubmit: Error: No such command 'nudge'.)` and `rmx handoff agent: 42 agent-ledger failures since 2026-11-30T11:06:28-08:00 (last: stop: Error: No such command 'agent'.)`
- **Files:** `.claude/settings.json` (generated, committed), `src/refmatrix/cli/state_cmds.py` (`handoff nudge`, `handoff agent`: master since 1k, `402f67bc`), `src/refmatrix/hooks.py`
- **Root cause:** the dev tree's hook config is generated from master's code, but every hook runs `~/bin/rmx` (the deploy). When master adds a hook that calls a new command, the dev tree's hooks call a command the deploy lacks until the next release from master. Q165 saw the same class at 0.90.1 (105 `No such command 'agent'`), cleared by that deploy; 0.90.4 is cut from 0.90.3 (L423), so this time the deploy does not clear it
- **Fix:** open: the installed config names only commands the binary it runs has (generate the dev tree's hooks with the deploy build, or have `install-hooks --check` compare each hook's command against `~/bin/rmx`'s command tree); until then, the failures stop at the next release from master. **Third sighting (0930-B1, [[bsd-0930-c4e2b034#b1]], L525), one level up:** 24.8's rendered agent definitions list only `mcp__rmx__*` in `tools:`, which only a session that loaded the mod serves, so every agent dispatched from a session without it (red-586, green-586, curate-351, bsd-0930) ran with no rmx tool, silently. Fixed at its site by green-0930w: `rmx handoff agent --event check` (`agent_ledger.check`), a PreToolUse `Agent` entry always rendered beside the ledger's, behind `hooks.AGENT_CHECK_STANDDOWN` (exit 0 with no `rmx` start while `RMX_MOD_LIVE` is under `MOD_GUARD_WINDOW_S` old), counted (kind `agents`, event `check`), warns (`additionalContext` + `systemMessage`) when the type's definition lists an `mcp__rmx__` tool and no mod is live, never denies; the caveat in `CLAUDE.md` `#mcp-servers-no-mod`, `docs/INTEGRATION.md` `#claude-code-mod`, `PROJECT_PROFILE.md` `#corpus`, and the deploy step in `release-deploy` `#mod-sessions`. The class fix (`install-hooks --check` fails when an installed config names a command or tool its runtime does not serve, agents' `tools:` included) is 0.94.0's (L525 Q248), not built here
- **Status:** recurring
- **Tags:** hooks, deploy, generated-config, mod, agents
- **Prior:** `ledger-questions` (Q165: "Deploying clears 105 `No such command 'agent'` hook failures") / read / salience-miss
- **Seen:** 3 · family generated-config · guard tests/test_hook_wiring.py::test_agent_check_entry_is_always_rendered, ::test_agent_check_warns_when_no_mod_serves_the_agents_rmx_tools, ::test_agent_check_unreadable_definition_is_counted, ::test_agent_check_prefix_stands_down_before_rmx_starts (the site; the class guard is 0.94.0's)

### bug-493 {#bug-493}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** red-2610's lane run `red-2610-base-supersedes` at `2afb9323` (master `ac5c4b26` under it): `{'practices.py': 3}`, the same E line as on its branch.
- **Files:** `tests/test_memory_index.py` (`test_no_second_supersedes_mapper_in_src`), `src/refmatrix/practices.py` (lines 127, 395: `rel: supersedes` / `amends` of practice units, task-H1.c D12)
- **Root cause:** the guard's allow-list predates practices.py's D12 code, which names `supersedes` for a project INSTRUCTION UNIT's edge to a practice pack unit (the compiled table and `install-hooks --check`'s `superseded` line), not a memory; the guard covers memory mappers (bug-325's one mapping in supersede.py), so the hits were out of its scope. introduced by the H1.c D12 code (task-H1.c)
- **Fix:** fixed `25905d66` (fix-g8, A6): allow-listed, not folded: `practices.py` joins `SUPERSEDES_ALLOWED` with the reason written beside it (a fold into supersede.py would mix the instruction-unit graph with the memory graph)
- **Status:** fixed `25905d66`
- **Tags:** guard, supersede, memory-index
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard tests/test_memory_index.py::test_no_second_supersedes_mapper_in_src

### bug-495 {#bug-495}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** `rmx rules check: gmd-lint fail (commit check, commit 6f9e79f)`: `[dangling-doc] [[task-26.10-feedback-class-map#questions]]`.
- **Files:** `workflow/ledgers/questions.md`
- **Root cause:** the commit command piped the lint into `grep` for its phase-2 line, so the pipeline's status was grep's; the commit ran with lint failing. The post-commit check caught it.
- **Fix:** the links became plain paths and the commit was amended (`db820132`). The lead gates a commit on the lint's own exit (`lint > log; [ $? = 0 ] && git commit`).
- **Status:** open
- **Tags:** lint, lead, commit
- **Prior:** `feedback_read_the_gate_verdict_line` / injected / salience-miss
- **Seen:** 1 · family docs-process · guard prose-only

### bug-501 {#bug-501}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** measured by perf-slowverbs, `workflow/measurements/slow-verbs-2026-12-02.md` (branch `perf-slowverbs` `650a1a45`): `#unmeasured`: "The MCP routes of rmx_query and rmx_ingest have no log".
- **Files:** `src/refmatrix/mcp.py`, `src/refmatrix/verbs.py` (the query and ingest paths' telemetry)
- **Root cause:** the telemetry row is written on the CLI path and the context and recall MCP paths, not on these two.
- **Fix:** open: one telemetry row per call on every route (a change); feeds the consolidation plan (L444).
- **Status:** open
- **Tags:** telemetry, mcp, query.log
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-502 {#bug-502}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix499 (`workflow/bullshit/2026-12-02-bsd-fix499-e929ccac.md` `#fix-list`), fix list item 7 (M1).
- **Files:** `src/refmatrix/pagerank.py` (`_ADJ_BUILD_LOCK`, `cached_adjacency`)
- **Root cause:** fix-499's single `_ADJ_BUILD_LOCK` serialises builds of different keys.
- **Fix:** open: a per-key event.
- **Status:** open
- **Tags:** adjacency, cache, fix-499
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-503 {#bug-503}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix499 (`workflow/bullshit/2026-12-02-bsd-fix499-e929ccac.md` `#fix-list`), fix list item 8 (M2).
- **Files:** `src/refmatrix/daemon.py` (`_warm_adjacency`)
- **Root cause:** fix-499 measured on a test store only.
- **Fix:** open: measure on a copy of the live catalog (M lane).
- **Status:** open
- **Tags:** adjacency, cache, fix-499
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-504 {#bug-504}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix499 (`workflow/bullshit/2026-12-02-bsd-fix499-e929ccac.md` `#fix-list`), fix list item 9 (M3).
- **Files:** `src/refmatrix/pagerank.py` (the disk cache write)
- **Root cause:** temp names carry no writer identity; the key is a sidecar file.
- **Fix:** open: per-writer temp names (pid, thread id) and the key stored inside the npz.
- **Status:** open
- **Tags:** adjacency, cache, fix-499
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-505 {#bug-505}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix498 (`workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md`) or fix-498's summary (`#open`), M1: fix-498's per-chunk watch flush: a failing chunk raises with earlier chunks committed and their reports lost; it should catch per chunk, say "N of M committed" and spool the committed paths to the curator.
- **Files:** `src/refmatrix/daemon.py`
- **Root cause:** see the symptom; found reviewing fix-498 (bug-498, bug-500).
- **Fix:** open.
- **Status:** open
- **Tags:** fix-498, lock, flush
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-506 {#bug-506}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix498 (`workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md`) or fix-498's summary (`#open`), M2: fix-498's `.py` chunks of 8 re-walk the tldr call graph once per chunk; one `_ingest_tldr` walk per flush, or a chunk size from a measured walk.
- **Files:** `src/refmatrix/daemon.py`
- **Root cause:** see the symptom; found reviewing fix-498 (bug-498, bug-500).
- **Fix:** open.
- **Status:** open
- **Tags:** fix-498, lock, flush
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-508 {#bug-508}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix498 (`workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md`) or fix-498's summary (`#open`), S2: a per-chunk watch flush loses bold-label and ADR refs that cross a chunk boundary (no pending rows for them); the same loss exists at base on target-only edits.
- **Files:** `src/refmatrix/daemon.py`
- **Root cause:** see the symptom; found reviewing fix-498 (bug-498, bug-500).
- **Fix:** open.
- **Status:** open
- **Tags:** fix-498, lock, flush
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-509 {#bug-509}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix498 (`workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md`) or fix-498's summary (`#open`), fix-498 open item 1: `top_concepts` without `partition` reads the writer's ambient partition under `_store_lock`; movable off the lock, but its test builds a fake daemon.
- **Files:** `src/refmatrix/daemon.py`
- **Root cause:** see the symptom; found reviewing fix-498 (bug-498, bug-500).
- **Fix:** open.
- **Status:** open
- **Tags:** fix-498, lock, flush
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-510 {#bug-510}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix498 (`workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md`) or fix-498's summary (`#open`), fix-498 open item 2: `memory_recall`'s daemon leg still runs its dense search under `_store_lock`, exposed to a flush hold; moving it needs its own measurement.
- **Files:** `src/refmatrix/daemon.py`
- **Root cause:** see the symptom; found reviewing fix-498 (bug-498, bug-500).
- **Fix:** open.
- **Status:** open
- **Tags:** fix-498, lock, flush
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-511 {#bug-511}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix498 (`workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md`) or fix-498's summary (`#open`), fix-498 open item 3: `_op_flush_queue`, `_op_flush_queue_async`, `_op_sync_files`, `_op_sync_since` hold `_store_lock` across a whole batch; they could reuse `_sync_watch_batch` once a per-chunk report merge is ruled.
- **Files:** `src/refmatrix/daemon.py`
- **Root cause:** see the symptom; found reviewing fix-498 (bug-498, bug-500).
- **Fix:** open.
- **Status:** open
- **Tags:** fix-498, lock, flush
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-514 {#bug-514}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** green-244's summary `#open` item 4: the mod's `callVerb` picks a route mode from `args.action`; a call that omits `action` gets the `"*"` entry while the host runs the verb's default action (`_action_of`); a generated `defaultAction` per route closes it (no verb affected today).
- **Files:** `src/refmatrix/modgen.py`, `mod/src/generated/client.ts`
- **Root cause:** `ROUTES` carries no default action, so the client cannot resolve an omitted one the way the host does.
- **Fix:** open.
- **Status:** open
- **Tags:** mod, verbs, task-24.4
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-515 {#bug-515}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c1` (C1): an unchanged entity upsert leaves a dead DuckDB row slot and burns an id: 17.0 M slots for 211,244 live rows, catalog 1,951 MiB against a 270 MiB rebuild.
- **Files:** `src/refmatrix/store.py` (`_ENTITY_UPSERT_CONFLICT`)
- **Root cause:** the upsert's conflict clause rewrites a row whose path, tldr and meta are unchanged; DuckDB keeps a dead slot per rewrite.
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** catalog, upsert, gc, plan-18, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-516 {#bug-516}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c3` (C3): the `facts.log` compaction gate (256 MiB) is below the smallest log the catalog can produce (the 600 MiB snapshot), so compaction runs on the bug-115 floor twice a day, a 17 s `_store_lock` hold at 2.4 GiB RSS.
- **Files:** `src/refmatrix/daemon.py` (the facts.log tick)
- **Root cause:** the gate is a constant; the snapshot it is compared with grew past it on 2026-10-15.
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** facts-log, compaction, lock, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-517 {#bug-517}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c4` (C4): re-ingest writes net-zero events: 99% of re-links carry the same weight, 71.5% of entity events repeat the previous one; about 85% of the `facts.log` tail is rewrites.
- **Files:** `src/refmatrix/ingest.py`, `src/refmatrix/store.py`
- **Root cause:** an ingest unlinks and relinks a doc's whole edge set instead of writing its difference.
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** ingest, facts-log, churn, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-518 {#bug-518}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c5` (C5): `rmxd.log` is 93% two repeated line classes (ingest pass skips, the learn-disabled drain skip every tick) and is never rotated: 28.6 MiB.
- **Files:** `src/refmatrix/daemon.py` (`Daemon._log`)
- **Root cause:** a skip is logged per file and per tick, not per change of state; the file opens `a` with no cap.
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** logs, retention, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-519 {#bug-519}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c6` (C6): `cli.log` (66 MiB), `query.log` (5.8 MiB, prompt text kept) and `recall-events.jsonl` (156 MiB, +12.7 MiB a day) have no retention.
- **Files:** `src/refmatrix/` telemetry writers
- **Root cause:** they are plain appends outside `jsonl_ledger`.
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** logs, retention, telemetry, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-520 {#bug-520}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c7` (C7): Lance version history is never cleaned (11,309 manifests in dev) and 14.5% of `code.lance` vectors have no entity.
- **Files:** `src/refmatrix/` (no `cleanup_old_versions` / `compact_files` call)
- **Root cause:** no code path compacts or cleans a Lance dataset (plan-17 17.1 is post-mod).
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** lance, gc, plan-17, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-521 {#bug-521}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c8` (C8): STM rings and `curator.spool` have no age bound: 156 of 234 STM files older than 30 days; 92 of 183 spool files older than 7 days (bug-333 covers `hook_failures.jsonl`).
- **Files:** `src/refmatrix/stm.py`, the curator spool
- **Root cause:** no reaper for either.
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** stm, curator, retention, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-522 {#bug-522}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c9` (C9): backups and scratch have no retention: 12.3 GiB of store backups, 15.3 GiB of `refmatrix-backup-*` on littlebig, 24.4 GiB under the claude temp root; nothing records which backup guards which release.
- **Files:** release-deploy procedure, backups
- **Root cause:** backups are taken by procedure and never listed or reaped.
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** backups, retention, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-523 {#bug-523}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c10` (C10): stale slots and legacy catalogs: viascope `catalog.B.duckdb` 368.5 MiB untouched since June with a `.wal`; cliquedb `.prefix-bak` 175.3 MiB; a legacy `catalog.duckdb` in every store.
- **Files:** store slot handling
- **Root cause:** the inactive slot is not kept in step or removed; legacy files are never cleaned.
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** catalog, slots, gc, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-524 {#bug-524}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c11` (C11): a launchd relaunch loop wrote 20,293 identical 'daemon already running' lines to the hub home's `daemon.stderr.log` (orderly 12,295), untimestamped and uncapped; the loops' causes were not investigated.
- **Files:** launchd stderr logs, `src/refmatrix/launchctl.py`
- **Root cause:** a supervised start meets a running daemon and exits; launchd relaunches it.
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** launchd, logs, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-525 {#bug-525}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** perf-consolidate `workflow/measurements/consolidation-inventory-2026-12-02.md` `#c12` (C12): the snapshot tick copies the whole 2 GB catalog after each write burst; both it and the adjacency build scale with the bloat of bug-515 and bug-517 (the adjacency key was moved off the `facts.log` size by bug-499).
- **Files:** `src/refmatrix/daemon.py` (`_snapshot_catalog`)
- **Root cause:** a full-file copy per burst; cost follows the catalog's dead-slot size.
- **Fix:** open; POP row 1o's plan (L444).
- **Status:** open
- **Tags:** snapshot, catalog, row-1o
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-526 {#bug-526}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** the lead, asked "do you use rmx to find the callers of functions?": `rmx query "calls:say_hook_report"` → `cardinality=0` and `rmx neighbors say_hook_report` lists only docs, while `rg` finds the one caller, `src/refmatrix/verbs.py:3228` (`_sw.say_hook_report("scan-prompt", text)`); `rmx query "calls:parse_gmd"` → 3 rows, `rg` → 4 call sites (`sync.py:75`, `ingest_gmd.py:123`, `:1526`, `:1683`).
- **Files:** `src/refmatrix/sync.py` (`_ingest_tldr` re-reads the cache on a `.py` touch), `src/refmatrix/cli/ingest_cmds.py` (`tldr-warm`, the only writer), `.tldr/cache/call_graph.json`, `.tldr/cache/semantic/metadata.json`
- **Root cause:** nothing rebuilds the tldr cache. `call_graph.json` and `semantic/metadata.json` are dated 2026-08-28 and `.tldr/status` reads `stopped`; sync re-ingests the stale file on every `.py` touch, so every function, caller and module path since then (29.5's `cli/` split included) is missing or wrong in the code graph. `say_hook_report` (added `70018e09`, 2026-12-01) is not in the file at all. The `tldr` CLI (1.5.2, `~/claude_tools/tldr-venv`, `~/bin/tldr`) is installed.
- **Fix:** open. Two parts: (1) keep the cache fresh (POP row 1q, L457); (2) resolve `module.func()` calls, e.g. rmx's own AST pass binding module aliases to their functions. Candidates for (1): rebuild the cache on a schedule or when `.py` files are newer than it (`rmx tldr-warm`), and report a cache older than its newest `.py` file on `rmx stats --stale` / the SessionStart lines; then measure caller recall against `rg` on a sample.
- **Status:** open
- **Tags:** tldr, call-graph, code-graph, retrieval
- **Prior:** `todo#g12` / not-reached / retrieval-miss (G12, 2026-09-15: a code entity missing from the index that `tldr context` found)
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-527 {#bug-527}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** read while answering Q204 (a nightly tldr refresh from the hub): `Scheduler._run` starts `python -m refmatrix.cli <op>` with `subprocess.Popen(..., stdout=DEVNULL, stderr=DEVNULL)` and does not wait, and `Scheduler._loop` wraps `tick_once` in `except Exception: pass`. Today `~/.refmatrix/schedule.json` does not exist, so nothing is scheduled and nothing has failed unseen yet.
- **Files:** `src/refmatrix/scheduler.py` (`Scheduler._loop`, `Scheduler._run`)
- **Root cause:** fire-and-forget: every due op of every store starts at once on one tick, a failed op leaves no trace, and a tick that raises is dropped silently.
- **Fix:** open; with Q204's answer (plan-17 17.2's serial, single-flight tick replaces or wraps it).
- **Status:** open
- **Tags:** hub, scheduler, silent-failure, row-1q
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-529 {#bug-529}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** arch-1q (17.2a spec, Q-c), confirmed by the lead in `ingest._ingest_path_inner`: `metadata.json` is read only for `source in ("auto", "metadata")`; `rmx tldr-warm --semantic` runs `tldr semantic index` (minutes of bge-large embedding) and then calls `_ingest(..., source="tldr")`, so the file it produced is never ingested. `docs/SYSTEM.md` reads as if it were.
- **Files:** `src/refmatrix/cli/ingest_cmds.py` (`tldr_warm`), `src/refmatrix/ingest.py` (`_ingest_path_inner`), `docs/SYSTEM.md`
- **Root cause:** the `--semantic` flag was widened to run `tldr semantic index` (its docstring) without changing the ingest's source.
- **Fix:** open; Q210 decides what the nightly step does about it.
- **Status:** open
- **Tags:** tldr, ingest, row-1q
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-530 {#bug-530}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** arch-1q (17.2a spec, finding 2): `scheduler.load_schedule` returns `{}` for an unreadable `schedule.json`, and `add_job` / `remove_job` then write the file with only their one change, losing every other job silently.
- **Files:** `src/refmatrix/scheduler.py` (`load_schedule`, `add_job`, `remove_job`)
- **Root cause:** an unreadable file is read as empty.
- **Fix:** open; in 17.2a (its R9).
- **Status:** open
- **Tags:** hub, scheduler, row-1q
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-531 {#bug-531}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** the user's `rmx tldr-warm . --semantic` (2026-12-02 17:44): during `tldr semantic index` the process held `TCP 192.168.16.129:52855->108.138.246.79:443` (a CloudFront address; the model was cached since 2026-03-01, so a hub check, not a download). arch-1q: with stdin not a TTY and the model uncached, `tldr/semantic.py` `_confirm_download` downloads `BAAI/bge-large-en-v1.5` (1.3 GB).
- **Files:** `src/refmatrix/cli/ingest_cmds.py` (`tldr_warm`: the child env)
- **Root cause:** the tldr children inherit the caller's env; nothing sets `HF_HUB_OFFLINE` / `TRANSFORMERS_OFFLINE` (the external-calls policy: models load from the local cache only).
- **Fix:** open; in 17.2a (D5, R11).
- **Status:** open
- **Tags:** tldr, external-calls, row-1q
- **Prior:** `feedback_external_calls_policy` / not-reached / retrieval-miss
- **Seen:** 1 · family other · guard prose-only

### bug-536 {#bug-536}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** bsd-0910's release pass ([[bsd-0910-fb4ae5f9]]): `verbs_host.py` marks a class-None write `released` on an in-process dispatch timeout while the op runs on; a same-key retry runs again (0910-M1).
- **Files:** `src/refmatrix/verbs_host.py`
- **Root cause:** in the report.
- **Fix:** open; triaged after the release's go / no-go.
- **Status:** open
- **Tags:** bsd-0910
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-537 {#bug-537}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** bsd-0910's release pass ([[bsd-0910-fb4ae5f9]]): fix-487's `open_agents` takes 0.47-0.59 s on a copy of the live ledger (0.002 s at v0.90.4), at every SessionStart recall-state and watch tick (0910-M2).
- **Files:** `src/refmatrix/agent_ledger.py`
- **Root cause:** in the report.
- **Fix:** open; triaged after the release's go / no-go.
- **Status:** open
- **Tags:** bsd-0910
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-538 {#bug-538}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** green-0910b1 (0910-B1's GREEN) read it: `daemon._read_with_fallback` closes the snapshot read Store it opened with `try: rs.close() except Exception: pass`. Since 0910-B1 every in-host verb read takes this path (`private=True`), memory reads among them; a failed close is said nowhere.
- **Files:** `src/refmatrix/daemon.py` (`_read_with_fallback`)
- **Root cause:** written at 0.3.26 (`ddb63b82`, 2026-05-29), before the no-silent-failures rule (2026-09-14); no sweep reached it.
- **Fix:** fix-g5 (`a4ace0b0`): `Store.close` records each failed step in `close_errors` (still never raises); `daemon._close_read_store` is the one close of a read Store, and says a failure as one rmxd.log line and a count in `d._read_close_failures`, reported by the `stats` op as `read_close_failures`; `_read_with_fallback` and `_warm_adjacency` close through it
- **Status:** fixed `a4ace0b0`
- **Tags:** daemon, read-path, silent-failure, 0910-B1
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard `tests/test_read_path_partition_and_budget.py::test_a_failed_read_store_close_is_logged_and_counted_in_stats`, `::test_every_read_store_opener_closes_through_the_helper_that_says_a_failure` (the class)

### bug-541 {#bug-541}

- **Opened:** 2026-12-04
- **Release:** 0.91.0
- **Symptom:** after `fseventsd` was restarted (L473, Q219), `rmx stats --stale` listed `docs/adr/0007-instruction-architecture.md` and `docs/adr/0008-two-tier-verb-host.md` (on-disk mtime 2026-12-03 22:37 and 23:11, `last_synced` 2026-12-03 01:58: edits the starved watcher never saw). `rmx sync -f <path>` (relative or absolute) printed `synced +1 ~0 -0 (touched=1)` on each of three runs (`sync.log`: `paths=1 +1 ~0 -0 touched=1`), and `rmx stats --stale` still listed both files 5 s later.
- **Files:** `c7977350:src/refmatrix/sync.py:487` (`_sync_paths`) "e = s.get_entity("doc", _relpath(ap, project_root))" (deployed 0.93.2's ADR lookup); `d7433eb7:src/refmatrix/sync.py:510` (`_sync_paths`) "md_touched = [ap for ap in touched_existing if ap.suffix.lower() == ".md"]" (a GMD path's only stamp is a later pass's); `d7433eb7:src/refmatrix/ingest.py:2592` (`_build_adr_record`) "if weight == 0.0:"; `d7433eb7:src/refmatrix/ingest_records.py:327` (`apply_record`) "s.mark_tracked(record.file_path, record.mtime)"
- **Root cause:** measured (fix-541, 2026-12-08, a copy of the live read snapshot and throwaway stores): only the stamp lags; `stats --stale` does not read an older snapshot (the copy holds ADR 0007's re-indexed doc row, `updated_at` 23:06, beside its `tracked_files` row at `mtime` 2026-12-02 09:57, `last_synced` 2026-12-02 18:38). `_sync_paths` stamped a GMD `.md` only through its semantic pass's record (`apply_record` → `mark_tracked`); a pass that builds no record stamps nothing. In 0.93.2 the ADR pass looked an ADR up by its relpath-named row, which a GMD ADR has not had since bug-334 named it by its id, so `_build_adr_record` returned None for every GMD ADR: deployed code run on a throwaway store never tracks `docs/adr/0000`, `0007` or `0008`, while the live rows (made by an earlier ingest) stay at their old stamp. Introduced by a4419f5d (bug-334's doc naming; the relpath lookup itself is cde8a33e). master's `adr_doc_ids` (d69e0976, 331b) finds the row, but the class remains there: an ADR whose status weighs 0 (Superseded, Deprecated, Rejected) builds no record and a `.gmd` file has no semantic pass, so neither is ever stamped (never tracked from a first sync, and a row an earlier version made stays stale). `+1` and never `~1` is not a re-add: `_sync_paths` counts every GMD doc in `added` (`gmd_stats.docs`). The other dev-tree rows the lead saw (the `workflow/plans/` files at 2026-12-08 07:09) are really behind: their entities were last written before that mtime.
- **Fix:** fix-541 (branch `fix-541`): `_sync_paths` reads each walked path's mtime before any pass reads it and stamps every touched path once at the end of the batch (`sync._stamp_touched`, in the batch's transaction; a cancelled batch stamps nothing, so `unfinished` still re-queues it). It covers `sync -f`, `sync --since`, the queue flush and both watch flushes (all reach `_sync_paths`). A refused path is not touched, so it stays listed. Earlier text: measure which first (read the `tracked` row before and after one `sync -f` on a store copy). Second sighting (the lead, 2026-12-08 23:25, deployed 0.93.2, watcher live): `rmx stats --stale` lists 16 dev-tree files, `docs/adr/0007-instruction-architecture.md` at `last_synced` 2026-12-02 18:38, yet its `#amend-16` (added `42a5e3aa`, 2026-12-07) resolves in `rmx context`: the content is indexed and only the stamp lags, so the staleness report misleads, not recall
- **Status:** fixed `1cec3eeb` (fix-541, merged with 0.94.0; run of record fix-541-final3 at `dffbc05b`, 1002 passed)
- **Tags:** sync, stats, stale, watcher, fsevents
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family graph-consistency · guard `tests/test_sync_and_extras.py::test_stats_stale_lists_an_edited_doc_until_its_sync` (2 routes × 4 docs)

### bug-543 {#bug-543}

- **Opened:** 2026-12-04
- **Release:** 0.91.0
- **Symptom:** draft-2610: the store holds four legacy feedback rows beside the proper ids (`feedback-no-silent-failures`, `recall-state-means-resume`, `refmatrix-dev-deploy-split`, `save-state-means-handoff`); the type fold's `--limit` reads 132, not 129.
- **Files:** the live store's memory partition; `src/refmatrix/ingest_gmd.py` (the bridge)
- **Root cause:** rows from an older id scheme the bridge never purged.
- **Fix:** open: find their source files (or none) and forget the orphans through the audited path, backed up.
- **Status:** open
- **Tags:** memory, bridge, duplicates
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-548 {#bug-548}

- **Opened:** 2026-12-04
- **Release:** -
- **Symptom:** SessionStart: "rmx rules: dispatcher failed 11 times ... rules fire PreToolUse: .../perf-relform.md: line 57: `lane_runs=0` is not a positive integer". The lead's amendment (`94deb3e0`) set `lane_runs=0`; perf-relform ran with no limit enforced from 09:41 to the fix.
- **Files:** `src/refmatrix/agent_limits.py:135`; the rules dispatcher's PreToolUse path.
- **Root cause:** the parser accepts only positive integers, and one bad `limits:` line fails the whole dispatch for that agent instead of refusing the line or failing closed.
- **Fix:** fixed `25905d66` (fix-g8, A6): `parse_brief_limits` takes 0 (none allowed: `lane_runs=0` denies every lane start, as at the limit; `tool_calls`, `commits` or `active_min` at 0 stop the agent at once, as any limit does); a later valid line for a key drops that key's earlier problems (the amendment decides, so the dispatch line's bad value is no longer said: it no longer decides anything); `Step.begin` says each brief problem once per agent (a `{t, problem}` row), so one bad line is one counted failure, not one per call. The dispatcher never stopped the units (it prints its decision, then exits 1, which the wrapper counts and exits 0); what a bad line cost was its key falling to the class default and a failure on every call (worked around first by `99fd314d`)
- **Status:** fixed `25905d66`
- **Tags:** agent-limits, rules, brief, fail-open
- **Prior:** `none` / n/a / novel
- **Seen:** 3 (the lead, 2026-12-08: arch-cf2a's dispatch line `lane_runs=0`; an amendment's `lane_runs=1` below `## Amendments` did not clear it, since the dispatch line's 0 stays a problem: the dispatch line had to change) · family other · guard tests/test_agent_limits.py::test_a_limits_line_of_zero_or_a_bad_value_keeps_the_rules_running; ::test_a_limits_failure_allows_the_call_and_is_counted[malformed-value]

### bug-552 {#bug-552}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** `estimate_tokens` (chars / 4) estimates 11,111 tokens for the five prose renderings that measured 17,000 to 19,000 (1.7x to 2x under); a `max_tokens` budget admits about twice the tokens it names (the 9,500-byte hook clamp counts bytes and is unaffected)
- **Files:** `src/refmatrix/context.py:55` (`estimate_tokens`)
- **Root cause:** a fixed 0.25 tokens per byte; this text measures 0.38 to 0.50 tokens per byte (perf-relform's reader-run fits)
- **Fix:** - (open: calibrate on measured text, or budget in bytes as the hook clamp does)
- **Status:** open
- **Tags:** context, budget, tokens
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-553 {#bug-553}

- **Opened:** 2026-12-04
- **Release:** -
- **Symptom:** `rmx verb run rmx_context --session s --json` with the daemon absent exits 4 `VerbAbsentError` ("daemon not running"), recorded by red-245 (`mod/tests/fixtures/store_bodies.ts`): 24.5 d5's spawn fallback serves only verbs that run without a daemon, so the mod's `rmx_context`, the main read verb, answers an error whenever the daemon is down
- **Files:** `src/refmatrix/verbs_host.py` (in-process verb run); plan-24 24.5 d5
- **Root cause:** `rmx_context` is a daemon-only verb; nothing gives it a daemonless read path on the verb surface
- **Fix:** - (open: decide whether the verb gets a daemonless path, as `rmx context`'s grep floor intends, or the error stays; L480 (9) accepts the error for 24.5)
- **Status:** open
- **Tags:** mod, verbs, daemon-absent, rmx-context
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-554 {#bug-554}

- **Opened:** 2026-12-05
- **Release:** -
- **Symptom:** `rmx graphify-warm <path>` runs `graphify <path>`; graphify 0.7.16's `main()` answers `error: unknown command '<path>'` and exits 1 (`graphify/__main__.py:2729`), so the command ends `` `graphify` failed (rc=1) `` on every run (read from both codes, not run, to avoid a paid LLM pass). Its help also says graphify edges "layer additively on top of any existing tldr-derived index", which L481 rules out
- **Files:** `src/refmatrix/cli/ingest_cmds.py:470-478` (`graphify_warm`, added `0930b928`, 2026-05-17)
- **Root cause:** the command builds an argv graphify's CLI has no form for: a bare path, plus `--mode` and `--update`, which are not top-level flags (`graphify update <path>` is the code-only rebuild); no test runs it, `tests/test_verb_parity.py:794` only lists its name
- **Fix:** - (open, with the 17.2a revision under L481/L482: run `graphify update <path>` and ingest with `--source graphify` as the store's only code source, or retire the command once the nightly owns the refresh; a CLI test with a fake `graphify` binary asserting the argv)
- **Status:** open
- **Tags:** graphify, cli, code-graph, ingest
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-555 {#bug-555}

- **Opened:** 2026-12-05
- **Release:** -
- **Symptom:** `rmx memory forget <id>` on a file-backed memory is undone by the next bridge run: in a scratch store, `forget_memory` returned True and the row was gone, then `ingest_gmd_paths(..., as_memory=True)` over the unchanged file brought it back (2026-12-05). The bridge runs at every session start and save-state, so a forget lasts until the next session; the command's help says only "Drop a memory"
- **Files:** `src/refmatrix/store.py:2893` (`forget_memory`), `src/refmatrix/cli/memory_cmds.py:1879`, the bridge (`cli._sync_memory_dir`, `ingest_gmd_paths`)
- **Root cause:** the forget purges the store rows only; the file stays in the memory dir and nothing records that it was forgotten, so the bridge sees a new file and re-ingests it
- **Fix:** - (open: plan-34 slice 1, L483, L491: a tombstone the bridge, sync, reingest and log replay honour, and the file moved to history)
- **Status:** open
- **Tags:** memory, forget, bridge, persistence
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-556 {#bug-556}

- **Opened:** 2026-12-05
- **Release:** -
- **Symptom:** The guardrail compiler (`.claude/p20-0/compile_guardrails.py`, every SessionStart) turns every `guardrail`-type memory in the store into auto-mode `allow` / `soft_deny` / `hard_deny` / `environment` rules with no notion of supersede, retract, tombstone or expiry, and with no check of where the memory came from: of the 5 compiled today, 3 are this repo's (`.claude/p20-0/guardrails/`), and `guardrail-two-writers-one-logical-db` was ingested from cliquedb's memory dir (`source: memory_sync_disk`) and governs this repo's permissions. With bug-555 a forgotten guardrail comes back at the next session start and recompiles, so a revoked permission cannot stick (found 2026-12-05 reading arXiv 2609.01836, "endogenous authorization laundering") (leak-audit L2, 2026-12-06: live in this repo: cliquedb's `guardrail-two-writers-one-logical-db` (hard_deny) and `guardrail-coordinator-lane-dispatch` (environment) are compiled into `.claude/settings.local.json` `autoMode.hard_deny[3]` and `autoMode.environment[1]`; ingested 2026-07-24 by a hook's `memory sync-disk` on cliquedb's guardrails dir, a route now closed)
- **Files:** `.claude/p20-0/compile_guardrails.py` (`rmx memory list --type guardrail`, then `memory get`)
- **Root cause:** the compiler trusts the store's guardrail rows as current and local: memory carries authorization, but no supersede, retract, expiry or provenance check stands between a row and a permission
- **Fix:** - (open, plan-34 G10, L493: compile only live, unexpired guardrails whose source is this project's committed dir; honour tombstones and supersedes; report every rule it drops or refuses)
- **Status:** open
- **Tags:** guardrail, auto-mode, authorization, memory, provenance
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-558 {#bug-558}

- **Opened:** 2026-12-05
- **Release:** -
- **Symptom:** Two headless probe sessions with the 24.5 mod (`lead-245` `7231e746`) stalled mid-turn for 11 and 15.5 min (2026-12-05 02:46:55-02:58:04 and 02:58:55-03:14:21 UTC): the tool's server had the call at once, but the session recorded neither its answer nor any health tick until it resumed; then the tick ran and the turn finished (`eval/mod_probe/batch4/batch4-results.md` `#ac8-stall`)
- **Files:** `mod/src/health.ts` (the tick), the marker timer, or the engine
- **Root cause:** unknown: not reproduced in three runs under the same conditions; two runs without the mod did not stall; the mod hooks no event on the stalled calls' path, so only its timers ran
- **Fix:** none yet: the live check after 24.5's deploy watches for a turn that stalls with the mod loaded; a reproduction gets `--debug` and a process sample
- **Status:** open (unreproduced)
- **Tags:** mod, timer, stall, headless, 24.5
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-559 {#bug-559}

- **Opened:** 2026-12-05
- **Release:** -
- **Symptom:** 24.5 GREEN: the lane's `test_mod_gates.py` failure message held only the last 2,500 characters of `claude plugin test`, so the 5 failing TS tests' names and E lines were cut off; GREEN re-ran `claude plugin test` outside the lane on a `git archive` to read them (green-245 summary `#open` 1)
- **Files:** `tests/test_mod_gates.py:49` (`(r.stdout + r.stderr)[-2500:]`)
- **Root cause:** the gate quotes the run's tail, and the TS runner prints its failures above the tally
- **Fix:** open: quote every `(fail)` line and its next line, then the tail (a small change)
- **Status:** open
- **Tags:** tests, gate, mod, output
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-560 {#bug-560}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** arch-248's census (24.8 `#rev-2026-12-06` rows 8, 9): `.mcp.json` is committed with an absolute `/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/rmx` command, and `install.sh`'s scaffold (the rsync branch and the `items` fallback at `install.sh:89`) copies it into every new project, so a new project's Claude Code runs this machine's dev venv (or nothing, on another machine)
- **Files:** `.mcp.json`, `install.sh:80-95`
- **Root cause:** a save-state's `git add -A` (`21b4adeb`, 2026-07-23) committed the workstation pointer `CLAUDE.md` `#mcp-servers` said stays uncommitted; the scaffold copies the template root whole
- **Fix:** open: 24.8 R2 deletes `.mcp.json` and R4's walk covers `install.sh` and the repo root; `CLAUDE.md` `#mcp-servers` corrected 2026-12-06
- **Status:** open
- **Tags:** install, mcp, scaffold, config
- **Prior:** `CLAUDE.md#mcp-servers` / injected / salience-miss
- **Seen:** 1 · family generated-config · guard prose-only

### bug-568 {#bug-568}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** bsd-0920 M1: the mod runs in series what the shell ran in parallel (prompt: observe 25 s before scan, recall, curator; turn end: say, summarize, flush; tool call: observe 25 s and rules 9 s before the tool); never measured on a slow daemon
- **Files:** `mod/src/`
- **Root cause:** bounded per call, unmeasured end to end
- **Fix:** open: measure on a slow daemon (a busy-lane fixture)
- **Status:** open
- **Tags:** mod, latency, 24.6
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-575 {#bug-575}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** green-0920o (`d05f67d3`): red-0920's `mod/tests/outbox.test.ts` `outbox across stores (0920-B2) > an entry queued under store A is never sent to store B, and is sent when A's session ticks` fails `AssertionError: B replays its own entry and none of A's` (Expected `["tu-B"]`, Received `["tu-B", "tu-B"]`)
- **Files:** `mod/tests/outbox.test.ts` (near `:205`)
- **Root cause:** the test reads B's whole fetch list, which holds B's own failed direct write (answered `missing` while B's daemon was absent) beside the replay; at RED's head the test stopped at its first assertion, so this line was never seen failing for its own reason
- **Fix:** open: the lead's test edit, counting only the fetches after `upAgain(b.w)` (the requirement, B sends only its own entry, unchanged)
- **Status:** open
- **Tags:** tests, mod, outbox, red
- **Prior:** `bug_registry#bug-561` / read / salience-miss
- **Seen:** 1 · family other · guard `mod/tests/outbox.test.ts` (the test itself)

### bug-576 {#bug-576}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** confirm-0920 S1: bug-574's survivor check misses a line only in notes staged in the merge commit (probe case A passes) and the plural `survive` (`mutants M7 and M9 survive` passes, case C)
- **Files:** `src/refmatrix/checks.py` (`hook_context` :183-201, `source_texts` :592-604, `_range_summaries` :804-812, `_SURVIVE_RE` :977)
- **Root cause:** for a merge the range is base..MERGE_HEAD, so only the message and the branch's files are read; the lead's merge notes are staged in the merge commit or committed to master; the regex has no `e` form
- **Fix:** open: also read the `.md` files staged in the merge commit (as `pop-in-commit` reads the POP there) and widen to `surviv(?:e|ed|es|ing|ors?)`, a state for each
- **Status:** open
- **Tags:** checks, mutation, merge
- **Prior:** `bsd-pattern-test-sized-below-its-property#class-fix` / read / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

### bug-577 {#bug-577}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** confirm-0920 S2: no test fails when replay's save drops `ifVersion` (mutant O1, scratch `6e515ca0`: TS 151 pass, the 1 fail the canary)
- **Files:** `mod/tests/outbox.test.ts`; `mod/src/outbox.ts` (replay's `update`)
- **Root cause:** RED's concurrent test never replays; GREEN's row-4 race lands during the send, before the re-read (0920-red-notes `#issues` 5)
- **Fix:** open: a writer landing between replay's re-read and its save, seen failing under O1
- **Status:** open
- **Tags:** mod, outbox, tests, race
- **Prior:** `bsd-pattern-test-sized-below-its-property#class-fix` / read / check-gap
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-578 {#bug-578}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** confirm-0920 M1: `attachContext` (`rules.ts:146-151`) adds `context` to a `{deny}` answer: an ask the user rejects, or a post-half context on a denied call (`rulesPost` runs after a deny, which the shell's PostToolUse never did)
- **Files:** `mod/src/rules.ts`
- **Root cause:** the engine types the deny variant `context?: undefined` and skips a hook whose answer has the wrong shape; not verified on the engine, no test
- **Fix:** open: no context on a deny; probe the engine's answer
- **Status:** open
- **Tags:** mod, rules, shape
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-579 {#bug-579}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** confirm-0920 M2: the `rules.ts:15-16` header says a held context is "never dropped unsaid", while `hold` (`:123-134`) says only the first overflow drop
- **Files:** `mod/src/rules.ts`
- **Root cause:** the header predates the cap's once-only line
- **Fix:** open: the header says what `hold` does
- **Status:** open
- **Tags:** mod, rules, docs
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-580 {#bug-580}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** confirm-0920 (pre-existing): the rules leg allows on `TransportUndialable` (`session.ts:177-185`) and on a daemon `VerbAbsentError`, though the daemon-free path could decide
- **Files:** `mod/src/rules.ts`, `mod/src/session.ts`
- **Root cause:** L503 (2)'s busy kinds were the daemon-load cases; an undialable socket and an absent verb were left as failures
- **Fix:** open: those take the daemon-free path too (row 6b's triage)
- **Status:** open
- **Tags:** mod, rules, absent
- **Prior:** `task-24.6-context-and-observation#r6` / brief / check-gap
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-581 {#bug-581}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** confirm-0920 (pre-existing): the outbox's caps (`outbox_max_entries`, the byte cap) count every store's entries in the shared plugin store, so one project's session can drop another's entries, said only in the dropping session (green-0920o `#open` 4)
- **Files:** `mod/src/outbox.ts`
- **Root cause:** the outbox is one per-plugin file (`$.store`) shared by every project
- **Fix:** open: per-store caps or a per-store key (row 6b's triage)
- **Status:** open
- **Tags:** mod, outbox, caps
- **Prior:** `bsd-0920-52846c49#b2` / read / check-gap
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-582 {#bug-582}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** the lead, 2026-12-06, reading a copy of this store's catalog for `memory-viascope` remnants: `pagerank` holds 29,431 rows under `partition_id` 2612, which has no `partitions` row (the table lists 4 `refmatrix` and 68 `sessions-refmatrix`); all computed at one time, 1788569146 (2026-09-04 17:45 PDT); 18,924 still name a live entity
- **Files:** `.refmatrix/catalog.*.duckdb` (`pagerank`); the partition drop or merge path that left it ; leak-audit L5: also viascope 77,372 rows under id 3 and cliquedb 8,865 under 39, all written by the 2026-09-04 `reingest --force` runs
- **Root cause:** unknown: a partition removed or renumbered without its `pagerank` rows (the drop path deletes no derived rows keyed by `partition_id`)
- **Fix:** open: find the 2026-09-04 event; the class fix is a drop that clears every `partition_id`-keyed table, and a check that fails on a `partition_id` with no `partitions` row; the live delete is a daemon op, backed up, on its own go (plan-33's orphans step, row 6b)
- **Status:** open
- **Tags:** store, pagerank, partitions, orphans
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-583 {#bug-583}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** the lead, 2026-12-06: `memory-viascope` is in no fleet store (`rmx partition list` in all 9 stores and the global store), yet `eval/memory_recall/pool_candidates.py:45` defaults `--partition memory-viascope` (its usage line 15 and `eval/memory_recall/README.md` say so too) and `tests/test_memory_bulk_forget.py:116` and `tests/test_partition_audit.py` describe it as live
- **Files:** `eval/memory_recall/pool_candidates.py`, `eval/memory_recall/README.md`, `tests/test_memory_bulk_forget.py`, `tests/test_partition_audit.py`
- **Root cause:** viascope's memory rows were merged into its project partition after 0.5.0 and the `memory-<project>` partitions were removed; these files were never updated
- **Fix:** open: the eval takes the project partition (or requires `--partition`), the README and the test texts say the partition is gone; a small change (row 6b)
- **Status:** open
- **Tags:** eval, partitions, docs
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-585 {#bug-585}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** leak-audit L4: the global store holds 4,739 learned grep rows from outside any store root (1,653 pytest temp dirs, 121 `~/Library/Mail`, 2 `~/.ssh`, other projects' trees; paths, lines and the pattern only, no file text) and 40,104 unlinked concepts; project stores hold a few (refmatrix 138, atldb 99)
- **Files:** `src/refmatrix` `_learn_grep_hits`
- **Root cause:** no memory-only check for global and no root check; `~/.refmatrix/learn.off` is the only gate
- **Fix:** open: a root check and a memory-only refusal before learning is turned back on; the rows forgotten (`--kind doc/code`, `--like 'query/*'`) and vacuumed, backed up ([[cross-project-leak-audit-2026-12-06#l4]]); global's 4,739 rows and 645 `query/` concepts forgotten 2026-12-06 16:41, vacuumed (L516); the class fix and the project stores' rows stay open
- **Status:** open
- **Tags:** grep, learn, global, isolation
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-586 {#bug-586}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** bug-098 recurring (leak-audit L3): project rows land in session partitions: refmatrix 2,663 code/doc and 211 `tracked_files` in partition 68, cliquedb 563 and 241, viascope 538 `tracked_files`; refmatrix's last such write 2026-12-01 20:21, after the 10-08 repair; each write minute coincides with a session ingest and a sync
- **Files:** `src/refmatrix/daemon.py` (`_partition_keeping_yield` near 4181; `_op_sync_since`, `_op_sync_files`, `_op_flush_queue`)
- **Root cause:** the yield releases `_store_lock` with the sessions partition still bound, and the sync ops bind no partition, so they write into it (bug-423's stated cause, a race fixed in 0.77.1, is stale)
- **Fix:** class fix (green-586, spec [[task-bug586-write-ops-bind-partition#rule]], L522): R1 `Store.home_partition` is every default in `daemon.py`; R2 every `_store_lock` hold goes through `_daemon_bind` (binds the named partition or home, unbinds before release; `_op_part_ctx`, `_writer_lock` removed); R3 `_partition_keeping_yield` installs home before it releases and reinstalls the holder's binding after, through `Store.binding()` / `rebind()` / `home_binding()`; the live cleanup is the spec's `#cleanup`, after 0.93.0's deploy ([[cross-project-leak-audit-2026-12-06#l3]])
- **Status:** recurring
- **Tags:** daemon, partitions, sessions, binding
- **Prior:** `bug_registry#bug-098` / read / check-gap
- **Seen:** 2 · family daemon-concurrency · guard `tests/test_ingest_partition_yield_race.py` T1 (10 write ops during a parked session ingest), T2 (the yield releases bound to home), T3 (AST guard: every hold through `_daemon_bind`, no binding access in `daemon.py`)

### bug-589 {#bug-589}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** full-0920 and full-0910: `test_hook_cost_baseline::test_a_planted_slow_entry_is_timed_above_its_sleep_and_the_floor_stays_low` fails `assert 37.81 < 20` (0.91.0: `42.39 < 20`)
- **Files:** `tests/test_hook_cost_baseline.py`
- **Root cause:** a wall-clock floor measured under suite load; its only record was an E-load label in `task-24.0-red-notes.md`, never a row
- **Fix:** open: a load-independent floor or a strict xfail naming this row (rule 8); row 6b
- **Status:** open
- **Tags:** tests, timing, load
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family budget-latency · guard prose-only

### bug-590 {#bug-590}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** `scripts/utilization.py watch` exits 3 every run on `agent fix-0920b idle for 312 min on a queued task-notification` (2026-12-06), after fix-0920b was merged and then stopped by TaskStop
- **Files:** `src/refmatrix/agent_ledger.py` (`open_agents`, `queued_completions`), `scripts/utilization.py` (`waiting_alerts`)
- **Root cause:** a teammate stays open after any stop (`STAYS_AFTER_STOP`), and a completion enqueued in the parent transcript with no remove reads as a stall whatever the stops say; a teammate the lead stopped can never take the turn that removes it, so the alert never clears and the watch is useless until it is messaged
- **Fix:** open: a TaskStop (or a merged branch) closes the launch in the ledger, or the watch takes an acknowledgement; the lead's workaround was a SendMessage, which resumes the stopped teammate
- **Status:** open
- **Tags:** agents, ledger, watch
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-592 {#bug-592}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** the 0.92.0 live check's session (`8ff1cca5`, 2026-12-06 16:27): SessionStart `compile_guardrails: rmx ingest-gmd --as-memory /Users/tholley/claude_tools/refmatrix/.claude/p20-0/guardrails exited 1: Error: ingest already active: job 7c7fea9dd138 (0/508 files)` and `guardrail seed step FAILED — the store may not reflect .claude/p20-0/guardrails/; nothing compiled`; again 2026-12-07 (session `67d35b17`, startup after the user's restart): `ingest already active: job 6617bd…`, the SessionStart memory bridge's job (531 files)
- **Files:** `.claude/p20-0/compile_guardrails.py`, the SessionStart entries
- **Root cause:** the guardrail seed runs its own ingest while the same SessionStart's sync ingest job holds the store's one ingest slot, so it is refused and nothing compiles; after a deploy (508 changed files) the collision is near certain
- **Fix:** open: the seed waits on or joins the running job (or the compile skips the seed when the guardrail files are unchanged); row 6b
- **Status:** open
- **Tags:** guardrails, session-start, ingest
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family other · guard prose-only

### bug-595 {#bug-595}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** arch-586's spec (Q246 q7, L522): a live rename of a partition that a daemon job holds bound is not covered by bug-586's binding rule
- **Files:** `src/refmatrix/daemon.py` (the partition rename op; `_daemon_bind`)
- **Root cause:** a rename changes the name a held binding resolves by while the job still writes under it
- **Fix:** open: decide whether a rename waits for the job or refuses while one is bound; row 6b's triage
- **Status:** open
- **Tags:** daemon, partitions, rename
- **Prior:** `bug_registry#bug-586` / read / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-596 {#bug-596}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** merging a ch-bsd report fails `seen-failing` (decb2c61): "a surviving mutant is recorded without the test that kills it" on the report's own finding (bsd-0930 #b2)
- **Files:** `src/refmatrix/checks.py` (seen-failing's survivor lines, bug-574)
- **Root cause:** the survivor check reads every file the branch adds, a findings report included, where a recorded survivor IS the finding and its kill is the fix round's; seen again 2026-12-07 merging tri-6b, on `workflow/plans/6b-triage.md`'s one-line summary of open bug-189 ("mutant S3 survives"); the check reads the branch's files, so the cell was reworded on the branch (`ad474d8f`)
- **Fix:** open: exempt `workflow/bullshit/` reports whose survivor line is a BULLSHIT or GATE finding with an OPEN.md row, and lines that cite an open registry row, or read the row's fix instead
- **Status:** withdrawn: does not reproduce at G11a's merge `4eea323f`: its seen-failing passes `decb2c61` (the first sighting, bsd-0930's report) and `a3cc04d2` (bsd-g11a's report); reopen if a report merge stops on its own finding again
- **Tags:** checks, seen-failing, bsd
- **Prior:** `bug_registry#bug-574` / read / check-gap
- **Seen:** 2 · family docs-process · guard prose-only

### bug-599 {#bug-599}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** the lead's recall-state, session `14886357` (2026-12-06): `hook_failures.jsonl` `handoff nudge` rows `rmx handoff nudge: no context usage read: the transcript ~/.claude/projects/<slug>/<session>.jsonl could not be read (FileNotFoundError ...)`, one per fresh session (`8ff1cca5`, `14886357`), the file present seconds later
- **Files:** `bb93a3bc:src/refmatrix/handoff.py:2777` (`transcript_usage`) "except OSError as e: ⏎ return {"state": "unreadable","; `bb93a3bc:src/refmatrix/handoff.py:2850` (`nudge`) "if u["state"] == "unreadable":"
- **Root cause:** a session's first UserPromptSubmit fires before Claude Code writes its transcript; `transcript_usage` calls a missing file `unreadable`, so `nudge` counts a failure where there is nothing to measure yet
- **Fix:** fix-g23 `4b5b851c`: `transcript_usage` adds `missing: True` when the file does not exist (`FileNotFoundError`); `nudge` returns no line and no problem for it while the session's `.point` marker does not exist (no read yet), so `_counted` writes no row; missing after a read stays one `nudge` row. The shell fast path needs no change (no `.point` already falls through to Python). AC-6's `missing` case, which pinned the bug, moved into the new two-state test; `docs/INTEGRATION.md` and the CLI docstring say the rule
- **Status:** fixed `4b5b851c`
- **Tags:** handoff, nudge, hooks, first-prompt
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family other · guard `tests/test_compaction_handoff.py::test_nudge_missing_transcript_is_a_failure_only_after_the_first_read`

### bug-602 {#bug-602}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** arch-6d (2026-12-06): `scripts/merge-master.sh /Volumes/littlebig/refmatrix-arch-6d` reported "up to date" while master had moved: the clone's local `master` was its clone-time copy
- **Files:** `scripts/merge-master.sh`
- **Root cause:** the script merges the clone's local `master` ref and never fetches its origin first, so a clone made earlier in a session merges a stale master silently
- **Fix:** open: fetch origin and merge `origin/master` by default (or refuse when local `master` is behind origin), said in the output
- **Status:** open
- **Tags:** merge, clones, scripts, stale
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-603 {#bug-603}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** fix-601's census (2026-12-06): `helix.py` swallows OSErrors silently: `build_index`'s cache write (`except OSError: pass`, `:183`), a ring read that skips a file uncounted (`:171`, `continue`), `_events` returning `{}` on a read error (`:272`) and the `helix.log` append (`:302`, `pass`)
- **Files:** `src/refmatrix/helix.py`
- **Root cause:** written before the no-silent-failures rule reached STM (STM capture is a memory path, L221); helix reads the STM rings
- **Fix:** fix-g5 (`a4ace0b0`): `helix.note_drop` counts each drop by kind (`helix.drops()`) and says the first per (kind, path) per process on stderr; an unreadable ring is no longer stamped (its touches vanished until its mtime moved) and its build is not memoized; unparseable lines, the index read and write, `snapshot_at`'s read, both `helix.log` appends and the current-session lookup are said; context.py's three helix call sites say a raised failure; `_stopwords` / `_candidates` keep a commented fallback (code, not a memory read)
- **Status:** fixed `a4ace0b0`
- **Tags:** helix, stm, silent-failure
- **Prior:** `claude#no-silent-failures` / not-reached / retrieval-miss
- **Seen:** 1 · family silent-failure · guard `tests/test_helix.py::test_an_unreadable_ring_is_said_and_read_again_once_readable`, `::test_an_unwritable_helix_log_is_said`

### bug-607 {#bug-607}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** bsd-0930b plan-24-S4 (2026-12-07): task-24.0's R4 AFTER run (once 24.6 deploys) is not recorded: `workflow/measurements/hook-cost-baseline.md` holds only `#before`, though 24.6 shipped in 0.92.0
- **Files:** `workflow/measurements/hook-cost-baseline.md`; `task-24.0-hook-cost-baseline`
- **Root cause:** the AFTER run was a post-deploy step with no POP row or owner
- **Fix:** open: run it after 0.93.0's deploy, or a ruling drops it, before plan-24 flips `completed`
- **Status:** open
- **Tags:** plan-24, measurement
- **Prior:** `task-24.0-hook-cost-baseline` / read / salience-miss
- **Seen:** 1 · family docs-process · guard prose-only

### bug-608 {#bug-608}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** bsd-0930b 6d-M1 (2026-12-07): the wake's echo filter reads only the origin columns, which `rmx bus pub` from the CLI leaves null (bus.py:606), so a session's own `rmx bus pub proj:<store>:x` from its Bash wakes that same session
- **Files:** `src/refmatrix/bus.py`; `src/refmatrix/cli/hub_cmds.py`
- **Root cause:** origin is stamped only by the verb path the mod uses
- **Fix:** open: the CLI stamps the caller's session as origin, or the filter falls back to `from`
- **Status:** open
- **Tags:** bus, wake, 6d
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-609 {#bug-609}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** bsd-0930b 6d-M2 (2026-12-07): the wake writes one hub `cli.log` row per wait, about 4,100 rows (1.7 MB) per idle session per day; `~/.refmatrix/cli.log` is 10.9 MB and never rotated
- **Files:** `src/refmatrix/telemetry.py` (the hub's verb log); `mod/src/wake.ts`
- **Root cause:** a long-poll verb logs like a one-shot call, and the hub log has no rotation
- **Fix:** open: log a wait that returns nothing as a count, not a row, and rotate `cli.log`. Measured 2026-12-07 13:02-14:02 (bsd-0930b `#live-check`'s row rate): 177 `rmx_bus_wait` rows in the hour from one waiting lead session (73.8 KB, ~1.8 MB a day), beside 240 `rmx_queues` rows an hour (a 15 s poll, every hour of the day); `cli.log` 12.3 MB
- **Status:** open
- **Tags:** telemetry, wake, 6d
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-614 {#bug-614}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** fix-605's mini run (2026-12-07): `tests/test_mod_gates.py` fails 8 tests on the mini lane with "the `claude` binary is not on PATH" (106 passed, 8 failed; the local lane passes all 17)
- **Files:** the mini's `rmxtest` lane environment; `scripts/lane-mini.sh`
- **Root cause:** the mini lane was brought to parity before `test_mod_gates` ran `claude plugin test mod` (24.7)
- **Fix:** the user's choice (2026-12-08): Claude Code 2.1.339 (this machine's) installed per lane user rmxtest1-3 on the mini with the native installer (user-level, `~/.local/bin`), and `scripts/lane-mini.sh` puts the slot's `~/.local/bin` on the run's PATH (`2e139aaa`); mini lane `bug614-modgates` at `2e139aaa`: 17 passed
- **Status:** fixed `2e139aaa`
- **Tags:** lanes, mini, mod
- **Prior:** `reference_mac_mini_env_2026_11_29` / read / check-gap
- **Seen:** 2 (green-354, 2026-12-08: the mini lane `green-354-v1` at `b75dff0b`, the same 8 tests and message; L599: fixed now) · family test-isolation · guard `tests/test_mod_gates.py` (a missing `claude` is a failure naming the gap, d9)

### bug-615 {#bug-615}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** arch-331's facts.log count (2026-12-07, 33.1 Q-c): a concept's description is last-writer-wins across the docs that define it, while the code comment says first-wins; 4.4% of repeated concept events flip one
- **Files:** `src/refmatrix/store.py` (`_bulk_add_concepts`, the concept upsert)
- **Root cause:** the bulk path's conflict clause overwrites `tldr` on every upsert
- **Fix:** open: decide first-wins or a merge rule after 33.1's AC-6 measurement (L537)
- **Status:** open
- **Tags:** concepts, ingest, 33.1
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-616 {#bug-616}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** arch-331's 33.1 Q-d (2026-12-07): a Lance vector delete inside a `transaction()` that rolls back is not undone; the catalog keeps rows whose vectors are gone
- **Files:** `src/refmatrix/store.py` (the batched Lance drops [[task-33.1-stop-no-op-writes#q-d]] names)
- **Root cause:** Lance deletes apply at once, outside DuckDB's transaction; bug-248's fix in 33.1 covers only the facts.log event and the bitmap bits
- **Fix:** open: 33.1 GREEN's census lists each site; then defer the deletes to COMMIT or re-add on rollback (Q-d (a), L537)
- **Status:** open
- **Tags:** lance, transaction, rollback, 33.1
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-624 {#bug-624}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** arch-cf1b's no-noise walk for CF2 (2026-12-07, at `72228fa5`): `rmx memory organise` named as a route; the deployed 0.93.0 answers `Usage: rmx memory [OPTIONS] COMMAND [ARGS]...` (no such command), the only miss in 194 body calls
- **Files:** `src/refmatrix/templates/commands/save-state.md:60` (installed as `~/.claude/commands/save-state.md:60`, user-level, at the 0.93.0 deploy)
- **Root cause:** the save-state command names 26.5's `memory organise` verb, which is specced but not built (0.98.0), so a model following the line gets a usage error
- **Fix:** open: 26.5 builds the verb in 0.94.0 (L548), before CF2's GREEN, so the route becomes served and stays; CF2's R10 guards the class
- **Status:** open
- **Tags:** save-state, templates, dead-route, cf2
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only (CF2 R10 when merged)

### bug-627 {#bug-627}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** after-240 (24.0's AFTER run, 2026-12-07): the mod's turn-end summarize, `rmx_focus`, has a median `wall_ms` of 3291 over 18.7 h (7076 on 0.93.0, 9 rows), against the shell summarize's live median 157.5 ms (`#before`); it is the bulk of the mod's per-prompt p95 (25784 ms against the shell's 8274)
- **Files:** `mod/src/stop.ts`, the focus verb
- **Root cause:** not traced. The health tick's subject and context calls use the same verb and a `cli.log` row names no action, so the summarize's own rows cannot be separated
- **Fix:** open: the row names its action first, then trace the summarize
- **Status:** open
- **Tags:** mod, stm, summarize, stop, telemetry
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-628 {#bug-628}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** after-240 (24.0's AFTER run, 2026-12-07): the mod's health tick calls `rmx_store_identity` 134 times an hour at a median 178 ms, about 24 s of daemon time an hour for an identity check (377 calls on 0.93.0 by 11:34)
- **Files:** `mod/src/health.ts`, the store-identity verb
- **Root cause:** not traced: an identity answer that should be a cached read costs a catalog round trip on every tick
- **Fix:** open
- **Status:** open
- **Tags:** mod, health, daemon-load
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-629 {#bug-629}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** after-240 (24.0's AFTER run, 2026-12-07): with the mod's classes stood down, the largest shell hook cost left is `rmx handoff nudge`: 119 ms on every PostToolUse (entry #4) and 114 ms on every UserPromptSubmit (#25); no mod class covers it
- **Files:** the generated hook config (`hooks.py`, the nudge entries), `handoff.py`
- **Root cause:** a whole `rmx` process start per tool call for a context-usage read
- **Fix:** open: a mod class for the nudge (the mod already holds the session), or a cheaper entry
- **Status:** open
- **Tags:** hooks, mod, handoff, cost
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-631 {#bug-631}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** arch-350's 35.0 D7 spec, 2026-12-07 (corrected by arch-350): on the merge of `8985f393` in a clone, the hook dispatcher stopped the commit check's gmd-lint after 3.2 s ("stopped by the dispatcher's time budget after 3.2s"; the dispatcher's budget is 9 s), so that check did not finish; seen again on arch-265's merge `ead3eab7` (stopped at 2.1 s, reported "gmd-lint could not run" though its printed output read 0/0); D7's branch-aware lint would add a local fetch and a `git merge-tree` to it
- **Files:** `src/refmatrix/checks.py`, the commit-check hook, `scripts/lint-gmd.sh`
- **Root cause:** perf-cc (`workflow/measurements/commit-check-review-2026-12-07.md`): the commit check takes 3.0-3.2 s on all three shapes and gmd-lint is 2.70-2.81 s of it; no 3.2 s budget exists in code (the bounds are 60 s per check, `checks.py:43`, and the dispatcher's 9 s). F1: the gate parses all 1,846 docs (22.6 MB) every commit, `lint.parse_doc` twice (lint and parity) plus `parse_gmd`; F2: `lint-gmd.sh:113-118` runs its three independent steps in series; F3: parity re-parses and walks the scope twice; F6: `run_checks` waits in start order (`checks.py:405-419`), so a check's reported seconds include the ones before it; F7, F9: repeated git calls and origin walks. The two dispatcher stops are explained (perf-cc, `#budget-split`): the 9 s is one window from the checks' start to the dispatcher's deadline (`checks.py:376-380`); before the checks start, `decide` recomputes `hook_temp_roots()` for each of 80 unit decisions (1,138 lstat calls, each yielding the GIL), 0.002 s quiet but 15.7 s with 4 CPU-bound threads, and on the mod path the leg runs in a daemon lane thread, so on a saturated daemon (the live log shows reads 16.6-53.6 s past their deadlines at both cut times) the budget is spent before the checks start and gmd-lint, the slowest, is cut; "after X s" is time since the checks started, which is how 3.2 s read as a budget
- **Fix:** `215cd81f` (fix-cc), F2 and F6 only: `scripts/lint-gmd.sh` runs lint, parity and ledger anchors side by side, output buffered and printed in step order, exit the worst (the commit check's gmd-lint 2.67 s → 1.82 s alone, `run_checks` 2.82 s → 1.82 s, harness S-HEAD); `run_checks` polls every process and records each check's own seconds, in the report, `as_dict` `seconds` and the `check_run` row. F1 (the lint.py parse cache) waits for 35.0 (L560)
- **Status:** open (F2, F6 fixed `215cd81f`, on master, not in deployed 0.93.2; F1 waited for 35.0's toolkit change, merged 2026-12-08, so it can be scheduled)
- **Tags:** rules-check, commit, budget
- **Prior:** `none` / n/a / novel
- **Seen:** 3 (the lead, 2026-12-08: four commits in littlebig clones read "gmd-lint could not run (stopped by the dispatcher's time budget after 1.7-3.0s)": `3dd87478`, `7682dd95`, `6dd5a346`, `2d125028`; the deployed 0.93.2 runs the checks, which lacks `215cd81f`, so it clears with 0.94.0's deploy) · family budget-latency · guard tests/test_instruction_checks.py::test_rules_check_seconds_and_head (F6)

### bug-632 {#bug-632}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** arch-331's 33.1 spec (Q-d, 2026-12-07): a Lance vector delete made inside a `store.transaction()` scope is not undone when the transaction rolls back; the catalog rows come back and their vectors stay deleted
- **Files:** `src/refmatrix/store.py` (`transaction()`, the Lance delete paths)
- **Root cause:** Lance has no part in DuckDB's transaction; 33.1's scope buffers the facts.log fragment and the link copies only, and its SA-3 census names Lance deletes as the one write it does not cover
- **Fix:** open: buffer the deletes to COMMIT, or replay them on rollback; owner at row 6b's triage
- **Status:** open
- **Tags:** store, lance, transaction, dual-write
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-633 {#bug-633}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** fix-626 (2026-12-07): `_read_with_fallback(private=True)` still waits on the writer lock with no bound in two branches: when the snapshot lacks the partition (the debounce window after a partition is created, `:6105`), and when no read store opens (`:6126`: `_open_read_store` returns None with no snapshot or slot file, or on a failed connect); a read in either can hang behind a long write (the second branch added by bsd-0931 S1)
- **Files:** `src/refmatrix/daemon.py` (`_read_with_fallback`)
- **Root cause:** the fallback to the writer has no wait bound; bug-626's fix moved the prompt recall onto the snapshot path, leaving this edge
- **Fix:** open: bound the writer wait in the fallback and answer busy past it. The ops that reach these branches (red-634, 2026-12-08, the class guard's allow-list over `CLI_OPS` and `INPROC_OPS` at `f44fe83c`): the 12 `_read_with_fallback` readers fix-634's census names, and `snapshot_read` (an `INPROC_OPS` op that CHECKPOINTs the writer to copy it); each is allow-listed by name in `tests/test_daemon_liveness.py::test_no_cli_pool_read_waits_on_the_writer_with_no_bound` until this row's fix
- **Status:** open
- **Tags:** daemon, snapshot, writer-lock, budget
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-634 {#bug-634}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** fix-626 (2026-12-07): other cli-pool ops wait on the writer lock with no bound and run on after their caller has gone: `_op_stats` (the hub's stale tick at `hub.py:507`, `include_stale`) and `_op_partition_list`; under a held writer they fill the 4-worker cli pool and queue every snapshot read behind them (11 of bug-626's 30 failures were snapshot reads queued this way)
- **Files:** `src/refmatrix/daemon.py` (`_op_stats`, `_op_partition_list`), `src/refmatrix/hub.py:507`
- **Root cause:** same mechanism as bug-626: a read op under `_daemon_bind` with no wait bound on a pool worker it keeps after the caller's deadline
- **Fix:** fix-634 (branch `fix-634`): one helper, `daemon._bounded_read`, is how a cli-pool read reaches the writer: the writer when its lock comes free within `_read_writer_wait_s()` (`READ_WRITER_WAIT_S`, `RMX_DAEMON_READ_WRITER_WAIT_S`, default 2 s, or half of what the caller's `deadline_s` has left, which the dispatcher now hands the op), else the read snapshot (private, never the writer) with `busy` on the reply, else `WriterBusy` (`ok: false`). Used by `stats` (its health probe reads the same store), `partition_list`, `derive_status` (both forms), `derive_history`, `partition_audit`, `grep_indexed` and `query --explain`; `context`'s grep-learn write and `replica_audit` take the writer with the same bound and answer busy; `ann_search` hands `recall.ann_search` a `_BoundedLock`. Unbounded by design, listed in the guard: `partition_add`, `partition_rename`, `stop` (writes) and `snapshot` (a CHECKPOINT copy of the writer). `_read_with_fallback`'s writer branches stay bug-633's. `hub._op_adoption`'s `stats` call times out at `WATCHDOG_PING_TIMEOUT_S` (was the 60 s default). A1 (bsd-634, `2f998936`): `query --explain` is not a snapshot read: it keeps bug-498's read-your-write on the writer under the same bound and refuses past it with `WriterBusy` (B1); `ann_search` answers from the snapshot (bug-703); the five ops `_bounded_read` put on `_read_with_fallback`, and `ann_search`, are `private` in `LIVE_COPY_MS` (B2); red-634's class guard walks `CLI_OPS` and `INPROC_OPS` with bug-633's 13 ops allow-listed and names no src (B3); the CLI renderers print the reply's `busy` on stderr (S1)
- **Status:** fixed `62517c4b` (bsd-634's round: `2f998936`, `d3a6b49c`)
- **Tags:** daemon, cli-pool, writer-lock, budget
- **Prior:** `bug_registry#bug-626` / read / salience-miss
- **Seen:** 2 (the lead, 2026-12-08, the live dev store: a `sync_since` (the 35.3 merge's post-commit sync, 267 new record files) held the writer from 13:24:35; `stats` calls queued behind it about every 15 s (the hub's `_op_adoption`, `hub.py:507`, `include_stale`) until the disp pool read "20 of 20 workers still running (in flight: memory_add, memory_add, snapshot_read, stats, stats, …)"; ping went unanswered and the hub watchdog SIGTERMed pid 605 at 13:29:58 ("final flush skipped: _store_lock contended; in flight: sync_since (322s), stats (317s), stats (302s), stats (287s), stats (284s), sync_since (161s), sync_since (96s), memory_add (48s), memory_add (41s)"); the three post-commit syncs died with it (`FileNotFoundError`, exit 1, `cli.log`); the watchdog made 4 such kills on 2026-12-08 (04:57, 07:49, 07:55, 13:29)) · family daemon-concurrency · guard `tests/test_daemon_liveness.py::test_stats_and_partition_list_answer_beside_a_held_writer_and_ping_survives`, `::test_a_read_waits_for_the_writer_at_most_its_default_bound_or_half_its_deadline`, `::test_no_cli_pool_read_waits_on_the_writer_with_no_bound` (the class guard), `::test_the_writer_wait_guard_names_every_unbounded_form`, `tests/test_read_path_partition_and_budget.py::test_query_explain_beside_a_held_writer_never_prints_a_snapshot_older_than_the_write` · fix-634 dispatched (L599)

### bug-643 {#bug-643}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** bsd-0931 M1 (2026-12-07): `handoff.py:497-503`: a failed flat-index line replace prints "the previous index is kept unchanged" and sets `outcome: failed`, then the compaction still runs `_mi.write(memdir)` (`:528-529`) and can rewrite MEMORY.md; the flat branch never updates the report, so when that second write succeeds both statements are false
- **Files:** `src/refmatrix/handoff.py`
- **Root cause:** the flat branch reports before the compaction's write and never revisits the report
- **Fix:** open: the report states the index as it is after the compaction (or the compaction is skipped after a failed replace)
- **Status:** open
- **Tags:** save-state, memory-index, report
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-644 {#bug-644}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** bsd-0931 M2 (2026-12-07): the bug-208 guard `SAVE_STATE_WRITERS` names six functions and two call forms (`.write_text(`, `.write_bytes(`); its docstring and `_atomic_write_text`'s claim "every save-state write", but an `open(p, "w")`, an `os.fdopen` or a new writer function on the path passes the guard
- **Files:** `src/refmatrix/handoff.py`, the bug-208 guard test
- **Root cause:** a hand list of writers stands for a census
- **Fix:** open: the guard walks the save-state call graph or every write call form, and the docstrings say what it covers
- **Status:** open
- **Tags:** save-state, guard, atomic-write
- **Prior:** `bug_registry#bug-208` / read / check-gap
- **Seen:** 1 · family memory-session · guard prose-only

### bug-645 {#bug-645}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** bsd-0931 B2 (2026-12-07): L559 changed the ch-bsd pass rules and named ORCHESTRATION, bsd-pass and process-v2 as where it lands; `933bfa91` updated the bsd-pass checklist, CLAUDE.md and process-v2 but left bsd-pass `#one-pass`/`#confirm`, ch-bsd.md (template and installed) and ORCHESTRATION `#task` item 4 on the old rule ("only the first pass's BULLSHIT rows", "no per-feature pass")
- **Files:** `src/refmatrix/templates/skills/bsd-pass/SKILL.md`, `src/refmatrix/templates/agents/ch-bsd.md`, their installed copies, `workflow/ORCHESTRATION.md`, `workflow/plans/process-v2.md`
- **Root cause:** a ruling that amends a process rule is landed in the texts the lead remembers, not in every text that states the rule (bug-468's mechanism, recurred)
- **Fix:** fixed at the sites by the lead (bsd-pass 4.1.1, ch-bsd 3.1.1, ORCHESTRATION, process-v2 `#changes`); open: the guard task (second prose-only docs-process row): a commit that adds an L-row fails unless it touches each file the row's last cell names
- **Status:** open
- **Tags:** rulings, process, docs, stale-text
- **Prior:** `bug_registry#bug-468` / unknown-transcript / check-gap
- **Seen:** 2 · family docs-process · guard prose-only

### bug-647 {#bug-647}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** fix-642 open item 2 (2026-12-07): an uncomposed project whose agent definition carries a hand-written `skills:` line gets no preload fallback line, because only the composed render (`compose.with_skills`) owns that line and the marker stays bare on the `init_agents` / `install_cores` path; a named teammate there still starts with no skill bodies (bug-642)
- **Files:** `src/refmatrix/compose.py`, `src/refmatrix/hooks.py` (`init_agents` / `install_cores`)
- **Root cause:** the fallback is rendered from the line the render owns; an uncomposed project owns its own line
- **Fix:** open: render the fallback from any `skills:` line the definition carries, or `--check` names a bare marker beside a hand-written line
- **Status:** open
- **Tags:** agents, skills, teammates, uncomposed
- **Prior:** `bug_registry#bug-642` / read / check-gap
- **Seen:** 1 · family generated-config · guard prose-only

### bug-648 {#bug-648}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** bsd-0931, seen not rated (2026-12-07): `tests/conftest.py:449-451`, the `repo_guard` marker's text, says the lanes "add every marked test to every run"; since process v2 a task run adds none unless `LANE_GUARDS=1` (lane-verify item 2)
- **Files:** `tests/conftest.py`
- **Root cause:** the marker text predates process v2's guard rule
- **Fix:** overtaken by L608 (0940-CF1): a task run now carries the guards; green-0940cf's marker text says the lanes add every marked test to every run that names a whole test file, a task run included, `LANE_GUARDS=0` the one opt-out (`0252af4f`, branch `green-0940cf`; the lead records it fixed on master after the merge)
- **Status:** fixed `0252af4f`
- **Tags:** tests, lanes, stale-text
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-649 {#bug-649}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** red-0931's census (2026-12-07, Q3): `scripts/merge-master.sh:62-68` finds the dev interpreter by following `origin` one hop only, so in a clone of a clone (a GREEN clone made from a RED clone) it exits 2, the case bug-253 and i1e-c-S1 fixed for gmd-lint.sh; it is a third interpreter lookup beside gmd-lint.sh's and the units-compile helper
- **Files:** `scripts/merge-master.sh`
- **Root cause:** each script carries its own interpreter lookup
- **Fix:** open: merge-master.sh sources the shared dev-interpreter helper green-0931 adds, and the helper test's script set names it
- **Status:** open
- **Tags:** scripts, interpreter, clones
- **Prior:** `bug_registry#bug-253` / not-reached / retrieval-miss
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-650 {#bug-650}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** green-0931's verify run `green0931-verify` (2026-12-07): `tests/test_hooks.py::test_packaged_templates_hold_no_project_specifics` fails on master: L-row ids in packaged template bodies, `ch-bsd.md:355` (L559), brief `SKILL.md` (L558 from chg-limits `469d8ae1`; L562 and L563 from the lead's `bf8a5f75`, `02b70ed9`), bsd-pass `SKILL.md:47,56,137,150,153` (L559, `933bfa91`, `d19f0623`)
- **Files:** `src/refmatrix/templates/skills/bsd-pass/SKILL.md`, `src/refmatrix/templates/skills/brief/SKILL.md`, `src/refmatrix/templates/agents/ch-bsd.md` and their installed copies
- **Root cause:** ruling commits edited shipped templates without the template checks (bug-635's mechanism; the 0931-CF1 PATTERN's class): the deployed `rmx` never checks a dev-tree template, and only the suite's guard test reads project specifics
- **Fix:** fixed by the lead: the ids removed (bsd-pass 4.1.2, brief 2.3.1, ch-bsd 3.1.2, VERSIONS rows); open: the commit-time leg, units-compile running `scripts/template-versions.py` and the project-specifics scan on a template edit, a change after 0.93.1
- **Status:** open
- **Tags:** templates, project-specifics, ruling-commits
- **Prior:** `bug_registry#bug-635` / unknown-transcript / check-gap
- **Seen:** 2 · family generated-config · guard `tests/test_hooks.py::test_packaged_templates_hold_no_project_specifics` (suite only)

### bug-651 {#bug-651}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** green-0931 open item 3 (2026-12-07): `scripts/check-generated.sh`'s `install-hooks --check` leg, run from a littlebig clone with no `.refmatrix/`, checks the global root (`~/.refmatrix`'s project), not the checkout, so a clone's generated config is never checked by it
- **Files:** `scripts/check-generated.sh`, the CLI's root discovery
- **Root cause:** the leg relies on `rmx`'s root discovery, which falls back to the global root in a no-store cwd
- **Fix:** open: the leg passes the checkout as the root explicitly (or refuses in a no-store cwd, naming it)
- **Status:** open
- **Tags:** scripts, generated-config, clones
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

### bug-652 {#bug-652}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** arch-350's census of `rel:` readers (2026-12-07, 35.0 risk 17): `instructions.PRACTICE_EDGE_RE` (`instructions.py:138`) ends at `]]`, so an instruction unit's `amends` or `supersedes` edge written with an attribute tail (`{...}`, allowed by GMD SPEC §5) is silently not read as an edge, and its line stays in the served text
- **Files:** `src/refmatrix/instructions.py`
- **Root cause:** the regex predates edge attributes being used
- **Fix:** open: 35.0 widens the regex to the optional attribute tail; A15 extends `test_practice_amendments`
- **Status:** open
- **Tags:** instruction-units, gmd, edges
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-653 {#bug-653}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** the lead's merge of wd-6b (`bf890713`, 2026-12-07): `seen-failing` failed on `tests/test_bug_registry_tidy.py::test_withdrawn_rows_in_details_and_new_rows_are_archived` though the branch's summary declares `kind: change` on a line of its own
- **Files:** `src/refmatrix/checks.py` (`declared_kinds` over every summary the range adds or changes)
- **Root cause:** the range's summaries include old feature summaries the branch touched only to retarget `[[bug_registry#…]]` links; their `kind: feature` keeps the check on, so a link-only edit to an old summary removes a change's exemption
- **Fix:** open: read the kinds of the summaries the range adds (or whose kind line it changes), not of every summary it touches
- **Status:** open
- **Tags:** checks, seen-failing, false-positive
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-657 {#bug-657}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** full-0931 at `822fe07e` (2026-12-07): progress stalled at ~70% from 15:30 to 16:05 inside one test while the host's load rose to 23; py-spy showed `test_b_every_route_in_turn_still_leaves_one_profile_doc_and_no_agent` starting embed workers one after another; the suite took 2:32:50 wall against pytest's 1:49:49
- **Files:** `822fe07e:tests/test_rule_docs_in_graph.py:1320` (`test_b_every_route_in_turn_still_leaves_one_profile_doc_and_no_agent`) "def test_b_every_route_in_turn_still_leaves_one_profile_doc_and_no_agent(env_bug216_hidden_no_pollution, monkeypatch):"
- **Root cause:** each route in turn starts its own embed worker (a real model load) instead of sharing one, so the test's time scales with the routes and with the host's load (test-discipline rule 6: no real waits); introduced: unknown
- **Fix:** open: one shared embed worker for the routes, or a faked model-worker boundary (registered in the mock registry); first check whether the routes need a real embedding at all (L577)
- **Status:** open
- **Tags:** tests, slow, embed-worker, suite-time
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-658 {#bug-658}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** fix-pins (a teammate dispatched after 0.93.1's deploy), 2026-12-08T00:47:00Z: `mcp__rmx__memory_recall` returned `rmx registered the tool memory_recall but no hook answered this call: add on("tool.run", { tool: "mcp__rmx__memory_recall" }, ...) to the plugin`; the lead's own call to the same tool at ~01:05Z answered (dense, daemon RPC)
- **Files:** the mod's tool registration and its `tool.run` handler (`mod/src/`); site not located: `locator: ambiguous (0)`, the code is not read yet
- **Root cause:** seen once, 7 minutes after the deploy's fast-forward of `~/refmatrix` (16:40 local) while the parent session's mod was at 0.93.0 and reloading (`rmx mod status`: the session's newest request 0.93.0); a reload that registers the tool before its handler, or a subagent call routed to the old instance, would read this way; introduced: unknown
- **Fix:** open: reproduce first (a subagent tool call during a mod reload after a fast-forward); if it never recurs, withdraw (L577)
- **Status:** open
- **Tags:** mod, tools, reload, subagent
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

### bug-659 {#bug-659}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** the lead, 2026-12-07, answering the user's question whether the call graph is in the concept graph: `rmx context daemon_status` lists `tests/test_mcp_write.py::_root` and `tests/sandbox_site/rmx_sandbox.py::read_pid` under CALLS (same-named functions in other files); on a copy of the live store's read snapshot `called_by` holds 85,894 edges against 29,473 `calls`, and 1,225 of the 5,539 called concepts are defined by more than one entity (`_root` 8, `__init__` 61)
- **Files:** `6eed8fd6:src/refmatrix/ingest.py:1165` (`_ingest_tldr`) "link_plan.append(("calls", to_func, (from_file, from_func)))"; `6eed8fd6:src/refmatrix/store.py:5032` (`Store.derive_called_by`) "AND def_callee.concept_id = calls.concept_id"; `6eed8fd6:src/refmatrix/ingest.py:934` (`_ingest_tldr_metadata`) "unit_links.append(("calls", callee, qname))"; pattern: /\("calls", [a-z_]+, / (6 at 6eed8fd6)
- **Root cause:** a call edge links the caller entity to a concept named by the callee's bare function name: `_ingest_tldr` drops the `to_file` tldr gives on every edge, and the metadata and semantic passes have only the bare name; `derive_called_by` then joins that concept to every entity that `defines` it, so one call to a `_root` becomes a `called_by` on all 8, and `rmx context` and PageRank (which counts every typed edge but `mentions`) read the fan-out as real calls. Sibling of bug-327 by mechanism (functions keyed by bare name). Introduced by 48b1f088 (bare-name `calls`, 2026-04-26; the tldr link plan's current text 213ccac8) and 4eb62a12 (`derive_called_by`, 2026-06-11)
- **Fix:** open: link a call to the entity tldr names (`to_file`, `to_func`), not to the bare name; `derive_called_by` emits an edge only where the call's target resolves to one entity and counts the ambiguous ones it leaves; the pattern's other sites take the same rule; `rmx reingest --force` re-derives the stores. Test: two `_root` in two files and one call, through `rmx context`: CALLS and CALLED BY name only the called one. **The call-graph scope work is logged with this fix** (the user, 2026-12-07; L586, L587): the resolved graph is what recall walks, scoped as one hop from the enclosing function of a read or edited line (or a function the prompt names); resolved edges only; at most k neighbours, `tests/` callers last; the same partition; `_CALLEE_BLOCKLIST` excluded; no walk through a node over the degree threshold (`_store` 260 callers, `_root` 254), which stays a seed or a hit when named; the expansion adds query terms, not output. The resolution lands first; the scoped walk and its thresholds are set by POP row 7's measurement (recall with and without it on the same turns)
- **Status:** open
- **Tags:** call-graph, tldr, derive, name-collision, context, pagerank, recall, supernode
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-660 {#bug-660}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** window 1's review (the lead, 2026-12-07, [[window1-review-2026-12-07#asks]]): `dev-rmx-live-store` asked on 2 commands that set a throwaway root and `cd` into it (`H=$(mktemp -d /private/tmp/...); ... HOME=$H RMX_HOME=$H/.refmatrix ... cd $P`; `REFMATRIX_ROOT=$D/.refmatrix ... cd $D`); the user approved both
- **Files:** `d71dd5f4:.claude/triggers/dev-rmx-live-store.md:44` (`dev-rmx-live-store`) "prefilter: 'venv-eval/bin/rmx' ⏎ where: store"
- **Root cause:** `where: store` resolves the store from the cwd and treats an unresolved `cd $VAR` as the live store (L360), and reads no root the command itself sets (`HOME`, `RMX_HOME`, `REFMATRIX_ROOT` assigned in the command); introduced: unknown
- **Fix:** chg-w1 (A1 on L591). Root cause corrected: neither over-block came from `HOME` / `RMX_HOME`, which are never a store root (rmx opens the cwd's project store first, so a scratch `HOME` in the dev tree still meets the live store). build-h1c2's dev rmx sat in a function body defined before `cd $P` and was judged at the definition (`shell_calls.calls` now gives a body call the `sites` of each later call of its function; `instructions._site_views`); fix-0920b's `D=$(mktemp …) && for a in x; do (cd $D …)` lost `D` at the `for` header's `;` (`new_list` no longer ends a list inside an open loop, group, `if` or `case`). An unresolved target whose leading `$NAME` the line binds ONLY to temp-root paths is scratch (`shell_calls.line_bindings`, `instructions._scratch_text`); accepted under-matches, named in `dev-rmx-live-store`'s comment: a sourced file or the inherited environment rebinding the name, and a `..` held in a variable of the path's rest
- **Status:** open
- **Tags:** window-1, over-block, where-store, scope
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `tests/test_instruction_units.py::test_scratch_store_under_a_temp_root[narrowed]`, `test_first_denies_fire_and_pass[dev-rmx-live-store]`

### bug-661 {#bug-661}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** window 1's review ([[window1-review-2026-12-07#asks]]): `deploy-from-master` asked on 4 deploys of `master` commits: `git -C ~/refmatrix merge --ff-only <sha>` (c3e00d42, 47119223, ed83e448) and `pull --ff-only origin refs/tags/rmx--v0.93.0`; the user approved all 4
- **Files:** `d71dd5f4:.claude/triggers/deploy-from-master.md:25` (`deploy-from-master`) "where: 'path:~/refmatrix'"
- **Root cause:** the exception admits only the literal `pull --ff-only origin master`; a fast-forward to a sha or a tag that is on `master` is the same deploy and asks; introduced: unknown
- **Fix:** chg-w1 (A1 on L591): the new `when:` state `ref-off-branch: {branch: master}` (`instructions._ff_to_branch`) admits `merge --ff-only <ref>` and `pull --ff-only origin <ref>` (`-q` / `--quiet` beside it, one ref) when `<ref>` is an ancestor of `master` in the deploy tree's LOCAL origin, asked there because a `fetch && merge --ff-only <sha>` has not fetched the sha at PreToolUse; a merge's ref the deploy tree resolves (`origin/master`) is read there first. A ref no bounded git call reads, a ref off master, another flag or verb, a `$` ref and a non-local origin keep asking. Note: window 1's right fire `cd330a51` (from `rel-0904`) is on `master` today, so the replay admits it now; the off-master case is the test's `rel-x` commit
- **Status:** open
- **Tags:** window-1, over-block, deploy
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `tests/test_instruction_units.py::test_deploy_fast_forward_to_master`

### bug-662 {#bug-662}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** window 1's review ([[window1-review-2026-12-07#asks]]): `add-all-shared-tree` asked on `git add .`/`-A` in throwaway repos reached by `cd $VAR` (a scratchpad probe repo; `$SP/repos/foreign`) and in an agent's own littlebig clone (green-1m); the user approved all 3
- **Files:** `d71dd5f4:.claude/triggers/add-all-shared-tree.md:25` (`add-all-shared-tree`) "where: store"
- **Root cause:** sibling of bug-660 by mechanism: `where: store` holds on an unresolved `cd` (L360), so a temp-root sandbox P11 means to pass asks when its path is in a variable, and an agent clone (no store, not the shared tree) asks too; introduced: unknown
- **Fix:** chg-w1 (A1 on L591): bug-660's resolver (function bodies at their call sites, the temp-root binding rule); bsd-0902's `R=$S/f1probe-$1` (bound in a function body) and green-1m's `M=<tmp>` (an `&&` list, then a newline; `$M/$name`) are scratch by every binding, perf-tuner's `SP=<tmp>; . $SP/envrc` by the accepted `source` under-match. green-1m did not fire on its clone: an agent's clone has no store, so it is no store tree already (a fixture, no code)
- **Status:** open
- **Tags:** window-1, over-block, where-store, shared-tree
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `tests/test_instruction_units.py::test_scratch_store_under_a_temp_root[narrowed]`, `test_first_denies_fire_and_pass[add-all-shared-tree]`

### bug-663 {#bug-663}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** window 1's review ([[window1-review-2026-12-07#asks]]): `test-output-to-file` asked on 4 pytest runs in another repo (`cd /Volumes/littlebig/llm-tldr-alias-fix && .venv/bin/python -m pytest ...`); the user approved all 4
- **Files:** `d71dd5f4:src/refmatrix/templates/practices/tdd/triggers/test-output-to-file.md:43` (`test-output-to-file`) "prefilter: 'pytest'"
- **Root cause:** the unit has no `where:`: a project's practice fires on a command run in any repo the session `cd`s into; introduced: unknown
- **Fix:** chg-w1 (A1 on L591): `test-output-to-file` 1.1.0 binds `where: project` (`instructions._in_project`): the run's directory is in a git work tree with `.claude/rmx-instructions.json` at its top (the project, or an agent's clone, which tracks it); stat-only. Another repo and a `mktemp` sandbox pass; an unresolved `cd` holds (`_where_at`). Changed judgment: bsd-0900's planted probe ran in a `mktemp` dir, so it no longer asks here (it still fires `no-skipped-groups`)
- **Status:** open
- **Tags:** window-1, over-block, scope, tdd
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `tests/test_instruction_units.py::test_first_denies_fire_and_pass[test-output-to-file]`, the unit's fixtures

### bug-664 {#bug-664}

- **Opened:** 2026-12-08
- **Release:** -
- **Symptom:** fix-cc-m (2026-12-08, re-merge of fix-cc, its summary `#a1-remerge`): `scripts/check-generated.sh` run in a littlebig clone (no `.refmatrix/`) checked `~/.claude/settings.json` instead of the clone's config: its `install-hooks --check` leg resolved the global store; the agent had to re-run it under a throwaway HOME with `REFMATRIX_ROOT` set for one process
- **Files:** `869c54ae:scripts/check-generated.sh:30` (`<module>`) "PYTHONPATH=\"$ROOT/src\" \"$PY\" -m refmatrix.cli install-hooks --check || rc=1"
- **Root cause:** `cli._root` falls back to the global store when the cwd has no `.refmatrix/`, and the script passes no root, so in a clone the check judges the user's global settings and can pass or fail on the wrong config; sibling of bug-395 by mechanism (a clone has no store mapping); introduced: unknown
- **Fix:** open: the script passes its own `$ROOT` to the check (a root or project flag), never the cwd's fallback; test: run it from a clone fixture with no `.refmatrix/` and assert it reads the clone's settings
- **Status:** open
- **Tags:** check-generated, clone, root-resolution
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

## Archived rows {#archived}

Fixed and closed bugs, whole, in [[finished-bugs#rows]]. One line each here, so a commit that names one still finds its row (R158) and its fix sha (R162). {#archived-body}

rel: catalogs -> [[finished-bugs]]

| ID | Status | Fix | Release |
|----|----|----|----|
| bug-001 | fixed | - | ~0.66.0 |
| bug-002 | fixed | - | ~0.66.0 |
| bug-003 | fixed | - | ~0.66.0 |
| bug-004 | fixed | - | ~0.66.0 |
| bug-005 | fixed | - | ~0.66.0 |
| bug-006 | fixed | - | ~0.66.0 |
| bug-007 | fixed | - | ~0.66.0 |
| bug-008 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-009 | fixed | - | ~0.66.0 |
| bug-010 | fixed | - | ~0.66.0 |
| bug-011 | fixed | - | ~0.71.0 |
| bug-012 | fixed | - | ~0.71.0 |
| bug-013 | fixed | - | ~0.71.0 |
| bug-014 | fixed | - | ~0.71.0 |
| bug-015 | closed: remedied | - | - |
| bug-016 | fixed | - | ~0.71.0 |
| bug-017 | fixed | - | ~0.71.0 |
| bug-018 | fixed | - | ~0.71.0 |
| bug-019 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-020 | fixed | - | ~0.71.0 |
| bug-021 | fixed | - | ~0.71.0 |
| bug-022 | fixed | - | ~0.71.0 |
| bug-023 | fixed | - | ~0.71.0 |
| bug-024 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-025 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-026 | fixed | - | ~0.71.0 |
| bug-027 | fixed | - | ~0.71.0 |
| bug-028 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-029 | fixed 2026-09-15 | - | ~0.71.0 |
| bug-030 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-031 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-032 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-033 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-034 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-035 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-036 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-037 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-038 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-039 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-040 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-041 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-042 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-043 | fixed 2026-09-16 | - | ~0.71.0 |
| bug-044 | fixed 2026-09-16 | - | ~0.72.3 |
| bug-045 | closed: duplicate of bug-398 (L420 triage 2026-12-01) | - | - |
| bug-046 | fixed 2026-09-16 | - | ~0.72.3 |
| bug-047 | fixed 2026-09-16 | - | ~0.72.3 |
| bug-048 | fixed 2026-09-16 | - | ~0.72.3 |
| bug-049 | fixed 2026-09-17 | - | ~0.72.3 |
| bug-050 | fixed 2026-09-20 | - | ~0.72.4 |
| bug-051 | fixed 2026-09-20 | - | ~0.72.4 |
| bug-052 | fixed 2026-09-20 | - | ~0.72.4 |
| bug-053 | fixed 2026-09-20 | - | ~0.72.4 |
| bug-054 | fixed 2026-09-20 | - | ~0.72.4 |
| bug-056 | fixed 2026-09-20 (0.72.6) — `rmx partition audit` + `rmx partition drop` shipped; 6 orphan registrations dropped, 143MB of orphan vectors removed, global store dumped to memory-only, orderly embedded (4828). 5 of 8 stores canonical. RESIDUE: 3 stores read missing-sessions and cannot fix it — no transcripts exist; see `partition-layout-survey#missing-sessions-severity` | - | ~0.72.4 |
| bug-057 | fixed 2026-09-20 | - | ~0.72.4 |
| bug-058 | fixed 2026-10-01 | - | ~0.73.0 |
| bug-059 | fixed 2026-10-01 | - | ~0.73.0 |
| bug-060 | fixed 2026-10-01 | - | ~0.73.0 |
| bug-061 | fixed 2026-10-01 | - | ~0.73.0 |
| bug-062 | fixed | - | ~0.74.0 |
| bug-063 | fixed | - | ~0.74.0 |
| bug-064 | fixed | - | ~0.74.0 |
| bug-065 | fixed | - | ~0.74.0 |
| bug-066 | fixed | - | ~0.74.0 |
| bug-067 | fixed | - | ~0.74.0 |
| bug-068 | fixed | `8a65aa2` | unreleased |
| bug-069 | fixed | - | ~0.74.0 |
| bug-070 | fixed | - | ~0.74.0 |
| bug-071 | fixed | - | ~0.74.0 |
| bug-072 | fixed | - | ~0.74.0 |
| bug-073 | fixed (bsd-r1-remedy, unmerged) | - | ~0.74.0 |
| bug-074 | fixed (bsd-r1-remedy, unmerged) | - | ~0.74.0 |
| bug-076 | fixed (bsd-r1-remedy, unmerged) | - | ~0.74.0 |
| bug-077 | fixed (bsd-r1-remedy, unmerged) | - | ~0.74.0 |
| bug-078 | fixed (bsd-r1-remedy, unmerged) | - | ~0.74.0 |
| bug-079 | fixed (bsd-r1-remedy, unmerged) | - | ~0.74.0 |
| bug-080 | fixed (bsd-r1-remedy, unmerged) | - | ~0.76.1 |
| bug-081 | closed: duplicate of bug-167 (L420 triage 2026-12-01) | - | - |
| bug-082 | fixed (bsd-r1-remedy, unmerged) | - | ~0.76.1 |
| bug-083 | fixed (bsd-r1-remedy, unmerged) | - | ~0.76.1 |
| bug-084 | fixed (bsd-r1-remedy, unmerged) | - | ~0.76.1 |
| bug-085 | closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: store.py _drop_lance_for_purge_batch) | - | - |
| bug-087 | fixed (`43e0fa5`; L420 triage 2026-12-01: 43e0fa5, f39ec41 models_local.enforce_offline) | `43e0fa5` | - |
| bug-088 | closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: tests/conftest.py:62-75 task 23.0 sandbox) | - | post-mod |
| bug-089 | closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: cli/vectors_cmds.py:293-302) | - | - |
| bug-090 | fixed (deployed 0.76.2) | `fbb7134` | 0.77.0 |
| bug-091 | closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: tests/test_watch.py polls to deadline) | - | - |
| bug-092 | fixed | - | ~0.76.1 |
| bug-093 | fixed (deployed 0.76.3); between-file yield + op-start log open | `88705fe` | 0.76.3 |
| bug-094 | fixed (r10 remedy, undeployed) | - | ~0.76.1 |
| bug-095 | fixed (r12 remedy 4fb5000, undeployed) | - | ~0.76.1 |
| bug-098 | fixed (0.77.1), repaired, confirmed | - | ~0.77.1 |
| bug-101 | closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: same sandbox as bug-088) | - | - |
| bug-105 | fixed | - | ~0.78.0 |
| bug-108 | fixed | - | ~0.78.0 |
| bug-109 | fixed | - | ~0.78.0 |
| bug-110 | fixed | - | ~0.78.0 |
| bug-111 | fixed | - | ~0.78.0 |
| bug-112 | fixed (0.79.0) | - | ~0.78.2 |
| bug-113 | fixed (0.79.0) | - | ~0.78.2 |
| bug-114 | fixed | - | ~0.78.0 |
| bug-115 | fixed (0.78.2) | - | ~0.78.2 |
| bug-116 | fixed (0.78.2) | - | ~0.78.2 |
| bug-117 | fixed (0.78.3) | - | ~0.78.2 |
| bug-118 | fixed (0.79.0) | - | ~0.78.2 |
| bug-122 | fixed (0.79.0) | - | ~0.78.2 |
| bug-125 | withdrawn: never reproduced; reopen if a host or slot whose HOME resolves through a symlink misses a `~/.claude/projects/<slug>/` root (L577, 6b-withdraw-pass) | - | - |
| bug-126 | fixed (pending merge) | `7ba1dd4` | 0.80.0 |
| bug-127 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open | `b0d5eabf` | 0.85.0 |
| bug-128 | fixed (0.79.0) | - | ~0.78.2 |
| bug-129 | fixed (pending merge to master as 0.79.0; one MEH open) | - | ~0.79.0 |
| bug-130 | closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: test_catalog_measure.py:336; load cause bug-270) | - | - |
| bug-131 | fixed (43f1d0c) | - | ~0.80.0 |
| bug-132 | fixed (43f1d0c) | - | ~0.80.0 |
| bug-133 | fixed (43f1d0c, 5e58139) | - | ~0.80.0 |
| bug-134 | fixed | - | ~0.80.0 |
| bug-135 | fixed (1919764; detector restored by the #r10-amend commit) | - | ~0.80.0 |
| bug-137 | fixed (ae7713d) | - | ~0.80.0 |
| bug-139 | fixed (8e01d11) | - | ~0.80.2 |
| bug-140 | fixed (8e01d11) | - | ~0.80.2 |
| bug-141 | fixed (8e01d11) | - | ~0.80.2 |
| bug-142 | fixed (1085cf6) | - | ~0.80.2 |
| bug-143 | fixed (1085cf6) | - | ~0.80.2 |
| bug-144 | fixed (1085cf6) | - | ~0.80.2 |
| bug-145 | fixed (08c63cd) | - | ~0.80.2 |
| bug-146 | fixed (08c63cd) | - | ~0.80.2 |
| bug-147 | fixed (08c63cd) | - | ~0.80.2 |
| bug-148 | fixed (c7285a5) | - | ~0.80.2 |
| bug-149 | fixed (7995a1a) | - | ~0.80.2 |
| bug-150 | fixed (7995a1a) | - | ~0.80.2 |
| bug-151 | withdrawn: no live consequence; reopen if `curator scan` files candidates (a hook, the gmd-curator agent, or a user runs it) (L577, 6b-withdraw-pass) | - | - |
| bug-152 | withdrawn: cosmetic; reopen if a non-pending candidate is rejected (L577, 6b-withdraw-pass) | - | - |
| bug-153 | withdrawn: no live consequence; reopen if a store gains a memory partition other than its store name, or an accepted memory is missing from `rmx memory` reads (L577, 6b-withdraw-pass) | - | - |
| bug-154 | withdrawn: no live consequence; reopen if as bug-151 (L577, 6b-withdraw-pass) | - | - |
| bug-155 | fixed a0c7560 (T0.1', 29.4 stage 1; ships in the next major release (0.N.0), full-suite gate) | `988e96d` | 0.83.0 |
| bug-156 | fixed (ac6-fixture merge) | `9b2c4ac` | 0.82.0 |
| bug-157 | fixed (cae4373) | - | ~0.80.2 |
| bug-158 | fixed (68df326) | - | ~0.80.2 |
| bug-159 | fixed (7e20c4a) | - | ~0.80.2 |
| bug-160 | fixed (7e20c4a) | - | ~0.80.2 |
| bug-161 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: Seen 1, cause never found; hub _handle already has settimeout) | - | - |
| bug-162 | fixed (2ade58b, deployed 0.80.2 `d624344`; hub plist Standard, rerank worker PRI 20, cliquedb scan-prompt 0.57 s no skip) | `d624344` | 0.80.3 |
| bug-163 | fixed (2ade58b, deployed 0.80.2 `d624344`; refmatrix hooks regenerated `70ae0b5`; other projects pending) | `d624344` | 0.80.3 |
| bug-164 | fixed (`16ace001`; L420 triage 2026-12-01: 16ace001 25.1 --pack byte budget) | `16ace001` | - |
| bug-166 | closed: duplicate of bug-104 (L420 triage 2026-12-01) | - | - |
| bug-168 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: recurring | `b0d5eabf` | 0.85.0 |
| bug-170 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: recurring | `b0d5eabf` | 0.85.0 |
| bug-171 | fixed (4643541; r3 e60033e: a process that fell back to a private worker re-adopts the hub once it answers, through the daemon's own re-probe `recall.reprobe_shared_client`, and the rebuild notice reaches stderr at WARNING) | - | ~0.80.2 |
| bug-172 | fixed (uncommitted in target repos) | - | ~0.80.2 |
| bug-173 | fixed (`d093f65`, branch task-3.7-verb-it-backlog; pending merge) | `d093f65` | 0.81.0 |
| bug-174 | closed: duplicate of bug-167 (L420 triage 2026-12-01) | - | - |
| bug-176 | fixed (branch fix-daemon-qos, deploy pending) | - | ~0.80.3 |
| bug-177 | fixed (`f76db480`; L420 triage 2026-12-01: f76db480 hook_writes queue) | `f76db480` | - |
| bug-178 | fixed 76ec748 (merge of fix-bug178-bulk-write: eeda2a1 + r2 96873e3; ch-bsd r2 closed; released 0.81.1) | - | ~0.80.3 |
| bug-179 | fixed aea4098 (merge; branch fix 44c6196, upstream gmd efb514a after viascope 0b443ef69; released 0.81.2) | - | ~0.80.3 |
| bug-181 | fixed (`16ace001`; L420 triage 2026-12-01: 16ace001 mcp.py VerbUnknownProjectError) | `16ace001` | - |
| bug-183 | fixed 2026-11-09 (user-level config, not in this repo): the user chose to wire it. Registered in `~/.claude/settings.json` PostToolUse `Write\|Edit\|MultiEdit`; the hook was also fixed: warn mode now reaches the MODEL via `additionalContext` (exit 1 had shown findings to the user only) and a lint that fails to run is reported, not read as clean (`\|\| true` + `grep error:` passed a traceback). MEMORY-RULES `#validation` updated. Verified: a live Write of a memory file with a dangling local link surfaced the lint error to the agent. Backups `*.bak-bug183-20261109-192325` | - | ~0.80.3 |
| bug-184 | fixed 37c487f (readiness wait + monotonic deadlines; ch-bsd r7 full suite at dae0f9e: 2 failed = bug-155/156 by error text, 3762 passed, zero AC-11 retries; merged to master with task 3.7) — previously REOPENED by ch-bsd r6 #b-1 (`workflow/bullshit/2026-11-09-1058-task-3.7-remedy-r5-e285c1c.md`, 2026-11-09): the 9b664c6 "fix" was claimed from a narrower run than the gate; the full suite at e285c1c failed 4 AC-11 setups (ac11a, ac11b code symbol, ac11d, ac11f) with every attempt `skipped_budget` (`bsd-r6-full-suite.log`). Measured mechanism (replaces "under suite load"): a sandbox has no hub (`RMX_HUB_MODELS=0`), so every fresh `SandboxDaemon` cold-loads PRIVATE embed (~7.4-7.9 s idle) and rerank (~4.7-5.5 s) workers, and a recall issued before they are warm misses the 5 s budget deterministically, load or no load (`bsd-r6-probe-recall-latency.log`); 3 attempts cover that window only while it is under 15 s. r6 test fix (ch-test-engineer): `SandboxDaemon.wait_models_warm` waits for the warmup thread's terminal `rmxd.log` lines (`embedder warm in` / `reranker warm in`, read from the launch's own offset; no daemon op reports warmth: `ping`'s `workers` says `private` once the client object exists, before its model loads), and `_prompt_recall_delivering(..., daemons=)` waits on both sandbox daemons before retrying the hook to a 60 s deadline (warns per retry; SETUP error listing every attempt). Same hook-budget family as bug-182 (scan-prompt 5 s overrun); the recall hook's latency policy is owned by task-25.1-recall-hook-byte-budget (d10: hook modes stay hub-only, a 6-33 s spawn cannot fit 5 s) -- the sandbox is that situation made deterministic. Orchestrator flips this to fixed only after a FULL suite whose only failures are bug-155 and bug-156 | - | ~0.80.3 |
| bug-187 | fixed 37c487f | - | ~0.80.3 |
| bug-188 | withdrawn: never reproduced; reopen if a float env knob's bad value crashes a command at import or is silently ignored (L577, 6b-withdraw-pass) | - | - |
| bug-189 | withdrawn: no live consequence; reopen if the cold-streak reset logic is edited, or a hub re-arms at 1200 s after a refused probe (L577, 6b-withdraw-pass) | - | - |
| bug-190 | fixed: test-side (L164); merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281) | `c42a2b04` | 0.85.0 |
| bug-191 | fixed (wave0-spec-reviews merge) | - | ~0.87.0 |
| bug-192 | fixed 9b2c4ac (merge of task 26.1; ships with the next release, after the 26.1 follow-up that also stops the false "dropped N entries whose file is gone" line the first post-fix render prints) | - | ~0.80.3 |
| bug-193 | fixed `25af9ca` (precedence; ch-bsd 26.1 r4 GO); restore half open as bug-195 | `25af9ca` | 0.82.0 |
| bug-195 | fixed `102524d` | `102524d` | 0.82.0 |
| bug-196 | fixed (T0.8, merged at this commit; ships in R1 with 29.4's release point) | - | ~0.87.0 |
| bug-197 | fixed (task-bug197-198 merge; ch-bsd r1 GO) | - | ~0.82.0 |
| bug-198 | fixed (task-bug197-198 merge; ch-bsd r1 GO) | - | ~0.82.0 |
| bug-199 | fixed (merges `6c2abb2` r1 + `54e4f70` r2 remedy; ch-bsd r2 MEH-only GO: a drop keeps a hand edit, a restore replaces it and says so, an index-write failure rolls the sidecar back, an old-path restore reaches the moved line). Follow-up r2 #m-1-r2: the rollback-also-fails branch is proven by one hand run only (`bug199-r2-double-failure.log`). Live re-run done at the 0.82.0 deploy: dropped 11 derived, restored 9 curated (texts from the 2026-11-10 hand repair), after a write 0 `…` values, 9/9 restores intact, a second dry-run "nothing to repair" (backup `~/.refmatrix/backups/memory-hooks/…-20261111T121747…`); re-counted after a 0.82.0 save-state (2026-11-11): 0 `…` of 369, 9/9 restores intact, MEMORY.md in sync | `6c2abb2` | 0.82.0 |
| bug-200 | fixed (merge `6c2abb2`; ch-bsd r1 GO; m-2's cited lines 160-176 now hold a pointer to `tests/test_bug200_brief_compile_real_daemon.py`) | `6c2abb2` | 0.82.0 |
| bug-202 | fixed (merge `05164ce`, 26.2 ch-bsd r3 GO); ch-bsd 26.2 r2 [[bsd-task-26.2-r2-remedy-9204814#m2-2]]: a SECOND, fleet-wide route — PostToolUse enqueues an edited memory file in ANY project and the Stop `rmx sync --flush-queue --async` purges its anchors once the bridge has run. Measured on a copy of refmatrix's snapshot: 2 of 349 bridged memories lost ALL anchors (`guardrail-coordinator-lane-dispatch`, `guardrail-two-writers-one-logical-db`), ~10 some. The 0.82.0 deploy stops new loss; restoring those needs a forced re-bridge (26.5 AC-5's force input) | `05164ce` | 0.82.0 |
| bug-204 | fixed (merge `05164ce`, 26.2 ch-bsd r3 GO) | `05164ce` | 0.82.0 |
| bug-205 | fixed (merge `05164ce`, 26.2 ch-bsd r3 GO) | `05164ce` | 0.82.0 |
| bug-206 | fixed (`8d089cef`; L420 triage 2026-12-01: 31.1 R6 8d089cef, 1c73434b) | `8d089cef` | - |
| bug-207 | withdrawn: no live consequence; reopen if a long-lived process (MCP server, hub, daemon) runs the in-process `sync` branch, or a daemon start times out after `rmx sync` in one process (L577, 6b-withdraw-pass) | - | - |
| bug-208 | fixed (`168be0db`, fix-208, merged 2026-12-07). Spec issue ruled by the lead: AC-208 (e)'s "stdout is empty" cannot hold, since PreCompact prints its summary instruction on stdout even when the save fails (R1/AC-4); the test asserts stdout carries no failure text and names the last good save-state. | `168be0db` | - |
| bug-209 | **fixed** 2026-11-25 (I1.b1 merged `bf29ded2`: `--check` diffs every refmatrix-marked `.git/hooks/*` and fails on drift or an unknown marked hook; GREEN `2f392131`, fold `9c7394dd`) — was: recurring — seen again 2026-11-11 by ch-bsd bug-212 r1 #s-2: the 0.82.0 fleet re-install (driven from the hub registry) MISSED atlftpd and bdep/thiquet, which still run the pre-26.2 silent bodies (`[ -d … ]` gate, `>/dev/null 2>&1 \|\| true`); nothing could tell. 0.83.0 must land this (`--check` diffs every refmatrix-marked `.git/hooks/<name>`), find fleet repos by the installed hook marker rather than `rmx hub status`, and byte-compare after install | `bf29ded2` | 0.87.0 |
| bug-211 | fixed (0.82.0 release prep) | - | ~0.82.0 |
| bug-212 | fixed — merged to master `cc061f4` (2026-11-14), ships in 0.83.0: worktree hooks no longer crash; no in-process read-write open of a git-tracked catalog (store-level check in `_store_rw`, compact, migrate-to-duckdb aimed at dst, `verbs.local_write`; resource-keyed census with copy family); save-state promote/bridge failures are one verb error (CLI exit 1, MCP isError carrying the result); a bridge deferred behind a running ingest job is a typed `sync.deferred` warning; change-subject is store-first; init / partition drop refuse under a busy daemon; `timeout=10` on `sync.changed_since`. Rulings L72, L82, L95, L98, L102; ch-bsd r1-r7. Follow-up bug-232 | `cc061f4` | 0.83.0 |
| bug-214 | fixed on the checked-out branches (user decision 2026-11-13: untrack + ignore): cliquet `74bea2d` (gmd-conformance-sweep), atldb `e9a3289` (cycle_query_5.0), prep_prolific `88c683e` (gmd-conformance-sweep) — `.gitignore` gains `.refmatrix/`, `git rm -r --cached`, files kept on disk, 0 tracked after. Still tracked on unmerged branches until they merge: cliquet `main` + `fix-hooks-path`, atldb `fix-hooks-path`, prep_prolific `master` + `fix-hooks-path`. Not pushed (user pushes). History keeps the old blobs (STM rings, query/facts logs) | `74bea2d` | unreleased |
| bug-215 | closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: conftest allowed_skips by hooks.installed_root) | - | - |
| bug-216 | fixed in code — merged to master `7aed8df` (2026-11-14), ships in 0.83.0; R4 ignore edit applied to the live store before the merge (backup `~/.refmatrix/backups/refmatrix_ignore.refmatrix.20261114-085623`); the forced `rmx reingest --force --no-sessions` (R4) runs after the 0.83.0 deploy; spec rev 2 R6-R8 included; bsd-216 r1-r6 + diff check; rulings L81, L86, L94, L97, L99, L101, L103 | `7aed8df` | 0.83.0 |
| bug-217 | fixed `0818327` (2026-11-13, user: gate must run clean): the 21.5 task branch (docs only) merged to master; `./scripts/lint-gmd.sh` exit 0, 0 errors | `0818327` | 0.83.0 |
| bug-224 | closed: shell-hook transport that the mod replaces (plan-24) (L420 triage 2026-12-01: memory recall --pack hook mode; mod calls verb) | `8e8e307` | - |
| bug-225 | fixed — merged to master `3e37fb3` (2026-11-14), ships in 0.83.0 | `3e37fb3` | 0.83.0 |
| bug-227 | fixed — merged with bug-216 `7aed8df` (2026-11-14), ships in 0.83.0: memory_content, entity_links, linkage_evidence, pending_refs and fragments follow remap_a/remap_b (remap_a chained through fresh_b); shared fragment rows OR B's remapped bits; every id whose owner changed loses its Lance row in one batched delete per table and is re-queued; lance-unavailable is counted and loud on merge and purge | `7aed8df` | 0.83.0 |
| bug-228 | fixed: test-side replacement, confirm trials pass (T0.3 `#ac-3-1`); merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281) | `c42a2b04` | 0.85.0 |
| bug-229 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open | `b0d5eabf` | 0.85.0 |
| bug-230 | fixed — merged to master (2026-11-14): `assert_gate_ran_clean` requires exit 0; the sandbox allows only a provably read-only open of this checkout's `.refmatrix/.refmatrix_ignore` (a symlinked spec gets no allow; O_RDONLY with CREAT/TRUNC/EXCL denied). Dev tree 139 passed, no teardown violation. ch-bsd r1 MEH-only GO, M1/M2 fixed | - | ~0.83.0 |
| bug-231 | fixed: class-A replacement under HANG_GUARD_S, confirm trials pass after bug-269; merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281) | `c42a2b04` | 0.85.0 |
| bug-232 | withdrawn: cosmetic; reopen if a user follows the printed remedy and loops or loses work (L577, 6b-withdraw-pass) | - | post-mod |
| bug-235 | withdrawn: no live consequence; reopen if a saved PQL `Count()` query is run through the verb (L577, 6b-withdraw-pass) | - | - |
| bug-238 | withdrawn: no live consequence; reopen if PQL gets a caller (CLI, verb or mod tool) (L577, 6b-withdraw-pass) | - | - |
| bug-239 | closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: README.md:521 dated current count) | - | - |
| bug-240 | fixed b11e5e5 (0.84.0, deployed 2026-11-15) | - | ~0.83.0 |
| bug-241 | fixed b11e5e5 (0.84.0). AC-6 recount 2026-11-15 after deploy + `rmx reingest --force --no-sessions` (`workflow/review-output/recount-0.84.0-refmatrix.log`): target_unresolved `claude` 234 → 0, `project-profile` 38 → 0; misbound 928 → 0; landed 2,685 → 4,187 of 4,232; stale 807 → 8. The 37 still unresolved are bug-251 | - | ~0.83.0 |
| bug-242 | fixed e7f1c8e; guard landed `dec72c34` (task 31.3) | `dec72c34` | 0.88.0 |
| bug-244 | fixed (`b667a6df`; L420 triage 2026-12-01: 31.1 b667a6df, e692cb81) | `b667a6df` | - |
| bug-245 | fixed bba7313 (on master via b11e5e5; 0.84.0) | `bba7313` | 0.83.1 |
| bug-249 | fixed b11e5e5 (0.84.0; repo-scope lint test green in the 0.84.0 gate) | `2f533ef` | 0.83.1 |
| bug-250 | withdrawn: no live consequence; reopen if a verb or daemon-op ingest of a missing path reports success, or purges rows (L577, 6b-withdraw-pass) | - | post-mod |
| bug-252 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: one 0.84.0 timing, cause not measured) | - | - |
| bug-253 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open | `b0d5eabf` | 0.85.0 |
| bug-254 | fixed a0c7560 (T0.1', 29.4 stage 1; ships in the next major release (0.N.0), full-suite gate) | - | ~0.85.0 |
| bug-255 | fixed (`b667a6df`; L420 triage 2026-12-01: 31.1 b667a6df, e692cb81) | `b667a6df` | - |
| bug-256 | fixed (`c3e04d39`; L420 triage 2026-12-01: c3e04d39 (31.5 GREEN release A); scan.py composite_error said and counted) | `c3e04d39` | - |
| bug-257 | closed: duplicate of bug-221 (L136); built by 31.6 as bug-185 R10's rule | - | - |
| bug-264 | fixed (`8d089cef`; L420 triage 2026-12-01: 31.1 R6 8d089cef) | `8d089cef` | - |
| bug-267 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open → scheduled: T0.2 (29.4 stage 2) | `b0d5eabf` | 0.85.0 |
| bug-268 | fixed: `83125cc` (every reader; L178), merged `655fad9f`; remainder logged as bug-285. History: scheduled plan-31 31.5. Release A at `51bbdfb` fixed the phase read only (`phase_fields_checked`, `focus_graph_problem`, `stm_error` on the record); bsd-315 r1 S4: `Stm.snapshot_pre_prompt` (`stm.py:1344`), `_ingest_into_graph` (`:1451`, the focus hook: the corruption is sticky), `focus_graph` (`:1560`), `pin` (`:1566`) still raise on `[]`. red-315 (L178 RED, 2026-11-15) adds a sixth shape: a non-finite turn (`{"turn": Infinity}`, accepted by `json.loads`) passes `focus_graph_problem` and `phase_fields` raises `OverflowError: cannot convert float infinity to integer` (scan-prompt and both recall routes exit 1); kept in the fold. Fold (L178): `_load_graph` treats a wrong shape as corrupt for every reader | `83125cc` | 0.85.0 |
| bug-269 | fixed: `e8277d4` (L161) + the L177 fold; merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281) | `e8277d4` | 0.85.0 |
| bug-270 | fixed (`350fdfd8`; L420 triage 2026-12-01: 350fdfd8) | `350fdfd8` | - |
| bug-271 | fixed (dev master, not deployed) | - | ~0.85.0 |
| bug-272 | fixed: the `_model_client` post-assignment recheck (both roles, L177); merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281) | `c42a2b04` | 0.85.0 |
| bug-273 | fixed (dev master) | - | ~0.85.0 |
| bug-274 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open | `b0d5eabf` | 0.85.0 |
| bug-275 | fixed (procedure; no code change) | - | ~0.85.0 |
| bug-276 | fixed: `83125cc` (green-315), merged `655fad9f`; RED nodes seen failing at `51bbdfb`, mutations killed (red-315 round 2) | `83125cc` | 0.85.0 |
| bug-277 | fixed: `83125cc` (green-315), merged `655fad9f`; RED nodes seen failing at `51bbdfb`, mutations killed (red-315 round 2) | `83125cc` | 0.85.0 |
| bug-278 | fixed: per-call `SharedWorkerClient` (L180), A2/R2 pinned (L181); merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281) | `c42a2b04` | 0.85.0 |
| bug-279 | fixed | - | ~0.85.0 |
| bug-280 | fixed (the drop's cause open; third sighting 2026-11-16 on rmxtest1, `t03-merged-master-verify`: the fix took the exit from the log, no hang) | - | ~0.85.0 |
| bug-283 | fixed | - | ~0.85.0 |
| bug-284 | fixed | - | ~0.85.0 |
| bug-285 | fixed | `d9ca8031` | 0.85.0 |
| bug-286 | withdrawn: never reproduced; reopen if a daemonless embed aborts another call's in-flight request (L577, 6b-withdraw-pass) | - | - |
| bug-287 | fixed | - | ~0.85.0 |
| bug-288 | closed: shell-hook transport that the mod replaces (plan-24) (L420 triage 2026-12-01: rmx mcp channel bridge retired (G4, 24.8)) | - | - |
| bug-290 | fixed (merged `21728dac`) | `21728dac` | 0.85.0 |
| bug-292 | fixed: red-t04 `d40e6772` (census RED at `c073a9e3` naming both roots; after: 90 passed on lane-mini), merged to master | `d40e6772` | 0.85.0 |
| bug-293 | fixed | `b8ba605a` | 0.85.0 |
| bug-294 | fixed | `8a554e08` | 0.85.0 |
| bug-295 | fixed `a0f2c72c` | `a0f2c72c` | 0.87.0 |
| bug-296 | fixed `56c0a1b5` (the 9-guard set + `test_plan4_remedy_r2.py` on the mini: 394 passed, `bug296-verify.log`) | `56c0a1b5` | 0.85.0 |
| bug-297 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: lane-gmd-sync.sh exists; named tests gone) | - | - |
| bug-299 | fixed `41b107fa` | `41b107fa` | 0.85.0 |
| bug-300 | fixed (merged `09175133`, 2026-11-24; GREEN `a5887fd8` + L209 fold `8cd15f00`; merged-master verify 968 passed) | `09175133` | 0.85.1 |
| bug-301 | fixed | - | ~0.85.0 |
| bug-302 | fixed | - | ~0.85.0 |
| bug-303 | fixed (`cc6ea811`; L420 triage 2026-12-01: cc6ea811 run.py records n_reranked and rerank warnings) | `cc6ea811` | - |
| bug-304 | fixed (29.4a fold `f639c6b2`, merged with 29.4a; bsd-294a confirm-lite CLEAN; single-condition tests `5c14d2b3`) | `f639c6b2` | 0.85.0 |
| bug-307 | fixed (C1 fold `8daaa0aa`, confirmed by bsd-cah confirm-lite; merged `641401c4`) | `8daaa0aa` | 0.85.0 |
| bug-308 | fixed (C1 fold `8daaa0aa`, confirmed by bsd-cah confirm-lite; merged `641401c4`) | `8daaa0aa` | 0.85.0 |
| bug-309 | fixed (`f76db480`; L420 triage 2026-12-01: f76db480 hook writes enqueue and return; Stop moves to mod anyway) | `f76db480` | - |
| bug-310 | closed: shell-hook transport that the mod replaces (plan-24) (L420 triage 2026-12-01: UserPromptSubmit 30 s kill; engine-resident in mod) | - | - |
| bug-311 | fixed | - | ~0.85.0 |
| bug-316 | fixed (`814b0bb7`; L420 triage 2026-12-01: 814b0bb7 _inproc_daemon closes workers (cli/__init__.py:498-513)) | `814b0bb7` | - |
| bug-318 | fixed `4ae4ecef` (parts 1-2) and `7514ba6d` (part 3, agents in flight) | `4ae4ecef` | 0.86.0 |
| bug-319 | fixed (template `ec537111`, H1.a, released 0.86.0; fleet rollout + Q71 done 2026-11-25, L246) | `ec537111` | 0.86.0 |
| bug-321 | withdrawn: never reproduced; reopen if `daemon status` says "not running" for a daemon that runs, or a pid-file read error on a fleet host (L577, 6b-withdraw-pass) | - | - |
| bug-325 | fixed `e3b7c8c7` | `e3b7c8c7` | 0.87.0 |
| bug-326 | fixed (`0443ad0c`; L420 triage 2026-12-01: 0443ad0c (U1 GREEN, D2c); hooks.py FOCUS_CAPTURE_MATCHER adds Agent, SendMessage, mcp) | `0443ad0c` | - |
| bug-328 | withdrawn: never reproduced; reopen if it fails again, or a busy predecessor is killed in production (L577, 6b-withdraw-pass) | - | - |
| bug-329 | fixed | - | ~0.87.0 |
| bug-330 | fixed (pending H1.b merge) | `9af4fd77` | 0.87.0 |
| bug-331 | fixed (pending I1.b3 merge) | `a0a9b7ff` | 0.87.0 |
| bug-332 | fixed (`c5e32461`, merged `572657a3`; reopened 2026-12-01: 15 live capture failures; the fixed temp name half was bug-474, superseded by bug-601's per-writer name) | `c5e32461` | 0.93.0 |
| bug-334 | fixed `a4419f5d` + `09470b8b` (I1.d, merge of `0cfa86d3`; L329, L335) | `a4419f5d` | 0.88.0 |
| bug-335 | fixed (`6a15082e`; L420 triage 2026-12-01: 6a15082e; "took < 8" gone from test_composition) | `6a15082e` | - |
| bug-336 | fixed (pending verification: mdworker CPU under load) | - | ~0.87.0 |
| bug-338 | fixed (`3ee63d80`; L420 triage 2026-12-01: 3ee63d80 AC-10 slug via cctree.slug_for) | `3ee63d80` | - |
| bug-339 | withdrawn: never reproduced; reopen if the test fails again in any lane (L577, 6b-withdraw-pass) | - | - |
| bug-340 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: cause not measured; live query.log drift; per-prompt hook latency) | - | - |
| bug-341 | fixed | - | ~0.87.0 |
| bug-344 | fixed dec72c34 | `dec72c34` | 0.88.0 |
| bug-345 | fixed | `5fafde1b` | 0.87.0 |
| bug-346 | withdrawn: cost > saves; reopen if an audit finds a persisted ch-bsd report with no INDEX row or `last_run.log` line again (L577, 6b-withdraw-pass) | `9ea57bc9` | - |
| bug-347 | fixed (`a2174bef`; L420 triage 2026-12-01: a2174bef doubled braces) | `a2174bef` | - |
| bug-348 | fixed `b645f260` (fix-348 `cb76ac4a`; L316, L317, L320) | `b645f260` | 0.88.0 |
| bug-349 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: one-off lane process held 85 min; no repro) | - | - |
| bug-351 | fixed 4b45b47c | `8485195d` | 0.88.0 |
| bug-352 | fixed `af642394` + `21bf851f` (R6 folds L325/L330/L333, merge of `d30e41e9`) | `af642394` | 0.88.0 |
| bug-353 | fixed `af642394` + `21bf851f` (R6 folds L325/L330, merge of `d30e41e9`) | `af642394` | 0.88.0 |
| bug-355 | withdrawn: no live consequence; reopen if a user needs to unlink a GMD mirror edge by hand (L577, 6b-withdraw-pass) | - | - |
| bug-356 | withdrawn: cosmetic; reopen if a version-edit checklist blocks an edit it should not, or a release bump goes unreminded (L577, 6b-withdraw-pass) | - | - |
| bug-357 | fixed 8450214d | - | ~0.88.0 |
| bug-362 | fixed dec72c34 | `717e3a8f` | 0.88.0 |
| bug-367 | fixed 2d4f9c20 | - | ~0.88.0 |
| bug-374 | fixed 8450214d | `8450214d` | 0.88.0 |
| bug-377 | fixed 784ac9c1 | `784ac9c1` | 0.89.0 |
| bug-380 | fixed 2ff1fda4 | `20435232` | 0.89.0 |
| bug-381 | fixed 2ff1fda4 | - | ~0.88.0 |
| bug-382 | fixed b667a6df (merged e692cb81) | - | ~0.88.0 |
| bug-383 | fixed | `d9a48a37` | 0.90.1 |
| bug-384 | fixed 87c73eaa | - | ~0.88.0 |
| bug-387 | fixed `bd268a45` | `bd268a45` | 0.89.0 |
| bug-388 | fixed (`c73f4852`; L420 triage 2026-12-01: c73f4852 fix-0890-b1 class fix, 0.89.1) | `c73f4852` | - |
| bug-389 | fixed (`c73f4852`; L420 triage 2026-12-01: c73f4852, 3d7f3102, 0.89.1) | `c73f4852` | - |
| bug-391 | fixed `90058036` (merged with H1.c2) | `90058036` | 0.90.0 |
| bug-392 | fixed `90058036` (merged with H1.c2) | `90058036` | 0.90.0 |
| bug-393 | fixed `90058036` (merged with H1.c2) | `90058036` | 0.90.0 |
| bug-394 | fixed `90058036` (merged with H1.c2) | `90058036` | 0.90.0 |
| bug-398 | fixed (`646c5941`, the class fix: feedback folds into class lines, 26.10 D6, L475; bsd-0920 confirmed the live `MEMORY.md` at 23,906 chars under 24,000, 2026-12-06) — was: recurring (Seen 3: bug-042, bug-045, bug-398 are one class, feedback never folds; 0900-r1-S2; Q143) — was: merged (`89078c41`); the 18 fixture tests sized for the 200 cap fixed `f3274aa7` (sizes from `MAX_LINE_CHARS`; `fix398-verify` 819 passed, bug-155's 2); ships with the next release (H1.c2's) | `646c5941` | - |
| bug-400 | fixed `e1e876a1` (merge of fix-0900-b2; bsd-0900 confirm by probe: GO) | `e1e876a1` | 0.90.1 |
| bug-401 | fixed `5b6d7933` (merged with agent-defs) | `5b6d7933` | 0.90.0 |
| bug-403 | fixed `a9d009ca` on fix-0900 (fixed when it merges) | `a9d009ca` | 0.90.1 |
| bug-404 | fixed `a9d009ca` on fix-0900 (fixed when it merges) | `a9d009ca` | 0.90.1 |
| bug-405 | fixed `a9d009ca` on fix-0900 (fixed when it merges) | `a9d009ca` | 0.90.1 |
| bug-406 | fixed `e1e876a1` (merge of fix-0900-b2; bsd-0900 confirm by probe: GO) | `e1e876a1` | 0.90.1 |
| bug-407 | closed: ruled L376: the split stands; narrowed by L386 to features and bug-fix groups (a change or a single bug fix is one agent); `dispatch-red-green` 2.0.0 classifies by kind (POP row 1j, `process-v2-texts`) | `c0e34de0` | - |
| bug-408 | fixed `571ecb62` (H1.c3 merged to master) | `571ecb62` | 0.90.2 |
| bug-409 | fixed `2c02e159` on fix-0900 (fixed when it merges) | `2c02e159` | 0.90.1 |
| bug-410 | fixed `92356b76` (fix-handoff-check merged to master) | `92356b76` | 0.90.1 |
| bug-411 | closed: process v1, retired by process v2 (L385-L387) (L420 triage 2026-12-01: process-v2.md:136; bsd-pass SKILL "no early look") | - | - |
| bug-412 | fixed `92356b76` (fix-handoff-check merged to master) | `92356b76` | 0.90.1 |
| bug-413 | fixed `f984c555` (H1.c3 merged to master: the AC-39 guard; the check already held) | `f984c555` | 0.90.2 |
| bug-414 | fixed `fec42525` (H1.c3 merged to master) | `fec42525` | 0.90.2 |
| bug-415 | fixed `24f81714` (H1.c3 merged to master) | `24f81714` | 0.90.2 |
| bug-416 | fixed | `110315d0` | 0.90.1 |
| bug-417 | fixed `72b259fa` (fix-guard-set merged to master) | `72b259fa` | 0.90.1 |
| bug-418 | fixed `ca6d02f7` (fix-handoff-check merged to master; the B3 fold) | `ca6d02f7` | 0.90.1 |
| bug-419 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: one live-store memory row missing; cause unknown) | - | - |
| bug-420 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: stale row type vs file type, cause unknown) | - | - |
| bug-421 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089; cli/__init__.py:1590 read_graph=_bridge_index_graph) | `8982e089` | - |
| bug-422 | closed: accepted | - | - |
| bug-424 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 memory_index.py:1473 one join) | `8982e089` | - |
| bug-425 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 handoff.py:810 index outcome returned) | `8982e089` | - |
| bug-427 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 memory_index.py:1473 partition-scoped, skips counted) | `8982e089` | - |
| bug-428 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 memory_index.py:1553 checked per route) | `8982e089` | - |
| bug-430 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 memory_index.py:2381 refusal exits rc) | `8982e089` | - |
| bug-431 | closed: process v1, retired by process v2 (L385-L387) (L420 triage 2026-12-01: process-v2 #changes 1) | - | - |
| bug-432 | withdrawn: never reproduced; reopen if a repo-reading test escapes the census in an idiom it misses (L577, 6b-withdraw-pass) | - | - |
| bug-433 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 handoff.py:871 pops stale unnamed) | `8982e089` | - |
| bug-434 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 NO_DEADLINE_GRAPH_S knob) | `8982e089` | - |
| bug-435 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 test_memory_index.py:1854 ast census) | `8982e089` | - |
| bug-436 | fixed (live step, no sha; evidence `workflow/review-output/mini-floor-436.log`) | `14b2412a` | 0.90.2 |
| bug-437 | closed: obsolete, the code it names is gone (L420 triage 2026-12-01: checks.py:1043 never-red gone) | - | - |
| bug-438 | withdrawn: no live consequence; reopen if a project adds a local pack with a skill or rule (L577, 6b-withdraw-pass) | - | - |
| bug-439 | withdrawn: cost > saves; reopen if a second merge is flagged for a `def test_` inside a string (L577, 6b-withdraw-pass) | - | - |
| bug-441 | fixed `35fb30bb` (fix-441, L409; lands in 0.90.2) | `35fb30bb` | 0.90.2 |
| bug-443 | withdrawn: no live consequence; reopen if as bug-438 (L577, 6b-withdraw-pass) | - | - |
| bug-444 | withdrawn: no live consequence; reopen if a fleet CLAUDE.md gains YAML frontmatter with a `#` line, or `install-hooks --apply` writes into one (L577, 6b-withdraw-pass) | - | - |
| bug-446 | withdrawn: covered; reopen if 0930-CF1 merges and a missing builtin still reads as a failure to fix (L577, 6b-withdraw-pass) | - | - |
| bug-447 | withdrawn: cost > saves; reopen if a roster cut leaves a copy that is dispatched or shipped (L577, 6b-withdraw-pass) | `dc1e462d` | - |
| bug-452 | fixed `437ed6bc` (green-1m, row 1m, 0.90.3) | `437ed6bc` | 0.90.3 |
| bug-456 | fixed `d9ecb747` (build-1l, row 1l, 0.90.3) | `d9ecb747` | 0.90.3 |
| bug-457 | fixed `d9ecb747` (build-1l, row 1l, 0.90.3) | `d9ecb747` | 0.90.3 |
| bug-461 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: one-off 150-min kill; not measured; see bug-252) | - | - |
| bug-462 | closed: duplicate of bug-448 (L420 triage 2026-12-01) | - | - |
| bug-464 | closed: duplicate of bug-440 (L420 triage 2026-12-01) | - | - |
| bug-466 | closed: shell-hook transport that the mod replaces (plan-24) (L420 triage 2026-12-01: per-subagent-call Python sidecar spawn; dispatcher moves to engine) | - | - |
| bug-467 | fixed (`71dc8cdb`) | `71dc8cdb` | unreleased |
| bug-470 | fixed (`71dc8cdb`) | `71dc8cdb` | unreleased |
| bug-472 | closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: deployed rmx exits 1 on no match (checked 2026-12-01)) | - | - |
| bug-473 | fixed (`03ad49cf`) | `03ad49cf` | unreleased |
| bug-474 | fixed (`03ad49cf`) | `03ad49cf` | unreleased |
| bug-475 | fixed (`94ab77ad`) | `94ab77ad` | unreleased |
| bug-476 | fixed (`03ad49cf`) | `03ad49cf` | unreleased |
| bug-477 | fixed (`6dea8d69`) | `6dea8d69` | unreleased |
| bug-478 | fixed (`af25e60b`) | `af25e60b` | unreleased |
| bug-479 | fixed (`a5ac0e64`) | `a5ac0e64` | - |
| bug-480 | withdrawn: covered; reopen if 548's fix lands and a malformed `limits:` line still passes the dispatch hold (L577, 6b-withdraw-pass) | - | - |
| bug-481 | fixed (`83b238fd`); lane `lead-bug481-482` at 83b238fd: 34 passed | `83b238fd` | unreleased |
| bug-482 | fixed (`83b238fd`); lane `lead-bug481-482` at 83b238fd: 34 passed | `83b238fd` | unreleased |
| bug-487 | fixed (`9879f7c4`) | `9879f7c4` | - |
| bug-489 | fixed `90e07f84` (fix-0930s marks the last two and splits test_6d_cli_bus_wait; `tests/test_repo_guards.py` fails on any new instance; 6b-withdraw-pass) | `90e07f84` | - |
| bug-490 | withdrawn: never reproduced; reopen if the subagent-miss case fails again in a full suite (L577, 6b-withdraw-pass) | - | - |
| bug-491 | withdrawn: covered; reopen if a teammate report is lost (not delayed) (L577, 6b-withdraw-pass) | - | - |
| bug-494 | withdrawn: covered; reopen if an uncommitted brief amendment is lost again (L577, 6b-withdraw-pass) | `9dac86e1` | - |
| bug-496 | withdrawn: covered; reopen if a second `find /` by an agent (L577, 6b-withdraw-pass) | - | - |
| bug-497 | fixed `db239847` (CF1, POP row 1p; merged to master 2026-12-03) | `db239847` | - |
| bug-498 | fixed (`8a24074c`, reachable from master) | `8a24074c` | - |
| bug-499 | fixed (`199dc57c`, reachable from master) | `199dc57c` | - |
| bug-500 | fixed (`8a24074c`, reachable from master) | `8a24074c` | - |
| bug-507 | withdrawn: no live consequence; reopen if the flush-yield path is edited, or a queued flush drops a path (L577, 6b-withdraw-pass) | - | - |
| bug-512 | fixed `90e07f84` (fix-0930s regenerated the cli-tree section; `scripts/gen-cli-tree.py --check` reads ok at `0f8b45a0`; 6b-withdraw-pass) | `90e07f84` | - |
| bug-513 | withdrawn: cost > saves; reopen if a default bound outside `@verb` causes a timeout mismatch, or R13 is next edited (L577, 6b-withdraw-pass) | - | - |
| bug-528 | fixed `db239847` (CF1, POP row 1p; merged to master 2026-12-03) | `db239847` | - |
| bug-532 | withdrawn: cosmetic; reopen if the duplicate line recurs on every save-state, or a hook budget overflows on it (L577, 6b-withdraw-pass) | - | - |
| bug-533 | withdrawn: cosmetic; reopen if a script or gate reads `in sync` as the verdict (L577, 6b-withdraw-pass) | - | - |
| bug-534 | fixed `ff6ead98` (24.6 R8: both `curator status` entries counted through `_counted`, no mask; 6b-withdraw-pass) | `ff6ead98` | - |
| bug-535 | fixed 2026-12-04: the map drafted and merged `646c5941`, live per L475 (backup `refmatrix-backup-memdir-2610-20261204-0855`); MEMORY.md 23,088 chars, `--check` 0 | `646c5941` | - |
| bug-539 | fixed `4ec400e0` (fix-539; 231 passed on rmxtest4; ac8b's prompt is a `<channel>` prompt, ambient and still read, the lead accepted) | `4ec400e0` | - |
| bug-540 | withdrawn: never reproduced; reopen if it fails with `fseventsd` at normal CPU (L577, 6b-withdraw-pass) | - | - |
| bug-542 | withdrawn: no live consequence; reopen if a non-daemon caller of `memory_index.graph_from_store` appears, or a render loses its subject lines (L577, 6b-withdraw-pass) | - | 0.91.0 |
| bug-544 | closed 2026-12-04: a live memory file, no repo sha: `type` moved under `metadata` at L475's write (backed up first to `refmatrix-backup-memdir-2610-20261204-0855`) | - | 0.91.0 |
| bug-545 | withdrawn: cosmetic; reopen if telemetry files appear in a repo root again (L577, 6b-withdraw-pass) | - | 0.91.0 |
| bug-546 | withdrawn: no live consequence; reopen if the exemption filter or stale-entry assert is edited, or either is found not to fire (L577, 6b-withdraw-pass) | - | - |
| bug-547 | withdrawn: covered; reopen if a nested reader's answer is lost after the file practice is used (L577, 6b-withdraw-pass) | - | - |
| bug-549 | fixed `07c603b5` | `07c603b5` | 0.92.0 |
| bug-550 | fixed `07c603b5` | `07c603b5` | 0.92.0 |
| bug-551 | fixed `07c603b5` | `07c603b5` | 0.92.0 |
| bug-557 | fixed `7e91df19` (merged with 24.5) | `7e91df19` | 0.92.0 |
| bug-561 | fixed `8379cf94` | `8379cf94` | 0.92.0 |
| bug-562 | fixed `c46fe21d` | `c46fe21d` | 0.92.0 |
| bug-563 | fixed `a5ac0e64` | `a5ac0e64` | 0.92.0 |
| bug-564 | fixed `b2f8fb57` | `b2f8fb57` | 0.92.0 |
| bug-565 | fixed `f4b40714` | `f4b40714` | 0.92.0 |
| bug-566 | fixed `bc6553c6` | `bc6553c6` | 0.92.0 |
| bug-567 | fixed `bf1a3905` | `bf1a3905` | 0.92.0 |
| bug-569 | fixed `f4b40714` | `f4b40714` | 0.92.0 |
| bug-570 | fixed `bc6553c6` | `bc6553c6` | 0.92.0 |
| bug-571 | fixed `bc6553c6` | `bc6553c6` | 0.92.0 |
| bug-572 | fixed `bc6553c6` | `bc6553c6` | 0.92.0 |
| bug-573 | withdrawn: covered; reopen if a teammate report never arrives, or the watch misses an idle agent with a committed summary (L577, 6b-withdraw-pass) | - | - |
| bug-574 | fixed `1229a127` | `1229a127` | 0.92.0 |
| bug-584 | fixed | `9f4dc25e` | 0.93.0 |
| bug-587 | fixed | `ffd63229` | 0.93.0 |
| bug-588 | fixed | `ffd63229` | 0.93.0 |
| bug-591 | fixed | `547bac86` | 0.93.0 |
| bug-593 | fixed `81efefb7` (reopened at seen 2 by green-cf2 and bsd-cf2, 2026-12-08: the PostToolUse enqueue ran in a backgrounded subshell, introduced by `653476fc`, whose stdin is `/dev/null`, so every enqueue failed with JSONDecodeError, 50 rows on 2026-12-06; the entry now reads its input first) | `81efefb7` | 0.94.0 |
| bug-594 | fixed | `8e7a7bc3` | 0.93.0 |
| bug-597 | fixed `14bf8cc2` | `14bf8cc2` | 0.93.0 |
| bug-598 | fixed `65d1bdcd` | `65d1bdcd` | 0.93.0 |
| bug-600 | fixed `186a9a1e` | `186a9a1e` | 0.93.0 |
| bug-601 | fixed `c5e32461` | `c5e32461` | 0.93.0 |
| bug-604 | withdrawn: no live consequence; reopen if `bus_keys` passes 10,000 rows, or a bus query slows on it (L577, 6b-withdraw-pass) | - | - |
| bug-605 | fixed `0e3d92da` | `0e3d92da` | 0.93.0 |
| bug-606 | fixed `0e3d92da` | `0e3d92da` | 0.93.0 |
| bug-610 | withdrawn: never reproduced; reopen if a wake stops with `waking` stuck, or a delivery await never resolves (L577, 6b-withdraw-pass) | - | - |
| bug-611 | withdrawn: no live consequence; reopen if a log or the hub shows repeated refused sends to one agent (L577, 6b-withdraw-pass) | - | - |
| bug-612 | withdrawn: no live consequence; reopen if a hook, brief, script or agent calls `rmx bus wait` (L577, 6b-withdraw-pass) | - | - |
| bug-613 | fixed `95e9c42b` | `95e9c42b` | 0.93.0 |
| bug-617 | fixed `d4c69cf8` | `d4c69cf8` | 0.93.1 |
| bug-618 | fixed `d4c69cf8` | `d4c69cf8` | 0.93.1 |
| bug-619 | fixed `19c3fb48` | `19c3fb48` | 0.93.1 |
| bug-620 | fixed `d4c69cf8` | `d4c69cf8` | 0.93.1 |
| bug-621 | fixed `d4c69cf8` | `d4c69cf8` | 0.93.1 |
| bug-622 | fixed `d4c69cf8` | `d4c69cf8` | 0.93.1 |
| bug-623 | fixed `8a9f5dd3` | `8a9f5dd3` | 0.93.1 |
| bug-625 | withdrawn | - | - |
| bug-626 | fixed (`a68fe477`) | `a68fe477` | 0.93.1 |
| bug-630 | fixed (`215cd81f`) | `215cd81f` | - |
| bug-635 | fixed (`57927495`) | `57927495` | 0.93.1 |
| bug-636 | fixed (`215cd81f`) | `215cd81f` | - |
| bug-637 | fixed (`215cd81f`) | `215cd81f` | - |
| bug-638 | fixed (`215cd81f`) | `215cd81f` | - |
| bug-639 | fixed (`215cd81f`) | `215cd81f` | - |
| bug-640 | fixed (`215cd81f`) | `215cd81f` | - |
| bug-641 | fixed (`215cd81f`) | `215cd81f` | - |
| bug-642 | fixed `21cf7649` | `21cf7649` | 0.93.1 |
| bug-646 | fixed `d19f0623` | `d19f0623` | 0.93.1 |
| bug-654 | fixed (`4a0c4eb6`) | `4a0c4eb6` | unreleased |
| bug-655 | fixed (`6eed8fd6`) | `6eed8fd6` | unreleased |
| bug-656 | fixed (`4a0c4eb6`) | `4a0c4eb6` | unreleased |

## New rows {#new}

Append a new bug here as one row (the 11 columns below); the next `scripts/bug-registry-tidy.py` run moves it into the index and [[#details]]. {#new-body}

| ID | Symptom / error | File(s) | Root cause | Fix | Tags | Status | Seen | Family | Prior | Guard |
|----|----|----|----|----|----|----|----|----|----|----|
| bug-665 | green-331 AC-6 (a) (2026-12-08, `workflow/measurements/noop-writes-33.1/green-276a87ad-a-residue.jsonl`, all 234 of its events): an unchanged `rmx ingest` of the refmatrix tree re-derives both files that carry the GMD id `stack-docker` (`src/refmatrix/templates/rules/stack-docker.md` and `tests/fixtures/instruction_units/packaged/rules/stack-docker.md`) on every run: 234 events, 37.5 KB per ingest (35.5 KB its own, 2.0 KB of bug-615 concept-description flips during its re-derive) | `3fdab570:src/refmatrix/ingest_gmd.py:1737` (`ingest_gmd_paths`) "if existing_hash == current_hash:" | the content-hash gate and the doc row are keyed by the doc id, not the path: two files with one id write one row, whose stored hash is the last file's, so each file's gate sees the other's hash and re-derives (each re-derive rewrites the shared row's links to its own file's version); introduced: unknown | open: class fix: a duplicate id in the corpus is refused (named, like a frontmatter refusal) or keyed by path; test: two files with one id ingested twice append nothing | gmd, ingest, duplicate-id, gate, 33.1 | open | 1 | graph-consistency | `none` / n/a / novel | prose-only |
| bug-666 | bsd-331's M1 (33.1 pass, `bsd-331-8c40228d#m1`): inside a store transaction a bitmap fragment is copied at its first ACCESS, not its first mutation: 60 ms for the dev store's `mentions` fragment (1.51 M bits) and 20 ms for `lead`, per transaction, under `_store_lock`; on the daemon's per-doc commit windows that is one copy per window (unmeasured by GREEN) | `8c40228d:src/refmatrix/store.py:5151` (`Store._txn_keep_fragment`) "saved[key] = (frag.copy() if frag is not None else None, was_dirty)" | introduced by `d10a0079` (33.1 GREEN, D4 point 2): the rollback copy is taken at first access so a read-only touch pays a full copy | open: copy at the first mutation (or copy-on-write), measured on a full ingest before and after | store, transaction, performance, 33.1 | open | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-667 | exploration gx (the lead, 2026-12-08, `exploration-graph-usefulness-and-use#opt-structural-today`): a prose wikilink `[[doc#anchor]]` is stored as a `mentions` link from a concept named by the bare anchor (or the doc id), not as an edge to the node it resolves to, so every doc's `#b-1` (or `#root`, `#why`) is one concept and the target's identity is lost: at least 2,341 such concepts and 11,033 links on the dev store (2026-12-08 copy; `b_1` alone has 264 links, from many bsd reports) | `0735ed9a:src/refmatrix/ingest_gmd.py:2258` (`ingest_gmd_paths`) "concept_name = anchor or target_doc or """ | introduced by `c8e3d5e0` (the GMD ingest, 2026-05-16): the code resolves the target (`target_eid`) and then drops it, indexing "the target's anchor-id as a concept"; `denotes` (bug-216 R7(b)) maps a same-named concept back to a doc only | branch `fix-667` (L598 and the brief's Rulings of 2026-12-09, additive; [[impl-fix-667]]): a resolved prose wikilink keeps its anchor-name concept and `mentions` link and adds `mentions(target node, source node)` (`wikilink_edges`); `judge_bare_anchor_noise` marks noise a wikilink-cited concept no other producer links (no weighted mention, title, alias, lead, `defines` or `denotes`) and unmarks it when one does, re-judged at each GMD ingest for the concepts it touches; an unresolved link stays counted and named (`unresolved refs:`). Existing stores: `rmx ingest` skips an unchanged GMD doc (the content-hash gate); `rmx reingest --force --no-sessions` re-derives every doc (counts on a copy in [[impl-fix-667#rederive]]); nothing is deleted | gmd, graph, wikilink, mentions, exploration-gx | fixed `351736b3` (fix-667, merged 2026-12-09; existing stores re-derive with `rmx reingest --force --no-sessions`) | 1 | graph-consistency | `none` / n/a / novel | `tests/test_ingest_gmd_root_rel_mirror.py::test_a_prose_wikilink_mentions_the_node_it_resolves_to` |
| bug-668 | L599 (the user, 2026-12-08): a bug is fixed at its second sighting, but nothing shows a second sighting when the repeat is logged as a new row: no check compares a new registry row's symptom, files or qualname with the open rows, and no release step withdraws a row seen once and unseen for two releases | `3c83f822:scripts/bug-registry-tidy.py:1` (`<module>`) locator: n/a (a missing check) | introduced: unknown (the registry never had a duplicate check; a `Seen` bump relies on the search-before-logging rule alone) | open (L599, 0.94.0): when a row is appended (the tidy script or the commit check), flag any open row sharing its qualname or file with a close symptom and ask the writer to bump `Seen` instead; the release checklist (release-deploy step 1b) withdraws rows seen once and unseen for two releases | registry, process, L599 | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-669 | bsd-331 pass 2 P10 (2026-12-08, [[bsd-331-8c40228d#p2-s1]]): a shutdown `cancel_check` firing at the 26th check of `sync_files` over 30 new 34 KB plain `.md` files: `{"total_s": 5.3, "after_cancel_s": 5.28, "cancelled": true, "added": 26, "touched": 26}` at `b2aebaa4`, against `{"total_s": 0.11, "after_cancel_s": 0.0, "cancelled": true, "added": 26, "touched": 26}` at `8c40228d`; the comment beside the batch says "the cancel still bounds the work", and the daemon's stop drain (`daemon.py:2316`) expects an in-flight sync to "finish within a couple seconds" | `b2aebaa4:src/refmatrix/sync.py:446` (`_sync_paths`) "if gmd_paths:"; `b2aebaa4:src/refmatrix/sync.py:445` (`_sync_paths`) "# gathered, so the cancel still bounds the work."; `b2aebaa4:src/refmatrix/ingest_gmd.py:1598` (`ingest_gmd_paths`) "def ingest_gmd_paths(" | since `d69e0976` every `.md` joins `gmd_paths`, and `ec53cd18` runs that batch after a cancel (to keep `test_sync_files_cooperative_cancel`'s "added == 3"); `ingest_gmd_paths` takes no `cancel_check`, so the cancel bounds the cheap gather loop but not the lenient GMD pass over everything gathered; still bounded by the hard drain timeout and the stop deadline, no state lost; introduced by `ec53cd18` | open: green-331 A6: `ingest_gmd_paths` checks the cancel at each doc boundary; the cancel test's contract restated by the lead; the comment corrected | sync, cancel, shutdown, daemon, watch-flush, 33.1, 331b | fixed `8dc919af` (green-331 A6; merge `079865ea`) | 1 | budget-latency | `project_daemon_signal_hang` / unknown-transcript / retrieval-miss | `tests/test_sync_and_extras.py::test_sync_files_cooperative_cancel` |
| bug-670 | bsd-331 pass 2 (2026-12-08, [[bsd-331-8c40228d#p2-s2]], L448): `test_a_sync_of_an_untracked_unsupported_file_logs_nothing`, green-331's own test for `970aa482`, pins only the no-row side of `purge_path`'s `if had:`; no test under `tests/` asserts that an `untrack` event is present (census: every `"untrack"` op check, `_untracks` in `test_gmd_edit_keeps_anchors.py`, asserts absence), so a mutant that never logs (`had = False`) passes it; the unguarded regression would leave a replay, `rebuild --from-log` or slot catch-up holding the `tracked_files` rows of deleted files | `b2aebaa4:src/refmatrix/store.py:7792` (`Store.purge_path`) "had = con.execute("; `tests/test_reupsert_staleness.py::test_a_sync_of_an_untracked_unsupported_file_logs_nothing` | the fix's test was written for the reported symptom (82 no-op `untrack` events on an unchanged sync) and not for the branch the fix keeps (a deleted tracked row still logs `untrack`); introduced by `970aa482` | open: green-331 A6: a case that deletes and syncs a tracked file asserts exactly one `untrack` event and a replay without its `tracked_files` row | purge_path, untrack, facts-log, test-pin, L448, 331b | fixed `8dc919af` (green-331 A6; merge `079865ea`) | 1 | graph-consistency | `impression_bsd_ledger_2026_10_14#imp-remedy-guards-unpinned` / unknown-transcript / retrieval-miss | `tests/test_reupsert_staleness.py::test_purge_path_logs_untrack_only_for_a_tracked_row` |
| bug-671 | bsd-331 pass 2 P9 (2026-12-08, [[bsd-331-8c40228d#p2-m1]]): `_sync_paths` of one edited 34 KB plain doc (the repo's `README.md`), 5 runs: 26, 5, 5, 5, 5 ms at `8c40228d`; 406, 368, 377, 365, 367 ms at `b2aebaa4`; a GMD doc of the same size syncs in about 370 ms at both shas; AC-6 has no leg for an edited plain doc on sync (67 of the dev tree's 1,591 `.md` files are plain) | `b2aebaa4:src/refmatrix/sync.py:319` (`_sync_one`) "if ext in (".gmd", ".md"):" | by the lead's A4 (3) (one keep path on both routes) every `.md` takes ingest's lenient GMD pass on sync, as a GMD doc does: the cost is that pass's, not a defect; introduced by `d69e0976` | none now: waits for a second sighting (L599); measure a consumer project's watch flush if it recurs | sync, cost, watch-flush, lenient-gmd, 331b | open (waits for a second sighting under L599; the cost follows the lead's A4 (3)) | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-672 | bsd-331 pass 2 P8 (2026-12-08, [[bsd-331-8c40228d#p2-m2]], green-331 spec issue (7)): a store built and last synced by `3fdab570` (deployed) code, then an unchanged `rmx sync -f` at `b2aebaa4`: 0 events; `docs/zoo.md` keeps no lenient anchors; the id rows `readme` (two `README.md` with `id: readme` merged on one row, L329 (2)'s case) and `p/stance` remain; one `rmx ingest` at `b2aebaa4` repairs all of it and tombstones 9 rows (`README.md`, `sub/README.md`, `docs/stance.md`, `docs/zoo.md`, `docs/adr/0001-alpha.md`, `p/stance`, `p/stance#_h1`, `readme`, `readme#_h1`); the re-made relpath rows lose their inbound edges from unchanged citers once (bug-353's mechanism, not probed) | `b2aebaa4:src/refmatrix/sync.py:72` (`_gmd_route_pending`) "if ext == ".md" and not _is_gmd_file(path):" | `d69e0976` (every `.md` through the lenient GMD pass) and `0bf2d179` (A5: an `id:`-only file named by its path) change what an unchanged file's derived rows should be, with no migration: sync's mtime gate skips an unchanged file, and `_gmd_route_pending` re-routes only a file with `gmd:` (its sniff since `8fa70b26`), so the old rules' rows stay until the file's next edit or an `rmx ingest`; no deploy step re-derives (the derive stamp only flags `behind_code`); introduced by `d69e0976` | a 0.94.0 deploy step runs `rmx ingest` per project after the deploy; the code alternative: `_gmd_route_pending` also routes a `.md` whose doc row lacks `gmd_version` | deploy, migration, sync, gate, lenient-gmd, naming, 331b | open (fixed by a 0.94.0 deploy step: `rmx ingest` per project after the deploy) | 1 | graph-consistency | `none` / n/a / novel | prose-only |
| bug-258 | `skipped_unparseable` is dropped on the `rmx ingest` and `rmx sync` routes: `_ingest_markdown_gmd` returns `.docs` only, and `rmx sync`'s batch call is not in a try, so today a list `id:` rolls back the whole sync and a non-UTF-8 markdown file is skipped with nothing printed (arch-31b, 31.1 spec, 2026-11-15). **Seen again 2026-12-08 as 350-B1** ([[bsd-350-500ac0ef#b1]]): 35.0's `commit_unresolved` is printed by `IngestStats.report()` only, which only `rmx ingest-gmd` renders; `rmx sync`, `rmx ingest` and `as_dict()` never carry it | `src/refmatrix/ingest.py` (`_ingest_markdown_gmd`), `src/refmatrix/sync.py`; the 2026-12-08 sighting: `500ac0ef:src/refmatrix/sync.py:440` (`_sync_paths`) "gmd_stats = ingest_gmd_paths(s, gmd_paths)", `500ac0ef:src/refmatrix/ingest.py:1532` (`_ingest_markdown_gmd`) "st = ingest_gmd_paths(s, gmd_paths, lenient=True, project_root=root,", `500ac0ef:src/refmatrix/ingest_gmd.py:1121` (`IngestStats.as_dict`) "return {"docs": self.docs, "nodes": self.nodes, "rels": self.rels,"; pattern: /commit_unresolved/ (4 at 500ac0ef) | the skip count is produced by `ingest_gmd_paths` and not carried to the caller on two of three routes (CLAUDE.md `#no-silent-failures`); the routes pick `IngestStats` fields by name, so a new counter is silent on every route not edited with it. The 2026-12-08 sighting introduced by `546684b3` | folded into plan-31 31.1 for `skipped_unparseable` (`e692cb81`, L132); the recurrence (350-B1): red-350 / green-350 fix round: carry `commit_unresolved` on both routes and in `as_dict()`, and a test through `rmx sync` and `rmx ingest` that plants each counter `report()` renders, so the next one cannot stop at `report()` | silent-failure, ingest, sync, gmd, recurring | fixed `2de56605` (350-B1's class: every `IngestStats` counter on every route, `as_dict()`'s every-field loop, the background flushes' sync.log tokens; bsd-350 pass 3; merged with 35.0); recurring before (fixed `e692cb81` for `skipped_unparseable`) | 2 | silent-failure | `claude#no-silent-failures` / injected / check-gap | prose-only |
| bug-673 | bsd-350 S1's code half ([[bsd-350-500ac0ef#s1]]): `gmd section set` adding `### Sub` above a section's `rel:` line returns `rels: {dropped: [], added: [], changed: []}` while `parse_gmd` moves the edge's owner from `a` to `_h1`: the write contract's graph diff owns an edge by the nearest anchored heading, the store by the enclosing heading, an unanchored one included. 8 real edges in 2 docs differ today (`project_csn_typescript_eval.md:117`, `workflow/finished/pop-rewrites.md:376`); `check-gmd-parity.py` compares no owners | `500ac0ef:tools/gmd/lint.py:579` (`parse_doc`) "owner = ""  # the nearest anchored heading above (D2b identity); "" = the doc root"; `500ac0ef:scripts/check-gmd-parity.py:180` (`AttrReport.compare`) "for ln in sorted(set(ldoc.rel_attrs) \| set(ing_edges)):"; pattern: /\b(d\|doc)\.edges\b/ (6 at 500ac0ef: the producer and the readers `duplicate-edge`, `owned_edges`, `graph_diff`, `_owned_line`, `view_records`) | introduced by `546684b3` (35.0 slice A: lint's owner walk, mirrored from upstream `6e2181f`): two parsers read one construct (an edge's owner) and no check compares them, bug-036's mechanism; spec D4 says the owner "is the store's owner", false under an unanchored heading | open (folded into green-350's round, 35.0): `check-gmd-parity.py` compares owners (the parity class fix's helper), and lint warns on an unanchored heading in a 0.2 doc so every write's step 5 refuses introducing one; spec D4's sentence corrected | gmd, section, owner, parity, 35.0 | fixed `8c50e365` (L601; 350-B2, bsd-350 pass 2; merged with 35.0) | 1 | graph-consistency | `finished-bugs#bug-036` / brief / salience-miss | prose-only |
| bug-674 | bsd-350 S2 ([[bsd-350-500ac0ef#s2]]): `check-attr-rebuild.py` on a copy of the dev store's snapshot (its stated release-deploy target, never run by GREEN): `rebuild-parity: 28132 nodes compared, 8 stale files skipped, 52 files gone, 1627 difference(s)`, exit 1, 22 min 3 s, none about node attributes; 224 GMD nodes of partition 68 (`sessions-refmatrix`, bug-423) print as `differ` against the project partition's rebuild; each line names neither path nor partition | `500ac0ef:scripts/check-attr-rebuild.py:204` (`main`) "key = (str(Path(path).resolve()), name)"; `500ac0ef:scripts/check-attr-rebuild.py:116` (`_snapshot_rows`) "tracked = con.execute("SELECT path, last_synced FROM tracked_files").fetchall()" | introduced by `546684b3`: the key and the scope ignore the partition the spec names (D2c step 4, "by name within its partition"; step 3, "for its project partition"); the spec's live check (`#mutants`) was not run, so the store's drift was never seen | open (folded into green-350's round, 35.0): key and scope by partition, print path and partition per line, and run it once on a copy of the dev store; the drift it finds goes to bug-423, bug-677 and a row for the 10 docs the store holds no node for | gmd, rebuild, partition, store, 35.0 | fixed `8c50e365` (bsd-350 pass 2; merged with 35.0; the dev store's drift is the deploy's cleanup) | 1 | graph-consistency | `task-35.0-gmd-0-2#mutants` / brief / salience-miss | prose-only |
| bug-675 | bsd-350 S3 ([[bsd-350-500ac0ef#s3]]): `check-attr-rebuild.py`'s `_is_gmd` returns False for a file `parse_gmd` raises on (a refused frontmatter, non-UTF-8), so the file and its store nodes leave the comparison with nothing printed, though its comment says "said below"; 0 such files in the dev tree today (1,509 `.md` parsed) | `500ac0ef:scripts/check-attr-rebuild.py:101` (`_is_gmd`) "except Exception:  # noqa: BLE001 -- a file the bridge refuses is not in scope; said below" | introduced by `546684b3`: a broad `except` read as "not GMD" | open (folded into green-350's round, 35.0): count and name each refused file, exit 1 on one; the comment says what the code does | gmd, rebuild, silent-skip, 35.0 | fixed `8c50e365` (bsd-350 pass 2; merged with 35.0) | 1 | silent-failure | `claude#no-silent-failures` / injected / check-gap | prose-only |
| bug-676 | bsd-350 M1 and M2 ([[bsd-350-500ac0ef#m1]], [[bsd-350-500ac0ef#m2]]): `gmd section set --apply` and `gmd attr set` into a read-only directory end in `PermissionError` tracebacks (exit 1), not D4 step 7's named refusal, so a `--json` caller gets no JSON and `view render` stops at that doc; `_write_candidate` calls `os.write` once and ignores its count, so a short write leaves a truncated candidate that the gates miss when the cut is in trailing prose | `500ac0ef:tools/gmd/section.py:597` (`_write_candidate`) "fd = os.open(str(cand), os.O_WRONLY \| os.O_CREAT \| os.O_TRUNC, 0o600)"; `500ac0ef:tools/gmd/section.py:599` (`_write_candidate`) "os.write(fd, data)" | introduced by `151bf474` (35.0 slice B, mirrored from upstream `bdc78fd`): `contract` catches no `OSError` around the candidate write; one `os.write` assumed whole | open (folded into green-350's round, 35.0): an `OSError` anywhere in `contract` is a `Refused` naming it (view render names the doc and goes on); write the candidate in a loop until every byte is written | gmd, section, write-contract, 35.0 | fixed `8c50e365` (bsd-350 pass 2; merged with 35.0) | 1 | silent-failure | `task-35.0-gmd-0-2#d4-replace` / brief / salience-miss | prose-only |
| bug-677 | bsd-350 ([[bsd-350-500ac0ef#seen-outside]], copy of the dev store's snapshot taken 2026-12-08 02:40): the dev store holds 809 entities at littlebig clone paths in partition 4 (726 GMD node concepts on 28 paths, 61 code, 22 doc), the newest `/Volumes/littlebig/refmatrix-green-350/tests/test_gmd_attributes_sections_views.py` (code, 2026-12-08T02:28:25) and `refmatrix-green-350/workflow/implementation_summaries/green-350.md` (doc and 18 nodes, 02:25:52), and 44 entities under `/private/tmp` (agents' scratchpads of several sessions), among them bsd-350's own probe `/private/tmp/claude-501/s/534013575233/scratchpad/probe/g1_dump.py` (code), written with the Write tool; 52 clone files are gone from disk and their nodes stay (`check-attr-rebuild`'s gone list) | `a51d7592:src/refmatrix/hooks.py:395` (`_claude_hook_block`) ""rc=[subprocess.run(['rmx','sync','--enqueue-only','-f',p]).returncode "" | introduced: unknown. The PostToolUse `Edit\|Write\|MultiEdit\|NotebookEdit` hook enqueues every `file_path` a tool call names (`rmx sync --enqueue-only -f <path>`), with no check that the path is inside the project, into the store of the session's project; a teammate or subagent of the lead's session editing in its clone or a scratchpad writes into the dev store (a cross-project leak: any path on the machine can enter the store) | in fix (fix-677, branch `fix-677`, `75a8492c` + `5bebe0cb`, L599): `sync.enqueue_owned`, the one function the `rmx_sync` verb's `enqueue` (the edit hook's `rmx sync --enqueue-only` and the mod's edit observe, `mod/src/observe.ts`) and the daemon's `enqueue` op share, appends only the paths `discovery.store_owns_path` gives the store (its project tree and its project's `~/.claude/projects/<slug>/` memory dir); each other path is refused and written as a `hook` row of the store's `hook_failures.jsonl` (`hook_reports.record`, rate-limited per path), said at the next SessionStart. The hook route never enqueued (bug-593: its stdin was /dev/null), so the leak came through the mod. Left to the lead: the one-time cleanup of the clone and `/private/tmp` rows, announced and backed up first (selection in [[impl-fix-677#cleanup]]) | hooks, sync, store, leak, partition, littlebig | fixed (fix-677, `64dd7af0`; merged up to master as `fix-677-m` by mrg-0940 and merged 2026-12-09; the live store's outside rows are removed by the deploy step's cleanup) | 1 | graph-consistency | `none` / n/a / novel | prose-only |
| bug-679 | chg-sw (2026-12-08, lane `chg-sw-1`): `tests/test_verb_parity.py::test_ac4_the_generated_mod_surface_has_no_parity_problem` fails on master `a51d7592`: E "mod/src/generated/prefilter.ts: differs from a fresh render (run `python -m refmatrix.modgen --write`)"; the fresh render adds the `test-output-to-file` PreToolUse fixture case | `a51d7592:mod/src/generated/prefilter.ts:530` (`<module>`) locator: ambiguous (a generated fixture list); the source `be7abd88:src/refmatrix/templates/practices/tdd/triggers/test-output-to-file.md` | introduced by `be7abd88` (the merge of chg-w1, L591: its trigger fixtures changed and `python -m refmatrix.modgen --write` was not run; parity 0 at `be7abd88^1`, 1 at `be7abd88`); no commit or merge check runs the mod's parity (units-compile covers the units, not the mod surface): 0930-CF1's class, generated config behind its source | regenerated by the lead (`modgen --write`, parity 0); the class guard is 0930-CF1's class fix (POP row 6b, G14) | mod, generated-config, modgen, chg-w1 | fixed `4290417e` | 1 | generated-config | `2026-12-07-pattern-generated-config-ahead-of-runtime` / injected / salience-miss | `tests/test_verb_parity.py::test_ac4_the_generated_mod_surface_has_no_parity_problem` |
| bug-681 | bsd-350's fix-677 review (2026-12-08, [[bsd-677-cdcdd8c1]] S2): an explicit `rmx sync -f <path>` of a path outside the store's project still syncs it into the store, unchecked by fix-677's ownership check (which covers the edit hook, the mod's observe and the daemon's enqueue op, and with A2 the queue flush) | `cdcdd8c1:src/refmatrix/sync.py:1` (`_sync_paths`) locator: n/a (a missing check on the explicit route) | introduced: unknown (`_sync_paths` never checked ownership; fix-677 put the check at the enqueue) | open, waits for a second sighting (L599): refuse an outside path in `_sync_paths` with a named, counted line, or keep it as the operator's explicit choice and say so in `rmx sync --help`; to decide when it is next seen | sync, leak, ownership, fix-677 | open | 1 | other | `bug_registry#bug-677` / read / salience-miss | prose-only |
| bug-678 | fix-g4's SA-1 (2026-12-08, the clone's `rmx focus hook --event tool` on a mkdtemp root): the command `for b in clone; do git -C /tmp/g4sa.eggg/$b -c user.name=t -c user.email=t@t commit -q --allow-empty -m loop; done` recorded `refs ['/tmp/g4sa.eggg', 'user.name', 'user.email']`, and `rmx focus summarize` led with `1. /tmp/g4sa.eggg [doc] w=2.3`, `2. user.name [doc] w=2.3`, `3. user.email [doc] w=2.3`: a git config key and a mktemp suffix taken for files | `68628c1e:src/refmatrix/stm_capture.py:298` (`tool_event_fields`) "        refs = [m for m in _stm_mod._PATH_RE.findall(command_ref_text(cmd))"; `68628c1e:src/refmatrix/stm.py:61` (`<module>`) "_PATH_RE = re.compile(r\"[\w./-]+\.[A-Za-z]{1,5}(?!\w)\")" | introduced by `4ae3562b` (2026-06-20, Bash refs read off the command line by `_PATH_RE`): any dotted word with a 1-5 letter tail is a path ref, so the key of `git -c key=value` (`user.name`) and a `mktemp` dir's random suffix (`g4sa.eggg`) are refs; bug-104's fix (fix-g4) removed script bodies and cut names, not dotted option keys | open: in `stm_capture.command_ref_text`, drop the operand of `git -c` / `--config` (and read no ref from the key of a `key=value` word); weigh a check that a bare dotted ref with no `/` names a known extension or an existing file before it is admitted | stm, focus, extraction, refs, git | open (seen once, 2026-12-08; waits for a second sighting, L599) | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-682 | bsd-331's M1 on fix-g4 (`bsd-g4-68628c1e#m1`, 2026-12-08): the capture's stderr line reads "rmx focus hook: git <verb> in <repo>: <step> unreadable (<error>); no milestone recorded for it" for every step, but at the `head`, `diff`, `rationale` and `comments` steps the milestone WAS recorded (a head failure records it as the subcommand alone); the call is also counted `milestone-unreadable`, so recall-state counts a call whose milestone exists | `68628c1e:src/refmatrix/stm_capture.py:525` (`observe`) "        print(f\"rmx focus hook: git {u['verb']} in {u['repo']}: {u['step']} unreadable \"" | introduced by `84960a77` (fix-g4, bug-233): one wording for the steps that drop the milestone (`repo`, `ref-after`, `ref-before`) and the steps after a recorded one; reached only when a ref read succeeded and a later read failed (a race, or git failing mid-hook) | open: word the line by step ("recorded without its label / diffstat / rationale / comments") and decide whether those steps count as `milestone-unreadable` or a reason of their own | stm, milestone, stderr, wording, bug-233 | open (seen once, 2026-12-08; waits for a second sighting, L599) | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-683 | bsd-331's M2 on fix-g4 (`bsd-g4-68628c1e#m2`, 2026-12-08): an agent's `UserPromptSubmit` (`focus hook --event input` with the lead's `session_id` and its own `agent_id`) would run the lead's pre-prompt snapshot and in-flight sweep before its input line (which since fix-g4 carries `origin: agent:<id>`); no producer seen | `68628c1e:src/refmatrix/stm_capture.py:413` (`observe`) "            s.snapshot_pre_prompt(prompt)"; `68628c1e:src/refmatrix/stm_capture.py:418` (`observe`) "            s.inflight_sweep()" | introduced by `d3ec62d1` (21.1, the pre-prompt snapshot): the input path keys its state by session only; nothing reads `agent_id` before the record | none (withdrawn) | stm, subagent, teammate, input, snapshot, sweep, bug-103 | withdrawn: no producer seen (0 agent input lines in 46); reopen if a ring shows an input line with origin agent: | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-680 | fix-677's lane `fix-677-r2b` (2026-12-08, at `5bebe0cb`): three tests red on master `62dae920`: `tests/test_hooks.py::test_template_versions[repo]` and `[history-row]`, E `checks/pop-in-commit.md: version 1.1.0 has no row` / `skills/brief/SKILL.md: version 2.3.2 has no row`; `tests/test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]`, E `hint-printing functions outside a class table ...: checks.py:NEXT_JUDGE_HEAD` | `62dae920:src/refmatrix/templates/checks/pop-in-commit.md:8` (`<module>`) "  version: 1.1.0"; `62dae920:src/refmatrix/templates/skills/brief/SKILL.md:8` (`<module>`) "  version: 2.3.2"; `62dae920:src/refmatrix/checks.py:603` (`<module>`) "NEXT_JUDGE_HEAD = ("run `rmx rules check --on auto --head` in {repo} to judge commit {short} with "" | two causes. (1) introduced by `2eb6b3b2` (chg-lc): both packaged files were bumped (L241) and `scripts/template-versions.py --append` was not run; no commit or merge check runs the script, only the test, so the merge passed (bug-635's mechanism, its second sighting). (2) introduced by `215cd81f` (fix-cc, bug-640), red on master since its merge `869c54ae`: a new module constant naming `rmx rules check --head` outside a registered class table (PATTERN hint-route-not-followed `#class-fix-per-function`); not `2eb6b3b2`'s | fix-680: the two rows appended by `scripts/template-versions.py --append` (1.1.0 `608aedf651c4`, 2.3.2 `59823fe7fa7f`); `checks.NEXT_STEP_LINES`, one table of the report's five next steps that `next_step` prints through, registered in the ratchet's `_HINT_TABLES` with its hint-following test. The class guard for (1) (A3, L599: fixed at its second sighting): the commit check `template-versions` (`.claude/checks/template-versions.md`, `checks.builtin_template_versions`) stops a commit or merge changing a packaged template whose version or body has no `VERSIONS.json` row, judged by `template_versions.problems`, the function the script now imports | templates, versions, hint-census, checks, chg-lc, fix-cc | fixed `1d8cf7c6` (bsd-350 A3: GO for this part alone; the class guard `3f850661`, `fc495c90` merges in the 0.94.0 deploy step) | 1 | generated-config | `bug_registry#bug-635` / not-reached / retrieval-miss | `tests/test_hooks.py::test_template_versions`; `tests/test_hooks_reproducible.py::test_hint_census_ratchet`; `tests/test_instruction_dispatch.py::test_every_next_step_hint_works`; the commit check `template-versions` (`tests/test_instruction_checks.py::test_builtin` `template-versions/*`) |
| bug-684 | bsd-350's pass 3 of 35.0 (2026-12-08, `bsd-350-500ac0ef#pass-3`, seen, not rated): `Store.append_sync_log` swallows an `OSError` with a bare `pass`; since 35.0's round 3 the sync.log line is the only surface of the GMD pass's counters (`commit_unresolved` and the rest) on the daemon's watch flush, the edit hook's async flush and the git hooks' `rmx sync --since` | `3c637dca:src/refmatrix/store.py:9212` (`Store.append_sync_log`) "except OSError: ⏎ pass" | introduced by `48b1f088` (2026-04-26, the sync log's first writer); a log write was best-effort when the line was diagnostics only; 35.0's round 3 (`2de56605`) made it the counters' one surface on the background routes, so an unwritable sync.log loses them with no signal | none yet (seen once; L599: waits for a second sighting) | sync, sync-log, silent-failure, 35.0, background-flush | open | 1 | silent-failure | `claude#no-silent-failures` / injected / check-gap | prose-only |
| bug-685 | the lead's 35.0 merge (2026-12-08, `98cc2bc7`): the seen-failing merge check fails on 3 "surviving mutant ... recorded without the test that kills it" lines, all in old summaries 35.0 touched only for the 0.2 `rel:` attribute rewrite (`{rows: "L320"}` -> `{row=L320}`): `task-I1.c-first-denies.md:391` ("19 mutants were run: 16 killed, 3 survived", resolved in its own `#fold2`), the same file's "All 19 batch-2 mutants are now killed. {#fold2-survivors-body}" (the anchor id's `survivors`), and `task-t0.8-bug196.md:109` ("survives M8.1", killed through the L130 fixture block, as that summary says) | `3c637dca:src/refmatrix/checks.py:1305` (`builtin_seen_failing`) "texts = env.source_texts(*_range_summaries(env))" | introduced by `1229a127` (bug-574's survivor scan) on bug-637's matcher: the scan reads every summary the range adds OR changes whole, so a mechanical edit to an old summary brings its historical, resolved survivor records into a new merge's check; and `recorded_survivors` reads a survive word inside an anchor id | green-g11a `b8ed1112` (G11a): `_range_summaries` gives a changed summary's added line numbers, and `recorded_survivors` reports only those lines, read in the whole text so a row keeps its table's header; a survive word inside a `{#...}` id is part of the name (A1 `394f3e61`: bug-702's `_SURVIVE_RE` rule replaced the anchor strip) (mutants m4, m5 killed) | checks, seen-failing, bug-574, bug-637, false-positive, gmd-0.2-rewrite | open (fix `b8ed1112` on green-g11a; `fixed` at the lead's merge) | 1 | docs-process | `finished-bugs#bug-637` / not-reached / retrieval-miss | `tests/test_instruction_checks.py::test_builtin[seen-failing/changed-summary-old-resolved-survivor]`, `[...added-line-survive-word-in-anchor-id]`, `[...changed-summary-added-survivor-row]` |
| bug-686 | the lead's 0.93.2 deploy (2026-12-08, step 6): `rmx install-hooks --check` reports `hooks drift .claude/settings.json` in all six bdep fleet repos (atldb, atlftpd, cliquedb, cliquet, orderly, viascope): the installed UserPromptSubmit recall reads `--timeout 5`, the generated one `--timeout 10` (bug-626, 0.93.1); `rmx install-hooks --apply` exits 0 printing `skip <repo>/.claude/settings.json (already has rmx hooks; pass --force to replace)`, so 0.93.1's deploy step 6 never wrote 0.93.1's budget either, though release-deploy `#checklist-deploy` step 6 says `--apply` "writes what is missing, out of sync or stale" | `c7977350:src/refmatrix/hooks.py:2741` (`_install_claude_hooks`) "out.append(f\"[yellow]skip[/] {target} (already has rmx hooks; pass --force to replace)\")" | introduced by `ea8a4fe6`: the settings render is all-or-nothing behind `--force` once any rmx entry is present, so an out-of-sync generated entry is never refreshed by `--apply`; the skill's step 6 text promises the refresh (bug-562 is the same branch's other symptom) | none yet (seen once, L599; no live consequence while the mod serves prompts and prompt recall is paused, L600): `--apply` replaces rmx-managed entries that differ from the render (they are generated) and leaves foreign entries, or step 6 says `--force` is needed for a settings drift | hooks, install-hooks, deploy, generated-config, release-deploy | open | 1 | generated-config | `finished-bugs#bug-562` / not-reached / retrieval-miss | prose-only |
| bug-687 | green-354 (2026-12-08): a `git commit` in the upstream gmd clone `/Volumes/littlebig/gmd-green-354` fired refmatrix's PostToolUse commit check, which ran 6 refmatrix check units there and each exited 127 (`scripts/checks/*.sh` absent in that repo): a refmatrix project's checks judged a commit in a repo that is not the project | `0547a01b:src/refmatrix/verbs.py:3433` (`rules_check`) "top = checks.toplevel(Path(repo) if repo else Path(root).parent)" ⏎ "entries = checks.load_checks(top)" | introduced: unknown; to be read: the units come from the session's project while the commit's work tree is another repo, so the check runs units its tree does not hold (bug-663's class: an instruction unit with no project scope, there a trigger, here the commit leg) | none yet (seen once, L599): the commit leg runs only when the commit's work tree is the project (its top holds `.claude/rmx-instructions.json`, `instructions._in_project`), else it says nothing | checks, commit-check, scope, foreign-repo, exit-127 | open | 1 | generated-config | `bug_registry#bug-663` / not-reached / retrieval-miss | prose-only |
| bug-688 | red-353 (2026-12-08, 35.3's R9 probe): `tools/gmd/lint.py` takes an unknown flag as a path: `lint.py --check x.md` prints `gmd lint: not found: --check` and lints on; on a clean doc it exits 0, so a mistyped flag (`--strcit`) passes silently and the gate runs without it | `120e6ffb:tools/gmd/lint.py:1888` (`_parse_args`) "targets.append(a)"; `120e6ffb:tools/gmd/lint.py:1185` (`collect_files`) "print(f\"gmd lint: not found: {t}\", file=sys.stderr)" | `_parse_args` appends every argument it does not know to the targets, and a target not found is a stderr line, not a failure; introduced by `435df29c` (the not-found line; upstream `~/claude_tools/gmd`) | none yet (seen once, L599): an argument starting `--` that the parser does not know exits 2 naming it, and a target not found counts as a finding; upstream first (35.0 D6) | gmd, lint, argv, silent, upstream | open | 1 | silent-failure | `none` / n/a / novel | prose-only |
| bug-689 | green-353 (2026-12-08): every `scripts/lane-mini.sh` run printed `claude plugin`'s usage text (seen after `lockf: …/slot.lock: already locked` while waiting for a slot); the runs were fine | `2e139aaa:scripts/lane-mini.sh:120` (`<module>`) "# ~/.local/bin: Claude Code's native install, which tests/test_mod_gates.py runs as `claude plugin" | introduced by `2e139aaa` (the lead's bug-614 fix): a comment inside the unquoted `bash -s <<EOF` heredoc held a backtick pair spanning two lines, so the workstation's bash ran `claude plugin` as a command substitution while expanding the heredoc, on every run | the comment holds no backtick or `$(`, and says why (the lead, `bf29994e`); the heredoc scanned: no unescaped command substitution left | lanes, mini, heredoc, shell, bug-614 | fixed `bf29994e` | 1 | other | `none` / n/a / novel | prose-only |
| bug-690 | bsd-354 S1 (2026-12-08, 35.4 pass): `rmx section` writes `.REFMATRIX/s.md#a`, and with `repo` = `<HOME>/.claude` writes `PROJECTS/-p/memory/m.md#m`: the scope guard compares paths case-sensitively on a case-insensitive volume; `~/.claude` is a git work tree here, so after 0.94.0 the mod tool reaches memory files ([[bsd-354-f3d112e2#s1]]) | `f3d112e2:src/refmatrix/gmd_section.py:172` (`in_scope`) "if real == mem or mem in real.parents:"; `f3d112e2:src/refmatrix/gmd_section.py:178` (`in_scope`) "for bad in (\".git\", \".refmatrix\"):" | introduced by green-354 (35.4): `resolve()` and `in parents` compare spelling, not identity; APFS is case-insensitive | compare by `st_dev`/`st_ino` along the parents; R2 and R9 gain a case-variant of each forbidden root | section, scope, case, memory-path, security | fixed `3d502264` (green-354 A4/A5; bsd-354 confirm `aa4e7b35`, A5 GO `7ecd8152`; merged with 35.4) | 1 | other | `none` / n/a / novel | prose-only |
| bug-691 | bsd-354 S2: Ctrl-C or SIGTERM to `rmx section` leaves the toolkit running: the CLI printed `Aborted!` and the doc changed 3.5 s later ([[bsd-354-f3d112e2#s2]]) | `f3d112e2:src/refmatrix/gmd_section.py:375` (`_spawn`) "p = subprocess.Popen(argv, cwd=str(cwd), start_new_session=True," | introduced by green-354 (35.4): the toolkit runs in its own session so a timeout can kill its group, which also hides it from the caller's interrupt; only `TimeoutExpired` kills the group | kill the process group on every way out of the wait (any exception), with a test that interrupts the wait | section, subprocess, interrupt, orphan | fixed `6627eedf` (green-354 A4/A5; bsd-354 confirm `aa4e7b35`, A5 GO `7ecd8152`; merged with 35.4) | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-692 | bsd-354 S3: under toolkit skew (a tree vendoring gmd `8a9514f`, as 7 of 46 littlebig clones do) `rmx section attr-set` exits 1 "answered without sha" though the doc changed; a retry is refused the same way; spec risk 3's "never returns a wrong result" is false ([[bsd-354-f3d112e2#s3]]) | `f3d112e2:src/refmatrix/gmd_section.py:414` (`_answer`) "raise SectionError(f\"{ref}: the toolkit {toolkit} answered without {', '.join(missing)}: \"" | introduced by green-354 (35.4): the answer's shape is checked after an exit-0 write, so skew reads as a refusal | refuse before the write when the toolkit cannot give the answer (a cheap capability probe), and report a malformed exit-0 write as landed, never "refused"; spec risk 3 corrected | section, toolkit, skew, wrong-result | fixed `3d502264` (green-354 A4/A5; bsd-354 confirm `aa4e7b35`, A5 GO `7ecd8152`; merged with 35.4) | 1 | other | `none` / n/a / novel | prose-only |
| bug-693 | bsd-354 S4 (misleading documentation): `rmx_section` `attr_set` is declared `natural` and its description and timeout message say a repeat is a no-op, but a replayed `--unset` is refused: "#two has no block attribute `next` to --unset" (35.0 B6) ([[bsd-354-f3d112e2#s4]]) | `f3d112e2:src/refmatrix/verbs.py:3477` (`section`) "@verb(\"rmx_section\"," | introduced by green-354 (35.4): the idempotence claim was not replayed for every input shape | (b), the lead's ruling: 35.0's refusal stays (it catches a mistyped key); the description and the timeout message state the exception; R7 gains a replayed-unset case | section, natural, idempotence, docs | fixed `3d502264` (green-354 A4/A5; bsd-354 confirm `aa4e7b35`, A5 GO `7ecd8152`; merged with 35.4) | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-694 | bsd-354 M1: a dry run's timeout message says "the write may or may not have landed" ([[bsd-354-f3d112e2#m1]]) | `f3d112e2:src/refmatrix/gmd_section.py:381` (`_spawn`) "except subprocess.TimeoutExpired:" | introduced by green-354 (35.4): the wording follows the action, not `apply` | the message follows `apply` (with S4's lines) | section, timeout, message | fixed `3d502264` (green-354 A4/A5; bsd-354 confirm `aa4e7b35`, A5 GO `7ecd8152`; merged with 35.4) | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-695 | bsd-354 M2: an exit-0 answer is checked for its keys only: stderr on exit 0 is dropped, a value of the wrong type crashes the CLI with a traceback, and an exit 2 from an older toolkit does not name the toolkit ([[bsd-354-f3d112e2#m2]]) | `f3d112e2:src/refmatrix/gmd_section.py:414` (`_answer`) "raise SectionError(f\"{ref}: the toolkit {toolkit} answered without {', '.join(missing)}: \"" | introduced by green-354 (35.4): the mapping checks presence, not types or the other stream | stderr on exit 0 is passed on as a warning, value types are checked with a named refusal, exit 2 names the toolkit's path | section, toolkit, answer, silent | fixed `3d502264` (green-354 A4/A5; bsd-354 confirm `aa4e7b35`, A5 GO `7ecd8152`; merged with 35.4) | 1 | silent-failure | `none` / n/a / novel | prose-only |
| bug-696 | bsd-353 M1 (2026-12-08, 35.3 pass): on the migration commit itself, 1.2.0's `pop-in-commit` passes every named POP row (messages naming rows 6c and 33, neither changed, both PASS): the old side reads the table, the new side strips the view region ([[bsd-353-56c5cb72#m1]]) | `56c5cb72:src/refmatrix/checks.py` (`_pop_rows_unchanged`) "        table_changed = in_table and old.get(rid) != new.get(rid)" | introduced by green-353 (35.3): the row compare reads two different forms across the commit that changes the form | none yet (seen once, L599): on a commit that turns a table into a view, read the old side's rows from the table and the new side's from the records | checks, pop-in-commit, migration, vacuous | open | 1 | generated-config | `none` / n/a / novel | prose-only |
| bug-697 | bsd-353 M2: a `git rm` of an open finding's record (`workflow/bullshit/findings/<id>.md`) removes it from `OPEN.md`, the tally and `open-findings`, and no check refuses the commit; a finding never legitimately leaves `findings/` (Q304) ([[bsd-353-56c5cb72#m2]]) | `56c5cb72:scripts/checks/question-cell.sh` (`<module>`) the check that reads `findings/[^/]+\.md` and no check that reads a deletion | no check reads deletions under `findings/`; not a regression (a deleted `OPEN.md` row was as unguarded) | none yet (seen once, L599): refuse a commit that deletes a `workflow/bullshit/findings/*.md` | checks, findings, deletion, silent | open | 1 | silent-failure | `none` / n/a / novel | prose-only |
| bug-698 | bsd-354 C2 (2026-12-08, A5 re-check): on SIGTERM `rmx section` says "the toolkit was stopped before it finished" with no hedge, though a SIGTERM after the toolkit's rename leaves the write in the doc (a stand-in that writes at once, killed at 1.5 s: exit 143, the doc has the write); Click's "Aborted!" on Ctrl-C has the same gap ([[bsd-354-f3d112e2#confirm-a5]]) | `6627eedf:src/refmatrix/cli/section_cmds.py` (`_call`) the SIGTERM message "terminated (SIGTERM); the toolkit was stopped before it finished" | introduced by green-354 A5: the message asserts the kill's timing, not the write's state; `Terminated` subclasses `Exception`, so a later broad `except Exception` on the path would swallow it (seen, not rated) | none yet (seen once, L599): for a write, the timeout's wording ("the write may or may not have landed"; repeat-safe but a replayed unset); `Terminated` a `BaseException` | section, signal, message | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-699 | red-342 (2026-12-08, seen in passing at master 15af98d5 and red-342's sha, run red-342-r3-base): `tests/test_hook_reports.py::test_a_prompt_hook_report_reaches_session_start[scan: unreadable store switch marker]` fails: "AssertionError: scan: unreadable store switch marker: want ONE `report` row in hook_failures.jsonl, got 2"; the second row is the curator switch's "marker UNREADABLE ... the switch reads ON (rule: default)" | `71b748ef:src/refmatrix/verbs.py:4270` (`curator`) "paused, sw_warn = _sw.paused_push(root, "curator")" | introduced by e60b06d0 (chg-sw, L600): scan-prompt's curator line now reads the curator switch's marker through the same `switches/` directory the store switch reads, so one unreadable directory is said twice in one hook run; the 0.93.2 patch shipped it with the targeted tests only | `switches.say_hook_report` says an unreadable marker directory on stderr once per hook run: it skips the say when ANOTHER switch said the same directory less than `HOOK_RUN_S` (30 s) ago (state `<rmx home>/switch-dir-said.json`, `_said_by_another`); the report is still kept in `switch-hook-reports.log`, so `rmx switch NAME` prints it, and a state that cannot be used never silences the say (fix-699, `8896a0d0`) | switches, hook report, curator, L600 | fixed 8896a0d0 | 1 | other | `none` / n/a / novel | `tests/test_hook_reports.py::test_a_prompt_hook_report_reaches_session_start` (unchanged); `tests/test_scan_prompt_dedup.py::test_an_unreadable_switch_marker_is_reported_where_the_hook_keeps_it` (the kept log line per switch) |
| bug-700 | red-g11a (2026-12-08, G11a's RED, read from the code at `74f1ff34`, not run): `builtin_seen_failing` reads `declared_kinds` and the E-line entries from the same whole changed summaries as bug-685's survivor scan, so a feature merge that touches an old summary declaring `kind: bug fix` would exempt its new tests from rule 7 | `2cc65372:src/refmatrix/checks.py:1446` (`builtin_seen_failing`) "texts = env.source_texts(*_range_summaries(env))" | introduced by the L413-L415 exemption on bug-685's reader: `_range_summaries` returns every summary the range adds or changes, read whole, and `declared_kinds` takes a kind from any of them | green-g11a `b8ed1112` (G11a): `declared_kinds` reads the message, every file the range adds, and only the added lines of a summary it changes; E-line entries still read a changed summary whole (green-g11a `#picks`) | checks, seen-failing, kind, rule-7, gate | fixed `b8ed1112` | 1 | docs-process | `bug_registry#bug-685` / read / check-gap | `tests/test_instruction_checks.py::test_builtin[seen-failing/changed-old-bug-fix-summary-new-test-unnamed]`, `[...changed-summary-added-kind-line]` |
| bug-701 | red-g11a (2026-12-08, lane run `red-g11a-red`, LANE_GUARDS=1): `tests/test_deferrals_clean.py::test_no_stale_phase_language_in_src` fails at master: "E AssertionError: stale phase language in src/: ... src/refmatrix/handoff.py:1982: 'not yet': # append (an alert not yet said keeps its ALERTS: line), fresh past the cap" | `2cc65372:src/refmatrix/handoff.py:1982` (`arm_watch`) "# append (an alert not yet said keeps its `ALERTS:` line), fresh past the cap" | introduced by 8540473f (chg-lc A1): a comment's "not yet" reads as stale phase language to the repo guard, which only `LANE_GUARDS=1` runs | the comment reads "an alert still unsaid" (fix-699, `8896a0d0`) | handoff, guard, comment | fixed 8896a0d0 | 1 | docs-process | `none` / n/a / novel | `tests/test_deferrals_clean.py::test_no_stale_phase_language_in_src` |
| bug-702 | green-g11a (2026-12-08, its own summary draft on `green-g11a`): `seen-failing` stopped the merge with "a surviving mutant is recorded without the test that kills it" on a mutation-table row whose only survive word sits inside RED's test id `test_builtin[seen-failing/changed-summary-added-survivor-row]` | `2cc65372:src/refmatrix/checks.py:1361` (`<module>`) "_SURVIVE_RE = re.compile(r"(?i)\bsurviv(?:ed\|es\|ing\|ors?)\b")" | introduced with bug-574's survivor scan (`1229a127`): the survive pattern matches a word joined to its neighbours by `-` or `_`, so a test or anchor id holding `survivor` reads as a survivor record; bug-685's anchor-id case is the same mechanism | green-g11a A1 `394f3e61`: `_SURVIVE_RE` is `(?<![\w-])surviv…(?![\w-])`, so a survive word joined to a name by `-` or `_` (a test id, an anchor id) is part of the name; bug-685's anchor-id strip is folded into it. Case seen failing at `18d10e91`; mutant m8 (the old `\b` pattern, `d945dcec`) killed | checks, seen-failing, bug-574, false-positive | fixed `394f3e61` | 1 | docs-process | `bug_registry#bug-685` / read / salience-miss | `tests/test_instruction_checks.py::test_builtin[seen-failing/mutation-row-test-id-with-survive-word]` |
| bug-703 | bsd-634 M1 ([[bsd-634-f44fe83c#m1]], 2026-12-08): under fix-634, `rmx search-dense` and MCP `graph dense` answer `ok: false` ("the writer is busy past 2s; this read does not wait longer") for the length of every write over 2 s, where the read snapshot could answer (the in-process twin `verbs._graph_dense` already reads it) | `f44fe83c:src/refmatrix/daemon.py:7556` (`_op_ann_search`) "lock=_BoundedLock(d._store_lock)" | introduced by fix-634 (`62517c4b`): the bound refuses instead of falling to the snapshot | fix-634 A1 (`2f998936`): past the bound `_op_ann_search` runs the same search on the private read snapshot (`_read_with_fallback(private=True, writer=False)`), `busy` on the reply and in its `warnings`, which `rmx search-dense` and the verb print; the query is embedded once for both legs | daemon, ann-search, writer-lock, availability | fixed `2f998936` | 1 | daemon-concurrency | `bug_registry#bug-634` / brief / check-gap | `tests/test_read_path_partition_and_budget.py::test_a_long_read_op_holds_no_mirror_lock[ann_search]` (the op answers beside a held writer, on the private snapshot) |
| bug-704 | bsd-634 M2 ([[bsd-634-f44fe83c#m2]]): no test sends a no-deadline op after a deadline op on the same worker, so the `_OP_DEADLINE` reset is unpinned (it holds today, probe P3) | `f44fe83c:src/refmatrix/daemon.py:3797` (`Daemon._dispatch.run`) "_OP_DEADLINE.expires = _exp" | introduced by fix-634 (`62517c4b`) | folded into fix-634's round: P3's shape as a case in `tests/test_daemon_liveness.py` (red-634 `350bc03a`); no code change, the reset held (lane `fix-634-a1` at `b15ac081`) | daemon, deadline, test | fixed `350bc03a` | 1 | daemon-concurrency | `none` / n/a / novel | `tests/test_daemon_liveness.py::test_an_op_with_no_deadline_after_a_deadline_op_on_the_worker_sees_no_deadline` |
| bug-705 | bsd-342 S5 ([[bsd-342-47fd7f4f#s5]]): two of the four `edge_lines_removed` writers are unpinned (the prompt_recall hook's row and the mod push's own row): deleting either line fails nothing | `47fd7f4f:src/refmatrix/cli/memory_cmds.py:1280` (`memory_recall`); `47fd7f4f:src/refmatrix/verbs.py:1642` (`memory_recall`) | introduced by green-342 (`df9df0f4`); RED pinned scan and session_start only | folded into 34.2's B1 round: bsd-342's probes A and B (`tests/test_bsd342_probe.py`, `7d8f3946`) as cases of `tests/test_verbs_memory_recall.py` (red-342 A2) | recall, push, telemetry, test | fixed `396dd049` (red-342 A2's pins, through the 34.2 merge) | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-706 | bsd-342 S6 ([[bsd-342-47fd7f4f#s6]]): green-342's M5 ("amended_by attached but not printed") is not equivalent: `rmx memory recall --session-start --json` prints `amended_by` under it (`bsd-342-probe-m5`: "E assert 'amended_by' not in {'amended_by': ['b325_amend_note'], ...}") and no test kills it | `47fd7f4f:src/refmatrix/supersede.py` (`SupersedeView`) | introduced by green-342's mutation table reading M5 as equivalent | folded into 34.2's B1 round: probe D as a case of R3's session_start test (red-342 A2) | supersede, recall, json, test | fixed `396dd049` (red-342 A2's `[json]` pin, through the 34.2 merge) | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-707 | bsd-342 S7 ([[bsd-342-47fd7f4f#s7]]): a new comment defers to "plan-34 slice 6", which has no task spec or AC yet | `47fd7f4f:src/refmatrix/supersede.py:23` (`<module>`) "Until plan-34 slice 6 folds amendments, a pushed amended memory does not say it is amended" | introduced by green-342 (`df9df0f4`) | folded into 34.2's round: the comment cites `plan-34-negation#g6` until slice 6's spec exists (green-342 A1) | supersede, deferral, comment | fixed `cb5d473f` (green-342 A1, through the 34.2 merge) | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-708 | bsd-634 C-M1 ([[bsd-634-f44fe83c#confirm]], 2026-12-08, pass 2 at `64aa31b4`): the class guard's walker misses an alias of `_daemon_bind` itself (`g = _daemon_bind; with g(d)` is not named); no code uses that form | `6984b166:tests/test_daemon_liveness.py:751` (`_unbounded_writer_waits`) "elif (isinstance(c, ast.Call) and isinstance(c.func, ast.Name) ⏎ and c.func.id == \"_daemon_bind\"):" | introduced by d3a6b49c (red-634's walker): it matches the call by its literal name; aliases are modelled for `_read_with_fallback`'s wait, not for the binder | none yet (seen once, L599): resolve a Name bound to `_daemon_bind` before matching, with a plant | guard, daemon, writer-lock, alias | open | 1 | test-isolation | `none` / n/a / novel | prose-only |
| bug-709 | bsd-634 C-M2 ([[bsd-634-f44fe83c#confirm]]): `PRIVATE_OP_RUN`'s six bug-634 entries give the op `_HELD_WRITER`, a pre-held `threading.Lock`, in place of `d._store_lock`; it has no row in `workflow/test_mock_registry.md` | `6984b166:tests/test_read_path_partition_and_budget.py:298` (`<module>`) "_HELD_WRITER = threading.Lock()" | introduced by 2f998936 (fix-634 A1): a stand-in lock for the writer rather than holding the daemon's own `_FairLock` from the test; rule 4 wants a real held state or a registered fake | none yet (seen once, L599): hold the shell's own lock from the test, or register the stand-in | test, mock-registry, writer-lock | open | 1 | test-isolation | `none` / n/a / novel | prose-only |
| bug-710 | bsd-265 M1 ([[bsd-265-d48720ad#m1]], 2026-12-08, 26.5's pass at `d48720ad`): the never-overwrite is check-then-replace: `apply_moves` (and the rollback's `_restore`, `_move`) test `dst.exists()` then `os.replace`, so a target created in that window is overwritten silently (code-read, not raced) | `d48720ad:src/refmatrix/memory_organise.py:643` (`apply_moves`) "if dst.exists() or dst.is_symlink():" | introduced by b90fa561 (green-265): an exists test before a replacing rename | none yet (seen once, L599): `os.link` then `os.unlink`, or `renamex_np(RENAME_EXCL)` | organise, move, race | open | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-711 | bsd-265 M2 ([[bsd-265-d48720ad#m2]], 2026-12-08, 26.5's pass at `d48720ad`): a save-state written to its old top-level path after its move is not listed (17 in the q3 loop): no `appeared`/`vanished` entry; the pair rule hides the stale copy and the next organised save removes it; nothing lost | `d48720ad:src/refmatrix/memory_organise.py` (`apply_moves`) locator: ambiguous (the walk after step 5) | introduced by b90fa561: the dir is flat until the marker (step 5), so a writer still writes the old path | none yet (seen once, L599): re-walk the top level after the marker and list what appeared | organise, save-state, listing | open | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-712 | bsd-265 M3 ([[bsd-265-d48720ad#m3]], 2026-12-08, 26.5's pass at `d48720ad`): a failed stage leaves a full copy of the memdir (552 files) under the backups dir, unnamed by the error (3 of 3 runs with a churning writer) | `d48720ad:src/refmatrix/memory_organise.py:449` (`stage`) "shutil.copytree(resolved, copy, symlinks=True)" | introduced by b90fa561: the copy raises without `_remove_copy` | none yet (seen once, L599): remove or name the partial copy on a failed stage | organise, stage, cleanup | open | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-713 | bsd-265 M4 ([[bsd-265-d48720ad#m4]], 2026-12-08, 26.5's pass at `d48720ad`): `OrganiseFailed` raised outside the verb's try (the lock open, `Git()`, the preview's stage) prints a 70-line traceback, not one line; on MCP it is no `VerbError`; nothing changed | `d48720ad:src/refmatrix/verbs.py` (`memory_organise`) locator: ambiguous (three raise sites before the try) | introduced by b90fa561: the try starts after the lock, git and stage steps | none yet (seen once, L599): open the try before the lock | organise, traceback, verb-error | open | 1 | silent-failure | `none` / n/a / novel | prose-only |
| bug-714 | bsd-265 M5 ([[bsd-265-d48720ad#m5]], 2026-12-08, 26.5's pass at `d48720ad`): with `-p` or `RMX_PARTITION` set the bridge writes another partition than the one the verb repairs (`_bridge_partition` honours the override, `memory_partition(root)` does not), so `--check` stays red (code-read) | `d48720ad:src/refmatrix/cli/__init__.py:1765` (`_bridge_partition`) locator: ambiguous | introduced by b90fa561: two partition resolvers on one command; AC-1 says the resolved root's | none yet (seen once, L599): the bridge takes the verb's partition | organise, partition, bridge | open | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-715 | bsd-265 M6 ([[bsd-265-d48720ad#m6]], 2026-12-08, 26.5's pass at `d48720ad`): a busy daemon fails the organise bridge (`VerbBusyError` → `bridge: FAILED`, exit 1, the re-run line) where `#d2-daemon` says the bridge may defer; loud, the moves stand (code-read) | `d48720ad:src/refmatrix/verbs.py` (`_ingest_gmd_sync`) locator: ambiguous (`require_daemon`) | introduced by b90fa561: the apply lets busy through, the bridge's own `require_daemon` raises | none yet (seen once, L599): defer the bridge on busy, as the spec says | organise, bridge, busy | open | 1 | daemon-concurrency | `none` / n/a / novel | prose-only |
| bug-716 | bsd-g11a M1 ([[bsd-g11a-92b08e4b#m1]], 2026-12-08, G11a's pass at `92b08e4b`): the survive-word narrowing (bug-702's fix) drops `-survived` and `survived-x` as records; 0 real records use those spellings | `92b08e4b:src/refmatrix/checks.py` (`<module>`) locator: ambiguous (`_SURVIVE_RE`) | introduced by 394f3e61 (green-g11a A1) | none yet (seen once, L599) | checks, seen-failing, survivor | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-717 | bsd-g11a M2 ([[bsd-g11a-92b08e4b#m2]], 2026-12-08, G11a's pass at `92b08e4b`): a moved (renamed) summary reads as an added file, so its old `kind` and survivor lines count; summaries have been renamed 0 times | `92b08e4b:src/refmatrix/checks.py` (`_range_summaries`) locator: ambiguous | introduced by b8ed1112 (green-g11a): added-file detection without rename detection | none yet (seen once, L599): `--find-renames` on the range's file list | checks, seen-failing, rename | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-718 | bsd-g11a M3 ([[bsd-g11a-92b08e4b#m3]], 2026-12-08, G11a's pass at `92b08e4b`): a later `--head` judgment of an agent's merge, once that merge is on master, misreads its sides as the lead's (replay only) | `92b08e4b:src/refmatrix/checks.py` (`_branch_sides`) locator: ambiguous | introduced by b8ed1112: the trunk test reads the branch at judgment time | none yet (seen once, L599) | checks, fixed-is-reachable, head | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-719 | the lead (2026-12-08, after the 0940-CF1 merge `be363bf0`): a guarded task run takes ~14 min (green-0940cf-verify: 847 s), but lane-verify `#foreground` tells agents to run a lane as a foreground Bash call with `timeout: 600000`; chg-sw's `fix-699-guards` went past the cap into the background at its last lane start (tally unreadable at its limit), and chg-lc's `fix-g8-r2` was killed at the cap waiting for a mini slot with no log, yet counted as a start | `1ea2c76b:.claude/skills/lane-verify/SKILL.md:84` (`#foreground`) "A lane script runs as a foreground Bash call with `timeout: 600000`; never `run_in_background`" | introduced by be363bf0 (L608's default): the skill's rule was written for a ~1 min task run; L608 made every task run 13+ min longer and nothing re-checked the call shape | `1379742d` (fix-719, a change; branch `fix-719`): every lane start is a Bash call with `run_in_background: true`, watched inside the turn to the tally line (bug-487's never-end-the-turn kept): lane-verify 4.0.0 `#foreground` (id kept), the ch-builder and ch-runner overlays and their regenerated `-local` skills, `rmx-instructions.json`, operating-rules `#waiting`; a brief's `lane_runs` sizing is the lead's | lanes, guards, timeout, L608 | fixed `1379742d` | 2 | budget-latency | `none` / n/a / novel | prose-only (no check reads a call's `run_in_background`; bug-487's half is the SubagentStop stop check, L580) |
| bug-720 | the lead (2026-12-08): with both mini slots held by other agents' runs, `scripts/lane-mini.sh` waits for a slot up to `MINI_LANE_WAIT_S` (3600 s) and by design never falls back to a local run: chg-lc's `fix-g8-r2` was killed at the 10-minute Bash cap waiting (no log, counted as a start), red-265's r7 waited 10 min then ran local, red-cf2's `red-cf2-1` waited ~40 min while it polled in its turn; this machine's six local slots sat partly free | `9ac28cca:scripts/lane-mini.sh:15` (`<module>`) "all slots busy → waits, polling every 15 s," | introduced by e370c61d (the lanes' first commit, 2026-11-15: "Never falls back to a local run"); the hour's wait and the no-fallback rule were written for one or two agents, and two verify slots now serve every agent while lane-verify says prefer the mini | `4fe9a1a5` (fix-719 A3, a change): `MINI_LANE_WAIT_S` defaults to 120 s; past it, with the verify slots, `lane-mini.sh` execs `lane-local.sh` with the caller's args, said on stderr and on the log's head line (`fallback=mini: both mini verify slots busy for <n>s (bug-720)`); a run that names its slots (the nightly) still exits 4; the no-fallback comment replaced by why it was there and why it can go; lane-verify 5.1.0, the overlays and CLAUDE.md rule 9 follow | lanes, mini, slots, wait | fixed `4fe9a1a5` | 3 | budget-latency | `none` / n/a / novel | `tests/test_test_lanes.py::test_a_busy_mini_falls_back_to_a_local_slot`, `test_the_mini_lane_waits_briefly_by_default` (repo_guard) |
| bug-721 | bsd-265 c-s1a ([[bsd-265-d48720ad#confirm]], 2026-12-08, the confirm at `c1610b90`): after an apply the user committed, `rmx memory organise --rollback` stages the marker's removal with `git rm --cached`, but its printed commit names `.memory-layout` as a path; a path-limited commit takes the file from disk, where the rollback restored it, so the commit records `M .memory-layout` and the repo ends tracking a dotfile it never tracked before the apply (its bytes right; no memory or store row affected) | `c1610b90:src/refmatrix/verbs.py:2876` (`_organise_rollback`) "known = git.known()" | introduced by 2a1c5649 (green-265 A4, 265-S1's fix): the printed commit names every path git knows, a path just removed from the index included | none yet: the printed commit names only the paths whose staged state differs from HEAD, and none when nothing is staged (bsd-265's c-m2, the never-committed case, prints a commit that fails 'nothing added to commit') | memory-organise, rollback, git, commit | open | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-722 | chg-guards (2026-12-08, its own A1 measurement, `select` on master's split at `e831b2ad`): a diff of only `src/refmatrix/templates/**` (a skill's SKILL.md, VERSIONS.json) adds 34-39 guards but none that renders the packaged templates through code (`tests/test_repo_hooks_in_sync.py::test_bug170_*`, `test_this_checkouts_agents_reach_their_overlays`): a template change can merge with those guards never run | `e831b2ad:scripts/repo-guards.py:150` (`areas`) "def areas(spec: \"tuple[str, str]\") -> \"frozenset[str]\":"; `2363f6f6:scripts/repo-guards.py:172` (`changed_areas`) "def changed_areas(path: str) -> \"frozenset[str]\":" | introduced by e831b2ad (chg-guards, the guard split): a changed template text counts for the process area only, and the census counts no read under `src/` (the module under test), so no rule adds a code guard that renders it | fixed `2363f6f6`: `changed_areas`: a changed path under `src/` counts for the code area too (`areas` stays process for a guard's read of a template), used by `select` and line 2's why | guards, lanes, templates, selection | fixed `2363f6f6` | 1 | generated-config | `none` / n/a / novel | `tests/test_repo_guards.py::test_a_run_takes_the_guards_its_branch_diff_can_turn_red[template-text-only]` |
| bug-723 | bsd-cf2 C-S1 ([[bsd-cf2-e93951db]] `#confirm`, 2026-12-08, CF2's confirm at `32418aae`): the new PostToolUse enqueue loop keeps the last failing `rmx sync` exit status, not the worst; a stub exiting 3 then 2 records `exit 2`, while the comments at `hooks.py:390` and `:414` and green-cf2's summary say worst (the old code used `max(rc)`); only the failure row's `exit` field is affected | `32418aae:src/refmatrix/hooks.py:408` (`_claude_hook_block`) "`"rmx sync --enqueue-only -f \"$p\" \|\| s=$?; done; exit $s; }")`" | introduced by 81efefb7 (green-cf2 A1, cf2-B1's fix): the shell loop assigns the status on each failure | none yet: `\|\| { r=$?; [ "$r" -gt "$s" ] && s=$r; }`, or the comments say last | hooks, enqueue, exit-status | open | 1 | silent-failure | `none` / n/a / novel | prose-only |
| bug-724 | fix-667 (2026-12-09, `#vacuum-fatal` of its summary, on a fresh copy of the dev store's `catalog.read.duckdb` of 01:24): `rmx vacuum` step 3 raises `_duckdb.FatalException: FATAL Error: Invalid Input Error: Failed to delete all rows from index. Only deleted 187 out of 313 rows.` over 2,207,491 orphan `linkage_evidence` rows; on the live store that is a daemon fast-exit mid-vacuum | `9c791689:src/refmatrix/store.py:9184` (`Store.vacuum`) "\"DELETE FROM linkage_evidence WHERE entity_id NOT IN (SELECT id FROM entities)\"" | introduced: unknown; the evidence table's index has drifted from its rows (the ART-index drift of the 2026-06 daemon_index_drift memories), and bug-219's orphans make the delete large enough to reach it | none yet: an offline rebuild of `linkage_evidence` (the entities-index phantom repair's recipe) behind a backup, then bug-219's purge; until then no deploy step or schedule runs vacuum (no `schedule.json` exists, 2026-12-09) | vacuum, linkage_evidence, duckdb-index, fast-exit | open | 1 | daemon-concurrency | `none` / n/a / novel | prose-only |
| bug-725 | bsd-0940 S1 ([[bsd-0940-bbaee0c6#s1]], 2026-12-09, 0.94.0's release pass): a `rmxd.log` rotation (33.2 D7) closes the file object a private model `WorkerClient` holds as its stderr; its next spawn raises `ValueError: I/O operation on closed file` (probe: `set_stderr(fh); fh.close(); _ensure()`); a live worker's stderr goes to `rmxd.log.1`, then to an unlinked inode | `bbaee0c6:src/refmatrix/daemon.py:1126` (`Daemon._model_client`) "client = new_model_client(role, log=self._log, stderr=self.log_fh)"; `bbaee0c6:src/refmatrix/daemon.py:1063` (`Daemon._log`) "os.replace(path, path.with_name(path.name + \".1\"))" | introduced by eb7a87fc (green-332: `_log` closes the handle 05a8ce31 handed to the worker client) | none yet: the worker reads the daemon's current handle at spawn (a getter, or `set_stderr` on live clients at each rotation); a test rotates the log and respawns the worker | daemon, rmxd-log, rotation, model-worker | open | 1 | daemon-concurrency | `none` / n/a / novel | prose-only |
| bug-726 | bsd-0940 S2 ([[bsd-0940-bbaee0c6#s2]], 2026-12-09): `rmx daemon status --json` reads `running` from a bare `ping`: a SIGSTOPped daemon reads `"running": false` while the text form of the same command says `busy pid=… (alive, not answering yet …)` (probe) | `bbaee0c6:src/refmatrix/cli/daemon_cmds.py:590` (`daemon_status`) "\"running\": bool(pid and daemon_mod.ping(root))," | introduced by eb7a87fc (green-332); a bypass of the busy-is-not-absent class fix (`discovery.daemon_status`) | none yet: `discovery.daemon_status(root, retries=0)` and a `state: up\|busy\|absent` field; the SIGSTOP case as its test | daemon-status, busy-absent, json | open | 1 | daemon-concurrency | `bsd-pattern-busy-is-not-absent#rule` / definition / check-gap | prose-only |
| bug-727 | bsd-0940 S3 ([[bsd-0940-bbaee0c6#s3]], 2026-12-09): the verb host checks an open empty-wait count's window only on the same session's next wait, so an ended session's count is held until the host stops; a hard kill loses every ended session's count, while `flush_wait_counts` and 33.2 D9 say "at most one window's count" | `bbaee0c6:src/refmatrix/verbs_host.py:812` (`Handler._row`) "stale = w is not None and now_m - w[\"t0\"] >= _wait_window_s()"; `bbaee0c6:src/refmatrix/verbs_host.py:793` (`Handler.flush_wait_counts`) "\"\"\"The host's stop: every open count is written (a hard kill loses at most one" | introduced by eb7a87fc (green-332, D9) | none yet: each wait flushes every entry past its window, or the docstring and D9 state what holds (text before the 0.94.0 cut) | telemetry, bus-wait, verb-host, counts | open | 1 | silent-failure | `none` / n/a / novel | prose-only |
| bug-728 | bsd-0940 S4 ([[bsd-0940-bbaee0c6#s4]], 2026-12-09): the bare-anchor noise judge runs only inside a GMD ingest over the concepts it touched, and reads every NULL-weight `mentions` as a wikilink, though `ingest.py` (SQL body refs, pseudo type refs) and the daemon's learned grep hit write NULL-weight `mentions` too; a concept marked while wikilink-only stays hidden from scan-prompt, the primer and default `neighbors` after code links it, until a GMD doc citing it is re-ingested (probe: `zork_fn` stays noise 1 after `rmx ingest .`) | `bbaee0c6:src/refmatrix/ingest_gmd.py:1880` (`judge_bare_anchor_noise`) "f\"  AND NOT (lt.name = 'mentions' AND el.weight IS NULL)) \""; `bbaee0c6:src/refmatrix/ingest_gmd.py:2696` (`ingest_gmd_paths`) "_m, _u = judge_bare_anchor_noise(store, bare_anchor_cids, touched_cids)" | introduced by 761d9b05 (fix-667, the two-way judge of 55d29d34 judges a GMD ingest's own set) | none yet: re-judge a marked concept when any producer links it (or over every marked concept at a derive's end) and tell producers apart by evidence, not weight; the docstring's "one that gains another producer's link is unmarked" scoped before the cut | gmd, noise, wikilink, scan-prompt | open | 1 | graph-consistency | `none` / n/a / novel | prose-only |
| bug-729 | bsd-0940 S5 ([[bsd-0940-bbaee0c6#s5]], 2026-12-09): the deploy's re-derive `rmx reingest --force --no-sessions` clears every tracked stamp of the project and memory partitions without the vacuum `clear_tracked_stamps` requires first (96 of 3,751 tracked paths on the dev store's copy are missing on disk, all under littlebig clones; vacuum is broken, bug-724), and POP 6b's "~22 min" is fix-667's in-process GMD leg at 761d9b05, not the command | `bbaee0c6:src/refmatrix/cli/__init__.py:1383` (`reingest`) "r = _store(write=True).clear_tracked_stamps()"; `bbaee0c6:workflow/pop/queue/6b.md:14` (`<module>`) "the deploy re-derives GMD with `rmx reingest --force --no-sessions`" | introduced by 32f5360e (fix-667's `#rederive` and the 6b deploy text) | none yet: the deploy text names the 96 and removes them first (`rmx forget --like '/Volumes/littlebig/%'`, backed up) or accepts them, and says the command's time is unmeasured (text before the cut) | deploy, reingest, vacuum, stamps | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-730 | bsd-0940 S6 ([[bsd-0940-bbaee0c6#s6]], 2026-12-09): the limits hook resolves a relative brief path against the dev tree (`brief_path_of`), not the launch row's clone, while L610 commits amendments only to the clone's brief: for the 11 launches with a relative brief (every dispatch since fix-541, bsd-0940 included) the L612 round cap never counts a clone amendment and a clone `- **Raise` lifts nothing; the brief skill says "The limits hook counts the same entries" | `bbaee0c6:src/refmatrix/agent_limits.py:346` (`brief_path_of`) "return p if p.is_absolute() else Path(root).parent / p" | introduced by 7f9abad1 (green-1m); made load-bearing by 826215b4 (chg-rounds, L612) and L610 | none yet: a relative brief resolves against the launch row's `clone` when it names one; a test on a clone amendment and a clone raise; the brief skill's sentence holds after (text before the cut either way) | agent-limits, rounds, briefs, clones | open | 1 | other | `none` / n/a / novel | prose-only |
| bug-731 | bsd-0940 S7 ([[bsd-0940-bbaee0c6#s7]], 2026-12-09): the SubagentStop refusal (L580 (1)) has no bound: it never reads `stop_hook_active` or counts refusals, so a run whose end reaches neither the agent transcript, the envelope's `background_tasks` nor the parent's queue refuses every stop, past the agent's limits too (read, not probed; live at 0.94.0's deploy) | `bbaee0c6:src/refmatrix/cli/state_cmds.py:777` (`handoff_agent`) "reason, problems = agent_ledger.stop_check(d)" | introduced by 2eb6b3b2 (chg-lc) | none yet: after N refusals for the same run set, or `stop_hook_active` with no new transcript line, allow the stop with a counted problem naming the run | hooks, subagent-stop, background-runs | open | 1 | other | `none` / n/a / novel | prose-only |
| bug-732 | the 0.94.0 full suite (full-0940 at `ba6a285a`, rmxtest7; reproduced on mini, lead-0940-rel-ba6a285a; all pass at `rmx--v0.93.2`, lead-0940-base-0932): five tests in 33.2's area fail: `test_agent_context_usage.py::test_u1_agent_usage_prints_the_same_counts_with_held_out_rows` E `AssertionError: AC-8: lines changed by held_out rows: ['lifetime rows (rollup + raw): query.log 0, cli.log 0, recall-events.jsonl 4; ...']`, `::test_u1_agent_usage_folds_out_used_events_of_held_out_rows` (B4, the same line), `test_context_cost.py::test_instructions_view[hook-failures]` E `assert (4, 1, 1, 1) == (4, 2, 1, 1)` (dispatcher 1), `test_pointer_error_surfacing.py::test_ac4b_xiii_brace_prose_to_scan_prompt_is_not_an_error` and `::test_ac4b_xiii_text_key_envelope_on_scan_prompt` E `assert [None] == ['abc']` (query.log's scan row has no body since 33.2 AC-12) | `ba6a285a:src/refmatrix/telemetry.py` (`read_query_log` and the agent-usage lifetime line); the hook-failures view; `ba6a285a:tests/test_pointer_error_surfacing.py:571` (`test_ac4b_xiii_text_key_envelope_on_scan_prompt`) "r = rmx([\"scan-prompt\"], X, input=json.dumps({\"text\": \"abc\"}))" | introduced by the 33.2 merge (`47f8baf2`; `ec0067ad` added the lifetime line); its tasks ran their own tests, so the release suite is the first run of these | fix-0940a `63fd8a0c`, `4cb177c7`: `retention.lifetime_split` keeps task U1's hold-out arm out of `--agent-usage`'s lifetime line and says it on its own lines (`held_out`, `used events of held_out rows`), by `telemetry.hold_out_arm` / `hold_out_counts`, now the one rule of the fold and the line, so `retention` holds no predicate (AC-7's reader guard) (product); `instructions_lines` prints every kind of `FAILURE_KINDS` (CF2's `skew` was dropped from the text line, product); `test_instructions_view[hook-failures]` wants dispatcher 1, skew 1 (CF2 D4b, Q-d = Q297 (a): the fixture's `No such command` row is `skew`; test, by ruling); the two AC-4b (xiii) scan-prompt tests read the prompt through `body_sha256` and `body_len` (33.2 AC-12; test, by ruling); hook-failures' cause is CF2 (`69b348ef`), not 33.2 | telemetry, retention, release-suite | fixed `63fd8a0c`, `4cb177c7` (fix-0940a, merged 2026-12-09) | 1 | other | `none` / n/a / novel | the five tests |
| bug-733 | the 0.94.0 full suite (as bug-732): nine memory-bridge tests fail at `ba6a285a` and pass at `rmx--v0.93.2`: `test_bridge_move_safety.py::test_s1_unreadable_marker_refreshes_the_move_and_names_the_marker` E `rmx ingest-gmd --as-memory ...: exit 1 ... the .memory-layout marker is unreadable (JSONDecodeError ...)`, `::test_m3_ancestor_marker_does_not_turn_on_the_path_aware_gate`, `::test_ac4c_daemon_leg` (the skip line does not name the dropped copy), `test_memory_bridge.py::test_s3_daemon_sync_op_returns_the_skip_count_to_the_caller` E `assert 0 == 5` (no skipped count in the op result) and two `test_fu_skips_*` (the same), `test_rule_docs_in_graph.py::test_c_the_bridge_op_lands_memories_under_a_dot_claude_path` E `assert set() >= {...}`, `test_mcp_memory_recall_routing.py::test_root_decodes_projects_slug_to_project_store` and `::test_root_from_projects_slug_no_match_returns_none` E `TypeError: <lambda>() got an unexpected keyword argument 'include_caller'` | the bridge (`ingest_gmd_paths` as memory, the daemon's bridge and sync ops, `memory_layout.py`); `include_caller` from `b90fa561` (green-265) | three causes, read from the diffs (no bisect): (A) introduced by `eb7a87fc` (green-332, 33.2 D7, merged `47f8baf2`): `_run_ingest_gmd_body`'s per-phase counter `skipped: dict = {}` shadowed its `skipped` parameter, so every op result carried `skipped: 0` and no paths (5 tests); (B) introduced by `b90fa561` (26.5, merged `2cef755a`): two `discover_roots` stubs lack the new `include_caller` keyword; (C) introduced by `b90fa561` (26.5 AC-7): `cli/ingest_cmds._memdirs_of_targets` refused the bridge on `memdir_of`'s unreadable-marker error (test_s1), and AC-7's nearest-marker rule placed test_m3's `projects/` as the memdir | fix-0940b: (A) the counter renamed `unchanged_skips`; (B) the stubs take `**_kw`; (C) `MemoryLayoutError.memdir` places the target at the bad marker's dir (the bridge names it in `marker_errors`, exit 0; `memdir_of` still raises), and test_m3's fixture moved under a tmp HOME's `~/.claude/projects` (the lead's ruling, 26.5 AC-7) | memory-bridge, skip-count, release-suite | fixed `5b12e15a`, `7d574044` (fix-0940b, merged 2026-12-09) | 1 | silent-failure | `none` / n/a / novel | the nine tests |
| bug-734 | the 0.94.0 full suite (as bug-732): `test_gmd_attributes_sections_views.py::test_every_report_counter_reaches_every_route[wikilink_edges]` E `AssertionError: wikilink_edges: report() prints it, and it has no plant and no exemption here; give it a real input on rmx sync and rmx ingest (ROUTE_PLANTS) or a reason (ROUTE_EXEMPT)`, and the same for `anchor_noise_marked` and `anchor_noise_unmarked`; with the plants (fix-0940c-r1 at `b80f56cc`): E `rmx sync (plant wikilink): no 'bare-anchor concepts marked noise: 1, unmarked: 29'-shaped line for anchor_noise_marked` and `background sync_files (plant wikilink): no ` anchor_noise_marked=<n>` token`, the same for `anchor_noise_unmarked` (the `rmx ingest` route passed) | `ba6a285a:src/refmatrix/ingest_gmd.py:1876` (`judge_bare_anchor_noise`) "    con = store._connect()"; `ba6a285a:src/refmatrix/sync.py:427` (`sync_files`) "    with s.transaction(), s.deferred_links():" | two: (1) the census had no plant for fix-667's three `IngestStats` counters; (2) a product bug the plants found: `rmx sync` and the background flushes hold `Store.deferred_links()` around the GMD pass, so `judge_bare_anchor_noise` read `entity_links` before the pass's wikilink `mentions` and `denotes` were in it, and marked or unmarked nothing on those routes (bare-anchor concepts never became noise on the live store's main write path); introduced by fix-667 (`32f5360e`), whose test ran only `rmx ingest-gmd` (no buffer) and whose final run's guards did not include this census | fix-0940c: `ROUTE_PLANTS` + `PLANTS` `wikilink` / `noise-unmark` (a prose `[[wb#q-r]]` that resolves; then a body term `q_r`), exact counts 1 on sync, ingest and background; `Store.flush_deferred_links` (one `_write_buffered_links` shared with the scope's exit) called first in `judge_bare_anchor_noise` | ingest-gmd, report-counters, census, deferred-links, noise | fixed `b80f56cc`, `a720af88` (fix-0940c, merged 2026-12-09) | 1 | graph-consistency | `Store.deferred_links` docstring ("callers that query their own writes mid-scope would miss them"; `Store.link_denotes` reads names for the same reason) / unknown-transcript / check-gap | the census test (`test_every_report_counter_reaches_every_route[anchor_noise_marked]`, `[anchor_noise_unmarked]` on the sync and background routes) |
| bug-735 | the 0.94.0 full suite (as bug-732): `test_store_identity.py::test_ac1_the_schema_export_is_the_spec_shape_and_its_hashes_are_the_spec_hashes` E `AssertionError: rmx_rules_fire` (extra field `'lane'` against the spec's shape) | `ba6a285a:tests/test_store_identity.py:252` (`test_ac1_the_schema_export_is_the_spec_shape_and_its_hashes_are_the_spec_hashes`) "                          "hub_actions", "hub_clamped"}, e["name"]       # a3 (L443): the hub's data" | the test's closed key set; `215cd81f` (fix-cc, bug-638) added `Verb.lane`, a `@verb` field the host reads, to the export and its hash only where set (`rmx_rules_fire`), which task 24.1 R1 (`#r1`: the `@verb` fields join the entry when they land) and POP row cc ("its `Verb.lane` field accepted") make the contract; introduced by `215cd81f` | fix-0940c: the test takes `lane` as an optional key, present exactly when `Verb.lane` is set, and checks its value; the export and the hashes unchanged (product right, test wrong by the ruling) | store-identity, schema, spec-hash | fixed `b80f56cc` (fix-0940c, merged 2026-12-09) | 1 | other | `none` / n/a / novel | the test |
| bug-736 | full-0940 (2026-12-09): `tests/test_memory_bridge.py::test_bridge_does_not_take_a_non_memory_job_as_its_report` passes but takes 11-18 minutes: it holds a job open with a 350-file GMD ingest on the real embed and rerank workers and `RMX_BRIDGE_WAIT_S=120`; the full suite stalled 13 minutes on it (06:12-06:25) | `ba6a285a:tests/test_memory_bridge.py:223` (`test_bridge_does_not_take_a_non_memory_job_as_its_report`) | introduced: unknown | none yet: hold the job open with a gate, not a big dataset (CLAUDE.md test-discipline rule 6) | test-speed, real-wait | open | 1 | test-isolation | `none` / n/a / novel | prose-only |
| bug-737 | the user (2026-12-09, after the 0.94.0 deploy): every PreToolUse in the running session reads `rmx: PreToolUse: rules unavailable, the call is allowed (failure 35): SchemaMismatch: schema mismatch for rmx_rules_fire: the request carries 73cfbee592ce64aaaff708265ba93614a49d7caaa652300d39e7f01ca101e621, this daemon serves a076a46c287a48e3671019f29d1da4f15e12f4fa807e74ee99ff536236ab9578; nothing ran`: the live session's mod reports 0.94.0 (`rmx mod status`) but still sends 0.93.2's verb hash (`73cf…` is `rmx--v0.93.2:mod/src/generated/verbs.ts`), so every rule fails open until the session restarts | `d688ca51:mod/src/handshake.ts:12` (`<module>`) "import { TOOLS, VERB_HASHES } from './generated/verbs.ts'"; `d688ca51:.claude/skills/release-deploy/SKILL.md:133` (`<module>`) "mod by its next turn after the fast-forward, else the next session takes it. A dev copy given by" | introduced: unknown; the live reload takes the new `version.ts` but keeps the imported `generated/verbs.ts`, and fix-cc (`215cd81f`) changed `rmx_rules_fire`'s schema in this release | none yet: restart the session (the workaround); the reload re-imports the generated module, or a hash mismatch on rules fails the reload loudly instead of open; the skill's sentence is scoped until then | mod, reload, schema-hash, fail-open | open | 1 | generated-config | `none` / n/a / novel | prose-only |
| bug-738 | the lead (2026-12-09, 0.94.0 deploy step 6): in six fleet repos `rmx install-hooks --check` read `hooks drift` (the 0.94.0 `lockf` wrapper) with no `local edit`, and `--apply` left it: `skip .../.claude/settings.json (already has rmx hooks; pass --force to replace)`; only `--apply --force` wrote it, and that also replaced each `.refmatrix/CLAUDE.md` (backed up); the release-deploy skill says `--apply` writes what is out of sync or stale and `--force` is only for edits being dropped | `813f3560:.claude/skills/release-deploy/SKILL.md` (`<module>`) "6. Per fleet repo: `rmx install-hooks --check`, then `rmx install-hooks --apply` (it writes" | introduced: unknown | none yet: `--apply` replaces a generated hooks block that drifted (only rmx's own entries), or the skill names `--force` for hook drift | install-hooks, deploy, docs | open | 1 | generated-config | `none` / n/a / novel | prose-only |
| bug-739 | the lead (2026-12-09, the littlebig cull, `removed=59 skipped=5 failed=5`): `scripts/littlebig-clones.sh archive` archived and removed `refmatrix-bsd-350` before the five git worktrees it held (`bsd-350c`, `bsd-677`, `bsd-680`, `bsd-g4`, `bsd-sw`), so each worktree's bundle failed with `fatal: not a git repository: (null)` and they were kept as orphans with no repo; the lead tarred each whole into the archive (`<name>/worktree.tgz`) and removed it | `bbaee0c6:scripts/littlebig-clones.sh` (`<module>`) "#   scripts/littlebig-clones.sh archive INV.tsv [KEEP ...]" | introduced: unknown; the inventory lists a worktree as its own clone and the archive order is the inventory's | none yet: archive a clone's linked worktrees (`git worktree list`) before the clone, or refuse a clone whose worktrees are not in the keep list | littlebig, clones, worktree, archive | open | 1 | other | `none` / n/a / novel | prose-only |
| bug-740 | the lead (2026-12-09, `docs/context_samples/2026-12-07-startup-67d35b17.txt`): the startup context holds `.refmatrix/PRIMER.md` twice, once in the instruction files ("generated 2026-12-06 22:50") and once as "Note: /Users/tholley/claude_tools/refmatrix/.refmatrix/PRIMER.md changed on disk since you last read it" ("generated 2026-12-07 17:13"), 8,456 B more per startup; any later regen re-sends it in every open session that imported it | `5f84891b:src/refmatrix/hooks.py:471` (`_claude_hook_block`) "\"rmx primer --out '\" + str(refmatrix_root / \"PRIMER.md\") + \"' >/dev/null\","; `5f84891b:CLAUDE.md:17` (`<module>`) "@.refmatrix/PRIMER.md" | Claude Code reads a CLAUDE.md `@` import at load, before SessionStart hooks run, and tracks it as a read file; the SessionStart hook's background `rmx primer --out` then rewrites it, so the changed copy is sent again; introduced by `f96fda85` (the import, 2026-08-25) with the startup regen | chg-primer (L625): a `primer_context` hook flag (`HOOK_FLAG_DEFAULTS`, the stamp, `install-hooks --primer-context`) renders a SessionStart entry of its own (`startup\|resume\|clear\|compact`, `hooks._primer_context_cmd`) that prints `PRIMER.md` with no `rmx` process, cut at 9,000 B at a line with a count line, a missing file printing nothing and an unreadable one counted; `install-hooks --apply` decides an unrecorded flag from the root CLAUDE.md line and removes the line, backed up first (skipped, and said, while the settings write is), and `--check` names a CLAUDE.md that still imports it (`hooks.check_primer_import`); this repo's CLAUDE.md lost the line and its settings were regenerated | primer, hooks, session-start, context, tokens | fixed `a00a37d6` (chg-primer: Part A `0680378e`, `2db57236`; form S `a00a37d6`; merged at the lead's merge of `dd8a52ed`) | 1 | generated-config | `none` / n/a / novel | `tests/test_hook_wiring.py::test_primer_context_replaces_the_claude_md_import` (import, no-import, check-drift, cut) |
| bug-741 | the lead (2026-12-09, 0.94.0 deploy step, 35.0's rebuild check after `rmx reingest --force`, `workflow/review-output/check-attr-rebuild-0940.log`): `rebuild-parity: 29851 nodes compared, 14 stale files skipped`, exit 0, while `rmx stats --stale` says `no stale files`; 4 of the 6 skipped in `refmatrix` are memory files with no `tracked_files` row (`impression_bsd_parallel_auditors_one_tree.md`: mtime 10-01 16:46, its nodes' newest `updated_at` earlier that day), the other 8 are docs stale only in `sessions-refmatrix` (bug-423) | `04609fc3:scripts/check-attr-rebuild.py:132` (`_snapshot_rows`) "\"SELECT p.name, e.path, max(e.updated_at), max(CASE WHEN e.kind = 'doc' AND e.meta \"" | a file with no `tracked_files` row in a partition is judged by its entities' newest `updated_at`; the memory bridge writes no tracked row and does not rewrite a file whose content is unchanged, so a memory file whose mtime moved without a content change (an edit reverted, an `organise` move) is skipped as stale on every run and never compared; introduced by `546684b3` with the fallback | none yet: judge a file with no tracked row by its doc entity's `gmd_content_hash` against the file's, or have the bridge stamp what it skips | rebuild, check, memory, stale, 35.0 | open | 1 | graph-consistency | `none` / n/a / novel | prose-only |
