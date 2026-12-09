---
gmd: "0.1"
id: 6b-triage
title: "Row 6b's registry triage for 0.94.0 (tri-6b)"
tags: [triage, bug-registry, planning, 0-94-0]
metadata:
  node_type: report
  created: 2026-12-07
---

# Row 6b's registry triage {#root}

Produced by tri-6b at base `25c4bc76` (L521, L531) for the user's one approval. It places rows and changes none: the lead applies the table. Frozen input: **221 rows** with status `open`, `recurring` or `reopened` (the registry's details sections plus its unfolded New-rows table). The pre-pass script is `scripts/triage-prepass.py`, its output `workflow/review-output/triage-prepass.txt`. {#lead}

rel: implements -> [[plan-of-plans#queue]]
rel: depends-on -> [[ledger-rulings#rulings]]

## Counts by placement {#counts}

| placement | rows |
|---|---|
| fixed in 0.94.0 (fix groups, below) | 77 |
| fold into a scheduled owner | 37 |
| route (to a release or row 7's specs) | 89 |
| close with evidence | 4 |
| 0.99.x mop-up | 14 |
| unplaced | 0 |
| **total** | **221** |

**Withdraw pass (L577, 2026-12-07, [[6b-withdraw-pass#counts]]):** of 0.94.0's 86 fix-group items and the 14 mop-up rows, 46 withdrawn (35 and 11), 4 found fixed on master (208, 489, 512, 534), 50 kept; G2, G6, G10, G13, G15, G16, G19, G21 and G24b dissolve. {#withdraw-counts}

Routes by target (pre-pass, Q259-Q261, plus the residue's routes): ROUTE 0.95.0 4, ROUTE 0.97.0 3, ROUTE row 7 4, route 0.95.0 28, route 0.97.0 27, route 0.98.0 10, route row-7 13. {#route-counts}

## Method notes {#method}

- The pre-pass placed 108 rows by rule (1 `close fixed`, 73 routed by Family, 15 to row 7, 19 docs rows); 26 of those carry a `check-` flag. With the 113 `unplaced` rows the residue is 139 rows. Each got one read, from the registry's own details cell, and one POP and plan lookup per Family; no cited row was followed. {#m-prepass}
- The pre-pass's `close fixed` is deliberately narrow: a Fix cell that names a sha on master and nothing unfinished. Nine rows cite a sha in a cell that is still open (a RED, a part-fix, a rule); they went to the residue (`sha-cited`). {#m-sha}
- `close obsolete` found none: no row's every named repo path is gone (three rows name a test file that is gone beside a live one). {#m-obsolete}
- Q260's row-7 path list is in the output's second line (hooks.py, search_hooks.py, bus.py, init_agents.py, modctl.py, modgen.py, verbs_host.py, templates/agents, mod/, .claude/agents, .claude/hooks, and the tests of those). It over-routed bug-152 and bug-153 (the refine queue in bus.py is not the wake or the pane); they are placed in G16. {#m-row7}
- Rulings that overrode a Family route: bug-582 and bug-583 (L513: fixed in 0.94.0 with plan-33's orphans step; the script routed 0.97.0 and 0.99.0-docs). bug-236 sits in #bug-groups' PQL group but is routed 0.98.0 unread; the lead may pull it into G18. bug-396 (routed 0.95.0 by Family) is POP row 1's: window 1's count ends 2026-12-07. {#m-overrides}
- "Live consequence" (Q262) was judged from the row's own text and these facts: grep learning is off until 31.2 (so learned-row and rebuild rows have none live); the mini and local lanes' failing tests count as live because the 0.94.0 gate needs 0 failed outside strict xfails. {#m-consequence}

## Fix groups for 0.94.0 {#fix-groups}

Each group is at most 5 rows, one code area. Groups that share files are serialised under one owner (the owner map follows). The 2 plan-34 rows (555, 556) and plan-33's retention rows ride the release as their own plans (L508, L444). {#fg-lead}

| group | area | rows | what the fix is |
|---|---|---|---|
| G1 | reingest and sync CLI paths (cli/ + daemon sync ops) | 096, 203, 210, 226 (207 and the addendum's 250 withdrawn, [[6b-withdraw-pass#groups]]) | every sync and reingest path goes through the daemon writer, bounds and quarantines a failing batch, and exits non-zero on a failed step |
| ~~G2~~ | ~~CLI loud failures and env knobs~~ | ~~125, 188, 321~~ | dissolved: all three withdrawn ([[6b-withdraw-pass#groups]]) |
| G3 | save-state, bridge, memory link and .refmatrix safety | 261, 320, 343, 463, 354 (208 fixed `168be0db`; 354 from G19) | stage only this session's paths; one-line lint count; the bridge names the path and counts a vanished file; `.refmatrix/` carries its own `.gitignore`; `memory link` pins as `rmx link` does (354) |
| G4 | STM capture quality (stm.py, stm_capture.py) | 103, 104, 233 | agent-id tags on tool events; junk-ref gate; git milestone resolves `-C` and the real label |
| G5 | swallowed errors on read paths (daemon.py, helix.py) | 538, 603 | log and count a failed close; helix counts each swallowed OSError |
| ~~G6~~ | ~~memory index and telemetry loud failures~~ | ~~532, 533, 542, 545~~ | dissolved: all four withdrawn ([[6b-withdraw-pass#groups]]) |
| G8 | agent_limits.py; practices.py (493) | 488, 548, 493 (480 withdrawn, covered by 548; 493 from G10) | deny only a further lane start; accept `lane_runs=0` as none allowed and deny a bad limits line with its message; fold or allow-list the second supersedes mapper (493) |
| G9 | utilization watch (scripts/utilization.py, agent_ledger.py) | 397, 590 | a TaskStop or merged branch closes the launch; a slot is busy only for lane-local descendants |
| ~~G10~~ | ~~tests failing in the gates~~ | ~~189, 489, 490, 493, 512~~ | dissolved: 189 and 490 withdrawn; 489 and 512 fixed `90e07f84`; 493 to G8 ([[6b-withdraw-pass#groups]]) |
| G11a | checks.py: seen-failing and merge checks | 453, 454, 455, 469 (439 withdrawn, [[6b-withdraw-pass#groups]]) | a moved test is not an addition, error cell must be an error, accept mutant sha plus log, judge only the branch's own rows |
| G11b | checks.py: report text | 486, 596 (346 withdrawn; 446 withdrawn, covered by 0930-CF1; [[6b-withdraw-pass#groups]]) | list every unnamed test; exempt a finding's survivor line |
| G12 | merge tooling (scripts/merge-master.sh, scripts/ptest.py) | 402, 440 | merge-master fetches origin first (402 absorbs 602); the merge gate composes against the merge's index |
| ~~G13~~ | ~~compose, practices, instructions render~~ | ~~356, 438, 443, 444, 447~~ | dissolved: all five withdrawn ([[6b-withdraw-pass#groups]]) |
| G14 | SessionStart and hook failures seen live | 448, 592, 599 (492 to 0930-CF1; 593 withdrawn, [[6b-withdraw-pass#groups]]) | the deploy tree skips the rules check; the seed joins a running ingest; missing transcript before first read is not a failure |
| ~~G15~~ | ~~hub lifecycle~~ | ~~322, 339~~ | dissolved: 339 withdrawn; 322 to G24a ([[6b-withdraw-pass#groups]]) |
| ~~G16~~ | ~~refine queue~~ | ~~151, 152, 153, 154~~ | dissolved: all four withdrawn ([[6b-withdraw-pass#groups]]) |
| G18 | PQL strictness (query.py) | 234 (235, 238 withdrawn, [[6b-withdraw-pass#groups]]) | unresolved terms and unknown linkages surface |
| ~~G19~~ | ~~memory link and unlink~~ | ~~354, 355~~ | dissolved: 355 withdrawn; 354 to G3 ([[6b-withdraw-pass#groups]]) |
| G20 | global store and leak cleanup (live-store ops, each backed up, own go) | 449, 543, 582, 583, 585 | each a live-store step, announced, backed up, own go (L513, POP 6c): the leak rows, the 4 legacy rows, the orphan pagerank rows, the eval default and test texts, a remedy that fits a memory-only store |
| ~~G21~~ | ~~verb dial sites~~ | ~~485, 513~~ | dissolved: 513 withdrawn; 485 to G22 ([[6b-withdraw-pass#groups]]) |
| G22 | daemon watch flush, partition rename and verb dials (daemon.py, verbs.py) | 505, 508, 595, 485 (507 withdrawn; 485 from G21; [[6b-withdraw-pass#groups]]) | per-chunk catch with `N of M committed`; carry cross-chunk refs; decide wait-or-refuse for a rename of a bound partition; every dial of a `writes` verb passes `write=True`, with a structural check (485) |
| G23 | documents that mislead today | 371, 468 | mark or strike the named lines; reword the stance and re-render with `install-hooks` |

{#fg-table}

**Owner map (one owner per area, serialised inside it; after the withdraw pass, [[6b-withdraw-pass#groups]]).** O1 `cli/` and daemon sync ops: G1, G3. O2 `daemon.py`, `verbs.py`, `helix.py`: G22, G5. O3 `checks.py` and `scripts/`: G11a, G11b, G12, G9. O4 `agent_limits.py`, practices, generated config: G8, G14. O5 `stm*.py`: G4. O6 `query.py`: G18. O7 hub and bus: G24a. O8 live-store steps (lead's, backed up): G20, G25. O9 docs: G23. 29b's splits follow all of O1, O2 (L509). {#owners}

## Placement of each residue row {#residue}

| row | Family | placement | live consequence | why or owner |
|---|---|---|---|---|
| bug-055 | daemon-concurrency | FOLD 0.95.0 profiling pass | none live | plan-30/23 era measurement; a measurement harness must assert the serving daemon and run under a throwaway HOME first |
| bug-096 | silent-failure | FIX G1 | fleet reingest loops read failed passes as done (exit 0) | reingest and sync CLI paths (cli/ + daemon sync ops) |
| bug-099 | other | FOLD plan-23 23.1 R3 (0.95.0) | none live: the learn queue is off until 31.2 | plan-23; named owner |
| bug-100 | daemon-concurrency | ROUTE row 7 | none: not reproduced | row 7 context delivery (scan.py:517); scan-prompt's STM enrichment is what row 7 may retire |
| bug-103 | memory-session | FIX G4 | recurring 2026-12-01: teammates' tool calls land in the parent's STM | STM capture quality (stm.py, stm_capture.py) |
| bug-104 | memory-session | FIX G4 | junk concepts lead rmx focus | STM capture quality (stm.py, stm_capture.py) |
| bug-107 | graph-consistency | FOLD plan-31 31.2 (0.97.0) | none live: grep learning is off until 31.2 (plan-16 row) | plan-31 31.2; 350 shares purge_entity with 247 |
| bug-119 | silent-failure | ROUTE 0.97.0 | none live: rebuild-only, no corrupt line seen | 31.2/plan-22 facts.log replay |
| bug-121 | graph-consistency | ROUTE 0.97.0 | none live: rebuild-only, no corrupt line seen | 31.2/plan-22 facts.log replay |
| bug-123 | silent-failure | FOLD plan-18 18.3 R8 (0.95.0) | none live | plan-18; named owner |
| bug-124 | other | FOLD plan-30 (0.95.0) | none live: merges are rare recoveries; derived tables re-derive | plan-30 materialisation; plan-30 rebuilds derived tables; gate its merge on the parity test. Weak: lead to confirm |
| bug-125 | generated-config | FIX G2 | project root missed under a symlinked HOME (slot users) | CLI loud failures and env knobs |
| bug-136 | daemon-concurrency | FOLD plan-23 23.5 (0.95.0) | none live | plan-23; named owner; rider on 23.5 |
| bug-151 | other | FIX G16 | KeyError on refine accept | refine queue (bus.py refine_*, gmd_curator.py) |
| bug-152 | other | FIX G16 | an accepted candidate flips to rejected | refine queue (bus.py refine_*, gmd_curator.py) |
| bug-153 | daemon-concurrency | FIX G16 | accepted memory lands in a partition recall never reads | refine queue (bus.py refine_*, gmd_curator.py) |
| bug-154 | other | FIX G16 | every curator scan files duplicates | refine queue (bus.py refine_*, gmd_curator.py) |
| bug-188 | other | FIX G2 | a typo in a float knob kills the command at import | CLI loud failures and env knobs |
| bug-189 | test-isolation | FIX G10 | no test pins the cold-streak reset rule (its mutant S3) | tests failing in the gates (tests/, docs generator) |
| bug-203 | daemon-concurrency | FIX G1 | sync -i purges on the read-only replica | reingest and sync CLI paths (cli/ + daemon sync ops) |
| bug-207 | daemon-concurrency | FIX G1 | daemon spawned after in-process sync times out | reingest and sync CLI paths (cli/ + daemon sync ops) |
| bug-208 | memory-session | FIX G3 | a part-way write leaves a truncated save-state ranked newest | save-state, bridge and .refmatrix safety |
| bug-210 | silent-failure | FIX G1 | a deterministic failing path blocks every later sync batch | reingest and sync CLI paths (cli/ + daemon sync ops) |
| bug-220 | graph-consistency | FOLD plan-26 26.5 (0.98.0) | none live: the bridge always passes --as-memory | T2; named in #bug-groups |
| bug-223 | silent-failure | FOLD bug-218 spec (0.97.0) | none live | task-bug218; named owner |
| bug-226 | daemon-concurrency | FIX G1 | reingest prints a false probe warning, may target the wrong partition | reingest and sync CLI paths (cli/ + daemon sync ops) |
| bug-232 | generated-config | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-233 | memory-session | FIX G4 | wrong diffstat and label in STM digests (recurring) | STM capture quality (stm.py, stm_capture.py) |
| bug-234 | silent-failure | FIX G18 | typo'd PQL term answers empty with no message | PQL strictness (query.py, verbs.py matrix run) |
| bug-235 | generated-config | FIX G18 | MCP rmx_matrix run crashes on Count() | PQL strictness (query.py, verbs.py matrix run) |
| bug-238 | retrieval-ranking | FIX G18 | wrong answers (Count(foo) -> 3) | PQL strictness (query.py, verbs.py matrix run) |
| bug-247 | graph-consistency | FOLD plan-31 31.2 (0.97.0) | none live: grep learning is off until 31.2 (plan-16 row) | plan-31 31.2; 350 shares purge_entity with 247 |
| bug-261 | generated-config | FIX G3 | git add -A in a fleet repo can commit catalogs (atlftpd untracked, 3 repos lack the ignore line) | save-state, bridge and .refmatrix safety |
| bug-263 | other | FOLD row 1o / plan-33 (0.94.0) | 333: file grows under a persistent failure; others disk and noise | plan-33 steps (retention, telemetry, backups, launchd loops); retention and GC are plan-33's by L444, L450, L451 |
| bug-266 | other | ROUTE 0.97.0 | none live | 31.2 census; named and counted at 31.2; a merge changes entities |
| bug-281 | test-isolation | FOLD T0.9 (c) | none in the release gate (mini lane / no-rg only) | task-t0.9-test-isolation; ripgrep is installed on the mini since 2026-11-29: 281 may already be closeable |
| bug-282 | test-isolation | FOLD T0.9 (c) | none in the release gate (mini lane / no-rg only) | task-t0.9-test-isolation; ripgrep is installed on the mini since 2026-11-29: 281 may already be closeable |
| bug-286 | daemon-concurrency | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-289 | test-isolation | FOLD T0.9 (c) | none in the release gate (mini lane / no-rg only) | task-t0.9-test-isolation; ripgrep is installed on the mini since 2026-11-29: 281 may already be closeable |
| bug-291 | test-isolation | FOLD T1 tier layout | none live | POP row T1; T1 has no release in `#proposed-1-0`: the lead schedules it or these go to the mop-up |
| bug-305 | other | FOLD T1 tier layout | none live | POP row T1; T1 has no release in `#proposed-1-0`: the lead schedules it or these go to the mop-up |
| bug-320 | memory-session | FIX G3 | save-state --commit commits other agents' unfinished work | save-state, bridge and .refmatrix safety |
| bug-321 | silent-failure | FIX G2 | a PermissionError reads as 'daemon not running', exit 0 | CLI loud failures and env knobs |
| bug-322 | daemon-concurrency | FIX G15 | hub did not restart on the version handshake (0.85.0, 0.85.1, 0.86.0); a manual step per deploy | hub lifecycle (hub.py, tests/test_hub.py) |
| bug-327 | silent-failure | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-328 | test-isolation | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-333 | silent-failure | FOLD row 1o / plan-33 (0.94.0) | 333: file grows under a persistent failure; others disk and noise | plan-33 steps (retention, telemetry, backups, launchd loops); retention and GC are plan-33's by L444, L450, L451 |
| bug-339 | test-isolation | FIX G15 | flaky test_hub under load | hub lifecycle (hub.py, tests/test_hub.py) |
| bug-342 | memory-session | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-343 | silent-failure | FIX G3 | 11 standing warn lines per save, tokens | save-state, bridge and .refmatrix safety |
| bug-346 | docs-process | FIX G11b | 12 reports landed with no INDEX row (recurs without the check) | checks.py: report text and persisted-report checks |
| bug-350 | graph-consistency | FOLD plan-31 31.2 (0.97.0) | none live: grep learning is off until 31.2 (plan-16 row) | plan-31 31.2; 350 shares purge_entity with 247 |
| bug-354 | memory-session | FIX G19 | a hand memory link is lost on the memory's next edit | memory link and unlink (daemon op, CLI) |
| bug-355 | other | FIX G19 | a mirror edge cannot be hand-unlinked | memory link and unlink (daemon op, CLI) |
| bug-356 | other | FIX G13 | wrong checklist injected on sed -i | compose, practices, instructions render |
| bug-371 | docs-process | FIX G23 | withdrawn claims still stand in measurement files plan-28 cites | documents that mislead today |
| bug-373 | other | FOLD plan-31 31.6 (0.97.0) | none live | 31.6; report text; lint after 29.5 |
| bug-385 | other | FOLD plan-31 31.6 (0.97.0) | none live | 31.6; report text; lint after 29.5 |
| bug-390 | other | FOLD POP row 1 (window 1) | window 1's count ends 2026-12-07 | row 1; join script exists without the field; closes with the count |
| bug-395 | other | ROUTE row 7 | none live | row 7 specs (dispatcher/agents); 395: the dispatcher's where: store; 450: probe of the ch-builder definition after row 7's agent defs; 465: the mod sees agent spawns (24.6). Weak: lead to confirm |
| bug-397 | other | FIX G9 | watch shows 7 busy slots with no run | utilization watch (scripts/utilization.py, agent_ledger.py) |
| bug-399 | docs-process | FOLD POP row 3 (window 2) | none: strict xfail | row 3; the re-key is window 2's install |
| bug-402 | docs-process | FIX G12 | stale local master merged silently (seen twice) | merge tooling (scripts/merge-master.sh, scripts/ptest.py) |
| bug-426 | daemon-concurrency | ROUTE 0.95.0 | none live: bounded client, thread held per call | plan-23 bounded writes; lock-hold bounds need their own measurement (23.4) |
| bug-432 | test-isolation | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-438 | generated-config | FIX G13 | local pack skills compile and are not copied | compose, practices, instructions render |
| bug-439 | docs-process | FIX G11a | seen-failing flags defs inside strings | checks.py: seen-failing and merge checks |
| bug-440 | test-isolation | FIX G12 | the merge gate fails on any merge bumping a template | merge tooling (scripts/merge-master.sh, scripts/ptest.py) |
| bug-442 | silent-failure | FOLD plan-32 H1.d (0.98.0) | none: latent until a stack supplies | H1.d |
| bug-443 | other | FIX G13 | a plain citation refused with a wrong reason | compose, practices, instructions render |
| bug-444 | generated-config | FIX G13 | CLAUDE.md frontmatter corrupted, check reads current | compose, practices, instructions render |
| bug-446 | docs-process | FIX G11b | a missing builtin reads as a failure to fix, every commit | checks.py: report text and persisted-report checks |
| bug-447 | generated-config | FIX G13 | orphan agent copies stay in place | compose, practices, instructions render |
| bug-448 | generated-config | FIX G14 | recurring: the deploy's post-merge check fails gmd-lint | SessionStart and hook failures seen live |
| bug-449 | memory-session | FIX G20 | the global store's notice names a remedy that walks $HOME | global store and leak cleanup (live-store ops, each backed up, own go) |
| bug-450 | other | ROUTE row 7 | none live | row 7 specs (dispatcher/agents); 395: the dispatcher's where: store; 450: probe of the ch-builder definition after row 7's agent defs; 465: the mod sees agent spawns (24.6). Weak: lead to confirm |
| bug-453 | generated-config | FIX G11a | seen-failing flags moved tests on a test fold | checks.py: seen-failing and merge checks |
| bug-454 | test-isolation | FIX G11a | open BULLSHIT 0902-r1-B1: rule 7's check cannot fail for a test beside its AC | checks.py: seen-failing and merge checks |
| bug-455 | docs-process | FIX G11a | seen-failing says 'names no error' for a valid line | checks.py: seen-failing and merge checks |
| bug-458 | docs-process | CLOSE fixed 8982e089 | none | the rows it lists (424 to 435, 388) are no longer open; 437 moot; `8982e089` is on master |
| bug-463 | silent-failure | FIX G3 | memory bridge fails with no path on a vanished file | save-state, bridge and .refmatrix safety |
| bug-465 | other | ROUTE row 7 | none live | row 7 specs (dispatcher/agents); 395: the dispatcher's where: store; 450: probe of the ch-builder definition after row 7's agent defs; 465: the mod sees agent spawns (24.6). Weak: lead to confirm |
| bug-468 | docs-process | FIX G23 | CLAUDE.md's generated stance says the brief names the test; L418 says the lead writes it | documents that mislead today |
| bug-469 | generated-config | FIX G11a | merging master into a clone trips fixed-is-reachable | checks.py: seen-failing and merge checks |
| bug-471 | test-isolation | FOLD 0.95.0 profiling pass | none live | plan-30/23 era measurement; a measurement harness must assert the serving daemon and run under a throwaway HOME first |
| bug-480 | docs-process | FIX G8 | a bad limits line disables an agent's rules (57 dispatcher failures) | agent_limits.py |
| bug-483 | other | FOLD row 1o / plan-33 (0.94.0) | 333: file grows under a persistent failure; others disk and noise | plan-33 steps (retention, telemetry, backups, launchd loops); retention and GC are plan-33's by L444, L450, L451 |
| bug-484 | docs-process | FOLD row 29b (arch-295b) | none: a map nobody reads for edits | 29b spec; the split maps are 29b's tool input |
| bug-485 | daemon-concurrency | FIX G21 | a write verb's timeout answered 'busy' though it may land | verb dial sites (verbs.py, hub.py, R13 check) |
| bug-486 | docs-process | FIX G11b | the report names 5 tests at a time; three amends | checks.py: report text and persisted-report checks |
| bug-488 | other | FIX G8 | a runner cannot poll or kill its own run at the lane limit | agent_limits.py |
| bug-489 | test-isolation | FIX G10 | fails in the change-set run (4 unmarked tests) | tests failing in the gates (tests/, docs generator) |
| bug-490 | generated-config | FIX G10 | fails in the 0.90.4 change set | tests failing in the gates (tests/, docs generator) |
| bug-491 | other | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-492 | generated-config | FIX G14 | recurring: 70+42 hook failures each session start | SessionStart and hook failures seen live |
| bug-493 | test-isolation | FIX G10 | fails on master in a lane (second supersedes mapper) | tests failing in the gates (tests/, docs generator) |
| bug-494 | docs-process | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-496 | docs-process | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-501 | silent-failure | FOLD row 1o / plan-33 (0.94.0) | 333: file grows under a persistent failure; others disk and noise | plan-33 steps (retention, telemetry, backups, launchd loops); retention and GC are plan-33's by L444, L450, L451 |
| bug-505 | silent-failure | FIX G22 | a failing chunk loses earlier chunks' reports | daemon watch flush and partition rename (daemon.py) |
| bug-507 | test-isolation | FIX G22 | the flush test does not assert the 6 paths | daemon watch flush and partition rename (daemon.py) |
| bug-508 | graph-consistency | FIX G22 | refs crossing a chunk boundary lost | daemon watch flush and partition rename (daemon.py) |
| bug-509 | daemon-concurrency | ROUTE 0.95.0 | none live: bounded client, thread held per call | plan-23 bounded writes; lock-hold bounds need their own measurement (23.4) |
| bug-510 | daemon-concurrency | ROUTE 0.95.0 | none live: bounded client, thread held per call | plan-23 bounded writes; lock-hold bounds need their own measurement (23.4) |
| bug-511 | daemon-concurrency | ROUTE 0.95.0 | none live: bounded client, thread held per call | plan-23 bounded writes; lock-hold bounds need their own measurement (23.4) |
| bug-512 | generated-config | FIX G10 | 2 failed in a base run (231 vs 230 commands) | tests failing in the gates (tests/, docs generator) |
| bug-513 | generated-config | FIX G21 | the R13 check misses hub.rpc and module-constant bounds | verb dial sites (verbs.py, hub.py, R13 check) |
| bug-521 | memory-session | FOLD row 1o / plan-33 (0.94.0) | 333: file grows under a persistent failure; others disk and noise | plan-33 steps (retention, telemetry, backups, launchd loops); retention and GC are plan-33's by L444, L450, L451 |
| bug-522 | docs-process | FOLD row 1o / plan-33 (0.94.0) | 333: file grows under a persistent failure; others disk and noise | plan-33 steps (retention, telemetry, backups, launchd loops); retention and GC are plan-33's by L444, L450, L451 |
| bug-523 | other | FOLD row 1o / plan-33 (0.94.0) | 333: file grows under a persistent failure; others disk and noise | plan-33 steps (retention, telemetry, backups, launchd loops); retention and GC are plan-33's by L444, L450, L451 |
| bug-524 | daemon-concurrency | FOLD row 1o / plan-33 (0.94.0) | 333: file grows under a persistent failure; others disk and noise | plan-33 steps (retention, telemetry, backups, launchd loops); retention and GC are plan-33's by L444, L450, L451 |
| bug-527 | silent-failure | FOLD plan-17 17.2a (0.95.0) | none live | 17.2a; scheduler and graphify warm are 17.2a's (POP row 1q; its R9, D5, R11, L481) |
| bug-530 | silent-failure | FOLD plan-17 17.2a (0.95.0) | none live | 17.2a; scheduler and graphify warm are 17.2a's (POP row 1q; its R9, D5, R11, L481) |
| bug-531 | other | FOLD plan-17 17.2a (0.95.0) | none live | 17.2a; scheduler and graphify warm are 17.2a's (POP row 1q; its R9, D5, R11, L481) |
| bug-532 | memory-session | FIX G6 | duplicate stale-lesson line each save-state | memory index and telemetry loud failures |
| bug-533 | docs-process | FIX G6 | a failing check prints 'in sync' | memory index and telemetry loud failures |
| bug-534 | silent-failure | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-538 | silent-failure | FIX G5 | a failed snapshot close is said nowhere | swallowed errors on read paths (daemon.py, helix.py) |
| bug-540 | test-isolation | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-542 | silent-failure | FIX G6 | graph_from_store returns 0 ids with no message | memory index and telemetry loud failures |
| bug-543 | memory-session | FIX G20 | 4 legacy feedback rows beside their ids | global store and leak cleanup (live-store ops, each backed up, own go) |
| bug-545 | silent-failure | FIX G6 | telemetry written under a non-store root; 50 failing route commands | memory index and telemetry loud failures |
| bug-546 | test-isolation | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-547 | other | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-548 | other | FIX G8 | recurring: lane_runs=0 ran an agent with no limit | agent_limits.py |
| bug-554 | other | FOLD plan-17 17.2a (0.95.0) | none live | 17.2a; scheduler and graphify warm are 17.2a's (POP row 1q; its R9, D5, R11, L481) |
| bug-555 | memory-session | FOLD plan-34 34.1 (0.94.0) | live: a forget is undone at the next bridge run | plan-34 34.1; L508: rides this release, RED then GREEN |
| bug-556 | memory-session | FOLD plan-34 34.1 (0.94.0) | live: a forget is undone at the next bridge run | plan-34 34.1; L508: rides this release, RED then GREEN |
| bug-560 | generated-config | CLOSE fixed 89da36e2 | none | `.mcp.json` is gone from the tree and install.sh no longer names it (24.8 GREEN) |
| bug-573 | other | MOP 0.99.x | none live | 232 loud rare command; 286 daemonless only; 327/432/546 planted-case gaps, no live instance; 328/540 flake or machine, measure first; 342 copies agree today; 491/547/573 Claude Code platform behaviour, a practice not code (the lead may rule them closed); 494/496 lessons held as rules; 534 hook warning behind || true |
| bug-582 | graph-consistency | FIX G20 | 29,431 orphan pagerank rows (L513: 0.94.0) | global store and leak cleanup (live-store ops, each backed up, own go) |
| bug-583 | docs-process | FIX G20 | an eval default and test texts name a partition that exists in no store (L513: 0.94.0) | global store and leak cleanup (live-store ops, each backed up, own go) |
| bug-585 | memory-session | FIX G20 | 4,739 foreign learned rows in the global store | global store and leak cleanup (live-store ops, each backed up, own go) |
| bug-586 | daemon-concurrency | FOLD POP row 6c | code merged `2ed5f2d2`; the L3 row cleanup waits for 0.93.0's deploy | 6c; closes when the cleanup is done |
| bug-590 | other | FIX G9 | watch exits 3 every run after a TaskStop | utilization watch (scripts/utilization.py, agent_ledger.py) |
| bug-592 | other | FIX G14 | SessionStart guardrail seed fails when an ingest is active | SessionStart and hook failures seen live |
| bug-593 | silent-failure | FIX G14 | JSONDecodeError on the enqueue read during relaunch | SessionStart and hook failures seen live |
| bug-595 | daemon-concurrency | FIX G22 | a rename of a partition a job holds bound | daemon watch flush and partition rename (daemon.py) |
| bug-596 | docs-process | FIX G11b | a ch-bsd report cannot merge (its finding is the survivor line) | checks.py: report text and persisted-report checks |
| bug-599 | other | FIX G14 | a false failure row per fresh session | SessionStart and hook failures seen live |
| bug-602 | docs-process | CLOSE duplicate of bug-402 | none | same script, same stale-local-master cause; bump 402's Seen to 2 (recurring) |
| bug-603 | silent-failure | FIX G5 | helix drops OSErrors uncounted | swallowed errors on read paths (daemon.py, helix.py) |

{#residue-table}

## Rows placed by the pre-pass, with the lead's checks {#prepass-rows}

- **route 0.95.0:** bug-097, bug-182, bug-185, bug-194, bug-237, bug-243, bug-246, bug-306, bug-337, bug-396, bug-429, bug-445, bug-451, bug-459, bug-502, bug-503, bug-506, bug-515, bug-516, bug-517, bug-518, bug-519, bug-520, bug-525, bug-537, bug-552, bug-568, bug-589 {#pp-route-0950}
- **route 0.97.0:** bug-106, bug-120, bug-180, bug-186, bug-201, bug-213, bug-218, bug-219, bug-221, bug-248, bug-250, bug-251, bug-259, bug-260, bug-262, bug-265, bug-312, bug-313, bug-317, bug-372, bug-386, bug-423, bug-460, bug-504, bug-526, bug-529, bug-541 {#pp-route-0970}
- **route 0.98.0:** bug-075, bug-086, bug-102, bug-165, bug-167, bug-222, bug-236, bug-314, bug-315, bug-323 {#pp-route-0980}
- **route row-7:** bug-169, bug-324, bug-514, bug-536, bug-553, bug-558, bug-559, bug-575, bug-577, bug-578, bug-579, bug-580, bug-581 {#pp-route-row-7}
- **route 0.99.0-docs:**  {#pp-route-0990-docs}
- **close fixed (pre-pass):** bug-495 (`db820132`). {#pp-close}

## Closes with evidence {#closes}

- bug-495: `db820132` is on master (the links became plain paths, the commit amended).
- bug-458: `8982e089` is on master; the rows it names are no longer open.
- bug-560: `.mcp.json` is absent from the tree and `install.sh` no longer names it (24.8 GREEN `89da36e2`).
- bug-602: duplicate of bug-402 (same script, same cause); bug-402 keeps the row and its Seen becomes 2. {#closes-list}

## Unplaced rows {#unplaced}

None. Weak placements the lead should read: bug-124 (plan-30 fold), bug-395, bug-450, bug-465 (row 7), bug-291 and bug-305 (T1 has no release in `workflow/releases.md` `#proposed-1-0`), bug-491, bug-547 and bug-573 (platform behaviour; a ruling could close them). {#unplaced-body}

## Plan-task placement (L504) {#plan-tasks}

Every waiting row of [[plan-of-plans#plans]], one line each, from the POP and plan files only. "Release" cites `workflow/releases.md` `#proposed-1-0` where it already names the item; "fold row 7" is L504's first column; "retire" is a proposal for the user's approval. {#pt-lead}

| plan or task | placement | basis |
|---|---|---|
| plan-2 (riders) | #s-3 rides 23.5 (0.95.0); #s-2, #m-4 and the rerank-rate rider fold into row 7 with 25.1b | POP `#plans` row 2 |
| plan-7 | its own release: 0.98.0 (T0.6, T0.7 closing runs) | releases.md 0.98.0 |
| plan-8 | retire: tasks built, T0.5 met; deferral rows 43 and 44 stay with frozen 19.2 | POP row 8 ("closes in row 6b's triage") |
| plan-10 (10.5, 10.6, 10.4, 10.2) | fold row 7 (the per-prompt dedupe is context delivery) | POP row 10; needs 25.1b |
| plan-13 | 13.0 on the M lane during 6b (L513, L520); 13.1-13.5 on GO with row 7 (0.96.0 by L515) | L513, POP row 13 |
| plan-15 | closes with T0.7's clean full-suite run (0.98.0 with plan-7) | POP row 15 |
| plan-16 (16.1-16.6) | its own release after row 7: 0.97.0, after 31.2 (grep learning stays off until then). Not in releases.md: the lead confirms | POP row 16 |
| plan-17 (17.1-17.4, 17.2a) | its own release: 0.95.0 (23.4 first) | releases.md 0.95.0 |
| plan-18 (18.2, 18.3) | its own release: 0.95.0 (18.1's measurement re-taken first) | releases.md 0.95.0 |
| plan-19 | fold 19.0's remainder (bugs 100, 103, 104) into row 7's context delivery and G4; retire the frozen parts (19.2, 19.5's rest, 19.6's phasing, cache, Table C) unless row 7's measured candidates need them | POP row 19 |
| plan-20 | its own release: 0.98.0 (with the user's 50-pair review) | releases.md 0.98.0 |
| plan-21 | 21.2, 21.4 (the pull side) fold row 7 (L423's goal); 21.5 phase M 0.98.0; 21.6 (unblocked by 24.6) 0.98.0; 21.3 and 21.5 phase B stay frozen; 21.7 retire (no spec) | POP row 21; releases.md |
| plan-22 | its own release: 0.97.0 (the table's row; its review table says 0.96.0: the lead aligns the two) | releases.md |
| plan-23 | its own release: 0.95.0 (23.4's measurement first; 23.1, 23.3, 23.5 after) | releases.md |
| plan-25 | 25.2 and 25.3 its own release 0.98.0 (bug-165, bug-166); 25.1b folds into row 7 | POP row 25 |
| plan-26 (26.5, the R3 residual, 26.8, 26.9) | its own release: 0.98.0 (T2) | releases.md |
| plan-27 | its own release: 0.98.0 (after 26.8) | releases.md |
| plan-28 | its own release: 0.98.0 | releases.md |
| plan-29 (29.1, 29.2, 29.3, 29.4f, 29.6) | 29.2 and 29.3 in 0.97.0 (releases.md); 29.6 re-points citations once, after 29b, in 0.94.0's tail; 29.1 retire (writes tracks into registry rows; this triage replaces it); 29.4f not read, stays with plan-29's own list | POP row 29; releases.md |
| plan-30 | its own release: 0.95.0 (30.0-30.6 with G30) | releases.md |
| plan-31 | 31.2 and 31.6 in 0.97.0; 31.5's cut folds into row 7 (scan-prompt retires if a candidate beats it) | releases.md; plan-31 `#t5` |
| plan-32 | I1.g folds into row 7 (see Row 3); I1.f, I1.h, I1.i, H1.d-H1.g in 0.98.0 | releases.md |
| plan-33 | 0.94.0 (row 1o, resolved in this release); steps' own rows are in the table above | L504, L513 |
| plan-34 | 34.1, 34.2 in 0.94.0 (L508); slices 1b, 1c, 2b, 2c, 3 beside row 7 (0.96.0); 4, 7 in 0.97.0; 5, 6 in 0.98.0 | releases.md |
| plan-35 | 35.0, 35.3, 35.4 in 0.95.0; 35.5 later | POP row 35 |
| T0 suite-trust sweep (T0.2-T0.8, T0.9) | T0.6, T0.7 in 0.98.0 with plan-7; T0.9 (c) takes bugs 281, 282, 289; the rest not read here, stays | POP standalone; plan-29 `#fold-stages` |
| bug-185 bulk GMD ingest | 0.97.0 | releases.md |
| bug-218 reinforcement direction | 0.97.0 | releases.md |
| G22 (dq1) | 0.97.0, after plan-30 release C | releases.md |
| G30 | folded into 30.6 (0.95.0) | POP |
| G32 and the cross-partition `rel:` probe | 0.98.0 measurements | releases.md |
| agent-start context | fold row 7 (see Row 3) | L507 |
| linked read-only store | retire: subagents read through `scripts/rmx-master` and the read-only mod tools (PROJECT_PROFILE `#corpus`) | POP standalone |
{#pt-table}

## Row 3 (L507) {#row-3}

**Outcome: fold I1.g into row 7's specs; do not write a rebased GREEN brief.** RED `d1d33de8` tests the shell hook path (a gated Agent call whose pack is delivered); the mod now sees agent spawns (24.6) and row 7 specs mod-registered agents and the hook dispatcher, so a GREEN built on the shell path would be rebuilt by row 7. The open findings i1g-early-B1 (D4 oldest-first against risk 3) and i1g-early-G1 (AC-10 cannot see a recall failure that drops the gate) go with it: row 7's spec adopts AC-6b, AC-6c and AC-10 as written in `#early-look`, and both rows close on that spec's merge, not before. Window 2 (bug-441's commit-msg hook; bug-399's re-key) follows the agent-start spec, in 0.96.0. {#row-3-outcome}

## The stale points section (L506) {#queue-stale-outcome}

Each point checked against the tree and rulings: {#qs-lead}

| point | outcome |
|---|---|
| frozen tracks (T2 `3a4d430`, bug-218 `b2e2451`) | folded into 0.98.0 (T2) and 0.97.0 (bug-218): each merges on the lead's read when its task reaches the spec window |
| reingest window | folded into 0.98.0: one forced reingest per store after 31.6 (0.97.0) and 26.5 (0.98.0), in plan-27's windows |
| 31.2's D14 reading | folded into 31.2's RED (0.97.0) |
| T2 (26.5-26.9, plan-27) and bug-218 notes | folded: read at each RED in 0.98.0 and 0.97.0 |
| 26.5, 26.8, 26.9, 27.1, 27.3, 27.4 (review rows) | folded into 0.98.0 (T2, plan-27) |
| 25.3 (R8 hub degree) | folded into 25.3 (0.98.0) |
| 10.3 | obsolete: 10.3 is built inside I1.b (POP row 10); R4's premise needs 25.1b, which folds into row 7 |
| 21.2, 21.4 | folded into row 7: re-freeze the gold files after 29b's `store.py` split (`cli.py` has moved, 0.90.4) |
| bug-185 | folded into 0.97.0's RED |
| 23.1, 23.3, 23.5 | folded into 0.95.0 (plan-23), reconciled at RED |
| bug-218, G22 (fleet from the known roster; AC-5; adjacency edits) | folded into 0.97.0 |
| G30 | done: the reingest and recount are on master (`4c6a0c6`) |
| 22.6 R4 (in 31.2) | folded into 31.2's RED (0.97.0) |
| specs with an AST pin on `cli.py` or `store.py` | `cli.py` done at 29.5 (0.90.4); `store.py` folded into 29b's import-direction guards |
{#qs-table}

**The quiet-window table (`#queue-quiet`):** obsolete for 29.5 (shipped in 0.90.4, no window holds). Its one remaining rule, the four modules quiet during a split, is 29b's (L509): the split runs alone after 6b's fixes merge. The groups' rows that name `daemon.py`, `verbs.py` and `ingest.py` (G1, G5, G19, G21, G22) merge before 29b starts. {#qq-outcome}

## Addendum: the POP items the frozen list did not hold (the lead, 2026-12-07) {#addendum}

The triage froze the registry; these are the POP's other 0.94.0 items (the user, 2026-12-07:
"other items to triage with 0.94.0 in the pop", "stale points", "and plans"), each placed once. {#add-lead}

| item | placement |
|---|---|
| 27.6 (the stale points' 26.8 row) | folded with 26.8 into 0.98.0 (plan-27), reconciled at RED; every other stale point is in [[#qs-table]] |
| L513's two stray partitions = the leak audit's L6 (`cat-herder` in atlftpd, `global` in thiquet, the three empty session registrations, prep_prolific's merge) | **G25**, below |
| row 6c's rest: L4 in project stores (refmatrix 138, atldb 99, viascope 3), L5 outside refmatrix (viascope 77,372 under id 3, cliquedb 8,865 under 39) | **G25**; L5 runs as plan-33's orphans step (with bug-582 in G20) |
| rows opened after the freeze: bug-604 (with M6), bug-608, bug-612 (hub and bus side) | **G24a** (L533); bug-609 moved to 33.2 (L535) |
| bug-610, bug-611 (the mod's `wake.ts`) | **G24b** (L533) |
| bug-605, bug-606 | 0.93.0 (L533, pulled in) |
| bug-607 (24.0's AFTER run) | the lead, at 0.93.0's deploy (L533) |
| bug-613 | fixed `95e9c42b` |
| 0930-CF1, the class fix of PATTERN generated-config-ahead-of-runtime (L525 Q248) | **its own class-fix task in 0.94.0** (RED and GREEN apart); bug-492 folds into it, so G14 keeps 448, 592, 593, 599 |
| window 1's exit (POP row 1, L351): the 7-day count ran 2026-12-07 (19 approved asks, 0 declined, 1 unjoined; `workflow/review-output/stats/window1/asks-2026-12-07.txt`) | the lead judges each of the 19, and the promotion to `deny` goes to the user with this table's approval; bug-396 and bug-390 go with it |
| the 1m limits review (task 1m's 7-day bands) | due after 2026-12-07 23:55 (`scripts/stats-limits-review.py review`); its keep / raise / lower list goes to the user with this table's approval |
| plan-33 (row 1o, "resolved in this release") | the plan is still `drafting`: the lead finishes it and puts it to the user, then 33.1's spec (ch-architect) before 0.94.0's build; its retention rows and the orphans step ride its steps |
| plan-35 | as [[#plan-tasks]] (35.0, 35.3, 35.4 in 0.95.0); the POP gains its missing `#plans` row |
| row 6c's L3 cleanup | 0.93.0's deploy, a live step (unchanged) |
| the POP's held ideas (L536, Q282) | branch-aware lint into 35.0; bug-248 into 33.1; **bug-250 into G1** (its sixth row); inline term introspection into row 7's context-delivery specs; the GMD-edit node check dropped (35.0's D4); pre-split bitmaps stay plan-30's deferred item |
{#add-table}

| group | area | rows | what the fix is |
|---|---|---|---|
| G24a | the bus and hub after 6d (`bus.py`, `hub.py`) | 608, 322 (604, 612 withdrawn; 322 from G15; [[6b-withdraw-pass#groups]]) | the CLI's `bus pub` stamps its origin; measure the hub handshake at a deploy, then fix (322) |
| ~~G24b~~ | ~~the mod's wake (`mod/src/wake.ts`)~~ | ~~610, 611~~ | dissolved: both withdrawn ([[6b-withdraw-pass#groups]]) |
| G25 | fleet leak cleanup (row 6c's L4-L6; live-store steps, each backed up, own go) | the audit's L4 (project stores), L5 (viascope, cliquedb), L6 | L4: forget the listed rows by name per store; L5: plan-33's orphans step per store; L6: `rmx partition drop` of the strays and the three empty session registrations, prep_prolific's merge or keep |
{#add-groups}

## Open items for the lead {#open-items}

- The two plan-34 rows ride 0.94.0 as their own plan; plan-33's retention rows (333, 483, 521-524, 263, 501) ride as plan-33's steps.
- G20 and the live-store parts of G3 (bug-261's three repos, which are the user's) need the lead's go and a backup each.
- bug-236 and bug-396: see `#m-overrides`.
- T1 has no release; bugs 291 and 305 depend on it.
{#open-list}

## Re-sort under L599 (2026-12-08) {#resort-l599}

L599 (the user): a bug is fixed at its second sighting, at that moment; a few kinds at the first
(a failure on a memory path, a live store's integrity, a gate that cannot fail, security or a
cross-project leak); a row seen once waits, and is withdrawn after two releases unseen. Of the
40 rows left in 0.94.0's 15 fix groups after L577, 11 were seen twice or more (bug-104's second
sighting was recorded today); 26 stay, 14 wait for a second sighting, and G12 and G18 dissolve.
G25 holds the leak audit's live steps (row 6c, the user's ask) and stays. {#resort-lead}

rel: derives-from -> [[ledger-rulings#rulings]] {row="L599"}

| group | stays (why) | waits for a second sighting |
|---|---|---|
| G1 | 096 (memory step failed, exit 0) | 203 (unreproduced), 210, 226 |
| G3 | 261 (store files open to commit in fleet repos: leak), 354 (a memory link lost silently) | 320, 343, 463 (loud) |
| G4 | 103, 233 (seen 2), 104 (seen 2 today); all three seen again 2026-12-08, so fixed now: fix-g4 dispatched (clone `/Volumes/littlebig/refmatrix-fix-g4`, brief `edf87cf5`) | |
| G5 | 538, 603 (swallowed errors on memory read paths) | |
| G8 | 548 (seen 2), 493 (a red guard test, rule 8); 488 fixed (row lc) | |
| G9 | 397 (seen 2) | 590 |
| G11a | 469 (seen 3, recurring), 454 (a gate that cannot fail; OPEN 0902-r1-B1) | 453, 455, 685 (seen-failing reads a changed summary whole, L602; folded: same function) |
| G11b | 596 (seen 2) | 486 |
| G12 | (dissolves) | 402, 440 |
| G14 | 448, 592, 599 (seen 2-3) | |
| G18 | (dissolves; the query surface goes to exploration gx) | 234 |
| G20 | 449, 585 (leaks), 543, 582 (live store integrity), 583 (L513) | |
| G23 | 371, 468 (misleading docs: fixed before the release) | |
| G24a | 322 (seen 3) | 608 |
| G25 | the leak audit's L4-L6 live steps (row 6c) | |

{#resort-table}
