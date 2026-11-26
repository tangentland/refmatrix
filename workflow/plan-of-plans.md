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

One ordered list. It is the freeze line's work ([[#freeze]]) in the order the user approved on
2026-11-14 (L104, L106), as amended by L117 (plan-30 after plan-29), L118 (29.4's runner first),
Q28 = a, L128 and L129 (Q32-Q36 = a), and L226 (Q60 = a: the accepted plan-32 re-triage,
[[plan-32-retriage-2026-11-24#rows]], is the queue). Nothing outside this list is built before the mod
([[#freeze-rule]]). {#queue-lead}

**Lanes.** {#lanes}

- **T, the test lane.** Builds. RED and GREEN are written in parallel littlebig clones; their
  verify runs queue, one test process at a time on this machine. A major release (`0.N.0`)
  gates on one full suite on merged `master`; a minor release (`0.N.x`) gates on the task
  tests, the family and every importer of a changed module ([[orchestration#one-suite]],
  [[orchestration#release]]; L118, L119, L131).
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
  - Both groups merge into one `master` and one release train ([[release-plan]]). A release gates
    on everything merged, and its full suite runs outside both groups ([[orchestration#full-suite]]).
- **Agents:** a clone belongs to one group, registered in `scripts/lane-groups.conf` when it is
  dispatched. Every agent follows [[agent-operating-rules]].

{#groups-body}

| # | group | work, in order | lane | waits on | user gate | state | evidence |
|---|---|---|---|---|---|---|---|
| bug-318 | B | **The compaction handoff file is over the Read cap** (admitted by L231 (1) under [[#freeze-rule]]: it breaks something live). C1's handoff file is 62,591 B / ~31k tokens, over the Read tool's 25k-token cap, so the first Read returns a PARTIAL page and C1's read gate is satisfied by a page that looks whole | T; small fix, one agent (L165) | — | none | **part 3 merged `7514ba6d`** (agents in flight; verify 429 passed, mutants a-d killed); b318-r1-S1 closed; ships in the next release | L231; bug-318; `workflow/agents/fix-handoff.md` |
| B1 | A | **ch-bsd consequence package** (L213): one commit F1 + P1-P4; then the confirm-lite re-probes (7 + 2) and the 9 GATE rows | P, then M | — | none | **package landed** (this commit: P1 consequence table + GATE in `ch-bsd.md` and its output format, P2 `ORCHESTRATION.md`, P3 + F1 `CLAUDE.md`, P4 `ch-bsd.local.md`); verified at `d0598dc9` (`b1-package-verify.log`: 23 passed; exit 1 only from bug-316's pre-existing bridge `embed_worker` leak, identical at `7b0beafe`); **re-probes done** ([[bsd-reprobe-c7550ad5]], DIRTY 0B/0G/1S/0M): 8 of 9 unconfirmed findings closed by probe (cah s-3's MCP path works through the real `rmx mcp` call), all 9 GATE rows killed by named tests; t02 S4 (`register_spawn` has no adopter) stays SKETCHY and rides T0.9 `#c-kit`, its anchored adopter (no separate fold); T0.9 spec status corrected to `approved` (L171). **open-findings ledger** (L216: `OPEN.md` imported by CLAUDE.md, `CLOSED.md` with the F5 outcome; ch-bsd carries open rows; backfill running). **F4 + F7 merged `d4e0ac13`** (question column + `scripts/bsd-tally.py`; IMPRESSIONS window 50 lines, register `IMPRESSION_ANCHORS.md`, 176 citations re-pointed; fold memory `impression_bsd_ledger_2026_11_14_15` written by the lead; verify lane `b1-verify` exit 0, readers 179 passed). Isolated agents run pytest in their own account, never `lane-local.sh` (it sudos from `tholley`; B1's agent hit the password prompt). **L226:** B1's severity text gets one home, the `bsd-pass` skill (I1.d); `ch-bsd.md`, `ORCHESTRATION` `#task` and `CLAUDE.md` then point at it. The open GATE `t05-c2-MB1d` has its own route row (MB1d, below); F4/F7 **released 0.86.0, deployed 2026-11-25** (L246) | L213, L216, L226 |
| I1 | A | **Plan-32 instruction architecture** (L214): census of every rule → type T1-T10 and target mechanism; ADR 0007 with the pre-mod queue re-triage; then the builds I1.a-I1.i below, in the re-triage's recommended order ([[plan-32-retriage-2026-11-24#i1-tasks]]). Not built now: R186 and R185's enforcement (post-mod, with plan-16); R115 and R159 (dropped from the first builds); R183 is done (L223) | P, then T | — (B1's package landed, `d0598dc9`) | two user-gated install windows (L226): the first after I1.b and I1.c's first denies (it carries 10.3's entry); the second after I1.d, I1.e and I1.g. I1.f and I1.h install files, not hook entries, and ride the second or a release | approved (L214); **census merged** `c5051951` (205 rules: 28 delivered automatically, 85 recall-only, 105 stated twice+, 19 contradictions, always-on 62 KB); **ADR 0007 + re-triage merged** `6ca154f6` (arch-instr `354a9583`); amended for L219 and for L229 (`cdffa9ec`, merged `0f9f2752`, L230); **ADR 0007 Accepted and its re-triage is the queue** (L226); every user call decided (L221-L229); next: I1.a and I1.b, each specced just in time, one page (spec coverage beyond the next task is Q65) | L214, L220, L221, L226, L229, L230 |
| I1.b | A | **The substrate:** units, the compiler and compiled file; one dispatcher per event with its shell prefilter; the inject-once ledger on **10.3's marker** (10.3 is built here, spec unchanged; its R4 SessionStart exit-code point is reconciled at RED); the instruction ledger and its `telemetry --context` view; the fixture runner; `--check` over rules, skills, agents, commands and git hooks (bug-209); C13's hook half (Q56 = a: the four masked `focus hook` entries become counted failures surfaced at SessionStart). R0: probes P1 to P10 and the dispatcher's cost band | T; large (hook output is a shared path) | merges before row 4's sha, or after 29.5 | install window 1; **I1.b3 fold done** (green-i1b3 `5e70b201`; verify at `94c6c95e` 90 files 1224 + 1140 passed; 14/14 fold mutants killed, each by its named test); confirm-lite [[bsd-i1b3-c-5e70b201]] DIRTY 0B/2G/0S/3M: r1 B1-B3, G1-G7 killed; c-G1 (Y7/Y8 on S1's hit text) and c-G2 (Y15, the subagent marker path) need killing cases, and M-b and M-c are folded; **fold 2 done** (red-i1b3 tests `5bdb936d`, logs `cb50062c`, M-c additions `5977c27e`, logs `ec0aaf49`: Y7, Y8, Y15 killed by their guards; green-i1b3 `412edb52`, `7291cfe6`, `6ee931a8`, merges `266acb22` and `ba340a23`, summary `1c18fc93`, final **`3931331d`**: lanes 359 + 192 + 52 passed; Mb and Mc revert mutants killed; real run: a corrupt marker gives one row and one stderr line per call, the decision kept); the lead read the kills, no second confirm-lite; **merged `58649a55`**; merged-master verify running (I1.b3's 9 test files + the repo guards, two lane shards); r1 B1-B3, G1-G7 and c-G1, c-G2 close at a green verify; M-a (a quoted `$(...)` over-deny) goes to I1.c's P1; no second confirm-lite, as the lead checks the mutant kills | **I1.b1** (units, compile, fixtures, `--check` artifact legs, `rules replay`) built: RED `a07a7b83`, GREEN `2f392131` (53 RED pass; 39 of 41 mutants killed); ch-bsd r1 [[bsd-i1b1-r1-2f392131]] DIRTY (2B/4G/5S/6M); **fold** ([[agent-brief-fold-i1b1]], lead calls L246): RED `4bac1ce9` + `87a599c4` (12 fail at base, 6 pinned on mutants), GREEN `9c7394dd` (13 of 14 mutants killed; F11 killed by `87a599c4`); confirm-lite GO [[bsd-i1b1-confirm-87a599c4]] (2 MEH; n-1 to I1.b3); verify at `87a599c4` 3334 passed, 1 skipped, 1 xfailed; **merged `bf29ded2`** (bug-209 fixed; r1 rows closed upheld); merged-master verify at `bf29ded2` 523 passed, 1 skipped (I1.b1 files, C2 files, nine repo guards). I1.b2, I1.b3 approved (L234), not built; **I1.b2 RED dispatched** 2026-11-26 (red-i1b2, `/Volumes/littlebig/refmatrix-i1b2-red`, [[agent-brief-red-i1b2]]); **I1.b2 RED done** (`0632d3e0` tests, `8ae277c2` notes; 31 fail for the named reason, 281 pass); 14 traps accepted ([[agent-brief-green-i1b2#rulings]]); **GREEN dispatched** (green-i1b2, `d73aa094`); **I1.b3 RED dispatched in parallel** on I1.b2's contracts (red-i1b3, [[agent-brief-red-i1b3]]; rebased onto I1.b2's merge before its GREEN); **I1.b3 RED done** (`ca7b44c2`, notes `5ce65437`: 34 dispatch tests fail for I1.b3's reason, all still failing after I1.b2); 22 traps accepted, P4 `if` not emitted ([[agent-brief-green-i1b3#rulings]]); GREEN goes out after I1.b2 merges and RED is rebased; **I1.b2 GREEN done** (`4fa437fe`, `c0e85033`, summary `c3df67a2`: RED 31/31 pass, 25/25 mutants killed, verify 206 files with only bug-297 lane-env failures); **ch-bsd pass dispatched** (bsd-i1b2); **I1.b3 GREEN dispatched** on RED + I1.b2 GREEN (`5beefdd8`, green-i1b3) ahead of I1.b2's merge; **I1.b2 ch-bsd r1 DIRTY** 1B/3G/3S/2M ([[bsd-i1b2-r1-c3df67a2]]: a bad-`ts` ledger row broke every append and the PreCompact save); **fold done**: RED `f5c0f85d`, `fb7e6291`, `bb2457e6` (head `ccdfd263`), GREEN `ff7f8d18` + ruling L274 `13c98896`, merged `aec4ccc1` (summary `18c5c149`): RED 329 passed; verify p1 1149, p2 1382, p3 1313 passed + 12 bug-297 env failures (E lines = master); mutants B1a, B1c, A, B, C, S1, M2 all killed; **confirm-lite GO** 0B/0G/1S/1M ([[bsd-i1b2-c1-18c5c149]]); its S1 (a deep-nest line raises RecursionError out of the reap) folded: RED `4cc63a42`, GREEN `e4011c80`, RED 331 passed, mutant killed; **merged `dd48a761`** (branch head `2565b5d3`); r1 B1, G1-G3, S2 closed upheld (S2: deferral row + H1.f clause); merged-master verify at `5f1a93ce` 592 passed, 1 skipped (I1.b2 files, instruction units, handoff, nine repo guards). **I1.b3 GREEN done** (`fa673178`..`502637cd`, merged with RED follow-ups at `34c293dc`): RED 328 passed and verify 194 files 3585 passed at `771204aa`/`ed5e0428`; RED follow-ups `7a74f065` (two budget-table pins, D6's channels) and `674bb373` (L273); AC-12 on the final command: median 4.47 ms (p95 5.59, floor 2.61, load 8; b0's gate 4.57 ms), so the form stands with no `if` (`a1b3559c`); final verify 67 files at `34c293dc` 1804 passed (+1 RED fixture failure, **bug-331**, fixed `a0a9b7ff`); RED 5 files + budget at `a5ad7a30` 471 passed; **30/30 mutants killed** (M1b added; M17 fails by timeout, not hang); master `5f1a93ce` merged at `95a6e30a` (I1.b2's fold in; one import conflict), 775 passed; final **`7b6c8bef`**; **ch-bsd r1 DIRTY** 3B/7G/4S/5M ([[bsd-i1b3-r1-7b6c8bef]]): an unreadable marker traps a gate (B1), the cap packs by id not priority (B2), capture failures counted but unsaid without SessionStart (B3), seven unpinned edges (G1-G7); **fold dispatched** (red-i1b3 tests, green-i1b3 src: B1-B3, G1-G7, S1, S2's temp name, S4, M1, M3), then confirm-lite; S2's race is **bug-332**, S3 (`hook_failures.jsonl` unreaped) is **bug-333**, both small fixes after the merge | L221, L226; [[task-10.3-plan-10-injection-dedup]] |
| PD | B | **The POP kept current at compaction** (L287; the user pre-empts the freeze line for this row): (1) `scripts/pop-drift.py` names every agent clone head the POP does not; (2) the utilization watch alerts on it each sample; (3) `rmx recall-state` adds `.claude/recall-checks/*` output to its anomalies, so the post-compaction handoff, read first, shows it | lead (1, 2); T, small (3: one agent, test seen failing first; minor release + deploy) | none | none | not specced (small path; L287 is its scope); **(1), (2) done** (`dd964212`: the watch alerts on a planted drift; the real POP is clean); **(3) built** (`d41f0127` RED, `d6130f9c` GREEN: verify 224 + 600 + 436 passed, 4/4 mutants killed, real run shows the drift line); a security gate before merge: checks run only for project roots in `<user_home>/recall-checks.allow` (a repo's committed executables must not run with no trust step), fix-recall-checks, 20-min box; then merge, minor release, deploy; was dispatched (fix-recall-checks, `/Volumes/littlebig/refmatrix-fix-recall-checks`, base `f692f3f5`, [[agent-brief-fix-recall-checks]], 45-min box) | L287 |
| U1 | B | **Use observations, recorded only** (Q83 = a, L250): one append-only event per delivered context item (scan-prompt, prompt recall, injected units): session, turn, cue concepts, item, channel, arm (delivered vs held-out control), outcome class (caused / informed / ignored / already-held, filled at report time), evidence ref. Read by nothing in retrieval; demote-only consumers and any derived `useful_for` (cue, item) weights wait on plan-28 and 21.5 phase B (D-Q4). Its data is the evidence the 2026-11-13 usage-weight measurement lacked | T; hook output and STM are a shared path | I1.b2 (the ledger it extends or sits beside) | the held-out arm withholds items from live sessions: its rate is the user's | specced (L251): [[task-U1-use-observations]] (14 AC, 15 mutations; extends `recall-events.jsonl` with `cue`, `cue_n`, `path` and a textless `mode` count vector (D2b, AC-7b, L253); a sticky-hash `held_out` stage on the two prompt channels; `rmx telemetry --use` classifies at report time); **approved** (L252: Q85 = a, 10% held out, dev store only, set after 31.5's 400 prompts; Q86 = a, keep everything); **RED done** (red-u1, L277 wave: tests `97f872cd`, notes `edc3638d`; 40 fail for the named reason, 4 guards; mutants X1-X3 killed, M1-M15/X4-X11 mapped); traps ruled ([[agent-brief-green-u1#rulings]]); **GREEN dispatched** (green-u1, `/Volumes/littlebig/refmatrix-green-u1`); GREEN built (`0ce695c4`); RED fixture fixes L280 (1) `b5afe046` and T3 `66105d2c` (L282): 39 passed on GREEN's src; AC-13 cue ids from the recall op (L280 (2)); GREEN summary `713b2a78` (L283: 25/28 mutants killed; M8 and M13 test gaps, X7 equivalent; D9's band 160 B a row); RED's M8/M13 cases `1e7552ef`; GREEN r5 `fc0cd5d2` (cue ids from the recall leg that served it), r6 `58adfa13` (cue lookup while the query is embedded), r7 `16a9c370` (one `observed()` check, in `plan()`); bug-337 measured from its AC-13 timing (`6dfc5d5e`); **GREEN done**: final summary `7ce35f17` (src `16a9c370`; RED's 4 files 164 passed; verify 325 files 4,983 passed, 2 failed: bug-297 and the `test_hub` socket race **bug-339**, 12 passed on re-run; 28/29 mutants killed, X7 equivalent; AC-13 in-process +5.4 ms p95 scan-prompt, +17.7 ms p95 prompt recall, both under 20 ms; D9 +159 B; the first-run anomaly was red-u1's checkout of the shared tree at 12:32:05), X1/X2 logs `79e2899c`, `7d40e30c` (the hook-form timing invalid under bug-337); bug-326's fix rides U1's merge; **ch-bsd pass dispatched** (bsd-u1, `/Volumes/littlebig/refmatrix-bsd-u1`, [[agent-brief-bsd-u1]], 60-min box) | L250; [[measurement-task-21.5-usage-weight-2026-11-13#verdict]]; [[project_1113_used_signal_injection_arc]] |
| bug-325 | B | **Superseded memories are not delivered as current** (Q88 = a, L254): a superseded memory is replaced by its live successor in the scan-prompt and prompt-recall payloads (chains followed to the head; deduped against the payload); an amended memory is delivered with a one-line pointer to its amendment; counted in `recall-events.jsonl` | T; small (the recall/scan memory legs) | — | none | **merged `e3b7c8c7`** (r1 fold `a4370862`, c1 fold `52da71b9`; verify 3 shards 1105 + 1499 + 1049 passed at `ddb26b2a`; findings closed in [[bsd-closed-findings]]); ships in the next release | L254; [[bug_registry#registry]] |
| I1.c | A | **T1 denies, first set:** R001; R003 with R004, as refmatrix local units (Q58 = b; Q61 = a, L227); R065; R029 and R030; R037; R134; R007 (Edit and Write in the deploy tree only; `cp` stays with the user's grants, Q57 = b), R008, R010 to R012; R021; R047 and R048 (replacing `enforce-test-to-file.sh`); the version edit from C7. Each pattern replayed on 30 days of tool events first. R047, R048 and R065 are units of `practice/tdd` (L229) | T; small each | I1.b | install window 1 (the first denies) | **RED done** (L279; rebased on I1.b3's fold at `84a37478`, notes `e05a0121`, 51 seen failing incl. MultiEdit and two relative cases; 21 mutants killed); **GREEN dispatched** (green-i1c, `/Volumes/littlebig/refmatrix-green-i1c`, [[agent-brief-green-i1c]]); **GREEN done** (`37ee67bd` the `practice/tdd` pack, `74fb96c0` D3 + MultiEdit `edits[*]` + 13 units, `3a436946` fixture session, summary `6a2f837b`; no test touched): verify 30 files at `3a436946` 1289 passed, 2 failed (the lead's replay record, AC-7/AC-11; bug-297 with E lines = master `29b877fb`); 21/21 mutants killed; real run: 4 denies + the gate and its suppressed retry, no hook failure; five flags for the lead (a non-repo `git` read counted as a dispatcher failure; the deploy-tree units name this user's paths; `version-edit` fires on unchanged context; `no-store-export` fires for any value; the test-run head misses `bash -c`, `uv run`, `sudo`); **ch-bsd pass dispatched** (bsd-i1c, `/Volumes/littlebig/refmatrix-bsd-i1c`, [[agent-brief-bsd-i1c]], 60-min box); **replay done** ([[instruction-replay]], L288: 2,792 text hits over 33,309 events; nine pattern bugs P1-P9, P1 in the dispatcher's `command` match; flag 1 folded, flags 2-3 stand, 4 is P4, 5 partly P1); **fold** (L288: RED then GREEN, large): **RED dispatched** (red-i1c, 30-min box), read with bsd-i1c's report, then the replay again; merges before I1.d (L278) | L226, L227, L229, L279 |
| I1.d | A | **T3 skills and triggers:** `release-deploy` (with L217's step 1b), `lane-verify`, `brief`, `bsd-pass`, `mutation-loop`, `self-audit`, `dispatch-red-green`; then `pop-ruling`, `bug-row`, `live-surgery` (R006, as `ask`), `fleet-hooks`; C12's briefing line. A `context` inject waits on probe P1, a path-keyed skill on P6. `dispatch-red-green` and `mutation-loop` are `practice/tdd` units (L229); `release-deploy`, `lane-verify`, `live-surgery` and `fleet-hooks` are refmatrix local units | T; small each after the first | I1.b | install window 2 | **RED done** (L278; tests `049e6119`, 48 seen failing, 14 mutants killed); GREEN waits on I1.b3's merge, and the branch rebases onto I1.c's merge before ch-bsd; bug-334 (AC-2) is GREEN's | L217, L226, L229, L278 |
| I1.v | A | **Turn on the probe constants** (L284): P1b and P2 hold, so `CONTEXT_VERIFIED` and `ASK_VERIFIED` are set on in `instructions.py`; `brief` and `lane-verify` deliver beside the call instead of as gates (L243); the tests pinned on the off state move to the on state | T; small (one agent, tests first) | I1.d merged | none | not specced (small path; L284 is its scope) | L243, L284 |
| I1.e | A | **T4 checks:** at commit, lint (R097, R098), the POP in the same commit (R113), a registry row and reachable-from-master (R158, R162), R033, R044; at SubagentStop, the self-audit section (R144); at release, no open BULLSHIT or GATE row on the code shipped (L216; Q80 = a, L249); the context review's two checks moved to I1.i (Q81 = a, L249); never red (R058) and the seen-failing check (L229); P1 (c)'s lints (L226) **L234:** also `paths:` on `bug-registry.md` (moved from I1.a) and the commit-time IMPRESSIONS cap + unfilled `question` cell check. | T; medium | I1.b | install window 2 | specced (L248): [[task-I1.e-first-checks]] (13 AC, 12 mutations; runner, two triggers, eleven checks); **approved** (L249: Q80 = a, Q81 = a) | L216, L225, L226, L229 |
| I1.g | A | **T7 agent start:** [[task-agent-start-context]], pulled in from post-mod (L226); the agents' `skills:` preloads; R137 and R161 | T; medium | I1.b; probe P9 | install window 2 | **approved** (L248): [[task-agent-start-context]] (10 AC, 13 mutations; the recall made at the parent's PreToolUse on `Agent`) | L85, L226 |
| I1.f | A | **T2 rules and T10 nested files:** the test-discipline rule (R049 to R056) as `practice/tdd`'s `test-authoring` unit (L229); `src/**`; the hook producers; GMD docs; `workflow/plans/**`; the registry; ADRs; the memory-file rules (R099 to R103) with `MEMORY-RULES.md`'s triggered delivery at user level, after probe P7 (L222); nested `CLAUDE.md` for `src/refmatrix/`, `eval/`, `tests/` **L234:** `adr-gate.sh` becomes a PostToolUse unit. | T; small: files and fixtures | I1.b for the `loaded` rows; the nested files after 29.5, or re-pointed by 29.6 | rides window 2 or a release | specced (L248): [[task-I1.f-rules-and-nested]] (9 AC, 4 mutations); **approved** (L249: Q82 = a) | L222, L226, L229 |
| I1.i | A | **The context-effectiveness review:** the read-only verb `rmx review context` (CLI and MCP adapters) over the instruction ledger, the recall events, the roster bands, the PRIMER read, the always-on bytes and the active practice with its amendments; `workflow/context-reviews.md` and the row skeleton; the SessionStart review-due line. Its first run is I1.h's before-reading; the context review's two checks (L225, Q63 = a), units on I1.e's runner (Q81 = a, L249) | T; medium | I1.b (the ledgers); I1.e (its two checks); before I1.h | — | not specced | L225, L226, L229 |
| I1.h | A | **Shrink always-on** (last): `CLAUDE.md` to principles and pointers; the profile un-imported; the PRIMER kept at its size and measured, a low reading opens an improvement task, never a cut (L224); the `MEMORY.md` index rule; `encoded-as` edges on the re-homed memories; **21.4 R4** (moved in from row 14, L226); the census re-count | T; medium | I1.c to I1.g; I1.i's first run; the PRIMER read | rides window 2 or a release | not specced | L224, L226 |
| H1 | A | **cat-herder into `src/refmatrix/templates/`, as agent composition** (L214, merge ruled; L219; re-specced by L226 per ADR 0007 `#distribution` and `#composition`): the builds H1.a-H1.g below ([[plan-32-retriage-2026-11-24#h1-tasks]]); the template tree in plugin layout; `install-hooks --check` is the parity gate (in I1.b); upgrade = diff, backup, replace (no three-way merge, L226); roster and detected stacks in `.claude/rmx-hooks.json`; F6, F2 folded. Not a build: the baseline security audits in the other repos, riskiest first, the lead's on the user's go per repo, after H1.e (L219) | P, then T | — (B1's package `d0598dc9` and ADR 0007's acceptance, L226, are met) | H1.f: the user's go per repo | admitted; re-specced as H1.a-H1.g (L226); next: H1.a (waits on nothing), specced just in time; **H1.a merged** (`bf9d350d`, bug-319); H1.b and H1.c approved (L271) | L214, L219, L226; [[refmatrix/cat-herder-merge-2026-11-24]] |
| H1.b | A | **Stack-neutral cores:** every role's core in `templates/agents/` (method, consequence rubric, outputs); stack text extracted into the first pack cells (`docker` included, installed nowhere yet); "read your overlay first" leaves; the stack-term guard test with its must-fail case; each core's preamble point for the practice stance (L229); F2 and F6 land here, with I1.a's agent-file edits | T; medium: text and one guard | H1.a | none | **approved** (L271): [[task-H1.b-stack-neutral-cores]] (10 D, 9 AC, 4 mutations; small path, released with H1.c1); **built** (build-h1b, `/Volumes/littlebig/refmatrix-h1b-build`: `1db015c1`, `32210a47`, `d3194211`), RED red-h1b `12a92520`..`5cfc9fa4` merged `59ddf362`: 1 failed, 215 passed, the failure a RED defect (**bug-330**, operator precedence in the missing-core set) fixed `9af4fd77` + planted omission `e7e7f3e1` (merged lane 72 passed), merged `7d8aee03`; verify 41 files at `59ddf362` (1,159 passed + the bug-330 RED defect), all ten RED mutants killed (M8 after RED `402d9690`), final `ab7c0b1a`; **ch-bsd r1 DIRTY** 0B/4G/4S/3M ([[bsd-h1b-r1-ab7c0b1a]]): four untested gate edges (G1-G4), refmatrix facts left in the ch-bsd core (S-2), mock forms in ch-gap-master (S-1); fold: RED `0daeb515` + `43d6ee69` (the `#severity-levels` exemption), build `7c830277`; master merged `b858070c` (683 passed); **confirm-lite GO** 0B/0G/0S/2M ([[bsd-h1b-c1-8c6e77da]]); **merged `de9a610a`**; r1 G1-G4 closed upheld; S3/S4 open on H1.f; merged-master verify at `68b3ad76` 683 passed, 1 skipped (RED files, instruction units, hook wiring, context cost, nine guards). At the deploy: the user's `~/.claude/commands/recall-state.md` reads as drift (one reworded example line), so back it up and run `rmx init --force` | L226, L229 |
| H1.c | A | **Composition and detection:** each pack's `detect:`; the `git ls-files` census; `stacks` and pins in `.claude/rmx-hooks.json`; the generated `skills:` lists; the overlay rendered as `<role>-local`; the preload budget check; `--check`'s three classes and its refusal of a local pack-shaped name; backup before replace; for practice packs, the `practices` flag (default `[tdd]`), the slot-contract check, the stance render, local `amends` / `supersedes` units, local practice packs and the SessionStart line for `practices: []` (L229) **L234:** agent/command drift becomes an `--check` error here, with backup before replace. **L241 (Q78 = a):** per-file semver (`metadata.version`), the install stamp (`metadata.installed_from`), `templates/VERSIONS.json` with its bump guard, and `--check`'s current / stale / local-edit classes with a pending-major line; the spec amends ADR 0007 `#dist-version`. | T; large: `rmx init` / `install-hooks` is a shared path | I1.b | none | **H1.c1 RED done** (L281; `82e11770`, 55 seen failing; merges after I1.c); **H1.c1 GREEN done** (green-h1c1, `/Volumes/littlebig/refmatrix-green-h1c1`: src `4d171f72`..`5ef85937`, summary `1a10931d`, 24/24 mutants killed); RED's bug-335 fix (`6a15082e`, notes `ddb981dc`) merged at `7a24ced3`; 38 cases wait on I1.c's `practice/tdd` pack (`unknown practice(s) tdd`; green on a scratch stand-in), so H1.c1 merges after I1.c; summary update `2bec21af`; verify 165 files on `e1bb210a` (the task branch + I1.c's `37ee67bd` pack) 3,369 passed, 5 failed: bug-297, RED's slug flake **bug-338**, and 3 that clear at the I1.c rebase; **in progress:** the uncomposed `rmx init` regression (it copied no agents; green-h1c1, new 60-min box), bug-338 to red-h1c1; **approved** (L271), split H1.c1 (AC-1-10) → H1.c2 (AC-11-15) → H1.c3 (AC-16-22, waits I1.c): [[task-H1.c-composition-and-detection]] | L226, L228, L229 |
| H1.d | A | **The first packs:** `python`, `shell`, `postgres`, `node` with `node-express`, in that order (L228); each stack pack supplies the practice's parameters (python first) | T; small each | H1.b, H1.c | none | not specced | L226, L228, L229 |
| H1.e | A | **The security auditor:** the canonical core with its surface checklist; the `ch-security-auditor-<stack>` cells; surface declarations in the overlays; the dispatch trigger on the ch-bsd call and the merge backstop check; one clause in `bsd-pass` | T; medium | H1.c; I1.d (`bsd-pass`), I1.e (checks); probe P1 for the trigger's mode | none | not specced | L219, L226 |
| H1.f | A | **Roll out:** the nine consumers, each at a user-gated install window with backups; the hub's nightly list of repos whose context review is overdue (L225, Q63 = a) | lead; live steps | H1.c to H1.e | the user's go per repo | not specced; **L271 clause:** the workflow skeleton, `tune-project.py` and the `.local.md.example` files go into the template and install here; **I1.b2 deferral (ch-bsd i1b2 r1 #s-2):** H1.f also removes the option-off rendering of the instruction entries (or makes it an error) once the last fleet repo has run `install-hooks --apply --instructions …` with `--check` clean ([[deferral_registry#registry]]); **H1.b handoffs (ch-bsd h1b r1 #s-3, #s-4):** each consumer's overlay receives ch-bsd's Assertion Gate Memory sections and memory layers 3-4 where that consumer runs assertion gates, and rules 4/11 reach it through the node cell (the H1.b summary `#handoff` lists the passages); I1.c risk 8 (do the consumers' CLAUDE.md carry the release-branch rule) is answered here from the fleet list before `release-branch-commit` is promoted to the template | L225, L226 |
| H1.g | A | **Archive cat-herder:** a pointer README | P; small | H1.f | none | not specced | L226 |
| P1 | B | **Lean reset follow-through** (L164, L165): (a) **test-suite audit**, read-only: classify every test file (behaviour / source-text / per-round duplicate of a later test / never failed in the last N release logs) and propose deletions and merges with counts; (b) **proportionality review** of every plan and spec still on this queue: cut specs to one page, drop spec-review rounds, re-size proof bands and mutation scope, each cut with a one-line reason; (c) **lints for the mechanical patterns** ([[self-audit#loop]]): measure each candidate's hits on `src/` first (a `daemon.call` left on default retries, `except: pass` / `|| true` / `2>/dev/null` on memory paths, a direct `Store()` open outside the daemon), then build the ones that fire on real defects. **L226:** (c) is re-specced onto I1.e: each candidate is a `check` unit with must-fire fixtures, still measured on `src/` first | P (a) is M-lane, read-only | — | the user approves the deletions and the cuts | admitted (L164, L165, L166); **(a) done**: [[test-suite-audit-2026-11-15]] (not polluted; ~20 deletable tests; ~15 min of waits to cut; build after T0.2/T0.3 merge, they edit the same files); **(b) done**: [[proportionality-review-2026-11-25]] (merged `ecc5596c`; 74 files: 17 leave, 0 trim, 14 rewrite at entry, 43 covered by one ruling; ruling + cuts with the user as Q72-Q77, answered L244) | L164, L165, L226 |
| T0.9 | B | **Test isolation** (L170): (a) Docker probe → (b) Docker lane for the ~312 portable files, 3 containers → (c) the test-daemon kit (`tests/daemons.py`: N real daemons per test, `hold_writer()` / `saturate()` / `stall()` / `stop()` / `kill()`, one shared model worker per process) → (d) the macOS lane on the Mac mini (55 macOS files + the release gate). T1 step 4 builds on (c) | T (spec on P now) | — (stage 2 merged); (d) waits on the mini's setup | the user sets up the mini's tools | **L226:** (b) adds tracked container files, so stack detection installs the `docker` pack here (extracted in H1.b); (b)'s lane text goes in refmatrix's local `lane-verify` skill (I1.d), which should land first. **(a) done, band go:** merged `e5ee1fe2`, **released 0.86.0, deployed 2026-11-25** (L246) ([[t0.9-docker-probe]]: five wheels, outcomes equal on 342 records, r = 1.04, image 4.07 GB compressed, peak 2.2 GiB; three models in the image, not two, since AC a1 needs CodeRankEmbed; CPU-only torch is a size lever for (b)); next: (b) with 3 containers. **approved** (L171; [[task-t0.9-test-isolation]]); D2-D4 = as recommended (the user: "d2-4 agree"): mini down at a major release → the lead runs `--host local` and names it in the summary; a dedicated `rmxtest` user on the mini, no Tart now; `scripts/test-lane-user.sh` retired once (d) is green; the interim mini lane got bug-279 (`nofile`), bug-280 (half-open ssh: keepalives, exit read from the log) and bug-283 (caller's stdin) fixed on 2026-11-15; (d) owns bug-280's open drop cause, bug-281 (no-rg symlink count) and bug-282 (owner-walk tests need a `claude` ancestor) | L165, L170, L226; Q46 |
| A1 | B | **Agent messaging** (L179): (a) diagnose bug-275 (the hub-bus channel push on Claude Code 2.1.325); (b) the agent→lead post for isolated agents (unix-socket HTTP, group `rmxagents`, per-agent token, `agent:<label>` only), replacing the `REPORT.md` poll; (c) the lead→agent subscribe only if (a) revives the push | lead (a); T (b, c) | — | (c) is post-mod (L226) | admitted (L179); **(a) diagnosed 2026-11-18 (docs, not yet re-probed):** the 2026-11-15 probe passed BOTH `--channels server:refmatrix` and `--dangerously-load-development-channels server:refmatrix`; the docs: the bypass is per-entry, a bare `server:` entry is accepted only by the dev flag, so the `--channels` entry was refused (the startup panel's 'server: entries need --dangerously-load-development-channels'); and `-p` ignores the dev flag, so the headless half could never register. The v2 runtime's refusal of servers negotiating MCP revision 2026-07-28 does not apply (`mcp.py` answers `2024-11-05`). **Re-probed 2026-11-18: the push works on 2.1.327** with the dev flag alone, interactive, the project MCP server approved (its prompt defaults to 'Continue without'); bug-275 fixed by procedure. So (c) is live again: isolated agents can be pushed to once their MCP server can reach the hub bus (`rmxtestN` cannot open `hub.sock`, 0600), which is what (b)'s restricted socket would give; bug-288 (the bridge echoes a session's own publications) goes with it. **L226:** (b) is specced as the first route of 24.3's hub unix-socket HTTP surface; (c) is post-mod, with 24.5's `session.receive` and the bus wake | Q50; L179, L226; bug-275 |
| W1 | B | **Model workers** (L180): (d) the two model workers move to their own launchd service (`models.sock`), version-checked by a model-protocol version with a test-enforced bump rule, so a deploy or hub restart no longer cold-starts them; then (c) daemons use that service only (no private fallback, no in-process load; private workers only for daemonless, eval and `RMX_HUB_MODELS=0` runs, chosen at boot); a pending-embeddings backfill runs when the models return; `rmx doctor` names a down models service | T | R1 | none | admitted (L180) | Q51; L180, L226; bug-024, bug-272, bug-278 |
| E1 | B | **Environments from the lock** (L172): rebuild `.venv-eval` from `requirements-dev.lock` (after 29.4 stage 2 merges, with no agent mid-run), then the mini's shared venv and the local slots' borrowed packages; turn the mini's `rmxtest3` into the canary (own venv, newest versions within `pyproject.toml`'s ranges, rebuilt weekly by a launchd job, failures logged as upstream warnings); **plus** a python3.10 on the mini lane: `test_every_src_module_compiles_on_the_declared_floor` skips there (SkipGate, unpinned; green-t03, 2026-11-15), so the declared `>=3.10` floor is checked only on this workstation until it is installed (MacPorts `python310`; the mini's setup is the user's) | lead | — (stage 2 merged); needs no agent mid-run | none | admitted (L172) | Q47; L172, L226; **2026-11-23 additions:** the mini lane venv needs `pytest-timeout` before 29.4a's runner tests run there (L192 (6): the runner refuses without it); **the mini is unreachable since 2026-11-24 ~01:14 (ssh timeout); lanes fall back to the local slots until the user brings it back** |
| T1 | B | **Test hygiene** (L168; [[test-suite-audit-2026-11-15]]): (0) **done `12b534c4`** (built by the isolated-user pilot, L173): a guard test for CLAUDE.md test-discipline rule 1: it fails when `tests/` gains a file named for a round, remedy, bug or RED (`*_r<n>*`, `*remedy*`, `test_bug<N>*`, `*_red*`) outside an allowlist of today's 90 (the four patterns; the earlier 111 also counted `test_task*`/`test_plan*`), and the allowlist only shrinks as (3) consolidates them (the user: "rule 1 yes"); (0b) reword the 66 "when its file is next touched" `tmp_root_allow.json` entries to R5 and shrink the list as files are consolidated (L169 MEH-4); (1) delete 7 detail pins + 2 duplicates, trim 3 assertions; (2) cheap waits, ~60 → ~45 min release suite; (3) per-test coverage run, drop tests with no unique coverage, fold 2-4 variants into parametrized tests; (4) convert the 49 (Q45 = a) patched busy/down tests to a real busy test daemon. Regrouping into `src`-mirroring directories rides 29.5/29.4f | T; small fixes, one agent each | 1 (T0.2, T0.3 merged) | none (Q45 = a) | admitted (L168); isolated agents cleared for steps 1-4 (L176 smoke passed); bug-285 (one line, `stm.pre_prompt_state`) is a candidate for the same lane; `test_t03_*` (3 files) join step 3's renames; **step 1 merged `444c82d9`** (isolated agent, rmxtest1): 5 tests deleted, 2 trimmed, 145 → 140 collected, all green; item 3 (`test_foreground_start_refuses_a_busy_daemon_without_reaping_it`) kept: it holds the only busy-refusal behaviour test, so only its 3 source-text lines are to be trimmed (follow-up); item 9 kept: its 'twin' does not cover the `REFMATRIX_ROOT` leg; the audit's item 6 waits for T0.4 (`test_deferrals_clean.py`); **bug-285 merged `34b3c8ec`** (isolated agent, rmxtest3; RED 2 failed → 93 passed, mutation re-fails); the 41-file verify of both merges on local slot 1 at `34b3c8ec`: 888 passed, 0 failed (`iso-merges-verify.log`); **step 0b merged** (L185; two isolated agents, rmxtest2/3: `fbb92cb6`, + `b2bf3c36`, `2368262a`): every `/tmp` test root moved to `rmx_sandbox.short_root` (63 sites in 43 files, then bug-115's 2 after T0.4), `tmp_root_allow.json` 66 → 1 entry (the sandbox root itself); merged-master verify on the mini at `b2bf3c36` (43 edited files + the 5 repo guards): 870 passed, 0 failed, 0 leaks (`t1-0b-merged-verify.log`; the agents' "1 leak" line came from their pre-bug-292 base), bug-115's at `2368262a`: 29 passed; **item 3 merged `465608ed`** (L187 option 2; isolated agent, rmxtest1, `e74f035c`): the agent stopped rather than trim, since the 3 source-text lines were the only guard on bug-009 (`serve_foreground` gates through `refuse_unsupervised_start`); they are replaced by a behaviour test running `serve_foreground(supervised=False)` in a subprocess on a real busy daemon (typed `busy`, daemon alive, socket kept); mutant (the old bare `elif ping`) fails in 8.6 s, no hang; merged-master verify on the mini 131 passed (`t1-item3-merged-verify.log`), but it missed the wall-clock census (bug-296, fixed `56c0a1b5`: the elapsed bound became a class-A hang guard; 9-guard set 394 passed); the agent's local run also failed `test_relaunch_fleet_relaunches_every_supervised_store` = bug-294 (rich wraps the path at a narrow tty width; passes on the mini); the launcher now steps past Claude Code's post-update first-run screens (bug-287) ; **isolated small fixes merged 2026-11-23** (base `33825985`, merge `8827d3f6`): bug-293 (the stub's reply thread counts a hang-up; unhandled thread exceptions now fail), bug-294 (`relaunch-fleet` / `hub status` paths unwrapped, COLUMNS=40 pinned), bug-298 (test-side: the fixture deleted HF_HUB_OFFLINE before huggingface_hub's first import; production `enforce_offline` correct, proven by mutation); merged-master verify on the local lane (the mini down): 565 passed, 1 skipped, 0 leaks, the 9 guards included (`iso-293-294-298-merged.log`) ; bug-301, bug-300 and bug-302 done (0.85.0 / 0.85.1; moved to [[pop-finished]]) | L165, L168, L226 (keep: step 0's guard backstops the `tests/**` path rule R049); Q43, Q44 |
| 4 | B | **29.4 stage 5: T0.7 + 29.4d** — the clean run on the runner. It is 29.5's baseline and it closes plans 6, 7, 8 and 15. One release point follows. I1.b's thin `cli.py` registration merges before this row's sha or waits for 29.5 (L226) | T | 2, 3, M1 (all done) | none of its own; a hook-drift stop is cleared only by an install window | approved | [[task-t0-suite-trust-sweep#r7-4]]; [[task-29.4-suite-health#r10]]; L226 |
| 5 | B | **Plan-31, the items that do not wait for plan-29:** 31.5 step 0 first (the full-payload capture runs to 400 prompts, plan-31 D2), then 31.3, 31.4, 31.1 (bug-244, bug-255, bug-258) and then 31.6 (bug-251, bug-257; after 31.1, both edit `ingest_gmd.py`) | T, beside 1-4 | its specs approved (L125) | 31.4 changes the upstream GMD linter and one MEMORY-RULES line (plan-31 D10, decided). Any fleet re-derive or reingest 31.6 needs goes to the user (L125) | **31.5 / 31.3 / 31.4 specs approved and merged** (`606c0c83`) (bsd r1 DIRTY → L133, r2 MEH-only GO → L140; D1-D10 decided; D7 applied); 31.1 / 31.6 specs approved and merged (`662abfa8`) (bsd r1 → L139, r2 → L147, r3 MEH-only GO → L149); **31.5 release A merged `655fad9f` + `ba74fe5f`** (bsd-315 r1 DIRTY 0B/4S/6M, [[bsd-315-r1-51bbdfb]] → L178 fold; 11/11 mutations killed; merged-master verify on the mini, 182 files: 3143 passed, 5 failed = bug-281/282 mini-only ×3 + bug-284's stale README hooks table ×2, fixed `10dff1fa`); shipped in 0.85.0 (R0, `0a9896eb`), deployed 2026-11-24. **Code merged so far: 31.5 step 0 only;** 31.3, 31.4, 31.1 and 31.6 are unbuilt (next: 31.3). **L226:** the 31.5 capture is running; a regime is marked at each I1 install window (31.5 R0b.6's before/after split) | L125, L132, L133, L140; [[#decisions]]; [[plan-31-pre-mod-loose-ends#order]]; L226 |
| 6 | B | **29.1** registry triage: every open row ends `fixed`, `scheduled`, `deferred` or `closed`. A row owned by a post-mod task is `scheduled` to it with the note `post-mod` | P, with a short T run | 4 | none | approved | L117 (`P<n>` tracks); [[task-29.1-registry-triage#root]]; L226 |
| 7 | B | **29.5** split the giant modules: ADR 0006 (layout and layering) first; then the `cli` package; then `Store` as mixins in sibling modules. **Alone:** nothing else is in flight, and it is released alone | T, exclusive | 4, 6, S1 (L182) | the merge is a store event (plan-29 D23 = a: export, count, record the loss) and the release is store-changing, so it has its own go | approved | L105, L108, L113, L115; [[task-29.5-split-giant-modules#r9-store-event]]; L226 (I1 work in flight in its window touches none of the four modules) |
| 8 | B | **29.3** (its query half first) ∥ **29.2** (the mypy gate; R7's normalised derive hash; `rmx derive rehash`) → 29.4f (import-derived families) → **29.6** (citations and pins re-pointed, and the instruction units' path globs, L226) | T | 7 | 29.2 R7's release is one announced window with two deploys: A, then `derive rehash`; B, then a re-derive of exactly the edited passes. Each has its own go | approved | L108-L111; [[plan-29-code-quality#order]]; L226 |
| 9 | B | **31.2** purge, vacuum and replay agree about learned evidence (bug-107, bug-247, bug-259, bug-260), with 22.6 R4 | T | 7 | the store write for the existing orphaned rows (plan-31 D14) is the lead's, announced and backed up | **spec approved and merged** (`662abfa8`, L149; D14's reading (a): Q38 = a, L162); code unbuilt | L132; [[#decisions]]; [[#flags]] F5; L226 |
| 10 | B | **Plan-30, with G22 and G30:** 30.0 ∥ 30.5 → 30.1 → 30.2 → 30.3 → 30.4 → **G22** (operational content out of the derivations; after release C) → 30.6 (with **G30**, the `denotes` fold evaluation, folded in). Releases A (30.5), B (30.1-30.3), C (30.4) | T | 8 (plan-29 released) | release B: the fleet-wide `pagerank` re-derive in one announced window, backups first (go given, plan-30 D2); 30.3 moves the adjacency caches to a backup directory (D3). G22: each fleet store's re-derive | approved; 30.6's spec is pending | L116, L117; L60-L74, L128; [[plan-30-materialisation#order]]; [[task-dq1-operational-content-out-of-graph]]; L226 |
| M2 | B | **The cross-partition `rel:` probe:** does a project doc's `rel:` to a memory id bind across partitions? One read-only probe; its answer settles 26.5's twin purge | M | — | none | admitted (L128); no spec | L106, L128; [[plan-review-fable-2026-11-14-memory#s10]]; L226 |
| 11 | B | **T2 memory organisation:** 26.5 (with bug-208, 213, 220) → 26.7 → the 26.6 R3 residual → 26.8 → 26.9 ∥ plan-27 (27.0 → 27.1 → 27.2a, 27.2 → 27.3 → 27.4 → 27.5 → 27.6) | T; a second track beside 10 | 8; 26.5 waits on M2 | 26.8: the `--apply` go, and at AC-8 the MEMORY-RULES text and the forget step ([[#decisions]]). 26.9: per-document approval. Plan-27: the 27.2a conversions, the viascope2 archive, cliquedb at its session boundary. The migration start itself is delegated (L78) | approved; **L226:** one amendment at RED: 26.7's render takes ADR 0007's `#memory-index` rule, and 26.8 AC-8's MEMORY-RULES text goes to the user with the ADR's index text | L1, L9-L13, L37, L47, L55, L63-L66, L78; [[plan-26-memory-organisation#user-gates]]; [[plan-27-memory-fleet-rollout#user-gates]]; L226 |
| M3 | B | **G32, the m1 r2-lite confirm:** a ch-bsd round over the 21.5 measurement corrections (`4b57796..` the four files' head) | M | — | none | admitted (L128); never run | L36, L54, L128; L226 |
| M4 | B | **Meta-level associations, measured before any build** (Q84 = a, L252): search-resolution bridges, co-change, error → fix, decision provenance, staleness, corrections, read depth, and activity mode (Q87 = a, L253), on copies of the existing logs; held-out time split, bands pre-registered; one exploration doc ranking them by measured lift. No `src/` | M | — | none (read-only on copies) | **done** (merged `4ec787e3`; [[exploration-meta-associations]]): none of the eight earns a build. Recall bridges (search-resolution, co-change, error → fix, provenance) all lose to a plain popularity list; staleness underpowered until late December; corrections drop after the kind stratum; read depth: reads cover 11.6% of a large doc's bytes but nothing predicts the section; activity mode (8) = measure more (+0.089 AUC over kind alone, −0.001 over popularity; 3 weak modes; lag median 6 events). Found: only 2.7% of newly opened files had been retrieved; bug-325; bug-326 | L252 |
| M5 | B | **A recency-windowed popularity prior, measured** (Q89 = a, L254): pre-registered against today's scan-prompt on M4's held-out split, per project; a touch is proximity (r12); U1's held-out arm is its later causal check. Nothing built. If M4 candidate 8 reads positive, a mode-predictor bake-off follows here: an HMM / hidden semi-Markov model on the ring's tool-mix vs a local Jev-style one-pass decision model (Q90), subagent `agent_type` as labels; the vendor API is an external call and needs its own user go (`feedback_external_calls_policy`) | M | M4 (one M lane at a time) | none (read-only on copies) | **done** (merged `23361a99`; [[exploration-meta-associations#m5]]): the prior reaches what scan-prompt missed (reach@10 0.135 vs chance 0.016, pass), but a static list does as well as a 7-day window; a 25%-budget blend adds +5.4 pp [+1.5, +10.0] = measure more (under the 2 pp build bar at the lower bound); 92.6% of its items were already held, so any build dedupes; it serves the non-tool mode and code golds only (docs 0/62, memories 0/11). Re-measure with more held-out sessions (U1's data); the mode bake-off stays untriggered | L254 |
| M6 | B | **Retrieval pressure, measured** (Q91 = a, L257): a per-session decayed count of retrievals per item; does it predict the next first touch beyond STM's node score, M5's popularity list and the call's own rank; does it order 10.2's `·held` line better; does a band predict a later Read (tier upgrade); is it just STM restated. Pre-registered, copies only, nothing built; a pass is specced into 10.2's held line | M | M5 (done) | none (read-only on copies) | **done** (merged; [[exploration-meta-associations#m6]]): pressure earns no build. Q1 prediction: adding it lowers every baseline's AUC (vs all three −0.191 [−0.293, −0.084]; 23 positives, read measure more); Q2 held order by pressure +0.118 [−0.038, +0.276], measure more, BUT ordering by STM node score (a reference) reached 0.828 vs rank 0.435; Q3 tier upgrade drop (2 of 166 at band 1.5); Q4 distinct from STM (ρ 0.094) | L257 |
| M7 | B | **What should the author have known?** (Q92 = a, L259): every closed BULLSHIT-level and GATE row labelled `prior` (the earliest artifact that covered the defect) and `reach` (brief / definition / read / injected / not reached), classed retrieval miss / salience miss / check gap / novel; two independent labellers, κ reported; for retrieval misses, whether today's recall on the brief's text returns the prior (the estimate of what I1.g would prevent). Plus the forward columns (small fix, [[agent-brief-bsd-prior-reach]]) | M (+ one small fix) | — | none | **done** (merged `d08acb26`; [[exploration-prior-knowledge]]): κ on class 0.620 [0.445, 0.775] (acceptable band) but 0.54 without the 8-11 rows both settled by the same mutation-gate convention; over the 37 agreed rows retrieval miss 35%, check gap 35%, salience miss 19%, novel 11% (89% had a prior); recall on the author's brief text returns the prior for 3 of 13 retrieval misses (23%), `context` 1 of 13; bug-row priors are reachable only through `context`, never memory recall. Forward columns merged `c313939a` | L259 |
| M8 | B | **The bug registry, reviewed like M7** (Q93 = a, L260): every row seen 2+ times and every row since 2026-10-20 labelled `prior` / `reach` / `class` with M7's rubric; root causes grouped into families; the read-the-registry-first rule tested (a later sibling of an earlier row); `injected` read from `recall-events.jsonl` for lead-found bugs; then forward `prior` / `reach` / `class` columns in the registry and `.claude/rules/bug-registry.md` | M (+ one small fix) | M7 reports with an acceptable κ (the rubric is fixed first if not) | none | **done** (merged `448cf159`; [[exploration-registry-prior]]; L272): κ 0.52 conditional, 68% novel; registry columns and rule applied | L260 |
| M9 | B | **ch-bsd impressions made reachable** (Q95 = a, L264): Part A classifies the 84 impressions by self-audit question and ranks them by citations (feeds R3: the `MEMORY.md` renderer's one folded impressions line becomes ~8 class lines with the top impressions, a `memory_index.py` change by a small-fix agent after the lead tags the files); Part B replays R1 (file-keyed `found-in` edges), R2 (class-keyed injection by role) and R3 on M7's 13 retrieval and 7 salience misses, pre-registered; the winners are specced into I1.g (routing) and 26.9 (tags) | M, then one small fix | M7 (done) | none | **done** (merged; [[exploration-impression-routes]]): R3 index lines reach 8/13 of M7's retrieval misses at 869 B (band build; 4/13 strictly naming the lesson, so lines name ledger bullets); R1 file-keyed 9/13 but placebo 0.47 and 11.6 KB (measure more; the only route to bug-row priors); R2 class-keyed 4/13 (measure more); union 11/13. 27 of 84 impressions and 144 of 309 bullets fit no SA question (measurement validity, test power). **R3 build dispatched** (fix-impidx, [[agent-brief-fix-impression-index]]); the lead writes the class map from `classes-lessons.jsonl`; **R3 build merged `f21b9e91`** (one `MEMORY.md` line per self-audit class, 16/16 mutants killed); the lead wrote the SA-only map `reference/reference_impression_classes.md` (10 classes, 50 lessons, 24 shown at 300 chars; it renders after the next deploy) | L264 |
| M10 | B | **The question behind an answer, as a scan cue** (Q96 = a, L265): offline, on M4's split, scan-prompt recomputed with the product's own code under three cues (prompt / + the resolved Q row / + the last `say` event's terms); reach of the turn's first new touches, empty-call share and bytes, split by prompt family (answer, ack, other); pre-registered; nothing built; a pass is specced into scan-prompt's cue with 10.4's prompt family | M | M9 (one M lane at a time) | none (read-only on copies) | **done** (merged `ff16ad49`; [[exploration-meta-associations#m10-results]]): no answer cue earns a build (L269); M4-M6 readings hold on human turns | L265 |
| 12 | B | **Hook-side items kept before the mod:** 25.3's STM half (no dependency); 25.2 (built only if its R0 replay passes L34's bands, else not built, L43; its R0 reports guardrail-memory uses apart from the rest, L226) → 25.3's helix half (after 25.2 and 10.3). **10.3 (the compaction marker) moved into I1.b** (L226), spec unchanged | T | 8; 25.2's R0 waits on M3; 25.3's helix half on I1.b (10.3's helper) | none of its own: 10.3's PreCompact entry installs in I1's first window (L226) | approved | L16, L19, L30, L34, L41, L43, L54, L226; [[task-25.2-thin-prompt-gate#r0]]; [[plan-32-retriage-2026-11-24#r12]] |
| 13 | B | **T4 bounded writes:** bug-185 → 23.2 → 23.1 (as 23.1b → 23.1a → 23.1c, [[#decisions]]) → 23.3 ∥ 23.5. It adopts bugs 194 and 207 (bug-203 moved to 31.2, L136). Then **bug-218** R1-R7 (its R0, which confirms the `suspected` row, may run any time after plan-29) | T | 8; 23.5's R9 waits on step 11's 26.6 R3 residual (L1) | bug-185: R9's STOP bands and its index build on every fleet catalog. bug-218: the per-store re-orientation `--apply` (L49) | approved; **L183 widens 23.1c (R11):** every `memory_add` is enqueue-and-return, from every caller and scope; with L184's queue-aware reads (get/recall see pending writes); written into 23.1 when it is next; C2 already pulled R11 forward (L226) | L1, L3, L4, L31, L46, L50, L52, L57, L62; L49, L69, L74; [[plan-23-bounded-write-harness#merge-order]]; L226 |
| 14 | B | **T3, after 31.5:** 31.5 steps 1-3: S0b and S1 (measure each block's use), then S2 (cut and tighten): the scan-prompt blocks, and the prompt-recall channel only **after I1.h** (L226) → 21.2 → 21.4 R1-R3 (the gold set, the harness, the ranking fix). **21.4 R4 moved into I1.h** (L226) | T | 5's capture; 12; the recall-channel cut: I1.h | the user approves 21.4's drafted question set (21.4 R4's install window is I1's, L226) | approved | Q27 = b; L51, L226; [[plan-31-pre-mod-loose-ends#t5]]; [[plan-32-retriage-2026-11-24#r14]] |
| 15 | B | **21.5 phase M:** the R12 re-measure on the revised matcher; no `src/` | M | M3; 14 (31.5 feeds it) | the local transcript archive is announced (L53) | approved (rev 4); phase B is frozen | L35, L36, L53, L56; D-Q4; [[task-21.5-tool-used-signal#r14]]; L226 (row 16's evidence; its report-time join is ADR 0007 `#ledger-used`'s method) |
| 16 | B | **The plan-24 freshness revision, to approval** — the last pre-mod step. Its inputs are 31.5, 21.5 phase M, 30.6 and ADR 0007 (L226). It records D1 as superseded (D-Q5), moves the tool-event builder into 24.6, adds the 24.8 R5 rows, and re-probes on the current Claude Code. From ADR 0007 (L226): 24.6's `tool.check` becomes a transport for the compiled table; the design note's four open questions are answered; 24.7 ships skills, commands and hooks, never rules or `CLAUDE.md`, and decides whether the mod registers agents per project with their stack-derived `skills:` lists; 24.8's retarget list loses agent-start context; `skill.prompt` never fired in the probe and needs one | P (no ch-bsd round: L165, L226) | 10, 14, 15; and the tree is final (8, 10) | the user's decisions on what the revision leaves open | not started; plan-24 is `drafting` | L128, L129, L226; [[#flags]]; [[plan-24-mod-transport]]; [[plan-32-retriage-2026-11-24#row16-note]] |
| 17 | A+B | **Mod start:** 24.0 ∥ 24.1, when plan-24 is approved | T | 16 | — | — | L128; L226 |
| 18 | A+B | **After the mod's initial work: re-evaluate every post-mod item** against the mod as built. Each gets keep, re-spec onto the mod's surface, merge or drop, with a one-line reason entered in [[plan-of-plans#rulings]] first. No post-mod item is built before this step | P | the mod's initial work finished | the user's decisions on the verdicts | — | L127, L129; [[plan-of-plans#post-mod]]; L226 (its list is shorter by the re-triage's moves) |
| bug-317 | B | **Route only (L231 (3)):** a plain `rmx memory dedup` on the live dev catalog would fold 403 body-term concepts into their memories (3,826 edges; found by fix-302's dry run on a read-only copy; nobody has run it live). Next: read whether folding GMD body concepts into their memory is dedup's intent or a side effect; [[#freeze-rule]] then places it (admitted if it breaks something live, else `post-mod`) | M; read-only | — | none | open (registry) | L231; bug-317 |
| MB1d | B | **Route only (L231 (3)):** the open GATE `t05-c2-MB1d` ([[bsd-open-findings]]): mutation MB1d (`62da64a6`: the memory_brief op's `exclude_mtypes=brief_mod.EXCLUDE_MTYPES` dropped) survives the verify set, so the exclusion is unpinned. Next: a killing test or an L-row ruling | T (a killing test, one agent) or the lead (a ruling) | — | none | open (L218) | L218, L231; bug-295 |

**After the mod's initial work** (not part of this queue): every post-mod item is re-evaluated
against the mod as built (keep, re-spec, merge or drop) before any is built (L127, L129).
{#queue-after}

### What sequences around 29.5 {#queue-quiet}

29.5 needs `cli.py`, `store.py`, `daemon.py` and `verbs.py` quiet. Read from each spec's Files
section. {#queue-quiet-lead}

| group | tasks | rule |
|---|---|---|
| **Free of the four modules:** may run beside plan-29 at any time, 29.5's window included | M lane: T0.6, G32, the `rel:` probe, 25.2's R0 replay (after G32), bug-218's R0. Build: 31.3 (scripts, `lint-gmd.sh`), 31.4 (`tools/gmd/lint.py`, docs), T0.2 (`conftest.py`, scripts), T0.3 (tests, `eval/`), T0.8 (`telemetry.py`), 29.1 (docs and a checker). P lane: plan-31's spec reviews, 30.6's spec, plan-24's amends notes | no ordering against 29.5 |
| **Edit the four modules and are scheduled before 29.5:** merged before its window opens, or held until after it | T0.4 (`cli.py`, `daemon.py`, `store.py`), T0.5 (`cli.py`, `verbs.py`), T0.7 (`daemon.py`), 31.5 step 0 (`cli.py`, `verbs.py`, with `scan.py`, `telemetry.py`, `composite.py`; no hook command changes, so no install window; `hooks.py` only in the R8 cut), 31.1 (`cli.py`, `daemon.py`, with `ingest_gmd.py`), 31.6 (one method in `store.py`, with `ingest_gmd.py`; after 31.1); I1.b (a thin `cli.py` registration, with 10.3; or held until after 29.5, L226) | all on `master` at step 4's sha, which is 29.5's baseline |
| **Edit the four modules and come after 29.5:** built on the split tree | 29.3, 29.2; 31.2 (`daemon.py`, and `store_removal.py`, which exists only after the split); 30.4 (`store.py`, `daemon.py`); G22 (`cli.py`, `store.py`, `verbs.py`); 26.5, 26.7, the 26.6 R3 residual, 26.9, 27.0; 25.2, 25.3; bug-185, 23.1, 23.3, 23.5; bug-218 R1-R7; 21.2, 21.4; 31.5's cut | none starts its RED before 29.5 merges; 29.6 re-points their citations |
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

**T2 (26.5-26.9, plan-27):** RED starts from `spec-t2-fresh` `3a4d430` merged on the lead's read (L231 (2); no bsd round), never master's text alone; read [[agent-brief-t2-red-notes]] (L138).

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
| 24 | [[plan-24-mod-transport]] | drafting | The mod: 24.0 ∥ 24.1 → 24.2a → 24.2 → 24.3 → 24.4 → 24.5 → 24.6 → 24.7 → 24.8. Specs written 2026-10-20; ch-bsd r6 was DIRTY (0B/1S/1M) and the r7 fold was never confirmed. Its freshness revision to approval is the last pre-mod step; 24.6 takes the tool-event builder; D1 is superseded (D-Q5) | steps 16, 17 | L128, L129; [[bsd-plan24-spec-review-r6-34fedb1]] |
| 25 | [[plan-25-cliquedb-field-report]] | in-progress | 25.2 (bug-165), 25.3 (bug-166). 25.1b (the hook output ladder; bug-182 as R15, bug-224 as R18, plan-2's riders) | 25.2, 25.3: step 12. 25.1b: post-mod ([[#post-mod]]) | D-Q2, L15, L34, L39, L43, L44, L68 |
| 26 | [[plan-26-memory-organisation]] | in-progress | 26.5 → 26.7 → the 26.6 R3 residual → 26.8 → 26.9 | step 11 | L1, L9, L10, L37; `3be7676` |
| 27 | [[plan-27-memory-fleet-rollout]] | approved | 27.0 → 27.1 → 27.2a, 27.2 → 27.3 → 27.4 → 27.5 → 27.6, after 26.8 | step 11 | L10, L13, L78 |
| 28 | [[plan-28-handhold-outcome-experiment]] | approved | 28.1 → 28.2 → 28.3 → 28.4 → 28.5: one leg, the paired re-entry series (L83). It needs 10.2 built, 21.5 phase M reported, G32 clean and bug-216 live. The charter decision (G18) follows its report | post-mod ([[#post-mod]]) | L78, L80, L83, L86-L89; `b1be2e4` |
| 29 | [[plan-29-code-quality]] | in-progress | 29.4 stages 2-5 (stage 0 and stage 1, T0.1', are merged), then 29.1, 29.5, 29.3, 29.2, 29.4f, 29.6. `consolidate.py` is not edited by plan-29; its held rows and one silent handler wait for the next release that changes that file (L110) | steps 1-4, 6-8 | L104-L111, L113, L115, L118, L121-L124, L126, L130; `3b930e4`, `a0c7560` |
| 30 | [[plan-30-materialisation]] | approved | 30.0-30.5 and 30.6 (spec pending; G30 folds into it). It fixes bug-243 (30.4) and bug-246 (30.5). D1-D3 are decided | step 10 | L116, L117, L128; `df75516` |
| 31 | [[plan-31-pre-mod-loose-ends]] | **approved** 2026-11-15 (all six task specs approved: 31.3 / 31.4 / 31.5 by L140, 31.1 / 31.6 / 31.2 by L149; D1-D12 and D14 entered in [[#decisions]], D14's reading open as Q38) | Six tasks: 31.1 bug-244 and bug-255; 31.2 bug-107 and bug-247 with 22.6 R4; 31.3 the bug-242 guard; 31.4 retire the standing lint warnings; 31.5 scan-prompt measured per block, then cut (Q27 = b; bug-256); 31.6 bug-251, one wikilink resolver (Q30 = a). Specs merged (`606c0c83`, `662abfa8`), approved on a ch-bsd MEH-only GO; code merged only for 31.5 step 0 (shipped in 0.85.0). D1-D10 and D14 are decided | steps 5, 9, 14 | L125; [[#decisions]] |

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
   writes (bug-185 → 23.2 → 23.1 → 23.3 ∥ 23.5); 21.2 → 21.4, after 31.5; 21.5 phase M; 22.6 R4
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
| `plan-24-mod-transport.md` | dated amends notes for D-Q5 and L128 on `#decisions`, `#phase-now` and `#phase-held`, and the citation of its `plan-24 · D1` row | **stays:** the plan-24 freshness revision writes them ([[#queue]] step 16) | L38, L128; [[#flags]] |
| `task-26.5-memory-organise-verb.md` | cite the `plan-26 · 26.5 split` row | **stays:** the split is a proposal with no ruling, and no text in the spec holds it yet | [[#decisions]] |
| `bug_registry.md` rows 164, 181, 167, 174 and the suite figures in `CLAUDE.md` | not edited by hand | **stays:** 29.1 owns them ([[#queue]] step 6) | [[task-29.1-registry-triage#root]] |

## Notes {#notes}

- A plan is **approved** when the plan is approved and its next task has a written spec under
  `workflow/plans/<plan>-tasks/` (Q55 = a, L221). The queue keeps five items specced and approved
  ahead of the head (L232).
- The Complete Plan Gate (see `CLAUDE.md`) still applies before implementing a multi-task plan.
- See `workflow/PLAN_GOVERNANCE.md` for staleness rules and the question-forcing gate.
