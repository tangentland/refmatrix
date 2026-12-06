---
gmd: "0.1"
id: plan-of-plans
title: "Plan of Plans"
tags: [planning]
metadata:
  node_type: index
---

# Plan of Plans — current state and the queue to mod start {#root}

**The single source of truth for what is next and for the state of every live plan** (the user,
2026-11-15: "the source of truth must be the POP"; [[orchestration#pop-truth]]). Every commit
that changes state updates this file in the same commit. A plan or task file's
`metadata.status` **follows** the row here: where the two differ, this file is right and the
file is corrected ([[#pending-bookkeeping]]). This file holds **current state only**. A finished
plan, task, ruling, decision or question is appended whole to [[pop-finished]] and deleted here
or from its ledger ([[#ledgers]]) in the same commit. `@ch-gap-master` keeps this current.

**Ledgers, each in its own file** (2026-11-26): rulings `L<n>` →
[[ledger-rulings]] (`workflow/ledgers/rulings.md`); plan decisions `plan-N D<n>` →
[[ledger-decisions]] (`workflow/ledgers/decisions.md`); questions to the user `Q<n>` →
[[ledger-questions]] (`workflow/ledgers/questions.md`). Finished rows: [[pop-finished]]. Open
ch-bsd findings: [[bsd-open-findings]] (`workflow/bullshit/OPEN.md`). Releases:
[[release-plan]] (`workflow/releases.md`). {#ledger-links}

rel: depends-on -> [[ledger-rulings]]
rel: depends-on -> [[ledger-decisions]]
rel: depends-on -> [[ledger-questions]]
rel: depends-on -> [[release-plan]]

**How rows cite evidence.** A sha in code is a commit on `master`. `L<n>` up to L124 is a row of
[[plan-review-2026-11-13#lead]]; L125 on is a row of [[ledger-rulings]]. `D-Q1` to `D-Q7` are the
user's decisions in [[plan-review-2026-11-13#decisions]]. Answered questions are in
[[pop-finished]]. Review documents are evidence; none of them holds state this file lacks.
{#evidence}

## Queue to mod start {#queue}

**The queue as cut by L355 (the user, 2026-11-29: "yes on all four").** This list governs; a row below that is not in it is post-mod (re-evaluated against the mod at row 18) and its cells are history. At most 3 rows in flight, release work excluded (L352). One process path (L355 (c), ORCHESTRATION `#task`). {#queue-l355}

Group A runs 1-3 in order; 4 runs in group B beside 2-3 when their files do not meet (`cli.py` is 29.5's alone); 5 is P lane and may run beside anything. The table below holds one line per item: its state, the release it clears in (`release`, L399; ✓ = deployed), its agent and clone while in flight, its merge sha when merged; the rest is in commit messages and summaries (L358). {#queue-l355-list}

One ordered list. It is the freeze line's work ([[#freeze]]) in the order the user approved on
2026-11-14 (L104, L106), as amended by L117 (plan-30 after plan-29), L118 (29.4's runner first),
Q28 = a, L128 and L129 (Q32-Q36 = a), and L226 (Q60 = a: the accepted plan-32 re-triage,
[[plan-32-retriage-2026-11-24#rows]], is the queue). Nothing outside this list is built before the mod
([[#freeze-rule]]). {#queue-lead}

**Lanes.** {#lanes}

- **T, the test lane.** Builds. RED and GREEN are written in parallel littlebig clones; their
  verify runs queue, one test process at a time on this machine. A major release (`0.N.0`)
  gates on one full suite on merged `master`; since process v2 every release does, with ch-bsd
  over the release range and the flow report, then the user's go / no-go ([[process-v2]], L386-L388;
  [[orchestration#release]]).
- **P, the planning lane.** Specs, spec reviews, bookkeeping. It runs no tests and never waits
  on T.
- **M, the measurement lane.** Read-only runs on copies and review rounds; no `src/`. One at a
  time beside T.
- **Tracks.** At most two tracks build at once, plus one lane
  ([[plan-review-2026-11-13#p5]]). 29.5 is the exception: it runs alone. While the mini is away,
  up to four build at once on the six local slots (L277).

**Groups (L285; the user, 2026-11-26: "break the queue into two isolated groups"; work queue and
its slots).** The rows below are in two groups that run independently. Each group has its own
agents and clones and its own three lane slots (`scripts/lane-groups.conf`). Neither group waits
on the other except at the points named here. The `group` column gives each row's group. {#groups}

- **Group A, the instruction chain** (slots rmxtest1-3): B1, I1 with I1.b-I1.i and I1.v, and H1
  with H1.b-H1.g. Its order is its own rows' order.
- **Group B, everything else to mod start** (slots rmxtest4-6): U1, the bug rows, P1, T0.9, A1,
  W1, E1, T1, rows 4-16 (29.4 stage 5, plan-31, 29.1, 29.5, 29.3/29.2, 31.2, plan-30, T2, the hook
  items, T4, T3, 21.5 phase M, the plan-24 revision), and M2-M10. Its order is its own rows'
  order.
- **Where they meet:**
  - Rows 17 (mod start) and 18 need both groups done.
  - **29.5** splits the giant modules, so no group-A branch is open across its window. It runs
    when A is between tasks ([[#queue-quiet]]).
  - T0.9 (b)'s lane text lands in group A's `lane-verify` skill.
  - **25.3's STM half** (group B) reads `shell_calls.calls`, so it is built after group A's
    I1.c fold merges (L301). **I1.h** (group A) lowers `MEMORY.md`'s cap with the allowance
    that 26.7 (group B) builds (Q112 = a).
  - Both groups merge into one `master` and one release train ([[release-plan]]). A release gates
    on everything merged, and its full suite runs outside both groups ([[orchestration#full-suite]]).
- **Agents:** a clone belongs to one group, registered in `scripts/lane-groups.conf` when it is
  dispatched. Every agent follows [[agent-operating-rules]].

{#groups-body}

| # | item | state | release | refs |
|---|---|---|---|---|
| 1 | **Window 1, ask mode** (I1.c's 15 denies as `ask`) | **installed** on 0.89.1 (`7c45d897`), carried into 0.90.1; 7-day count to 2026-12-07 (L351); the replay becomes a table test at the first over-block batch (L368); open: S1 / bug-396, S4 / bug-390 before day 7 | post-mod (bug-390, bug-396 did not land in 0.90.2 or 0.90.3); clears after the 7-day count, 2026-12-07 | L351, L360, L368 |
| 1f | **Feedback class map** (L375): feedback memories rendered one line per class, like ch-bsd impressions, through `CLASS_MAP_REL`; a check fails on an unclassified feedback memory | **pulled in (L437); spec and RED approved** (task 26.10, arch-1f `26452aee`, red-2610 `7ccf63db`, L440-L442); **26.10 merged** (GREEN green-2610 `f0b89c34`: final run 218 passed, 1 failed = bug-493; mutants m1-m6 and m3b killed; L445; bug-497 to 0904-CF1); ADR 0007 `#amend-13` merged (arch-1f-adr `0e12eafd`); then 26.7's live marker (L373), never before 1f merges (267-S1); also closes bug-398's class (feedback never folds; from archived row 1b, L398); **D6 steps 1-2 done** (draft-2610 `4a0bc7a2`: 12 classes over 129; copies: flat 23,088 chars, marked 23,895, `--check` 0; bug-542..544); **D6 step 4 live** 2026-12-04 (L475: map written, MEMORY.md 23,088 chars, `--check` 0, Q193's line in MEMORY-RULES.md; bug-535, bug-544 fixed); **marker placed** 2026-12-04 (L373; check on a copy draft-2610 `6ec53ed3`; backup `refmatrix-backup-memdir-marker-20261204-0903`; live: MEMORY.md 23,906 chars, `--check` 0 with ranking over 136 successors, `--check-reach` ok 333/0 missing; this session's save-state moved into `savestates/`); **26.10 done**; the other top-level files move with `rmx memory organise` (26.8) | the release after 0.90.4 | L373, L375, L377, L379, L437 |
| 1p | **0904-CF1: a hook-path report reaches a surface** (the class fix of [[2026-12-01-pattern-scan-hook-stderr-not-a-surface]]; bug-497 and bug-528 folded in, L445, L458) | **spec approved** ([[task-cf1-hook-report-surface]], arch-cf1 `6e0ad523`; L458: Q205-Q207 = a); **RED done** (red-cf1 `a090d0e7`: R1-R6 seen failing, R2 a guard; spec issues ruled L460); **merged** (green-cf1 `db239847`, final run `green-cf1-run3` at `6e710239`: R1-R6 pass, 1 failed = bug-493 as at master; mutants M1-M6 killed; noise run on a live-snapshot copy: 0 scan lines; bugs 497, 528 fixed); ADR 0007 `#amend-14` (arch-cf1 `e4bfb116`) merged after it; **release pass done** ([[bsd-0910-fb4ae5f9]]: DIRTY, 0910-B1 holds the release; S3-S5 docs fixed before the cut; S1, S2, M1, M2 = bug-534..537); **go after B1** (L467): B1's RED done (red-0910b1 `1bc6b2b4`: 2 tests seen failing for B1's reason, the census over `INPROC_OPS` with a planted case); **B1 fixed and merged** (green-0910b1 `6cf3ce92`: `private=True` in `_op_snapshot_read`; RED's two files 85 passed; a private open 6.7 ms median; bug-538 opened, a silent close); S3-S5 text fixed (`3d098951`); **cut 0.91.0** (step 1b: 5 closed, 17 open); **full suite done** (full-0910 at `e6626eeb`: 18 failed, 7,185 passed, 1:44:31; 0.90.1's 8 failures all pass; 5 known at master, 3 with registry rows, 10 new: triage running); **go** (L472: none is a `src/` regression; bug-539, bug-540); **0.91.0 deployed** 2026-12-03 (tag `v0.91.0` = `e6626eeb`; deploy tree `74c01340`; L452's full backup `/Volumes/littlebig/refmatrix-backup-mod-20261203-1751`, 80,750 files, 12 GB; fleet of 8 and the hub on 0.91.0; hooks applied in 7 repos; no new FatalException; live: `rmx verb run rmx_memory_recall` through `rmxd-http.sock` 1.3 s); `/mcp` reconnected; bug-539 fixed (fix-539 `4ec400e0`, 231 passed); 26.10's live steps done (row 1f); holds the release pass (L456) | the release after 0.90.4 (holds it, L429) | L429, L445, L456, L458 |
| 1q | **Nightly code-graph refresh from the hub** (L457, L481; a slice of [[task-17.2-hub-nightly-tick]]; bug-526, bug-527) | **spec approved** ([[task-17.2a-hub-tldr-refresh]], arch-1q `d17d9ccb`; L459), Q210 = a (L461), **revised** (arch-1q `0c288d40`: `tldr warm` only; a call-graph-only ingest op `ingest_call_graph_start`, so `daemon.py` joins the files; R13); Q211 answered (L463: tldr); **needs a revision for L481**: one source per store (tldr or graphify, recorded per store), the nightly refreshes the chosen one, ingest drops the additive graphify layer; a store with no choice is skipped and named (L482); `rmx graphify-warm` fails on graphify 0.7.16 (bug-554); manual refresh measured (54 min: warm 8, semantic 13, ingest 33); RED and GREEN after CF1 | the release after the next one | L457, Q204, L481 |
| 1r | **Move the code graph to tldr-code** (L461, L463, L465; bug-526): the patched llm-tldr 1.5.2 is live meanwhile (`scripts/patch-tldr.py`, applied and verified; upstream archived, fix on `tangentland/llm-tldr`); tldr-code measured best (6,836 edges, cross-module 1,932, method edges) | **next, after the release:** an adapter from `tldr calls` JSON to `_ingest_tldr`'s edges, a pinned install, 17.2a's step revised to `tldr calls` | the release after the next one | L461, L463-L465 |
| 1s | **Read and replace a GMD section by its anchor** (L466): one verb, `<doc-id>#<anchor>`, CLI + MCP twins | **spec approved** (L468, arch-1s `b2eaad52`); RED and GREEN when a slot frees after the release work | a release after the next one | L466 |
| 1t | **rmx on mem0's eval** (L469, Q214; **parked by L470**, Q215: different problems) | **parked:** mem0's judged score measures chat memory, not rmx's job; the eval is `github.com/mem0ai/memory-benchmarks` (LOCOMO, LongMemEval, BEAM), kept for a later look; rmx is measured by MemAware and the agent-pull baseline | none | L469, L470 |
| 1u | **Recall truncation names what it dropped** (L471, R3): the `+M more` trailer lists the dropped ids before its command; focus context and the index fold name theirs | **ruled, not started:** a change, one agent | the release after the next one | L471 |
| 1v | **Commit-stamped memories** (L471, R1): HEAD stored at write; a hit says how many commits since touched the files it mentions; `history rewritten` when the sha is gone; silent under a floor; only in its own project | **ruled, not started:** a feature, spec first | a release after the next one | L471 |
| 1w | **Constraints never pruned from recall** (L471, R4): feedback and guardrail hits kept at any budget; the overrun said in the header, bounded under the 10,000-char hook cap | **ruled, not started:** measure how often one is pruned today, then a spec | a release after the next one | L471 |
| 1x | **Fail-closed redaction** (L471, R2): secrets scrubbed on the STM capture and memory write paths before any write; unscannable input aborts the write; no bypass flag | **ruled, not started:** a feature, spec first | a release after the next one | L471 |
| 1y | **Compact relational context** (L478): a subgraph as labeled sparse rows with purpose-named cell codes instead of prose | **done, merged (perf-relform `1e5b2bc3`): S wins (L479)** (perf-relform: 5 subgraphs, 30 Opus and Sonnet readers, the usage cut arrived after the run; S 79, grid 79, prose 73 of 80; S 39% of prose's bytes); feeds 24.6's injection spec with bug-551 and bug-552; renderer defects bug-549 to bug-552 | none (a measurement) | L478, L479 |
| 1z | **Negation with teeth** (L483, [[plan-34-negation]]): forget that persists (today the bridge re-adds a forgotten file memory), retraction, unresolved contradictions never delivered silently, near-zero token cost; what is forgotten, retracted or superseded leaves every default surface | **plan settled, tasks unspecced** (G1-G8: a history searched only on purpose; contradictions settled at once, obvious by the agent, architectural by the user; supersede an explicit action with a trajectory line and a push breadcrumb; Q224-Q228 answered); six slices (L491), slice 1 = bug-555 (forget undone by the bridge); ch-bsd sweeps for contradictions; negation is holistic (L492: every live affirmation of the claim is resolved first; 17 of 30 superseded memories still referenced); authority survives every memory step (L493, G10; bug-556: guardrails compile with no supersede, expiry or provenance check); evidence pointers, forget reaching evidence, distinct-source counting, fleet-wide transcript archive (L494); **plan approved; 34.1 approved (L496, Q229 all (a)) and 34.2 approved (L495); 34.1b (the secret's evidence reach) specced after 34.1 merges** (arch-341 `cfb5ecf7`, `14f4a3fc`, merged to master 2026-12-05; 34.1: 10 ACs, 11 RED tests, Q229; 34.2: 7 ACs, 5 RED tests, Q230); slices 3-6 after 34.1's history design is approved | not scheduled | L483-L494 |
| 1o | **Log, event and storage consolidation and garbage collection** (Q196 = a, L444) | **inventory done and merged** (perf-consolidate `0c538918`, `workflow/measurements/consolidation-inventory-2026-12-02.md`: the facts.log gate cannot be met, the snapshot is 600 MiB; catalog 1,951 MiB vs 270 MiB rebuilt, 17 M dead entity slots from no-op upserts; 12 candidate rows C1-C12, rowed bug-515..525, C2 as bug-219/259 Seen 2); **plan written:** [[plan-33-consolidation-and-gc]] `drafting`, Q198-Q201 answered (L449-L451); store backups pruned to 0.90.4 + 0.90.3 (L453: 12 dirs, 24.9 GiB freed, 0 failed); STM rings all kept (L454); 33.4 is a facts.log checkpoint + segments (L455), **measured** (perf-checkpoint `642eaecf`, `workflow/measurements/factslog-checkpoint-2026-12-02.md`: Parquet zstd-3 per table, 35 MB, 0.8 s, 608 MiB, off the lock; a checkpoint loads back exactly, but checkpoint + segment replay fails today on unlogged writes and the replay's missing ops); **next:** 33.1's spec | plan first | L444 |
| 1n | **Latency defects from the slow-verbs measurement** (L446, L447): bug-498 + bug-500 (`rmx_query` off `_store_lock`; a flush yields the lock between files) and bug-499 (`rmx_context`'s adjacency warm after a write) | **fix-499 merged** (bug-499 fixed `199dc57c`; bsd-fix499 B1 closed in pass 2 `a26067c8`; S1-S5 folded; bug-502..504; plan-30 notes); **fix-498 merged** (bug-498, bug-500 fixed `8a24074c`; bsd-fix498 `1078f3df`: no BULLSHIT, S1 and S3 folded as code `2e05dfc6`, S1's mutant `653147d3` failing; bug-505..511); measurement merged (`slow-verbs-2026-12-02.md`) | the release after 0.90.4 | L446, L447 |
| 1g | **bug-487: wake an agent idle on a finished background run** (L427 (1)) | **merged** 2026-12-01 (fix-487 `9879f7c4`, the lead's tests `54b516d8` rewritten on fix-487's measurement: the stall is the parent transcript's unremoved enqueue; 174 + 75 passed; SA-1 replay alerts at 6 min); ships in the release after 0.90.4 | the release after 0.90.4 | L427, bug-487 |
| 3 | **I1.g's GREEN, then window 2** (ask; owner = the I1.g builder, L370) | RED `d1d33de8`; early look done ([[bsd-i1g-early-d1d33de8]]); **next:** GREEN (a ch-builder with the GREEN brief, L392; B1's RED edits first), merges on clean tests (L387); then window 2 (installs the commit-msg hook, bug-441); **deferred to post-mod** (L407, L408) | post-mod | L343, L357, L369 |
| 5 | **Row 16: the plan-24 revision**, on the inputs that exist now | **approved** (L365): plan-24 and its ten specs; re-probe rows are build-time gates; Q140 = `mcp__rmx__<verb>` (L364) | none (a plan; rows 6-7 build it) | L355, L361, L364, L365 |
| 6 | **Mod start: the transport** (plan-24, 24.0 ∥ 24.1 → … → 24.8; plugin `rmx`, hooks module only) | **24.5 MERGED 2026-12-05** (RED red-245 `38bd82f4`, GREEN green-245 `bde2df20`, the lead's test edits `7e91df19` (bug-557) and `7231e746` (A1); lane 153 passed at `7231e746`, TS 94 pass; AC-8 headless and AC-9 met (batch 4); GREEN's open items ruled as spec rows B1-B4; bug-558 (an unreproduced mid-turn stall) and bug-559 open; ships in the next release); **24.6 next:** RED after arch-246's revision. History: 24.5 (L476, L477): spec revised and approved (arch-245 `75feec2c`: 20 drift rows, RED list of 42); **RED done** (red-245 `38bd82f4`: 42 tests + 4b seen failing at `af5b39c2`; its 14 issues ruled L480); **GREEN in flight** (green-245, dispatched 2026-12-05 on the user's `/goal`; brief `workflow/agents/green-245.md`, clone `/Volumes/littlebig/refmatrix-green-245` at `1dcc5c34`); re-probe rows 17, 21, 23, 24, 30 **done** (batch 4 on 2.1.337, `3fe98d28`, `18f30a31`: AC-9 met; row 21 changed: a too-long socket path rejects ENOENT, amendment A1 sent to green-245, the lead adds its test); AC-8's headless half the lead's before its merge; **24.6 spec revised for build** (arch-246 `e531302e`, merged 2026-12-05: L479's S form as R10, 29 rev rows, the RED list; Q231 answered L497 (eight as recommended; q3: the overflow ids line outside the byte budget; q8: the call log kept like the session archive); bug-549/550/551 a prerequisite bug-fix group merged before 24.6's RED (fix-549g, ch-builder, dispatched 2026-12-05, brief `workflow/agents/fix-549g.md`); re-probe rows 5, 6, 7, 20, N1, N2 **done** (batch 5, all yes; N2: a loop's cwd is the session's), rows 18, 19 not relied on); fix-549g **merged** 2026-12-05 (bug-549/550/551 fixed `07c603b5`, 62 passed); **24.6 RED in flight** (red-246, ch-builder on Sonnet, dispatched 2026-12-05, brief `workflow/agents/red-246.md`, 37 tests); **24.7 spec revision in flight** (arch-247, Opus, dispatched 2026-12-05, brief `workflow/agents/arch-247.md`); **24.3 merged** (RED red-243 `4b3c32c9`, GREEN green-243 `ce0c05ad`, the lead's test edits on `lead-243`, L438, L439; final run 261 passed, exit 0; ships in the mod's first release); **24.4 merged** (RED red-244 `5c5233db`, GREEN green-244 `6447fda9`, summary `ccf8540d`; issues ruled L443, L446; final run 374 passed; its two pass-at-base guards planted failing `d266c377`, `green-244-guard-mut`; bug-512..514; spec edits for R1 `modes` and 24.5's items (a real-socket `callVerb` run, the project prefilter sidecar) carried to 24.5); **24.2a merged** (RED red-242a `bb48d18f`, GREEN green-242a `ca30499e`; lane run5 469 passed; the lead's five test edits `bdac34e7`, L421 (7); open items L425: 24.6 AC-11/AC-12, bug-484); **24.2 merged** (RED red-242 `02047353`, GREEN green-242 `bbd00a93`, the lead's three test edits `ed9cd371` `4b7db45a`, L421 (7); the launchd start-path test planted failing; bug-478 fixed; bug-485 logged; ADR 0008 Accepted L424; RED's issues ruled L422); **24.0 merged** (branch `green-240`: RED red-240 `a02ad985`, GREEN `7723eae9`, L417; the BEFORE report `workflow/measurements/hook-cost-baseline.md`: wait per prompt p50 3.8 s, p95 38 s; bug-471 open: the harness's HOME isolation); **bug-467 + bug-470 merged** (branch `fix-467b`: the lead's dispatch is held until its brief states its limits, L416; the lead's tests, L418); **24.1 merged** (`c09912d7`: RED red-241 `92229e25`, GREEN `3e6643cb`, L419; ships in the mod's first release); Sonnet (L405), RED first (L415), limits stated (L416) | after 0.90.3: the mod's first release (a full backup before its deploy, L452) | L361 |
| 7 | **The mod work, fully specced before any of it is built** (L361): D1's eleven held items; A1 (c) with the pane, `rmx_bus_wait` and the wake; mod-registered agents and the `ch-` → `rmx:`/`rmx-` rename; plugin skills if they take a local override; the `prompt.context` / `session.compact` handoff forms; agent definitions for every role rmx dispatches, so no `general-purpose` agent is used (L362: the prober, the builder and runner being row 4b's (L363); ch-implementer / ch-test-engineer reconciled with L355; effort by role). The move to the mod is one-way: breaking API and DDL changes are expected. **Measured goal (L423): the agent pulls from rmx** (baseline: 59 raw greps, 0 rmx retrieval calls in one session); candidates: the Read/Edit-keyed file pack, grep-keyed hits, eager tool loading; scan-prompt retires if one beats it | spec after 6's transport, build after its approval | the mod's releases | L361, L362 |
| 7a | **The rmx-native agent monitor** (L427 (2)): the hub watches the launch ledger and agent transcripts and pushes a stall into the lead's session over the MCP `claude/channel`, with no watch to arm | **to plan** with row 7's bus wake (Q137, A1 (c)); after row 1g | mod work | L427, Q137 |

Merged since 0.88.0, shipping in 0.89.0: I1.v `1ff42a00`, bug-380 `cea749f0`, bug-384 `68a537fe`, 31.1 R1-R5 `e692cb81`, window 1's ask flip `85adc685`, ch-bsd r4 text + bug-387 `f874e9a5`; in 0.89.1: B1's class fix + bug-389 `c73f4852`, plan-24 approved `46141fe8`. The queue table as it stood before the cut is [[finished-pop-rewrites#queue-2026-11-29]]. {#queue-state}

**After the mod's initial work** (not part of this queue): every post-mod item is re-evaluated
against the mod as built (keep, re-spec, merge or drop) before any is built (L127, L129); the items
row 7 names are specified with the mod work, not re-evaluated one by one (L361).
{#queue-after}

### What sequences around 29.5 {#queue-quiet}

29.5 needs `cli.py`, `store.py`, `daemon.py` and `verbs.py` quiet. Read from each spec's Files
section. {#queue-quiet-lead}

| group | tasks | rule |
|---|---|---|
| **Free of the four modules:** may run beside plan-29 at any time, 29.5's window included | M lane: T0.6, G32, the `rel:` probe, 25.2's R0 replay (after G32), bug-218's R0. Build: 31.3 (scripts, `lint-gmd.sh`), 31.4 (`tools/gmd/lint.py`, docs), T0.2 (`conftest.py`, scripts), T0.3 (tests, `eval/`), T0.8 (`telemetry.py`), 29.1 (docs and a checker). P lane: plan-31's spec reviews, 30.6's spec, plan-24's amends notes | no ordering against 29.5 |
| **Edit the four modules and are scheduled before 29.5:** merged before its window opens, or held until after it | T0.4 (`cli.py`, `daemon.py`, `store.py`), T0.5 (`cli.py`, `verbs.py`), T0.7 (`daemon.py`), 31.5 step 0 (`cli.py`, `verbs.py`, with `scan.py`, `telemetry.py`, `composite.py`; no hook command changes, so no install window; `hooks.py` only in the R8 cut), 31.1 (`cli.py`, `daemon.py`, with `ingest_gmd.py`), 31.6 (one method in `store.py`, with `ingest_gmd.py`; after 31.1); I1.b (a thin `cli.py` registration, with 10.3; or held until after 29.5, L226) | all on `master` at step 4's sha, which is 29.5's baseline |
| **Edit the four modules and come after 29.5:** built on the split tree | 29.3, 29.2; 31.2 (`daemon.py`, and `store_removal.py`, which exists only after the split); 30.4 (`store.py`, `daemon.py`); G22 (`cli.py`, `store.py`, `verbs.py`); 26.5, 26.7, the 26.6 R3 residual, 26.9, 27.0; 25.2, 25.3; bug-185 (row 5b since Q117 = a; its place against 29.5 is stated in that row), 23.1, 23.3, 23.5; bug-218 R1-R7; 21.2, 21.4; 31.5's cut | none starts its RED before 29.5 merges; 29.6 re-points their citations |
| **No `src/` at all** | 30.0, 30.6 with G30, 21.5 phase M, 26.8, 27.1 to 27.6 except 27.0 | live steps and measurements; they wait only on what they measure or roll out |

### Releases {#queue-releases}

In its own file since 2026-11-26: [[release-plan]] (`workflow/releases.md`), with the grouping, the gates and the state of each release, and the contingent setting ([[release-plan#queue-releases-contingent]]).

### Standing notes on the queue {#queue-notes}

- **Specs are on master as they stand** ([[#freeze-specs]]). A stale citation is reconciled by
  the RED author before the test is written; [[#queue-stale]] lists what is already known.
- **No task that touches `cli.py` or `store.py` is in flight during step 7.** Everything in
  steps 9-15 builds on the post-29.5 tree; 29.6 re-points the specs' line citations once.
- **Rules plan-29 sets for every later task.** Every later write method joins 29.2's writer
  `Protocol`. A broad `except` already owned by an approved spec is allow-listed with that
  task's id, not pulled into 29.3 (bug-223 by bug-218; bug-123 by 18.3; bug-119 by 17.4).
  29.3's query half lands before 29.2's strict `query`. G22's BEFORE and AFTER are both taken
  after 29.3 ([[plan-review-fable-2026-11-14-queue#p29-4]]).
- **G22 changes `consolidate.py`,** so its release is the trigger for plan-29's held rows on
  that file ([[#dormant]]; L110).
- **Standing deploy go** (the user, L106): a plan-29 release whose suite equals the baseline by
  E line deploys with the user told first. A release that changes a store on disk (29.5's merge,
  29.2 R7's two deploys, plan-30 release B, G22's re-derives) is outside it and has its own go
  ([[orchestration#release]]).
- **Freeze and WIP limit (L352, the user, 2026-11-29):** no new spec, measurement or exploratory row until window 1 is installed and H1.c2 and H1.c3 merge; then at most 3 rows in flight, release work excluded. Non-hook instruction work takes the small path (L354).
- **Install windows are user-gated and batched** where they fall together. I1 has two (L226):
  the first after I1.b and I1.c's first denies (it carries 10.3's PreCompact entry); the second
  after I1.d, I1.e and I1.g. I1.f and I1.h (with 21.4 R4) install files and ride the second or a
  release.
- **Delegated starts** (L78): plan-27's migration runs when its own preconditions hold, with the
  user told at the start. Every other user gate in the table stops the queue.
- **bug-182's overruns are re-counted after plan-30 release C** (L128); its fix stays post-mod
  with 25.1b. {#queue-notes-list}

### Known stale points, reconciled at RED {#queue-stale}

**Frozen tracks (Q41 = a, L162; superseded by L231 (2) under L165):** a frozen track that reaches the spec window gets an architect re-read and the lead's read, no ch-bsd round; the held revisions (T2 `3a4d430`, bug-218 `b2e2451`) merge on the lead's read.

**Reingest window (Q40 = a, L162):** one forced reingest per store after 31.1, 31.6 and 26.5 have all landed (refmatrix at 26.8; others in their plan-27 windows), carrying 31.6's re-bind and rel-residue cleanup.

**31.2:** D14's reading is (a) (Q38, L162); its conditional `#r7-line` text takes (a) at RED.

**T2 (26.5-26.9, plan-27):** RED starts from `spec-t2-fresh` `3a4d430` merged on the lead's read (L231 (2); no bsd round), never master's text alone (merged 2026-11-27 on branch `spec-amend-r11-13`, with the row-11 amendments of L301 and Q112 to Q115 on top; 26.9 and plan-27 were merged as the revision left them and are not yet aligned); read [[agent-brief-t2-red-notes]] (L138).

**bug-218:** read [[agent-brief-bug218-red-notes]] (arch-t56, ten traps and two design gaps, L137) with the spec.

From the 2026-11-14 reviews, for the tasks in the queue. The specs were approved on 2026-11-13
at `1cf3b9f`; 0.83.0 and 0.84.0 shipped after. {#queue-stale-lead}

| task | what the RED author reconciles first | evidence |
|---|---|---|
| 26.5 | the reroute's cause comes from `classify_transport_error`, not a second classifier; a `deferred` bridge is "not proven"; a refused tracked catalog counts as `rerouted_failed`; AC-1's "never from the cwd" is false at its own resolver; an MCP `project` naming another store is a `VerbArgsError`; the twin purge re-pends each inbound `rel:` first (M2's answer) | [[plan-review-fable-2026-11-14-memory#s5]], [[plan-review-fable-2026-11-14-memory#s7]], [[plan-review-fable-2026-11-14-memory#s8]], [[plan-review-fable-2026-11-14-memory#s21]], [[plan-review-fable-2026-11-14-memory#s11]], [[plan-review-fable-2026-11-14-memory#s10]] |
| 26.8, 27.6 | "zero errors" passes with nothing bridged when the bridge is deferred; the absence of stale subjects from recall is assertable now; 26.8's baseline is the deployed build | [[plan-review-fable-2026-11-14-memory#s7]], [[plan-review-fable-2026-11-14-memory#s9]], [[plan-review-fable-2026-11-14-memory#s12]] |
| 26.9 | AC-1 is not RED at HEAD: restate it as a guard plus the planted-family measurement | [[plan-review-fable-2026-11-14-memory#s22]] |
| 27.1 | **AC-0 orders a tree walk the user forbade:** start from the known roster and `discover_roots()`; `install-hooks --check` cannot see git hooks (bug-209) | [[plan-review-fable-2026-11-14-memory#b3]], [[plan-review-fable-2026-11-14-memory#s30]] |
| 27.3, 27.4 | 27.3 is half done (the `~/enduris/thiquet` LaunchAgent is already uninstalled); 27.4 starts the daemon before it writes | [[plan-review-fable-2026-11-14-memory#s13]], [[plan-review-fable-2026-11-14-memory#s8]] |
| 25.3 | R8's hub degree must say whether `denotes` rows count | [[plan-review-fable-2026-11-14-memory#s14]] |
| 10.3 | R4 exits non-zero on SessionStart, which drops the command's stdout; its text assumes 25.1b ships in the same window | [[plan-review-fable-2026-11-14-memory#s19]] |
| 21.2, 21.4 | three of 21.2's nine gold files are `cli.py` or `store.py`: re-freeze after 29.5; both take their baseline from one catalog copy made after bug-241 went live (it is live, `4c6a0c6`) and before G22 deploys | [[plan-review-fable-2026-11-14-memory#s31]] |
| bug-185 | the golden is recorded on the post-bug-241 tree; a silent fallback in `ingest_path`'s GMD dispatch is counted and exits non-zero | [[plan-review-fable-2026-11-14-store#bug185-silent-fallback-in-ingest-path]] |
| 23.1 | **R11 rebuilds the promote path bug-212 removed:** `_write_or_local` gains `create=`, no `Store(` in `handoff.py`; R8's merge text is stale after bug-216 and bug-227 | [[plan-review-fable-2026-11-14-store#t231-promote-digest-predates-bug212]] |
| 23.3, 23.5 | 23.3 is stale against 26.2; 23.5 AC-5 omits `pending_refs` | [[plan-review-fable-2026-11-14-store#task233-stale-vs-26-2]], [[plan-review-fable-2026-11-14-store#t235-ac5-omits-pending-refs]] |
| bug-218, G22 | fleet stores are found from the known roster, never by a tree walk | [[plan-review-fable-2026-11-14-store#fleet-list-stale]] |
| G22 | **AC-5 orders a row that is never in the pack;** the `denotes` fold against the exclusion needs a row and an AC; its adjacency edits land on plan-30's rewritten build | [[plan-review-fable-2026-11-14-store#dq1-recall-leg-and-fifth-gate]], [[plan-review-fable-2026-11-14-store#dq1-denotes-fold-vs-exclusion]] |
| G30 (in 30.6) | its precondition names the forced reingest after bug-241 and the recorded recount (done, `4c6a0c6`) | [[plan-review-fable-2026-11-14-store#denotes-eval-precondition-names-the-reingest]] |
| 22.6 R4 (in 31.2) | its `rel:` fixtures and mutations predate `clear_rel_evidence` | [[plan-review-fable-2026-11-14-store#s226-rel-fixtures-predate-rel-evidence-clear]] |
| every spec with an AST pin or a qualified name on `cli.py` / `store.py` | re-proven to fail on its synthetic bypass after 29.5 | [[plan-review-fable-2026-11-14-store#ast-pins-break-under-29-5]] |

## Open bug groups (L420) {#bug-groups}

The 143 open rows of [[bug_registry#registry]]: the 134 the 2026-12-01 triage kept (L420), bug-103,
bug-180 and bug-332 reopened the same day, bug-479, bug-480 and bug-483 to bug-486 (bug-473 to bug-476 and bug-478 were fixed
by fix-hooknoise, merged 2026-12-01, unreleased). One line per code area. A group is a bucket, not a fix group: release planning cuts each into fix groups of at
most ~5 rows by mechanism, one owner per code area per release ([[process-v2#bugs]], L370). Rows
a queue row already carries are named in `slot`; every other row is post-mod by the freeze rule
([[#freeze-rule]]) and is re-evaluated against the mod before it is built. {#bug-groups-lead}

| group | area | open | ids | slot / owner |
|---|---|---|---|---|
| A | Store & graph integrity | 21 | 106 107 123 124 151 152 153 154 219 220 221 251 263 265 266 350 372 373 386 423 460 | 31.2: 107 219 266; 31.6: 221 251 265 372 373 386; T2 26.5: 220; refine queue 151-154 is one fix group |
| B | facts.log, replay, replica | 9 | 119 120 121 186 247 248 259 260 262 | 31.2: 247 259 260 262; 16.6: 120 |
| C | Retrieval & query | 14 | 075 086 165 218 223 234 235 236 238 312 313 314 315 323 | PQL/DSL 234 235 236 238 and content terms 313 314 315 323 are fix groups; plan-22: 086 |
| D | rmx grep | 5 | 102 167 180 222 281 | plan-16 16.1-16.5 (post-mod); T0.9 (c): 281 |
| E | Memory, STM & save-state | 14 | 100 103 104 208 213 233 317 320 332 342 343 354 398 449 | **row 1f: 398**; 24.6 (capture in the engine): 103 332; T2 26.5: 208 213; 31.4: 343; route-only: 317; 24.2a's explicit session: 100 |
| F | Daemon & hub | 11 | 099 136 194 203 207 210 226 286 322 426 485 | W1: 286; plan-23: 099 136 |
| G | Budget & latency (verb-side) | 9 | 097 182 185 237 243 246 306 337 429 | 30.4: 243; 30.5: 246; plan-31's bulk GMD ingest: 185 |
| H | CLI errors & env knobs | 10 | 096 125 188 201 232 250 321 355 459 463 | env knobs 188 459 are one fix group |
| I | Generated config, practices, instruction units | 15 | 169 261 324 333 356 390 395 396 438 442 443 444 447 448 480 | **row 1 (window 1, before 2026-12-07): 390 396**; I1.b3: 333; H1.c: 438; H1.d: 442; 31.5: 261; agent-limits dispatch hold (a change): 480 |
| J | Process tooling (checks, scripts, docs) | 20 | 346 371 385 397 399 402 439 445 446 450 451 453 454 455 458 465 468 469 484 486 | **row 3 (window 2): 399**; `seen-failing` 439 453 454 455 is one fix group (454 = open finding 0902-r1-B1) |
| K | Test isolation & suite | 11 | 189 282 289 291 298 305 327 328 339 432 440 | T0.9: 282 289; T1: 291 305 |
| L | Eval harnesses | 2 | 055 471 | **row 6 (24.0's harness HOME): 471** |
| M | Hook text and capture noise | 1 | 483 | fix-hooknoise merged 2026-12-01: 473 474 475 476 fixed, unreleased; 483 (its state reap) post-mod |
| N | Layering census red on master | 1 | 479 | 478 fixed by 24.2 (`af25e60b`); 479 (state_cmds.py:427, handoff.py:3140): a small fix |
| — | the scan-prompt on/off switch (a change, L423) | — | — | **merged 2026-12-01** (`rmx switch scan-prompt on|off|status [--global]`; code `ee9bd3c3`, the lead's test `624d34f6`; mini lanes 261 + 96 passed); unreleased |

{#bug-groups-table}

rel: catalogs -> [[bug_registry#registry]]
rel: derives-from -> [[ledger-rulings#rulings]]

## Plans {#plans}

Live plans only: in progress, approved and waiting, dormant, or post-mod. Finished plans (1, 3,
4, 5, 6, 9, 11, 12, 14) and their task specs are in `workflow/finished/plans/` ([[pop-finished#plans]]). The **status** column is the value the plan file's
`metadata.status` carries. **Where** says which queue step holds the remaining work, or that it
is post-mod. {#plans-lead}

| # | plan | status | what remains | where | evidence |
|---|---|---|---|---|---|
| 2 | [[plan-2-hooks-reproducible]] | in-progress | Tasks built. Three riders are open. r9 #s-3 (a write resolves its partition off the lagging snapshot) is 23.5's folded rider. r9 #s-2, #m-4 and r5's rerank-rate rider are 25.1b R16, R17 and R0. The plan closes when all land | #s-3: step 13. The rest: post-mod with 25.1b | D-Q6, L51; [[task-23.5-read-path-and-holder-bounds#w1c-rider]] |
| 7 | [[plan-7-longmemeval]] | in-progress | Tasks built; symbolic results reported. Closes on T0.6 (dense and fused re-run) and T0.7, which re-owns its four deferral rows as "no host plan; backlog" | steps M1, 4; the four rows are post-mod ([[#post-mod]]) | D-Q6, L33, L128; [[task-t0-suite-trust-sweep#t0-6]] |
| 8 | [[plan-8-derived-coverage-notes]] | in-progress | Tasks built. Closes when T0.5 lands (the ch-bsd r5 remedy). Deferral rows 43 and 44 are held with the frozen 19.2 | step 2; the two rows are post-mod with 19.2 ([[#post-mod-rule]]) | D-Q6, L48; [[task-t0-suite-trust-sweep#t0-5]] |
| 10 | [[plan-10-injection-dedup]] | approved | rev 5: names-only dedupe of the per-prompt payloads (Q13), no non-human gate (Q10). 10.3, the compaction marker, is built before the mod (25.3 reads it). The dedupe itself (10.5 the read-back probe, 10.6 presentation, 10.4 the non-human predicate, 10.2) needs 25.1b and moved post-mod with it | 10.3: I1.b (L226). 10.5, 10.6, 10.4, 10.2: post-mod ([[#post-mod]]) | L15, L30, L59, L83, L84, L128; `e2010bd` |
| 13 | [[plan-13-cross-partition-sweep]] | drafting | **Dormant.** Its sessions question waits for a sessions gold set; 21.4's gold set covers code and docs only | [[#dormant]] | the user, 2026-10-07 (C9); d4b |
| 15 | [[plan-15-derive-impact-tracking]] | in-progress | Tasks built and deployed. Closes on T0.7 (the r13 remedy and a clean full suite) with T0.8 (bug-196) | steps 1, 4 | D-Q6, L48; [[task-t0-suite-trust-sweep#t0-7]] |
| 16 | [[plan-16-invisible-grep-shim]] | approved | 16.1 → 16.2 ∥ 16.3 → 16.5 → 16.4, and the 16.6 Wave-1 slice. Grep learning stays off until 31.2. bug-081, 102, 167 and 174 close when 16.5 lands (its R3 floor); bug-222 is 16.5 R2's; bug-120 goes with 16.6 R1f. The bug-174 re-measure (30 or more `bre_meta_literal` rows, or 2026-12-31) reports in 16.4 | post-mod ([[#post-mod]]) | L2, L5, L32, L42, L49, L50, L52; [[task-16.4-measurement#r4-reopen]] |
| 17 | [[plan-17-nightly-store-maintenance]] | approved | 23.4 first (its verdict reopens 17.1, L21), then 17.1 → 17.2 (which hosts 26.6's compile tick, L28) → 17.4 → 17.3 (user-gated) | post-mod ([[#post-mod]]) | L21, L28, L40 |
| 18 | [[plan-18-duckdb-store-maintenance]] | approved | 18.2, 18.3. A real reclaim is refused on a git-tracked catalog (store review D2, L106). 18.1's measurement is re-taken before 18.2's hand runs | post-mod ([[#post-mod]]) | L106; [[plan-review-fable-2026-11-14-store#decided]] |
| 19 | [[plan-19-adaptive-memory-budget]] | approved | Built by other tasks (L14): 19.1 by 25.1 (shipped); 19.3 by 26.7; 19.4 by 26.6 and its R3 residual, its tick by 17.2; 19.5 R1 by 25.1; 19.6 R8a by 10.3 and R5 by 10.6; 19.0 R1 by 25.3. **Frozen** (D-Q3, L26): 19.2, the rest of 19.5, 19.6's phasing, cache and Table C. 19.0's remainder (R0, R2-R7; bugs 100, 103, 104) follows 25.3 (L41) | 19.3, 19.4: step 11. Everything frozen and 19.0's remainder: post-mod ([[#post-mod]]) | D-Q3, L14, L26, L41, L51, L128 |
| 20 | [[plan-20-concept-similarity-eval]] | drafting | 20.1 (labels; needs the user's 50-pair review), 20.2 (after G22 and with bug-216 live), 20.3 (conditional) | post-mod ([[#post-mod]]) | L22, L128 |
| 21 | [[plan-21-agent-context-usage]] | in-progress | 21.2 → 21.4 (pull side); 21.5 phase M. **Frozen** (D-Q3, D-Q4): 21.3 and 21.5 phase B. 21.6 waits on 24.6 R4. 21.7 is a drafting row with no spec | 21.2, 21.4 R1-R3: step 14; 21.4 R4: I1.h (L226). Phase M: step 15. 21.3, phase B, 21.6, 21.7: post-mod ([[#post-mod]]) | D-Q3, D-Q4, L35, L51, L128; `b1be2e4` |
| 22 | [[plan-22-audited-removal-and-repair]] | approved | 22.6 R4 is built inside 31.2. The rest: 22.1a → 22.2 → 22.5 ∥ 22.6 → 22.3, then 22.1 (needs 16.1). 22.1a walks only registered store roots (store review D3, L106). 22.4 is two deferral rows with no host plan (L22) | R4: step 9. The rest: post-mod ([[#post-mod]]) | L2, L6, L22, L49, L69, L106 |
| 23 | [[plan-23-bounded-write-harness]] | in-progress | 23.2 → 23.1 → 23.3 ∥ 23.5. 23.1 closes bug-099, bug-106 and bug-177; 23.5 carries plan-2's #s-3 rider and the `memory_compile` hold (R9). 23.4 is a read-only measurement with an approved op table (store review D4) | step 13. 23.4: post-mod ([[#post-mod]]) | L1, L4, L21, L31; [[plan-23-bounded-write-harness#merge-order]] |
| 24 | [[plan-24-mod-transport]] | approved | The mod: 24.0 ∥ 24.1 → 24.2a → 24.2 → 24.3 → 24.4 → 24.5 → 24.6 → 24.7 → 24.8. Specs written 2026-10-20; freshness revision merged `a43fa1ee` (2026-11-29, row 16: D1 recorded superseded, 24.6 takes the tool-event builder, re-probe on 2.1.332); specs `drafting` until the user answers Q131-Q139 | steps 16, 17 | L128, L129; [[bsd-plan24-spec-review-r6-34fedb1]] |
| 25 | [[plan-25-cliquedb-field-report]] | in-progress | 25.2 (bug-165), 25.3 (bug-166). 25.1b (the hook output ladder; bug-182 as R15, bug-224 as R18, plan-2's riders) | 25.2, 25.3: step 12. 25.1b: post-mod ([[#post-mod]]) | D-Q2, L15, L34, L39, L43, L44, L68 |
| 26 | [[plan-26-memory-organisation]] | in-progress | 26.7 pulled ahead of the mod as row 1e (L372); then 26.5 → the 26.6 R3 residual → 26.8 → 26.9 | step 11 | L1, L9, L10, L37; `3be7676` |
| 27 | [[plan-27-memory-fleet-rollout]] | approved | 27.0 → 27.1 → 27.2a, 27.2 → 27.3 → 27.4 → 27.5 → 27.6, after 26.8 | step 11 | L10, L13, L78 |
| 28 | [[plan-28-handhold-outcome-experiment]] | approved | 28.1 → 28.2 → 28.3 → 28.4 → 28.5: one leg, the paired re-entry series (L83). It needs 10.2 built, 21.5 phase M reported, G32 clean and bug-216 live. The charter decision (G18) follows its report | post-mod ([[#post-mod]]) | L78, L80, L83, L86-L89; `b1be2e4` |
| 29 | [[plan-29-code-quality]] | in-progress | 29.4 stages 2-5 (stage 0 and stage 1, T0.1', are merged), then 29.1, 29.5, 29.3, 29.2, 29.4f, 29.6. `consolidate.py` is not edited by plan-29; its held rows and one silent handler wait for the next release that changes that file (L110) | steps 1-4, 6-8 | L104-L111, L113, L115, L118, L121-L124, L126, L130; `3b930e4`, `a0c7560` |
| 30 | [[plan-30-materialisation]] | approved | 30.0-30.5 and 30.6 (spec pending; G30 folds into it). It fixes bug-243 (30.4) and bug-246 (30.5). D1-D3 are decided | step 10 | L116, L117, L128; `df75516` |
| 31 | [[plan-31-pre-mod-loose-ends]] | **approved** 2026-11-15 (all six task specs approved: 31.3 / 31.4 / 31.5 by L140, 31.1 / 31.6 / 31.2 by L149; D1-D12 and D14 entered in [[#decisions]], D14's reading open as Q38) | Six tasks: 31.1 bug-244 and bug-255; 31.2 bug-107 and bug-247 with 22.6 R4; 31.3 the bug-242 guard; 31.4 retire the standing lint warnings; 31.5 scan-prompt measured per block, then cut (Q27 = b; bug-256); 31.6 bug-251, one wikilink resolver (Q30 = a). Specs merged (`606c0c83`, `662abfa8`), approved on a ch-bsd MEH-only GO; code merged only for 31.5 step 0 (shipped in 0.85.0). D1-D10 and D14 are decided | steps 5, 9, 14 | L125; [[#decisions]] |
| 33 | [[plan-33-consolidation-and-gc]] | drafting | Eight steps: 33.1 stop no-op writes (bug-515, bug-517) first; telemetry and working-state retention (60 days, L450); the facts.log gate; the catalog backlog (hand compact after 33.1, L449); orphans and backups on plans 31, 17, 18 (keep two prior releases' backups, L451); the launchd loops. Next: 33.1's spec | POP row 1o | L444; `consolidation-inventory-2026-12-02` |

### Standalone tasks {#standalone}

| task | status | what it is | where | evidence |
|---|---|---|---|---|
| [[task-t0-suite-trust-sweep]] | in-progress | The suite-trust sweep. It is 29.4's body. T0.1' is merged; T0.2 to T0.8 remain | steps 1-4, M1 | L48, L121-L124, L126; `0e55687`, `a0c7560` |
| [[task-bug185-bulk-gmd-ingest]] | approved | Bulk GMD ingest; it also fixes bug-186 and bug-221 and emits bug-216 R13's events | step 13 | L3, L4, L46, L50, L52, L57, L62; `327703d` |
| [[task-bug218-reinforcement-edge-direction]] | approved | Reinforcement reads its edges in one orientation; hosts bug-223 | step 13 | L49, L52, L69, L74; `0a40f4b` |
| [[task-dq1-operational-content-out-of-graph]] (G22) | approved | `workflow/`, save-states and digests stay in the partition and leave the derivations (D-Q1, Q8 = a, Q9) | step 10, after plan-30 release C | L60, L61, L65, L67, L69, L71, L74, L128 |
| [[task-bug216-denotes-fold-evaluation]] (G30) | approved | Per-type evaluation of the `denotes` PageRank fold; a measurement, folded into 30.6 | step 10 | L7, L29, L128; `b1be2e4` |
| G32, the m1 r2-lite confirm | admitted | A ch-bsd confirm of the 21.5 measurement corrections; no spec file | step M3 | L36, L54, L128 |
| the cross-partition `rel:` probe | admitted | One read-only probe; no spec file | step M2 | L106, L128 |
| [[task-agent-start-context]] | drafting | A generated agent-start hook (Q15) | pulled in: I1.g (L226) | L85, L226 |
| [[task-linked-readonly-store]] | drafting | A `.refmatrix` symlink in a clone makes a linked, read-only store (Q16 a); usage is measured first (queue review D2) | post-mod ([[#post-mod]]) | L88, L106, L128 |

### Tracks {#tracks}

A bug's track is its owning task's track (L8). 29.1 writes the track into every `scheduled`
registry row. {#tracks-lead}

| track | before the mod | post-mod |
|---|---|---|
| **T0 instrument trust** (inside 29.4) | bug-170, 168, 127, 229, 253 (T0.2); 130, 190, 091, 228, 231 (T0.3); 196 (T0.8); the gates of plans 6, 7, 8, 15 | bug-088 and bug-101 stay deferred by the user; the runner shards only once a live touch fails the session |
| **T2 memory organisation** | 26.5 (bug-208, 213, 220), 26.7, 26.6 R3, 26.8, 26.9, plan-27; the `rel:` probe | backlog 206, 210 |
| **T3 context delivery** | 10.3 (in I1.b, L226); 25.2 (bug-165); 25.3 (bug-166); 21.2, 21.4; G32; 21.5 phase M; 31.5 | plan-10's dedupe (10.5, 10.6, 10.4, 10.2); 25.1b (bug-182, bug-224, plan-2's riders; the `legs_ms` pair); 19.0's remainder (bugs 100, 103, 104); 19.2; 19.5's remainder; 19.6's frozen parts; 21.3; 21.5 phase B; 21.6; 21.7; plan-28 |
| **T4 write path** | bug-185 (bug-186, 221); 23.2; 23.1 (bug-099, 106, 177); 23.3; 23.5 (bug-136's rider); adopted 194, 203, 207 | 23.4; the 16.6 slice (bug-120); plan-17; plan-18; backlog 097 |
| **T5 grep surface** | — | 16.1-16.5 (bug-081, 102, 167, 174, 222); backlog 180; 22.1 after 16.1 |
| **T6 graph integrity** | bug-218 (bug-223); 31.2 with 22.6 R4 (bug-107, 247); G22; G30 (in 30.6) | plan-22's rest (bug-086 is 22.3; bug-219's census is 22.1a's); plan-20; backlog 119, 121, 124 |

## Pre-mod freeze (user, 2026-11-15) {#freeze}

**The freeze line.** Before the mod transition (plan-24) begins, only this work is admitted:

1. **Plan-29** code quality: 29.4's stages → 29.1 → 29.5 → 29.3 ∥ 29.2 → 29.4f → 29.6
   (L118, Q29 = a).
2. **Plan-30** adjacency + bitmap materialisation (30.0-30.5), plus **30.6** edge-type value
   measurement ([[plan-30-materialisation#t6]]), with G30 folded into it; and G22 after release C
   (L128).
3. **Plan-31** pre-mod loose ends ([[plan-31-pre-mod-loose-ends]]): 31.1 bug-244 and bug-255,
   31.2 bug-107 + bug-247, 31.3 the bug-242 ledger-anchor guard, 31.4 retire the standing lint
   warnings, 31.5 the scan-prompt injection measured per block, then cut and tightened
   (Q27 = b), 31.6 bug-251, one wikilink resolver for lint and ingest (Q30 = a).
4. **From the L106 queue** (the user, Q28 = a, 2026-11-15; [[freeze-triage-2026-11-15]]; as
   amended by L128):
   T2 memory organisation (26.5 → 26.7 → 26.6 R3 → 26.8 → 26.9 ∥ plan-27), with the
   cross-partition `rel:` probe first; bug-218; 25.2, 25.3, 10.3, with G32 first; T4 bounded
   writes (bug-185 → 23.2 → 23.1 → 23.3 ∥ 23.5; bug-185 since moved to row 5b, Q117, L311); 21.2 → 21.4, after 31.5; 21.5 phase M; 22.6 R4
   folded into 31.2.
5. **The last pre-mod step** (L128, L129): the plan-24 freshness revision, to approval. The mod
   starts when it is approved.

The order is [[#queue]]. {#freeze-list}

**Specs on master (2026-11-15).** The approved frozen spec branches are merged as they stand (the user: "although they are stale, they should be actionable still"): `spec-wave-t2` (26.5-26.9, plan-27) `3be7676`, `spec-wave-t4` (bug-185, plan-17/18 records) `327703d`, `spec-wave-t3b` (plan-10 10.2-10.6) `e2010bd`, `spec-wave-t3c` (21.5, plan-28 record) `b1be2e4`, `spec-wave-t56` (bug-218, 22.6 with R4; plan-16 / rest of plan-22 as post-mod records) `0a40f4b`, `spec-wave-t3a` (plan-19, 25.1b record, 25.2/25.3 inputs) at this commit. Stale citations are reconciled by RED and GREEN at build time (TDD_GOVERNANCE: stale ground truth is reconciled before the test). Plan-31's six specs are approved (L140, L149) and merged (`606c0c83`, `662abfa8`); of its code, only 31.5 step 0 has merged (release A, `655fad9f` + `ba74fe5f`, shipped in 0.85.0); 31.1, 31.2, 31.3, 31.4 and 31.6 are unbuilt. 30.6 has no spec yet; under Q55 = a (L221) a spec is needed only when a task is next. {#freeze-specs}

**Amended by L128 (2026-11-15, Q32-Q36 = a).** Admitted: G22 (after plan-30 release C), G30 (folded into 30.6), G32 (the m1 r2-lite confirm; 25.2 and 21.5 phase M wait on it), the cross-partition `rel:` probe (26.5 needs it). Moved post-mod: plan-10's dedupe 10.5 / 10.6 / 10.4 / 10.2 (10.3 and 31.5 stay). **The last pre-mod step:** the plan-24 freshness revision to approval (evidence: 31.5, 21.5 phase M, 30.6; 24.6 takes the tool-event builder); the mod starts when it is approved. The L127 re-evaluation of every post-mod item runs after the initial mod work is finished (L129). {#freeze-amended}

**The rule.** Nothing else is admitted before the mod except a bug that breaks something live
(a crash, data loss, a wrong answer on the production path, a wedge). Everything else — new ideas,
the lead's included — goes to the post-mod list below, with one line saying why it waits. A bug
found during the frozen work is logged in the registry as always; it joins the queue only if it
breaks something live, else it is marked `post-mod`. The goal the freeze serves (the user,
2026-11-15): the core concept/graph representation more useful, context succinct and relevant,
performance improved, busywork removed, loose ends tied up — "at some point I need to stop adding
things and let the work finish." {#freeze-rule}

rel: depends-on -> [[plan-29-code-quality]]
rel: depends-on -> [[plan-30-materialisation]]
rel: depends-on -> [[plan-31-pre-mod-loose-ends]]
rel: depends-on -> [[orchestration]]

## Post-mod list {#post-mod}

### Moved post-mod by the L355 cut (2026-11-29) {#post-mod-l355}

One line each; the full cells as they stood are in [[finished-pop-rewrites#queue-2026-11-29]]. Each is re-evaluated against the mod at row 18 before it is built.

- **Instruction chain:** I1.f (rules and nested `CLAUDE.md`), I1.h (shrink always-on), I1.i (context review verb); H1.d (first packs), H1.e (security auditor), H1.f (roll out to the nine consumers), H1.g (archive cat-herder).
- **Plan-29 cleanup:** row 4 (T0.7's clean run; 29.5 now runs its own baseline), 29.1 (registry triage), 29.3 ∥ 29.2 (converge shapes; mypy gate), 29.5's `store.py` half, 29.6 (citation re-point), T1 steps 2-4 (test hygiene).
- **Plan-31:** 31.2 (purge / vacuum / replay agree), 31.5 steps 1-3, 31.6 (one wikilink resolver; brief `red-316` drafted), bug-185 (bulk GMD ingest).
- **Plan-30 with G22 and G30** (materialisation; 30.0-30.6).
- **Memory and recall:** T2 (26.5, 26.7, 26.8, 26.9, 27.x), 23.x bounded writes, 21.5 phase M; 25.2 / 25.3 and 21.2 / 21.4 are D1 held items, specified with the mod work (row 7, L361).
- **Infrastructure:** T0.9 (test isolation), W1 (model workers as a service), E1 (environments from the lock), A1 (agent messaging; A1 (c) is in row 7 with the pane and wake, L361), P1 (lean-reset follow-through).
- **Measurements:** the M-rows still open (M4-M6 follow-ups); U1 / SC follow-ups.
- **Route-only rows:** bug-317 (`memory dedup` on the live catalog), MB1d (the open GATE).

{#post-mod-l355-body}

### Admitted before the cut {#post-mod-earlier}

Admitted after the mod transition, not before (each with why it waits). **Every item here is re-evaluated against the mod before it is built (L127): keep, re-spec onto the mod surface, merge, or drop. The re-evaluation runs after the initial mod work is finished (L129).**

- **Branch-aware GMD lint** (resolve links against the target branch ∪ `master`; bug-249's shape) —
  the code-span-then-wikilink workaround is cheap and rare.
- **Generated frontmatter / heading anchors** — new tooling; reduces ceremony but adds a feature.
- **A before/after node check on GMD edits** (an edit is a graph mutation) — new machinery.
- **bug-248** (transaction rollback leaves log events and bitmap bits) — a design change; nothing
  live is known to roll back mid-write today.
- **bug-250** (a missing path is not refused on the verb/op ingest routes) — validation; the
  daemon's ingest errors on a missing path anyway.
- **Pre-split rows / filter bitmaps** — already deferred with a trigger ([[plan-30-materialisation#deferred]]).
- **Inline term introspection (`term...`)** (the user, 2026-11-15: "the ability to inline access
  the metadata of a word/term/concept using something like adding an ellipsis… making every
  word/term introspectable (descend into its associative network)"): an ellipsis-marked prompt
  term gets the top scan-prompt tier and a fuller associative bundle (neighbours, defining docs,
  memories, depth 2 for that term only); interactive descent in the hub graph view / the mod. An
  explicit pull that replaces scan-prompt's guess at which words matter. A UX feature: the mod.
  **Extension (the user, 2026-11-15):** `w1...w2` / `w1...w2...w3` name seeds whose connecting
  subgraph to explore (a steered multi-seed walk: paths / connector set between the named terms,
  the opposite of the unconstrained degree-2 walk that retrieved ~5x worse); three terms read as
  waypoints. `..` (two dots) walks the type/instance axis instead (`is_a` / kind / instance-of:
  `function..` = instances, `Store..parse` = the instance's type or siblings). Open: telling it
  apart from prose ellipsis, Rust/Swift ranges and dotted paths (operators only when glued to
  tokens, ignored inside code spans); the gestures compile to the `rmx query` DSL, not a second
  engine.
- **From freeze-triage-3 (L128, Q32 / Q36 = a):** plan-10's dedupe 10.5 / 10.6 / 10.4 / 10.2 (needs 25.1b); 19.0's remainder with bug-100 / 103 / 104; 19.2; the frozen parts of 19.5 and 19.6; 21.3; 21.5 phase B; 21.6; 21.7; plan-20; plan-7's four W4-a deferral rows; the linked read-only store and its measurement; the `legs_ms` pair (follows 25.1b); bug-182, bug-224, bug-167 / bug-174 with their hosts (bug-182's overruns re-counted after plan-30 release C).
- **From the L106 queue (Q28 = a):** 25.1b (new hook features; the mod replaces the hook
  surface); plan-28 (paired series); 23.4, the 16.6 slice and
  plan-17 (nightly maintenance); plan-22 except 22.6 R4; plan-16 (grep shim; learning stays off
  until 31.2); plan-18 (duckdb maintenance).
- **From the re-triage (L226):** A1 (c), the lead→agent subscribe (with 24.5's
  `session.receive` and the bus wake); R186 and R185's enforcement (with plan-16). Moved in by
  L226: agent-start context (I1.g) and the injection presentation work beyond 31.5, tool-keyed
  rules (I1, L214). Compaction-as-handoff was pulled in by L195 and shipped (C1, 0.85.0).

### Also post-mod by the freeze rule {#post-mod-rule}

Two groups the list above does not name. The freeze line does not admit them, so the rule makes
them post-mod; each keeps its last decided state. {#post-mod-rule-lead}

| item | last decided state | evidence |
|---|---|---|
| plan-8's deferral rows 43 and 44 | held with the frozen 19.2 | L48 |
| the registry backlog: 206, 210, 097, 180, 119, 121, 124; the `--like` selector | outside the goal; 29.1 gives each row a status | L33; [[plan-review-2026-11-13#queue]] |

## Dormant and held {#dormant}

| item | state | reopens when | evidence |
|---|---|---|---|
| plan-13 (13.0-13.6) | dormant | a sessions gold set exists | the user, 2026-10-07 (C9); d4b |
| 22.4 and the two merge entry points | deferral rows, no host plan | plan-20 produces a merge signal | L22 |
| `consolidate.py`'s six declared rows and one silent handler | held | the next release that changes that file's behaviour | L110; [[task-29.3-converge-shapes#c-pass-rows-held]] |
| bug-088, bug-101 (suite reach to live sockets) | deferred by the user | the user un-defers them | [[plan-review-2026-11-13#f8]] |

## Open flags {#flags}

The compilation of plans 2-31 flags two kinds of thing: a contradiction between the consolidation
and the freeze, and a dependency of plan-24's start that is neither met nor admitted. Everything
else is admitted by [[#freeze]], named in [[#post-mod]], or post-mod by the rule. Six of the
flags it first raised were answered by the user on 2026-11-15 (Q32-Q36 = a, L128, L129) and are
in [[pop-finished]]. What is left: {#flags-lead}

- **F5. 31.2 folds 22.6 R4; 22.6 R4 names the post-mod 16.6 slice.** The freeze line: "22.6 R4
  folded into 31.2". The 22.6 spec: "R4 (the sync edit fix) needs only 16.6's Wave-1 slice and
  may land first", and the rows R4 keeps include "its sidecar rows". The post-mod list: "23.4,
  the 16.6 slice and plan-17 (nightly maintenance)". 31.2's spec is written on `spec-plan31b`
  (`a4d245a`) and was not read for this flag; its ch-bsd round checks that R4 stands without the
  sidecar. If it names the slice as a dependency, that is a new admission and goes to the user.
  {#f5}
- **Plan-24's start: no dependency is left that is neither met nor admitted.** Task 3.7, the one
  dependency plan-24 declares on built work, is met (`91ddbe0`, 0.81.0). Its approval, its
  re-plan and the tool-event builder are all inside step 16 (L128). Two things step 16 must not
  miss, because plan-24 still states the opposite: `#decisions` lists D1 as in force,
  `#phase-now` says 24.0 and 24.1 "start now", and `#phase-held` says the hook-shaped specs are
  "kept as records, not built" (L38 and G27 owed these amends notes and the 24.8 R5 rows for
  plan-10 and 25.1-25.3); and 24.6 needs 24.0's "before" window closed, a week of pre-mod
  hook-cost data, so 24.0 runs first and its week passes while 24.1-24.5 build. The probes ran
  on Claude Code 2.1.304 and this machine runs 2.1.325; `skill.prompt` and an installed plugin
  against a `--plugin-dir` copy are unprobed ([[plan-24-mod-transport#probes-consequences]]).
  **Done (2026-11-29):** the freshness revision (`a43fa1ee`) wrote the D1, `#phase-now` and
  `#phase-held` amends and the 24.8 R5 rows; 24.0 is re-specified onto I1.b0's harness (Q135).
  {#p-notes}

## Status lifecycle (files follow this file) {#status-lifecycle}

```
drafting → approved → in-progress → completed
```

- **drafting** — being designed; not every task has a spec.
- **approved** — the plan is approved and its next task has a written spec under
  `workflow/plans/<plan>-tasks/` (Q55 = a, L221; specs one page, L165). **The spec window
  (L232):** the five queue items after the one in flight always have an approved spec for their
  next task; when the head moves, the sixth is specced. **Now (2026-11-24, head = C2 + bug-318 in flight; a window item is a queue row, L233):** B1 (F4/F7), I1 (I1.a, I1.b), H1 (H1.a), P1 ((b)), T0.9 ((a), approved) — **specced and approved** (L234, L235). **Window 3 (2026-11-25, head = I1.b):** I1.c, I1.d, I1.g **approved**; I1.e and I1.f approved after Q80-Q82 = a (L248, L249; arch-window `f7de8285`, merged `f5b78523`).
- **in-progress** — at least one task has shipped and at least one remains.
- **completed** — done. The plan's row is appended to [[pop-finished]] and deleted here; the
  plan file stays in place with `status: completed`.

A plan can also be **dormant** ([[#dormant]]) or **post-mod** ([[#post-mod]]); those are
positions, not `metadata.status` values. The stage is set **here first**, in the row's status
column; the plan file's `metadata.status` is then edited to match, in the same commit. Files stay
put; links never rot. {#status-lifecycle-body}

## Ledgers: rulings, decisions, questions {#ledgers}

Each ledger has its own file since 2026-11-26 (the user, 2026-11-26: "we need to move decisions, questions, and ledgers to their own files"). The rule is [[orchestration#ledgers]]: a ruling, plan decision or question is entered in its ledger before any plan is amended, and the queue above cites it by id.

### Rulings {#rulings}

`L<n>`, L125 on: [[ledger-rulings]] (`workflow/ledgers/rulings.md`).

### Plan decisions {#decisions}

`plan-N D<n>`: [[ledger-decisions]] (`workflow/ledgers/decisions.md`).

### Questions to the user {#questions}

`Q<n>`, with the next id and the open ones: [[ledger-questions]] (`workflow/ledgers/questions.md`).

## Pending bookkeeping (2026-11-15) {#pending-bookkeeping}

The POP rewrite and the archive of the alternate sources landed together on 2026-11-15 (record in [[pop-finished]]). {#pending-bookkeeping-body}

**File statuses that do not yet follow this file.** The 2026-11-15 bookkeeping pass applied the
rest (branch `bookkeeping-1115`; the applied rows are in [[pop-finished]]). Each row left has its
reason. {#pending-status}

| file | edit | why it is still here | evidence |
|---|---|---|---|
| `plan-24-mod-transport.md` | dated amends notes for D-Q5 and L128 on `#decisions`, `#phase-now` and `#phase-held`, and the citation of its `plan-24 · D1` row | **done:** the plan-24 freshness revision wrote them (`a43fa1ee`, 2026-11-29) | L38, L128; [[#flags]] |
| `task-26.5-memory-organise-verb.md` | cite the `plan-26 · 26.5 split` row | **stays:** the split is a proposal with no ruling, and no text in the spec holds it yet | [[#decisions]] |
| `bug_registry.md` rows 164, 181, 167, 174 and the suite figures in `CLAUDE.md` | not edited by hand | **stays:** 29.1 owns them ([[#queue]] step 6) | [[task-29.1-registry-triage#root]] |

## Notes {#notes}

- A plan is **approved** when the plan is approved and its next task has a written spec under
  `workflow/plans/<plan>-tasks/` (Q55 = a, L221). The queue keeps five items specced and approved
  ahead of the head (L232).
- The Complete Plan Gate (see `CLAUDE.md`) still applies before implementing a multi-task plan.
- See `workflow/PLAN_GOVERNANCE.md` for staleness rules and the question-forcing gate.
