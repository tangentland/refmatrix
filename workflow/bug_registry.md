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
| bug-096 | 2026-10-08 | - | [rmx reingest --force on the refmatrix store (0.77.0, 2026-10-08 01:09-01:39) printed…](#bug-096) | open | - | 1 | silent-failure | - |
| bug-097 | 2026-10-08 | - | [rmx embed / the reingest embed pass / the as-memory drain fail with Error: timed out…](#bug-097) | open | - | 1 | budget-latency | - |
| bug-099 | 2026-10-14 | - | [A SIGKILL of the daemon mid-drain of the grep learn queue loses the drained batch…](#bug-099) | open | - | 1 | other | - |
| bug-100 | 2026-10-14 | - | [With two Claude sessions on one project, scan-prompt's STM enrichment…](#bug-100) | open | - | 1 | daemon-concurrency | - |
| bug-102 | 2026-10-14 | - | [_GREP_VALUE_FLAGS treats --context as taking a space-separated value, but BSD grep 2.6.0…](#bug-102) | open | - | 1 | retrieval-ranking | - |
| bug-103 | 2026-10-14 | - | [A background subagent's tool calls are recorded into the PARENT session's STM: during…](#bug-103) | recurring | - | 2 | memory-session | - |
| bug-104 | 2026-10-14 | - | [STM focus admits truncated identifiers from the agent's own inline scripts as concepts:…](#bug-104) | open | - | 1 | memory-session | - |
| bug-106 | 2026-10-14 | - | [Grep-learn evidence is written with a plain INSERT and no key: two identical learns…](#bug-106) | open | - | 1 | graph-consistency | - |
| bug-107 | 2026-10-14 | - | [Protected grep-learned rows are deleted outside plan-22's audited path: sync's GMD…](#bug-107) | open (scheduled →…) | - | 1 | graph-consistency | - |
| bug-119 | 2026-10-15 | - | [A facts.log line that is not valid JSON is dropped without a count or a log line by both…](#bug-119) | open | - | 1 | silent-failure | - |
| bug-120 | 2026-10-15 | - | [A LEGACY (pre-0.78.3, kindless) edge event resolves to different concept kinds on the…](#bug-120) | open (no production caller of…) | - | 1 | graph-consistency | - |
| bug-121 | 2026-10-15 | - | [bug-117 residue: on a facts.log written before 0.78.3, the legacy rule rebuilds DOC-held…](#bug-121) | open | - | 1 | graph-consistency | - |
| bug-123 | 2026-10-15 | - | [Store.rebuild_entities_indexes swallows a CHECKPOINT error with a bare except Exception:…](#bug-123) | open | - | 1 | silent-failure | - |
| bug-124 | 2026-10-15 | - | [replica merge never copies the derived tables (derive_, pagerank, coref_resolutions,…](#bug-124) | open | - | 1 | other | - |
| bug-125 | 2026-10-15 | - | [cli._root_from_projects_slug compares a RESOLVED cwd against an UNRESOLVED Path.home(),…](#bug-125) | open | - | 1 | generated-config | - |
| bug-136 | 2026-10-19 | - | [Store(read_only=True) on a store with NO snapshot silently resolves to the WRITER's own…](#bug-136) | open | - | 1 | daemon-concurrency | - |
| bug-151 | 2026-10-20 | - | [rmx refine accept <id> on a gmd-curator candidate raises KeyError: curator scan files…](#bug-151) | open | - | 1 | other | - |
| bug-152 | 2026-10-20 | - | [rmx refine reject <id> rejects a candidate in ANY status — an already-accepted candidate…](#bug-152) | open | - | 1 | other | - |
| bug-153 | 2026-10-20 | - | [rmx refine accept writes a PROJECT-scope memory into the partition named by…](#bug-153) | open | - | 1 | daemon-concurrency | - |
| bug-154 | 2026-10-20 | - | [gmd-curator candidate ids are gmd-{abs(hash((path, detail))) % 1010} — Python's…](#bug-154) | open | - | 1 | other | - |
| bug-165 | 2026-11-08 | - | [Bare-ack prompts ("a - next", "yes next") get ~500 tokens of unrelated savestate «NEXT»…](#bug-165) | open | - | 1 | retrieval-ranking | - |
| bug-167 | 2026-11-08 | - | [rmx grep -n "B0/group_key" file → Error: grep: BRE escape '/' is not supported (pass -E…](#bug-167) | open | - | 2 | retrieval-ranking | - |
| bug-169 | 2026-11-08 | - | [.venv-eval/bin/rmx install-hooks --apply --force in the dev tree (2026-11-08) →…](#bug-169) | open | - | 1 | generated-config | - |
| bug-180 | 2026-11-09 | - | [Every rmx grep call in cliquedb printed # rmx grep fallback via rg (cliquedb item 5, bus…](#bug-180) | open | - | 1 | graph-consistency | - |
| bug-182 | 2026-11-09 | - | [scan-prompt --timeout 5 (the UserPromptSubmit hook) overruns its 5 s: on 2026-11-08/09,…](#bug-182) | open | - | 1 | budget-latency | - |
| bug-185 | 2026-11-09 | - | [The live store's longest _store_lock holds are GMD re-ingests, not the sync --since runs…](#bug-185) | open | `7aed8df` | 1 | budget-latency | - |
| bug-186 | 2026-11-09 | - | [A facts.log replay drops entity_links tf weights the catalog holds: on the direct GMD…](#bug-186) | open | - | 1 | graph-consistency | - |
| bug-188 | 2026-11-09 | - | [A typo in a float env knob (e.g. RMX_HUB_=300s) makes a bare float(os.environ(...))…](#bug-188) | open | - | 1 | other | - |
| bug-189 | 2026-11-26 | - | [The rule that ENDS a cold-miss streak in recall.reprobe_shared_client is untested: with…](#bug-189) | open | - | 1 | test-isolation | - |
| bug-194 | 2026-11-10 | - | [Under load (~108), daemon.call(root, "ingest_gmd_status", timeout=10) raised…](#bug-194) | open | - | 1 | budget-latency | - |
| bug-201 | 2026-11-10 | - | [rmx sync (daemon route) never shows its (daemon) suffix: console.print(f"...…](#bug-201) | open | - | 1 | graph-consistency | - |
| bug-203 | 2026-11-10 | - | [With a daemon up, rmx sync -i <path> sends purge_path to the read-only replica, because…](#bug-203) | open | - | 1 | daemon-concurrency | - |
| bug-207 | 2026-11-10 | - | [The in-process rmx sync command never closes its _store(): a process that ran it keeps…](#bug-207) | open | - | 1 | daemon-concurrency | - |
| bug-208 | 2026-11-10 | - | [26.3's fail-closed save-state write is not atomic: handoff.compose_save_state writes…](#bug-208) | fixed (`168be0db`) | - | 1 | memory-session |  `tests/test_savestate_subfolder.py::test_bug208_guard_every_save_state_write_goes_through_the_atomic_helper` + the `test_bug208_*` part-way tests |
| bug-210 | 2026-11-10 | - | [Follow-ups from ch-bsd 26.2 r3 ((bsd-task-26.2-r3-remedy-b8f920a)) (MEH, merged GO):…](#bug-210) | open | - | 1 | silent-failure | - |
| bug-213 | 2026-11-11 | - | [rmx ingest-gmd --as-memory given a FILE or a SUBDIR of the memdir misjudges the 26.4…](#bug-213) | open | - | 1 | graph-consistency | - |
| bug-218 | 2026-11-13 | - | [reinforcement.py reads reinforces/contradicts edges reversed: it treats…](#bug-218) | open (suspected — channel is off…) | - | 1 | graph-consistency | - |
| bug-219 | 2026-11-13 | - | [linkage_evidence rows outlive the edges and entities they describe: of 36,121 rel:…](#bug-219) | open | - | 2 | graph-consistency | - |
| bug-220 | 2026-11-13 | - | [A memory dir ingested WITHOUT --as-memory (rmx ingest-gmd <memdir>, or any doc walk…](#bug-220) | open | - | 1 | graph-consistency | - |
| bug-221 | 2026-11-13 | - | [Re-ingesting a GMD doc whose rel: line CHANGED (e.g. derives-from → related-to) keeps…](#bug-221) | open | - | 1 | graph-consistency | - |
| bug-222 | 2026-11-13 | - | [rmx grep rejects a pattern that begins with - even after --: printf 'an---n' / rmx grep…](#bug-222) | open | - | 1 | retrieval-ranking | - |
| bug-223 | 2026-11-13 | - | [Store.content_rank's reinforcement boost (the RMX_BOOST_REINFORCE block, store.py…](#bug-223) | open | - | 1 | silent-failure | - |
| bug-226 | 2026-11-13 | - | [A daemon-down rmx reingest prints rmx: warning: memory-partition probe failed (… Binder…](#bug-226) | open | `1919764` | 1 | daemon-concurrency | - |
| bug-232 | 2026-11-14 | post-mod | [The tracked-catalog refusal gives store-shaped remedies to every caller (ch-bsd bug-212…](#bug-232) | open | - | 1 | generated-config | - |
| bug-233 | 2026-11-14 | - | [The STM digest's git milestones carry the wrong diffstat and the wrong label. Session…](#bug-233) | recurring | - | 2 | memory-session | - |
| bug-234 | 2026-11-14 | - | [rmx query returns an empty set, with no message, for a term whose concept does not…](#bug-234) | open | - | 1 | silent-failure | - |
| bug-235 | 2026-11-14 | - | [A saved PQL query using Count() crashes the MCP rmx_matrix verb's run action with…](#bug-235) | open | - | 1 | generated-config | - |
| bug-236 | 2026-11-14 | - | [PQL Difference(a, b, c) and Xor(a, b, c) silently drop every argument after the second…](#bug-236) | open | - | 1 | retrieval-ranking | - |
| bug-237 | 2026-11-14 | - | [Query cost: every DSL NOT rebuilds the whole partition's id set (SELECT id FROM entities…](#bug-237) | open | - | 1 | budget-latency | - |
| bug-238 | 2026-11-14 | - | [PQL never type-checks its arguments, so a bare name or a string where a bitmap belongs…](#bug-238) | open | - | 1 | retrieval-ranking | - |
| bug-243 | 2026-11-14 | - | [The installed scan-prompt hook (--rank ppr) rebuilds the whole adjacency on EVERY…](#bug-243) | open (scheduled →…) | - | 1 | budget-latency | - |
| bug-246 | 2026-11-14 | - | [len() of a pyroaring BitMap64 fragment counts every container (2.9 ms on the live…](#bug-246) | open (scheduled (plan-30 30.5,…) | `6676f39` | 1 | budget-latency | - |
| bug-247 | 2026-11-14 | - | [A rebuild from facts.log brings back purged evidence of a file that still exists:…](#bug-247) | open (scheduled →…) | - | 1 | graph-consistency | - |
| bug-248 | 2026-11-14 | post-mod | [Store.transaction() rolls back the catalog only: facts.log events appended inside it and…](#bug-248) | open (deferred: post-mod under…) | - | 2 | graph-consistency | - |
| bug-250 | 2026-11-14 | post-mod | [A path that does not exist is not refused on the verb / daemon-op ingest routes…](#bug-250) | open (deferred: post-mod under…) | - | 1 | graph-consistency | - |
| bug-251 | 2026-11-14 | - | [After 0.84.0's forced reingest the AC-6 recount (2026-11-15,…](#bug-251) | open | - | 1 | graph-consistency | - |
| bug-259 | 2026-11-15 | - | [dump_catalog_to_log (facts.log compaction) leaves orphan evidence out of the new log…](#bug-259) | open | - | 2 | graph-consistency | - |
| bug-260 | 2026-11-15 | - | [_apply_event_body does not apply rel_evidence_clear, so a replica keeps rel: evidence…](#bug-260) | open | - | 1 | graph-consistency | - |
| bug-261 | 2026-11-15 | - | [atlftpd's .refmatrix/ is untracked and NOT ignored (catalogs, STM rings, the helix…](#bug-261) | open | - | 1 | generated-config | - |
| bug-262 | 2026-11-15 | - | [_apply_event_body does not apply pending_refs_clear either (bug-260's sibling):…](#bug-262) | open | - | 1 | graph-consistency | - |
| bug-263 | 2026-11-15 | post-mod | [Removal manifests under .refmatrix/removal/ have no retention: nothing prunes them…](#bug-263) | open (post-mod) | - | 1 | other | - |
| bug-265 | 2026-11-15 | - | [Store.link_part_of writes part-of edges (memory → memory, from subject_ memories) with…](#bug-265) | open | - | 1 | graph-consistency | - |
| bug-266 | 2026-11-15 | post-mod | [The .sh twin: a protected learner doc row sits beside the ingest's code row for the same…](#bug-266) | open (post-mod) | `7ceedb4` | 1 | other | - |
| bug-281 | 2026-11-15 | - | [rmx grep without ripgrep counts a symlink's hits as 0: on the mini (no rg on PATH)…](#bug-281) | open | - | 1 | test-isolation | - |
| bug-282 | 2026-11-15 | - | [test_mcp_session_pointer::test_owner_is_the_nearest_claude_ancestor_when_claude_pid_is_un…](#bug-282) | open | - | 1 | test-isolation | - |
| bug-286 | 2026-11-15 | - | [In a DAEMONLESS process, concurrent calls on one SharedWorkerClient (possible since…](#bug-286) | open | - | 1 | daemon-concurrency | - |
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
| bug-321 | 2026-11-25 | - | [daemon.read_pid returns None ("not running") on ANY OSError reading the pid file, so a…](#bug-321) | open | - | 1 | silent-failure | - |
| bug-322 | 2026-11-25 | - | [After a deploy, the hub did not restart on the version handshake within 90 s (0.85.0 and…](#bug-322) | open | - | 3 | daemon-concurrency | - |
| bug-323 | 2026-11-25 | - | [rmx memory recall "<phrase>" --k 3 misses a memory whose body holds the phrase verbatim,…](#bug-323) | open | - | 1 | retrieval-ranking | - |
| bug-324 | 2026-11-25 | - | [enforce-test-to-file.sh blocks a command that only READS a test log whose name contains…](#bug-324) | open | - | 1 | generated-config | - |
| bug-327 | 2026-11-25 | - | [tests/test_task3_6_r9_remedy.py::test_no_site_words_a_daemon_transport_error_itself…](#bug-327) | open | - | 1 | silent-failure | - |
| bug-328 | 2026-11-25 | - | [tests/test_plan4_remedy.py::test_adoption_never_kills_a_busy_predecessor failed on the…](#bug-328) | open | - | 1 | test-isolation | - |
| bug-332 | 2026-11-26 | 0.93.0 | [ch-bsd i1b3 r1 probe p7 (2026-11-26): 12 parallel focus hook tool-pre captures under the…](#bug-332) | pending merge: fix on branch `fix-601` (`c5e32461`); the lead records `fixed` on master | `c5e32461` | 1 | memory-session | `tests/test_stm.py::test_parallel_threads_of_one_process_keep_every_write_to_one_session_file` |
| bug-333 | 2026-11-26 | - | [ch-bsd i1b3 r1 S3 (2026-11-26): <store>/stm/hook_failures.jsonl is never reaped and sits…](#bug-333) | open | - | 1 | silent-failure | prose-only |
| bug-337 | 2026-11-26 | - | [lead, 2026-11-26, while measuring load: /usr/bin/grep -rnHiF -e Used <root> at 100% CPU…](#bug-337) | open | - | 1 | budget-latency | prose-only |
| bug-339 | 2026-11-26 | - | [green-u1 verify u1-green-final-s1 (2026-11-26, load 16-18):…](#bug-339) | open | - | 1 | test-isolation | prose-only |
| bug-342 | 2026-11-26 | - | [red-h1c1, 2026-11-26 (while fixing bug-338): the hook render does not call…](#bug-342) | open | - | 1 | memory-session | prose-only |
| bug-343 | 2026-11-26 | - | [align-row5, 2026-11-26 (spec alignment, row 5): save-state's lint leg returns standing…](#bug-343) | open | - | 1 | silent-failure | prose-only |
| bug-346 | 2026-11-27 | - | [lead, 2026-11-27: 12 ch-bsd reports persisted since 2026-11-25 had no…](#bug-346) | open | `9ea57bc9` | 1 | docs-process | prose-only |
| bug-350 | 2026-11-27 | - | [green-311r6, 2026-11-27 (31.1 R6, F6): purge_entity's tracked_files delete never runs:…](#bug-350) | open | - | 1 | graph-consistency | - |
| bug-354 | 2026-11-29 | - | [bsd-311r6's confirm-lite on the R6 fold (((bsd-311r6-c-b780f4a4)) c-S1), from reading…](#bug-354) | open | - | 1 | memory-session | - |
| bug-355 | 2026-11-29 | - | [red-311r6, 2026-11-29 (R6 fold 2 RED, trap 1): rmx unlink --type depends-on adoc cdoc…](#bug-355) | open | - | 1 | other | - |
| bug-356 | 2026-11-29 | - | [bsd-i1d's confirm on the I1.d fold (((bsd-i1d-c-17d9d817)) M1, M2): (1) a…](#bug-356) | open | - | 1 | other | - |
| bug-371 | 2026-11-29 | - | [bsd-m3 (G32 confirm-lite, ((bsd-m3-g32-confirm-0d49675c)) m3-S3, m3-M1 to m3-M7): claims…](#bug-371) | open | - | 1 | docs-process | prose-only |
| bug-372 | 2026-11-29 | - | [probe-m2 (M2, ((measurement-m2-cross-partition-rel-2026-11-29)) C2c, C2e): a project…](#bug-372) | open | - | 1 | graph-consistency | prose-only |
| bug-373 | 2026-11-29 | - | [probe-m2 (M2, #incidental): for one unresolved rel: line the ingest report says…](#bug-373) | open | - | 1 | other | - |
| bug-385 | 2026-11-29 | - | [bsd-311 r1 M1 (((bsd-311-r1-2a88057d))): the lint skips a refused doc's own ((…)) and…](#bug-385) | open | - | 1 | other | prose-only |
| bug-386 | 2026-11-29 | - | [bsd-311 r1 M2 (((bsd-311-r1-2a88057d))): rmx ingest on a previously ingested doc that is…](#bug-386) | open | - | 1 | graph-consistency | prose-only |
| bug-390 | 2026-11-29 | - | [bsd-0890 r1 S4 (2026-11-29): an asked ledger row (instructions._row) carries no…](#bug-390) | open | - | 1 | other | prose-only |
| bug-395 | 2026-11-29 | - | [bsd-0890's confirm on 3d7f3102 (C1, OPEN 0890-c-C1, 2026-11-29): a subagent whose cwd is…](#bug-395) | open | - | 1 | other | prose-only |
| bug-396 | 2026-11-29 | - | [the lead, 2026-11-29 20:10 PST: build-h1c2 (a background subagent) sat 88 min on one…](#bug-396) | open | - | 1 | budget-latency | prose-only |
| bug-397 | 2026-11-29 | - | [the lead, 2026-11-29 20:09 PST: scripts/utilization.py watch reports slots: 1:busy ……](#bug-397) | open | - | 2 | other | prose-only |
| bug-398 | 2026-11-29 | - | [save-state, 2026-11-29 23:3x: MEMORY.md: STILL OVER the 24000-char budget at 25148 chars…](#bug-398) | fixed (`646c5941`) | `646c5941` | 3 | memory-session | test_memory_index_char_budget.py::test_… |
| bug-399 | 2026-11-30 | - | [tests/test_instruction_checks.py::test_registry_rule_waits_for_window_two fails on…](#bug-399) | open | - | 1 | docs-process | test_instruction_checks.py::test_regist… |
| bug-402 | 2026-12-01 | - | [agent-defs' report (2026-11-30): scripts/merge-master.sh merged the clone's local…](#bug-402) | open | - | 1 | docs-process | prose-only |
| bug-423 | 2026-12-01 | - | [D23's count at 29.5's merge (2026-11-30): after src/refmatrix/cli.py left the tree and…](#bug-423) | open | - | 1 | graph-consistency | prose-only |
| bug-426 | 2026-11-30 | - | [bsd-267 M2 (((bsd-267-257fe8f6#m2))): _op_memory_index_graph's writer fallback…](#bug-426) | open | - | 1 | daemon-concurrency | prose-only |
| bug-429 | 2026-11-30 | - | [bsd-267 M5 (((bsd-267-257fe8f6#m5))): AC-B3's "commit still lands" leg is not asserted…](#bug-429) | open | - | 1 | budget-latency | prose-only |
| bug-432 | 2026-11-30 | - | [bsd-0900's bug-417 confirm, MEH (((bsd-0900-r1-e01aaa82#confirm-bug417-meh))): the…](#bug-432) | open | - | 1 | test-isolation | prose-only |
| bug-438 | 2026-12-01 | - | [H1.c3's local pack skills compile but are not copied into .claude/skills/ (build-h1c3's…](#bug-438) | open | - | 1 | generated-config | prose-only |
| bug-439 | 2026-12-01 | - | [seen-failing counts def test_ lines inside string literals as added tests: the…](#bug-439) | open | - | 1 | docs-process | prose-only |
| bug-440 | 2026-12-01 | - | [The dev-tree merge gate fails…](#bug-440) | open | - | 1 | test-isolation | prose-only |
| bug-442 | 2026-12-01 | - | [bsd-h1c3 (partial, S2): an amended or superseding practice unit is compiled with its…](#bug-442) | open | - | 1 | silent-failure | prose-only |
| bug-443 | 2026-12-01 | - | [bsd-h1c3 (partial, S3): a plain GMD citation in a local unit (rel: amends ->…](#bug-443) | open | - | 1 | other | prose-only |
| bug-444 | 2026-12-01 | - | [bsd-h1c3 (partial, S4): the CLAUDE.md stance pair can land inside its YAML frontmatter…](#bug-444) | open | - | 1 | generated-config | prose-only |
| bug-445 | 2026-12-01 | - | [bsd-h1c3 (partial, MEH): a timed-out check exception test kills only sh and leaks the…](#bug-445) | open | - | 1 | budget-latency | prose-only |
| bug-446 | 2026-12-01 | - | [A commit check whose builtin the running rmx does not have is reported as a failure with…](#bug-446) | open | - | 1 | docs-process | prose-only |
| bug-447 | 2026-11-30 | - | [build-1j amendment 8 (2026-11-30): taking ch-test-engineer, ch-implementer and…](#bug-447) | open | `dc1e462d` | 1 | generated-config | prose-only |
| bug-448 | 2026-11-30 | - | [The 0.90.1 deploy's git merge --ff-only in ~/refmatrix (2026-11-30) ran the deploy…](#bug-448) | recurring | - | 3 | generated-config | prose-only |
| bug-449 | 2026-11-30 | - | [After the 0.90.1 deploy the global store reports "derive(global): gmd derived by code…](#bug-449) | open | - | 1 | memory-session | prose-only |
| bug-450 | 2026-11-30 | - | [POP row 4b (the builder and runner agent definitions, 0.90.0, deployed in 0.90.1) left…](#bug-450) | open | - | 1 | other | prose-only |
| bug-451 | 2026-11-30 | - | [The full suite takes ~90 min on the full-suite slot (full-0901 1:34:29; build-1j4's base…](#bug-451) | open | - | 1 | budget-latency | prose-only |
| bug-453 | 2026-11-30 | - | [The 1j4 merge (831a59b6, a test fold that moved 100 files' tests into 37 feature files)…](#bug-453) | open | - | 1 | generated-config | prose-only |
| bug-454 | 2026-11-30 | - | [seen-failing passes a row of test_foo and AC-3 (short name, file in its section) and a…](#bug-454) | open | - | 1 | test-isolation | prose-only |
| bug-455 | 2026-11-30 | - | [seen-failing reports "names no error" for a line naming its mutant and log (b6551c53…](#bug-455) | open | - | 1 | docs-process | prose-only |
| bug-458 | 2026-11-30 | - | [bug-424/425/427/428/430/433/434/435 read open though fixed in 8982e089; bug-388 reads…](#bug-458) | open | - | 1 | docs-process | prose-only |
| bug-459 | 2026-11-30 | - | [RMX_SS_GRAPH_TIMEOUT_S=abc raises ValueError: could not convert string to float: 'abc'…](#bug-459) | open | - | 1 | budget-latency | prose-only |
| bug-460 | 2026-11-30 | - | [After the 0.90.1 deploy's serial rmx reingest --force (2026-11-30,…](#bug-460) | open | - | 1 | graph-consistency | prose-only |
| bug-463 | 2026-11-30 | - | [The fourth save-state of session 32c160d3 (2026-11-30, rmx save-state after 67441679)…](#bug-463) | open | - | 1 | silent-failure | prose-only |
| bug-465 | 2026-12-01 | - | [Row 1m's AC-11 probe (green-1m, a real claude -p foreground agent): all 6 calls counted,…](#bug-465) | open | - | 1 | other | tests/test_agent_limits.py (background… |
| bug-468 | 2026-12-01 | - | [the process texts still say a bug fix's brief NAMES its tests and the agent writes them…](#bug-468) | open | - | 1 | docs-process | prose-only |
| bug-469 | 2026-12-01 | - | [merging master into a task clone trips fixed-is-reachable on bug-registry rows the merge…](#bug-469) | open | - | 2 | generated-config | prose-only |
| bug-471 | 2026-12-01 | - | [24.0's hook-cost harness (green-240's runs, 2026-12-01) wrote into the user's LIVE…](#bug-471) | open | `5ae44cea` | 2 | test-isolation | prose-only |
| bug-479 | 2026-12-01 | - | [tests/test_import_layering_census.py::test_a_member_reads_the_core_late_and_holds_no_glob…](#bug-479) | fixed (`a5ac0e64`) | `a5ac0e64` | 1 | generated-config | tests/test_import_layering_census.py::t… |
| bug-480 | 2026-12-01 | - | [a brief's `limits: … lane_runs=0` passes the dispatch hold (it checks only that the line…](#bug-480) | open | - | 1 | docs-process | prose-only |
| bug-483 | 2026-12-01 | - | [`<store>/curator_said/<session>.sha` (bug-476's state) gains a file per session; nothing removes…](#bug-483) | open | - | 1 | other | prose-only |
| bug-484 | 2026-12-01 | - | [`tools/split_maps/cli.json` lists under `focus_cmds` the eight helpers 24.2a moved to `stm_capture`…](#bug-484) | open | - | 1 | docs-process | prose-only |
| bug-485 | 2026-12-01 | - | [write ops dialled without `write=True` (embed_start, ingest_path_start, subject_upsert, the rmx_memory writes…) say busy, not not-confirmed…](#bug-485) | open | - | 1 | daemon-concurrency | prose-only |
| bug-486 | 2026-12-01 | - | [the seen-failing check names at most 5 unnamed tests per run and does not read a notes row's `..._` short names…](#bug-486) | open | - | 1 | docs-process | prose-only |
| bug-487 | 2026-12-01 | - | [a teammate idle on its own background lane runs is never woken by their task-notifications; red-0904fix sat 2 h after both runs ended…](#bug-487) | fixed (`9879f7c4`) | - | 3 | other | tests/test_agent_limits.py::test_watch_stops_on_an_agent_idle_on_a_queued_completion |
| bug-488 | 2026-12-01 | - | [`lane_runs=N` stops an agent at the START of its Nth lane run: every tool but SendMessage is denied, so it cannot poll, read or kill the run it was allowed to start…](#bug-488) | open | - | 1 | other | prose-only |
| bug-489 | 2026-12-01 | - | [`test_repo_guards::test_every_repo_wide_scanner_carries_the_repo_guard_mark`: 4 tests read the repo tree without `@pytest.mark.repo_guard` (process-v2-texts, row 1l)…](#bug-489) | open | - | 2 | test-isolation | tests/test_repo_guards.py |
| bug-490 | 2026-12-01 | - | [`test_instruction_dispatch::test_prefilter_starts_no_process[subagent-miss]`: a non-matching subagent call starts `rmx rules fire --event PreToolUse`…](#bug-490) | open | - | 1 | generated-config | tests/test_instruction_dispatch.py |
| bug-491 | 2026-12-01 | - | [a teammate's final report (full-0904, 18:36) reached the lead ~2 h late, after a pending AskUserQuestion; the lead read it from its transcript first…](#bug-491) | open | - | 1 | other | prose-only |
| bug-492 | 2026-12-01 | - | [the dev tree's generated hooks call `rmx handoff nudge` / `rmx handoff agent` (1k, master only); `~/bin/rmx` is 0.90.3, so they fail on every prompt and agent stop: 70 + 42 failures, and 0.90.4 (cut from 0.90.3) does not clear them…](#bug-492) | recurring | - | 3 | generated-config | tests/test_hook_wiring.py::test_agent_c… |
| bug-493 | 2026-12-02 | - | [`test_memory_index::test_no_second_supersedes_mapper_in_src` fails at master: `{'practices.py': 3}`; the guard's allow-list lacks `practices.py`…](#bug-493) | open | - | 1 | test-isolation | prose-only |
| bug-494 | 2026-12-02 | - | [the lead's `limits:` amendment to green-243's brief was lost: written uncommitted in the agent's clone, gone after the agent switched to its probe branch; the hook read 12, not 15…](#bug-494) | open | - | 1 | docs-process | prose-only |
| bug-495 | 2026-12-02 | - | [the lead committed a questions-ledger change with `./scripts/lint-gmd.sh` failing (2 dangling-doc errors): the `&&` chain ran `grep` on the lint output, not the lint's exit…](#bug-495) | open | - | 1 | docs-process | prose-only |
| bug-496 | 2026-12-02 | - | [red-244 ran `find /` while looking for the engine's type files, against its brief's hard rule; killed after about 2 minutes, nothing written…](#bug-496) | open | - | 1 | docs-process | prose-only |
| bug-497 | 2026-12-02 | - | [26.10: a stale impression lesson is reported on stderr only, and the missing-feedback-map finding by `--check` only; neither is on `MEMORY.md`'s `- index note:` line, the surface that loads…](#bug-497) | fixed | `db239847` | 1 | silent-failure | `tests/test_memory_index.py::test_every_class_map_finding_is_on_the_note_line` |
| bug-498 | 2026-12-02 | - | [`_op_query` runs under `_store_lock`, so a 0.02-0.2 s read waits behind a watch flush: 42.2 s and 6.8 s in 53 probes, each returning the second a flush was logged…](#bug-498) | fixed (`8a24074c`) | - | 1 | daemon-concurrency | `tests/test_read_path_partition_and_budget.py::test_the_query_op_answers_beside_a_held_writer` |
| bug-499 | 2026-12-02 | - | [`rmx_context` rebuilds the 157k-node adjacency graph on the first call after any catalog write (cache keyed by `facts.log` size): +2.4 s, and the 3 s rerank budget is spent, so the answer comes back unreranked…](#bug-499) | fixed (`199dc57c`) | - | 1 | budget-latency | `tests/test_adjacency_cache.py::test_first_context_after_a_write_meets_a_warm_adjacency` |
| bug-500 | 2026-12-02 | - | [a watch flush holds `_store_lock` for its whole batch (two docs held it 8.75 s on a copy of the 2 GB catalog; `upsert_entity` 53 ms a call), so every writer-lock waiter (query, the recall daemon leg) waits it out…](#bug-500) | fixed (`8a24074c`) | - | 1 | daemon-concurrency | `tests/test_ingest_concurrency.py::test_a_watch_flush_yields_the_writer_lock_between_files` |
| bug-501 | 2026-12-02 | - | [the MCP routes of `rmx_query` and `rmx_ingest` write no `query.log` row, so their real agent latency is not measurable from telemetry…](#bug-501) | open | - | 1 | silent-failure | prose-only |
| bug-502 | 2026-12-02 | - | [`cached_adjacency`'s build lock is global: a miss on one key waits behind another key's in-flight build; a per-key wait (one event per in-flight key) is needed…](#bug-502) | open | - | 1 | budget-latency | prose-only |
| bug-503 | 2026-12-02 | - | [the adjacency warm's landing time after a flush and the daemon op latency during a warm are unmeasured on a live-sized catalog…](#bug-503) | open | - | 1 | budget-latency | prose-only |
| bug-504 | 2026-12-02 | - | [the adjacency cache's npz and json are written under shared temp names and the key lives outside the npz, so two writers can pair one's graph with the other's key…](#bug-504) | open | - | 1 | graph-consistency | prose-only |
| bug-505 | 2026-12-02 | - | [fix-498's per-chunk watch flush: a failing chunk raises with earlier chunks committed and their reports lost; it should catch per chunk, say "N of M committed" and spool the committed paths to the curator…](#bug-505) | open | - | 1 | silent-failure | prose-only |
| bug-506 | 2026-12-02 | - | [fix-498's `.py` chunks of 8 re-walk the tldr call graph once per chunk; one `_ingest_tldr` walk per flush, or a chunk size from a measured walk…](#bug-506) | open | - | 1 | budget-latency | prose-only |
| bug-507 | 2026-12-02 | - | [the flush-yield test does not assert the queued flush carried all 6 paths…](#bug-507) | open | - | 1 | test-isolation | prose-only |
| bug-508 | 2026-12-02 | - | [a per-chunk watch flush loses bold-label and ADR refs that cross a chunk boundary (no pending rows for them); the same loss exists at base on target-only edits…](#bug-508) | open | - | 1 | graph-consistency | prose-only |
| bug-509 | 2026-12-02 | - | [`top_concepts` without `partition` reads the writer's ambient partition under `_store_lock`; movable off the lock, but its test builds a fake daemon…](#bug-509) | open | - | 1 | daemon-concurrency | prose-only |
| bug-510 | 2026-12-02 | - | [`memory_recall`'s daemon leg still runs its dense search under `_store_lock`, exposed to a flush hold; moving it needs its own measurement…](#bug-510) | open | - | 1 | daemon-concurrency | prose-only |
| bug-511 | 2026-12-02 | - | [`_op_flush_queue`, `_op_flush_queue_async`, `_op_sync_files`, `_op_sync_since` hold `_store_lock` across a whole batch; they could reuse `_sync_watch_batch` once a per-chunk report merge is ruled…](#bug-511) | open | - | 1 | daemon-concurrency | prose-only |
| bug-512 | 2026-12-02 | - | [`test_docs_generated.py::test_cli_tree_section_equals_its_render` and `::test_check_mode_reports_drift_and_apply_fixes_it` fail on the lane: the committed cli-tree section says 231 visible commands, the lane's render 230; same E lines at base `3426a12f`…](#bug-512) | open | - | 2 | generated-config | prose-only |
| bug-513 | 2026-12-02 | - | [24.2a R13's code-scan check for default bounds outside `@verb` misses `hub.rpc(timeout=30.0)` and module constants (`_MATRIX_WRITE_BUDGET_S`, `DERIVE_DENOTES_TIMEOUT_S`); widen it (arch-244 a2 (a))…](#bug-513) | open | - | 1 | generated-config | prose-only |
| bug-514 | 2026-12-02 | - | [the mod's `callVerb` picks a route mode from `args.action`; a call that omits `action` gets the `"*"` entry while the host runs the verb's default action (`_action_of`); a generated `defaultAction` per route closes it (no verb affected today)…](#bug-514) | open | - | 1 | other | prose-only |
| bug-515 | 2026-12-02 | - | [an unchanged entity upsert leaves a dead DuckDB row slot and burns an id: 17.0 M slots for 211,244 live rows, catalog 1,951 MiB against a 270 MiB rebu…](#bug-515) | open | - | 1 | budget-latency | prose-only |
| bug-516 | 2026-12-02 | - | [the `facts.log` compaction gate (256 MiB) is below the smallest log the catalog can produce (the 600 MiB snapshot), so compaction runs on the bug-115 …](#bug-516) | open | - | 1 | budget-latency | prose-only |
| bug-517 | 2026-12-02 | - | [re-ingest writes net-zero events: 99% of re-links carry the same weight, 71.5% of entity events repeat the previous one; about 85% of the `facts.log` …](#bug-517) | open | - | 1 | budget-latency | prose-only |
| bug-518 | 2026-12-02 | - | [`rmxd.log` is 93% two repeated line classes (ingest pass skips, the learn-disabled drain skip every tick) and is never rotated: 28.6 MiB…](#bug-518) | open | - | 1 | budget-latency | prose-only |
| bug-519 | 2026-12-02 | - | [`cli.log` (66 MiB), `query.log` (5.8 MiB, prompt text kept) and `recall-events.jsonl` (156 MiB, +12.7 MiB a day) have no retention…](#bug-519) | open | - | 1 | budget-latency | prose-only |
| bug-520 | 2026-12-02 | - | [Lance version history is never cleaned (11,309 manifests in dev) and 14.5% of `code.lance` vectors have no entity…](#bug-520) | open | - | 1 | budget-latency | prose-only |
| bug-521 | 2026-12-02 | - | [STM rings and `curator.spool` have no age bound: 156 of 234 STM files older than 30 days; 92 of 183 spool files older than 7 days (bug-333 covers `hoo…](#bug-521) | open | - | 1 | memory-session | prose-only |
| bug-522 | 2026-12-02 | - | [backups and scratch have no retention: 12.3 GiB of store backups, 15.3 GiB of `refmatrix-backup-*` on littlebig, 24.4 GiB under the claude temp root; …](#bug-522) | open | - | 1 | docs-process | prose-only |
| bug-523 | 2026-12-02 | - | [stale slots and legacy catalogs: viascope `catalog.B.duckdb` 368.5 MiB untouched since June with a `.wal`; cliquedb `.prefix-bak` 175.3 MiB; a legacy …](#bug-523) | open | - | 1 | other | prose-only |
| bug-524 | 2026-12-02 | - | [a launchd relaunch loop wrote 20,293 identical 'daemon already running' lines to the hub home's `daemon.stderr.log` (orderly 12,295), untimestamped an…](#bug-524) | open | - | 1 | daemon-concurrency | prose-only |
| bug-525 | 2026-12-02 | - | [the snapshot tick copies the whole 2 GB catalog after each write burst; both it and the adjacency build scale with the bloat of bug-515 and bug-517 (t…](#bug-525) | open | - | 1 | budget-latency | prose-only |
| bug-526 | 2026-12-02 | - | [the store's `calls` / `called_by` edges come from a `.tldr/cache/call_graph.json` last built 2026-08-28: a function added since has no caller edge (`say_hook_report`: 0, rg finds `verbs.py:3228`)…](#bug-526) | open | - | 1 | graph-consistency | prose-only |
| bug-527 | 2026-12-02 | - | [the hub scheduler fires each op with `Popen` and never waits: no bound on concurrent runs, stdout and stderr to /dev/null, and `_loop` swallows every exception…](#bug-527) | open | - | 1 | silent-failure | prose-only |
| bug-528 | 2026-12-02 | - | [`instructions._said_rows` leaves the `handoff` kind out of its sum, so `rows` never matches and every SessionStart says the same old failure rows again (live: 258 rows, 83 counted as said)…](#bug-528) | fixed | `db239847` | 1 | silent-failure | `tests/test_hook_wiring.py::test_a_failure_row_is_said_once_across_releases[every-kind]` |
| bug-529 | 2026-12-02 | - | [`rmx tldr-warm --semantic` runs `tldr semantic index`, then ingests with `source="tldr"`, which never reads the `metadata.json` it just wrote…](#bug-529) | open | - | 1 | graph-consistency | prose-only |
| bug-530 | 2026-12-02 | - | [`scheduler.add_job` / `remove_job` overwrite an unreadable `schedule.json` with the one new job…](#bug-530) | open | - | 1 | silent-failure | prose-only |
| bug-531 | 2026-12-02 | - | [`rmx tldr-warm --semantic` lets `tldr semantic index` reach the Hugging Face hub: no offline env; it downloads bge-large (1.3 GB) when uncached…](#bug-531) | open | - | 1 | other | prose-only |
| bug-532 | 2026-12-02 | - | [`rmx save-state` prints the stale-lesson stderr line twice (a doubled warning)…](#bug-532) | open | - | 1 | memory-session | prose-only |
| bug-533 | 2026-12-02 | - | [`rmx memory index --check` prints `in sync` and then its findings, exit 1…](#bug-533) | open | - | 1 | docs-process | prose-only |
| bug-534 | 2026-12-03 | - | [CF1's D6 exempts `curator status` as stdout-only; it prints the curator verb's warnings with `err=True` behind `|| true` (0910-S1)…](#bug-534) | fixed `ff6ead98` (24.6 R8: `curator status` counted and REPORTED, merged with 24.6) | - | 1 | silent-failure | prose-only |
| bug-535 | 2026-12-03 | - | [26.10's D6 steps 1-3 (the draft feedback map, Q192) have no owner; live MEMORY.md 24,768 chars vs the 24,000 cap (0910-S2)…](#bug-535) | fixed 2026-12-04: the map drafted and merged `646c5941`, live per L475 (backup `refmatrix-backup-memdir-2610-20261204-0855`); MEMORY.md 23,088 chars, `--check` 0 | - | 1 | memory-session | prose-only |
| bug-536 | 2026-12-03 | - | [`verbs_host.py` marks a class-None write `released` on an in-process dispatch timeout while the op runs on; a same-key retry runs again (0910-M1)…](#bug-536) | open | - | 1 | daemon-concurrency | prose-only |
| bug-537 | 2026-12-03 | - | [fix-487's `open_agents` takes 0.47-0.59 s on a copy of the live ledger (0.002 s at v0.90.4), at every SessionStart recall-state and watch tick (0910-M…](#bug-537) | open | - | 1 | budget-latency | prose-only |
| bug-538 | 2026-12-03 | - | [`_read_with_fallback` closes its snapshot read Store under `except Exception: pass`: a close failure on a path that serves memory reads is swallowed (green-0910b1)](#bug-538) | open | - | 1 | silent-failure | prose-only |
| bug-539 | 2026-12-03 | - | [8 tests lag intended src changes in 0.91.0's full suite: ac4b_xii_c flags verb_run's verb-request parse; bulk_write's POST_HEAD_TABLES lacks idempotency_keys; ac8b's prompt is a task-notification L426 now skips; deferrals_clean's allow-list and pagerank.py:185 (full-0910)](#bug-539) | fixed `4ec400e0` | - | 1 | test-isolation | prose-only |
| bug-540 | 2026-12-03 | - | [test_run_watcher_picks_up_new_file never gets an FSEvents batch while fseventsd holds 100% CPU; fails at c3e00d42 too (full-0910 triage)](#bug-540) | open | - | 1 | test-isolation | prose-only |
| bug-541 | 2026-12-04 | - | [`rmx sync -f <tracked file>` reports `synced +1 ~0 -0` on every run and `rmx stats --stale` still lists the file afterwards (two ADRs edited while fseventsd was pegged)](#bug-541) | open | - | 1 | graph-consistency | prose-only |
| bug-542 | 2026-12-04 | - | [`graph_from_store` on a fresh `Store(read_only=True)` reads `_partition_id` while None: 0 ids, 0 subjects, empty type_counts, no word, `successors` full (draft-2610)](#bug-542) | open | - | 1 | silent-failure | prose-only |
| bug-543 | 2026-12-04 | - | [4 legacy duplicate feedback rows in the store beside the proper ids (feedback-no-silent-failures, recall-state-means-resume, refmatrix-dev-deploy-split, save-state-means-handoff): the type fold's count reads 132, not 129 (draft-2610)](#bug-543) | open | - | 1 | memory-session | prose-only |
| bug-544 | 2026-12-04 | - | [`feedback_prefer_existing_infra` has `type: feedback` at the top level, not under `metadata`, so the store reads it as `curated` (draft-2610; 26.7 AC-S1's reference_utilities_dir shape)](#bug-544) | closed 2026-12-04: a live memory file, no repo sha: `type` moved under `metadata` at L475's write (backed up first to `refmatrix-backup-memdir-2610-20261204-0855`) | - | 1 | memory-session | prose-only |
| bug-545 | 2026-12-04 | - | [`rmx` pointed at a root with no `.refmatrix/` exits 1 ("no refmatrix at ...") but still writes `cli.log` and `query.log` into that root: 200 + 90 lines in the repo root from 50 `--check-reach` routes](#bug-545) | open | - | 1 | silent-failure | prose-only |
| bug-546 | 2026-12-04 | - | [`KEPT_STDIN_PARSES` and its stale-entry assert (`test_agent_context_usage.py:4005-4019`) have no committed must-fail case; a filter keyed by file, or a dropped stale assert, would pass (bsd-fix539 MEH-1)](#bug-546) | open | - | 1 | test-isolation | prose-only |
| bug-547 | 2026-12-04 | - | [A reader subagent spawned by teammate perf-relform cannot hand back: `SubagentHandback` answers "Nothing was sent: the agent that spawned you is no longer running" while the teammate waits on the Agent call; the harness's handback-send-enforce stop hook loops it 4-5 times; delivered only after the parent SendMessages it](#bug-547) | open | - | 1 | other | prose-only |
| bug-548 | 2026-12-04 | - | [A brief's `limits:` line with `lane_runs=0` is refused ("is not a positive integer", `agent_limits.py:135`) and the rules dispatcher fails on every tool call of that agent (11 failures), so none of its limits are enforced; 0 ("no lane runs") is a valid intent](#bug-548) | recurring | - | 2 | other | prose-only |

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
- **Files:** `src/refmatrix/cli.py` (`reingest`, the summary after `reingest done`)
- **Root cause:** The command counts and prints failed steps but never turns a failed step into a non-zero exit; the ✗ lines are the only signal.
- **Fix:** OPEN — fix: exit 1 when any step failed (and name them on stderr). Remedy run: the failed passes were re-run by hand (`rmx ingest-gmd --as-memory`, `rmx embed`).
- **Status:** open
- **Tags:** cli, reingest, exit-code, silent-failure
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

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
- **Fix:** Planned: plan-19 task 19.0 (d5e) records them under the agent's own id or keeps them out of the parent's focus graph.
- **Status:** recurring (reopened 2026-12-01: 28 events of the agent-team teammates red-242 and red-242a, tool calls, a commit and reason notes, landed in the lead's ring with no agent id; the agent_id fix covers subagents, not teammates)
- **Tags:** stm, subagent, focus, composite, plan-19
- **Prior:** -
- **Seen:** 2 · family memory-session · guard -

### bug-104 {#bug-104}

- **Opened:** 2026-10-14
- **Release:** -
- **Symptom:** STM focus admits truncated identifiers from the agent's own inline scripts as concepts: 68 heredoc tool events in session db80475a contributed `r.get` (32), `re.searc` (21), `collections.Count` (18), `glob.glob` (16), `json.loads` (13), `s.repla` (10), `m.group` (10); they label and lead `rmx focus topics` clusters.
- **Files:** `src/refmatrix/stm.py` (`_extract_refs`, `is_junk_ref`)
- **Root cause:** Refs are extracted from the whole tool `detail`, heredoc/`-c` script bodies included, and the junk-shape filter does not cover dotted stdlib/local-variable heads.
- **Fix:** Planned: plan-19 task 19.0 (d5e).
- **Status:** open
- **Tags:** stm, focus, extraction, stoplist, plan-19
- **Prior:** -
- **Seen:** 1 · family memory-session · guard -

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

### bug-125 {#bug-125}

- **Opened:** 2026-10-15
- **Release:** -
- **Symptom:** `cli._root_from_projects_slug` compares a RESOLVED cwd against an UNRESOLVED `Path.home()`, so on a host where HOME has a symlink component (macOS `/var` -> `/private/var`, sandboxed homes) the `~/.claude/projects/<slug>/` detection misses (23.0 implementer, 2026-10-15)
- **Files:** `src/refmatrix/cli.py` (`_root_from_projects_slug`)
- **Root cause:** Mixed resolved/unresolved path comparison.
- **Fix:** Planned: resolve both sides (one helper); a test with a symlinked HOME.
- **Status:** open
- **Tags:** cli, paths, symlink, 23.0
- **Prior:** -
- **Seen:** 1 · family generated-config · guard -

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

### bug-151 {#bug-151}

- **Opened:** 2026-10-20
- **Release:** -
- **Symptom:** `rmx refine accept <id>` on a gmd-curator candidate raises `KeyError`: `curator scan` files candidates whose `suggested` is `{action, path, hint}` and which carry no `scope`, while `Bus.accept_refinement` / `_write_memory` read `sug["name"]`, `sug["content"]`, `sug["mtype"]` and `cand["scope"]` (task 3.7 #fam-refine-bugs; read at 098dbbb)
- **Files:** `src/refmatrix/bus.py` (`accept_refinement`, `_write_memory`), `src/refmatrix/gmd_curator.py` (`_scan_paths` candidate shape)
- **Root cause:** Two producers of one queue with different candidate shapes; the consumer assumes the bus producer's.
- **Fix:** Open (operator path, re-decided `operator` in task 3.7, not fixed there): accept must refuse a candidate whose `suggested` is not a memory (a lint candidate is a fix-it task, not a promotion) with a named error.
- **Status:** open
- **Tags:** refine, curator, operator, open
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-152 {#bug-152}

- **Opened:** 2026-10-20
- **Release:** -
- **Symptom:** `rmx refine reject <id>` rejects a candidate in ANY status — an already-accepted candidate is flipped to `rejected` while its memory stays written (task 3.7 #fam-refine-bugs; read at 098dbbb)
- **Files:** `src/refmatrix/bus.py` (`reject_refinement`)
- **Root cause:** `reject_refinement` has no `status == "pending"` check, unlike `accept_refinement`.
- **Fix:** Open (operator path): refuse a non-pending candidate with `already <status>`, as accept does.
- **Status:** open
- **Tags:** refine, operator, open
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-153 {#bug-153}

- **Opened:** 2026-10-20
- **Release:** -
- **Symptom:** `rmx refine accept` writes a PROJECT-scope memory into the partition named by `discovery.store_name(root)`, not `memory_partition(root)` — on a store with a legacy `memory-<project>` partition the accepted memory lands where `rmx memory` reads never look (task 3.7 #fam-refine-bugs; read at 098dbbb)
- **Files:** `src/refmatrix/bus.py` (`_write_memory`, the `memory_add` call's `partition`)
- **Root cause:** The hub routes the write by store name instead of the one legacy-aware memory partition resolver.
- **Fix:** Open (operator path): resolve the partition with `verbs.memory_partition(root)` (the split-brain family's one router).
- **Status:** open
- **Tags:** refine, partition, split-brain, operator, open
- **Prior:** `project_ingest_gmd_partition_fix#root` / unknown-transcript / check-gap
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-154 {#bug-154}

- **Opened:** 2026-10-20
- **Release:** -
- **Symptom:** gmd-curator candidate ids are `gmd-{abs(hash((path, detail))) % 10**10}` — Python's per-process string hashing (PYTHONHASHSEED) makes the same lint finding a NEW id on every `curator scan` run, so a re-scan files duplicates and an id seen in one process is not reproducible in another (task 3.7 #fam-refine-bugs; read at 098dbbb)
- **Files:** `src/refmatrix/gmd_curator.py` (`_scan_paths`)
- **Root cause:** `hash()` of a str is salted per process.
- **Fix:** Open: derive the id from a stable digest (sha256 of path + detail) and skip a candidate already pending.
- **Status:** open
- **Tags:** curator, refine, determinism, open
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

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

### bug-188 {#bug-188}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** A typo in a float env knob (e.g. `RMX_HUB_*=300s`) makes a bare `float(os.environ[...])` raise `ValueError: could not convert string to float: '300s'` at import time, so the whole command or process fails to start; a few sites instead swallow the `ValueError` silently. Sites left after task 3.7 r6 (which moved daemon/modelsrv/subproc onto `envknob.env_float`, ch-bsd 3.7 r6 #m-1): `cli.py` 586, 10069, 10271, 10297, 10530, 11152, 11157, 11160, 13725; `hub.py` 40, 63, 64, 71, 1324; `search.py` 129-131; `launchctl.py` 475, 617; `context.py:897`; `scheduler.py:23`; `stm.py:40`; `reranker.py:83`; function-level `assoc.py:62`, `helix.py:55`, `ingest.py:2110`, `promote.py:46`, `scan.py:498`, `scan.py:512`; two more private parsers `store.py:54` and `reinforcement._env_float`. ALSO in `daemon.py` (r6 converted only the import-time knobs and the stop/flush/evict budgets; ch-bsd 3.7 r7 #m-2): runtime `float()`/`int()` reads of `RMX_DAEMON_SHUTDOWN_TIMEOUT_S` (`:2089`, in the same stop sequence r6 converted), `RMX_INDEX_REPAIR_S` (`:2362`), `RMX_FACTSLOG_COMPACT_INTERVAL_S` (`:2531`), `RMX_SNAPSHOT_DEBOUNCE_MS` (`:2783`, `:2857`), `RMX_INGEST_YIELD_SLEEP_S` (`:3524`, `:3615`), `RMX_DAEMON_SPAWN_WAIT` (`:6596`), plus the int knobs `RMX_DAEMON_CLI_WORKERS`/`BG_WORKERS`, `RMX_FACTSLOG_MAX_BYTES`, `RMX_PRE_REPAIR_THRESHOLD`, `RMX_INGEST_YIELD_EVERY*`, `RMX_INGEST_SNAPSHOT_EVERY`, `RMX_REPLICA_REBUILD_DELTA_BYTES`. **HAZARD:** `RMX_INDEX_REPAIR_S` and `RMX_FACTSLOG_COMPACT_INTERVAL_S` document `<= 0` as DISABLED; `env_float` rejects negatives and returns the default, so a naive conversion turns `-1` (off) into 1800 s (on). Those need an explicit off value or an `allow_nonpositive` option before converting. The 8 conversions r6 did make are untested (r7 mutants K1-K8 survive): add a typo test per plain function
- **Files:** the files listed
- **Root cause:** Each knob hand-rolls its parse; no shared parser existed until `envknob.py` (3.7 r6, branch `task-3.7-verb-it-backlog` `dae0f9e`)
- **Fix:** Move every site onto `envknob.env_float` (default + one warning per (name, value), rejects non-finite/negative); fold the two private parsers into it; a subprocess-import test per import-time knob
- **Status:** open (after 3.7 merges)
- **Tags:** env, config, import-time, converge, task-3.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-189 {#bug-189}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** The rule that ENDS a cold-miss streak in `recall.reprobe_shared_client` is untested: with a refused/absent-socket miss no longer resetting the `<role>#cold-streak` counter (ch-bsd 3.7 r7 mutant S3), every test passes, and a hub that goes cold → refused → cold is re-armed at 1200 s instead of the 300 s base. Pinning the counter at 1 (S5) also survives (log text only)
- **Files:** `src/refmatrix/recall.py`, `tests/test_task3_7_remedy_r6.py`
- **Root cause:** the r6 RED set pinned the streak's growth (mute hub doubles) and its start (first cold miss at base) but not its end
- **Fix:** add one test: mute → refused → mute asserts the third probe re-arms at base; and one asserting the "N consecutive" count in the log line
- **Status:** open (merged with 3.7; ch-bsd 3.7 r7 #m-1)
- **Tags:** tests, backoff, shared-workers, task-3.7
- **Prior:** `ch-test-engineer.local#red-discipline` / definition / check-gap
- **Seen:** 1 · family test-isolation · guard -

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

### bug-207 {#bug-207}

- **Opened:** 2026-11-10
- **Release:** -
- **Symptom:** The in-process `rmx sync` command never closes its `_store()`: a process that ran it keeps the catalog writer lock, and a daemon spawned afterwards from that process times out at start (found by red-262r1 building 26.2 r1's watcher test, 2026-11-10; the test works around it by setting up through a non-watching daemon)
- **Files:** `src/refmatrix/cli.py` (`sync` command, in-process branch)
- **Root cause:** the in-process branch opens a writer Store and returns without closing it (same family as bug-205's `_ingest_gmd_sync` and 3.7's session-ingest close)
- **Fix:** close the Store on every exit of the in-process branch (try/finally); test: run `rmx sync -f P` in-process, then start a daemon on the same root from the same process — it starts
- **Status:** open
- **Tags:** cli, sync, duckdb, lock, daemon
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-208 {#bug-208}

- **Opened:** 2026-11-10
- **Release:** -
- **Symptom:** 26.3's fail-closed save-state write is not atomic: `handoff.compose_save_state` writes `savestates/<id>.md` with `Path.write_text` (truncate first); a write that fails PART-WAY (ENOSPC, EIO) leaves a truncated folder copy with a fresh mtime, the walk then ranks it newest and skips the intact top-level copy the error says was kept (ch-bsd 26.3 r2 [[bsd-task-26.3-r2-remedy-39bfc4a#s-1]]). Same review's MEH: a flat dir with `savestates/` takes `created:` from the unkept copy (#m-1); the AC-2 move error omits that the legacy file moved (#m-2); the CLI message branches, the `SaveStateWriteError`→`VerbError` conversion and the `remove_failed` catch have no killing test (#m-3)
- **Files:** `src/refmatrix/handoff.py` (~:461-483)
- **Root cause:** in-place write; only an open-time failure leaves both copies intact
- **Fix:** (fix-208, branch `fix-208`, 2026-12-07, L551 Q312) every save-state write goes through the one atomic helper `memory_index._atomic_write_text` (temp `.<name>.<rand>.tmp` in the target's dir, fsync, `os.replace`, mode kept; its temp is now hidden): the save-state file (`compose_save_state`), the flat dir's MEMORY.md line replace (`_ss_update_index`, whose failure is now said on stderr and returned as `index.outcome: failed`, not a raw OSError) and the flat compaction (`memory_index.write`); the organised render and the sidecar already used it. R-208b: the error after a moved-legacy failure names the move (CLI and verb). R-208c: `savestate_pair` is no longer guarded by the marker, so a flat dir's `created:` comes from the kept copy. Tests: 26.5 `#ac-208` (a)-(e) through `rmx save-state`, `rmx save-state --precompact` and the `rmx_save_state` verb, the part-way failure a real `RLIMIT_FSIZE` EFBIG in the child (mock registry row, non-mock), plus R-208d's three killing tests, a mode-kept test, a flat MEMORY.md part-way census test and a source guard on the save-state writers
- **Status:** fixed (`168be0db`, fix-208, merged 2026-12-07). Spec issue ruled by the lead: AC-208 (e)'s "stdout is empty" cannot hold, since PreCompact prints its summary instruction on stdout even when the save fails (R1/AC-4); the test asserts stdout carries no failure text and names the last good save-state.
- **Tags:** memory, save-state, atomic-write, plan-26
- **Prior:** `bug_registry#bug-142` / not-reached / retrieval-miss
- **Seen:** 1 · family memory-session · guard `tests/test_savestate_subfolder.py::test_bug208_guard_every_save_state_write_goes_through_the_atomic_helper` + the `test_bug208_*` part-way tests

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

### bug-232 {#bug-232}

- **Opened:** 2026-11-14
- **Release:** post-mod
- **Symptom:** The tracked-catalog refusal gives store-shaped remedies to every caller (ch-bsd bug-212 r7 #m-1): `rmx migrate-to-duckdb --out <repo>/x.duckdb` onto a committed x.duckdb prints `git tracks this store's catalog (x.duckdb) … Untrack it (git rm --cached .refmatrix/catalog*, …), or start the daemon (rmx daemon start)` — x.duckdb is not a store catalog, that `git rm` does not untrack it, and no daemon runs migrate; `rmx compact` refuses before it pings or stops the daemon, so following "start the daemon" loops
- **Files:** `src/refmatrix/store.py` (`refuse_tracked_catalog_open`, one fixed message); callers `cli._store_rw`, `cli` compact, `cli` migrate-to-duckdb, `verbs.local_write`
- **Root cause:** One refusal text shared by three callers carries the first caller's remedy
- **Fix:** Each caller supplies its remedy: `_store_rw` / `local_write` keep today's text; compact names only untracking; migrate `--out` says `git tracks <dst>; choose an untracked --out path or git rm --cached <dst>`; pin each caller's wording
- **Status:** open — after 0.83.0 (loud, rare commands; deferred by the lead 2026-11-14 to release)
- **Tags:** store, cli, error-message, tracked-catalog, bug-212
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-233 {#bug-233}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** The STM digest's git milestones carry the wrong diffstat and the wrong label. Session a9b75923's `rmx recall-state` (2026-11-14) shows `git commit: ef8b38c … [1 file changed, 20 insertions(+), 10 deletions(-)]`, the same stat on `dea70a0` and `4df863d`; the real stats are 3 files +7/-4, 1 file +4/-2 and 23 files +1888/-3. Test output and status lines are filed as milestones: `git checkout: 1 failed, 7 passed in 17.30s`, `git commit: M  workflow/implementation_summaries/…`, `git commit: exit 0` **Seen 2 (2026-11-24, 0.85.0 C1 live compaction):** the same junk milestones (`git commit: 1`, `git checkout: ?? .venv-eval`, `git commit: gmd lint: …`, wrong diffstats) fill ~70% of the C1 handoff file's milestone section; the file is 58,110 B, over the Read tool's 25k-token page, so the post-compaction pull takes two reads (the gate lifts on the first, per `#rr-read`)
- **Files:** `src/refmatrix/cli.py` `focus_hook` (~2274), `_GIT_MILESTONE_RE` / `_git_milestone_subcmd` (~1994), `_git_diff_summary` (~2014)
- **Root cause:** Read from the code, NOT reproduced: (1) the diffstat is `git show --stat HEAD` in the hook's `cwd`, not in the repo the command acted on (`git -C <path>`, `cd <clone> && git …`, a subagent's clone), so every such commit gets the session folder's HEAD stat; (2) the regex matches a git subcommand anywhere in a compound command and the label takes the first line of the WHOLE command's output. Subagent commits appearing in the parent's digest at all is bug-103
- **Fix:** Proposed: resolve the repo from `-C` / the command's own `cd`, or skip the stat when it cannot be resolved; take the label from git's own output line, or only when git is the command's head; a test per shape (`git -C`, `cd X && git commit`, `pytest …; git checkout --`)
- **Status:** recurring
- **Tags:** stm, focus, milestone, git, digest
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family memory-session · guard -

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

### bug-235 {#bug-235}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** A saved PQL query using `Count()` crashes the MCP `rmx_matrix` verb's `run` action with `TypeError: 'int' object is not iterable`: `Count()` yields an `int`, and the verb does `list(result)`. The CLI checks `isinstance(result, int)`; the verb does not. `QueryEngine.run_pql` is annotated `BitMap | list` and `cast`s, hiding the int (its NOTE admits it). Found reviewing an external model's assessment of `query.py` (2026-11-14); read from the code, not reproduced
- **Files:** `src/refmatrix/query.py` `run_pql` (~207), `_PQLEvaluator._call` `count` (~474); `src/refmatrix/verbs.py` matrix `run` (~3195-3205)
- **Root cause:** The return type is a lie the callers each handle differently
- **Fix:** Proposed: `run_pql` returns a typed result (bitmap / weighted list / count) or is annotated `BitMap | list | int` with every caller handling int; the verb returns `{"count": n, "shape": "count"}`; RED: save `Count(Row(mentions, x))`, run it through the verb
- **Status:** open
- **Tags:** query, pql, mcp, verbs, typing
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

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

### bug-238 {#bug-238}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** PQL never type-checks its arguments, so a bare name or a string where a bitmap belongs gives a wrong answer or a raw exception. Reproduced on the evaluator alone (`_PQLEvaluator(None).eval`, 2026-11-14): `Count(foo)` → `3` (the length of the string "foo"), `Count("abcdef")` → `6`; a top-level bare `foo` → the str `'foo'` (the CLI then iterates its characters as entity ids); `Intersect(foo, bar)` / `Xor(foo, bar)` → `TypeError: unsupported operand type(s) for &: 'str' and 'str'`. Found reviewing an external model's assessment of `query.py`
- **Files:** `src/refmatrix/query.py` `_PQLEvaluator._parse` (~412: a bare identifier is returned as a str, top level included), `_call` (~447: `count` is `len(args[0])`, set ops apply `&`/`|`/`-`/`^` to whatever arrived)
- **Root cause:** Bare names are meant only as `Row` / `Neighbors` concept arguments; nothing enforces it
- **Fix:** Proposed: a bitmap-typed argument check in `_call` (`Count`, `Intersect`, `Union`, `Difference`, `Xor`, `TopN` take bitmaps; `Row` / `Neighbors` take names) with a `PQL:` ValueError naming the function and argument; a top-level bare identifier is an error; RED: each shape above
- **Status:** open
- **Tags:** query, pql, typing, silent-wrong-answer
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard -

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
- **2026-12-02 (fix-499, bsd-fix499 S2):** a reader of `catalog.read.duckdb` now keys the disk tier by the identity of the snapshot file it opened (`Store._snapshot_ident`, `pagerank._adj_freshness`), not the `facts.log` size, and the daemon warms the tier after each snapshot (`Daemon._warm_adjacency`). 30.0's probe of the log-to-snapshot lag and 30.3's verdict read this key; a drop verdict removes the warm with the tier.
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
- **Status:** open: scheduled → plan-31-pre-mod-loose-ends (P31); task 31.2 with bug-107
- **Tags:** facts-log, replay, evidence, purge, bug-107
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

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

### bug-250 {#bug-250}

- **Opened:** 2026-11-14
- **Release:** post-mod
- **Symptom:** A path that does not exist is not refused on the verb / daemon-op ingest routes (`rmx_ingest` verb, `ingest_path_start`, `ingest_path`); only the CLI's click `exists=True` check covers it. Reported 2026-11-14 by green-216 while finishing bug-240
- **Files:** `src/refmatrix/verbs.py` `rmx_ingest`, `src/refmatrix/daemon.py` `_op_ingest_path_start` / `_op_ingest_path`, `src/refmatrix/ingest.py` `refuse_file_target`
- **Root cause:** bug-240's shared refusal checks file-vs-directory but not existence; the MCP/verb route has no click layer
- **Fix:** Open, not in 0.83.1: extend `refuse_file_target` (one helper) to refuse a missing path with one loud error on every route, with a RED per route
- **Status:** open: deferred: post-mod under the pre-mod freeze (plan-of-plans#post-mod); review 2027-02-15
- **Tags:** ingest, verbs, mcp, validation, bug-240
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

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
- **Status:** open (user action in four repos)
- **Tags:** fleet, gitignore, privacy, save-state, bug-214
- **Prior:** `impression_bsd_plist_set_is_the_unit#how` / not-reached / check-gap
- **Seen:** 1 · family generated-config · guard -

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

### bug-286 {#bug-286}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** In a DAEMONLESS process, concurrent calls on one `SharedWorkerClient` (possible since bug-278's per-call fix removed the lock across I/O): one call's timeout sets `_alive = False`, the next caller's rebuild in `recall._process_embed_client` (recall.py:590-601) calls `cached.close()`, now `retire(abandon)`, which shuts down the OTHER calls still in flight (bsd-t03 confirm-lite M1, code reading, 2026-11-16)
- **Files:** `src/refmatrix/recall.py` (`_process_embed_client`), `src/refmatrix/modelsrv.py`
- **Root cause:** before bug-278 the client lock serialized those calls; the rebuild's close now abandons in-flight work
- **Fix:** open: the rebuild retires without abandon (`retire(timeout=2.0)`); reachable only when a daemonless process (MCP / verb C4a branch) embeds concurrently; candidate for W1, where the daemonless client changes anyway
- **Status:** open
- **Tags:** models, concurrency, daemonless
- **Prior:** `impression_bsd_ledger_2026_11_11_13#imp-default-reaches-every-caller` / not-reached / retrieval-miss
- **Seen:** 1 · family daemon-concurrency · guard -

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

### bug-321 {#bug-321}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** `daemon.read_pid` returns None ("not running") on ANY `OSError` reading the pid file, so a refusal (`PermissionError`) reads as a stopped daemon and nothing is printed. Seen by the T0.9 (a) probe: in the container, a sandbox `PermissionError` gave `rmx exited 0 against …/decoy/.refmatrix: 'not running…'` (`workflow/measurements/t0.9-docker-probe.md`)
- **Files:** `src/refmatrix/daemon.py` (`read_pid`)
- **Root cause:** `except (OSError, ValueError): return None` merges "no pid file" (handled above by `exists()`) with "cannot read it"
- **Fix:** a read error other than the file vanishing is loud (stderr, or raised to the caller's status line), never "not running"; small path
- **Status:** open
- **Tags:** daemon, silent-failure, status
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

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

### bug-328 {#bug-328}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** `tests/test_plan4_remedy.py::test_adoption_never_kills_a_busy_predecessor` failed on the bug-325 fold lane (`a4370862`, b325-verify-fold, started at load 10-25 beside M10): `AssertionError: the predecessor was killed` / `assert False` where `dm.is_alive(87085)`. The same file at the same sha passed 15/15 at load 4.3 (b325-plan4-recheck), and the test passed in b325-verify-r2. 2026-11-25, lead
- **Files:** `tests/test_plan4_remedy.py` (`ADOPT_GRACE_S` 1.0); `src/refmatrix/daemon.py` (`_adopt_unsupervised`, `_reap_predecessor`)
- **Root cause:** not yet established: the test sizes adoption with a 1 s grace on a real daemon, and under heavy load the busy predecessor's liveness or heartbeat evidence apparently does not land inside it. Whether the product can kill a busy predecessor under load (a real defect) or only the test's 1 s budget is too tight is NOT measured
- **Fix:** open: reproduce under controlled load (CPU hog on the lane) and read which branch killed it (adopt vs reap, logs) before any fix
- **Status:** open
- **Tags:** test, load-sensitive, daemon, adoption, plan-4
- **Prior:** `impression_bsd_cost_measured_idle#pattern` / unknown-transcript / check-gap
- **Seen:** 1 · family test-isolation · guard -

### bug-332 {#bug-332}

- **Opened:** 2026-11-26
- **Release:** 0.93.0
- **Symptom:** ch-bsd i1b3 r1 probe p7 (2026-11-26): 12 parallel `focus hook` tool-pre captures under the instructions option give 11 of 12 entries parked in `stm/<session>.inflight.json` and 1 counted `FileNotFoundError` row blamed on the wrong caller
- **Files:** `src/refmatrix/stm.py` `Stm._write_inflight`
- **Root cause:** read-modify-write of one shared file with no lock, and a fixed `.inflight.json.tmp` name: parallel hooks overwrite each other's parked entries (silently, predates I1.b3) and race on the temp rename
- **Fix:** I1.b3's fold took the per-process temp name (ends the misattributed rows); the lost update is closed by bug-601's fix `c5e32461` (fix-601, 0.93.0): `Stm.inflight_begin`, `inflight_end` and `inflight_sweep` (and the graph, task and mark read-modify-writes) run under `stm._rmw_locked`, a per-file in-process lock plus the flock `jsonl_ledger.locked` takes, so the daemon's threads and the shell hook's processes both serialize; 12 threads x 10 trials keep every park
- **Status:** fixed (`c5e32461`, merged `572657a3`; reopened 2026-12-01: 15 live capture failures; the fixed temp name half was bug-474, superseded by bug-601's per-writer name)
- **Tags:** stm, capture, concurrency, memory-path, silent-loss
- **Prior:** `claude#no-silent-failures` / injected / check-gap
- **Seen:** 1 · family memory-session · guard `tests/test_stm.py::test_parallel_threads_of_one_process_keep_every_write_to_one_session_file`

### bug-333 {#bug-333}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** ch-bsd i1b3 r1 S3 (2026-11-26): `<store>/stm/hook_failures.jsonl` is never reaped and sits outside the `jsonl_ledger` helper; under a persistent failure (an old rmx after a rollback, an unwritable stm/) it grows one row per matching tool call, and `failure_report` reads the whole file at every SessionStart
- **Files:** `src/refmatrix/instructions.py` `failure_report`, the generated wrapper in `hooks.py`
- **Root cause:** I1.b3 wrote the failure ledger as a bare append (the shell wrapper has no lock) and keys its reported state by row count, so any reap would shift the counts
- **Fix:** open: reap under the helper at report time, store a byte offset instead of row counts, change the wrapper and the report together; small fix after I1.b3 merges
- **Status:** open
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

### bug-339 {#bug-339}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** green-u1 verify `u1-green-final-s1` (2026-11-26, load 16-18): `tests/test_hub.py::test_set_watchdog_via_rpc` `ConnectionRefusedError` at `hub.py:1169`; the file re-run at the same sha gave 12 passed
- **Files:** `tests/test_hub.py`
- **Root cause:** the test connects as soon as the hub's socket file exists, before the hub calls `listen`; under load the window is wide enough to hit; U1 does not touch `hub.py`
- **Fix:** open: wait on the hub's ready signal (a ping that answers), not the socket file's existence; small, test-only, group B
- **Status:** open
- **Tags:** tests, flake, hub, socket, readiness, load
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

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

### bug-346 {#bug-346}

- **Opened:** 2026-11-27
- **Release:** -
- **Symptom:** lead, 2026-11-27: 12 ch-bsd reports persisted since 2026-11-25 had no `workflow/bullshit/INDEX.md` row, and 4 had no `last_run.log` line (c2-r1, bug325 r1/c1, i1b2 r1/c1, h1b r1/c1, i1b3 r1/c, i1c r1, u1 r1)
- **Files:** `workflow/bullshit/INDEX.md`, `last_run.log`
- **Root cause:** ORCHESTRATION `#reports` names the INDEX row and the `last_run.log` line, but the lead persisted reports by hand under load and nothing checks the three files agree; `bsd-tally.py` reads only OPEN.md
- **Fix:** backfilled (lead, `9ea57bc9`); the check belongs to I1.e's commit-time checks (a persisted report under `workflow/bullshit/` has its INDEX row and log line in the same commit)
- **Status:** open
- **Tags:** ch-bsd, reports, index, process
- **Prior:** `orchestration#reports` / read / salience-miss
- **Seen:** 1 · family docs-process · guard prose-only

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

### bug-355 {#bug-355}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** red-311r6, 2026-11-29 (R6 fold 2 RED, trap 1): `rmx unlink --type depends-on adoc cdoc` fails "no concept named 'adoc'": a GMD doc's root mirror row (doc kind, named by its id) cannot be named as the concept side, so a user cannot hand-unlink a mirror edge
- **Files:** `src/refmatrix/cli.py` (`unlink`'s concept lookup), `src/refmatrix/daemon.py` `_op_unlink`
- **Root cause:** the concept argument resolves through the concept table only; a `rel:` root mirror edge's concept end is the doc-kind row
- **Fix:** open: resolve the concept side as `rmx link` does (any entity by name), with a case through the CLI; not on the R6 path
- **Status:** open
- **Tags:** cli, unlink, gmd, mirror
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-356 {#bug-356}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-i1d's confirm on the I1.d fold ([[bsd-i1d-c-17d9d817]] M1, M2): (1) a ch-test-engineer's `sed -i '' 's/if version < 3/if version <= 3/' src/app/__init__.py` gets no mutation checklist; (2) a main-session `sed -i '' 's/target-version = "py310"/…/' pyproject.toml` gets the release checklist; its text ends "Then retry the edit." for a Bash sed
- **Files:** `.claude/triggers/release-version-gate.md`, `src/refmatrix/templates/practices/tdd/triggers/mutation-loop-gate.md`
- **Root cause:** mutation-loop's `unless` and release-version-gate's Bash bind match `version` anywhere before the file name instead of a line-anchored `version =` / `__version__ =` assignment, as version-edit's Edit bind does
- **Fix:** open: anchor both on the assignment (`^version\s*=`, `^__version__\s*=`) inside the in-place expression; the checklist's last line names the call (edit or command); pass and fire fixtures for both probes
- **Status:** open
- **Tags:** i1d, gates, over-match
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-371 {#bug-371}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-m3 (G32 confirm-lite, [[bsd-m3-g32-confirm-0d49675c]] m3-S3, m3-M1 to m3-M7): claims the 21.5 m1 corrections withdrew by cross-reference still stand in the text (the relation-gaps title and `#combos` / `#shortlist` / `#gmd-gap`; term-clique `#verdict` gives the voided placebo as a reason; usage-weight `#verdict` "trustworthy"), plus seven count and wording slips (an unmeasured "mostly cancelled", 86 vs 84 rows, ~4x vs 6.75x, two `rel:` evidence populations unnamed, "all of the signal" for main loop only, 0.35 precision applied beyond its sample)
- **Files:** `workflow/measurements/task-21.5-relation-gaps-2026-11-13.md`, `task-21.5-term-clique-2026-11-13.md`, `task-21.5-usage-weight-2026-11-13.md`, `task-21.5-r12-pilot-2026-11-13.md`; `workflow/plans/plan-21-agent-context-usage-tasks/task-21.5-tool-used-signal.md:938`
- **Root cause:** a correction withdrew claims by pointing at them from a new section and left the original sentences, titles included, standing; nothing checks that every anchor a correction voids is marked
- **Fix:** open: mark or strike each line the report names (one-line edits each); the verdicts hold on the stratified control comparison
- **Status:** open
- **Tags:** measurement, 21.5, docs, correction, g32
- **Prior:** `bsd-215m1-measurements-r1` / read / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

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
- **Seen again:** 2026-12-01 10:52 PST: the watch ENDED (exit 3) on a false STOP alert, `lane run green-242a-run3 … waiting 24 min for a slot`, while that run was executing on slot rmxtest4 (its log: 10:28 to 10:52, 1,580 passed); `has_test_descendant` reads `running: False` for a live run, so every local run longer than the threshold stops the watch
- **Files:** `scripts/utilization.py` (`classify`, `lanes`)
- **Root cause:** `classify` returns `tests` for every process a slot user owns. Each `rmxtest<N>` keeps idle macOS per-user agents alive for days (`distnoted`, `cfprefsd`, `lsd`, `trustd`, `secd`, `containermanagerd`, ages 3 to 14 days), so every slot always reads busy and the slot column carries no signal
- **Fix:** not built: a slot is busy only when a slot user's process descends from a `lane-local.sh` run or is a python/rmx process; the per-user system agents are not lane work
- **Status:** open
- **Tags:** utilization, lanes, slots, classify
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family other · guard prose-only

### bug-398 {#bug-398}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** save-state, 2026-11-29 23:3x: `MEMORY.md: STILL OVER the 24000-char budget at 25148 chars — the tail WILL be cut on load; nothing left to fold (feedback entries are never folded)`. At 143 lines the file passes Claude Code's documented load limit ("the first 200 lines or 25KB of `MEMORY.md`, whichever comes first", code.claude.com/docs/en/memory.md#how-it-works; no setting or env var raises it), so the last 2 lines (chars) or 5 (bytes) are cut today: the save-states pointer, the fold line, SA-8..SA-10
- **Files:** `src/refmatrix/memory_index.py` (`MAX_LINE_CHARS = 200`, `CLASS_LINE_CHARS = 300`, the fold order)
- **Root cause:** the char budget is reached by lines, not entries: 143 entries at a median of 191 chars. The fold only removes project notes, and feedback is never folded, so once project notes are gone nothing shrinks the file; each new feedback memory pushes the tail further out. The cap belongs to the harness (25KB) and cannot be raised
- **Fix:** `MAX_LINE_CHARS` 200 → 150 (L366): the live index renders 22,695 chars; the parser's hook room uses the same constant, so the transition keeps every full hook. Test: `test_a_live_shaped_index_fits_the_load_limit_without_folding` (seen failing at `203867a7`: 28,743 chars, STILL OVER) and `test_the_first_render_at_a_lower_line_cap_keeps_every_full_hook`. Residual, the class: feedback never folds, so the index regrows past the limit (about 9 entries of headroom); a fold or consolidation of feedback is the user's later decision
- **Status:** fixed (`646c5941`, the class fix: feedback folds into class lines, 26.10 D6, L475; bsd-0920 confirmed the live `MEMORY.md` at 23,906 chars under 24,000, 2026-12-06) — was: recurring (Seen 3: bug-042, bug-045, bug-398 are one class, feedback never folds; 0900-r1-S2; Q143) — was: merged (`89078c41`); the 18 fixture tests sized for the 200 cap fixed `f3274aa7` (sizes from `MAX_LINE_CHARS`; `fix398-verify` 819 passed, bug-155's 2); ships with the next release (H1.c2's)
- **Tags:** memory-index, MEMORY.md, harness-limit, fold, generated-config
- **Prior:** `bug_registry#bug-045` / read / check-gap
- **Seen:** 3 · family memory-session · guard `test_memory_index_char_budget.py::test_a_live_shaped_index_fits_the_load_limit_without_folding`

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

### bug-432 {#bug-432}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-0900's bug-417 confirm, MEH ([[bsd-0900-r1-e01aaa82#confirm-bug417-meh]]): the repo-walk census misses idioms it does not claim (a module-level list fed to `@pytest.mark.parametrize`, a walking fixture, a class `setup_method`, a `git ls-files` read); no live instance found
- **Files:** `tests/` (the repo_guard census)
- **Root cause:** the census matches the shapes it was written for
- **Fix:** open: two plants when the census is next edited
- **Status:** open
- **Tags:** repo-guards, census, tests
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-438 {#bug-438}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** H1.c3's local pack skills compile but are not copied into `.claude/skills/` (build-h1c3's report, 2026-11-30, summary `task-H1.c3-practice.md` `#open`); bsd-h1c3 (partial): a local pack's rule unit is also compiled without a copy into `.claude/rules/` (the same copy step)
- **Files:** `src/refmatrix/compose.py`, `src/refmatrix/instructions.py` (the local-pack render)
- **Root cause:** the copy step exists for packaged skills only; a local pack's skill reaches the compiled units but not the directory Claude Code loads skills from
- **Fix:** open: H1.c3's owner (the H1.c builder, L370) after H1.c3 merges; a `src/` change, so RED and GREEN separate (L379)
- **Status:** open
- **Tags:** composition, skills, local-pack
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

### bug-439 {#bug-439}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** seen-failing counts `def test_*` lines inside string literals as added tests: the fix-guard-set merge (`f4ab9038`) was flagged for `tests/test_test_lanes.py::test_reads_the_tree` and `::test_not_a_guard`, which are defs inside the `_GUARD_CASE` fixture string (test_test_lanes.py:363-374) and are never collected
- **Files:** `src/refmatrix/checks.py` (`builtin_seen_failing`)
- **Root cause:** the added-test scan reads `def test_` lines from the diff text, not the module's AST, so a planted test inside a fixture string reads as a new test that was never seen failing
- **Fix:** open: take added tests from the AST of the file at both sides (module-level and class-level `def test_*` only), with a planted fixture-string case; a `src/` change, RED and GREEN separate (L379); after fix-handoff-check merges (`checks.py` owner, L370)
- **Status:** open
- **Tags:** checks, seen-failing, false-positive
- **Prior:** `bug_registry#bug-418` / read / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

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

### bug-443 {#bug-443}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** bsd-h1c3 (partial, S3): a plain GMD citation in a local unit (`rel: amends -> [[adr-0007-instruction-architecture#practice-packs]]`) is refused as an amendment with the misleading reason "amendment changes the binding: bind[0].event"; AC-34(d) says a rel to a doc that is not a unit stays a GMD edge
- **Files:** `src/refmatrix/instructions.py:137,335-341`
- **Root cause:** every `rel: amends|supersedes` line in a local unit is read as a practice edge, whatever its target
- **Fix:** open: read a rel as a practice edge only when its target is a unit id; one agent, test first
- **Status:** open
- **Tags:** instructions, gmd, refusal
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-444 {#bug-444}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** bsd-h1c3 (partial, S4): the CLAUDE.md stance pair can land inside its YAML frontmatter when the frontmatter holds a `# comment` line; the frontmatter is corrupted with no error (backed up first; `--check` then reports it current)
- **Files:** `src/refmatrix/practices.py:676-677`
- **Root cause:** the first-heading search does not skip YAML frontmatter or fenced blocks
- **Fix:** open: skip the frontmatter and fences when finding the first heading; one agent, test first
- **Status:** open
- **Tags:** practices, claude-md, render
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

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

### bug-446 {#bug-446}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** A commit check whose builtin the running rmx does not have is reported as a failure with "fix it and amend": "rules builtin handoff-ac: no builtin check 'handoff-ac'" on every commit since b873aec0 (the deployed rmx 0.89.1 vs the compiled table)
- **Files:** `src/refmatrix/checks.py` (`run_checks`, the builtin lookup)
- **Root cause:** a missing builtin is an error of the check's runner (version skew), not a finding about the commit, but it is classed as a failed check
- **Fix:** open: report it as "could not run (the running rmx has no builtin X; deploy)", never as a failure to fix; one agent
- **Status:** open
- **Tags:** checks, version-skew, reporting
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-447 {#bug-447}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** build-1j amendment 8 (2026-11-30): taking ch-test-engineer, ch-implementer and ch-gap-master off the composition record's roster left their `.claude/agents/*.md` copies and the two retired `*.local.md` overlays in place; the render reports "unrostered … not compared" and keeps the file
- **Files:** `src/refmatrix/compose.py` (the render's agent copies)
- **Root cause:** the render compares and writes rostered agents only; it has no rule for a copy that has left the roster, so a roster cut needs a hand `git rm`
- **Fix:** open: an orphan rule (a copy the render once wrote and the roster no longer names is removed, backed up first); build-1j removed the five files by `git rm` (`dc1e462d`)
- **Status:** open
- **Tags:** compose, roster, generated-config
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

### bug-448 {#bug-448}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** The 0.90.1 deploy's `git merge --ff-only` in `~/refmatrix` (2026-11-30) ran the deploy tree's post-merge rules check, and `gmd-lint` failed it: "a linted GMD doc the store ingest excludes, by pattern `refmatrix` in /Users/tholley/.refmatrix/.refmatrix_ignore" for `.claude/PROJECT_PROFILE.md` and two eval READMEs
- **Seen again:** 0.90.2 (bug-462, closed as its duplicate) and 0.90.4 (2026-12-02): `git -C ~/refmatrix merge --ff-only cd330a51` drew `[rmx check] commit cd330a5 in /Users/tholley/refmatrix breaks 3 check(s)`: gmd-lint (this row), and pop-in-commit and seen-failing on `rel-0904`'s merge, whose POP change and E line live on master's merge `9040beb0` (the release is cut off master, L423). A check that cannot be satisfied in a tree no one commits in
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
- **Fix:** open: an error cell starts with `E ` or names an exception or failure; planted AC-id and description rows in both forms; slated 0.90.2 (go/no-go 1)
- **Status:** open
- **Tags:** checks, seen-failing, rule-7
- **Prior:** `bug_registry#bug-418` / read / salience-miss
- **Seen:** 1 · family test-isolation · guard prose-only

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
- **Status:** open
- **Tags:** process, tdd, separation-of-duties, l418
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-469 {#bug-469}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** merging master into a task clone trips `fixed-is-reachable` on bug-registry rows the merge brought in from master, not rows the branch wrote (red-240 at its L417 merge; green-241 named bug-062, 063, 067, 118, 183, 209, 330, 351), 2026-12-01
- **Files:** the `fixed-is-reachable` check (`src/refmatrix/checks.py`)
- **Root cause:** the check judges every registry row the merge commit's diff touches against its first parent, so rows that came from master look new to the branch
- **Fix:** judge only rows the branch's own commits change (diff against the merge base, or skip a merge's second-parent side); a planted case: a master-side row in a merge passes, a branch-side bad row fails
- **Status:** open
- **Tags:** checks, merge, bug-registry
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family generated-config · guard prose-only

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

### bug-479 {#bug-479}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** `tests/test_import_layering_census.py::test_a_member_reads_the_core_late_and_holds_no_global` fails on master `287a7cca`: `state_cmds.py:427: binds from the package (refmatrix.cli.ingest_cmds import BridgeStartRefused, start_bridge_job)`
- **Seen again:** 2026-12-01 (green-242a's lane, base `02d43ff4`): `test_l2_the_engine_imports_of_verbs_do_not_rise` also names `handoff.py`, 2 verbs imports (lines 649, 3140) against `L2_RATCHET["handoff"] = 1`; the second came with green-1k (`402f67bc` / `2fdaa151`)
- **Seen again:** 2026-12-06 (green-247's lane, base `eb48544c`, log `green-247-base-eb48544c.log`): both tests, same causes, now `state_cmds.py:428` and `handoff.py` lines 649, 3159; still open six days on because neither test is in a task's run (a repo guard, run at the release)
- **Files:** `src/refmatrix/cli/state_cmds.py:427`; `src/refmatrix/handoff.py:3140`
- **Root cause:** green-1k (`402f67bc`, 2026-11-30, task 1k D1/D2) imported a sibling member's names, against ADR 0006's member rule, and added an engine import of `verbs` in `handoff.py` past its L2 ratchet; 0.90.2/0.90.3's runs did not stop either
- **Fix:** `a5ac0e64` (fix-census, merged): `cli/__init__.py` re-exports `BridgeStartRefused` and `start_bridge_job` beside `ingest_gmd`, and `state_cmds._precompact_bridge` reads them as `_cli.<name>` (no sibling import); `handoff.py` has one `refmatrix.verbs` import, in `_verbs_late()`, which the digest writer and `focus_block` both call (`L2_RATCHET["handoff"]` stays 1). Run at `a5ac0e64`: `test_a_member_reads_the_core_late_and_holds_no_global` passes; `test_l2_the_engine_imports_of_verbs_do_not_rise` no longer names `handoff.py`, and still fails on `modgen.py: 3 imports of refmatrix.verbs, ratchet 0` (24.7, a different cause, left open for the lead)
- **Status:** fixed (`a5ac0e64`)
- **Tags:** layering, adr-0006, census, 1k
- **Prior:** `refmatrix/adr-0006-module-layout-and-layering` / read / check-gap
- **Seen:** 1 · family generated-config · guard `tests/test_import_layering_census.py::test_a_member_reads_the_core_late_and_holds_no_global`

### bug-480 {#bug-480}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** the session start after a /clear (2026-12-01) said `rmx rules: dispatcher failed 57 times since 2026-12-01T09:53:42-08:00 (last: Error: rules fire PreToolUse: /Volumes/littlebig/refmatrix-arch-242/workflow/agents/arch-242.md: line 49: `lane_runs=0` is not a positive integer)`: every tool call of arch-242 counted a failure, and its lane limit silently stayed the review default (6), not the 0 the lead meant
- **Files:** `src/refmatrix/agent_limits.py` (`hold_reason`, `has_limits_line`), `src/refmatrix/templates/skills/brief/SKILL.md` (item 8)
- **Root cause:** the lead's brief wrote `limits: … lane_runs=0` (a review agent with no lane runs); D4 allows positive integers only, and the brief skill's item 8 shows `lane_runs=N` without saying so. The dispatch hold (bug-467) checks only that a `limits:` line exists (`has_limits_line`), so a malformed line passes the hold and fails open on every later call
- **Fix:** open (a change, L413): the hold also holds an `Agent` call whose brief's `limits:` lines have problems (`parse_brief_limits`), naming each; the brief skill's item 8 says each N is a positive integer and that an agent with no lane runs says so in its rules, not with `=0`
- **Status:** open
- **Tags:** agent-limits, brief, dispatch-hold, 1m
- **Prior:** `task-1m-agent-run-limits#d4` / not-reached / retrieval-miss (session 99ebb612's transcript never opens the spec; the brief skill does not carry the rule)
- **Seen:** 1 · family docs-process · guard prose-only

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
- **Status:** open
- **Tags:** checks, seen-failing, notes, merge
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-487 {#bug-487}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** red-0904fix (session 40f5047c, 2026-12-01) started two `scripts/lane-mini.sh` runs with `run_in_background: true` at 23:18:46Z, said "Both lane runs are in progress; I'll continue when they complete." and ended its turn at 23:19:01Z. Its transcript records both `<task-notification>` (status completed, exit 0) as `queued_command` attachments at 23:19:21Z and 23:19:50Z, then nothing until the lead's SendMessage at 01:21:53Z: 2 h idle with its results on disk. The lead's /recall-state had not re-armed `scripts/utilization.py watch`, and the watch has no alert for this state anyway
- **Files:** `scripts/utilization.py` (STOP alerts: a stalled ask only), `.claude/skills/lane-verify/SKILL.md`, the `ch-builder` / `ch-runner` definitions (how an agent waits on a lane)
- **Root cause:** Claude Code queues a background task's completion for an idle teammate in the PARENT session: a `queue-operation` `enqueue` record in the parent transcript (the lead's 40f5047c.jsonl lines 215-216, 23:19:21Z / 23:19:50Z) whose content names the agent's `<tool-use-id>`; it starts no turn for it, and `remove`s it (lines 270-271, 01:21:55Z) only when something else wakes the agent (here the lead's SendMessage). The agent's own transcript gains nothing during the stall; the `queued_command` attachments are written there at the dequeue, after the wake, stamped with the enqueue time (measured by fix-487, 2026-12-01; the lead's first reading, an attachment written at enqueue time, was wrong). The lead's watch looked only for a tool call left waiting (an ask)
- **Fix:** `9879f7c4` (fix-487, a change; the lead's tests `54b516d8`, merged 2026-12-01): `agent_ledger.queued_completions` reads the parent transcript's tail for `queue-operation` enqueues naming a `<tool-use-id>` with no later remove; `last_activity` says `queued` when one names a tool call of the agent with no assistant record after it; `open_agents` reads the agent's transcript where its newest stop row puts it (it moves after a /clear) and keeps a queued stall over `idle since <stop>`; `utilization.py watch` STOP alert past 5 min; recall-state says it and the re-arm line; lane-verify `#foreground` and the ch-builder / ch-runner overlays. SA-1: a replay of red-0904fix's stall alerts at 6 min, none after the wake
- **Status:** fixed (`9879f7c4`)
- **Tags:** agents, background, task-notification, lane, utilization, harness
- **Prior:** `feedback_check_the_log_when_an_agent_idles_on_a_background_run#root` / injected / salience-miss (the lead had the rule in its index and said it would read the logs, then set no timer; the user asked "well?" 2 h later)
- **Seen:** 3 (green-216, 73 min; the 2026-11-26 utilization report's "agents idle with their runs long finished"; red-0904fix, 2 h) · family other · guard `tests/test_agent_limits.py::test_watch_stops_on_an_agent_idle_on_a_queued_completion`

### bug-488 {#bug-488}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** full-0904 (ch-runner, brief `limits: … lane_runs=1`) started the one full-suite run its brief allowed, in the background, and the next call was denied: `LIMIT lane_runs 1/1`; it could not poll the log and, told to stop the run (L431), could not kill it (`pkill -TERM -P 97441; kill -TERM 97441` denied). The lead killed it. Raised to `lane_runs=2`, the agent's next run (the change set) put it at 2/2 at once, the same lock
- **Files:** `src/refmatrix/agent_limits.py` (the stop at a limit), `.claude/skills/brief/SKILL.md` (item 8), `workflow/agents/full-0904.md`
- **Root cause:** the limit stops the agent when the count REACHES N (L403: at a limit every tool but SendMessage is denied), and a lane run is counted when it starts, so the Nth run can never be watched; a background run (the only way to wait past 10 min) is left unattended. The lead's brief gave a one-run runner `lane_runs=1`
- **Fix:** open (a change): at the lane limit deny only a further lane start (polls, reads and kills of the running one pass), or stop at an attempt past N; until then the brief skill's item 8 says a runner's `lane_runs` is its runs + 1
- **Status:** open
- **Tags:** agent-limits, lane, runner, brief
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-489 {#bug-489}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** the 0.90.4 change set at `6346b38a` (`rel-0904-changeset.log`, mini): `tests/test_repo_guards.py::test_every_repo_wide_scanner_carries_the_repo_guard_mark` failed: 4 tests read the repo's tree without `@pytest.mark.repo_guard`
- **Files:** the 4 tests the E line names; `tests/test_repo_guards.py`
- **Root cause:** tests added by process-v2-texts (`18553ced` / `d40fb7f8`) and row 1l (`495496c1` / `5b67e66d`) scan the repo without the mark; 0.90.2 and 0.90.3 ran no full suite, so nothing caught it (full-0904's reading)
- **Fix:** open: mark the 4 (a change). `f4b40714` (fix-0920b) marks the 19 at master (`test_repo_guards` census empty over them); red-248's two (`test_hooks.py`) are 24.8's and stay open
- **Status:** open
- **Tags:** tests, repo-guard, 0.90.3
- **Prior:** `none` / n/a / novel
- **Seen again:** 2026-12-06 (fix-census's and green-248's lanes): 21 tests read the repo tree without the `repo_guard` mark, 19 at master (`test_mod_gates.py`, `test_modgen.py`, `test_hooks_reproducible.py::test_hint_census_ratchet` among them) and 2 of red-248's (`test_hooks.py::test_no_claude_code_caller_of_rmx_mcp`, `::test_no_template_unit_or_hook_entry_names_the_old_tool_prefix`)
- **Seen again:** 2026-12-07 (full-0930, 0.93.0's full suite): 2 tests read the repo tree without the mark, `test_global_memory.py::test_every_memory_write_command_resolves_through_the_one_resolver` (L519) and `test_hub_http.py::test_6d_cli_bus_wait` (6d, reading `mod/src/generated/verbs.ts`); red-248's two no longer appear. fix-0930s marks the first and splits the second's verb and mod-surface read into the marked `test_6d_bus_wait_verb_and_mod_surface`, so the repo guard every lane run carries starts no hub
- **Seen:** 2 · family test-isolation · guard `tests/test_repo_guards.py`

### bug-490 {#bug-490}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** the 0.90.4 change set at `6346b38a`: `tests/test_instruction_dispatch.py::test_prefilter_starts_no_process[subagent-miss]` failed: `AssertionError: D2: a non-matching call started a process: 'rmx rules fire --event PreToolUse\n'`; it passed in full-0901 (0.90.1, local slot)
- **Files:** the generated PreToolUse prefilter line, `src/refmatrix/agent_limits.py` (suspected), `tests/test_instruction_dispatch.py`
- **Root cause:** not measured; full-0904 suspects row 1m's run limits (`48a7adda`, 0.90.3), which must count every subagent call, so D2's "a non-matching call starts no process" no longer holds for subagents
- **Fix:** open: measure first; then the test's subagent case states what 1m requires, or the line skips
- **Status:** open
- **Tags:** instructions, prefilter, agent-limits, 0.90.3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `tests/test_instruction_dispatch.py`

### bug-491 {#bug-491}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** full-0904 (ch-runner teammate) wrote its final report and SendMessage at 2026-12-02T02:36:43Z; neither reached the lead's session until about 04:10Z (delivered with the user's next message), while an AskUserQuestion was pending in the lead from about 02:2xZ to 04:02Z; the lead read the report from the agent's transcript at 04:02Z
- **Files:** none in rmx (Claude Code's teammate delivery); `scripts/utilization.py` cannot see it (the agent is idle, not stalled)
- **Root cause:** not measured (teammate messages appear held while the lead waits on an AskUserQuestion, and delivered only with the next user turn)
- **Fix:** open: briefs ask a teammate to SendMessage its report before its final text; the watch could flag an agent idle with an unsent final report
- **Status:** open
- **Tags:** agents, delivery, harness
- **Prior:** `bug_registry#bug-487` / read / novel
- **Seen:** 1 · family other · guard prose-only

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
- **Root cause:** open: either `practices.py` maps `supersedes` edges a second time (fold it into `supersede.py`, bug-325's one mapping), or its practice-unit edges are outside the memory guard's scope (allow-list it with that reason). Not decided by reading the guard's allow-list alone.
- **Fix:** open: one agent, a change: read both, then fold or allow-list with the reason in the test
- **Status:** open
- **Tags:** guard, supersede, memory-index
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-494 {#bug-494}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** green-243: `LIMIT lane_runs 13/12. The hook reads 12 as the limit, so your raise to 15 is not seen`; the clone's brief had no amendment line.
- **Files:** `/Volumes/littlebig/refmatrix-green-243/workflow/agents/green-243.md` (the brief the limits hook reads, `agent_limits.parse_brief_limits`)
- **Root cause:** the lead appended the amendment to the clone's working copy without committing it; the agent's branch switch (probe branch `green-243-probe-watchdog`) and return dropped the uncommitted change. The hook reads the clone's file on disk.
- **Fix:** re-written and committed on the agent's branch (`9dac86e1`), master's copy matched (`d83d1afa`). Rule for the lead: an amendment in an agent's clone is a commit, never a working-tree edit.
- **Status:** open
- **Tags:** limits, brief, amendment, lead
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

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

### bug-496 {#bug-496}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** red-244's report, `#slip` of `task-24.4-red-notes.md`: "I ran `find /` while looking for the engine's type files, against the brief's rule".
- **Files:** `workflow/agents/red-244.md` (hard rules: no filesystem search from `/`)
- **Root cause:** an instruction breach by the agent: the rule was in its brief and in `CLAUDE.md`-loaded memory; a second breach is BULLSHIT at the next ch-bsd pass (L380 (1)).
- **Fix:** none in code; the agent reported it. Candidate guard: a PreToolUse rule denying `find /` and `find / …` in Bash for agents.
- **Status:** open
- **Tags:** agent, instruction-breach, filesystem
- **Prior:** `feedback_never_search_from_root` / brief / salience-miss
- **Seen:** 1 · family docs-process · guard prose-only

### bug-497 {#bug-497}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** green-2610's `#open` (task 26.10 at `9cba615a`): "a stale impression lesson stays stderr-only (an existing test pins one line), so --check and the note do not name it; the missing-map finding is --check only".
- **Files:** `src/refmatrix/memory_index.py` (`_say_stale_lessons`, `check_classes`, the note line), `tests/test_memory_index.py`
- **Root cause:** 26.10 put map findings on the note line for the feedback map's own findings; two reports kept their older channel: a stale impression lesson (stderr, pinned by an existing one-line test) and a marked dir with no feedback map (`--check` only, to leave marked fleet dirs' indexes unchanged).
- **Fix:** open: in 0904-CF1's class fix (the next release), both reports reach the note line beside their stderr line, with a test through save-state and the SessionStart bridge (L445 (3)).
- **Status:** fixed `db239847` (CF1, POP row 1p; merged to master 2026-12-03)
- **Tags:** memory-index, class-map, hook-path, stderr
- **Prior:** `2026-12-01-pattern-scan-hook-stderr-not-a-surface` / brief / salience-miss
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-498 {#bug-498}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** measured by perf-slowverbs, `workflow/measurements/slow-verbs-2026-12-02.md` (branch `perf-slowverbs` `650a1a45`): 2 of 53 `rmx_query` daemon-op probes took 6.8 s and 42.2 s, each returning at the second `rmxd.log` logged a `watch flush`.
- **Files:** `src/refmatrix/daemon.py` (`_op_query`, `_store_lock`)
- **Root cause:** the query op takes the writer lock though it only reads; the CLI twin reads the snapshot in process, so `cli.log` never showed the wait.
- **Fix:** `_op_query` (no `explain`) reads the snapshot off `_store_lock` (`8a24074c`); `--explain` stays on the writer (`af799c96`); bsd-fix498 folds: the watch flush requests a snapshot after a flush that wrote (S1) and the writer fallback is bounded by `writer_wait_s=0` (S3) (`2e05dfc6`); merged `d927711a`.
- **Status:** fixed (`8a24074c`, reachable from master)
- **Tags:** query, lock, daemon, latency
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-499 {#bug-499}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** measured by perf-slowverbs, `workflow/measurements/slow-verbs-2026-12-02.md` (branch `perf-slowverbs` `650a1a45`): 3.31 s against 0.75-1.0 s with a valid cache on a quiet copy; the 4 live calls after a write took 3.9-5.2 s and all skipped the rerank.
- **Files:** `src/refmatrix/context.py` / `daemon.py` (the adjacency cache, the snapshot store per call)
- **Root cause:** the adjacency cache key changes on every write and the op opens a fresh snapshot store each call, so the first read after a write pays the rebuild inside its own budget.
- **Fix:** the daemon builds the new snapshot's adjacency off the request path (`Daemon._warm_adjacency`, `_start_adjacency_warm`, woken by `_snapshot_catalog`), keyed by the snapshot file's identity (`199dc57c`); merged `6abd3d89`.
- **Status:** fixed (`199dc57c`, reachable from master)
- **Tags:** context, adjacency, cache, rerank
- **Prior:** `bug_registry#bug-243` / unknown-transcript / check-gap (the lead sets reach and class under the M8 rubric)
- **Seen:** 1 · family budget-latency · guard `tests/test_adjacency_cache.py::test_first_context_after_a_write_meets_a_warm_adjacency`

### bug-500 {#bug-500}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** measured by perf-slowverbs, `workflow/measurements/slow-verbs-2026-12-02.md` (branch `perf-slowverbs` `650a1a45`): one copy measurement, 8.75 s for two new docs; live bursts of continuous `facts.log` growth of 16 s and 60 s.
- **Files:** `src/refmatrix/daemon.py` (the watch flush), `src/refmatrix/store.py` (`upsert_entity`)
- **Root cause:** the flush holds the lock across the batch instead of yielding between files as the ingest jobs do.
- **Fix:** the watch flush syncs per chunk (`_sync_watch_batch`), yielding `_store_lock` between chunks (`8a24074c`); merged `d927711a`. Cross-chunk bold-label and ADR refs: bug-508.
- **Status:** fixed (`8a24074c`, reachable from master)
- **Tags:** flush, lock, daemon
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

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

### bug-507 {#bug-507}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix498 (`workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md`) or fix-498's summary (`#open`), M3: the flush-yield test does not assert the queued flush carried all 6 paths.
- **Files:** `src/refmatrix/daemon.py`
- **Root cause:** see the symptom; found reviewing fix-498 (bug-498, bug-500).
- **Fix:** open.
- **Status:** open
- **Tags:** fix-498, lock, flush
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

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

### bug-512 {#bug-512}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** green-244's touched-module sweep (`green-244-c.log`) and its base run (`green-244-base-docs.log`, 2 failed, 5 passed): E line `- .main` (231 visible commands)` against `+ .main` (230 visible commands)`: `test_docs_generated.py::test_cli_tree_section_equals_its_render` and `::test_check_mode_reports_drift_and_apply_fixes_it` fail on the lane: the committed cli-tree section says 231 visible commands, the lane's render 230; same E lines at base `3426a12f`.
- **Files:** `docs/` cli-tree section, `tests/test_docs_generated.py`
- **Root cause:** not diagnosed: the dev tree's render and the lane's differ by one visible command (an environment-dependent command, or a section regenerated from a tree with one more).
- **Fix:** open.
- **Status:** open
- **Tags:** docs, cli-tree, generated, lane
- **Prior:** `none` / n/a / novel
- **Seen again:** 2026-12-07 (full-0930, 0.93.0's full suite): on disk 236 visible commands, rendered 237, on the lane and in the dev interpreter over the clone's `src/` alike: plain drift, 6d's `bus wait` added without a regen (not the first sighting's lane-only difference, which did not recur). fix-0930s regenerated the section with `scripts/gen-cli-tree.py` (its `--check` reads `ok` after)
- **Seen:** 2 · family generated-config · guard prose-only

### bug-513 {#bug-513}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** green-244's summary `#open` item 3 and `#census`: 24.2a R13's code-scan check for default bounds outside `@verb` misses `hub.rpc(timeout=30.0)` and module constants (`_MATRIX_WRITE_BUDGET_S`, `DERIVE_DENOTES_TIMEOUT_S`); widen it (arch-244 a2 (a)).
- **Files:** `src/refmatrix/hub.py`, `src/refmatrix/verbs.py`, the R13 check
- **Root cause:** the check matches inline literals in a verb body only; a keyword default on a call and a module constant are other forms.
- **Fix:** open.
- **Status:** open
- **Tags:** verbs, timeouts, task-24.4
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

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
- **Measured after a refresh (2026-12-02, the user's `rmx tldr-warm . --semantic`: warm 480 s, semantic index 780 s, ingest 1,983 s, 54 min, 62,068 entities; `workflow/review-output/tldr-warm-timing-2026-12-02.log`):** staleness is fixed (`parse_gmd`: 4 of 4 `src/` callers), but tldr's resolver, in `call_graph.json` and `metadata.json` alike, makes no edge for a call through a module object: `daemon_mod.ping(` has 51 `src/` sites and 5 known callers, all in `daemon.py`; `daemon.call(` 67 sites, 3 callers; `_sw.say_hook_report` none. This tree has 486 function-local `from refmatrix import <module>` lines, so most cross-module callers stay invisible after any refresh.
- **Root cause in tldr found and a fix measured (2026-12-03):** llm-tldr 1.5.2 `cross_file_calls._build_python_call_graph` puts `import pkg.mod as m` in `module_imports` but `from pkg import mod as m` in `import_map`, and its `attr` branch (`m.func()`) checks only `module_imports`; this tree writes the second form, so every such call is dropped. An 8-line `elif obj in import_map:` branch (the imported name as a submodule, keyed `(name, method)` in `func_index`), on a patched COPY of tldr over a copy of `src/`: edges 4,413 → 5,505 (+1,092, 0 lost; 1,091 of the added confirmed as `<obj>.<callee>(` in the caller), cross-module 487 → 1,579; `ping` callers 1 → 16 files (rg 15), `daemon.call` 1 → 17 (rg 16), `say_hook_report` 0 → 1, `resolve_root` 0 → 2 (rg 4 with its definition file); build 6-7 s. Left: `self.m()`, instance calls (`store.link()`), chained calls.
- **tldr-code measured (2026-12-03, the user approved the run):** the Rust rewrite v0.4.0 on a `src/` copy: 6,836 edges (2,500 `method`: self and instance calls), cross-module 1,932, callers 2,335 of 3,445 functions; module-alias calls resolved with no patch; 90% of its extra edges confirmed in the caller's source. Q212.
- **Live (2026-12-03, L464):** `scripts/patch-tldr.py --apply` on the tldr venv (verified), store backed up (`/Volumes/littlebig/refmatrix-backup-tldr-20261203-1501`), `tldr warm` over the repo 369 s (25,500 edges, was 20,297; `src/` 5,505, cross-module 1,579), loaded by a one-file sync of a touched `.py` (7 s, `_ingest_tldr`). In rmx: `calls:say_hook_report` 0 → 1, `calls:resolve_root` 0 → 26, `calls:ping` 7 → 179 (name-level, all `ping`s), `calls:call` → 218. Log `workflow/review-output/tldr-warm-patched-2026-12-03.log`. Upstream is archived (2026-07-13): no PR; the fix is on `tangentland/llm-tldr`. The cache goes stale again until row 1q ships.
- **graphify measured too (2026-12-03, L461):** `graphify update` on a copy of `src/` (3 s, 6,727 nodes, 5,643 `calls`) has the same blind spot: `ping` 1 of 15 caller files, `daemon.call` 1 of 16, `say_hook_report` 0, as tldr.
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

### bug-528 {#bug-528}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** arch-cf1, writing CF1's spec (read-only on the live state): `hook_failures.jsonl` holds 258 rows, 70 of kind `handoff`; `_said_rows` answers 83, so each SessionStart reports the other 175 rows again. Seen at this session's start: `rmx handoff agent: 33 agent-ledger failures since 2026-11-30…` and `rmx handoff: 70 compaction hook failures since 2026-11-30…`, newest 2026-11-30, re-said on 2026-12-02.
- **Files:** `src/refmatrix/instructions.py` (`_said_rows`)
- **Root cause:** `_said_rows` checks `rows` against `dispatcher + capture + agents`; task 1k added the `handoff` kind and the sum was not widened, so the check fails and it falls back to `dispatcher + capture`.
- **Fix:** open; in CF1 (its R4 covers every kind) unless Q206 says otherwise.
- **Status:** fixed `db239847` (CF1, POP row 1p; merged to master 2026-12-03)
- **Tags:** session-start, hook-failures, row-1p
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

### bug-532 {#bug-532}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** red-cf1 (CF1 RED, spec issue 2): with an impression lesson that names no memory file, `rmx save-state` prints the stale-lesson stderr line twice at `9069ec18`; hook text is paid in tokens, a duplicate line is a defect.
- **Files:** `src/refmatrix/memory_index.py` (`_say_stale_lessons`), its save-state callers
- **Root cause:** not yet read: two index writes per save-state each say it.
- **Fix:** open; a small change after CF1.
- **Status:** open
- **Tags:** memory-index, save-state, duplicate-line
- **Prior:** `feedback_hook_text_is_paid_in_tokens` / not-reached / retrieval-miss
- **Seen:** 1 · family memory-session · guard prose-only

### bug-533 {#bug-533}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** red-cf1 (CF1 RED, spec issue 3): `rmx memory index <dir> --check` prints `MEMORY.md: in sync` and then its class-map findings, and exits 1; after CF1 the stale-lesson findings take the same path, so a failing check still says `in sync`.
- **Files:** `src/refmatrix/memory_index.py` (`run` / `check_classes`), `cli` `memory index`
- **Root cause:** the sync verdict and the class-map findings are printed by separate steps.
- **Fix:** open; a small change after CF1 (say `in sync` only when nothing is found, or name it as the index-body verdict).
- **Status:** open
- **Tags:** memory-index, check, misleading-output
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-534 {#bug-534}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** bsd-0910's release pass ([[bsd-0910-fb4ae5f9]]): CF1's D6 exempts `curator status` as stdout-only; it prints the curator verb's warnings with `err=True` behind `|| true` (0910-S1).
- **Files:** `src/refmatrix/cli/hub_cmds.py`; the CF1 spec, ADR 0007, `tests/test_hook_wiring.py`
- **Root cause:** in the report.
- **Fix:** open; triaged after the release's go / no-go.
- **Status:** open
- **Tags:** bsd-0910
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-535 {#bug-535}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** bsd-0910's release pass ([[bsd-0910-fb4ae5f9]]): 26.10's D6 steps 1-3 (the draft feedback map, Q192) have no owner; live MEMORY.md 24,768 chars vs the 24,000 cap (0910-S2).
- **Files:** POP row 1f; `memory_index.py`
- **Root cause:** in the report.
- **Fix:** open; triaged after the release's go / no-go.
- **Status:** fixed 2026-12-04: the map drafted and merged `646c5941`, live per L475 (backup `refmatrix-backup-memdir-2610-20261204-0855`); MEMORY.md 23,088 chars, `--check` 0
- **Tags:** bsd-0910
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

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
- **Fix:** open: log the close failure (`d._log`) and count it; a change, one agent.
- **Status:** open
- **Tags:** daemon, read-path, silent-failure, 0910-B1
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-539 {#bug-539}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** 0.91.0's full suite (full-0910, `e6626eeb`): 8 failures whose tests lag an intended `src/` change. `test_ac4b_xii_c_one_hook_envelope_reader` flags `cli/verb_cmds.py:54` (`verb_run` parses a verb request on stdin, not a hook envelope; since `2863a2f9`). `test_ac2_replica_merge_matches_head_and_reference` ×2: `{'rows': 50015} != {'rows': 50014}` (green-242 added `idempotency_keys` to the merge; `tests/test_bulk_write.py:468` `POST_HEAD_TABLES` lacks it). `test_ac8b_ambient_prompt_snapshots_too` ×2: no recall event (its prompt is a `<task-notification>`, which L426's bsd-0904 S1 fix skips; since `6f99e67f`). `test_deferrals_clean` ×3: the `TODO` stoplist line moved to `stm_capture.py` (`5d2b9b95`), allow-list at `tests/test_deferrals_clean.py:106`; `pagerank.py:185` "not yet" (`3c8e3f65`).
- **Files:** `tests/test_agent_context_usage.py`, `tests/test_bulk_write.py`, `tests/test_deferrals_clean.py`, `src/refmatrix/pagerank.py` (a comment)
- **Root cause:** each change's own test run did not include these files (a task runs its own tests); the full suite is the first run that sees them.
- **Fix:** open: one change: a reviewed exemption for `verb_run`, `idempotency_keys` in `POST_HEAD_TABLES`, a non-harness ac8b prompt, the moved allow-list entry, the `pagerank.py` wording.
- **Status:** fixed `4ec400e0` (fix-539; 231 passed on rmxtest4; ac8b's prompt is a `<channel>` prompt, ambient and still read, the lead accepted)
- **Tags:** full-suite, 0.91.0, test-lag
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-540 {#bug-540}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** `tests/test_watch.py::test_run_watcher_picks_up_new_file`: `watcher did not fire: elapsed 30.0 s against the delivery deadline 30 s after 30 write(s); watcher thread alive=True (alive and silent: the observer never delivered ...), batches seen=0`, at `e6626eeb` and at the 0.90.1 baseline `c3e00d42` (passed in full-0901), while `fseventsd` held ~100% CPU all session.
- **Files:** `tests/test_watch.py` (the machine, not the code)
- **Root cause:** not measured: a pegged `fseventsd` is the leading guess (full-0910 triage).
- **Fix:** open: a test that cannot get an FSEvents batch says the observer is starved, not that the watcher is broken; the stuck `fseventsd` is the user's machine to restart.
- **Status:** open
- **Tags:** watcher, fsevents, environment, full-suite
- **Prior:** `finished-bugs#bug-091` / unknown-transcript / salience-miss
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-541 {#bug-541}

- **Opened:** 2026-12-04
- **Release:** 0.91.0
- **Symptom:** after `fseventsd` was restarted (L473, Q219), `rmx stats --stale` listed `docs/adr/0007-instruction-architecture.md` and `docs/adr/0008-two-tier-verb-host.md` (on-disk mtime 2026-12-03 22:37 and 23:11, `last_synced` 2026-12-03 01:58: edits the starved watcher never saw). `rmx sync -f <path>` (relative or absolute) printed `synced +1 ~0 -0 (touched=1)` on each of three runs (`sync.log`: `paths=1 +1 ~0 -0 touched=1`), and `rmx stats --stale` still listed both files 5 s later.
- **Files:** `src/refmatrix/cli/` (sync, stats), `src/refmatrix/store.py` (tracked rows)
- **Root cause:** not measured: either `sync -f` re-adds instead of updating the tracked row (`+1`, never `~1`) without moving `last_synced`, or `stats --stale` reads a snapshot the sync has not reached.
- **Fix:** open: measure which first (read the `tracked` row before and after one `sync -f` on a store copy).
- **Status:** open
- **Tags:** sync, stats, stale, watcher, fsevents
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-542 {#bug-542}

- **Opened:** 2026-12-04
- **Release:** 0.91.0
- **Symptom:** draft-2610 (26.10 D6 step 2): `memory_index.graph_from_store` on a fresh `Store(read_only=True)` of a catalog copy reads `store._partition_id` while it is still None and returns 0 ids, 0 subjects and empty `type_counts` with no message, while `successors` stays full; a marked render then had no subject lines and `--check-reach` failed on 290.
- **Files:** `src/refmatrix/memory_index.py` (`graph_from_store`)
- **Root cause:** the partition is resolved lazily (`store.partition_id`) and this reader takes the raw attribute; the daemon paths bind it first, so production looks unaffected (draft-2610's read).
- **Fix:** open: resolve `store.partition_id` first, and refuse loudly on an unresolved partition; a change, one agent.
- **Status:** open
- **Tags:** memory-index, silent-failure, partition
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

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

### bug-544 {#bug-544}

- **Opened:** 2026-12-04
- **Release:** 0.91.0
- **Symptom:** draft-2610: `feedback_prefer_existing_infra.md` carries `type: feedback` at the top level of its frontmatter, not under `metadata:`; the store reads it as `curated`.
- **Files:** `~/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory/feedback_prefer_existing_infra.md`
- **Root cause:** a hand-written file outside MEMORY-RULES `#frontmatter`; the same shape as 26.7 AC-S1's `reference_utilities_dir`.
- **Fix:** open: move `type:` under `metadata:` at 26.10's D6 step 4 (the live write, backed up).
- **Status:** closed 2026-12-04: a live memory file, no repo sha: `type` moved under `metadata` at L475's write (backed up first to `refmatrix-backup-memdir-2610-20261204-0855`)
- **Tags:** memory, frontmatter
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-545 {#bug-545}

- **Opened:** 2026-12-04
- **Release:** 0.91.0
- **Symptom:** `rmx memory index <memdir> --check-reach --root /Users/tholley/claude_tools/refmatrix` (the repo root, not its `.refmatrix/`) ran 50 route commands; each exited 1 with `Error: no refmatrix at /Users/tholley/claude_tools/refmatrix. Run \`rmx init\` first or set REFMATRIX_ROOT.`, and the telemetry still wrote `cli.log` (200 lines) and `query.log` (90 lines) into the repo root (moved to the session scratchpad).
- **Files:** `src/refmatrix/telemetry.py` (where `cli.log` / `query.log` resolve), `src/refmatrix/memory_index.py` (`--check-reach --root`)
- **Root cause:** not measured: the log path is taken from the given root before the store is found, and `--root` accepts a directory with no store.
- **Fix:** open: write telemetry only under a resolved store; `--check-reach --root` refuses a directory with no store before running any route.
- **Status:** open
- **Tags:** telemetry, check-reach, stray-files
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-546 {#bug-546}

- **Opened:** 2026-12-04
- **Release:** -
- **Symptom:** bsd-fix539 MEH-1 ([[bsd-fix539-47d4ab38#meh-1]]): fix-539's exemption filter and stale-entry assert have no committed must-fail case; the control at `:4030` plants only into the scanner. The probe (`3e321832`) showed both fire today.
- **Files:** `tests/test_agent_context_usage.py`
- **Root cause:** the fixer's SA-6 disclosed it; no control was committed.
- **Fix:** open: commit the probe's q1a / q1b cases (a parse beside `verb_run` in `verb_cmds.py`, a stale entry) as a control; a change, one agent.
- **Status:** open
- **Tags:** guard, must-fail, bsd-fix539
- **Prior:** `claude#test-discipline` / injected / salience-miss
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-547 {#bug-547}

- **Opened:** 2026-12-04
- **Release:** -
- **Symptom:** perf-relform's readers (`a6b85d93…`, `a60b86f4…`, `aa468033…`, `a1694ab3…`; `.refmatrix/agents/launches.jsonl`) each call `SubagentHandback` 4-5 times; each answers `{"success":false,"message":"Nothing was sent: the agent that spawned you is no longer running."}` and `[handback-send-enforce]` blocks the stop again (4-5 `stop` rows per reader). It succeeds after perf-relform sends the reader a message. perf-relform re-spawned the same reader 4 times chasing the answer.
- **Files:** none in rmx (`handback-send-enforce` is the Claude Code harness's, not rmx's); the cost lands on perf-relform's usage.
- **Root cause:** suspected harness: a teammate waiting on a foreground Agent call is seen as not running by its child's handback.
- **Fix:** open: a nested-reader brief tells the reader to write its answer to a named file and the parent reads the file; feedback drafted to Claude Code.
- **Status:** open
- **Tags:** agents, handback, harness, perf-relform
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-548 {#bug-548}

- **Opened:** 2026-12-04
- **Release:** -
- **Symptom:** SessionStart: "rmx rules: dispatcher failed 11 times ... rules fire PreToolUse: .../perf-relform.md: line 57: `lane_runs=0` is not a positive integer". The lead's amendment (`94deb3e0`) set `lane_runs=0`; perf-relform ran with no limit enforced from 09:41 to the fix.
- **Files:** `src/refmatrix/agent_limits.py:135`; the rules dispatcher's PreToolUse path.
- **Root cause:** the parser accepts only positive integers, and one bad `limits:` line fails the whole dispatch for that agent instead of refusing the line or failing closed.
- **Fix:** worked around: amendment `99fd314d` sets `lane_runs=1`. Open: accept 0 as "none allowed", and a bad limits line denies with its message instead of disabling the agent's rules. **Seen again 2026-12-06:** the lead's briefs leak-audit, arch-586 and arch-130 wrote `lane_runs=0`; the dispatcher failed 276 times from 13:24 to 16:27 (the live session's SessionStart report), so those agents ran with no rules and no limits; worked around by `lane_runs=1` in the two still running
- **Status:** recurring
- **Tags:** agent-limits, rules, brief, fail-open
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family other · guard prose-only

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
| bug-239 | closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: README.md:521 dated current count) | - | - |
| bug-240 | fixed b11e5e5 (0.84.0, deployed 2026-11-15) | - | ~0.83.0 |
| bug-241 | fixed b11e5e5 (0.84.0). AC-6 recount 2026-11-15 after deploy + `rmx reingest --force --no-sessions` (`workflow/review-output/recount-0.84.0-refmatrix.log`): target_unresolved `claude` 234 → 0, `project-profile` 38 → 0; misbound 928 → 0; landed 2,685 → 4,187 of 4,232; stale 807 → 8. The 37 still unresolved are bug-251 | - | ~0.83.0 |
| bug-242 | fixed e7f1c8e; guard landed `dec72c34` (task 31.3) | `dec72c34` | 0.88.0 |
| bug-244 | fixed (`b667a6df`; L420 triage 2026-12-01: 31.1 b667a6df, e692cb81) | `b667a6df` | - |
| bug-245 | fixed bba7313 (on master via b11e5e5; 0.84.0) | `bba7313` | 0.83.1 |
| bug-249 | fixed b11e5e5 (0.84.0; repo-scope lint test green in the 0.84.0 gate) | `2f533ef` | 0.83.1 |
| bug-252 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: one 0.84.0 timing, cause not measured) | - | - |
| bug-253 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open | `b0d5eabf` | 0.85.0 |
| bug-254 | fixed a0c7560 (T0.1', 29.4 stage 1; ships in the next major release (0.N.0), full-suite gate) | - | ~0.85.0 |
| bug-255 | fixed (`b667a6df`; L420 triage 2026-12-01: 31.1 b667a6df, e692cb81) | `b667a6df` | - |
| bug-256 | fixed (`c3e04d39`; L420 triage 2026-12-01: c3e04d39 (31.5 GREEN release A); scan.py composite_error said and counted) | `c3e04d39` | - |
| bug-257 | closed: duplicate of bug-221 (L136); built by 31.6 as bug-185 R10's rule | - | - |
| bug-258 | fixed (`e692cb81`; L420 triage 2026-12-01: e692cb81) | `e692cb81` | - |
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
| bug-325 | fixed `e3b7c8c7` | `e3b7c8c7` | 0.87.0 |
| bug-326 | fixed (`0443ad0c`; L420 triage 2026-12-01: 0443ad0c (U1 GREEN, D2c); hooks.py FOCUS_CAPTURE_MATCHER adds Agent, SendMessage, mcp) | `0443ad0c` | - |
| bug-329 | fixed | - | ~0.87.0 |
| bug-330 | fixed (pending H1.b merge) | `9af4fd77` | 0.87.0 |
| bug-331 | fixed (pending I1.b3 merge) | `a0a9b7ff` | 0.87.0 |
| bug-334 | fixed `a4419f5d` + `09470b8b` (I1.d, merge of `0cfa86d3`; L329, L335) | `a4419f5d` | 0.88.0 |
| bug-335 | fixed (`6a15082e`; L420 triage 2026-12-01: 6a15082e; "took < 8" gone from test_composition) | `6a15082e` | - |
| bug-336 | fixed (pending verification: mdworker CPU under load) | - | ~0.87.0 |
| bug-338 | fixed (`3ee63d80`; L420 triage 2026-12-01: 3ee63d80 AC-10 slug via cctree.slug_for) | `3ee63d80` | - |
| bug-340 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: cause not measured; live query.log drift; per-prompt hook latency) | - | - |
| bug-341 | fixed | - | ~0.87.0 |
| bug-344 | fixed dec72c34 | `dec72c34` | 0.88.0 |
| bug-345 | fixed | `5fafde1b` | 0.87.0 |
| bug-347 | fixed (`a2174bef`; L420 triage 2026-12-01: a2174bef doubled braces) | `a2174bef` | - |
| bug-348 | fixed `b645f260` (fix-348 `cb76ac4a`; L316, L317, L320) | `b645f260` | 0.88.0 |
| bug-349 | closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: one-off lane process held 85 min; no repro) | - | - |
| bug-351 | fixed 4b45b47c | `8485195d` | 0.88.0 |
| bug-352 | fixed `af642394` + `21bf851f` (R6 folds L325/L330/L333, merge of `d30e41e9`) | `af642394` | 0.88.0 |
| bug-353 | fixed `af642394` + `21bf851f` (R6 folds L325/L330, merge of `d30e41e9`) | `af642394` | 0.88.0 |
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
| bug-433 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 handoff.py:871 pops stale unnamed) | `8982e089` | - |
| bug-434 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 NO_DEADLINE_GRAPH_S knob) | `8982e089` | - |
| bug-435 | fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 test_memory_index.py:1854 ast census) | `8982e089` | - |
| bug-436 | fixed (live step, no sha; evidence `workflow/review-output/mini-floor-436.log`) | `14b2412a` | 0.90.2 |
| bug-437 | closed: obsolete, the code it names is gone (L420 triage 2026-12-01: checks.py:1043 never-red gone) | - | - |
| bug-441 | fixed `35fb30bb` (fix-441, L409; lands in 0.90.2) | `35fb30bb` | 0.90.2 |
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
| bug-481 | fixed (`83b238fd`) | `83b238fd` | unreleased |
| bug-482 | fixed (`83b238fd`) | `83b238fd` | unreleased |
| bug-478 | fixed (`af25e60b`) | `af25e60b` | unreleased |
| bug-487 | fixed (`9879f7c4`) | `9879f7c4` | unreleased |

## New rows {#new}

Append a new bug here as one row (the 11 columns below); the next `scripts/bug-registry-tidy.py` run moves it into the index and [[#details]]. {#new-body}

| ID | Symptom / error | File(s) | Root cause | Fix | Tags | Status | Seen | Family | Prior | Guard |
|----|----|----|----|----|----|----|----|----|----|----|
| bug-549 | `rmx context <function>` (resolved to its concept, the default path) prints the anchor's callers under `CALLS (calls)` and its callees under `CALLED BY`: `build_context`'s 23 tests listed as what it calls; `require_daemon` shown with 4 callers against 14. `PRIMER.md`'s `build_context(224) called_by:15 calls:83` reads backwards the same way (83 callers). perf-relform: 4 of 4 direction questions wrong in prose, Opus and Sonnet | `src/refmatrix/context.py:40` (`LINKAGE_LABELS`), `_concept_rows` (`context.py:1199`); the PRIMER renderer | for a concept anchor the `calls` bitmap holds the entities that call the anchor, but the label reads from the member's side, while every other label (`DEFINED BY`, `MENTIONED IN`) reads from the anchor; for a code-entity anchor (`_entity_anchored_rows`) the labels are right | fix-549g `07c603b5`: one direction table (`context.direction_from_anchor` / `linkage_label`, keyed by anchor kind and linkage) names every label; the context renderer and `primer.build_primer` read it, so `CALLS` / `CALLED BY` and `calls:` / `called_by:` mean the same for a concept anchor as for an entity one; tests `tests/test_context.py::test_context_direction_labels_read_from_the_anchor`, `tests/test_v2_features.py::test_primer_counts_read_from_the_concept` (open until the lead merges) | context, render, labels, direction, primer | fixed `07c603b5` | 1 | retrieval-ranking | `none` / n/a / novel | prose-only |
| bug-550 | `rmx context` prose prints no file for a non-code content hit: 10 of `bug-098`'s 15 rows carry no location though the bundle has `path`; perf-relform: 2 answers lost | `src/refmatrix/context.py:1502` (`_single_location`) | returns `None` for a `content` entry that is not code | fix-549g `07c603b5`: `_single_location` prints a content hit's path (entity path, else the evidence file) and its line when known, for every kind; test `tests/test_context.py::test_markdown_content_hit_prints_its_path_and_line` (open until the lead merges) | context, render, location | fixed `07c603b5` | 1 | retrieval-ranking | `none` / n/a / novel | prose-only |
| bug-551 | `rmx context plan-of-plans#queue` returns 1 neighbour (`part-of`) while the catalog holds 112 inbound `implements`, 54 `depends-on` and 827 `mentions` rows for it; `claude#no-silent-failures` likewise returns 1 (perf-relform, read-only catalog copy) | `src/refmatrix/context.py:1199` (`_concept_rows`) | a concept anchor reads only its `concept_id` side; typed `rel:` edges INTO a section are stored on the `entity_id` side, and a second entity of the same name exists | fix-549g `07c603b5`: `_section_inbound_rows` reads a `doc#anchor` concept's typed edges on the entity side (citing concepts only, no `mentions`-class linkages, capped per linkage), in the plain and the fused walk; test `tests/test_context.py::test_section_anchor_lists_the_typed_edges_into_it` (open until the lead merges) | context, gmd, sections, inbound-edges | fixed `07c603b5` | 1 | retrieval-ranking | `none` / n/a / novel | prose-only |
| bug-552 | `estimate_tokens` (chars / 4) estimates 11,111 tokens for the five prose renderings that measured 17,000 to 19,000 (1.7x to 2x under); a `max_tokens` budget admits about twice the tokens it names (the 9,500-byte hook clamp counts bytes and is unaffected) | `src/refmatrix/context.py:55` (`estimate_tokens`) | a fixed 0.25 tokens per byte; this text measures 0.38 to 0.50 tokens per byte (perf-relform's reader-run fits) | - (open: calibrate on measured text, or budget in bytes as the hook clamp does) | context, budget, tokens | open | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-553 | `rmx verb run rmx_context --session s --json` with the daemon absent exits 4 `VerbAbsentError` ("daemon not running"), recorded by red-245 (`mod/tests/fixtures/store_bodies.ts`): 24.5 d5's spawn fallback serves only verbs that run without a daemon, so the mod's `rmx_context`, the main read verb, answers an error whenever the daemon is down | `src/refmatrix/verbs_host.py` (in-process verb run); plan-24 24.5 d5 | `rmx_context` is a daemon-only verb; nothing gives it a daemonless read path on the verb surface | - (open: decide whether the verb gets a daemonless path, as `rmx context`'s grep floor intends, or the error stays; L480 (9) accepts the error for 24.5) | mod, verbs, daemon-absent, rmx-context | open | 1 | other | `none` / n/a / novel | prose-only |
| bug-554 | `rmx graphify-warm <path>` runs `graphify <path>`; graphify 0.7.16's `main()` answers `error: unknown command '<path>'` and exits 1 (`graphify/__main__.py:2729`), so the command ends `` `graphify` failed (rc=1) `` on every run (read from both codes, not run, to avoid a paid LLM pass). Its help also says graphify edges "layer additively on top of any existing tldr-derived index", which L481 rules out | `src/refmatrix/cli/ingest_cmds.py:470-478` (`graphify_warm`, added `0930b928`, 2026-05-17) | the command builds an argv graphify's CLI has no form for: a bare path, plus `--mode` and `--update`, which are not top-level flags (`graphify update <path>` is the code-only rebuild); no test runs it, `tests/test_verb_parity.py:794` only lists its name | - (open, with the 17.2a revision under L481/L482: run `graphify update <path>` and ingest with `--source graphify` as the store's only code source, or retire the command once the nightly owns the refresh; a CLI test with a fake `graphify` binary asserting the argv) | graphify, cli, code-graph, ingest | open | 1 | other | `none` / n/a / novel | prose-only |
| bug-555 | `rmx memory forget <id>` on a file-backed memory is undone by the next bridge run: in a scratch store, `forget_memory` returned True and the row was gone, then `ingest_gmd_paths(..., as_memory=True)` over the unchanged file brought it back (2026-12-05). The bridge runs at every session start and save-state, so a forget lasts until the next session; the command's help says only "Drop a memory" | `src/refmatrix/store.py:2893` (`forget_memory`), `src/refmatrix/cli/memory_cmds.py:1879`, the bridge (`cli._sync_memory_dir`, `ingest_gmd_paths`) | the forget purges the store rows only; the file stays in the memory dir and nothing records that it was forgotten, so the bridge sees a new file and re-ingests it | - (open: plan-34 slice 1, L483, L491: a tombstone the bridge, sync, reingest and log replay honour, and the file moved to history) | memory, forget, bridge, persistence | open | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-556 | The guardrail compiler (`.claude/p20-0/compile_guardrails.py`, every SessionStart) turns every `guardrail`-type memory in the store into auto-mode `allow` / `soft_deny` / `hard_deny` / `environment` rules with no notion of supersede, retract, tombstone or expiry, and with no check of where the memory came from: of the 5 compiled today, 3 are this repo's (`.claude/p20-0/guardrails/`), and `guardrail-two-writers-one-logical-db` was ingested from cliquedb's memory dir (`source: memory_sync_disk`) and governs this repo's permissions. With bug-555 a forgotten guardrail comes back at the next session start and recompiles, so a revoked permission cannot stick (found 2026-12-05 reading arXiv 2609.01836, "endogenous authorization laundering") (leak-audit L2, 2026-12-06: live in this repo: cliquedb's `guardrail-two-writers-one-logical-db` (hard_deny) and `guardrail-coordinator-lane-dispatch` (environment) are compiled into `.claude/settings.local.json` `autoMode.hard_deny[3]` and `autoMode.environment[1]`; ingested 2026-07-24 by a hook's `memory sync-disk` on cliquedb's guardrails dir, a route now closed) | `.claude/p20-0/compile_guardrails.py` (`rmx memory list --type guardrail`, then `memory get`) | the compiler trusts the store's guardrail rows as current and local: memory carries authorization, but no supersede, retract, expiry or provenance check stands between a row and a permission | - (open, plan-34 G10, L493: compile only live, unexpired guardrails whose source is this project's committed dir; honour tombstones and supersedes; report every rule it drops or refuses) | guardrail, auto-mode, authorization, memory, provenance | open | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-557 | 24.5 GREEN: 5 outbox tests (29, 30, 31, an engineWrite absent + spawn-failed case, `clear` › an entry queued before the clear) fail `AssertionError: expected 1 outbox entry, received 0`; the engine line: "test's store.get hook was skipped: test: JSON Parse error: Unexpected identifier \"undefined\"" (green-245 at `d3be0ef9`, log `green-245-ts1.log`) | `mod/tests/support.ts` (`answers()` `'store.get'`) | RED's test double (L480 (2)'s `harness()` and the kit world) answered `clone(w.store.get(key))` for every key; `clone` is `JSON.parse(JSON.stringify(x))`, which throws on `undefined`, so the first read of an unset key (the outbox before its first enqueue) failed. The engine answers `undefined` for an unset key (2.1.337 types, `$.store.get`) | the lead's test edit `7e91df19` (branch `lead-245`): an unset key reads `undefined`; GREEN's code unchanged and not catching the error (green-245's dispute, ruled by the lead) | test-double, mod, store, 24.5 | fixed `7e91df19` (merged with 24.5) | 1 | test-isolation | `none` / n/a / novel | `mod/tests/outbox.test.ts` (tests 29-31 read an unset outbox through the double) |
| bug-558 | Two headless probe sessions with the 24.5 mod (`lead-245` `7231e746`) stalled mid-turn for 11 and 15.5 min (2026-12-05 02:46:55-02:58:04 and 02:58:55-03:14:21 UTC): the tool's server had the call at once, but the session recorded neither its answer nor any health tick until it resumed; then the tick ran and the turn finished (`eval/mod_probe/batch4/batch4-results.md` `#ac8-stall`) | `mod/src/health.ts` (the tick), the marker timer, or the engine | unknown: not reproduced in three runs under the same conditions; two runs without the mod did not stall; the mod hooks no event on the stalled calls' path, so only its timers ran | none yet: the live check after 24.5's deploy watches for a turn that stalls with the mod loaded; a reproduction gets `--debug` and a process sample | mod, timer, stall, headless, 24.5 | open (unreproduced) | 1 | daemon-concurrency | `none` / n/a / novel | prose-only |
| bug-559 | 24.5 GREEN: the lane's `test_mod_gates.py` failure message held only the last 2,500 characters of `claude plugin test`, so the 5 failing TS tests' names and E lines were cut off; GREEN re-ran `claude plugin test` outside the lane on a `git archive` to read them (green-245 summary `#open` 1) | `tests/test_mod_gates.py:49` (`(r.stdout + r.stderr)[-2500:]`) | the gate quotes the run's tail, and the TS runner prints its failures above the tally | open: quote every `(fail)` line and its next line, then the tail (a small change) | tests, gate, mod, output | open | 1 | test-isolation | `none` / n/a / novel | prose-only |
| bug-560 | arch-248's census (24.8 `#rev-2026-12-06` rows 8, 9): `.mcp.json` is committed with an absolute `/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/rmx` command, and `install.sh`'s scaffold (the rsync branch and the `items` fallback at `install.sh:89`) copies it into every new project, so a new project's Claude Code runs this machine's dev venv (or nothing, on another machine) | `.mcp.json`, `install.sh:80-95` | a save-state's `git add -A` (`21b4adeb`, 2026-07-23) committed the workstation pointer `CLAUDE.md` `#mcp-servers` said stays uncommitted; the scaffold copies the template root whole | open: 24.8 R2 deletes `.mcp.json` and R4's walk covers `install.sh` and the repo root; `CLAUDE.md` `#mcp-servers` corrected 2026-12-06 | install, mcp, scaffold, config | open | 1 | generated-config | `CLAUDE.md#mcp-servers` / injected / salience-miss | prose-only |
| bug-561 | 24.6 GREEN (green-246 `#open` 1): RED test #41 `test_a_held_out_row_is_withheld_and_the_capture_names_its_span` failed at GREEN's head: `AssertionError: the delivered span is not the row: b'#3 corpus/plover_notes.md [doc] @corpus/plover_notes.md gr:L3 gr:w1 n=2'` | `tests/test_scan_prompt_block_order.py:615` | two items name one file (its concept row `#1 plover_notes.md#_h1` from the content match and its doc row `#3 corpus/plover_notes.md` from the grep floor; P showed both too); the test took the first row naming the file and held every span naming it to that row | the lead's test edit (lead-246): each delivered span is held to the row whose id is the event's name | tests, scan, hold-out, red | fixed `8379cf94` | 1 | test-isolation | `none` / n/a / novel | the test itself |
| bug-562 | the lead's 24.6 AC-9 run (green-246 `594ab696`, a scratch project made by `rmx init`): `rmx install-hooks --apply --mod-guard prompt,tool,stop,rules` printed `skip .claude/settings.json (already has rmx hooks; pass --force to replace)` and still wrote `flags.mod_guard`; the mod then worked every class while the unguarded shell entries ran too, and the session's ring held `input`, `say` and `Agent` twice | `src/refmatrix/hooks.py` (`MOD_GUARD`, the apply path), the `install-hooks` member | the flag is written apart from the settings render, so a skipped render leaves a recorded class with no guard (24.6 rev row 21's hazard: both transports inject) | green-246 amendment A2 (`c46fe21d`): the flag and the guarded entries land together or not at all; a skipped write records nothing and exits non-zero naming `--force` | hooks, mod, install, guard | fixed `c46fe21d` | 1 | generated-config | `task-24.6-context-and-observation#rev-2026-12-05` / brief / check-gap | prose-only |
| bug-563 | `tests/test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]` fails on master (green-247's lane, base `eb48544c`): `AssertionError: hint-printing functions outside a class table (PATTERN hint-route-not-followed #class-fix; table each, with a derived hint-following test): verbs.py:_trailer` | `src/refmatrix/verbs.py` (`_trailer`, near `:4120`); `tests/test_hooks_reproducible.py` (`_UNTABLED_HINTS`) | 24.6 GREEN (`ff6ead98`, R1 the curator text in the verb) moved the curator overflow trailer, which names `` `rmx curator status --json` ``, from `cli/hub_cmds.py:_trailer` into `verbs.py`; `_UNTABLED_HINTS` still lists it under `cli/hub_cmds.py`, so the census sees a new untabled hint (and a listed scope gone, masked by the first assert); the census is a repo guard no task of 24.6 ran | `a5ac0e64` (fix-census, merged): the `_UNTABLED_HINTS` entry `_trailer` moved from `cli/hub_cmds.py` to `verbs.py` (a moved hint, the list does not grow); `test_hint_census_ratchet` passes (4 cases) | hints, census, curator, 24.6 | fixed `a5ac0e64` | 1 | generated-config | `bug_registry#bug-414` / not-reached / retrieval-miss | `tests/test_hooks_reproducible.py::test_hint_census_ratchet` |
| bug-564 | bsd-0920 S1 (release pass over `v0.91.0..52846c49`): with `rules` recorded, the mod's rules leg allows every call when the daemon is busy (VerbBusyError at a full 4-worker write lane, a 9 s timeout, or 425); probe in bsd-0920's scratchpad | `mod/src/rules.ts` | R6's "every failure allows" was written for dispatcher faults; the shell's `rmx rules fire` makes no daemon call, so ask / deny units (subagent-store-write, dev-rmx-live-store, deploy-tree-edit, push-from-deploy, release-branch-commit) held under load and the mod's do not | `b2f8fb57` (green-0920r, merged): with 0920-B1 in the rules-leg group (the busy path runs the daemon-free verb, 24.5 d5's spawn path) | mod, rules, busy, 24.6 | fixed `b2f8fb57` | 1 | daemon-concurrency | `2026-09-14-PATTERN-busy-is-not-absent` / not-reached / retrieval-miss | `mod/tests/rules.test.ts` (`rules under load (bug-564)`) |
| bug-565 | bsd-0920 S2: parallel `stm.call_log_append` calls mis-index records: 4 threads x 20 trials left 45 of 80 unreadable (`the record at 0 is 'toolu_0_0', not 'toolu_0_1'`); `call_text` raises for them | `src/refmatrix/stm.py:1123` (`call_log_append`) | no lock; the record's offset is taken before the write (several Agent calls in one message race) | `f4b40714` (fix-0920b): `stm.call_log_append` holds `jsonl_ledger.locked` (public now) around the once-check, the offset and the index line; the threaded-append test (`test_stm.py`) reads back every record | stm, call-log, race, 24.6 | fixed `f4b40714` | 1 | daemon-concurrency | `bug_registry#bug-333` / not-reached / retrieval-miss | `tests/test_stm.py::test_parallel_call_log_appends_each_read_back_their_own_record` |
| bug-566 | bsd-0920 S3: `rmx mod enable` writes the settings backup `-rw-r--r--` under `~/.refmatrix/backups/settings/` (dirs 755) while `~/.claude/settings.json` is `-rw-------` (probe on a scratch HOME) | `src/refmatrix/modctl.py` (the backup write) | the backup copy takes the default umask, not the source's mode; readable by the lane users | `bc6553c6` (fix-0920a, merged): `compose.Backup.save(mode=)` creates the copy at the source's mode, `modctl._write` passes it | mod, settings, backup, permissions, 24.7 | fixed `bc6553c6` | 1 | other | `none` / n/a / novel | `tests/test_mod_operator.py::test_enable_adds_the_deploy_mod_to_the_user_env_and_keeps_other_keys[mode-0600]` |
| bug-567 | bsd-0920 S4: on the mod path an edit is never enqueued for sync when its observe was queued (daemon busy, or absent with a failed spawn); the replay does not enqueue either | `mod/src/observe.ts:73`, `mod/src/outbox.ts` | the edit's enqueue reads the observe answer's `refs`; the shell's `--enqueue-only` appended to `dirty.queue` with no daemon | `bf1a3905` (green-0920o, merged): with 0920-B2 in the outbox group | mod, outbox, sync, 24.5 | fixed `bf1a3905` | 1 | silent-failure | `task-24.5-mod-core#decisions` / brief / check-gap | `mod/tests/observe.test.ts` (the edit tools under a queued observe) |
| bug-568 | bsd-0920 M1: the mod runs in series what the shell ran in parallel (prompt: observe 25 s before scan, recall, curator; turn end: say, summarize, flush; tool call: observe 25 s and rules 9 s before the tool); never measured on a slow daemon | `mod/src/` | bounded per call, unmeasured end to end | open: measure on a slow daemon (a busy-lane fixture) | mod, latency, 24.6 | open | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-569 | bsd-0920 M2: an overflow line whose only cut id is longer than the line prints `rmx context … ; rmx focus composite`, and `rmx context` queries `…` as a symbol | `src/refmatrix/scan.py` (`_overflow_line`), `rmx context` | the ellipsis is popped only after at least one id | `f4b40714` (fix-0920b): `_overflow_line` prints `…` only after an id (none fits: `+N more`, plus `: rmx focus composite` for a cut composite); `rmx context` skips a trailing `…`, alone or last | scan, overflow, 24.6 | fixed `f4b40714` | 1 | retrieval-ranking | `none` / n/a / novel | `tests/test_scan_prompt_block_order.py::test_an_overflow_line_never_prints_ellipsis_without_an_id_before_it` |
| bug-570 | bsd-0920 M3: `rmx mod status` reads the whole `cli.log` into memory (75 MB, 0.86 s, 750 MB RSS on a copy of the dev store's log) | `src/refmatrix/modctl.py` (status) | the served-copy lookup reads every line | `bc6553c6` (fix-0920a, merged): `modctl._tail_text` reads the last 4 MiB (`LOG_TAIL_BYTES`) | mod, status, 24.7 | fixed `bc6553c6` | 1 | budget-latency | `none` / n/a / novel | `tests/test_mod_operator.py::test_status_reads_the_logs_tail_not_the_whole_file` (aea42724) |
| bug-571 | bsd-0920 M4: `modgen` with no `pyproject.toml` exits through an uncaught `ValueError` traceback (names the file, exits 1) | `src/refmatrix/modgen.py` | the version read raises past the CLI | `bc6553c6` (fix-0920a, merged): `modgen.main` catches the generation `ValueError`, prints `modgen: <message>`, exits 1 | modgen, errors, 24.7 | fixed `bc6553c6` | 1 | other | `none` / n/a / novel | `tests/test_modgen.py::test_a_tree_without_pyproject_toml_prints_one_error_line_and_exits_1` |
| bug-572 | fix-census's lane (`a5ac0e64`, `fix-census-a5ac0e64.log`): `tests/test_import_layering_census.py::test_l2_the_engine_imports_of_verbs_do_not_rise` fails `modgen.py: 3 imports of refmatrix.verbs, ratchet 0 (a module joining the list)`; masked at green-247's base behind handoff.py (`Left contains 2 more items`) | `src/refmatrix/modgen.py`; `tests/test_import_layering_census.py` (`L2_RATCHET`) | modgen renders the mod surface from the verb registry, so it reads `verbs`, three times, and the ratchet holds no entry for it | `bc6553c6` (fix-0920a, merged): `modgen._verbs()` is the one late import and `L2_RATCHET["modgen"] = 1` (the lead's ruling: a generator of the verb surface reads the registry by design) | layering, adr-0006, census, modgen | fixed `bc6553c6` | 1 | generated-config | `refmatrix/adr-0006-module-layout-and-layering` / read / check-gap | `tests/test_import_layering_census.py::test_l2_the_engine_imports_of_verbs_do_not_rise` |
| bug-573 | the lead never received three teammates' reports this session (fix-census 11:15Z, bsd-0920 11:18Z and 11:32Z, green-248 11:29Z): each agent's transcript shows its SendMessage or final text, ListAgents shows each idle, no notification arrived in 2 h; the reports were read from the transcripts | Claude Code teammate mailbox (2.1.337) | not lost but held: all of them (and green-247's from 10:54Z) arrived together when the lead's long turn ended; teammate messages reach the lead between turns, not mid-turn, so a lead turn that runs for hours holds every report | open: keep lead turns short while agents run (end the turn after a dispatch; the watch's exit wakes it), and read an idle agent's transcript when the watch shows its summary committed | agents, teammates, mailbox | open | 1 | other | `bug_registry#bug-487` / read / salience-miss | prose-only |
| bug-574 | bsd-0920 B3: the lead's 24.6 merge notes recorded mutant M7 surviving every cap assertion (`b4d40212`, "M7 ... survived it: the fixture's overflow line is short") and the merge went ahead; the fourth sighting of bsd-pattern-test-sized-below-its-property | `src/refmatrix/checks.py` (the merge-time checks), `.claude/rules/` | the pattern's class fix is a practice (plant the named mutant, see it fail before merge) with no check: a recorded survivor holds nothing | `1229a127` (fix-0920c): `builtin_seen_failing` also fails a line of the merge message, or of a summary or notes file the range adds or changes, that names a mutant beside `survived`/`survives`/`survivor` unless the line says `killed by <file>::<test> E <error>` for a test that exists; no declared kind exempts it (seen-failing 1.3.0) | checks, mutation, merge, pattern | fixed `1229a127` | 1 | docs-process | `bsd-pattern-test-sized-below-its-property#class-fix` / read / check-gap | `tests/test_instruction_checks.py::test_builtin` (the `seen-failing/` states) |
| bug-575 | green-0920o (`d05f67d3`): red-0920's `mod/tests/outbox.test.ts` `outbox across stores (0920-B2) > an entry queued under store A is never sent to store B, and is sent when A's session ticks` fails `AssertionError: B replays its own entry and none of A's` (Expected `["tu-B"]`, Received `["tu-B", "tu-B"]`) | `mod/tests/outbox.test.ts` (near `:205`) | the test reads B's whole fetch list, which holds B's own failed direct write (answered `missing` while B's daemon was absent) beside the replay; at RED's head the test stopped at its first assertion, so this line was never seen failing for its own reason | open: the lead's test edit, counting only the fetches after `upAgain(b.w)` (the requirement, B sends only its own entry, unchanged) | tests, mod, outbox, red | open | 1 | other | `bug_registry#bug-561` / read / salience-miss | `mod/tests/outbox.test.ts` (the test itself) |
| bug-576 | confirm-0920 S1: bug-574's survivor check misses a line only in notes staged in the merge commit (probe case A passes) and the plural `survive` (`mutants M7 and M9 survive` passes, case C) | `src/refmatrix/checks.py` (`hook_context` :183-201, `source_texts` :592-604, `_range_summaries` :804-812, `_SURVIVE_RE` :977) | for a merge the range is base..MERGE_HEAD, so only the message and the branch's files are read; the lead's merge notes are staged in the merge commit or committed to master; the regex has no `e` form | open: also read the `.md` files staged in the merge commit (as `pop-in-commit` reads the POP there) and widen to `surviv(?:e|ed|es|ing|ors?)`, a state for each | checks, mutation, merge | open | 1 | docs-process | `bsd-pattern-test-sized-below-its-property#class-fix` / read / check-gap | prose-only |
| bug-577 | confirm-0920 S2: no test fails when replay's save drops `ifVersion` (mutant O1, scratch `6e515ca0`: TS 151 pass, the 1 fail the canary) | `mod/tests/outbox.test.ts`; `mod/src/outbox.ts` (replay's `update`) | RED's concurrent test never replays; GREEN's row-4 race lands during the send, before the re-read (0920-red-notes `#issues` 5) | open: a writer landing between replay's re-read and its save, seen failing under O1 | mod, outbox, tests, race | open | 1 | test-isolation | `bsd-pattern-test-sized-below-its-property#class-fix` / read / check-gap | prose-only |
| bug-578 | confirm-0920 M1: `attachContext` (`rules.ts:146-151`) adds `context` to a `{deny}` answer: an ask the user rejects, or a post-half context on a denied call (`rulesPost` runs after a deny, which the shell's PostToolUse never did) | `mod/src/rules.ts` | the engine types the deny variant `context?: undefined` and skips a hook whose answer has the wrong shape; not verified on the engine, no test | open: no context on a deny; probe the engine's answer | mod, rules, shape | open | 1 | other | `none` / n/a / novel | prose-only |
| bug-579 | confirm-0920 M2: the `rules.ts:15-16` header says a held context is "never dropped unsaid", while `hold` (`:123-134`) says only the first overflow drop | `mod/src/rules.ts` | the header predates the cap's once-only line | open: the header says what `hold` does | mod, rules, docs | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-580 | confirm-0920 (pre-existing): the rules leg allows on `TransportUndialable` (`session.ts:177-185`) and on a daemon `VerbAbsentError`, though the daemon-free path could decide | `mod/src/rules.ts`, `mod/src/session.ts` | L503 (2)'s busy kinds were the daemon-load cases; an undialable socket and an absent verb were left as failures | open: those take the daemon-free path too (row 6b's triage) | mod, rules, absent | open | 1 | daemon-concurrency | `task-24.6-context-and-observation#r6` / brief / check-gap | prose-only |
| bug-581 | confirm-0920 (pre-existing): the outbox's caps (`outbox_max_entries`, the byte cap) count every store's entries in the shared plugin store, so one project's session can drop another's entries, said only in the dropping session (green-0920o `#open` 4) | `mod/src/outbox.ts` | the outbox is one per-plugin file (`$.store`) shared by every project | open: per-store caps or a per-store key (row 6b's triage) | mod, outbox, caps | open | 1 | silent-failure | `bsd-0920-52846c49#b2` / read / check-gap | prose-only |
| bug-582 | the lead, 2026-12-06, reading a copy of this store's catalog for `memory-viascope` remnants: `pagerank` holds 29,431 rows under `partition_id` 2612, which has no `partitions` row (the table lists 4 `refmatrix` and 68 `sessions-refmatrix`); all computed at one time, 1788569146 (2026-09-04 17:45 PDT); 18,924 still name a live entity | `.refmatrix/catalog.*.duckdb` (`pagerank`); the partition drop or merge path that left it ; leak-audit L5: also viascope 77,372 rows under id 3 and cliquedb 8,865 under 39, all written by the 2026-09-04 `reingest --force` runs | unknown: a partition removed or renumbered without its `pagerank` rows (the drop path deletes no derived rows keyed by `partition_id`) | open: find the 2026-09-04 event; the class fix is a drop that clears every `partition_id`-keyed table, and a check that fails on a `partition_id` with no `partitions` row; the live delete is a daemon op, backed up, on its own go (plan-33's orphans step, row 6b) | store, pagerank, partitions, orphans | open | 1 | graph-consistency | `none` / n/a / novel | prose-only |
| bug-583 | the lead, 2026-12-06: `memory-viascope` is in no fleet store (`rmx partition list` in all 9 stores and the global store), yet `eval/memory_recall/pool_candidates.py:45` defaults `--partition memory-viascope` (its usage line 15 and `eval/memory_recall/README.md` say so too) and `tests/test_memory_bulk_forget.py:116` and `tests/test_partition_audit.py` describe it as live | `eval/memory_recall/pool_candidates.py`, `eval/memory_recall/README.md`, `tests/test_memory_bulk_forget.py`, `tests/test_partition_audit.py` | viascope's memory rows were merged into its project partition after 0.5.0 and the `memory-<project>` partitions were removed; these files were never updated | open: the eval takes the project partition (or requires `--partition`), the README and the test texts say the partition is gone; a small change (row 6b) | eval, partitions, docs | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-584 | leak-audit L1 (2026-12-06, the lead re-counted on a copy): 211 of the global store's 232 memory rows come from other projects' memory dirs (cliquedb 183, portal 16, `~/Desktop/job-search` 5 with private non-work data, `claude_tools/gmd` 4, cat-herder's p20-0 guardrails 3), and SessionStart and per-prompt recall run `--scope both`, so any project can be handed them | `src/refmatrix/discovery.py` (`resolve_root`: `_store_walk(cwd) or user_home()`), the bridge, `save-state`, `memory sync-disk` | a memory write from a dir with no store (a project never `rmx init`ed, a worktree, a clone) falls back to the global store; last on 2026-11-16 | `9f4dc25e` (fix-584, branch `fix-584`; the lead records `fixed` on master after the merge): the route closed under L516. `discovery.refuse_storeless_memory_write` is the one check and `cli._memory_write_root` the one resolver every CLI memory write takes (`memory add`, `ingest-gmd --as-memory` sync/`--detach`/`--progress`/`--prestage`, `memory sync-disk`, `save-state` and `--precompact`, `focus summarize --promote`, `session ingest`): with no `REFMATRIX_ROOT` and no project store, the write is refused before anything is written (`Error: no store here: run rmx init, or pass --global`, exit 1) unless the cwd is the home dir or its own Claude project dir and every source memory dir is the home dir's own; `--global` (new on `ingest-gmd`, `memory sync-disk`, `save-state`) is the explicit route; reads unchanged. MCP verbs never fell back to global (`mcp._target_root` uses `store_for_cwd`). A1 (`8e7a7bc3`, L519): `memory forget`/`bulk-forget`/`link`/`retag`/`reclassify`/`dedup` (through `_memory_write`), `memory compile --apply`, `memory brief --save` and `focus change-subject` take the resolver too; `rmx verb run` with a memory-write verb answers a `StorelessMemoryWrite` envelope (`verbs.refuse_storeless_verb_write`); the MCP half is bug-594. The 211 rows' removal stays the lead's live step, backed up ([[cross-project-leak-audit-2026-12-06#l1]]) | global, memory, isolation, privacy | fixed | 1 | memory-session | `none` / n/a / novel | `tests/test_global_memory.py::test_storeless_memory_write_is_refused_loudly` (21 paths), `::test_memory_write_with_a_store_or_global_route_still_writes` (8 routes), `::test_verb_run_refuses_a_storeless_memory_write_as_an_envelope`, `::test_every_memory_write_command_resolves_through_the_one_resolver` (guard; must-fail `::test_the_resolver_guard_fires_on_a_planted_bypass`) |
| bug-585 | leak-audit L4: the global store holds 4,739 learned grep rows from outside any store root (1,653 pytest temp dirs, 121 `~/Library/Mail`, 2 `~/.ssh`, other projects' trees; paths, lines and the pattern only, no file text) and 40,104 unlinked concepts; project stores hold a few (refmatrix 138, atldb 99) | `src/refmatrix` `_learn_grep_hits` | no memory-only check for global and no root check; `~/.refmatrix/learn.off` is the only gate | open: a root check and a memory-only refusal before learning is turned back on; the rows forgotten (`--kind doc/code`, `--like 'query/*'`) and vacuumed, backed up ([[cross-project-leak-audit-2026-12-06#l4]]); global's 4,739 rows and 645 `query/` concepts forgotten 2026-12-06 16:41, vacuumed (L516); the class fix and the project stores' rows stay open | grep, learn, global, isolation | open | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-586 | bug-098 recurring (leak-audit L3): project rows land in session partitions: refmatrix 2,663 code/doc and 211 `tracked_files` in partition 68, cliquedb 563 and 241, viascope 538 `tracked_files`; refmatrix's last such write 2026-12-01 20:21, after the 10-08 repair; each write minute coincides with a session ingest and a sync | `src/refmatrix/daemon.py` (`_partition_keeping_yield` near 4181; `_op_sync_since`, `_op_sync_files`, `_op_flush_queue`) | the yield releases `_store_lock` with the sessions partition still bound, and the sync ops bind no partition, so they write into it (bug-423's stated cause, a race fixed in 0.77.1, is stale) | class fix (green-586, spec [[task-bug586-write-ops-bind-partition#rule]], L522): R1 `Store.home_partition` is every default in `daemon.py`; R2 every `_store_lock` hold goes through `_daemon_bind` (binds the named partition or home, unbinds before release; `_op_part_ctx`, `_writer_lock` removed); R3 `_partition_keeping_yield` installs home before it releases and reinstalls the holder's binding after, through `Store.binding()` / `rebind()` / `home_binding()`; the live cleanup is the spec's `#cleanup`, after 0.93.0's deploy ([[cross-project-leak-audit-2026-12-06#l3]]) | daemon, partitions, sessions, binding | recurring | 2 | daemon-concurrency | `bug_registry#bug-098` / read / check-gap | `tests/test_ingest_partition_yield_race.py` T1 (10 write ops during a parked session ingest), T2 (the yield releases bound to home), T3 (AST guard: every hold through `_daemon_bind`, no binding access in `daemon.py`) |
| bug-587 | full-0920 (0.92.0's gate, `725b7abc`): `health > the status line for up, busy, absent, skew, hub down (5 cases)` expected no `≠` and got `v0.91.0≠v0.92.0 \| hub v0.91.0≠v0.92.0`; it fails `test_mod_gates::test_claude_plugin_test_passes_every_ts_test_file` and `::test_the_unmutated_copy_passes_the_transport_tests` (`claude plugin test mod: exit 1`) | `mod/tests/support.ts:30` | the fixture hard-codes `STORE_VERSION = '0.91.0'` while the release bump renders `MOD_VERSION` 0.92.0 into `mod/src/version.ts`, so every bump breaks it | `ffd63229` (fix-0920d): `STORE_VERSION = MOD_VERSION`, imported from `mod/src/version.ts` (modgen's render), and `health.test.ts`'s status-line regex, which carried the same literal, is built from `STORE_VERSION`; `claude plugin test mod` on a `git archive` of `ffd63229`: 148 pass, 0 fail; both `test_mod_gates` cases pass (log `fix-0920d-2`) | mod, tests, version, fixtures | fixed | 1 | generated-config | `none` / n/a / novel | `mod/tests/health.test.ts` (the status line for up ... (5 cases)) reads `STORE_VERSION`; no version literal left in `mod/tests` (`rg`) |
| bug-588 | full-0920: 6 `test_recall_hook_budget` tests (ac2 [2000/4000/9000], s1 [20/30], ac12) fail `the generated scan command chains no curator status: ...` | `tests/task25_1_support.py:195` (`scan_prompt_part`) | it cuts the command at `" ; rmx curator status"`, and 24.6 GREEN (`ff6ead98`, R8) made the curator leg a counted subshell (`src/refmatrix/hooks.py:820-822`), so the text it looks for is gone | `ffd63229` (fix-0920d): `scan_prompt_part` cuts the curator leg by `hooks._curator_status_cmd`, reads the scan argv out of the `_counted` wrapper (rendered around a sentinel) and returns `HOOK_ENV + argv`, so an appended `--max-bytes N` is an argument, not text after ` )` (bash: `syntax error near unexpected token --max-bytes`), and `_ok` sees the command's own exit (the wrapper always exits 0); `ac12_scan_prompt_alone` and `ac2[scan_prompt-9000]` pass (log `fix-0920d-2`). The fix exposes 4 cases whose assertions predate 24.6 A1: `ac2[scan_prompt-2000/4000]` and `s1[scan_prompt-20/30]` assert stdout <= N, but 24.6 A1 prints the overflow line outside N under `SCAN_OVERFLOW_LINE_BYTES` (`hook_budget.py:37`); a new row, the lead's (assertions unchanged per the brief) | tests, hooks, generated-command | fixed | 1 | generated-config | `none` / n/a / novel | `tests/task25_1_support.py::scan_prompt_part` asserts the generated form (curator leg, `_counted` head and tail, `rmx scan-prompt` argv) and fails naming the command |
| bug-589 | full-0920 and full-0910: `test_hook_cost_baseline::test_a_planted_slow_entry_is_timed_above_its_sleep_and_the_floor_stays_low` fails `assert 37.81 < 20` (0.91.0: `42.39 < 20`) | `tests/test_hook_cost_baseline.py` | a wall-clock floor measured under suite load; its only record was an E-load label in `task-24.0-red-notes.md`, never a row | open: a load-independent floor or a strict xfail naming this row (rule 8); row 6b | tests, timing, load | open | 2 | budget-latency | `none` / n/a / novel | prose-only |
| bug-590 | `scripts/utilization.py watch` exits 3 every run on `agent fix-0920b idle for 312 min on a queued task-notification` (2026-12-06), after fix-0920b was merged and then stopped by TaskStop | `src/refmatrix/agent_ledger.py` (`open_agents`, `queued_completions`), `scripts/utilization.py` (`waiting_alerts`) | a teammate stays open after any stop (`STAYS_AFTER_STOP`), and a completion enqueued in the parent transcript with no remove reads as a stall whatever the stops say; a teammate the lead stopped can never take the turn that removes it, so the alert never clears and the watch is useless until it is messaged | open: a TaskStop (or a merged branch) closes the launch in the ledger, or the watch takes an acknowledgement; the lead's workaround was a SendMessage, which resumes the stopped teammate | agents, ledger, watch | open | 1 | other | `none` / n/a / novel | prose-only |
| bug-591 | fix-0920d (after bug-588's helper fix): `test_recall_hook_budget` `ac2[scan_prompt-2000]` E `scan_prompt: 2125 B > --max-bytes 2000`, `ac2[scan_prompt-4000]` E `4080 B > --max-bytes 4000`, `s1[scan_prompt-20]` and `s1[scan_prompt-30]` E `scan_prompt put 481 B on the wire > --max-bytes 20` (the payload is the `+27 more: rmx context …` line alone) | `tests/test_recall_hook_budget.py` (the ac2 and s1 cases) | the tests assert stdout ≤ N; L497 q3 (24.6 A1, `55937fa8`) puts the overflow line outside the budget under its own cap (`hook_budget.SCAN_OVERFLOW_LINE_BYTES`), so the hook's clamp is N plus that cap; bug-588's broken helper hid it | `547bac86` (fix-0920d, L518): `_scan_split` splits scan-prompt's stdout into the content and the last `+N more` line, each as its bytes on the wire; `ac2[scan_prompt-*]` and `s1[scan_prompt-*]` assert the content ≤ N and the line ≤ `hook_budget.SCAN_OVERFLOW_LINE_BYTES` (imported); `s1`'s `== n` edge stays for the other two producers (at 20/30 B no scan row fits; the scan's edge is `test_scan_prompt_block_order`'s); log `fix-0920d-3`: `21 passed in 30.12s` | tests, hooks, budget | fixed | 1 | budget-latency | `task-24.6-context-and-observation#rev-questions` / brief / check-gap | `tests/test_recall_hook_budget.py` `ac2` and `s1` (scan_prompt cases) assert L497's clamp |
| bug-592 | the 0.92.0 live check's session (`8ff1cca5`, 2026-12-06 16:27): SessionStart `compile_guardrails: rmx ingest-gmd --as-memory /Users/tholley/claude_tools/refmatrix/.claude/p20-0/guardrails exited 1: Error: ingest already active: job 7c7fea9dd138 (0/508 files)` and `guardrail seed step FAILED — the store may not reflect .claude/p20-0/guardrails/; nothing compiled` | `.claude/p20-0/compile_guardrails.py`, the SessionStart entries | the guardrail seed runs its own ingest while the same SessionStart's sync ingest job holds the store's one ingest slot, so it is refused and nothing compiles; after a deploy (508 changed files) the collision is near certain | open: the seed waits on or joins the running job (or the compile skips the seed when the guardrail files are unchanged); row 6b | guardrails, session-start, ingest | open | 1 | other | `none` / n/a / novel | prose-only |
| bug-593 | the same SessionStart report: `rmx hooks: 2 hook command failures since 2026-12-06T16:25:53 (last: PostToolUse: sync enqueue: json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0))`, during the lead's fleet `install-hooks --apply` and daemon relaunches | the PostToolUse enqueue entry (`--enqueue-only`) | unknown: a JSON file read while another process rewrote it (the install's `rmx-hooks.json`, or the queue file) is the likeliest; not reproduced | open: find the file the enqueue read at 16:25:53; a reader of a file another process rewrites reads it atomically (the writer replaces it) | hooks, enqueue, json | open | 1 | silent-failure | `none` / n/a / novel | prose-only |
| bug-594 | fix-584's census (2026-12-06): a store-less MCP `rmx_memory_add` or `rmx_save_state` with no daemon reaches `local_write(create=True)` and makes a new store at `<cwd>/.refmatrix` | `src/refmatrix/verbs.py` (the MCP write verbs' `local_write` fallback) | a write with no daemon and no store creates one where the session happens to be, so a stray store appears in any dir an MCP client runs from | `8e7a7bc3` (fix-584 A1, branch `fix-584`; the lead records `fixed` on master after the merge): `mcp._target_root` runs `verbs.refuse_storeless_verb_write(verb, args, cwd)` before its cwd fallback, so a memory-write verb (`verbs.writes_memory`: `rmx_memory_add` without `to_global`, `rmx_save_state`, `rmx_change_subject`, `rmx_memory` add/forget/bulk_forget/link/retag/reclassify/dedup and brief with `save`, `rmx_memory_compile` with `apply`, `rmx_focus` summarize with `promote` and not `global_`) from a cwd with no store is an isError reply carrying the L516 line before the verb runs, and `local_write(create=True)` is never reached; the home dir and its own memory dir keep the global store, a project cwd its store | mcp, store, isolation | fixed | 1 | memory-session | `bug_registry#bug-584` / read / novel | `tests/test_global_memory.py::test_mcp_storeless_memory_write_is_refused_and_creates_no_store` (4 verbs), `::test_mcp_memory_write_in_a_project_still_writes_that_store` |
| bug-595 | arch-586's spec (Q246 q7, L522): a live rename of a partition that a daemon job holds bound is not covered by bug-586's binding rule | `src/refmatrix/daemon.py` (the partition rename op; `_daemon_bind`) | a rename changes the name a held binding resolves by while the job still writes under it | open: decide whether a rename waits for the job or refuses while one is bound; row 6b's triage | daemon, partitions, rename | open | 1 | daemon-concurrency | `bug_registry#bug-586` / read / novel | prose-only |
| bug-596 | merging a ch-bsd report fails `seen-failing` (decb2c61): "a surviving mutant is recorded without the test that kills it" on the report's own finding (bsd-0930 #b2) | `src/refmatrix/checks.py` (seen-failing's survivor lines, bug-574) | the survivor check reads every file the branch adds, a findings report included, where a recorded survivor IS the finding and its kill is the fix round's; seen again 2026-12-07 merging tri-6b, on `workflow/plans/6b-triage.md`'s one-line summary of open bug-189 ("mutant S3 survives"); the check reads the branch's files, so the cell was reworded on the branch (`ad474d8f`) | open: exempt `workflow/bullshit/` reports whose survivor line is a BULLSHIT or GATE finding with an OPEN.md row, and lines that cite an open registry row, or read the row's fix instead | checks, seen-failing, bsd | open | 2 | docs-process | `bug_registry#bug-574` / read / check-gap | prose-only |
| bug-597 | bsd-0930 B3 (2026-12-06): `rmx forget <name>` (or `--kind memory`, `-y`) and `rmx verb run rmx_curate` from a store-less dir reach the global store and delete its memory rows, behind a preview and a confirm | `src/refmatrix/cli/removal_cmds.py` (`_curate`, `forget_cmd`), `src/refmatrix/verbs.py` (`writes_memory`: no `rmx_curate`), `src/refmatrix/cli/__init__.py` (`_matrix_verb`, `_memory_write_root`'s docstring), `src/refmatrix/cli/graph_cmds.py` (`_canon_verb`), `src/refmatrix/cli/catalog_cmds.py` (`derive_denotes_cmd`), `tests/test_global_memory.py` (`_SINK_NAMES`, `_SINK_VERB_ATTRS`) | fix-584's census and its AST guard keyed on command names (a hand list of sinks), not on the resource, so the generic curate route was never a sink; L528 found the graph writes (`rmx_matrix`, `rmx_canon` link, `rmx_derive_denotes`) on the same global fallback | `14bf8cc2` (green-0930f, branch `green-0930f`; the lead records `fixed` on master after the merge; L525, L528): `verbs.writes_memory` refuses `rmx_curate` protect/unprotect/noise/unnoise and a forget that is not a dry run, and the graph writes (`STORELESS_GRAPH_WRITE_VERBS`: each action of their `writes`), so `rmx verb run` and the MCP cwd fallback refuse them store-less; the CLI's `forget` (resolved before its preview and prompt; `--dry-run` keeps `_root()`, A1 (7)), `protect`, `unprotect`, `noise`, `unnoise`, `_matrix_verb`'s write actions, `canon link` and `derive denotes` take `_memory_write_root`; from `$HOME` they act on global (L519 (2)). A2 (`738c8485` tests, `149b97dd` src): the guard counts a write verb's call whose action is not a literal read action (a variable or `**kw` forwarded) as a sink, so `_matrix_verb`, `_canon_verb` and `focus_cmds._focus_verb` take the resolver when `writes_memory` says their call writes; the refusal never advises a flag the command lacks (a command with `--global` keeps L516's line; every other command, `rmx verb run` and MCP say `no store here: run rmx init, or run it from your home dir to act on the global store`). Residual: `_SINK_NAMES` (the CLI's own funnels) stays a hand list (A1 (8)) | memory, store-less, forget, curate, guard | fixed `14bf8cc2` | 1 | silent-failure | `bsd-pattern-control-point-claim-without-census#amend-census-the-resource` / brief / salience-miss | `tests/test_global_memory.py::test_every_write_verb_is_refused_storeless_or_exempt` (census over `VERBS[...].writes` less `_STORELESS_EXEMPT`; must-fail `[planted-verb]`, `[stale-exempt]`, `[planted-command]`), `::test_every_memory_write_command_resolves_through_the_one_resolver` (sinks derived from the same table; must-fail `::test_every_write_verb_is_refused_storeless_or_exempt[planted-kw-helper]`), `::test_storeless_memory_write_is_refused_loudly[nostore-curate-*]` |
| bug-598 | bsd-0930 B2 / S2 / M1 (2026-12-06): mutant MB (`_daemon_bind` binds nothing when no partition is named) survives every test while `586-green.md:104`, T1's docstring and the spec's `#mutants` say T1 kills it; `_op_replica_merge` may swap the writer inside a session ingest's yield, leaving the new writer bound to `sessions-<p>` and the job on the old Store | `src/refmatrix/daemon.py` (`_op_replica_merge`, `_partition_keeping_yield`), `docs/ARCHITECTURE.md:350`, `workflow/implementation_summaries/586-green.md`, `tests/test_ingest_partition_yield_race.py` | nothing refuses a writer swap while a cooperative ingest job runs; R3 masks R2's None-bind, so no test can kill MB and the 'killed by' was never run | on branch `green-0930r`, `fixed` at its merge (L525): `_writer_swap_refusal` refuses `replica_merge` (real and dry run, before the lock and again inside the hold) while an ingest job runs or a cooperative ingest is in flight, naming each and saying to retry when it ends (`rmx ingest-status <id>`); `rmx replica merge` exits 1 with that line; every `_partition_keeping_yield` user runs inside `_cooperative_ingest` (the synchronous `ingest_path` op too, which registers no job); the yield fails loudly if it reacquires a different writer instead of rebinding it; MB ruled equivalent under R3, the claims corrected (`586-green.md`, the spec's `#mutants`, T3's `_op_ann_search` reason, `daemon.py` R3 and `_op_ann_search`, ARCHITECTURE `#partition-binding-r3`) | daemon, replica-merge, partition, mutant | fixed `65d1bdcd` | 1 | daemon-concurrency | `bsd-pattern-test-sized-below-its-property#class-fix` / definition / check-gap | `tests/test_ingest_partition_yield_race.py::test_a_writer_swap_is_refused_while_an_ingest_job_runs` (4 cases) and `::test_every_writer_swap_is_refused_during_a_cooperative_ingest` (AST guard: swap ops refuse, yield users mark themselves; planted cases) |
| bug-599 | the lead's recall-state, session `14886357` (2026-12-06): `hook_failures.jsonl` `handoff nudge` rows `rmx handoff nudge: no context usage read: the transcript ~/.claude/projects/<slug>/<session>.jsonl could not be read (FileNotFoundError ...)`, one per fresh session (`8ff1cca5`, `14886357`), the file present seconds later | `src/refmatrix/handoff.py` (`nudge`, `transcript_usage`) | a session's first UserPromptSubmit fires before Claude Code writes its transcript; `transcript_usage` calls a missing file `unreadable`, so `nudge` counts a failure where there is nothing to measure yet | open: a missing transcript with no `.point` marker yet is "no rows yet" (no failure); a missing one after a read stays a failure | handoff, nudge, hooks, first-prompt | open | 2 | other | `none` / n/a / novel | prose-only |
| bug-600 | bsd-0930 S1 (2026-12-06): five tests in `tests/test_mcp_parity.py` fail with `TypeError` on master since `4a2a95fe`: they patch `mcp._resolve_root` with `lambda a: tmp_path`, and fix-584 made it `_resolve_root(args, verb)` | `tests/test_mcp_parity.py` (`:30`, `:41`, `:53`, `:79`, `:95`) | fix-584 changed the signature and ran only `test_global_memory.py`; green-248 ran the MCP files before fix-584 merged | `186a9a1e` (green-0930f, L525; the lead records `fixed` on master after the merge): the five patches are `lambda a, *_: tmp_path`; `tests/test_mcp_*.py` 358-test run with `test_global_memory.py` and `test_verb_parity.py` green (`green-0930f-b3-14bf8cc2.log`) | tests, mcp, signature | fixed `186a9a1e` | 1 | test-isolation | `none` / n/a / novel | prose-only |
| bug-601 | the user, session `14886357` (2026-12-06, the mod, four teammates live): `rmx: tool.call: observe tool-pre of Edit not recorded: VerbError: STM not written: FileNotFoundError: [Errno 2] No such file or directory: '.../.refmatrix/stm/.<session>.inflight.json.35117.tmp' -> '.../stm/<session>.inflight.json'` (35117 = the daemon) | `src/refmatrix/stm.py` (`_tmp_for`, `Stm._write_inflight`, every STM write through `_tmp_for`) | bug-474's fix named the temp per process, right while capture ran in one shell hook per call; 24.6 moved capture into the daemon, one process with many threads, so two concurrent observes of one session share `.<file>.<pid>.tmp`; bug-332's unlocked read-modify-write of the in-flight file races inside that process too | `c5e32461` (fix-601, 0.93.0): `stm._tmp_for` names the temp per writer (pid, thread, random suffix; helix's index temp goes through it too); `stm._rmw_locked` (a per-file in-process lock, then `jsonl_ledger.locked`'s flock) holds every STM read-modify-write: the in-flight park/end/sweep, the focus graph (ingest, pin, rebuild), the task stack and the detour marks; each save raises outside its lock (the class guard). With the src reverted (probe `82bcc142`, log `fix-601-revert-probe`) the daemon test failed 422 `VerbError: STM not written: FileNotFoundError ... .sess-f601-daemon.inflight.json.<pid>.tmp`, the live line | stm, capture, mod, concurrency, memory-path | fixed `c5e32461` | 1 | memory-session | `bug_registry#bug-474` / read / check-gap | `tests/test_stm.py::test_parallel_observes_of_one_session_through_the_daemon_park_and_clear_every_call`, `::test_parallel_threads_of_one_process_keep_every_write_to_one_session_file`, `::test_a_read_modify_write_save_outside_its_lock_raises` |
| bug-602 | arch-6d (2026-12-06): `scripts/merge-master.sh /Volumes/littlebig/refmatrix-arch-6d` reported "up to date" while master had moved: the clone's local `master` was its clone-time copy | `scripts/merge-master.sh` | the script merges the clone's local `master` ref and never fetches its origin first, so a clone made earlier in a session merges a stale master silently | open: fetch origin and merge `origin/master` by default (or refuse when local `master` is behind origin), said in the output | merge, clones, scripts, stale | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-603 | fix-601's census (2026-12-06): `helix.py` swallows OSErrors silently: `build_index`'s cache write (`except OSError: pass`, `:183`), a ring read that skips a file uncounted (`:171`, `continue`), `_events` returning `{}` on a read error (`:272`) and the `helix.log` append (`:302`, `pass`) | `src/refmatrix/helix.py` | written before the no-silent-failures rule reached STM (STM capture is a memory path, L221); helix reads the STM rings | open: count and say each (one stderr line or a counted row), or record why the drop is harmless; 0.94.0's triage places it | helix, stm, silent-failure | open | 1 | silent-failure | `claude#no-silent-failures` / not-reached / retrieval-miss | prose-only |
| bug-604 | green-6d's open item 6 (2026-12-07): `bus_keys` rows (one per recipient loop: a session, an agent) are never reaped, while D11 reaps `session:` mail; nor are `bus_reads` rows keyed by session (bsd-0930b M6) | `src/refmatrix/bus.py` (`bus_keys`, the D11 retention pass) | the spec's retention covered messages and `bus_reads`, not the floor table | open: reap a key and its session-keyed `bus_reads` rows with its session's mail (D11's age) | bus, retention, 6d | open | 1 | other | `task-6d-bus-wake#risk-other` / brief / check-gap | prose-only |
| bug-605 | bsd-0930b 6d-S1 (2026-12-07): `bus._render` prints a message's `from`, `type`, `channel` and `reply_to` with no escaping and no cap: a newline in `from` writes text inside the "not the user's words" header sentence, a forged `--- id=` line rides in `type`, and a 20 KB `from` gives a 25,539 B wake text against the 8,000 B `bus_wake` budget | `src/refmatrix/bus.py` (`_render`, :654-673); `docs/INTEGRATION.md:332` | only the body was treated as untrusted and cut; the publisher's header fields are printed as trusted inside the guard | `0e3d92da` (fix-605, branch `green-6d`; the lead records `fixed` on master after the merge): `bus._render` prints every publisher-chosen header field (`from`, `type`, `channel`, `reply_to`, `ts`, `id`, the address) through `bus._field`: C0/C1 control characters and U+2028/2029 become a space, each field is cut at `WAKE_FIELD_MAX_BYTES` (120 B, `…`), the header's sender list at 200 B; every block, the first included, is counted against the `bus_wake` budget (a first block over the room has its body cut shorter), so the text never exceeds 8,000 B | bus, wake, untrusted-text, 6d | fixed `0e3d92da` | 1 | other | `task-6d-bus-wake#risk-other` / brief / salience-miss | `tests/test_bus.py::test_render_header_fields_are_data` (`forged-frame`, `20kb-sender`) |
| bug-606 | bsd-0930b 6d-S2 (2026-12-07): two task-6d rules no test can fail on: D4's `loops="caller"` own-loop filter (bus.py:482, :506, :516, :625; no test kills mutant `7a1827f9`, 94 passed) and the merge ruling's acks per delivery (wake.ts:238-245; the test mailbox answers one delivery at most, `slice(0, 1)`) | `tests/test_bus.py`, `tests/test_hub_http.py`, `mod/tests/wake.test.ts` | the ACs name mutations, not every rule a decision states | `0e3d92da` (fix-605): `tests/test_bus.py::test_wait_rules_echo_floor_cursor[bug606-caller-own-loop]` (main-loop and agent mail both unread, the main loop consumes, the agent's mail stays; killed bsd-0930b's mutant `7a1827f9`, cherry-picked as `ec657eea`: E `AssertionError: the main loop's consuming wait returned ['e228a288ea09', '180061ff09e1'], not its own mail`, log `fix-605-mut-own`) and `mod/tests/wake.test.ts` "bug-606: two deliveries, one fails" (killed the D7 all-or-nothing variant on a scratch copy: E `AssertionError: the resolved agent delivery was not acked on its own`) | tests, mutation, 6d | fixed `0e3d92da` | 1 | other | `none` / n/a / novel | the two tests in the Fix cell |
| bug-607 | bsd-0930b plan-24-S4 (2026-12-07): task-24.0's R4 AFTER run (once 24.6 deploys) is not recorded: `workflow/measurements/hook-cost-baseline.md` holds only `#before`, though 24.6 shipped in 0.92.0 | `workflow/measurements/hook-cost-baseline.md`; `task-24.0-hook-cost-baseline` | the AFTER run was a post-deploy step with no POP row or owner | open: run it after 0.93.0's deploy, or a ruling drops it, before plan-24 flips `completed` | plan-24, measurement | open | 1 | docs-process | `task-24.0-hook-cost-baseline` / read / salience-miss | prose-only |
| bug-608 | bsd-0930b 6d-M1 (2026-12-07): the wake's echo filter reads only the origin columns, which `rmx bus pub` from the CLI leaves null (bus.py:606), so a session's own `rmx bus pub proj:<store>:x` from its Bash wakes that same session | `src/refmatrix/bus.py`; `src/refmatrix/cli/hub_cmds.py` | origin is stamped only by the verb path the mod uses | open: the CLI stamps the caller's session as origin, or the filter falls back to `from` | bus, wake, 6d | open | 1 | other | `none` / n/a / novel | prose-only |
| bug-609 | bsd-0930b 6d-M2 (2026-12-07): the wake writes one hub `cli.log` row per wait, about 4,100 rows (1.7 MB) per idle session per day; `~/.refmatrix/cli.log` is 10.9 MB and never rotated | `src/refmatrix/telemetry.py` (the hub's verb log); `mod/src/wake.ts` | a long-poll verb logs like a one-shot call, and the hub log has no rotation | open: log a wait that returns nothing as a count, not a row, and rotate `cli.log`. Measured 2026-12-07 13:02-14:02 (bsd-0930b `#live-check`'s row rate): 177 `rmx_bus_wait` rows in the hour from one waiting lead session (73.8 KB, ~1.8 MB a day), beside 240 `rmx_queues` rows an hour (a 15 s poll, every hour of the day); `cli.log` 12.3 MB | telemetry, wake, 6d | open | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-610 | bsd-0930b 6d-M3 (2026-12-07): `$.prompt.submit` and `$.session.send` (wake.ts:263, :281) are awaited with no time limit inside the `waking` guard; one that never resolves stops the wake with no line or status (no known state causes it) | `mod/src/wake.ts` | the delivery calls were treated as bounded by the host | open: race each with a bound; on timeout a failure line and `waking` cleared | wake, bound, 6d | open | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-611 | bsd-0930b 6d-M4 (2026-12-07): mail for an agent that cannot be reached is retried every 2 s for the whole running turn | `mod/src/wake.ts` (:254, :274) | the 2 s retry has no cap or back-off for a refused `session.send` | open: back off, or hand the mail to the main loop after a few refusals | wake, retry, 6d | open | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-612 | bsd-0930b 6d-M5 (2026-12-07): the `rmx bus wait` CLI reaches `bus_wait` over `hub.sock` (a thread per connection, hub.py:941-947), outside the hub-wait lane's bound | `src/refmatrix/hub.py`; `src/refmatrix/cli/hub_cmds.py` | the lane bound is on hub-http only | open: route the CLI's wait through the hub-wait lane, or bound waits on `hub.sock` | hub, bound, 6d | open | 1 | daemon-concurrency | `none` / n/a / novel | prose-only |
| bug-613 | bsd-0930b (2026-12-07, seen, not rated): `scripts/littlebig-clones.sh archive` neither counts nor bundles a clone's `git stash` (`refs.txt` lists `refs/heads` only), so `rm -rf` loses stashed work; the 60 clones archived 2026-12-07 were not checked for stashes before removal | `scripts/littlebig-clones.sh` | the archive took L276's list (refs, branches, dirty diff, ignored outputs), which names no stash | fixed `95e9c42b` (the lead, kind: change): the inventory counts stash entries as missing; the archive gives each a `refs/stash-archive/<n>` ref, bundles it and writes `stash.txt`; checked on a throwaway clone (a stash archived, removed, and fetched back from the bundle) | littlebig, clones, archive | fixed `95e9c42b` | 1 | silent-failure | `none` / n/a / novel | prose-only |
| bug-614 | fix-605's mini run (2026-12-07): `tests/test_mod_gates.py` fails 8 tests on the mini lane with "the `claude` binary is not on PATH" (106 passed, 8 failed; the local lane passes all 17) | the mini's `rmxtest` lane environment; `scripts/lane-mini.sh` | the mini lane was brought to parity before `test_mod_gates` ran `claude plugin test mod` (24.7) | open: install `claude` for the mini's lane users, or the lane routes `test_mod_gates` to lane-local | lanes, mini, mod | open | 1 | test-isolation | `reference_mac_mini_env_2026_11_29` / read / check-gap | prose-only |
| bug-615 | arch-331's facts.log count (2026-12-07, 33.1 Q-c): a concept's description is last-writer-wins across the docs that define it, while the code comment says first-wins; 4.4% of repeated concept events flip one | `src/refmatrix/store.py` (`_bulk_add_concepts`, the concept upsert) | the bulk path's conflict clause overwrites `tldr` on every upsert | open: decide first-wins or a merge rule after 33.1's AC-6 measurement (L537) | concepts, ingest, 33.1 | open | 1 | graph-consistency | `none` / n/a / novel | prose-only |
| bug-616 | arch-331's 33.1 Q-d (2026-12-07): a Lance vector delete inside a `transaction()` that rolls back is not undone; the catalog keeps rows whose vectors are gone | `src/refmatrix/store.py` (the batched Lance drops [[task-33.1-stop-no-op-writes#q-d]] names) | Lance deletes apply at once, outside DuckDB's transaction; bug-248's fix in 33.1 covers only the facts.log event and the bitmap bits | open: 33.1 GREEN's census lists each site; then defer the deletes to COMMIT or re-add on rollback (Q-d (a), L537) | lance, transaction, rollback, 33.1 | open | 1 | graph-consistency | `none` / n/a / novel | prose-only |
| bug-617 | full-0930 (0.93.0's full suite, 2026-12-07): `test_bulk_write.py::test_ac5_executemany_only_in_the_helper`: `AssertionError: 1 executemany call(s) outside ['backend.DuckDBConnection.executemany', 'backend.bulk_write'] — every bulk write goes through the one helper (bug-178 R1/R3): bus.py:598 (bus.Bus._apply_acks)` | `src/refmatrix/bus.py` (`Bus._apply_acks`, task 6d); `tests/test_bulk_write.py` | the AC-5 scan covered every module, but bug-178's rule is DuckDB's (one statement per row under the writer lock) and the helper registers an Arrow view only a DuckDB connection has; 6d's ack write is on the hub bus's `bus.db` (S1 R6), which the helper cannot serve | fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `d4c69cf8`): the scan skips a `NO_DUCKDB` module (the bus) only while `_reaches_no_duckdb` holds for its source (no import of duckdb, `refmatrix.backend`, `.store`, `.replica_merge`); planted DuckDB and Store imports make the bus's `executemany` stray again | tests, bulk-write, bus, guard-scope, 0.93.0 | fixed `d4c69cf8` | 1 | other | `none` / n/a / novel | `tests/test_bulk_write.py::test_ac5_a_no_duckdb_module_is_skipped_only_while_it_reaches_no_duckdb` |
| bug-618 | full-0930: `test_graph_landing.py::test_top_concepts_ranks_by_density` and `::test_top_concepts_partition_scoped_no_cross_partition_dupes`: `AttributeError: '_D' object has no attribute '_st'` | `tests/test_graph_landing.py` | the tests drove `_op_top_concepts` with a hand-rolled `_D` (only `store` + `_store_lock`) and relied on the caller's ambient partition; green-586 (`fc835add`) made every writer hold go through `_daemon_bind`, which reads `d._st()` and binds the named partition or the Store's home | fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `d4c69cf8`): a real `Daemon` over the test's Store, and the partition named in the args as the Graph tab's `/api/top` names it | tests, fake, daemon-bind, graph-ui, 0.93.0 | fixed `d4c69cf8` | 1 | test-isolation | `claude#test-discipline` / injected / salience-miss | `tests/test_graph_landing.py` (a real Daemon; no fake left) |
| bug-619 | full-0930: `test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]`: `AssertionError: hint-printing functions outside a class table (PATTERN hint-route-not-followed #class-fix; table each, with a derived hint-following test): agent_ledger.py:check, daemon.py:_writer_swap_refusal` | `src/refmatrix/daemon.py` (`_writer_swap_refusal`, green-0930r `65d1bdcd`), `src/refmatrix/agent_ledger.py` (`check`, green-0930w), `tests/test_hooks_reproducible.py` | two 0.93.0 fixes printed a backtick-quoted `rmx <verb>` remedy from a function that is neither a class table nor in `_UNTABLED_HINTS` (a ratchet that only shrinks), so no test followed either route | fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `19c3fb48`): the refusal prints through `daemon.SWAP_REFUSAL_LINES`, registered in `_HINT_TABLES`; `test_every_swap_refusal_hint_works` plants both classes on a real daemon parked at a yield and follows `rmx ingest-status <jid>` as printed; `agent_ledger.check` prints through `agent_ledger.CHECK_LINES`, registered too; `test_hook_wiring.py::test_every_agent_check_hint_works` plants the class, runs `rmx mod status` and `rmx mod enable` as printed in a sandbox HOME with a deploy tree, and fakes the session restart as a fresh `RMX_MOD_LIVE` (test_mock_registry.md). The derived refusal test's first lane run (`fix-0930s-run1.log`) found the route itself broken: `rmx ingest-status <jid>` on a RUNNING job exited 1 with `AttributeError: 'NoneType' object has no attribute 'get'` (`cli/ingest_cmds.py` `ingest_status`: `job.get("result", {}).get("report")`, and a running job carries `result: None`); fixed as `(job.get("result") or {})`, the shape `_tail_ingest_progress` already used (census: the one job-result read of that shape) | hints, census, refusal, agent-check, 0.93.0 | fixed `19c3fb48` | 1 | generated-config | `bsd-pattern-hint-route-not-followed#class-fix-per-function` / read / check-gap | `tests/test_hooks_reproducible.py::test_hint_census_ratchet`, `tests/test_ingest_partition_yield_race.py::test_every_swap_refusal_hint_works`, `tests/test_hook_wiring.py::test_every_agent_check_hint_works` |
| bug-620 | full-0930: `test_ingest_async.py::test_ingest_path_start_returns_job_then_completes`: `AssertionError: the detached ingest body never started` (`assert False`, `where False = wait(60.0)`) | `tests/test_ingest_async.py` | the test's `held_body(dd, args)` wrapper took no keywords; green-0930r (`65d1bdcd`) made the start op call `_op_ingest_path(d, args, ingest_job=job_id)`, so the wrapper raised `TypeError` in the job thread and never set `entered` | fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `d4c69cf8`): `held_body(dd, args, **kw)` passes the keywords to the real body | tests, ingest, async, 0.93.0 | fixed `d4c69cf8` | 1 | test-isolation | `none` / n/a / novel | `tests/test_ingest_async.py::test_ingest_path_start_returns_job_then_completes` |
| bug-621 | full-0930: `test_single_backend.py::test_no_sqlite_backend_trace_outside_the_bus_the_refusal_and_the_allow_list`: `AssertionError: 4 SQLite-backend trace(s) outside the bus, the refusal and the allow-list (S1 AC-3)`: `src/refmatrix/hub.py:559`, `src/refmatrix/verbs_host.py:149`, `tests/test_bus.py:554`, `tests/test_hub_http.py:892` | `src/refmatrix/hub.py`, `src/refmatrix/verbs_host.py`, `tests/test_bus.py`, `tests/test_hub_http.py`, `tests/test_single_backend.py` | task 6d's prose named the bus's database by its engine, and its migration test writes a pre-ALTER `bus.db` with `sqlite3`, outside the census's two bus exclusions (`bus.py`, `test_bus_retention.py`) | fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `d4c69cf8`): the three prose lines say `bus.db`; the migration line is an ALLOW entry pinned to the exact line, reason "R6: the 6d bus migration test writes a pre-ALTER bus.db", owner S1 R6 | tests, single-backend, bus, census, 0.93.0 | fixed `d4c69cf8` | 1 | docs-process | `none` / n/a / novel | `tests/test_single_backend.py::test_no_sqlite_backend_trace_outside_the_bus_the_refusal_and_the_allow_list` |
| bug-622 | full-0930: `test_stm_rationale_capture.py::test_a_sig_parked_by_the_old_build_is_before_unknown_not_a_crash`: `json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)` | `tests/test_stm_rationale_capture.py` | `inf.glob("*inflight*")` took the first match; fix-601 (`c5e32461`) puts a hidden, empty `.m1.inflight.json.lock` beside the file, which the glob also matches (pathlib globs dotfiles) | fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `d4c69cf8`): the test reads `m1.inflight.json` by name; census `rg -n 'glob\("\*inflight' tests/`: this was the one site | tests, stm, glob, lock, 0.93.0 | fixed `d4c69cf8` | 1 | test-isolation | `none` / n/a / novel | `tests/test_stm_rationale_capture.py::test_a_sig_parked_by_the_old_build_is_before_unknown_not_a_crash` |
| bug-623 | fix-0930s's `test_every_swap_refusal_hint_works[ingest-job]` (`fix-0930s-run1.log`, 2026-12-07), following the writer-swap refusal's printed route: `rmx ingest-status <jid>` on a RUNNING job exited 1 with `AttributeError: 'NoneType' object has no attribute 'get'` | `src/refmatrix/cli/ingest_cmds.py` (`ingest_status`) | `job.get("result", {}).get("report")`: a running job carries `result: None` (the key is set at registration), so `.get(k, {})` returns None; the line dates from 0.5.3 (`ef9b4468`), so every deployed build crashes on a running job's status | fixed `8a9f5dd3` (fix-0930s, kind: change): `(job.get("result") or {}).get("report")`, the shape `_tail_ingest_progress` already used; census: the one job-result read of that shape | ingest, cli, status, crash | fixed `8a9f5dd3` | 1 | other | `none` / n/a / novel | `tests/test_ingest_partition_yield_race.py::test_every_swap_refusal_hint_works` |
| bug-624 | arch-cf1b's no-noise walk for CF2 (2026-12-07, at `72228fa5`): `rmx memory organise` named as a route; the deployed 0.93.0 answers `Usage: rmx memory [OPTIONS] COMMAND [ARGS]...` (no such command), the only miss in 194 body calls | `src/refmatrix/templates/commands/save-state.md:60` (installed as `~/.claude/commands/save-state.md:60`, user-level, at the 0.93.0 deploy) | the save-state command names 26.5's `memory organise` verb, which is specced but not built (0.98.0), so a model following the line gets a usage error | open: 26.5 builds the verb in 0.94.0 (L548), before CF2's GREEN, so the route becomes served and stays; CF2's R10 guards the class | save-state, templates, dead-route, cf2 | open | 1 | generated-config | `none` / n/a / novel | prose-only (CF2 R10 when merged) |
| bug-625 | 0.93.0's live check 6d `#risk-real` (2), 2026-12-07: cliquedb's reply `d0b98711636e` (10:47:42) to the lead's post `9b1412b5b820` started a turn only ~20 minutes late (about 11:07), after the lead had already answered it (`ec440a3d7591`) and acked it through `bus_wait` at 11:05: the user saw it as a pending prompt meanwhile ("you going to answer the prompt from cliquedb"). Two defects: a queued wake waits past idle points, and a queued wake is not withdrawn when its mail is acked elsewhere (a duplicate delivery) | `mod/src/wake.ts` (the session delivery), Claude Code's prompt queue | the hub routed it right (`bus_wait`: `rule: reply`, `to: session:5228aee2…`, unread) and the mod's long poll fetched it at 10:47:42 (12.9 s wait), while the lead's turn ran with an AskUserQuestion dialog open; the submitted prompt was not delivered at the idle points after, and a later mod `bus_wait` (10:59:47, 5 ms) saw it unread again with no new turn. Check (1), published while the lead's turn ran without a dialog, started a turn at the turn's end. Cause not yet traced: the dialog, a teammate message winning the next turn, or the retry path (bsd-0930b 6d-M4) | withdrawn, not a bug (the user, 2026-12-07: "the turn wasn't quite[quiet], are you sure thats a bug"): the session was never idle from 10:47 to 11:06 (each turn ended with a user message, a teammate report or a goal check-in already queued, and a plugin prompt lands only between turns), so the wake came at the first quiet point; the repeat after the lead's ack is 6d D7's at-least-once delivery (a queued prompt is not withdrawn; the id makes the duplicate recognisable), [[task-6d-bus-wake#d7]] | bus, wake, mod, live-check | withdrawn | 1 | other | `bsd-0930b-0586298c#live-check` / read / check-gap | none needed |
| bug-626 | after-240 (24.0's AFTER run, 2026-12-07) and the lead's read of the live `cli.log`: the mod's UserPromptSubmit `rmx_memory_recall` answers `status: 503, outcome: error` at `wall_ms` 5014-5379 on 14 of 29 calls on 0.93.0 (13 of the lead's prompts, 10:46-11:31; one agent call at 25075 ms) and 17 of 78 on 0.92.0; the calls that succeed take 0-13128 ms | `mod/src/context.ts:64-69` (its deadline is the generated `HOOK_ARGS` timeout), the recall verb's path | the prompt recall often needs more than its generated 5 s deadline on the live store; at the deadline the call answers 503 and the prompt gets no recall. Not traced: which leg is slow (embedder, query, snapshot), and whether the shell hook lost the same share under the same budget | fix-626 (`a68fe477`): traced per leg on the live store and its logs: 30 of 81 mod prompt recalls (query.log, 2026-12-06/07) failed at 5 s, 19 in the `memory_recall` op and 11 in a `snapshot_read` queued in the cli pool; the in-host verb has no replica leg (bug-135), so its dense leg is the op, which searched under `_store_lock` and waited on any write on a cli worker it kept after its caller left (rmxd.log: reads dropped up to 105 s past their deadline). Paired at load 6: the CLI's lock-free replica leg 2.1-2.3 s with 12 rows, the op no answer in 30 s (3 of 3); quiet: the op 2.4 s, rerank 1.2-1.9 s of it, the global leg ~0. The op now reads in one private read on the daemon's read path (`_read_with_fallback(private=True)`), off the writer lock except where that helper falls back to the writer with no wait bound (a partition the snapshot lacks, or no read store: bug-633, bsd-0931 S1); and `PROMPT_RECALL_TIMEOUT_S` 5 -> 10 (L554), the settings entry, `hookargs.ts` and the README table regenerated | mod, recall, budget, prompt | fixed (`a68fe477`) | 1 | budget-latency | `none` / n/a / novel | `tests/test_recall_hook_budget.py::test_mod_prompt_recall_answers_rows_under_a_held_writer` (the mod's request on a real held-writer daemon, a 3 s budget), `tests/test_hook_install_and_promote.py::test_recall_hook_modes_carry_their_budget_and_the_generator_says_so` |
| bug-627 | after-240 (24.0's AFTER run, 2026-12-07): the mod's turn-end summarize, `rmx_focus`, has a median `wall_ms` of 3291 over 18.7 h (7076 on 0.93.0, 9 rows), against the shell summarize's live median 157.5 ms (`#before`); it is the bulk of the mod's per-prompt p95 (25784 ms against the shell's 8274) | `mod/src/stop.ts`, the focus verb | not traced. The health tick's subject and context calls use the same verb and a `cli.log` row names no action, so the summarize's own rows cannot be separated | open: the row names its action first, then trace the summarize | mod, stm, summarize, stop, telemetry | open | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-628 | after-240 (24.0's AFTER run, 2026-12-07): the mod's health tick calls `rmx_store_identity` 134 times an hour at a median 178 ms, about 24 s of daemon time an hour for an identity check (377 calls on 0.93.0 by 11:34) | `mod/src/health.ts`, the store-identity verb | not traced: an identity answer that should be a cached read costs a catalog round trip on every tick | open | mod, health, daemon-load | open | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-629 | after-240 (24.0's AFTER run, 2026-12-07): with the mod's classes stood down, the largest shell hook cost left is `rmx handoff nudge`: 119 ms on every PostToolUse (entry #4) and 114 ms on every UserPromptSubmit (#25); no mod class covers it | the generated hook config (`hooks.py`, the nudge entries), `handoff.py` | a whole `rmx` process start per tool call for a context-usage read | open: a mod class for the nudge (the mod already holds the session), or a cheaper entry | hooks, mod, handoff, cost | open | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-630 | arch-295b, 2026-12-07: the `fixed-is-reachable` check flagged its merge of master into its branch (`d5215241`) with "bug-605..623 newly fixed off master", though the merged `workflow/bug_registry.md` is byte-identical to master's `8985f393`; seen again on its next master merge (`dc9d6734`, bug-208) | the rules check `fixed-is-reachable` | confirmed by perf-cc F4: `_Env.old` is the first parent only (`checks.py:573-578`, used at :740-746), so a merge of master into a branch reads master's newly fixed rows as new | open: a merge's newly fixed row must differ from that row in every parent (checked in memory on five real merges: d5215241 10 → 0, dc9d6734 1 → 0, 3aca3122 1 → 1); seen again 2026-12-07 on arch-350's merge of master `1bce5669` (bug-642's `fixed` row, recorded on master) | rules-check, false-positive, merge | open | 3 | docs-process | `none` / n/a / novel | prose-only |
| bug-631 | arch-350's 35.0 D7 spec, 2026-12-07 (corrected by arch-350): on the merge of `8985f393` in a clone, the hook dispatcher stopped the commit check's gmd-lint after 3.2 s ("stopped by the dispatcher's time budget after 3.2s"; the dispatcher's budget is 9 s), so that check did not finish; seen again on arch-265's merge `ead3eab7` (stopped at 2.1 s, reported "gmd-lint could not run" though its printed output read 0/0); D7's branch-aware lint would add a local fetch and a `git merge-tree` to it | `src/refmatrix/checks.py`, the commit-check hook, `scripts/lint-gmd.sh` | perf-cc (`workflow/measurements/commit-check-review-2026-12-07.md`): the commit check takes 3.0-3.2 s on all three shapes and gmd-lint is 2.70-2.81 s of it; no 3.2 s budget exists in code (the bounds are 60 s per check, `checks.py:43`, and the dispatcher's 9 s). F1: the gate parses all 1,846 docs (22.6 MB) every commit, `lint.parse_doc` twice (lint and parity) plus `parse_gmd`; F2: `lint-gmd.sh:113-118` runs its three independent steps in series; F3: parity re-parses and walks the scope twice; F6: `run_checks` waits in start order (`checks.py:405-419`), so a check's reported seconds include the ones before it; F7, F9: repeated git calls and origin walks. The two dispatcher stops are explained (perf-cc, `#budget-split`): the 9 s is one window from the checks' start to the dispatcher's deadline (`checks.py:376-380`); before the checks start, `decide` recomputes `hook_temp_roots()` for each of 80 unit decisions (1,138 lstat calls, each yielding the GIL), 0.002 s quiet but 15.7 s with 4 CPU-bound threads, and on the mod path the leg runs in a daemon lane thread, so on a saturated daemon (the live log shows reads 16.6-53.6 s past their deadlines at both cut times) the budget is spent before the checks start and gmd-lint, the slowest, is cut; "after X s" is time since the checks started, which is how 3.2 s read as a budget | open: F1 a parse cache keyed by content and parser version (upstream lint.py, about 2.3 s), F2 the three steps side by side (0.9 s), F6 per-check wall time measured per check; then F7, F9. D7 adds about 0.1 s (0.7 s worst) | rules-check, commit, budget | open | 2 | budget-latency | `none` / n/a / novel | prose-only |
| bug-632 | arch-331's 33.1 spec (Q-d, 2026-12-07): a Lance vector delete made inside a `store.transaction()` scope is not undone when the transaction rolls back; the catalog rows come back and their vectors stay deleted | `src/refmatrix/store.py` (`transaction()`, the Lance delete paths) | Lance has no part in DuckDB's transaction; 33.1's scope buffers the facts.log fragment and the link copies only, and its SA-3 census names Lance deletes as the one write it does not cover | open: buffer the deletes to COMMIT, or replay them on rollback; owner at row 6b's triage | store, lance, transaction, dual-write | open | 1 | graph-consistency | `none` / n/a / novel | prose-only |
| bug-633 | fix-626 (2026-12-07): `_read_with_fallback(private=True)` still waits on the writer lock with no bound in two branches: when the snapshot lacks the partition (the debounce window after a partition is created, `:6105`), and when no read store opens (`:6126`: `_open_read_store` returns None with no snapshot or slot file, or on a failed connect); a read in either can hang behind a long write (the second branch added by bsd-0931 S1) | `src/refmatrix/daemon.py` (`_read_with_fallback`) | the fallback to the writer has no wait bound; bug-626's fix moved the prompt recall onto the snapshot path, leaving this edge | open: bound the writer wait in the fallback and answer busy past it | daemon, snapshot, writer-lock, budget | open | 1 | daemon-concurrency | `none` / n/a / novel | prose-only |
| bug-634 | fix-626 (2026-12-07): other cli-pool ops wait on the writer lock with no bound and run on after their caller has gone: `_op_stats` (the hub's stale tick at `hub.py:507`, `include_stale`) and `_op_partition_list`; under a held writer they fill the 4-worker cli pool and queue every snapshot read behind them (11 of bug-626's 30 failures were snapshot reads queued this way) | `src/refmatrix/daemon.py` (`_op_stats`, `_op_partition_list`), `src/refmatrix/hub.py:507` | same mechanism as bug-626: a read op under `_daemon_bind` with no wait bound on a pool worker it keeps after the caller's deadline | open: move each to the snapshot read, or bound its writer wait; a census of every cli-pool op under `_daemon_bind` | daemon, cli-pool, writer-lock, budget | open | 1 | daemon-concurrency | `bug_registry#bug-626` / read / salience-miss | prose-only |
| bug-635 | fix-626's lane run `fix626-a` (2026-12-07): `test_hooks.py::test_template_versions[repo]` and `[history-row]` fail on master: `dispatch-red-green/SKILL.md: version 2.1.1 has no row (its last row is 2.1.0)` | `src/refmatrix/templates/VERSIONS.json` | the lead's L550 edit `4e9c7247` bumped the packaged skill to 2.1.1 without `scripts/template-versions.py --append` | fixed `57927495`: the row appended by the script (2.1.1) | templates, versions, lead | fixed (`57927495`) | 1 | generated-config | `test_hooks#test_template_versions` / injected / salience-miss | `tests/test_hooks.py::test_template_versions` |
| bug-636 | perf-cc F5 (2026-12-07): `checks.hook_context` (`checks.py:183-204`) lacks the PostToolUse leg's demotion of a merge of master into a branch (`instructions.py:2816-2822`); on a staged merge of `8985f393`, seen-failing fails on master's tests | `src/refmatrix/checks.py`, `src/refmatrix/instructions.py` | the commit-msg path builds its context without the merge-of-master rule the PostToolUse path applies | open: one context builder for both paths | rules-check, merge, latent | open | 1 | generated-config | `bug_registry#bug-630` / read / salience-miss | prose-only |
| bug-637 | perf-cc F8 (2026-12-07): seen-failing reads an added implementation summary twice (`checks.py:599-603` and :810), so a surviving mutant is reported twice; 25 of the last 60 merges into master carried the double report. Also, its mutant rule reads prose that describes a mutant as a recorded one: it failed the merge of perf-cc's report on its own F8 sentence | `src/refmatrix/checks.py` | two readers of the same added file in one check; the mutant pattern matches any line naming a mutant beside `survive*` | open: one read; the mutant rule reads only a notes or summary file's mutation table or a declared line form | rules-check, seen-failing, duplicate, false-positive | open | 1 | other | `none` / n/a / novel | prose-only |
| bug-638 | perf-cc F10 (2026-12-07, not measured: the live daemon is off-limits): `rmx_rules_fire` is `writes=True`, so on the mod path a 3 s commit check holds one of the daemon's 4 write-lane workers (`verbs_host.py:66-67`) | `src/refmatrix/verbs_host.py`, the rules-fire verb | a read-mostly check registered as a write verb takes the write lane | open: measure on a throwaway daemon; declare the verb's lane by what it writes; perf-cc F12: run the commit-check leg in a child process on the mod path (about 0.14 s to start), off the GIL and off the write lane | mod, daemon, lanes, rules-check | open | 1 | daemon-concurrency | `none` / n/a / novel | prose-only |
| bug-639 | perf-cc F11 (2026-12-07): `instructions.decide` recomputes `hook_temp_roots()` for every unit (`instructions.py:1746`, reached from :2731): 80 calls and 1,138 lstat calls per commit check, 0.002 s quiet and 15.7 s when 4 CPU-bound threads share the GIL; every PreToolUse decision pays 39 of 40 calls needlessly | `src/refmatrix/instructions.py` | a per-fire value computed per unit | open: compute it once per fire and pass it to each decide (no behaviour change) | instructions, dispatcher, budget, gil | open | 1 | budget-latency | `none` / n/a / novel | prose-only |
| bug-640 | perf-cc F13 (2026-12-07): a check the dispatcher's budget cuts is reported wrongly in seven ways: "after X s" is time since the checks started, not the budget; checks still start once the budget is gone and are killed by timing; the header counts `could not run` as a break (arch-265's clean lint read as "breaks 1 check"); the next step says "fix it and amend" with nothing to fix and no command judges HEAD; the once marker is written whatever the outcome, so HEAD is not judged again; the ledger cause is only `could not run` (budget, missing script and timeout look alike, 8 live rows today); the kept output shows a killed step's partial text unlabelled | `src/refmatrix/checks.py:376-414`, :469, :520-521; `src/refmatrix/instructions.py:2824`, :2839-2840 | the budget-cut path was written as a failure path, not as "not judged" | open: name the window, the time used before the checks and each check's own time; start no check once the budget is gone and report it not started; `could not run` is not a break; a next step with a command that judges HEAD; the once marker only when every check finished; the ledger cause as budget, timeout or cannot-start with seconds; no check dropped | rules-check, dispatcher, reporting | open | 1 | silent-failure | `none` / n/a / novel | prose-only |
| bug-641 | perf-cc F14 (2026-12-07): the commit-check leg applies the dispatcher's own project's checks to a commit in any repo (`instructions.py:2781`), while `rmx rules check` loads the target repo's own table (`verbs.py:3397`); a commit in a non-refmatrix repo got "breaks 4 check(s)", each script check failing with exit 127, and the live ledger shows the same four failing together on 2026-12-03 14:58 (agent tldr-fix) | `src/refmatrix/instructions.py`, `src/refmatrix/verbs.py` | two loaders of the check table, one keyed on the wrong repo | open: load the target repo's own table (a behaviour change) | rules-check, cross-project, dispatcher | open | 1 | generated-config | `none` / n/a / novel | prose-only |
| bug-642 | ctx-inv (2026-12-07) and the lead's probe the same day (Claude Code 2.1.337): an agent spawned as a named teammate gets NONE of its agent definition's preloaded skill bodies; a plain background subagent of the same role gets them. Probe: two `ch-runner` agents, no tools; the plain one quoted `lane-verify`'s first sentence and `ch-runner-local`'s H1 verbatim, the teammate (probe-642t) answered "absent" for both and saw no skill body at all. Every named dispatch (all of this week's agents) ran without its procedure skills: `dispatch-red-green`, `self-audit`, `lane-verify`, `mutation-loop`, `bsd-pass`, `spec-lessons`; only the overlay has a fallback line ("If your preloaded skills do not include `<role>-local` … read it first") | `src/refmatrix/templates/agents/*.md` (the generated definitions' fallback line), the lead's dispatch prompts | Claude Code's teammate spawn does not apply the `skills:` preload a subagent spawn does; the definitions assume the preload and cover only the overlay | open: the fix is on branch fix-642 (`f7788a58`, `21cf7649`), recorded `fixed` on master after the merge: `compose.with_skills` renders, at a `<!-- rmx:preloads -->` marker in each of the 12 cores, one line asking for `.claude/skills/<name>/SKILL.md` of each skill on the `skills:` line, from the same list (`compose.preload_fallback`); `instructions.strip_generated` reduces the region to the marker, so copy class and version rows ignore it; a core that has skills to preload but no marker is refused; cores bumped a minor with VERSIONS rows, installed copies re-rendered | agents, skills, teammates, delivery | fixed `21cf7649` | 1 | memory-session | `none` / n/a / novel | `tests/test_hooks.py::test_core_preamble` (the marker; plant `missing-preloads-marker`), `tests/test_composition.py::test_overlay_skill[preload-fallback]` and `[preload-planted-skill]`, `test_agent_render[core-without-preloads-marker]` |
| bug-643 | bsd-0931 M1 (2026-12-07): `handoff.py:497-503`: a failed flat-index line replace prints "the previous index is kept unchanged" and sets `outcome: failed`, then the compaction still runs `_mi.write(memdir)` (`:528-529`) and can rewrite MEMORY.md; the flat branch never updates the report, so when that second write succeeds both statements are false | `src/refmatrix/handoff.py` | the flat branch reports before the compaction's write and never revisits the report | open: the report states the index as it is after the compaction (or the compaction is skipped after a failed replace) | save-state, memory-index, report | open | 1 | memory-session | `none` / n/a / novel | prose-only |
| bug-644 | bsd-0931 M2 (2026-12-07): the bug-208 guard `SAVE_STATE_WRITERS` names six functions and two call forms (`.write_text(`, `.write_bytes(`); its docstring and `_atomic_write_text`'s claim "every save-state write", but an `open(p, "w")`, an `os.fdopen` or a new writer function on the path passes the guard | `src/refmatrix/handoff.py`, the bug-208 guard test | a hand list of writers stands for a census | open: the guard walks the save-state call graph or every write call form, and the docstrings say what it covers | save-state, guard, atomic-write | open | 1 | memory-session | `bug_registry#bug-208` / read / check-gap | prose-only |
| bug-645 | bsd-0931 B2 (2026-12-07): L559 changed the ch-bsd pass rules and named ORCHESTRATION, bsd-pass and process-v2 as where it lands; `933bfa91` updated the bsd-pass checklist, CLAUDE.md and process-v2 but left bsd-pass `#one-pass`/`#confirm`, ch-bsd.md (template and installed) and ORCHESTRATION `#task` item 4 on the old rule ("only the first pass's BULLSHIT rows", "no per-feature pass") | `src/refmatrix/templates/skills/bsd-pass/SKILL.md`, `src/refmatrix/templates/agents/ch-bsd.md`, their installed copies, `workflow/ORCHESTRATION.md`, `workflow/plans/process-v2.md` | a ruling that amends a process rule is landed in the texts the lead remembers, not in every text that states the rule (bug-468's mechanism, recurred) | fixed at the sites by the lead (bsd-pass 4.1.1, ch-bsd 3.1.1, ORCHESTRATION, process-v2 `#changes`); open: the guard task (second prose-only docs-process row): a commit that adds an L-row fails unless it touches each file the row's last cell names | rulings, process, docs, stale-text | open | 2 | docs-process | `bug_registry#bug-468` / unknown-transcript / check-gap | prose-only |
| bug-646 | the lead, 2026-12-07, checking bsd-0931 B1's fix: the brief skill's `#checklist` is 2,108 B after chg-limits (`469d8ae1`, brief 2.2.0), over the 2,000 B inject cap of `brief-gate`, so the dev tree's `install-hooks` would refuse on it too once bsd-pass is cut | `src/refmatrix/templates/skills/brief/SKILL.md`, `.claude/skills/brief/SKILL.md` | a template section that feeds an inject unit grew with no compile of the units before the commit; chg-limits' tests did not compile the units | fixed by the lead in `d19f0623`: `#checklist` cut to 1,957 B (brief 2.2.1); the class fix is 0931-CF1 (a commit check that compiles the units on a template edit) | instruction-units, inject-cap, templates | fixed `d19f0623` | 3 | generated-config | `reference_skill_section_feeds_an_inject_cap#how` / unknown-transcript / check-gap | `.claude/checks/units-compile.md` (0931-CF1, green-0931): a commit or merge touching `src/refmatrix/templates/` or `.claude/{skills,triggers,checks,rules,agents,practices}/` compiles both layers and stops on a refusal; `tests/test_instruction_checks.py::test_units_compile_refuses_an_over_cap_inject` |
| bug-647 | fix-642 open item 2 (2026-12-07): an uncomposed project whose agent definition carries a hand-written `skills:` line gets no preload fallback line, because only the composed render (`compose.with_skills`) owns that line and the marker stays bare on the `init_agents` / `install_cores` path; a named teammate there still starts with no skill bodies (bug-642) | `src/refmatrix/compose.py`, `src/refmatrix/hooks.py` (`init_agents` / `install_cores`) | the fallback is rendered from the line the render owns; an uncomposed project owns its own line | open: render the fallback from any `skills:` line the definition carries, or `--check` names a bare marker beside a hand-written line | agents, skills, teammates, uncomposed | open | 1 | generated-config | `bug_registry#bug-642` / read / check-gap | prose-only |
| bug-648 | bsd-0931, seen not rated (2026-12-07): `tests/conftest.py:449-451`, the `repo_guard` marker's text, says the lanes "add every marked test to every run"; since process v2 a task run adds none unless `LANE_GUARDS=1` (lane-verify item 2) | `tests/conftest.py` | the marker text predates process v2's guard rule | open: the text states `LANE_GUARDS=1` and that release runs add the guards | tests, lanes, stale-text | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-649 | red-0931's census (2026-12-07, Q3): `scripts/merge-master.sh:62-68` finds the dev interpreter by following `origin` one hop only, so in a clone of a clone (a GREEN clone made from a RED clone) it exits 2, the case bug-253 and i1e-c-S1 fixed for gmd-lint.sh; it is a third interpreter lookup beside gmd-lint.sh's and the units-compile helper | `scripts/merge-master.sh` | each script carries its own interpreter lookup | open: merge-master.sh sources the shared dev-interpreter helper green-0931 adds, and the helper test's script set names it | scripts, interpreter, clones | open | 1 | test-isolation | `bug_registry#bug-253` / not-reached / retrieval-miss | prose-only |
| bug-650 | green-0931's verify run `green0931-verify` (2026-12-07): `tests/test_hooks.py::test_packaged_templates_hold_no_project_specifics` fails on master: L-row ids in packaged template bodies, `ch-bsd.md:355` (L559), brief `SKILL.md` (L558 from chg-limits `469d8ae1`; L562 and L563 from the lead's `bf8a5f75`, `02b70ed9`), bsd-pass `SKILL.md:47,56,137,150,153` (L559, `933bfa91`, `d19f0623`) | `src/refmatrix/templates/skills/bsd-pass/SKILL.md`, `src/refmatrix/templates/skills/brief/SKILL.md`, `src/refmatrix/templates/agents/ch-bsd.md` and their installed copies | ruling commits edited shipped templates without the template checks (bug-635's mechanism; the 0931-CF1 PATTERN's class): the deployed `rmx` never checks a dev-tree template, and only the suite's guard test reads project specifics | fixed by the lead: the ids removed (bsd-pass 4.1.2, brief 2.3.1, ch-bsd 3.1.2, VERSIONS rows); open: the commit-time leg, units-compile running `scripts/template-versions.py` and the project-specifics scan on a template edit, a change after 0.93.1 | templates, project-specifics, ruling-commits | open | 2 | generated-config | `bug_registry#bug-635` / unknown-transcript / check-gap | `tests/test_hooks.py::test_packaged_templates_hold_no_project_specifics` (suite only) |
| bug-651 | green-0931 open item 3 (2026-12-07): `scripts/check-generated.sh`'s `install-hooks --check` leg, run from a littlebig clone with no `.refmatrix/`, checks the global root (`~/.refmatrix`'s project), not the checkout, so a clone's generated config is never checked by it | `scripts/check-generated.sh`, the CLI's root discovery | the leg relies on `rmx`'s root discovery, which falls back to the global root in a no-store cwd | open: the leg passes the checkout as the root explicitly (or refuses in a no-store cwd, naming it) | scripts, generated-config, clones | open | 1 | generated-config | `none` / n/a / novel | prose-only |
| bug-652 | arch-350's census of `rel:` readers (2026-12-07, 35.0 risk 17): `instructions.PRACTICE_EDGE_RE` (`instructions.py:138`) ends at `]]`, so an instruction unit's `amends` or `supersedes` edge written with an attribute tail (`{...}`, allowed by GMD SPEC §5) is silently not read as an edge, and its line stays in the served text | `src/refmatrix/instructions.py` | the regex predates edge attributes being used | open: 35.0 widens the regex to the optional attribute tail; A15 extends `test_practice_amendments` | instruction-units, gmd, edges | open | 1 | silent-failure | `none` / n/a / novel | prose-only |
