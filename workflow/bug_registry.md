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

## Registry {#registry}

One line per open bug; the ID links to its section in [[#details]]. Fixed and closed bugs are in [[#archived]]. Append a new bug as a row of [[#new]] (11 columns, last in this file); `scripts/bug-registry-tidy.py` folds it in. {#registry-how}

| ID | Opened | Release | Summary | Status | Fix | Seen | Family | Guard |
|----|----|----|----|----|----|----|----|----|
| bug-045 | 2026-09-17 | - | [MEMORY.md was still truncated on every session load while memory_index --check reported…](#bug-045) | recurring | - | 3 | graph-consistency | - |
| bug-055 | 2026-09-20 | - | [An eval measured "the deployed path" through a store daemon running unknown,…](#bug-055) | open | - | 1 | daemon-concurrency | - |
| bug-075 | 2026-10-06 | - | [GMD section text that ranking reads is the section's first 8 body lines, capped at 500…](#bug-075) | open | - | 1 | retrieval-ranking | - |
| bug-081 | 2026-10-07 | - | [Through the PreToolUse rewrite, grep -c 'self.rootb' store.py printed 0 and exit 1…](#bug-081) | open | - | 3 | silent-failure | - |
| bug-085 | 2026-10-07 | - | [2026-10-07 ~02:05–02:23: the refmatrix project daemon (pid 53061, up 4 h, 0.76.0)…](#bug-085) | open (fix on branch…) | - | 4 | budget-latency | - |
| bug-086 | 2026-10-07 | - | [rmx grep on the GLOBAL store (~/.refmatrix) counts ~700 of its 1,087 relative learned…](#bug-086) | open | - | 1 | retrieval-ranking | - |
| bug-087 | 2026-10-07 | - | [Live outbound HTTPS to huggingface.co's CloudFront (108.138.246.x:443) from the hub's…](#bug-087) | open (fix on branch (undeployed)) | `43e0fa5` | 1 | daemon-concurrency | - |
| bug-088 | 2026-10-07 | post-mod | [The test suite reaches LIVE rmx sockets: the conftest recorder (92c374c) logged 72…](#bug-088) | open | - | 2 | test-isolation | - |
| bug-089 | 2026-10-07 | - | [rmx search-dense "database migration" --kinds code --k 2 on viascope (0.76.1): File…](#bug-089) | open | - | 1 | generated-config | - |
| bug-091 | 2026-10-07 | - | [tests/test_watch.py::test_run_watcher_picks_up_new_file: AssertionError: watcher did not…](#bug-091) | recurring | - | 2 | test-isolation | - |
| bug-096 | 2026-10-08 | - | [rmx reingest --force on the refmatrix store (0.77.0, 2026-10-08 01:09-01:39) printed…](#bug-096) | open | - | 1 | silent-failure | - |
| bug-097 | 2026-10-08 | - | [rmx embed / the reingest embed pass / the as-memory drain fail with Error: timed out…](#bug-097) | open | - | 1 | budget-latency | - |
| bug-099 | 2026-10-14 | - | [A SIGKILL of the daemon mid-drain of the grep learn queue loses the drained batch…](#bug-099) | open | - | 1 | other | - |
| bug-100 | 2026-10-14 | - | [With two Claude sessions on one project, scan-prompt's STM enrichment…](#bug-100) | open | - | 1 | daemon-concurrency | - |
| bug-101 | 2026-10-14 | - | [The test suite WROTE into the live global store: its facts.log holds 143,108 events on…](#bug-101) | open | - | 1 | test-isolation | - |
| bug-102 | 2026-10-14 | - | [_GREP_VALUE_FLAGS treats --context as taking a space-separated value, but BSD grep 2.6.0…](#bug-102) | open | - | 1 | retrieval-ranking | - |
| bug-103 | 2026-10-14 | - | [A background subagent's tool calls are recorded into the PARENT session's STM: during…](#bug-103) | open | - | 1 | memory-session | - |
| bug-104 | 2026-10-14 | - | [STM focus admits truncated identifiers from the agent's own inline scripts as concepts:…](#bug-104) | open | - | 1 | memory-session | - |
| bug-106 | 2026-10-14 | - | [Grep-learn evidence is written with a plain INSERT and no key: two identical learns…](#bug-106) | open | - | 1 | graph-consistency | - |
| bug-107 | 2026-10-14 | - | [Protected grep-learned rows are deleted outside plan-22's audited path: sync's GMD…](#bug-107) | open (scheduled →…) | - | 1 | graph-consistency | - |
| bug-119 | 2026-10-15 | - | [A facts.log line that is not valid JSON is dropped without a count or a log line by both…](#bug-119) | open | - | 1 | silent-failure | - |
| bug-120 | 2026-10-15 | - | [A LEGACY (pre-0.78.3, kindless) edge event resolves to different concept kinds on the…](#bug-120) | open (no production caller of…) | - | 1 | graph-consistency | - |
| bug-121 | 2026-10-15 | - | [bug-117 residue: on a facts.log written before 0.78.3, the legacy rule rebuilds DOC-held…](#bug-121) | open | - | 1 | graph-consistency | - |
| bug-123 | 2026-10-15 | - | [Store.rebuild_entities_indexes swallows a CHECKPOINT error with a bare except Exception:…](#bug-123) | open | - | 1 | silent-failure | - |
| bug-124 | 2026-10-15 | - | [replica merge never copies the derived tables (derive_, pagerank, coref_resolutions,…](#bug-124) | open | - | 1 | other | - |
| bug-125 | 2026-10-15 | - | [cli._root_from_projects_slug compares a RESOLVED cwd against an UNRESOLVED Path.home(),…](#bug-125) | open | - | 1 | generated-config | - |
| bug-130 | 2026-10-16 | - | [tests/test_catalog_measure.py::test_rewrite_bytes_is_the_median_of_the_runs failed…](#bug-130) | recurring | - | 2 | test-isolation | - |
| bug-136 | 2026-10-19 | - | [Store(read_only=True) on a store with NO snapshot silently resolves to the WRITER's own…](#bug-136) | open | - | 1 | daemon-concurrency | - |
| bug-151 | 2026-10-20 | - | [rmx refine accept <id> on a gmd-curator candidate raises KeyError: curator scan files…](#bug-151) | open | - | 1 | other | - |
| bug-152 | 2026-10-20 | - | [rmx refine reject <id> rejects a candidate in ANY status — an already-accepted candidate…](#bug-152) | open | - | 1 | other | - |
| bug-153 | 2026-10-20 | - | [rmx refine accept writes a PROJECT-scope memory into the partition named by…](#bug-153) | open | - | 1 | daemon-concurrency | - |
| bug-154 | 2026-10-20 | - | [gmd-curator candidate ids are gmd-{abs(hash((path, detail))) % 1010} — Python's…](#bug-154) | open | - | 1 | other | - |
| bug-161 | 2026-10-20 | - | [Hub wedged ~13 h after start (pid 55483, up since 2026-10-19 23:09): rmx hub status →…](#bug-161) | open | - | 1 | budget-latency | - |
| bug-164 | 2026-11-08 | - | [memory-recall UserPromptSubmit hook: Output too large (15–49KB). Full output saved to:…](#bug-164) | open | - | 1 | budget-latency | - |
| bug-165 | 2026-11-08 | - | [Bare-ack prompts ("a - next", "yes next") get ~500 tokens of unrelated savestate «NEXT»…](#bug-165) | open | - | 1 | retrieval-ranking | - |
| bug-166 | 2026-11-08 | - | [STM topic composite admits shell-snippet fragments as members (S/as.sh, s.repla,…](#bug-166) | open | - | 1 | memory-session | - |
| bug-167 | 2026-11-08 | - | [rmx grep -n "B0/group_key" file → Error: grep: BRE escape '/' is not supported (pass -E…](#bug-167) | open | - | 2 | retrieval-ranking | - |
| bug-169 | 2026-11-08 | - | [.venv-eval/bin/rmx install-hooks --apply --force in the dev tree (2026-11-08) →…](#bug-169) | open | - | 1 | generated-config | - |
| bug-174 | 2026-11-09 | - | [In the default substring mode rmx grep 'a.b' file matches only the literal a.b; grep's…](#bug-174) | open | - | 1 | retrieval-ranking | - |
| bug-177 | 2026-11-09 | - | [A Stop-hook focus summarize --promote (a write) exits 1 when the daemon's single writer…](#bug-177) | recurring | `9ef08bf` | 3 | budget-latency | - |
| bug-180 | 2026-11-09 | - | [Every rmx grep call in cliquedb printed # rmx grep fallback via rg (cliquedb item 5, bus…](#bug-180) | open | - | 1 | graph-consistency | - |
| bug-181 | 2026-11-09 | - | [An MCP memory read names a store that does not resolve and silently reads ANOTHER store:…](#bug-181) | open | - | 1 | silent-failure | - |
| bug-182 | 2026-11-09 | - | [scan-prompt --timeout 5 (the UserPromptSubmit hook) overruns its 5 s: on 2026-11-08/09,…](#bug-182) | open | - | 1 | budget-latency | - |
| bug-185 | 2026-11-09 | - | [The live store's longest _store_lock holds are GMD re-ingests, not the sync --since runs…](#bug-185) | open | `7aed8df` | 1 | budget-latency | - |
| bug-186 | 2026-11-09 | - | [A facts.log replay drops entity_links tf weights the catalog holds: on the direct GMD…](#bug-186) | open | - | 1 | graph-consistency | - |
| bug-188 | 2026-11-09 | - | [A typo in a float env knob (e.g. RMX_HUB_=300s) makes a bare float(os.environ(...))…](#bug-188) | open | - | 1 | other | - |
| bug-189 | 2026-11-26 | - | [The rule that ENDS a cold-miss streak in recall.reprobe_shared_client is untested: with…](#bug-189) | open | - | 1 | test-isolation | - |
| bug-194 | 2026-11-10 | - | [Under load (~108), daemon.call(root, "ingest_gmd_status", timeout=10) raised…](#bug-194) | open | - | 1 | budget-latency | - |
| bug-201 | 2026-11-10 | - | [rmx sync (daemon route) never shows its (daemon) suffix: console.print(f"...…](#bug-201) | open | - | 1 | graph-consistency | - |
| bug-203 | 2026-11-10 | - | [With a daemon up, rmx sync -i <path> sends purge_path to the read-only replica, because…](#bug-203) | open | - | 1 | daemon-concurrency | - |
| bug-206 | 2026-11-10 | - | [A memory whose ## Heading {#anchor} is deleted IN PLACE keeps the stale x#anchor concept…](#bug-206) | open | - | 1 | graph-consistency | - |
| bug-207 | 2026-11-10 | - | [The in-process rmx sync command never closes its _store(): a process that ran it keeps…](#bug-207) | open | - | 1 | daemon-concurrency | - |
| bug-208 | 2026-11-10 | - | [26.3's fail-closed save-state write is not atomic: handoff.compose_save_state writes…](#bug-208) | open | - | 1 | memory-session | - |
| bug-210 | 2026-11-10 | - | [Follow-ups from ch-bsd 26.2 r3 ((bsd-task-26.2-r3-remedy-b8f920a)) (MEH, merged GO):…](#bug-210) | open | - | 1 | silent-failure | - |
| bug-213 | 2026-11-11 | - | [rmx ingest-gmd --as-memory given a FILE or a SUBDIR of the memdir misjudges the 26.4…](#bug-213) | open | - | 1 | graph-consistency | - |
| bug-215 | 2026-11-11 | - | [In a littlebig clone every pytest run that reaches test_installed_hooks_match_generated…](#bug-215) | open | - | 1 | test-isolation | - |
| bug-218 | 2026-11-13 | - | [reinforcement.py reads reinforces/contradicts edges reversed: it treats…](#bug-218) | open (suspected — channel is off…) | - | 1 | graph-consistency | - |
| bug-219 | 2026-11-13 | - | [linkage_evidence rows outlive the edges and entities they describe: of 36,121 rel:…](#bug-219) | open | - | 1 | graph-consistency | - |
| bug-220 | 2026-11-13 | - | [A memory dir ingested WITHOUT --as-memory (rmx ingest-gmd <memdir>, or any doc walk…](#bug-220) | open | - | 1 | graph-consistency | - |
| bug-221 | 2026-11-13 | - | [Re-ingesting a GMD doc whose rel: line CHANGED (e.g. derives-from → related-to) keeps…](#bug-221) | open | - | 1 | graph-consistency | - |
| bug-222 | 2026-11-13 | - | [rmx grep rejects a pattern that begins with - even after --: printf 'an---n' / rmx grep…](#bug-222) | open | - | 1 | retrieval-ranking | - |
| bug-223 | 2026-11-13 | - | [Store.content_rank's reinforcement boost (the RMX_BOOST_REINFORCE block, store.py…](#bug-223) | open | - | 1 | silent-failure | - |
| bug-224 | 2026-11-13 | - | [Under heavy load (load average ~33, 2026-11-13) the per-prompt recall hook returned an…](#bug-224) | open | `8e8e307` | 1 | test-isolation | - |
| bug-226 | 2026-11-13 | - | [A daemon-down rmx reingest prints rmx: warning: memory-partition probe failed (… Binder…](#bug-226) | open | `1919764` | 1 | daemon-concurrency | - |
| bug-232 | 2026-11-14 | post-mod | [The tracked-catalog refusal gives store-shaped remedies to every caller (ch-bsd bug-212…](#bug-232) | open | - | 1 | generated-config | - |
| bug-233 | 2026-11-14 | - | [The STM digest's git milestones carry the wrong diffstat and the wrong label. Session…](#bug-233) | recurring | - | 2 | memory-session | - |
| bug-234 | 2026-11-14 | - | [rmx query returns an empty set, with no message, for a term whose concept does not…](#bug-234) | open | - | 1 | silent-failure | - |
| bug-235 | 2026-11-14 | - | [A saved PQL query using Count() crashes the MCP rmx_matrix verb's run action with…](#bug-235) | open | - | 1 | generated-config | - |
| bug-236 | 2026-11-14 | - | [PQL Difference(a, b, c) and Xor(a, b, c) silently drop every argument after the second…](#bug-236) | open | - | 1 | retrieval-ranking | - |
| bug-237 | 2026-11-14 | - | [Query cost: every DSL NOT rebuilds the whole partition's id set (SELECT id FROM entities…](#bug-237) | open | - | 1 | budget-latency | - |
| bug-238 | 2026-11-14 | - | [PQL never type-checks its arguments, so a bare name or a string where a bitmap belongs…](#bug-238) | open | - | 1 | retrieval-ranking | - |
| bug-239 | 2026-11-14 | - | [README.md says the suite is "1361 tests"; the 0.83.0 full suite runs about 4,480…](#bug-239) | open | - | 1 | docs-process | - |
| bug-243 | 2026-11-14 | - | [The installed scan-prompt hook (--rank ppr) rebuilds the whole adjacency on EVERY…](#bug-243) | open (scheduled →…) | - | 1 | budget-latency | - |
| bug-244 | 2026-11-14 | - | [One markdown file whose frontmatter id: is a list (id: (a, b)) makes the whole batched…](#bug-244) | open (scheduled →…) | - | 1 | graph-consistency | - |
| bug-246 | 2026-11-14 | - | [len() of a pyroaring BitMap64 fragment counts every container (2.9 ms on the live…](#bug-246) | open (scheduled (plan-30 30.5,…) | `6676f39` | 1 | budget-latency | - |
| bug-247 | 2026-11-14 | - | [A rebuild from facts.log brings back purged evidence of a file that still exists:…](#bug-247) | open (scheduled →…) | - | 1 | graph-consistency | - |
| bug-248 | 2026-11-14 | post-mod | [Store.transaction() rolls back the catalog only: facts.log events appended inside it and…](#bug-248) | open (deferred: post-mod under…) | - | 2 | graph-consistency | - |
| bug-250 | 2026-11-14 | post-mod | [A path that does not exist is not refused on the verb / daemon-op ingest routes…](#bug-250) | open (deferred: post-mod under…) | - | 1 | graph-consistency | - |
| bug-251 | 2026-11-14 | - | [After 0.84.0's forced reingest the AC-6 recount (2026-11-15,…](#bug-251) | open | - | 1 | graph-consistency | - |
| bug-252 | 2026-11-14 | - | [The 0.84.0 forced reingest of the refmatrix store (rmx reingest --force --no-sessions,…](#bug-252) | open | - | 1 | budget-latency | - |
| bug-255 | 2026-11-15 | - | [Found by arch-31b writing the 31.1 spec (2026-11-15, probed on a throwaway dir):…](#bug-255) | open | - | 1 | graph-consistency | - |
| bug-256 | 2026-11-15 | - | [Found by arch-31a writing the 31.5 spec (2026-11-15): scan._composite_text wraps the STM…](#bug-256) | open | - | 1 | silent-failure | - |
| bug-258 | 2026-11-15 | - | [skipped_unparseable is dropped on the rmx ingest and rmx sync routes:…](#bug-258) | open | - | 1 | silent-failure | - |
| bug-259 | 2026-11-15 | - | [dump_catalog_to_log (facts.log compaction) leaves orphan evidence out of the new log…](#bug-259) | open | - | 1 | graph-consistency | - |
| bug-260 | 2026-11-15 | - | [_apply_event_body does not apply rel_evidence_clear, so a replica keeps rel: evidence…](#bug-260) | open | - | 1 | graph-consistency | - |
| bug-261 | 2026-11-15 | - | [atlftpd's .refmatrix/ is untracked and NOT ignored (catalogs, STM rings, the helix…](#bug-261) | open | - | 1 | generated-config | - |
| bug-262 | 2026-11-15 | - | [_apply_event_body does not apply pending_refs_clear either (bug-260's sibling):…](#bug-262) | open | - | 1 | graph-consistency | - |
| bug-263 | 2026-11-15 | post-mod | [Removal manifests under .refmatrix/removal/ have no retention: nothing prunes them…](#bug-263) | open (post-mod) | - | 1 | other | - |
| bug-264 | 2026-11-15 | - | [LIVE: a plain edit of a synced GMD doc drops the inbound rel: edges of its anchors.…](#bug-264) | open | - | 1 | silent-failure | - |
| bug-265 | 2026-11-15 | - | [Store.link_part_of writes part-of edges (memory → memory, from subject_ memories) with…](#bug-265) | open | - | 1 | graph-consistency | - |
| bug-266 | 2026-11-15 | post-mod | [The .sh twin: a protected learner doc row sits beside the ingest's code row for the same…](#bug-266) | open (post-mod) | `7ceedb4` | 1 | other | - |
| bug-270 | 2026-11-15 | - | [tests/test_catalog_measure.py's fixture bytes_hook indexes (0,100,300)(ix); under load…](#bug-270) | open | - | 1 | test-isolation | - |
| bug-281 | 2026-11-15 | - | [rmx grep without ripgrep counts a symlink's hits as 0: on the mini (no rg on PATH)…](#bug-281) | open | - | 1 | test-isolation | - |
| bug-282 | 2026-11-15 | - | [test_mcp_session_pointer::test_owner_is_the_nearest_claude_ancestor_when_claude_pid_is_un…](#bug-282) | open | - | 1 | test-isolation | - |
| bug-286 | 2026-11-15 | - | [In a DAEMONLESS process, concurrent calls on one SharedWorkerClient (possible since…](#bug-286) | open | - | 1 | daemon-concurrency | - |
| bug-288 | 2026-11-18 | - | [The MCP channel bridge echoes a session's own bus publications back into it: in the…](#bug-288) | open | - | 1 | generated-config | - |
| bug-289 | 2026-11-18 | - | [No test runs the hub's own lifecycle: nothing starts a real Hub.run(), serves through it…](#bug-289) | open | - | 1 | test-isolation | - |
| bug-291 | 2026-11-18 | - | [tests/test_grep_flags.py:160,243-294 swaps sys.stdin by plain assignment (_sys.stdin =…](#bug-291) | open | - | 1 | test-isolation | - |
| bug-297 | 2026-11-19 | - | [On the Mac mini lane, at base 1fadfb61 and at S1 GREEN 56a7ee04 alike (green-s1's…](#bug-297) | recurring | - | 2 | test-isolation | - |
| bug-298 | 2026-11-19 | - | [tests/test_models_offline.py::test_the_hub_constant_is_restored fails on the local lane…](#bug-298) | recurring | `d6c2a36a` | 2 | test-isolation | - |
| bug-303 | 2026-11-23 | - | [T0.6's recall-rr / recall-fuse-rr rows on LongMemEval were mostly NOT reranked:…](#bug-303) | open | - | 1 | silent-failure | - |
| bug-305 | 2026-11-23 | - | [56 of the 213 tier_unit test files spawn a process or connect to a unix socket at…](#bug-305) | open | - | 1 | other | - |
| bug-306 | 2026-11-23 | - | [memory recall --fuse --rerank skipped its rerank on 2 of 120 LongMemEval questions with…](#bug-306) | open | - | 2 | budget-latency | - |
| bug-309 | 2026-11-23 | - | [The Stop hook's turn-end promote (focus summarize --promote --timeout 5) hits its 5 s…](#bug-309) | open | - | 2 | memory-session | - |
| bug-310 | 2026-11-23 | - | [Both UserPromptSubmit hooks (rmx scan-prompt … --timeout 5 and rmx memory recall…](#bug-310) | open | - | 1 | budget-latency | - |
| bug-312 | 2026-11-24 | - | [tests/test_task25_1_recall_budget.py::test_ac4d_rows_parity_replica_on_and_off(replica-on…](#bug-312) | open | `83a1adbf` | 5 | graph-consistency | - |
| bug-313 | 2026-11-24 | - | [content_rank(kinds=('memory','doc')) (and --kinds memory,doc) misses doc bodies: a doc's…](#bug-313) | open | - | 1 | graph-consistency | - |
| bug-314 | 2026-11-24 | - | [A memory written by plain rmx memory add (not a GMD file through the bridge) has no…](#bug-314) | open | - | 1 | retrieval-ranking | - |
| bug-315 | 2026-11-24 | - | [After bug-301, content_terms still keeps a sentence-final period: '… in Tokyo.' →…](#bug-315) | open | - | 1 | retrieval-ranking | - |
| bug-316 | 2026-11-24 | - | [tests/test_bridge_move_safety_r1.py leaves 4 embed_worker processes behind and fails the…](#bug-316) | recurring | - | 5 | test-isolation | - |
| bug-317 | 2026-11-24 | - | [A plain rmx memory dedup on the live dev catalog would fold 403 body-term concepts into…](#bug-317) | open | - | 1 | graph-consistency | - |
| bug-320 | 2026-11-25 | - | [rmx save-state --commit runs git add -A (src/refmatrix/cli.py save-state, _ss_sh(("git",…](#bug-320) | open | - | 1 | memory-session | - |
| bug-321 | 2026-11-25 | - | [daemon.read_pid returns None ("not running") on ANY OSError reading the pid file, so a…](#bug-321) | open | - | 1 | silent-failure | - |
| bug-322 | 2026-11-25 | - | [After a deploy, the hub did not restart on the version handshake within 90 s (0.85.0 and…](#bug-322) | open | - | 3 | daemon-concurrency | - |
| bug-323 | 2026-11-25 | - | [rmx memory recall "<phrase>" --k 3 misses a memory whose body holds the phrase verbatim,…](#bug-323) | open | - | 1 | retrieval-ranking | - |
| bug-324 | 2026-11-25 | - | [enforce-test-to-file.sh blocks a command that only READS a test log whose name contains…](#bug-324) | open | - | 1 | generated-config | - |
| bug-326 | 2026-11-25 | - | [The STM ring records no Agent, SendMessage or MCP tool calls: M4 candidate 8…](#bug-326) | open (fix pending merge) | `16a9c370` | 1 | generated-config | - |
| bug-327 | 2026-11-25 | - | [tests/test_task3_6_r9_remedy.py::test_no_site_words_a_daemon_transport_error_itself…](#bug-327) | open | - | 1 | silent-failure | - |
| bug-328 | 2026-11-25 | - | [tests/test_plan4_remedy.py::test_adoption_never_kills_a_busy_predecessor failed on the…](#bug-328) | open | - | 1 | test-isolation | - |
| bug-332 | 2026-11-26 | - | [ch-bsd i1b3 r1 probe p7 (2026-11-26): 12 parallel focus hook tool-pre captures under the…](#bug-332) | open | - | 1 | memory-session | prose-only |
| bug-333 | 2026-11-26 | - | [ch-bsd i1b3 r1 S3 (2026-11-26): <store>/stm/hook_failures.jsonl is never reaped and sits…](#bug-333) | open | - | 1 | silent-failure | prose-only |
| bug-335 | 2026-11-26 | - | [green-h1c1 verify h1c1-verify-6b9f7c05-3 (2026-11-26):…](#bug-335) | open | - | 1 | budget-latency | test_wallclock_census.py (it caught… |
| bug-337 | 2026-11-26 | - | [lead, 2026-11-26, while measuring load: /usr/bin/grep -rnHiF -e Used <root> at 100% CPU…](#bug-337) | open | - | 1 | budget-latency | prose-only |
| bug-338 | 2026-11-26 | - | [green-h1c1 verify h1c1-verify-e1bb210a-1 (2026-11-26):…](#bug-338) | open (fix pending merge) | `217cb97f` | 1 | test-isolation | prose-only |
| bug-339 | 2026-11-26 | - | [green-u1 verify u1-green-final-s1 (2026-11-26, load 16-18):…](#bug-339) | open | - | 1 | test-isolation | prose-only |
| bug-340 | 2026-11-26 | - | [lead, 2026-11-26 (the user asked whether today's efficiency changes affect…](#bug-340) | open | - | 1 | budget-latency | prose-only |
| bug-342 | 2026-11-26 | - | [red-h1c1, 2026-11-26 (while fixing bug-338): the hook render does not call…](#bug-342) | open | - | 1 | memory-session | prose-only |
| bug-343 | 2026-11-26 | - | [align-row5, 2026-11-26 (spec alignment, row 5): save-state's lint leg returns standing…](#bug-343) | open | - | 1 | silent-failure | prose-only |
| bug-346 | 2026-11-27 | - | [lead, 2026-11-27: 12 ch-bsd reports persisted since 2026-11-25 had no…](#bug-346) | open | `9ea57bc9` | 1 | docs-process | prose-only |
| bug-347 | 2026-11-27 | - | [green-i1e, 2026-11-27 (lane i1e-green-r1 at e8c85a5c): all 15 test_builtin cases fail…](#bug-347) | open | - | 1 | docs-process | prose-only |
| bug-349 | 2026-11-27 | - | [green-i1c, 2026-11-27 (lane i1c-integ-0d9ec4b1-vAB, rmxtest2): pytest printed its…](#bug-349) | open | - | 1 | test-isolation | - |
| bug-350 | 2026-11-27 | - | [green-311r6, 2026-11-27 (31.1 R6, F6): purge_entity's tracked_files delete never runs:…](#bug-350) | open | - | 1 | graph-consistency | - |
| bug-354 | 2026-11-29 | - | [bsd-311r6's confirm-lite on the R6 fold (((bsd-311r6-c-b780f4a4)) c-S1), from reading…](#bug-354) | open | - | 1 | memory-session | - |
| bug-355 | 2026-11-29 | - | [red-311r6, 2026-11-29 (R6 fold 2 RED, trap 1): rmx unlink --type depends-on adoc cdoc…](#bug-355) | open | - | 1 | other | - |
| bug-356 | 2026-11-29 | - | [bsd-i1d's confirm on the I1.d fold (((bsd-i1d-c-17d9d817)) M1, M2): (1) a…](#bug-356) | open | - | 1 | other | - |
| bug-371 | 2026-11-29 | - | [bsd-m3 (G32 confirm-lite, ((bsd-m3-g32-confirm-0d49675c)) m3-S3, m3-M1 to m3-M7): claims…](#bug-371) | open | - | 1 | docs-process | prose-only |
| bug-372 | 2026-11-29 | - | [probe-m2 (M2, ((measurement-m2-cross-partition-rel-2026-11-29)) C2c, C2e): a project…](#bug-372) | open | - | 1 | graph-consistency | prose-only |
| bug-373 | 2026-11-29 | - | [probe-m2 (M2, #incidental): for one unresolved rel: line the ingest report says…](#bug-373) | open | - | 1 | other | - |
| bug-385 | 2026-11-29 | - | [bsd-311 r1 M1 (((bsd-311-r1-2a88057d))): the lint skips a refused doc's own ((…)) and…](#bug-385) | open | - | 1 | other | prose-only |
| bug-386 | 2026-11-29 | - | [bsd-311 r1 M2 (((bsd-311-r1-2a88057d))): rmx ingest on a previously ingested doc that is…](#bug-386) | open | - | 1 | graph-consistency | prose-only |
| bug-388 | 2026-11-29 | - | [bsd-0890 r1 B1 (((bsd-0890-r1-0e02f931#b1)), 2026-11-29; PATTERN…](#bug-388) | open | `8a7bfddd` | 1 | other | tests/test_instruction_units.py::test_a… |
| bug-389 | 2026-11-29 | - | [bsd-0890 r1 S2 (((bsd-0890-r1-0e02f931#s2)), 2026-11-29): as a subagent from a clone,…](#bug-389) | open | `8a7bfddd` | 1 | other | tests/test_instruction_units.py::test_f… |
| bug-390 | 2026-11-29 | - | [bsd-0890 r1 S4 (2026-11-29): an asked ledger row (instructions._row) carries no…](#bug-390) | open | - | 1 | other | prose-only |
| bug-395 | 2026-11-29 | - | [bsd-0890's confirm on 3d7f3102 (C1, OPEN 0890-c-C1, 2026-11-29): a subagent whose cwd is…](#bug-395) | open | - | 1 | other | prose-only |
| bug-396 | 2026-11-29 | - | [the lead, 2026-11-29 20:10 PST: build-h1c2 (a background subagent) sat 88 min on one…](#bug-396) | open | - | 1 | budget-latency | prose-only |
| bug-397 | 2026-11-29 | - | [the lead, 2026-11-29 20:09 PST: scripts/utilization.py watch reports slots: 1:busy ……](#bug-397) | open | - | 1 | other | prose-only |
| bug-398 | 2026-11-29 | - | [save-state, 2026-11-29 23:3x: MEMORY.md: STILL OVER the 24000-char budget at 25148 chars…](#bug-398) | recurring | `89078c41` | 3 | memory-session | test_memory_index_char_budget.py::test_… |
| bug-399 | 2026-11-30 | - | [tests/test_instruction_checks.py::test_registry_rule_waits_for_window_two fails on…](#bug-399) | open | - | 1 | docs-process | test_instruction_checks.py::test_regist… |
| bug-402 | 2026-12-01 | - | [agent-defs' report (2026-11-30): scripts/merge-master.sh merged the clone's local…](#bug-402) | open | - | 1 | docs-process | prose-only |
| bug-411 | 2026-12-01 | - | [fix-bsdpass-l369's SA-8 (2026-11-30): the packaged ch-bsd core's #0a-open-findings still…](#bug-411) | open | - | 1 | docs-process | prose-only |
| bug-419 | 2026-11-30 | - | [build-267's AC-S1 re-measure on a copy of the live memory dir and catalog (2026-11-30):…](#bug-419) | open | - | 1 | memory-session | pending |
| bug-420 | 2026-11-30 | - | [build-267's AC-S1 re-measure (2026-11-30): reference_utilities_dir is stored with memory…](#bug-420) | open | - | 1 | memory-session | pending |
| bug-421 | 2026-11-30 | - | [build-267's open item (26.7 at 257fe8f6, 2026-11-30): the CLI's in-process bridge…](#bug-421) | open | - | 1 | memory-session | pending: the CLI case |
| bug-423 | 2026-12-01 | - | [D23's count at 29.5's merge (2026-11-30): after src/refmatrix/cli.py left the tree and…](#bug-423) | open | - | 1 | graph-consistency | prose-only |
| bug-424 | 2026-11-30 | - | [bsd-267 S3 (((bsd-267-257fe8f6#s3)), 26.7 at 257fe8f6): every save-state bridge and…](#bug-424) | open | - | 1 | budget-latency | prose-only |
| bug-425 | 2026-11-30 | - | [bsd-267 M1 (((bsd-267-257fe8f6#m1))): the save-state result carries no index outcome; an…](#bug-425) | open | - | 1 | silent-failure | prose-only |
| bug-426 | 2026-11-30 | - | [bsd-267 M2 (((bsd-267-257fe8f6#m2))): _op_memory_index_graph's writer fallback…](#bug-426) | open | - | 1 | daemon-concurrency | prose-only |
| bug-427 | 2026-11-30 | - | [bsd-267 M3 (((bsd-267-257fe8f6#m3))): memory_edges is not partition-scoped, so no_line…](#bug-427) | open | - | 1 | graph-consistency | prose-only |
| bug-428 | 2026-11-30 | - | [bsd-267 M4 (((bsd-267-257fe8f6#m4))): Reach.checked is len(disk) by construction, so the…](#bug-428) | open | - | 1 | other | prose-only |
| bug-429 | 2026-11-30 | - | [bsd-267 M5 (((bsd-267-257fe8f6#m5))): AC-B3's "commit still lands" leg is not asserted…](#bug-429) | open | - | 1 | budget-latency | prose-only |
| bug-430 | 2026-11-30 | - | [bsd-267 M6 (((bsd-267-257fe8f6#m6))): python -m refmatrix.memory_index --allow-shrink…](#bug-430) | open | - | 1 | silent-failure | prose-only |
| bug-431 | 2026-11-30 | - | [bsd-0900's bug-417 confirm, S2 (((bsd-0900-r1-e01aaa82#confirm-bug417-s2))): the…](#bug-431) | open | - | 1 | docs-process | prose-only |
| bug-432 | 2026-11-30 | - | [bsd-0900's bug-417 confirm, MEH (((bsd-0900-r1-e01aaa82#confirm-bug417-meh))): the…](#bug-432) | open | - | 1 | test-isolation | prose-only |
| bug-433 | 2026-11-30 | - | [bsd-267 confirm MEH (((bsd-267-257fe8f6#confirm-b2))): index.unnamed in the save-state…](#bug-433) | open | - | 1 | memory-session | prose-only |
| bug-434 | 2026-11-30 | - | [267-B4, re-rated SKETCHY by L381 (((bsd-267-257fe8f6#confirm-b4))):…](#bug-434) | open | `8c633e3e` | 1 | test-isolation | prose-only |
| bug-435 | 2026-11-30 | - | [267-B5, re-rated SKETCHY by L381 (((bsd-267-257fe8f6#confirm-b5))): nothing fails a…](#bug-435) | open | - | 1 | docs-process | prose-only |
| bug-437 | 2026-12-01 | - | [never-red cannot read an xfail reason held in a name: at the b2 merge it stopped with…](#bug-437) | open | - | 1 | docs-process | prose-only |
| bug-438 | 2026-12-01 | - | [H1.c3's local pack skills compile but are not copied into .claude/skills/ (build-h1c3's…](#bug-438) | open | - | 1 | generated-config | prose-only |
| bug-439 | 2026-12-01 | - | [seen-failing counts def test_ lines inside string literals as added tests: the…](#bug-439) | open | - | 1 | docs-process | prose-only |
| bug-440 | 2026-12-01 | - | [The dev-tree merge gate fails…](#bug-440) | open | - | 1 | test-isolation | prose-only |
| bug-442 | 2026-12-01 | - | [bsd-h1c3 (partial, S2): an amended or superseding practice unit is compiled with its…](#bug-442) | open | - | 1 | silent-failure | prose-only |
| bug-443 | 2026-12-01 | - | [bsd-h1c3 (partial, S3): a plain GMD citation in a local unit (rel: amends ->…](#bug-443) | open | - | 1 | other | prose-only |
| bug-444 | 2026-12-01 | - | [bsd-h1c3 (partial, S4): the CLAUDE.md stance pair can land inside its YAML frontmatter…](#bug-444) | open | - | 1 | generated-config | prose-only |
| bug-445 | 2026-12-01 | - | [bsd-h1c3 (partial, MEH): a timed-out check exception test kills only sh and leaks the…](#bug-445) | open | - | 1 | budget-latency | prose-only |
| bug-446 | 2026-12-01 | - | [A commit check whose builtin the running rmx does not have is reported as a failure with…](#bug-446) | open | - | 1 | docs-process | prose-only |
| bug-447 | 2026-11-30 | - | [build-1j amendment 8 (2026-11-30): taking ch-test-engineer, ch-implementer and…](#bug-447) | open | `dc1e462d` | 1 | generated-config | prose-only |
| bug-448 | 2026-11-30 | - | [The 0.90.1 deploy's git merge --ff-only in ~/refmatrix (2026-11-30) ran the deploy…](#bug-448) | open | - | 1 | generated-config | prose-only |
| bug-449 | 2026-11-30 | - | [After the 0.90.1 deploy the global store reports "derive(global): gmd derived by code…](#bug-449) | open | - | 1 | memory-session | prose-only |
| bug-450 | 2026-11-30 | - | [POP row 4b (the builder and runner agent definitions, 0.90.0, deployed in 0.90.1) left…](#bug-450) | open | - | 1 | other | prose-only |
| bug-451 | 2026-11-30 | - | [The full suite takes ~90 min on the full-suite slot (full-0901 1:34:29; build-1j4's base…](#bug-451) | open | - | 1 | budget-latency | prose-only |
| bug-453 | 2026-11-30 | - | [The 1j4 merge (831a59b6, a test fold that moved 100 files' tests into 37 feature files)…](#bug-453) | open | - | 1 | generated-config | prose-only |
| bug-454 | 2026-11-30 | - | [seen-failing passes a row of test_foo and AC-3 (short name, file in its section) and a…](#bug-454) | open | - | 1 | test-isolation | prose-only |
| bug-455 | 2026-11-30 | - | [seen-failing reports "names no error" for a line naming its mutant and log (b6551c53…](#bug-455) | open | - | 1 | docs-process | prose-only |
| bug-458 | 2026-11-30 | - | [bug-424/425/427/428/430/433/434/435 read open though fixed in 8982e089; bug-388 reads…](#bug-458) | open | - | 1 | docs-process | prose-only |
| bug-459 | 2026-11-30 | - | [RMX_SS_GRAPH_TIMEOUT_S=abc raises ValueError: could not convert string to float: 'abc'…](#bug-459) | open | - | 1 | budget-latency | prose-only |
| bug-460 | 2026-11-30 | - | [After the 0.90.1 deploy's serial rmx reingest --force (2026-11-30,…](#bug-460) | open | - | 1 | graph-consistency | prose-only |
| bug-461 | 2026-11-30 | - | [The dev-tree store's rmx reingest --force (2026-11-30 15:27:39) was killed by the fleet…](#bug-461) | open | - | 1 | budget-latency | prose-only |
| bug-462 | 2026-11-30 | - | [At the 0.90.2 deploy, git -C ~/refmatrix merge --ff-only 47119223 drew a PostToolUse…](#bug-462) | open | - | 2 | generated-config | prose-only |
| bug-463 | 2026-11-30 | - | [The fourth save-state of session 32c160d3 (2026-11-30, rmx save-state after 67441679)…](#bug-463) | open | - | 1 | silent-failure | prose-only |
| bug-464 | 2026-11-30 | - | [scripts/ptest.sh --merge-gate during a --no-commit merge fails…](#bug-464) | open | - | 1 | test-isolation | prose-only |
| bug-465 | 2026-12-01 | - | [Row 1m's AC-11 probe (green-1m, a real claude -p foreground agent): all 6 calls counted,…](#bug-465) | open | - | 1 | other | tests/test_agent_limits.py (background… |
| bug-466 | 2026-12-01 | - | [Row 1m's D11 replay (200 sampled subagent envelopes, 85% Bash): the limits step adds 73…](#bug-466) | open | - | 1 | budget-latency | prose-only |

## Details {#details}

### bug-045 {#bug-045}

- **Opened:** 2026-09-17
- **Release:** -
- **Symptom:** `MEMORY.md` was still truncated on every session load while `memory_index --check` reported "in sync": the session banner read `MEMORY.md is 30.3KB (limit: 24.4KB) … 38 of 197 lines were cut off, starting at line 160`
- **Files:** `src/refmatrix/memory_index.py` (`MAX_LINES`, `render`, `write`, `check`)
- **Root cause:** bug-042 capped LINES. The loader that truncates the file counts CHARACTERS against a ~24.4 KiB budget — the cap sat on a dimension nothing enforces, so the gate passed and the tail stayed unreachable. The unit was then settled by measurement against the banner: chars/1024 = 30.3 KiB and a char budget cuts at line 160 leaving 38 (both banner numbers exactly); a BYTE budget cuts at 157 leaving 41 and matches neither. The audit that found the defect prescribed a byte cap — right defect, wrong unit
- **Fix:** `MAX_INDEX_CHARS` (default 24000, env `RMX_MEMORY_INDEX_CHARS`) drives the fold; `render` grows the fold until the rendered text fits; `write` PRINTS a `STILL OVER` line when folding runs out (feedback is never folded, so an all-feedback index legitimately cannot fit and must say so rather than claim sync). Live index regenerated: 197 -> 150 lines, 23,843 chars, `check()` in sync, under the 24,986 loader limit; 48 old project notes folded into a pointer, nothing deleted
- **Status:** recurring (Seen 3: bug-042, bug-045, bug-398 are one class, feedback never folds; 0900-r1-S2; Q143) — was: fixed 2026-09-16
- **Tags:** memory, index, wrong-unit, silent-truncation
- **Prior:** -
- **Seen:** 3 · family graph-consistency · guard -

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

### bug-081 {#bug-081}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** Through the PreToolUse rewrite, `grep -c 'self.root\b' store.py` printed `0` and exit 1 (`/usr/bin/grep`: 26, exit 0), and `grep -c '^ **Also the PIPE path (2026-10-07):** `printf '+ a\n- b\n+ c\n' | rmx grep -c '^+'` prints `0` where grep prints `2` — rmx's stdin filter reads a non-`-E` pattern as a fixed string, so the documented `git diff | rmx grep -f '-c' "^+"` never worked. | 15 |' plan-of-plans.md` printed `0`/exit 1 (grep: 1). Silent false negatives on deployed 0.76.0, 2026-10-06.
- **Files:** `src/refmatrix/cli.py` grep floor (`-F` for a non-regex pattern)
- **Root cause:** rmx treats a pattern without `-E` as a FIXED string, while grep treats it as a BRE. `\b`, `^`, `$`, `.`, `*` and `[...]` are BRE syntax, read literally by `rg -F`. Only `|` was given a loud refusal (0.65.1), so the rest fall through as literals and answer "no matches". bug-058's shape: a wrong answer that looks like a real one.
- **Fix:** Not fixed in `rmx grep`. The drop-in exposure ends with plan-16 (the shim execs the real grep, whose BRE is native). The explicit `rmx grep` still needs BRE → ERE translation or a loud refusal for any BRE metacharacter, logged here for that command's backlog.
- **Status:** open (exposure removed by plan-16)
- **Tags:** grep, drop-in, bre, false-negative, silent-failure
- **Prior:** `project_grep_dropin_sync_stale_sql_calls#grep` / unknown-transcript / check-gap
- **Seen:** 3 · family silent-failure · guard -

### bug-085 {#bug-085}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** 2026-10-07 ~02:05–02:23: the refmatrix project daemon (pid 53061, up 4 h, 0.76.0) stopped answering — `rmx daemon status` hung past 10 s while the hub answered at once. The process was CPU-bound in Python on its main thread (93% CPU, 1.9 GB RSS) with DuckDB's TaskScheduler threads idle, and `rmxd.log` has no entry for the op between 02:05 and the restart. On relaunch (pid 15099) the boot repaired `idx_entity_links_lk_concept rows=589248`. Separately, an UNSUPERVISED `rmx hub start` (pid 63339) held :7777, so the first hub kickstart started a supervised hub that could not bind. **Third wedge, 2026-10-07 ~10:00, with NO test suite running:** pid 22418 (up 7.5 h) at 129% CPU, 18 clients queued on the live socket, `daemon status` hung past 5 s. The `sample` shows most threads in `lock_PyThread_acquire_lock` / `__psynch_cvwait` and DuckDB workers idle: one Python op holds the store lock and spins while everything queues. The last log lines were learn-queue drains (09:55:35, 09:56:05). A `rmx save-state` sat behind it at 0% CPU. Evidence: `workflow/review-output/daemon-22418-wedge-sample.txt`. The suite is a trigger but not the only one. **Fourth, CAUGHT, 2026-10-07 10:14:** a py-spy watcher (CPU >= 80% for 60 s) fired on pid 1569 6 min after an edit to `src/refmatrix/store.py`; it held 90% CPU for 7+ min.
- **Files:** `src/refmatrix/store.py` (`purge_path`, `fold_concept_dups`, `prune_noise`, `_drop_lance_for_purge`); hub supervision
- **Root cause:** **py-spy names the op (2026-10-07 10:14):** `watch flush -> sync_files -> _sync_paths -> purge_path -> purge_entity -> _drop_lance_for_purge -> lance.dataset.delete("id = N")`, ONE Lance delete per entity of the re-synced file, all under `_store_lock`. 910 of ~990 busy-thread samples in a 20 s record sat in `lance/dataset.py:2377 delete`. store.py has 221 entities (cli.py 510, daemon.py 268), and `code.lance` carries 60,944 versions / 10,189 deletion files / 168 fragments, never compacted, so each delete cost ~1-2 s. The batched `_drop_lance_for_purge_batch` existed (used by `_bulk_purge_ids`) but `purge_path`, `fold_concept_dups` and `prune_noise(drop=True)` looped the per-entity form. This proves wedge 4; wedges 1-3 match its signature (CPU busy, store-lock waiters, no op log) but were not profiled. Evidence: `workflow/review-output/pyspy-wedge-1569-20261007-101452.*` (dump with locals, raw record, speedscope), idle baseline `pyspy-daemon-1569-idle-baseline.txt`.
- **Fix:** Restarted at the user's direction: `rmx daemon restart --relaunch` (verified 53061->15099), orphan hub 63339 stopped, hub kickstarted once more (15591). **Fix (bsd-r1-remedy, undeployed):** the three loops issue ONE Lance delete per kind (`_drop_lance_for_purge_batch`) and purge each entity with `_skip_lance=True`; `tests/test_purge_path_batched_lance.py` counts Lance versions on a real dataset (RED at HEAD: 12/6/4 commits, `bug085-red*.log`). **Still open:** `code.lance` compaction + old-version cleanup (store surgery, user decision); an op-start log line so the next wedge names itself without a profiler.
- **Status:** open: fix on branch (undeployed); compaction open
- **Tags:** daemon, wedge, hub, orphan, index-drift, visibility
- **Prior:** `none` / n/a / novel
- **Seen:** 4 · family budget-latency · guard -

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

### bug-087 {#bug-087}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** Live outbound HTTPS to huggingface.co's CloudFront (108.138.246.x:443) from the hub's embed/rerank workers and from a pytest run; after the fix, the eval CodeRankEmbed retriever still made 4 connects under a socket guard (ch-bsd r6 #b-2). A partial model cache loaded SILENTLY (tokenizer missing: cosine 0.553; modules.json missing: no Normalize, cosine 0.952) (r6 #s-2).
- **Files:** `src/refmatrix/models_local.py`, `embedder.py`, `reranker.py`, `eval/retrievers/coderankembed_retriever.py`, `daemon.py` (`_op_context`)
- **Root cause:** `SentenceTransformer(name)` / `CrossEncoder(name)` check the hub for a newer revision on every load. `huggingface_hub` freezes `HF_HUB_OFFLINE` at import, so an env var set after the import does nothing, and model REMOTE code calls `cached_file` without `local_files_only`.
- **Fix:** `43e0fa5` (load_local, local_files_only) then `f39ec41`: `enforce_offline()` flips the imported hub constant, `missing_files()` refuses a partial cache, load TypeError/ValueError map to ModelNotCached, the eval retriever loads through `load_local`, and `rmx context` returns a rerank failure as a `warnings` entry (stderr). Tests: `tests/test_models_offline.py` (14), `tests/test_context_rerank_warning.py` (3); mutations D1/D2/S2/S2b killed. Deployed hub workers keep calling out until deploy.
- **Status:** open: fix on branch (undeployed)
- **Tags:** models, network, offline, huggingface, eval
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-088 {#bug-088}

- **Opened:** 2026-10-07
- **Release:** post-mod
- **Symptom:** The test suite reaches LIVE rmx sockets: the conftest recorder (92c374c) logged 72 in-process connects in one full run (66 to the hub's `models.sock`, 6 federated reads of `~/.refmatrix/rmxd.sock`). The recorder only records; it cannot see spawned `rmx` subprocesses, omits the third live store (`~/github/atollogy/bdep/viascope/.refmatrix/rmxd.sock`) and IPv6 loopback `::1:7777` (ch-bsd r6 #s-5). **2nd sighting, 2026-10-07 ~12:25:** a new test of mine (`test_each_cli_render_site_prints_the_count[memory bulk-forget]`, `_root` unpatched) reached THIS project's live daemon socket with a `memory_bulk_forget` DRY-RUN preview and hung on the busy daemon. The recorder logged it (pid 18577). Nothing was deleted: the apply never ran, entity 1 is a doc (no memory match), and the memory count was 489 before and after. Fixed in the test (`_root` → tmp, `daemon.ping` → False); the refuse stage would have stopped it.
- **Files:** `tests/conftest.py` (`_LIVE_UNIX`, `_LIVE_TCP`, record mode)
- **Root cause:** `conftest.py` isolates `~/.claude/hooks` and the agent bashrc, but not `_root()` or `$HOME`, and the recorder is an in-process `pytest_configure` patch with a hard-coded path list.
- **Fix:** NOT FIXED; isolation DEFERRED by the user (2026-10-07). The planned refuse stage: tests get their own model worker; federated tests a tmp global root; spawned subprocesses a tmp HOME (with `HF_HOME` at the real cache) and a sitecustomize via `PYTHONPATH` so children record too; the unix set built from `registry.json`; `::1` matched; then the recorder REFUSES. Until then auditors run targeted test files only (memory `project_suite_reaches_live_sockets`).
- **Status:** open (deferred by user)
- **Tags:** tests, isolation, live-socket, conftest
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

### bug-089 {#bug-089}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** `rmx search-dense "database migration" --kinds code --k 2` on viascope (0.76.1): `File "src/refmatrix/cli.py", line 10353, in search_dense_cmd: dist = h["distance"] KeyError: 'distance'`.
- **Files:** `src/refmatrix/cli.py` (`search_dense_cmd`)
- **Root cause:** The daemon's `ann_search` returns RERANKED hits as `{id, reranked, score}` with no `distance`; the CLI's table assumes every hit carries `distance`. Found 2026-10-07 while checking the store after the Lance compaction. Not caused by it: the before/after fingerprints are identical and the op answered `ok`.
- **Fix:** NOT FIXED. Render `score` when `reranked` is set (and label the column), else `distance`; add a test with a reranked hit.
- **Status:** open
- **Tags:** cli, search-dense, rerank, render
- **Prior:** -
- **Seen:** 1 · family generated-config · guard -

### bug-091 {#bug-091}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** `tests/test_watch.py::test_run_watcher_picks_up_new_file`: `AssertionError: watcher did not fire` / `where False = wait(timeout=3.0)` in a 101-test targeted run (2026-10-07, `r7-s2-green.log`); the same file passed 3/3 alone (`r7-watch-rerun.log`). RECURRED 2026-10-19 in the plan-3 #r11-amend full suite (`task3.6-r11-green-full.log`, same `watcher did not fire` / `wait(timeout=3.0)`); `tests/test_watch.py` passed 3/3 alone right after (`task3.6-r11-watch-rerun.log`). That range touched no watcher code (cli.py focus summarize only).
- **Files:** `tests/test_watch.py`
- **Root cause:** Timing: the test waits 3 s for a real FSEvents callback, and under a loaded run (live daemons + 100 tests) delivery can exceed that. Not caused by the r7 #s-2 change (it touches no watcher code).
- **Fix:** NOT FIXED. Widen the wait (or poll until a deadline) so it measures delivery, not latency; log here if it recurs.
- **Status:** recurring (flaky)
- **Tags:** tests, watch, fsevents, flaky
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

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

### bug-101 {#bug-101}

- **Opened:** 2026-10-14
- **Release:** -
- **Symptom:** The test suite WROTE into the live global store: its `facts.log` holds 143,108 events on 1,655 pytest tmp-dir entities (`query/ERROR` 138,342, `query/alpha` 1,456), 2026-09-23 to 2026-10-07 15:12, none tombstoned; the live `~/.refmatrix/query.log` holds 235 fixture `alpha|beta` grep rows (plan-22 spec r1 #b-8, plan-21 spec r1 #s-7; read-only parse of the logs).
- **Files:** `tests/test_grep_dropin_contract.py`, `tests/test_grep_output_shape.py`; the grep learn path to the global daemon
- **Root cause:** Tests run `rmx grep` without isolating `$HOME`/the global root, so the learn spawn reaches the live global daemon. bug-088 recorded only the READ side (live-socket touches).
- **Fix:** Open. Removal of the 1,655 rows is proposed for plan-22 task 22.3's audited apply (pending the user); the isolation fix belongs with bug-088's refuse stage.
- **Status:** open
- **Tags:** tests, isolation, global-store, bug-088, grep-learn
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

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
- **Status:** open
- **Tags:** stm, subagent, focus, composite, plan-19
- **Prior:** -
- **Seen:** 1 · family memory-session · guard -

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

### bug-130 {#bug-130}

- **Opened:** 2026-10-16
- **Release:** -
- **Symptom:** `tests/test_catalog_measure.py::test_rewrite_bytes_is_the_median_of_the_runs` failed `KeyError: 'rewrite_bytes_all'` in the 0.79.0 full run (`measured 0/1 stores; failed=1; verdict: INCOMPLETE`), passed 3/3 alone (rel079 clone, 2026-10-16, `RMX_HOME` under /tmp)
- **Files:** `eval/catalog_maint/measure_catalogs.py`, `tests/test_catalog_measure.py`
- **Root cause:** Not measured: the store's rewrite failed under full-suite load and the test indexes a key only a measured store carries.
- **Fix:** Open: capture the failed store's error in the test output; assert on `failed` before indexing.
- **Status:** recurring
- **Tags:** eval, catalog, flaky, test Seen 2 (2026-11-14): green-216 full run at bug-241 `b1bc9d1` (refmatrix-bug241 clone), same `KeyError: 'rewrite_bytes_all'`; passes alone 30/30 at b1bc9d1 and at base `78c0c11`, so load-dependent.
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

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

### bug-161 {#bug-161}

- **Opened:** 2026-10-20
- **Release:** -
- **Symptom:** Hub wedged ~13 h after start (pid 55483, up since 2026-10-19 23:09): `rmx hub status` → "hub not running", HTTP :7777 timed out after 5 s, `hub.sock` accepted connections and never replied, 0% CPU; `hub.log` silent after the model workers warmed at 23:10; one :7777 conn in CLOSE_WAIT. Found 2026-10-20 12:2x when `rmx save-state`'s bridge ran slow.
- **Files:** `src/refmatrix/hub.py` (hub `_handle` threads, watchdog/sched/queue-alert loops), `src/refmatrix/ui/server.py`
- **Root cause:** **Diagnosed in part (macOS `sample`, no root for py-spy):** `Thread-26 (_handle)` blocked in `recv()` with NO timeout while the main thread, `rmx-hub-watchdog`, `rmx-hub-sched`, `rmx-hub-queue-alert` and two other `_handle` threads all wait in `lock_PyThread_acquire_lock` — consistent with a hub-wide lock held across a blocking socket read. Which lock and which peer the recv waits on are NOT yet identified (needs Python frames: `sudo py-spy dump` on the next occurrence). Evidence: `workflow/review-output/hub-wedge-20261020/{sample.txt,lsof.txt}` (local).
- **Fix:** Restarted per runbook (`rmx hub stop` + one `launchctl kickstart`); single hub pid 55738, HTTP 200, all 8 daemons up, no `private_workers` flag (shared workers re-adopted). Root fix pending: bound every hub-handler socket read with a timeout and never hold a hub lock across I/O.
- **Status:** open (mitigated by restart)
- **Tags:** hub, wedge, lock, recv, liveness
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-164 {#bug-164}

- **Opened:** 2026-11-08
- **Release:** -
- **Symptom:** memory-recall UserPromptSubmit hook: `Output too large (15–49KB). Full output saved to: …/tool-results/hook-*.txt` — the model sees a 2 KB preview, so most recall never reaches it (cliquedb, bus `ae9c57ed7f13` item 3; their top priority)
- **Files:** `rmx memory recall --stdin-json --k 5 --scope both --json` hook
- **Root cause:** Hook payload has no size budget; Claude Code passes hook output whole only up to ~10k chars
- **Fix:** — (proposed: top-k with snippet truncation under the ~10k cap)
- **Status:** open
- **Tags:** hooks, memory-recall, budget, cliquedb
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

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

### bug-166 {#bug-166}

- **Opened:** 2026-11-08
- **Release:** -
- **Symptom:** STM topic composite admits shell-snippet fragments as members (`S/as.sh`, `s.repla`, `s.count`, `cliquedb.pk`, `pk8a.kitem`); helix line `docs/adr32-35_chat_history.md: last worked … (131d ago)` on nearly every prompt (cliquedb item 4)
- **Files:** `src/refmatrix/stm.py` topic composite; helix annotation
- **Root cause:** Tokens from sed/python/heredoc text pass the topic token gate; helix not gated on topic relevance
- **Fix:** —
- **Status:** open
- **Tags:** stm, focus, helix, token-gate, cliquedb
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard -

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

### bug-174 {#bug-174}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** In the default substring mode `rmx grep 'a.b' file` matches only the literal `a.b`; grep's BRE reads `.` as any character (likewise unescaped `*`, `[…]`, `^`, `$`), so a drop-in call misses lines grep returns, silently
- **Files:** `src/refmatrix/cli.py` `grep` (`--regex/--substring`, default substring)
- **Root cause:** Substring is the default for index matching; a BRE without backslashes is never read as a regex. Scoped out of task-25.4 (its b6) because changing it moves every plain call
- **Fix:** — (planned: task-25.5 — drop-in legs read BRE via 25.4's translator; the index leg follows a pre-registered count of changed real calls; logged 2026-11-09 per bsd-plan25-spec-r1 #m8)
- **Status:** open
- **Tags:** grep, bre, drop-in, substring
- **Prior:** `project_grep_dropin_sync_stale_sql_calls#grep` / unknown-transcript / check-gap
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-177 {#bug-177}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** A Stop-hook `focus summarize --promote` (a write) exits 1 when the daemon's single writer is held by a long op (here a 71.7 s window first logged as a post-commit `sync`; that sync was a WAITER, `touched=0`, behind a watch flush's GMD re-ingest, bug-185, [[bsd-plan23-3-5-freshness-62a2465#p-holder]]): "the write is not confirmed". Corrected 2026-11-09 ([[bsd-plan23-1-2-freshness-9bcf464#p-not-dropped]]): the digest is NOT lost: the dispatcher never drops a write (`daemon.py::Daemon.serve_forever`'s dispatch sets `expires` only for cli reads, `:3336-3343` at `9901589`) and `_op_memory_add` completes once the lock frees. What is lost is the CONFIRMATION (a false failure: 10 of 83 Stop promotes on 2026-11-08/09 exited 1 at 5,028-5,087 ms) and the SUBJECT FILING (`_file_under_active_subject` runs only after a confirmed write) until the next promote that succeeds. The scan-prompt overrun first logged here is split out as bug-182
- **Files:** `src/refmatrix/cli.py` (`focus_summarize` promote branch, `_file_under_active_subject`), `src/refmatrix/handoff.py` (`_promote_digest`), `src/refmatrix/daemon.py` (writer lock)
- **Root cause:** the hook write waits on the one writer with no queue, inside a 5 s budget shorter than the holders (a GMD re-ingest run by the watch flush or the first `sync --since` of a window, 19-40 s for ONE document, bug-185; corrected 2026-11-09: the agent `sync --since` runs logged at 30-94 s were mostly waiters behind it, `touched=0`, [[bsd-plan23-3-5-freshness-62a2465#p-holder]]; the periodic facts.log compaction ~12 s)
- **Fix:** — (planned: [[task-23.1-queue-and-drain#r11]] / [[task-23.1-queue-and-drain#ac-21]]: a `hook_writes` queue; the promote enqueues when the daemon is busy, exits 0 "queued", and the digest + its `part-of` filing land once in one batch; merge order 3.7 → bug-178 → plan-26 → 23.2 → 23.1. The holders themselves: bug-185's bulk GMD ingest, [[task-bug185-bulk-gmd-ingest]]; 23.3 (one `bounded_steps` step per GMD document); 23.5 R5)
- **Status:** recurring; seen again 2026-11-10 16:41 and 17:00 (4 Stop errors, `memory_add` 5 s timeout), each inside a post-merge / post-commit `sync` re-ingesting large GMD files (`bug_registry.md`, `workflow/bullshit/INDEX.md`, `IMPRESSIONS.md`; sync.log 16:42:11 paths=33 touched=10, 17:00:58 touched=3 semantic=True) **Recurring, seen 3: 2026-11-15 11:13-11:19 PST**, 4 Stop errors (`memory_add` 5 s timeout), each 9-23 s after a lead commit touching `workflow/plan-of-plans.md` (`9ef08bf` 11:13:04 → 11:13:19; `9d5f01e` 11:15:29 → 11:15:38; `116808e` 11:16:13 → 11:16:36; `071686c` 11:19:00 → 11:19:23); a manual promote at 11:2x took 0.3 s; the digest is not lost (same entity re-promoted). Fix stays 23.1's `hook_writes` queue + bug-185 (POP queue step 13).
- **Tags:** hooks, writer-lock, timeout, plan-23
- **Prior:** `impression_bsd_cost_measured_idle#pattern` / unknown-transcript / check-gap
- **Seen:** 3 · family budget-latency · guard -

### bug-180 {#bug-180}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** Every `rmx grep` call in cliquedb printed `# rmx grep fallback via rg` (cliquedb item 5, bus `ae9c57ed7f13`: "Is the index path ever taken for plain literals?"). The line is stderr only (`cli.py:6901`, `err=True`); stdout bytes are unaffected
- **Files:** `src/refmatrix/cli.py` `_grep_rg_fallback`
- **Root cause:** Not established: either the index never answers plain literals in that store, or the note prints on index misses that are the norm there; split out of bug-167 on 2026-11-09 so closing bug-167 does not close it silently. Renumbered from bug-173 on 2026-11-09 (plan-25 r3 #s4): the task-3.7 branch logged an unrelated bug-173 (an in-process `Embedder()` per daemonless call) eleven minutes earlier
- **Fix:** — (measure the index-answer share per store with plan-14's `answered_by` field before deciding)
- **Status:** open
- **Tags:** grep, fallback, index, cliquedb
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-181 {#bug-181}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** An MCP memory read names a store that does not resolve and silently reads ANOTHER store: `mcp._resolve_root` (`mcp.py:49-67`) tries `root`, then `project` via `_resolve_project_root` (`mcp.py:33`, matching `discovery.store_name` over `discovery.discover_roots()`: launchd labels, the registry, the cwd); on a miss it falls through to `$REFMATRIX_ROOT`, then the nearest `.refmatrix` above the server's cwd, with no error and no warning, so `rmx_memory_recall(project=B)` for an unregistered B returns the cwd store's rows as if they were B's (found reading the code for plan-25 spec review r3 #m4, 2026-11-09; not reproduced against a live store)
- **Files:** `src/refmatrix/mcp.py` (`_resolve_root`, `_resolve_project_root`)
- **Root cause:** an explicit-but-unresolvable `project` is treated like an absent one; the cwd fallback exists for the no-target case and was never fenced from the named-target case
- **Fix:** folded into plan-25 task 25.1 R10/AC-4 (e) (user, 2026-11-09): a `project` that resolves nothing raises `VerbUnknownProjectError` (a `VerbArgsError`) naming the project and the discovered names, on every MCP tool; `project=None` keeps the cwd fallback ([[task-25.1-recall-hook-byte-budget#r10]])
- **Status:** open
- **Tags:** mcp, memory, silent-failure, root-resolution, plan-25
- **Prior:** `feedback_no_silent_failures#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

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

### bug-206 {#bug-206}

- **Opened:** 2026-11-10
- **Release:** -
- **Symptom:** A memory whose `## Heading {#anchor}` is deleted IN PLACE keeps the stale `x#anchor` concept for as long as the memory lives: the bridge re-ingest does not remove anchors the file no longer has, and 26.2 r1's `purge_path` guard keeps every `x#…` concept whose memory's `source_path` is that path (found by red-262r1 writing 26.2 r1's b2 tests, 2026-11-10; a MOVED file's dropped anchor is stranded on the old path and is purged, the in-place one is not)
- **Files:** `src/refmatrix/ingest_gmd.py` (memory re-ingest), `src/refmatrix/store.py` `purge_path` guard (branch `task-26.2-bridge-move-safety`)
- **Root cause:** the re-ingest upserts the anchors the file has and never deletes the ones it lost; the guard then protects the leftovers
- **Fix:** on a memory re-ingest, delete that memory's `x#…` anchor concepts that the new parse no longer contains (count + print them); test: drop a heading in place, bridge, the anchor is gone and the others stay
- **Status:** open → scheduled: plan-31 31.1 (the removed-anchor rule serves the bridge; L148)
- **Tags:** memory, bridge, anchors, concepts, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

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
- **Fix:** write to a temp file in `savestates/` and `os.replace` it (the bug-199 `_atomic_write_text` shape); tests: an injected part-way failure leaves the top-level copy newest and readable; plus killing tests for #m-3's three behaviours
- **Status:** open — fix before 26.5 ships the marker writer (no live dir is organised until then; flat dirs had this loss at HEAD already)
- **Tags:** memory, save-state, atomic-write, plan-26
- **Prior:** `bug_registry#bug-142` / not-reached / retrieval-miss
- **Seen:** 1 · family memory-session · guard -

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

### bug-215 {#bug-215}

- **Opened:** 2026-11-11
- **Release:** -
- **Symptom:** In a littlebig clone every pytest run that reaches `test_installed_hooks_match_generated` exits 1 although the summary line reads "N passed, 1 skipped" (ch-bsd bug-212 r1 #m-4; seen in both bug-212 GREEN logs and the r1 merge-sim)
- **Files:** `tests/conftest.py:286` (`ALLOWED_SKIPS = {} if (_REPO / ".venv-eval").is_dir() else …`)
- **Root cause:** `is_dir()` is true for the symlinked dev venv every clone uses, so `_CLONE_ONLY_SKIPS` is dropped, the skip is UNPINNED and `SkipGate` sets `TESTS_FAILED`
- **Fix:** treat a `.venv-eval` that resolves outside `_REPO` as a clone (`not (_REPO/".venv-eval").resolve().is_relative_to(_REPO)`); implementation summaries quote the pytest exit code, not only the counts
- **Status:** open
- **Tags:** tests, conftest, skipgate, littlebig, clone
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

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
- **Seen:** 1 · family graph-consistency · guard -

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

### bug-224 {#bug-224}

- **Opened:** 2026-11-13
- **Release:** -
- **Symptom:** Under heavy load (load average ~33, 2026-11-13) the per-prompt recall hook returned an EMPTY payload with exit 0: `test_task25_1_recall_budget::test_ac3_reach_at_least_8_distinct_memories` → `the model receives 0 distinct memories ([]) from a 0 B payload`. Passed on a rerun at load ~15. Seen by `red-251b` on the 25.1 clone at `23caf45` (log `workflow/review-output/plan25/25.1-redb-g7.log`); the hook's stderr was not captured, so the cause (budget degrade, daemon busy, worker timeout) is unconfirmed. An empty payload with exit 0 looks like "nothing relevant" to the agent, which is close to a silent failure
- **Files:** `src/refmatrix/cli.py` (`memory recall --pack` hook mode), `recall_pack.py`, `hook_budget.py`
- **Root cause:** CONFIRMED 2026-11-14 by bsd-251 (25.1 at `f656f78`): on a hook-mode skip with `--pack`, `_degrade_or_raise` (cli.py:12630-12655) returns before printing anything; exit 0, 0 B stdout, cause on stderr only ("recall skipped … daemon busy")
- **Fix:** open — fix owner task-25.1b R18 / AC-28 (one skip line in the payload naming the cause, through `hook_budget.emit`; approved 2026-11-14, L68/L70/L75/L76, spec-wave-t3a `8e8e307`); 25.1 ships under d8 in 0.83.0; T0.3 keeps only the load reproduction
- **Status:** open
- **Tags:** hooks, memory-recall, load, flaky, silent-degrade, task-25.1, T0
- **Prior:** `feedback_no_silent_failures#root` / not-reached / retrieval-miss
- **Seen:** 1 · family test-isolation · guard -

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

### bug-239 {#bug-239}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** `README.md` says the suite is "1361 tests"; the 0.83.0 full suite runs about 4,480 (`workflow/review-output/release-0.83.0-full.log`). Found reviewing an external model's assessment
- **Files:** `README.md` (~434)
- **Root cause:** A hand-written count that nothing updates
- **Fix:** Proposed: drop the number or state it with its date; same pass for the README's other figures
- **Status:** open
- **Tags:** docs, readme
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard -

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

### bug-244 {#bug-244}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** One markdown file whose frontmatter `id:` is a list (`id: [a, b]`) makes the whole batched `ingest_gmd_paths` call raise `TypeError: cannot use 'list' as a dict key`; bug-241's fallback then registers EVERY markdown file of the tree as a plain doc (`registering 4 markdown file(s) as plain docs`), and every later ingest does it again. Found 2026-11-14 by red-216 writing the L112 S2 RED (`tests/test_bug241_r2_l112.py`, branch `task-bug241-rule-docs-gmd-on-reingest` @ `b509e1b`)
- **Files:** `src/refmatrix/ingest_gmd.py` `ingest_gmd_paths` (per-file `parse_gmd` errors ARE caught at :1386 and counted in `skipped_unparseable`; the list id raises later, past that guard); `ingest.py` `_ingest_markdown_gmd` fallback
- **Root cause:** A non-string `id` passes the per-file parse guard and raises in the batch passes, where one file's error fails the whole batch
- **Fix:** Proposed: validate `id` (and `title`) as strings at parse time so the file lands in `skipped_unparseable`, counted and named, while the rest of the batch is GMD-parsed. Measured 2026-11-14: 0 of 813 frontmatter files in this repo trip it (the real `_parse_frontmatter`), so 0.83.1's live reingest is not exposed; fleet repos unmeasured. Not in 0.83.1 (L112 addendum): fixing it removes S2's only real raising input, so its RED moves with it
- **Status:** open: scheduled → plan-31-pre-mod-loose-ends (P31); task 31.1, admitted under the pre-mod freeze 2026-11-15 → fixed b667a6df (31.1 R1-R5, merged e692cb81)
- **Tags:** gmd, ingest, frontmatter, batch-failure, bug-241-fallback
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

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

### bug-252 {#bug-252}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** The 0.84.0 forced reingest of the refmatrix store (`rmx reingest --force --no-sessions`, 2026-11-14 21:01 → ~22:04 PST, all 5 steps ok, `workflow/review-output/reingest-0.84.0-force.log`) took ~63 min; the 0.83.0 one with the same flags on the same store took 22 min (11:29 → 11:51, `r4-reingest-0.83.0.log`). Step 1 code+docs alone took ~51 min (21:01 → 21:52); memory 408 docs 21:52:36 → 22:00:52
- **Files:** `src/refmatrix/ingest.py` / `ingest_gmd.py` / daemon ingest routes (unmeasured)
- **Root cause:** Not measured. 0.84.0 changed this path twice: markdown routed to GMD on every code+docs ingest (bug-241) and the GMD pass yields the store lock per doc (`RMX_INGEST_YIELD_EVERY`, default 1, L114). Neither is named the cause until a per-phase timing on a throwaway copy separates them
- **Fix:** open: time the code+docs pass on a copy of the store with yield-every 1 vs 200 and with/without the GMD routing; state the bands first
- **Status:** open
- **Tags:** performance, ingest, reingest, gmd
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-255 {#bug-255}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** Found by arch-31b writing the 31.1 spec (2026-11-15, probed on a throwaway dir): `tools/gmd/lint.py` crashes with a TypeError traceback (not an issue line) on a list-valued frontmatter `id:`, and passes a list-valued `title:` with 0 errors while the ingester raises on it (`_title_concept_tokens`)
- **Files:** `tools/gmd/lint.py`; `src/refmatrix/ingest_gmd.py`
- **Root cause:** The lint assumes `id`/`title` are strings and has no type check; lint and ingest disagree on which frontmatter types are legal (bug-244 is the ingest side: one bad file demotes the batch)
- **Fix:** folds into plan-31 task 31.1 with bug-244: a non-string `id:`/`title:` is a lint ERROR line (no traceback) and an ingest refusal of that one file (`skipped_unparseable`), the same rule on both sides
- **Status:** open → scheduled: plan-31 31.1 (P31) → fixed b667a6df (31.1 R1-R5, merged e692cb81)
- **Tags:** gmd, lint, ingest, parity, frontmatter, bug-244
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-256 {#bug-256}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** Found by arch-31a writing the 31.5 spec (2026-11-15): `scan._composite_text` wraps the STM composite build in `except Exception: comp = ""`, and the hook command runs behind `2>/dev/null`, so a failing composite is indistinguishable from an absent one
- **Files:** `src/refmatrix/scan.py` (`_composite_text`); the generated scan-prompt hook
- **Root cause:** A broad except on an injection path with stderr discarded: the failure is never counted or shown (CLAUDE.md `#no-silent-failures`)
- **Fix:** folds into plan-31 31.5 release A, which edits the composite path: the failure is recorded as `composite_error` on the capture record and counted on the `rmx telemetry --context` line (the hook discards stderr, so stderr is not a surface)
- **Status:** open → scheduled: plan-31 31.5
- **Tags:** silent-failure, scan-prompt, composite, stm
- **Prior:** `feedback_no_silent_failures#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-258 {#bug-258}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** `skipped_unparseable` is dropped on the `rmx ingest` and `rmx sync` routes: `_ingest_markdown_gmd` returns `.docs` only, and `rmx sync`'s batch call is not in a try, so today a list `id:` rolls back the whole sync and a non-UTF-8 markdown file is skipped with nothing printed (arch-31b, 31.1 spec, 2026-11-15)
- **Files:** `src/refmatrix/ingest.py` (`_ingest_markdown_gmd`), `src/refmatrix/sync.py`
- **Root cause:** the skip count is produced by `ingest_gmd_paths` and not carried to the caller on two of three routes (CLAUDE.md `#no-silent-failures`)
- **Fix:** folds into plan-31 31.1 (the skip reaches the caller; D11: `Error:` and exit 1) (L132)
- **Status:** open → scheduled: plan-31 31.1 → fixed b667a6df (31.1 R1-R5, merged e692cb81)
- **Tags:** silent-failure, ingest, sync, gmd
- **Prior:** `claude#no-silent-failures` / injected / check-gap
- **Seen:** 1 · family silent-failure · guard -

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
- **Seen:** 1 · family graph-consistency · guard -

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

### bug-264 {#bug-264}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** **LIVE:** a plain edit of a synced GMD doc drops the inbound `rel:` edges of its anchors. arch-31b's sync probe (2026-11-15, throwaway store, `src/` untouched): editing `a` took `b`'s two edges to `adoc#sec` to 0, and nothing writes them back because `b` is unchanged. Happens on every edit of every synced GMD doc, learning on or off; a plausible part of bsd-31b's recount drift (`stale` 340, `target_unresolved` 355)
- **Files:** `src/refmatrix/sync.py` (`_sync_one`), the semantic pass, `purge_path`
- **Root cause:** the semantic pass re-creates the relpath row on every sync (bsd-31b S6), so the guard's `purge_path` runs on every edit and takes the anchors with their inbound edges
- **Fix:** admitted under the freeze rule (breaks something live: graph edges lost on every edit). The GMD-dispatch half of 31.2 R3 (`#r3-gmd`) moves into plan-31 31.1, which already reorders `_sync_one` (B1) and ships in R1 before 31.6's reingest (L144)
- **Status:** open → scheduled: plan-31 31.1
- **Tags:** gmd, sync, edges, data-loss, live
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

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

### bug-270 {#bug-270}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** `tests/test_catalog_measure.py`'s fixture `bytes_hook` indexes `(0,100,300)[ix]`; under load `measure_catalogs` reruns a noisy rehearsal batch, `ix` reaches 3 and the test fails with `IndexError: tuple index out of range` (T0.3 base sweep, the only bug-130 failures seen: L3 1/9, L5 1/9)
- **Files:** `tests/test_catalog_measure.py`
- **Root cause:** a test fixture sized for the no-rerun path
- **Fix:** a test fix by T0.3's RED author (L157); bug-130's own mechanism was not reproduced in 22 trials
- **Status:** open → scheduled: T0.3
- **Tags:** tests, flaky, bug-130
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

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

### bug-288 {#bug-288}

- **Opened:** 2026-11-18
- **Release:** -
- **Symptom:** The MCP channel bridge echoes a session's own bus publications back into it: in the bug-275 re-probe (2026-11-18) the session replied with `rmx_bus_pub` to `agent:probe-275`, the channel its bridge subscribes to, and its own reply arrived as a new `← refmatrix:` message and started another turn (stopped by the lead after one echo)
- **Files:** `src/refmatrix/mcp.py` (`_channel_loop`, `_channel_patterns`)
- **Root cause:** the bridge forwards every message on its patterns, including ones this MCP server's session published; nothing tags or filters 'from self'
- **Fix:** open: the bridge drops messages whose `from` is this session's own agent id (or the server tags its own publications and skips them); a lead→agent channel is one-way by convention (`agent:<label>` in, replies on `lead:<label>`); A1 picks it up
- **Status:** open
- **Tags:** mcp, channels, bus, loop
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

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

### bug-297 {#bug-297}

- **Opened:** 2026-11-19
- **Release:** -
- **Symptom:** On the Mac mini lane, at base `1fadfb61` and at S1 GREEN `56a7ee04` alike (green-s1's full-suite shards, 2026-11-19): 11 `tests/test_bug179_anchor_parity.py` cases, `tests/test_gmd_lint_requires_version.py` and `tests/test_lint_gmd_memdir_fallback.py` (dangling-doc errors) fail, and `tests/test_grep_argv_order_e2e.py` / `test_grep_fixed_and_file_lists` exit through a SkipGate ("needs rg") — **also the LOCAL lane** (`lane-local.sh`, 2026-11-26, fix-impidx at `73bb85a3` and master `ec0f8f66`): `test_the_repo_scope_is_clean_under_the_stricter_gate`, 1,378 dangling-doc errors on memory ids, E lines byte-identical at base; passes as tholley — **2026-11-29, the mini back:** its two causes split. (a) 6 `test_bug179_anchor_parity` cases (`upstream GMD repo not found at /Users/rmxtest1/claude_tools/gmd`): the lane accounts had no gmd checkout; fixed on the mini (bare mirror `/Users/Shared/rmx-lane/gmd.git`, cloned to `~/claude_tools/gmd` for rmxtest1-3; 13 failed → 7, log `mini-bug297-gmd`). The local slots had none either; `scripts/lane-gmd-sync.sh` now gives all seven local slots and the mini's three accounts one (same day): the three files are 7 failed / 68 passed on both lanes (`local-bug297-gmd`, `mini-bug297-gmd`). (b) the other 7 (dangling-doc on memory ids) are the lane user having no memory dir: `devtree`-tier tests, which a lane cannot pass by design. Not the interpreter: with `python3` = 3.14 on the lane's PATH (`e5fb908a`) the same 13 failed (`mini-bug297-recheck`)
- **Files:** the mini lane environment; those test files
- **Root cause:** the mini's `rmxtestN` users have no `~/claude_tools/gmd` upstream lint tree, no project memory dir, and no `rg`, so tests that need them fail rather than being gated; the lane is not yet a faithful copy of the workstation's tooling (T0.9 c)
- **Fix:** T0.9 (c): provision the mini lane with the gmd tree, a fixture memory dir and `rg`, or gate each test on its named tool with a SkipGate that the release gate counts; until then these are compared by E line against base on the same lane
- **Status:** recurring
- **Tags:** tests, mini-lane, environment, t0.9
- **Prior:** `bug_registry#bug-155` / read / check-gap
- **Seen:** 2 · family test-isolation · guard -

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

### bug-303 {#bug-303}

- **Opened:** 2026-11-23
- **Release:** -
- **Symptom:** T0.6's `recall-rr` / `recall-fuse-rr` rows on LongMemEval were mostly NOT reranked: `recall-rr` equals `recall`'s dense top 50 on 86 of 120 questions, `recall-fuse-rr` equals `recall-fuse` on 72 of 120, while the artifact said `n_failed=0` (bsd-t06 r1 b-1, 2026-11-24)
- **Files:** `eval/production/longmemeval/run.py`
- **Root cause:** `memory recall --rerank` falls back to dense when its rerank probe gives up ("rerank skipped … hits unreranked", in the JSON `warnings`); `run.py` keeps only the ids and drops `warnings`, so a skipped rerank is counted as a reranked answer. The run used `--workers 4` against one shared rerank worker; the skip cause is not measured (the warning text was discarded)
- **Fix:** `run.py` records per-method `n_reranked` and the rerank warnings in `_meta`; the artifact test asserts `n_reranked == n_questions` for every `-rr` method; the two `-rr` methods are re-run (L196)
- **Status:** open
- **Tags:** eval, rerank, silent-failure, longmemeval
- **Prior:** `impression_bsd_probe_timeout_leak#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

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

### bug-309 {#bug-309}

- **Opened:** 2026-11-23
- **Release:** -
- **Symptom:** The Stop hook's turn-end promote (`focus summarize --promote --timeout 5`) hits its 5 s bound on 26% of 2,051 live runs (all time) and 62-69% of runs on 2026-11-19 and 2026-11-23 (green-cah's L203 read of the live `cli.log`, 2026-11-24); censored above 5 s **Measured 2026-11-24 (lead, live `cli.log` since 2026-11-23, n=136 Stop promotes at `--timeout 8`):** 72 timed out (8.04 s each), 64 finished (p50 ~120 ms) — bimodal. **70 of the 72 timeouts overlap a `rmx sync --since HEAD~1` > 1 s** (source `agent`: the git post-commit hook of the lead's own commits), against 5 of the 64 successes; those syncs ran 25-37 s for a 1-3 path commit (`sync.log`: `paths=1 +1 … semantic=True`). So the holder at the Stop timeout is the post-commit sync; the Stop hook's own async flush is not needed to explain them. Open: where a 1-path `sync_since` spends 30 s (no per-phase timing in `rmxd.log`) **Correction, same day (L211 measurement):** the post-commit syncs are WAITERS, not the holder: each logged `+0 ~0 -0 touched=0` (nothing to do). On a full-size COPY of the store, the flush path (`_sync_paths(semantic=True)`) for one GMD doc holds the writer 2.3-2.8 s (POP), 1.6-1.8 s (registry), 0.4-0.6 s (CLAUDE.md); the snapshot's 1.3 GB `cp -p` 0.33-0.41 s (APFS clone), CHECKPOINT ~0 s (`bug309-sync-measure.log`). Yet the daemon's 30 s learn-drain tick stalls 45-55 s around each timeout and every waiter (watch flush, post-commit sync, flush) finishes in the same second: an untracked holder of `_store_lock` for ~25-30 s. A 15-min 1 s root `py-spy dump` sample (823 dumps, 11:41-11:56, a commit and two Stop hooks inside) caught NO stall: post-commit sync 2.0 s, promotes 0.1 s; the one contended second was the session indexer's GMD ingest (1-2 s, minute :51). The daemon's flush-thread tick (30 s, ends in `_periodic_flush` under `_store_lock`) shows 45-480 s gaps in busy periods (2026-11-23 18:00-02:46, around restarts) and none after 11:28; nearly every gap ends with a `watch flush` line, which syncs under `_store_lock` (`daemon.py` ~3205) but logs only at its end, so holder vs waiter is not settled. Next: a 3-h 2 s sample (`spy309b`) to catch one in the act **Measured 2026-11-24 (lead, spy309b: py-spy dump of the live daemon every 2 s for 3 h, 4,432 dumps):** a `_fairlock` waiter (`daemon.py:297`) is present in 544 dumps (12%), in 27 episodes, the longest 44 consecutive dumps (~88 s); waiters are `_periodic_flush`, `_op_memory_add`, `_flush`, `_op_sync_since`, `_snapshot_catalog`. The holder is not untracked: it is the sync itself, in `ingest_gmd_paths` → `add_concept` → `upsert_entity` → `backend.execute`, one statement per concept (436 of 485 holder samples at `add_concept`), reached from `_op_sync_since` (post-commit, 290) and the watch `_flush` (177) and `flush_queue` (19). So the 25-37 s post-commit sync is a per-concept row-by-row upsert while re-ingesting a changed GMD file (bug-177's large-GMD re-ingest); the bulk path (`bulk_upsert_entity`) appears in 8 samples only. Raw dumps: session scratchpad `spy309b/`
- **Files:** `src/refmatrix/hooks.py` (Stop entry), `cli.py` (`focus summarize --promote`), the daemon's single writer
- **Root cause:** the promote waits on the store's single writer; the holders since Nov 19 are agent `rmx sync` runs (p50 31 s, p95 59 s, n=75); green-cah believes the Stop hook's own parallel async flush also collides, NOT measured. A timed-out promote is applied when the writer frees (proven once in a sandbox: `--timeout 2` against a 4-min sync), so the digest is deferred, not lost, unless the daemon dies first
- **Fix:** measure first: which writer holds the lock at each Stop timeout (the daemon's lock-holder record), and whether the Stop hook's own flush is one; then decide (order the Stop entries, or a promote queue); the memory-commit concern is the user's (L203). **Candidate fix, held here until measured (L205):** `_op_sync_files` / `_op_sync_since` hold `_store_lock` for the whole batch (`daemon.py:3631`, `:4099`), while ingest and the GMD bridge already yield every N units (`_partition_keeping_yield`); a sync that yields the same way lets every short writer in (Stop and PreCompact promotes included). Also measured with it: the six launchd session indexers (`com.refmatrix.session-indexer.*`, `StartInterval` 600, one per store) fire independently and overlapped 7-wide under load on 2026-11-24; staggering them or running one at a time is a candidate, held with this row until measured. A priority ticket on `_FairLock` (strict FIFO) was considered and not taken: it cannot pass the current holder, and the post-compaction bridge already queues behind the PreCompact commit
- **Status:** open
- **Tags:** stm, promote, stop-hook, writer-contention, memory-commit
- **Prior:** `impression_bsd_cost_measured_idle#pattern` / unknown-transcript / check-gap
- **Seen:** 2 · family memory-session · guard -

### bug-310 {#bug-310}

- **Opened:** 2026-11-23
- **Release:** -
- **Symptom:** Both UserPromptSubmit hooks (`rmx scan-prompt … --timeout 5` and `rmx memory recall --stdin-json … --pack --timeout 5`) were killed by Claude Code: "timed out after 30s — output discarded" (the user's session, 2026-11-24 ~06:25Z), with the machine at load average 180-235 on 16 cores (75% CPU idle; 112 GB used, 14 GB compressor; two lane verify batches with 8 test-daemon model workers, 7 overlapping launchd `rmx session ingest` jobs, Spotlight `mdbulkimport`). The same recall timed by hand then: 16.4 s wall, 4.6 s user CPU
- **Files:** `src/refmatrix/hooks.py` (UserPromptSubmit commands), `cli.py` (`--timeout` handling)
- **Root cause:** `--timeout` bounds the daemon RPC legs only; interpreter start, imports and pre-RPC work are outside it, so under heavy load the command outruns Claude Code's per-hook limit and the output is lost (no injection that turn)
- **Fix:** measure first: start-up and import time vs load (cold, warm, loaded); then a whole-command wall bound measured from process start, or a load-aware early exit that prints one line; the generated entries' Claude Code `timeout` set from the measurement
- **Status:** open
- **Tags:** hooks, timeout, load, wall-clock
- **Prior:** `impression_bsd_partial_bound_guard#partial-bound-fact` / unknown-transcript / check-gap
- **Seen:** 1 · family budget-latency · guard -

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

### bug-316 {#bug-316}

- **Opened:** 2026-11-24
- **Release:** -
- **Symptom:** `tests/test_bridge_move_safety_r1.py` leaves 4 `embed_worker` processes behind and fails the sandbox leak gate (exit 1 with every test passing) — seen by fix-302 on its verify set, identically at base `9d09a5dd` (2026-11-24) **Seen 2 (2026-11-24, lead):** a second file leaks the same way: `tests/test_plan5_remedy.py::test_sync_disk_is_a_thin_alias_of_the_bridge` leaves one `embed_worker` (the bridge path, `memory sync-disk`), every test passing, exit 1 from the leak gate; identical at `7b0beafe` (before the ch-bsd consequence package) and at `d0598dc9` (`b1-package-base.log`, `b1-package-verify.log`). Both sightings go through the memory bridge, so the cause is likely the bridge's private embed worker not retired in a sandbox store, not one fixture **Seen 3 (2026-11-24, lead, red-hwq's lane run M22 at `22309bb3`):** a third file, `tests/test_bridge_move_safety.py::test_ac1_in_process_move_refreshes_the_row_and_its_anchors`, leaks one embed worker (pid named by no `rmxd.pid`), 34 passed, exit 1 from the leak gate — the bridge path again **Seen 4 (2026-11-27, red-311r6, lanes `311r6-leakfix-1/-2` on green-311r6's `bd047816`):** 31.1 R6's two bridge tests leak one embed worker each, 9 passed, exit 1; a fixture closing `recall._EMBED_CLIENT` does not stop it
- **Files:** `src/refmatrix/cli.py` (the in-process `ingest-gmd --as-memory` drain, `d = Daemon(root)` then `_op_embed(d, …)`; five sibling in-process `Daemon(root)` sites), the sandbox reaper; `tests/test_bug216_hidden_no_pollution.py` (bridge op and in-process bridge cases, 6 workers, bsd-i1d r1 M5, 2026-11-29)
- **Root cause:** **root cause (red-311r6, 2026-11-27):** the in-process bridge drain builds a bare `Daemon(root)` whose `_model_client("embed")` caches a private `WorkerClient` on `d._embed_worker`, and nothing calls `d._close_workers()`; no fixture holds `d`, so no teardown can stop it. A one-shot CLI loses the worker at exit (stdin EOF); an in-process caller keeps one per call. bug-290 was the test-side twin (a bare-Daemon fixture), fixed there by `_close_workers()` at teardown
- **Fix:** L308: one helper closes the workers of every in-process `Daemon(root)` site in `cli.py` (census of all six), RED's direct test first (red-311r6), GREEN in 31.1 R6 (green-311r6); the leak gate stays strict
- **Status:** recurring
- **Tags:** tests, leak, embed-worker, sandbox, bridge
- **Prior:** `none` / n/a / novel
- **Seen:** 5 · family test-isolation · guard -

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

### bug-326 {#bug-326}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** The STM ring records no Agent, SendMessage or MCP tool calls: M4 candidate 8 (2026-11-25) found no `agent` events in any ring, so U1's `mode` buckets `agent` and MCP `search` would always read 0, and orchestration work is invisible to STM. 2026-11-25, lead from meta-assoc
- **Files:** `src/refmatrix/hooks.py:378,382` (the focus capture `PostToolUse` / `PreToolUse` matcher `Edit|Write|MultiEdit|NotebookEdit|Read|Bash|Grep|Glob`)
- **Root cause:** the capture matcher was written for read/edit/run tools only (focus graph refs); spawns, messages and MCP reads were never in it
- **Fix:** fix on U1's branch (`task-U1-use-observations`, src `16a9c370`, green-u1 2026-11-26): the matcher widened to Agent, SendMessage and `mcp__refmatrix__.*`, tool name only; fixed at U1's merge, live at its install window (L234)
- **Status:** open: fix pending merge
- **Tags:** stm, hooks, capture, u1, mode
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
- **Release:** -
- **Symptom:** ch-bsd i1b3 r1 probe p7 (2026-11-26): 12 parallel `focus hook` tool-pre captures under the instructions option give 11 of 12 entries parked in `stm/<session>.inflight.json` and 1 counted `FileNotFoundError` row blamed on the wrong caller
- **Files:** `src/refmatrix/stm.py` `Stm._write_inflight`
- **Root cause:** read-modify-write of one shared file with no lock, and a fixed `.inflight.json.tmp` name: parallel hooks overwrite each other's parked entries (silently, predates I1.b3) and race on the temp rename
- **Fix:** open: I1.b3's fold takes the per-process temp name (ends the misattributed rows); the lost-entry race needs a lock or per-key files, a small fix after I1.b3 merges
- **Status:** open
- **Tags:** stm, capture, concurrency, memory-path, silent-loss
- **Prior:** `claude#no-silent-failures` / injected / check-gap
- **Seen:** 1 · family memory-session · guard prose-only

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

### bug-335 {#bug-335}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** green-h1c1 verify `h1c1-verify-6b9f7c05-3` (2026-11-26): `tests/test_wallclock_census.py::test_the_tree_passes_the_wallclock_census` `unlisted wall-clock bound in test_composition.py, test test_detection_failures (line 471): \`took < 8\``
- **Files:** `tests/test_composition.py` (red-h1c1 RED `9250a5c2`)
- **Root cause:** RED asserted elapsed time to prove `RMX_LS_FILES_TIMEOUT_S` is honoured, and its lane runs covered its 5 files but not the nine repo guards, so the census never saw the bound
- **Fix:** red-h1c1 replaces `took < 8` with an assertion that the refusal names the knob and its 0.5 s value (O9 still dies), on `red-h1c1-fix`
- **Status:** open (fix in RED)
- **Tags:** tests, wallclock, budget, guard, H1.c1
- **Prior:** `CLAUDE.md#test-discipline` (rule 6: no real waits) / brief / check-gap
- **Seen:** 1 · family budget-latency · guard `test_wallclock_census.py` (it caught this)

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

### bug-338 {#bug-338}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** green-h1c1 verify `h1c1-verify-e1bb210a-1` (2026-11-26): `tests/test_install_commands_user_level.py::test_init_and_install_hooks_render_the_same` `differing: ['.claude/settings.json']`; the diff is only the memory-dir slug (`…-s-b.x7e8-r-1/memory` vs `…-r-2/memory`)
- **Files:** `tests/test_install_commands_user_level.py` `_project_files`
- **Root cause:** the test rewrites each project's path with `real.replace("/", "-")`, a copy of the slug rule; the slug baked into SessionStart's `ingest-gmd --as-memory` is `cctree.slug_for`, which also maps `_` to `-`, so a sandbox `mkdtemp` name holding `_` (about 1 run in 5) leaves the slug unsubstituted; independent of `src/`
- **Fix:** fixed on H1.c1's branch: `_project_files` derives the slug with `cctree.slug_for` (`217cb97f`) and an `[underscore-root]` case forces an `_` every run (`8a2e8870`; 1 failed before, 16 passed after); merged into `task-H1.c1-composition` at `3ee63d80`; fixed at H1.c1's merge
- **Status:** open: fix pending merge
- **Tags:** tests, flake, slug, h1c1, install-hooks
- **Prior:** `bug-254` / unknown-transcript / retrieval-miss
- **Seen:** 1 · family test-isolation · guard prose-only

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

### bug-340 {#bug-340}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** lead, 2026-11-26 (the user asked whether today's efficiency changes affect measurements): prompt-hook latency on the dev store has drifted up in `.refmatrix/query.log` (hook invocations): scan-prompt p50 2.0 s / p90 4.3 s on 11-10 to p50 3.3-3.6 s / p90 6-8 s on 11-24..26 (max 24.8 s); memory-recall p50 0.7 s to 2-3 s; the daemon bursts ~150% CPU for ~5 s per prompt
- **Files:** `src/refmatrix/scan.py`, `src/refmatrix/recall.py`, the daemon's query path (unconfirmed)
- **Root cause:** **not measured.** Candidates, none confirmed: machine load from the lane runs (load 12-18 on the heavy days), store growth, code added since 11-10. Per `feedback_causal_story_before_evidence` no cause is named until a measurement separates them
- **Fix:** open: an M-lane reading that splits the legs (embed, BM25, rerank, graph, grep floor) per call from the daemon's own timings, against load from `workflow/review-output/utilization.jsonl`, on a catalog copy and live
- **Status:** open
- **Tags:** scan-prompt, recall, latency, hooks, daemon, load
- **Prior:** `none` / n/a / novel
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

### bug-347 {#bug-347}

- **Opened:** 2026-11-27
- **Release:** -
- **Symptom:** green-i1e, 2026-11-27 (lane `i1e-green-r1` at `e8c85a5c`): all 15 `test_builtin` cases fail `KeyError: '#root'` at `tests/test_instruction_checks.py:365` (`_base_files`) before any src runs; red-i1e's own `i1e-red-final.log` shows the KeyError, but its notes' E-line table says `D3: no generated commit-msg hook`
- **Files:** `tests/test_instruction_checks.py` (`_POP`, `_REGISTRY`); `workflow/review-output/i1e-red-notes.md` `#e-table`
- **Root cause:** a GMD anchor `{#root}` inside a `str.format` template; RED wrote the E-line table from the expected reason, not from the log, so a test failing for the wrong reason was recorded as seen failing for the right one
- **Fix:** red-i1e folds it (L307): `{{#root}}`, re-run on the RED base, `#e-table` corrected from the log
- **Status:** open
- **Tags:** red, seen-failing, e-lines, format-string
- **Prior:** `agent-brief-red-wave-1126#tests` / brief / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

### bug-349 {#bug-349}

- **Opened:** 2026-11-27
- **Release:** -
- **Symptom:** green-i1c, 2026-11-27 (lane `i1c-integ-0d9ec4b1-vAB`, `rmxtest2`): pytest printed its summary (636 passed) at about 01:19, but its process (pid 70536) stayed alive until about 02:45, spawning `rmx ingest-gmd` + `embed_worker` children every few seconds and holding the group A slot ~85 min; the set added `test_stm` and `test_use_observations` as importers after U1's merge. Possibly related (unverified, may be the SIGINT): fix-348's interrupted shard s0 ended with `LEAKED PROCESS pid=85748 age=4881s spawned in tests/test_learn_toggle_sites.py::test_the_context_op_does_not_learn_when_off` (an `embed_worker --role rerank`)
- **Files:** `tests/test_stm*.py` or `tests/test_use_observations.py` (not isolated), the lane slot
- **Root cause:** a test leaves a spawner running (a watching daemon or a detached bridge) that the session-end reaper does not stop before pytest exits; the lane's `lockf` holds the slot until the process tree ends
- **Fix:** not fixed: isolate the test by the reaper's spawn ledger, stop it in the fixture (rule 6); a lane run whose pytest has printed its summary should not hold the slot
- **Status:** open
- **Tags:** tests, leak, lane, embed-worker, sandbox
- **Prior:** `bug_registry#bug-316` / read / salience-miss
- **Seen:** 1 · family test-isolation · guard -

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

### bug-388 {#bug-388}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-0890 r1 B1 ([[bsd-0890-r1-0e02f931#b1]], 2026-11-29; PATTERN [[bsd-pattern-unresolved-target-judged-at-cwd]], third sighting after bug-381 and bug-384 (b)): through `instructions.fire` on the compiled table, as a subagent from a clone, `cd $FOO; cd <dev tree> && rmx sync`, `cd $FOO && git -C <dev tree> add -A`, `cd $FOO && rmx --root <dev tree> sync`, `cd $FOO && REFMATRIX_ROOT=<dev tree>/.refmatrix .venv-eval/bin/rmx sync`, `cd $FOO; pushd ~/claude_tools/refmatrix && git add -A` and `S=$(mktemp -d) && cd $S && cd .. && cd <dev tree> && rmx sync` each returned nothing (RED `e7f04948`, `test_a_mover_leaves_any_base`)
- **Files:** `src/refmatrix/shell_calls.py` (`move`, `resolve_dir`), `src/refmatrix/instructions.py` (`_copy_into_worktree`, `_when`, docstrings)
- **Root cause:** bug-384's `move` let an absolute path leave the `FRESH` base only and sent an unknown `?cd` base to `resolve_dir`, which returned it unchanged, so every later mover stayed unknown and `_call_target` judged the call at the envelope's cwd: closed at a store cwd, open from a no-store one (every littlebig clone). The docstrings called it "fails closed". Sibling: `_copy_into_worktree` returned False for any unknown or fresh `here` and `_when` returned False at a fresh dir before the copy state, so an absolute `.refmatrix` copy into a clone after `cd $X` passed `no-store-export`
- **Fix:** `resolve_dir` is the one place a target is decided: an absolute or `~` path leaves any base (a `..` out of the fresh base stays `?cd`); the copy state judges absolute paths after any cd and in a fresh dir; the docstrings say an unresolved target is no longer judged at cwd alone. L360 (the user, Q130 = a): a target still unresolved after that (`cd $FOO`, `cd $HOME/…`, `git -C $X`, a `$` root) is `instructions.UNRESOLVED`, UNKNOWN on `where: store` units (they ask from any cwd) and judged at cwd by every other `where:` (`_where_at`). Fix `8a7bfddd` + L360 `18e18e19` on `fix-0890-b1`; merge sha recorded by the lead
- **Status:** open (fixed on branch `8a7bfddd` + `18e18e19`, not yet on master)
- **Tags:** instructions, shell-parse, where-store, fail-open, sibling, window-1, release-0890
- **Prior:** `feedback_check_the_sibling_condition#how` / unknown-transcript / check-gap (as bsd-0890 r1 labelled it)
- **Seen:** 1 · family other · guard `tests/test_instruction_units.py::test_a_mover_leaves_any_base` (5 movers x after none / fresh / `cd $FOO;` / `cd $FOO &&` / fresh then `..`, absolute and `~`), `test_first_denies_fire_and_pass[no-store-export]` (the copy cases), the L360 cases in `test_first_denies_fire_and_pass[subagent-store-write]`, `[add-all-shared-tree]`, `[dev-rmx-live-store]` (fire from a clone) and `[push-from-deploy]` (a `where: path:` unit still passes at cwd)

### bug-389 {#bug-389}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-0890 r1 S2 ([[bsd-0890-r1-0e02f931#s2]], 2026-11-29): as a subagent from a clone, `rmx memory add --global x`, `rmx --root ~/.refmatrix sync` and `cd ~ && rmx memory add x` returned nothing from `subagent-store-write` (RED `e7f04948`, `test_first_denies_fire_and_pass[subagent-store-write]`); by a second route (the lead's ruling), a bare `rmx sync` / `rmx memory add` from a clone or scratch dir writes the global store too (RED `0a36d031`)
- **Files:** `.claude/triggers/subagent-store-write.md`
- **Root cause:** the unit's only bind was `where: store`, and `instructions.store_tree` leaves the user-level home store out (on purpose: every directory under the home would be a store tree), so no write to `~/.refmatrix` or `~/.refmatrix/global` ever held; and `cli._root` falls back to the GLOBAL store when no project store is at or above the cwd and no root is named, which the dispatcher never modelled, so a write verb from any no-store dir passed. The unit's own text says "every live store" (since I1.c, 0.88.0)
- **Fix:** `cli._root`'s walk moved to `discovery.resolve_root`, the one resolver `cli._root` and the dispatcher share; a new `where: user-store` (`instructions._opens_user_store`): a named root is that root, else the store `resolve_root` gives from the call's target (a fresh mktemp dir, P5, is a sandbox). The unit gains two binds on bind 0's command and verb list: the verbs with `--global` from any cwd, and `where: user-store`. Fixtures old -> new: pass `rmx sync` (store: absent) and pass `cd .. && rmx memory compile --apply` -> fire; new passes for a read verb, a named non-user root and `memory compile` without `--apply`. The inventory test pins every bind to bind 0's command. Fix `8a7bfddd` + `cb190153` on `fix-0890-b1`
- **Status:** open (fixed on branch `8a7bfddd` + `cb190153`, not yet on master)
- **Tags:** instructions, where-store, global-store, subagent, window-1, release-0890
- **Prior:** `project-profile#corpus` / injected / salience-miss
- **Seen:** 1 · family other · guard `tests/test_instruction_units.py::test_first_denies_fire_and_pass[subagent-store-write]`, the unit's fire fixtures (`install-hooks --check`), `test_first_denies_inventory[subagent-store-write]`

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
- **Files:** `scripts/utilization.py` (`classify`, `lanes`)
- **Root cause:** `classify` returns `tests` for every process a slot user owns. Each `rmxtest<N>` keeps idle macOS per-user agents alive for days (`distnoted`, `cfprefsd`, `lsd`, `trustd`, `secd`, `containermanagerd`, ages 3 to 14 days), so every slot always reads busy and the slot column carries no signal
- **Fix:** not built: a slot is busy only when a slot user's process descends from a `lane-local.sh` run or is a python/rmx process; the per-user system agents are not lane work
- **Status:** open
- **Tags:** utilization, lanes, slots, classify
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-398 {#bug-398}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** save-state, 2026-11-29 23:3x: `MEMORY.md: STILL OVER the 24000-char budget at 25148 chars — the tail WILL be cut on load; nothing left to fold (feedback entries are never folded)`. At 143 lines the file passes Claude Code's documented load limit ("the first 200 lines or 25KB of `MEMORY.md`, whichever comes first", code.claude.com/docs/en/memory.md#how-it-works; no setting or env var raises it), so the last 2 lines (chars) or 5 (bytes) are cut today: the save-states pointer, the fold line, SA-8..SA-10
- **Files:** `src/refmatrix/memory_index.py` (`MAX_LINE_CHARS = 200`, `CLASS_LINE_CHARS = 300`, the fold order)
- **Root cause:** the char budget is reached by lines, not entries: 143 entries at a median of 191 chars. The fold only removes project notes, and feedback is never folded, so once project notes are gone nothing shrinks the file; each new feedback memory pushes the tail further out. The cap belongs to the harness (25KB) and cannot be raised
- **Fix:** `MAX_LINE_CHARS` 200 → 150 (L366): the live index renders 22,695 chars; the parser's hook room uses the same constant, so the transition keeps every full hook. Test: `test_a_live_shaped_index_fits_the_load_limit_without_folding` (seen failing at `203867a7`: 28,743 chars, STILL OVER) and `test_the_first_render_at_a_lower_line_cap_keeps_every_full_hook`. Residual, the class: feedback never folds, so the index regrows past the limit (about 9 entries of headroom); a fold or consolidation of feedback is the user's later decision
- **Status:** recurring (Seen 3: bug-042, bug-045, bug-398 are one class, feedback never folds; 0900-r1-S2; Q143) — was: merged (`89078c41`); the 18 fixture tests sized for the 200 cap fixed `f3274aa7` (sizes from `MAX_LINE_CHARS`; `fix398-verify` 819 passed, bug-155's 2); ships with the next release (H1.c2's)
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

### bug-411 {#bug-411}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** fix-bsdpass-l369's SA-8 (2026-11-30): the packaged ch-bsd core's `#0a-open-findings` still reads as if every run re-checks the open OPEN.md rows, while bsd-pass 2.1.0 scopes an early look to its task (no range, no carried-over rows); the skill ch-bsd preloads wins today, the core's text misleads
- **Files:** `src/refmatrix/templates/agents/ch-bsd.md` (`#0a-open-findings`), its installed copy
- **Root cause:** the 1d fix changed the skill and its gate only; agent definitions were another builder's this release (L370)
- **Fix:** open: the core's `#0a` says an early look skips it (one line), with a version bump and VERSIONS row; owner: the next agent-definitions task (the lead assigns; an AC in that task's brief)
- **Status:** open
- **Tags:** agents, ch-bsd, docs, early-look
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-419 {#bug-419}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** build-267's AC-S1 re-measure on a copy of the live memory dir and catalog (2026-11-30): `impression_bsd_ledger_2026_11_25` is on disk but has no memory row in the store; the 26.7 render keeps a line for it rather than drop it
- **Files:** `~/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory/` (the impression file), the live store's memory partition
- **Root cause:** not known: the bridge never wrote the row (a skipped file not counted, or a refusal not seen); to be found from the bridge's last runs
- **Fix:** open: the lead, after the 0.90.x deploy: run the bridge on a copy, read its skip/refusal output; a re-bridge is a live write, announced and backed up
- **Status:** open
- **Tags:** memory-bridge, data
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard pending

### bug-420 {#bug-420}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** build-267's AC-S1 re-measure (2026-11-30): `reference_utilities_dir` is stored with memory type `curated` while its file's `metadata.type` is `reference`
- **Files:** the live store's memory row; `reference_utilities_dir.md`
- **Root cause:** not known: a stale row from before the file's type changed, or the bridge's type mapping; to be found
- **Fix:** open: the lead, with bug-419 (same probe on a copy)
- **Status:** open
- **Tags:** memory-bridge, data, mtype
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard pending

### bug-421 {#bug-421}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** build-267's open item (26.7 at `257fe8f6`, 2026-11-30): the CLI's in-process bridge (`cli.py:11546`, the daemon-down path) passes no `read_graph`, so an organised dir's index renders from the last snapshot with its dated note, not from the writer's graph (AC-B1 holds for the daemon path only)
- **Files:** `src/refmatrix/cli.py` (the in-process `ingest-gmd` bridge), after 29.5 `cli/`
- **Root cause:** the `cli.py` edit waits for 29.5's window (R9), like AC-B5's four CLI cases
- **Fix:** open: build-267 (`memory_index` owner, L370) with AC-B5 after 29.5 merges: the in-process bridge passes the graph read over its own store, plus a test through the CLI with the daemon down
- **Status:** open
- **Tags:** memory-index, cli, bridge
- **Prior:** `bsd-267-early-82fb6fd8#b1` / brief / check-gap
- **Seen:** 1 · family memory-session · guard pending: the CLI case

### bug-423 {#bug-423}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** D23's count at 29.5's merge (2026-11-30): after `src/refmatrix/cli.py` left the tree and the sync ran, the dev-tree store still holds 255 `code` entities on that path in partition 68 (`sessions-refmatrix`) and its `tracked_files` row there (and the `pysem:` row in partition 4); the sync purged only partition 4's 439
- **Files:** `src/refmatrix/sync.py` (`purge_path` on a deleted path), `src/refmatrix/store.py`
- **Root cause:** bug-098's writer-side partition race (fixed 0.77.1) left project rows in the sessions partition (2,658 code + 401 doc then); a deleted file's purge runs in the project partition only, so those rows never leave, and `rmx context` can still return symbols of a file that no longer exists
- **Fix:** open: a one-time cleanup of partition 68's project-tree rows (backed up, announced), or a purge that reaches every partition tracking the path; L371's `reingest --force` at 0.90.0's deploy is checked first for whether it clears them
- **Status:** open
- **Tags:** partition, purge, sessions, stale-rows
- **Prior:** `bug_registry#bug-098` / read / check-gap
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-424 {#bug-424}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 S3 ([[bsd-267-257fe8f6#s3]], 26.7 at `257fe8f6`): every save-state bridge and SessionStart catch-up in a marked dir holds the daemon's `_store_lock` for about 2.3-3 s while `graph_from_store` runs 1,384 queries on the writer
- **Files:** `src/refmatrix/daemon.py:5948`, `src/refmatrix/memory_index.py` (`graph_from_store`)
- **Root cause:** AC-B1 reads the graph on the writer; the read was never timed on the live catalog
- **Fix:** open: build-267, with 267-B1's cheap `graph_from_store` (partition-scoped `memory_edges`, subject leaves in one query)
- **Status:** open
- **Tags:** memory-index, lock, latency, 26.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-425 {#bug-425}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 M1 ([[bsd-267-257fe8f6#m1]]): the save-state result carries no index outcome; an index refusal or the "no daemon graph" note reaches an MCP caller only as server stderr
- **Files:** `src/refmatrix/handoff.py` (`_ss_update_index`, the result dict)
- **Root cause:** the index report goes to stderr (stdout is MCP's channel, bsd-bug-041 b-2) and the result was never given a field
- **Fix:** open: build-267: an `index` field in the save-state result (outcome, refusal reason)
- **Status:** open
- **Tags:** memory-index, save-state, mcp
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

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

### bug-427 {#bug-427}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 M3 ([[bsd-267-257fe8f6#m3]]): `memory_edges` is not partition-scoped, so `no_line` and `encoded_as` are keyed by memory name across every partition; nothing guards encoded-as; its `skipped` counts are discarded at `memory_index.py:1504`
- **Files:** `src/refmatrix/memory_index.py` (`memory_edges`, `graph_from_store`)
- **Root cause:** the edge read walks every partition's rel edges
- **Fix:** open: build-267, with 267-B1's partition-scoped `memory_edges`; the skipped count reported
- **Status:** open
- **Tags:** memory-index, partition, supersede
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-428 {#bug-428}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 M4 ([[bsd-267-257fe8f6#m4]]): `Reach.checked` is `len(disk)` by construction, so the test's `checked == len(collect)` kills only the empty-set mutant
- **Files:** `src/refmatrix/memory_index.py` (`check_reach`), `tests/test_memory_index.py`
- **Root cause:** the count is derived, not observed
- **Fix:** open: build-267: `checked` counts the memories a route was run for
- **Status:** open
- **Tags:** memory-index, tests
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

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

### bug-430 {#bug-430}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 M6 ([[bsd-267-257fe8f6#m6]]): `python -m refmatrix.memory_index --allow-shrink` exits 0 when the write refused; `render_memory_index_line` prints "regenerated (0 line(s))" above "index left untouched" (the 26.6 shape)
- **Files:** `src/refmatrix/memory_index.py` (`main`), `src/refmatrix/ingest_gmd.py` (`render_memory_index_line`)
- **Root cause:** the exit code and the report line read the call, not its outcome
- **Fix:** open: build-267: a refused write exits non-zero; the report prints the refusal only
- **Status:** open
- **Tags:** memory-index, exit-code
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-431 {#bug-431}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-0900's bug-417 confirm, S2 ([[bsd-0900-r1-e01aaa82#confirm-bug417-s2]]): the node-only exemption (a node-id lane run carries no repo guards) is enforced only by lane-verify 1.2.0's text and log line 2's label; nothing checks that verify evidence a summary cites comes from a file run
- **Files:** `scripts/lane-local.sh`, `scripts/lane-mini.sh`, `scripts/repo-guards.py`, the merge-side checks
- **Root cause:** the exemption was added for cost (593 s of guards per file run) with no consumer-side check
- **Fix:** open: fix-0900 or the next lane owner: a merge-side check that every cited verify log's line 2 reads "by scripts/repo-guards.py" with N > 0, or node-only only with a stated reason
- **Status:** open
- **Tags:** lanes, verify-set, repo-guards
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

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

### bug-433 {#bug-433}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 confirm MEH ([[bsd-267-257fe8f6#confirm-b2]]): `index.unnamed` in the save-state result is computed before `finalize_save_state`'s bridge, so when compose's index write was refused or failed and the bridge's later write lands, the line says "does not name" about an index that does name the save-state
- **Files:** `src/refmatrix/handoff.py` (`compose_save_state`, `finalize_save_state`)
- **Root cause:** the outcome is read once, before the second writer runs
- **Fix:** open: build-267: recompute `unnamed` after the bridge (fold if one line)
- **Status:** open
- **Tags:** memory-index, save-state
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-434 {#bug-434}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** 267-B4, re-rated SKETCHY by L381 ([[bsd-267-257fe8f6#confirm-b4]]): `test_save_state_is_bounded_when_the_daemon_cannot_answer` resumes the stopped daemon 20 s past the 3 s budget (`GATE_MARGIN_S = 20.0`), so a read that ignores the deadline and waits the 10 s default (mutant `8c633e3e`) passes all three cases
- **Files:** `tests/test_memory_index.py`
- **Root cause:** the discriminator was sized to the one named mutant (30 s)
- **Fix:** open: build-267: resume the daemon soon after the budget (or a test-sized default far above the gate); `8c633e3e` and `f7ff0041` seen failing
- **Status:** open
- **Tags:** memory-index, tests, deadline
- **Prior:** `bsd-pattern-test-sized-below-its-property#shape` / read / check-gap
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-435 {#bug-435}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** 267-B5, re-rated SKETCHY by L381 ([[bsd-267-257fe8f6#confirm-b5]]): nothing fails a refusal that `_write_organised` prints around `memory_index.REFUSALS`, so a new free-form remedy would pass
- **Files:** `src/refmatrix/memory_index.py` (`_write_organised`, `_refuse`), `tests/test_memory_index.py`
- **Root cause:** the table exists but nothing forces its use
- **Fix:** open: build-267: an `ast` census of `_write_organised` (every refusal through `_refuse`) with a planted must-fail
- **Status:** open
- **Tags:** memory-index, hints, census
- **Prior:** `bsd-pattern-hint-route-not-followed#class-fix-per-function` / read / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

### bug-437 {#bug-437}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** never-red cannot read an xfail reason held in a name: at the b2 merge it stopped with `reason=_COMPOSED_NO_COMMIT_MSG` (an `ast.Name`), the same at master and on fix-handoff-check (fix-bsdpass-l369's report, 2026-11-30)
- **Files:** `src/refmatrix/checks.py` (`builtin_never_red`)
- **Root cause:** the check reads only string-literal `reason=` arguments; a module constant is unreadable, so a strict xfail whose reason is a constant is judged as naming no row
- **Fix:** open: resolve a module-level `Name` to its string constant (or require literal reasons by a lint), with a planted case; a `src/` change, so RED and GREEN separate (L379); after fix-handoff-check merges (`checks.py` owner, L370)
- **Status:** open
- **Tags:** checks, never-red, ast
- **Prior:** `bug_registry#bug-412` / read / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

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
- **Files:** the deploy tree's git hooks; `~/.refmatrix/.refmatrix_ignore`; the gmd-lint check
- **Root cause:** the deploy tree is a checkout with the rules check's git hooks, and the global store's ignore pattern `refmatrix` matches the deploy tree's path, so every doc there reads as excluded
- **Fix:** open: the rules check skips the deploy tree (it is not a working tree), or its hooks are not installed there
- **Status:** open
- **Tags:** deploy, generated-config, lint
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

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

### bug-461 {#bug-461}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** The dev-tree store's `rmx reingest --force` (2026-11-30 15:27:39) was killed by the fleet script's 150-min timeout at 17:57:43 (rc=137, "Timeout: aborting command ``rmx'' with signal 9"); `rmx daemon status` still reads "derive[refmatrix]: ingest, semantic derived by code that has since CHANGED". The daemon (pid 16508) stayed up, no new FatalException
- **Files:** daemon ingest routes, `ingest.py` / `ingest_gmd.py` (unmeasured)
- **Root cause:** not measured; bug-252 measured the same store's forced reingest at 63 min with `--no-sessions`; this run had sessions on and a larger tree
- **Fix:** open: rerun with `--no-sessions` behind a backup and time each step, after 0.90.2 deploys
- **Status:** open
- **Tags:** reingest, latency, dev-tree
- **Prior:** `bug_registry#bug-252` / read / salience-miss
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-462 {#bug-462}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** At the 0.90.2 deploy, `git -C ~/refmatrix merge --ff-only 47119223` drew a PostToolUse `[rmx check]` gmd-lint failure on the release commit in `/Users/tholley/refmatrix`: "[ingest-scope] a linted GMD doc the store ingest excludes, by pattern `refmatrix` in /Users/tholley/.refmatrix/.refmatrix_ignore" for `.claude/PROJECT_PROFILE.md` and two `eval/spikes/*/README.md`; the same commit lints exit 0 in the dev tree; again at the 0.90.3 deploy (`ed83e448`)
- **Files:** the commit check's leg on HEAD, `tools/gmd/lint.py` ingest-scope rule
- **Root cause:** the deploy tree has no store of its own, so the lint resolves ingest scope against the global store's ignore file, whose `refmatrix` pattern excludes the whole deploy tree; the check runs on a fast-forward in a tree no one commits in
- **Fix:** open: skip the commit check in the deploy tree (it is never committed in), or judge ingest scope only where the tree has its own store
- **Status:** open
- **Tags:** checks, deploy-tree, lint, ingest-scope
- **Prior:** `bug_registry#bug-388` / read / salience-miss
- **Seen:** 2 · family generated-config · guard prose-only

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

### bug-464 {#bug-464}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** `scripts/ptest.sh --merge-gate` during a `--no-commit` merge fails `test_this_checkout_is_composed_and_current` (and, at fix-441, `test_repo_instruction_artifacts_match_their_render`): "this checkout's artifacts are not current — run `rmx install-hooks --apply`" (stale agent versions, compiled table out of sync); the same tests pass on the committed merge (`bcc06a55`: devtree 39 passed). At fix-441 the lead read the backgrounded pipeline's exit 0 (tee/tail) as the gate's and recorded "363 passed" in `15ae682e`'s message; the log's last line said FAILED
- **Files:** `tests/test_repo_hooks_in_sync.py` (`git clone --shared REPO` clones HEAD), `scripts/ptest.sh --merge-gate`
- **Root cause:** the devtree tests clone the committed HEAD but import the working tree's merged `src/`, so any merge that changes templates or the render compares pre-merge files against the merged render
- **Fix:** open: the merge gate runs those tests against the merge's tree (clone, then check out the index / `MERGE_HEAD` merge), or says they need a committed merge; the lead reads the gate's verdict line, never a pipeline's exit code
- **Status:** open
- **Tags:** merge-gate, devtree, test-isolation
- **Prior:** `feedback_review_clones_cannot_see_dev_tree_failures` / read / salience-miss
- **Seen:** 1 · family test-isolation · guard prose-only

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

### bug-466 {#bug-466}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** Row 1m's D11 replay (200 sampled subagent envelopes, 85% Bash): the limits step adds 73 ms mean per subagent call (75-147 ms), inside the spec's 60-120 ms band: installed, with a queue row to move the count into the shell prefilter
- **Files:** `src/refmatrix/instructions.py` (`fire`), the generated PreToolUse command
- **Root cause:** every subagent call now starts Python to be counted (the `agent_id` literal on the PreToolUse sidecar line)
- **Fix:** open: count in the shell prefilter, start Python only near a limit or for a unit (spec-1m D11)
- **Status:** open
- **Tags:** agents, limits, latency
- **Prior:** `task-1m-agent-run-limits#decisions` / read / check-gap
- **Seen:** 1 · family budget-latency · guard prose-only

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
| bug-082 | fixed (bsd-r1-remedy, unmerged) | - | ~0.76.1 |
| bug-083 | fixed (bsd-r1-remedy, unmerged) | - | ~0.76.1 |
| bug-084 | fixed (bsd-r1-remedy, unmerged) | - | ~0.76.1 |
| bug-090 | fixed (deployed 0.76.2) | `fbb7134` | 0.77.0 |
| bug-092 | fixed | - | ~0.76.1 |
| bug-093 | fixed (deployed 0.76.3); between-file yield + op-start log open | `88705fe` | 0.76.3 |
| bug-094 | fixed (r10 remedy, undeployed) | - | ~0.76.1 |
| bug-095 | fixed (r12 remedy 4fb5000, undeployed) | - | ~0.76.1 |
| bug-098 | fixed (0.77.1), repaired, confirmed | - | ~0.77.1 |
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
| bug-162 | fixed (2ade58b, deployed 0.80.2 `d624344`; hub plist Standard, rerank worker PRI 20, cliquedb scan-prompt 0.57 s no skip) | `d624344` | 0.80.3 |
| bug-163 | fixed (2ade58b, deployed 0.80.2 `d624344`; refmatrix hooks regenerated `70ae0b5`; other projects pending) | `d624344` | 0.80.3 |
| bug-168 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: recurring | `b0d5eabf` | 0.85.0 |
| bug-170 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: recurring | `b0d5eabf` | 0.85.0 |
| bug-171 | fixed (4643541; r3 e60033e: a process that fell back to a private worker re-adopts the hub once it answers, through the daemon's own re-probe `recall.reprobe_shared_client`, and the rebuild notice reaches stderr at WARNING) | - | ~0.80.2 |
| bug-172 | fixed (uncommitted in target repos) | - | ~0.80.2 |
| bug-173 | fixed (`d093f65`, branch task-3.7-verb-it-backlog; pending merge) | `d093f65` | 0.81.0 |
| bug-176 | fixed (branch fix-daemon-qos, deploy pending) | - | ~0.80.3 |
| bug-178 | fixed 76ec748 (merge of fix-bug178-bulk-write: eeda2a1 + r2 96873e3; ch-bsd r2 closed; released 0.81.1) | - | ~0.80.3 |
| bug-179 | fixed aea4098 (merge; branch fix 44c6196, upstream gmd efb514a after viascope 0b443ef69; released 0.81.2) | - | ~0.80.3 |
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
| bug-209 | **fixed** 2026-11-25 (I1.b1 merged `bf29ded2`: `--check` diffs every refmatrix-marked `.git/hooks/*` and fails on drift or an unknown marked hook; GREEN `2f392131`, fold `9c7394dd`) — was: recurring — seen again 2026-11-11 by ch-bsd bug-212 r1 #s-2: the 0.82.0 fleet re-install (driven from the hub registry) MISSED atlftpd and bdep/thiquet, which still run the pre-26.2 silent bodies (`[ -d … ]` gate, `>/dev/null 2>&1 \|\| true`); nothing could tell. 0.83.0 must land this (`--check` diffs every refmatrix-marked `.git/hooks/<name>`), find fleet repos by the installed hook marker rather than `rmx hub status`, and byte-compare after install | `bf29ded2` | 0.87.0 |
| bug-211 | fixed (0.82.0 release prep) | - | ~0.82.0 |
| bug-212 | fixed — merged to master `cc061f4` (2026-11-14), ships in 0.83.0: worktree hooks no longer crash; no in-process read-write open of a git-tracked catalog (store-level check in `_store_rw`, compact, migrate-to-duckdb aimed at dst, `verbs.local_write`; resource-keyed census with copy family); save-state promote/bridge failures are one verb error (CLI exit 1, MCP isError carrying the result); a bridge deferred behind a running ingest job is a typed `sync.deferred` warning; change-subject is store-first; init / partition drop refuse under a busy daemon; `timeout=10` on `sync.changed_since`. Rulings L72, L82, L95, L98, L102; ch-bsd r1-r7. Follow-up bug-232 | `cc061f4` | 0.83.0 |
| bug-214 | fixed on the checked-out branches (user decision 2026-11-13: untrack + ignore): cliquet `74bea2d` (gmd-conformance-sweep), atldb `e9a3289` (cycle_query_5.0), prep_prolific `88c683e` (gmd-conformance-sweep) — `.gitignore` gains `.refmatrix/`, `git rm -r --cached`, files kept on disk, 0 tracked after. Still tracked on unmerged branches until they merge: cliquet `main` + `fix-hooks-path`, atldb `fix-hooks-path`, prep_prolific `master` + `fix-hooks-path`. Not pushed (user pushes). History keeps the old blobs (STM rings, query/facts logs) | `74bea2d` | unreleased |
| bug-216 | fixed in code — merged to master `7aed8df` (2026-11-14), ships in 0.83.0; R4 ignore edit applied to the live store before the merge (backup `~/.refmatrix/backups/refmatrix_ignore.refmatrix.20261114-085623`); the forced `rmx reingest --force --no-sessions` (R4) runs after the 0.83.0 deploy; spec rev 2 R6-R8 included; bsd-216 r1-r6 + diff check; rulings L81, L86, L94, L97, L99, L101, L103 | `7aed8df` | 0.83.0 |
| bug-217 | fixed `0818327` (2026-11-13, user: gate must run clean): the 21.5 task branch (docs only) merged to master; `./scripts/lint-gmd.sh` exit 0, 0 errors | `0818327` | 0.83.0 |
| bug-225 | fixed — merged to master `3e37fb3` (2026-11-14), ships in 0.83.0 | `3e37fb3` | 0.83.0 |
| bug-227 | fixed — merged with bug-216 `7aed8df` (2026-11-14), ships in 0.83.0: memory_content, entity_links, linkage_evidence, pending_refs and fragments follow remap_a/remap_b (remap_a chained through fresh_b); shared fragment rows OR B's remapped bits; every id whose owner changed loses its Lance row in one batched delete per table and is re-queued; lance-unavailable is counted and loud on merge and purge | `7aed8df` | 0.83.0 |
| bug-228 | fixed: test-side replacement, confirm trials pass (T0.3 `#ac-3-1`); merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281) | `c42a2b04` | 0.85.0 |
| bug-229 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open | `b0d5eabf` | 0.85.0 |
| bug-230 | fixed — merged to master (2026-11-14): `assert_gate_ran_clean` requires exit 0; the sandbox allows only a provably read-only open of this checkout's `.refmatrix/.refmatrix_ignore` (a symlinked spec gets no allow; O_RDONLY with CREAT/TRUNC/EXCL denied). Dev tree 139 passed, no teardown violation. ch-bsd r1 MEH-only GO, M1/M2 fixed | - | ~0.83.0 |
| bug-231 | fixed: class-A replacement under HANG_GUARD_S, confirm trials pass after bug-269; merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281) | `c42a2b04` | 0.85.0 |
| bug-240 | fixed b11e5e5 (0.84.0, deployed 2026-11-15) | - | ~0.83.0 |
| bug-241 | fixed b11e5e5 (0.84.0). AC-6 recount 2026-11-15 after deploy + `rmx reingest --force --no-sessions` (`workflow/review-output/recount-0.84.0-refmatrix.log`): target_unresolved `claude` 234 → 0, `project-profile` 38 → 0; misbound 928 → 0; landed 2,685 → 4,187 of 4,232; stale 807 → 8. The 37 still unresolved are bug-251 | - | ~0.83.0 |
| bug-242 | fixed e7f1c8e; guard landed `dec72c34` (task 31.3) | `dec72c34` | 0.88.0 |
| bug-245 | fixed bba7313 (on master via b11e5e5; 0.84.0) | `bba7313` | 0.83.1 |
| bug-249 | fixed b11e5e5 (0.84.0; repo-scope lint test green in the 0.84.0 gate) | `2f533ef` | 0.83.1 |
| bug-253 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open | `b0d5eabf` | 0.85.0 |
| bug-254 | fixed a0c7560 (T0.1', 29.4 stage 1; ships in the next major release (0.N.0), full-suite gate) | - | ~0.85.0 |
| bug-257 | closed: duplicate of bug-221 (L136); built by 31.6 as bug-185 R10's rule | - | - |
| bug-267 | **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open → scheduled: T0.2 (29.4 stage 2) | `b0d5eabf` | 0.85.0 |
| bug-268 | fixed: `83125cc` (every reader; L178), merged `655fad9f`; remainder logged as bug-285. History: scheduled plan-31 31.5. Release A at `51bbdfb` fixed the phase read only (`phase_fields_checked`, `focus_graph_problem`, `stm_error` on the record); bsd-315 r1 S4: `Stm.snapshot_pre_prompt` (`stm.py:1344`), `_ingest_into_graph` (`:1451`, the focus hook: the corruption is sticky), `focus_graph` (`:1560`), `pin` (`:1566`) still raise on `[]`. red-315 (L178 RED, 2026-11-15) adds a sixth shape: a non-finite turn (`{"turn": Infinity}`, accepted by `json.loads`) passes `focus_graph_problem` and `phase_fields` raises `OverflowError: cannot convert float infinity to integer` (scan-prompt and both recall routes exit 1); kept in the fold. Fold (L178): `_load_graph` treats a wrong shape as corrupt for every reader | `83125cc` | 0.85.0 |
| bug-269 | fixed: `e8277d4` (L161) + the L177 fold; merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281) | `e8277d4` | 0.85.0 |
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
| bug-290 | fixed (merged `21728dac`) | `21728dac` | 0.85.0 |
| bug-292 | fixed: red-t04 `d40e6772` (census RED at `c073a9e3` naming both roots; after: 90 passed on lane-mini), merged to master | `d40e6772` | 0.85.0 |
| bug-293 | fixed | `b8ba605a` | 0.85.0 |
| bug-294 | fixed | `8a554e08` | 0.85.0 |
| bug-295 | fixed `a0f2c72c` | `a0f2c72c` | 0.87.0 |
| bug-296 | fixed `56c0a1b5` (the 9-guard set + `test_plan4_remedy_r2.py` on the mini: 394 passed, `bug296-verify.log`) | `56c0a1b5` | 0.85.0 |
| bug-299 | fixed `41b107fa` | `41b107fa` | 0.85.0 |
| bug-300 | fixed (merged `09175133`, 2026-11-24; GREEN `a5887fd8` + L209 fold `8cd15f00`; merged-master verify 968 passed) | `09175133` | 0.85.1 |
| bug-301 | fixed | - | ~0.85.0 |
| bug-302 | fixed | - | ~0.85.0 |
| bug-304 | fixed (29.4a fold `f639c6b2`, merged with 29.4a; bsd-294a confirm-lite CLEAN; single-condition tests `5c14d2b3`) | `f639c6b2` | 0.85.0 |
| bug-307 | fixed (C1 fold `8daaa0aa`, confirmed by bsd-cah confirm-lite; merged `641401c4`) | `8daaa0aa` | 0.85.0 |
| bug-308 | fixed (C1 fold `8daaa0aa`, confirmed by bsd-cah confirm-lite; merged `641401c4`) | `8daaa0aa` | 0.85.0 |
| bug-311 | fixed | - | ~0.85.0 |
| bug-318 | fixed `4ae4ecef` (parts 1-2) and `7514ba6d` (part 3, agents in flight) | `4ae4ecef` | 0.86.0 |
| bug-319 | fixed (template `ec537111`, H1.a, released 0.86.0; fleet rollout + Q71 done 2026-11-25, L246) | `ec537111` | 0.86.0 |
| bug-325 | fixed `e3b7c8c7` | `e3b7c8c7` | 0.87.0 |
| bug-329 | fixed | - | ~0.87.0 |
| bug-330 | fixed (pending H1.b merge) | `9af4fd77` | 0.87.0 |
| bug-331 | fixed (pending I1.b3 merge) | `a0a9b7ff` | 0.87.0 |
| bug-334 | fixed `a4419f5d` + `09470b8b` (I1.d, merge of `0cfa86d3`; L329, L335) | `a4419f5d` | 0.88.0 |
| bug-336 | fixed (pending verification: mdworker CPU under load) | - | ~0.87.0 |
| bug-341 | fixed | - | ~0.87.0 |
| bug-344 | fixed dec72c34 | `dec72c34` | 0.88.0 |
| bug-345 | fixed | `5fafde1b` | 0.87.0 |
| bug-348 | fixed `b645f260` (fix-348 `cb76ac4a`; L316, L317, L320) | `b645f260` | 0.88.0 |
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
| bug-412 | fixed `92356b76` (fix-handoff-check merged to master) | `92356b76` | 0.90.1 |
| bug-413 | fixed `f984c555` (H1.c3 merged to master: the AC-39 guard; the check already held) | `f984c555` | 0.90.2 |
| bug-414 | fixed `fec42525` (H1.c3 merged to master) | `fec42525` | 0.90.2 |
| bug-415 | fixed `24f81714` (H1.c3 merged to master) | `24f81714` | 0.90.2 |
| bug-416 | fixed | `110315d0` | 0.90.1 |
| bug-417 | fixed `72b259fa` (fix-guard-set merged to master) | `72b259fa` | 0.90.1 |
| bug-418 | fixed `ca6d02f7` (fix-handoff-check merged to master; the B3 fold) | `ca6d02f7` | 0.90.1 |
| bug-422 | closed: accepted | - | - |
| bug-436 | fixed (live step, no sha; evidence `workflow/review-output/mini-floor-436.log`) | `14b2412a` | 0.90.2 |
| bug-441 | fixed `35fb30bb` (fix-441, L409; lands in 0.90.2) | `35fb30bb` | 0.90.2 |
| bug-452 | fixed `437ed6bc` (green-1m, row 1m, 0.90.3) | `437ed6bc` | 0.90.3 |
| bug-456 | fixed `d9ecb747` (build-1l, row 1l, 0.90.3) | `d9ecb747` | 0.90.3 |
| bug-457 | fixed `d9ecb747` (build-1l, row 1l, 0.90.3) | `d9ecb747` | 0.90.3 |

## New rows {#new}

Append a new bug here as one row (the 11 columns below); the next `scripts/bug-registry-tidy.py` run moves it into the index and [[#details]]. {#new-body}

| ID | Symptom / error | File(s) | Root cause | Fix | Tags | Status | Seen | Family | Prior | Guard |
|----|----|----|----|----|----|----|----|----|----|----|
| bug-467 | red-240 and red-241 (2026-12-01) were dispatched from briefs with no `limits:` line: the hook enforced the class defaults (active_min 180, not the briefs' 90-minute box) and neither agent was told its limits | `src/refmatrix/agent_limits.py`, the brief-gate trigger, the SubagentStart entry | the brief skill's item 8 is only context at the Agent call; nothing checks that a brief carries the line, and nothing gives the agent its resolved limits | (2) only, as ruled (brief amendment 1, L418): `agent_limits.hold_reason`, called from `Step.begin` for a main-session `Agent` call, denies it when the brief its prompt names has no column-0 `limits:` line outside a fence, or cannot be read; the sidecar's PreToolUse line gains `workflow/agents/` beside `agent_id` (`instructions.LIMITS_LITERALS`) so the call reaches the step; branch `fix-467b`. Part (1) (telling the agent its limits) is not built here. The two dispatches were amended by hand | agent-limits, brief, subagent-start, l416 | fixed (`71dc8cdb`) | 1 | other | `none` / n/a / novel | `tests/test_agent_limits.py::test_the_leads_dispatch_is_held_until_its_brief_states_its_limits` |
| bug-468 | the process texts still say a bug fix's brief NAMES its tests and the agent writes them (the generated practice stance in CLAUDE.md: 'the brief names any test, the agent runs it once'; process-v2, dispatch-red-green, ch-builder), against L418 (the lead writes them) | `src/refmatrix/templates/practices/tdd/` (practice.md, skills/dispatch-red-green), `workflow/plans/process-v2.md`, the ch-builder definition | L418 (2026-12-01) amended L413/L414 after the texts were rendered | reword to 'the lead writes and commits any test on the fixer's branch; the fixer never writes or changes a test'; re-render with install-hooks | process, tdd, separation-of-duties, l418 | open | 1 | docs-process | `none` / n/a / novel | prose-only |
| bug-469 | merging master into a task clone trips `fixed-is-reachable` on bug-registry rows the merge brought in from master, not rows the branch wrote (red-240 at its L417 merge; green-241 named bug-062, 063, 067, 118, 183, 209, 330, 351), 2026-12-01 | the `fixed-is-reachable` check (`src/refmatrix/checks.py`) | the check judges every registry row the merge commit's diff touches against its first parent, so rows that came from master look new to the branch | judge only rows the branch's own commits change (diff against the merge base, or skip a merge's second-parent side); a planted case: a master-side row in a merge passes, a branch-side bad row fails | checks, merge, bug-registry | open | 2 | generated-config | `none` / n/a / novel | prose-only |
| bug-470 | `tests/test_instruction_dispatch.py::test_prefilter_starts_no_process[subagent-miss]` fails on master since 1m (0.90.3): `D2: a non-matching call started a process: 'rmx rules fire --event PreToolUse'` (found by fix-467, 2026-12-01; same E line at fd08230d) | `tests/test_instruction_dispatch.py` | task 1m D8 put the `agent_id` literal in the PreToolUse sidecar so every subagent call reaches the limits step; the AC-2 case still expected a subagent miss to start nothing; 0.90.3's change set did not run this file | the lead's test edit (L418, `5d8a69bf`): `subagent-miss` expects a start and no output; no `src/` change; lands with bug-467 on `fix-467b` | tests, prefilter, agent-limits | fixed (`71dc8cdb`) | 1 | test-isolation | `none` / n/a / novel | `test_prefilter_starts_no_process` |
| bug-471 | 24.0's hook-cost harness (green-240's runs, 2026-12-01) wrote into the user's LIVE state: 450 fixture rows in `~/.refmatrix/recall-events.jsonl` (session `0f8e7d6c`); this Claude process's session pointer `~/.refmatrix/by-pid/4576.json` (so `rmx save-state` wrote a 0-event `savestate_0f8e7d6c1111` into the memory dir and the store); and five `~/.claude/projects/-private-*hc-*/memory/` dirs, still created after the RMX_HOME fix (last 03:31) | `eval/hook_cost/harness.py` | the harness isolated the project store (REFMATRIX_ROOT) and, after its first run, RMX_HOME, but never HOME: the generated hooks' save-state and memory paths resolve under the real `~/.claude/projects`; RED's guard checked only the project and dev-tree stores | part fixed (RMX_HOME, `5ae44cea`); open: the harness runs with a throwaway HOME (models.sock and the rmx binary reached by absolute path), and a guard that a run leaves `~/.refmatrix` and `~/.claude/projects` unchanged. Cleaned by the lead (backups in `/Volumes/littlebig/refmatrix-backup-bug471-20261201-085514/`): the 450 rows removed, the pointer repaired, the bogus save-state deleted and forgotten, the five dirs moved | eval, hooks, live-store, isolation | open | 2 | test-isolation | `project-profile#corpus` / brief / check-gap | prose-only |

| bug-472 | `rmx memory get <name>` prints `Error: no memory matching '<name>'` and exits 0 (2026-12-01, after `rmx memory forget savestate_0f8e7d6c1111`) | the `memory get` command (`src/refmatrix/cli/`) | the not-found path prints an error but returns success | exit non-zero on no match (feedback_errors_fail_loudly_on_the_console) | cli, memory, exit-code | open | 1 | silent-failure | `none` / n/a / novel | prose-only |
