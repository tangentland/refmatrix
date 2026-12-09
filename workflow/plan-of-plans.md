---
gmd: "0.2"
id: plan-of-plans
title: "Plan of Plans"
tags: [planning]
metadata:
  node_type: index
---

# Plan of Plans — current state and the queue {#root}

**The single source of truth for what is next and for the state of every live plan** (the user,
2026-11-15: "the source of truth must be the POP"; [[orchestration#pop-truth]]). Every commit
that changes state updates this file in the same commit. A plan or task file's
`metadata.status` **follows** the row here: where the two differ, this file is right and the
file is corrected. This file holds **current state only**. A finished
plan, task, ruling, decision or question is appended whole to [[pop-finished]] and deleted here
or from its ledger ([[#ledgers]]) in the same commit; a finished queue, plan or standalone row is
its record, moved whole by `git mv` to `workflow/finished/pop/<kind>/` (its id kept, so links
resolve) with one line in [[pop-finished]], and never appended (Q306, task 35.3). The lead keeps
it current.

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
user's decisions in [[plan-review-2026-11-13#decisions]]. Answered questions keep
their row in [[ledger-questions]]. Review documents are evidence; none of them holds state this file lacks.
{#evidence}

**A state cell holds the current state only** (plan-35 rule 1, L523): where the item stands, the
next step, and the refs that step needs (a sha, a brief, a spec), in about 400 characters. A
writer overwrites the cell, never appends to it; what was done, by whom and at which earlier sha
lives in git and the ledgers. **A row is a record** (task 35.3, L546): the queue, plans and
standalone tables below are generated views over one record file per row under
`workflow/pop/queue/`, `workflow/pop/plans/` and `workflow/pop/standalone/` (id `pop/<kind>/<row>`,
its one heading's anchor the row id); a row's state is its record's `state` attribute. A view
region is never edited by hand: the next render overwrites it. To change a cell, set the
attribute and render: `tools/gmd/gmd attr set workflow/pop/queue/6.md#6 state="…"`, then
`./scripts/lint-gmd.sh` (by hand it renders every stale view, then checks) or
`tools/gmd/gmd view render workflow/plan-of-plans.md`; commit the record and the POP together.
Rows sort by `order`, a gapped integer no view shows: a reshuffle is one `order` edit into a gap
(`grep -H '^order:' workflow/pop/queue/*.md` lists them); when a gap runs out, renumber the few
records around it. A new row is a new record written from this template, with an `order` in the
gap it goes to, then a render: {#rule-current-state}

```markdown
---
gmd: "0.2"
id: pop/queue/<row>
title: "POP row <row>: <the bold lead of item>"
tags: [pop-row]
metadata:
  node_type: pop-row
---

# <the bold lead of item> {#<row>}

order: <a gapped integer>
item: **<the bold lead>** (<why, the ruling>)
state: <where it stands; **next:** the next step>
release: <the release it clears in>
refs: <the refs that step needs>
```

{#rule-record-template}

**One home per fact** (plan-35 rule 2, L523): a work item's state lives in its row here, which
is its record. `handoff.md`, [[release-plan]] and memories link to the row by its record's full
id (`[[pop/queue/<row>]]`; `[[plan-of-plans#queue]] row 6c` still resolves), never by a stem
alone (`7` and `35` are both queue and plan rows), and never restate it. {#rule-one-home}

rel: implements -> [[plan-35-lean-bookkeeping#rules]]

## Queue {#queue}

**The queue after the 6b triage** (L504-L510): one row per live item. Every open registry row
and every waiting plan task is placed by [[6b-triage]], applied at the user's approval (row
6b); what each release holds is [[release-plan]]'s. No limit on rows in flight (L543 lifts
L352's). One process path ([[process-v2]], ORCHESTRATION `#task`). {#queue-l355}

Each row holds its state, the release it clears in (`release`, L399; ✓ = deployed) and its
merge sha when merged; the rest is in commit messages and summaries (L358). A row changes at
merges and releases, never at a dispatch: who runs what is in the launch ledger and ListAgents
(L610). The queue head before 2026-12-07 (the L355 cut, the freeze line's order, the
tracks and the two groups' run orders) is [[finished-pop-rewrites#queue-head-2026-12-07]]. {#queue-l355-list}

**Lanes.** {#lanes}

- **T, the test lane.** Builds. RED and GREEN are written in parallel littlebig clones; each
  verify run takes an isolated lane slot at a committed sha (`scripts/lane-mini.sh` or
  `scripts/lane-local.sh`; CLAUDE.md `#test-discipline` rule 9). Every release gates on one
  full suite on merged `master`, with ch-bsd over the release range and the flow report, then
  the user's go / no-go ([[process-v2]], L386-L388; [[orchestration#release]]).
- **P, the planning lane.** Specs, spec reviews, bookkeeping. It runs no tests and never waits
  on T.
- **M, the measurement lane.** Read-only runs on copies and review rounds; no `src/`. One at a
  time beside T.
- **Alone or in parallel.** A split of a giant module (29b) runs alone (L509). While the mini is
  away, up to four build at once on the six local slots (L277).

**Slot groups (L285).** A clone is registered in `scripts/lane-groups.conf` when its agent is
dispatched: group A runs on slots rmxtest1-3, group B on rmxtest4-6, and a full suite on
rmxtest7 from one direct subagent ([[orchestration#full-suite]], L286). Group A was plan-32's
instruction chain; what is left of it is placed by the triage (I1.g into row 7, the rest in
0.98.0), so a row runs in group B unless its brief says A. Both groups merge into one `master`
and one release train ([[release-plan]]). Every agent follows [[agent-operating-rules]]. {#groups}

{#groups-body}

<!-- gmd:view from=pop/queue/ cols=@anchor,item,state,release,refs head="#,item,state,release,refs" sort=order,@anchor -->

| # | item | state | release | refs |
|---|---|---|---|---|
| 1 | **Window 1, ask mode** (I1.c's 15 denies as `ask`) | **installed** (0.89.1); the 7-day count ran 2026-12-07 (19 approved asks, 0 declined, 1 unjoined: `workflow/review-output/stats/window1/asks-2026-12-07.txt`); **reviewed** ([[window1-review-2026-12-07]]): 5 right fires, 16 over-blocks in 4 units (scope misread), 8 units silent; limits all keep (lane_runs stops are bug-488's); **L591:** `find-from-root` and `no-skipped-groups` go to `deny` in 0.94.0 (a change); the four over-blocking units stay `ask`, their fixes bug-660 to bug-663 in 0.94.0; **merged** (chg-w1 `5f8e16d3`, kind: change; chgw1-instr2 542 passed with 2 no-git-sandbox failures fixed at `949b9c30`, chgw1-fix 12 passed; the 13 over-blocks replayed: all pass, right fires still ask): the two units at `deny` 2.0.0, bug-660 to bug-663 fixed in code, closed at 0.94.0's deploy (the live hook is 0.93.1); bug-664 open (met, worked around); the promotion to `deny`, with bug-396 and bug-390 ([[6b-triage#addendum]]), goes to the user on its own when ready (L576) | 0.94.0 | L351, L360, L368, L576 |
| 1q | **Nightly code-graph refresh from the hub** (L457, L481; a slice of [[task-17.2-hub-nightly-tick]]; bug-526, bug-527) | **spec approved, needs a revision for L481** ([[task-17.2a-hub-tldr-refresh]], last at arch-1q `0c288d40`): one code source per store (tldr or graphify, recorded per store), the nightly refreshes it, ingest drops the additive graphify layer, a store with no choice is skipped and named (L482); bug-527, bug-530, bug-531, bug-554 fold in (6b triage) | 0.95.0, with plan-17 (6b triage) | L457, Q204, L481 |
| 1r | **Move the code graph to tldr-code** (L461, L463, L465; bug-526): the patched llm-tldr 1.5.2 is live meanwhile (`scripts/patch-tldr.py`, applied and verified; upstream archived, fix on `tangentland/llm-tldr`); tldr-code measured best (6,836 edges, cross-module 1,932, method edges) | **waits for 17.2a** (row 1q): an adapter from `tldr calls` JSON to `_ingest_tldr`'s edges, a pinned install, 17.2a's step revised to `tldr calls` | 0.95.0 with 17.2a (the lead's reading; the triage names none) | L461, L463-L465 |
| 1s | **Read and replace a GMD section by its anchor** (L466): one verb, `<doc-id>#<anchor>`, CLI + MCP twins | **is plan-35's 35.4** (found by 35.0's spec, `#found-1s`): [[task-1s-gmd-section-verb]] (approved L468, arch-1s `b2eaad52`) is 35.4's input, its extent rule now 35.0's (L524); built on 35.0's tooling, first in 0.94.0 (L534) | 0.94.0 (as 35.4, L534) | L466, L468, L534 |
| 1t | **rmx on mem0's eval** (L469, Q214; **parked by L470**, Q215: different problems) | **parked:** mem0's judged score measures chat memory, not rmx's job; the eval is `github.com/mem0ai/memory-benchmarks` (LOCOMO, LongMemEval, BEAM), kept for a later look; rmx is measured by MemAware and the agent-pull baseline | none | L469, L470 |
| 1z | **Memory trust** (L483, L498, [[plan-34-negation]]): negation with teeth (forget, retract, supersede, contradictions, fold) and L471's four rules, rows 1u-1x folded in (honest truncation, constraints kept, commit stamps, fail-closed redaction) | **plan approved; split (L508):** 34.1 and 34.2 (approved) ride row 6b's release; slices 1b, 1c, 2b, 2c, 3-7 specced beside row 7, built after 6b beside row 7's build; **L600 (amends L571):** scan-prompt stays off past 34.2's deploy, back only on the user's word; prompt recall and the curator line get pause switches: chg-sw merged (bsd-350's changeset review GO, S1, S2, M1 folded); **0.93.2 carried it** (L603, deployed; both off). **34.2 merged** (green-342 `52f2e69b`; bsd-342 GO on pass 2, 342-B1 closed `fixed 396dd049`; bug-705..707 fixed; ships in 0.94.0; the after measurement (AC-7) is the lead's from the deploy, with `#corrected-bsd-342`'s numbers) | 34.2 in 0.94.0; 34.1 in 0.95.0 (L549); the rest after 6b | L471, L483-L499, L508 |
| 1o | **Log, event and storage consolidation and garbage collection** (Q196 = a, L444) | **plan approved (L535)**: [[plan-33-consolidation-and-gc]]; **33.1's and 33.2's specs approved** (arch-331 `0b0599fa`, `8af677f0`, `09913437`: bug-248 in 33.1; Q289's rotation, L537; the daemon's segment close raises the rotate event, with `rollup`, `limits` and `summary` its subscribers, L538, L540); rev-specs' 12 items folded (`3ad7a5c4`); the failure-row schema agreed with CF2 (`b7940b55`: `said_total` decides what is new; CF2 merges first, then 33.2's GREEN); **next:** 33.1's RED done (red-331 `2f4375c0`; R5's `apply_log_delta` case a strict xfail on bug-247), its GREEN done (green-331 `8c40228d`: RED's files 115 passed, 1 xfailed; AC-6 (a) 0 outside bug-665, (b) 0.53%, (c) no rise; 20 mutants killed, m02 by GREEN's added test); bsd-331 (`0904a690`, [[bsd-331-8c40228d]]): **HOLD**, B1 (sync unlinks ADR cross-refs after A2) and B2 (sync's keep-in-place leaves stale sub-rows and anchors), OPEN 331-B1/B2/S1; **33.1 merged** (green-331 `47ecb559`: fix round 331b and A6; bsd-331 pass 2 GO, P2-S1 and P2-S2 folded as bug-669, bug-670; bug-671 waits (L599); bug-672 is 0.94.0's deploy step; M1 is bug-666); OPEN 331-B1, B2, S1 closed (fixed `d69e0976`); next: 33.2's GREEN (CF2 merged); M1 is bug-666; 33.2's RED done (red-332 `42a08ac1`); 33.2's GREEN parked (clone `/Volumes/littlebig/refmatrix-green-332` at `9aca6315`, brief `workflow/agents/green-332.md`): CF2 has merged, so it starts now (spec D6); 0.93.1 is deployed, so merges may land | 0.94.0, first (L535) | L444, L449-L455 |
| 3 | **I1.g's GREEN, then window 2** (ask; owner = the I1.g builder, L370) | **placed by the triage** ([[6b-triage#row-3]], L507): I1.g folds into row 7's specs, no rebased GREEN; row 7's spec adopts AC-6b, AC-6c and AC-10, and i1g-early-B1 and G1 close at its merge; window 2 goes with it; applied when the lead applies 6b's table (row 6b) | 0.96.0, with row 7 | L343, L357, L369, L507 |
| 6 | **Mod start: the transport** (plan-24, 24.0 ∥ 24.1 → … → 24.8; plugin `rmx`, hooks module only) | **plan-24 completed** 2026-12-07 ([[plan-24-mod-transport]]). **0.93.2 deployed** 2026-12-08 at `c7977350` (tag `rmx--v0.93.2`; L603, L604: chg-sw's pause switches alone, no full suite): daemon, hub and 8 stores on 0.93.2, `prompt-recall` and `curator` off globally (scan-prompt off since 2026-12-02), the hook-form pauses checked live; the bdep repos' settings keep 0.93.0's 5 s recall line (bug-686, inert while paused). **Next:** the user pushes `main` and `rmx--v0.93.2` | 0.92.0 ✓ (24.5-24.7); 0.93.0 ✓ (24.8; plan-24's completion pass, L510); 0.93.1 ✓; 0.93.2 ✓ | L361, L476-L480, L497, L500-L503, L559, L573, L603, L604 |
| 6b | **Bug-fix release: triage and drain the registry** (L504): every open row (189 on 2026-12-06) either folded into the scheduled item that can own it or grouped by code area into this release's fix groups; with row 1o (plan-33) resolved to cut overhead; the triage also takes [[plan-of-plans#queue-stale]] and [[plan-of-plans#queue-quiet]] (L506) and row 3 (L507); plan-34's 34.1 and 34.2 ride it (L508); it ends with one placement table for every waiting plan task in [[plan-of-plans#plans]] (fold into row 7, its own release after row 7, or retire); **its searches are bounded and one-pass (L521):** a frozen row list, each row placed once, one hop per row, 8 tool calls per row, siblings by Family only, disjoint Family slices per agent, no prior-knowledge research; with plan-33's orphans step, bug-582, bug-583 and the two stray-looking partitions (L513) | **table approved** (L576, on its own) and trimmed by **L577's withdraw pass** ([[6b-withdraw-pass]], merged `7453d7b8`): of 100 items 46 withdrawn, 4 fixed, 50 kept; G2, G6, G10, G13, G15, G16, G19, G21 and G24b dissolved; 207 registry rows open (102 archived); **CF2 merged** (green-cf2 `348c5203`: generated config names only what the runtime has, R1-R14 and bsd-cf2's cf2-B1 round; bug-593 fixed `81efefb7`; cf2-B1 and 0930-CF1 closed on the merge, [[bsd-cf2-e93951db]] and its `#confirm`; C-S1 is bug-723); the packaged `dispatch-red-green` 2.1.1 ships with it (the installed copy, edited at `cd29710c`, reads as a local edit to `install-hooks --check` until 0.94.0 deploys: never `--force` it); **next:** the lead applies the table (each row's placement into its registry row, plan and release); 0.94.0's fix groups re-sorted under L599 (fix at the second sighting): 13 groups, 26 rows, 14 rows wait ([[6b-triage#resort-l599]]), with bug-668 (the duplicate check); they start after 0.93.1's deploy (L576); G4 merged (fix-g4: bug-103, bug-104, bug-233; bsd-331's L448 confirm GO); **G11a merged** (green-g11a `0234d20a`: bug-454, bug-469, bug-685, bug-700, bug-702 fixed; g11a-B1, g11a-B2, 0902-r1-B1 closed after L611's short fix and the lead's 150-merge replay, 0 false stops; bsd-g11a's reports [[bsd-g11a-92b08e4b]] and its pass 2 [[bsd-g11a-92b08e4b#confirm]], merged; MEH bug-716..718); bug-634 merged (fix-634 `64aa31b4`, bsd-634 pass 2 GO, [[bsd-634-f44fe83c#confirm]]; 634-B1..B3 closed; C-M1, C-M2 are bug-708, bug-709); **0940-CF1** (L608, task runs run the repo guards; holds 0.94.0): merged (green-0940cf `d22743ba`; task runs carry the repo guards, `LANE_GUARDS=0` the one opt-out; CLASS-FIX closed `fixed 0252af4f`); **L609**: guards only on the final pre-merge run, earlier runs `LANE_GUARDS=0`; **guard split merged** (chg-guards `e831b2ad`: each guard labelled code or process, added to a final run by what the branch's diff touches, `all` nightly and on master, `0` earlier; saves little until a guard's code reads are traced: 140 of 144 carry `code`); its texts and bug-719 merged (fix-719: every lane start in the background, watched in the turn; lane-verify 5.0.0); bug-720 merged (fix-719 `2cad01cf`: a busy mini falls back to the local lane after 120 s, said on the log's head line); bug-699 and bug-701 merged (chg-sw `8896a0d0`: one report per unreadable switches dir per hook run; master's guards green again); **G8** merged (chg-lc `25905d66`: a limits value of 0 is none allowed, a bad value said once and its key kept; bug-493 allow-listed with its reason), G9 merged (chg-lc `1856ee8d`: a slot reads busy only for lane work); **G1** merged (green-350 `7220124b`: reingest, session ingest and sync --stale exit 1 naming each failed step); **G5** merged (fix-634 `a4ace0b0`: a failed read-store close and every helix drop said and counted; an unreadable ring retried); G11b dissolved (bug-596 does not reproduce at G11a's merge; bug-486 seen once past two releases; both withdrawn); G3 ready (26.5 merged; with bug-721, 26.5's rollback commit, and `verbs._organise_store`'s docstring still naming `rmx daemon start`), G14's bug-448 and bug-592 ready (CF2 merged); bug-371 and bug-599 merged (fix-g23 `b84c1c28`; G23 done, bug-468 withdrawn, L613); G20's live-store steps need the user's go; G24a's bug-322 is measured at the deploy; window 1's promotion (row 1) and the 1m limits review go to the user on their own | 0.94.0, with rows 1o and 35's first three, 26.5, CF2 and 34.2 (L534, L535, L545, L548, L549) | L504-L508, L510, L576, L577, L599 |
| 6c | **Cross-project leaks: verify, then clean up** (the user, 2026-12-06: "we need to verify there are no cross project leaks and if htere are, clean them up") | **audit done** ([[cross-project-leak-audit-2026-12-06]]); L1, L2 and global's L4 cleaned; bug-584 and bug-586 shipped in 0.93.0; **L3 cleaned** 2026-12-07 after 0.93.0's deploy (bug-586's class fix live): `forget --kind code\|doc` in `sessions-refmatrix` (2,651 code, 13 doc, the 13th written at 0.92.0's deploy) and `sessions-cliquedb` (261 code, 302 doc), project partitions untouched, backup `/Volumes/littlebig/refmatrix-backup-l3-cleanup-20261207-1109`; their `tracked_files` rows go to plan-33's orphans step; L4's rows in project stores, L5 and L6 are G25 in 0.94.0, L5 as plan-33's orphans step ([[6b-triage#addendum]]) | bug-584, bug-586 ✓ 0.93.0; bug-585, 34.1 and G25 in 0.94.0; the cleanups are live steps | bug-556, bug-582..586; L513, L516 |
| 35 | **Lean bookkeeping** (plan-35; the user, 2026-12-06: "the overhead is slowing us down and costing tokens") | 35.0, 35.1, 35.2 merged. **35.3 merged** with the migration in one commit (L605, `90fec929`: green-353 code `90c09d46`, 267 records, the seven tables as views; bsd-353 GO on pass 2, 353-B1 closed `fixed 158fb3cd`). **35.4 merged** (`71b748ef`, green-354 `67c7f300`; bsd-354 GO; bug-698 open). **L610** (the user's seven overhead cuts, [[overhead-cuts-2026-12-08]]): cut 2 merged (chg-lc `30568348`: no `lane_runs`/`commits` limit, old keys said once and ignored; live at 0.94.0's deploy); the texts of cuts 1, 3-7 merged (fix-719 `2cad01cf`); L612's cap in the limits hook merged (chg-rounds `a0d52c6f`: past 4 rounds every tool but SendMessage is denied; live at 0.94.0's deploy); L612's and L613's texts merged (chg-texts `09f613cf`: round labels A<n> / Raise / Ruling / Correction; the architect writes a small feature's RED). **Next:** 35.5 later. Deploy note: 35.0's parser edit and 34.2's regex move change derive code hashes, so every fleet store reads `behind_code` for the gmd and sessions passes after 0.94.0's deploy, with no graph change | 35.0, 35.3, 35.4 in 0.94.0, first (L534); 35.5 later | [[plan-35-lean-bookkeeping]]; L523, L524, L534, L536 |
| lm | **Agents ask for raises** (L558) | **in 0.93.1** (chg-limits `e510ceb6`, in the cut `822fe07e`): a one-time near-limit notice at 80%, or one below a small limit; the at-limit deny asks for the shas done, what is left, the amount and why; the brief skill 2.2.0 and 1m's D5 say so; live at 0.93.1's deploy | 0.93.1 | L558 |
| nt | **The nightly full suite** (L559 (3)) | **live** since 2026-12-07 (chg-nightly `dae3d69f`, in the cut `822fe07e`; the user's go): LaunchAgent `com.refmatrix.nightly-suite` at 02:00, slot rmxtest3 on the mini, `~/.venv-nightly` (duckdb 1.5.3, httpx 0.28.1). **First run** (kickstarted, master `7a378697`; `workflow/review-output/nightly/2026-12-07.md`): 887 failed, 3 errors, 6,616 passed in 1 h 44 m, nearly all one cause: `install-hooks` refused the bsd-pass gate's inject unit (its checklist 2,019 B against 2,000 B), so every fixture that compiles units failed; bsd-0931 B1's cut shortened it before the cut (`d19f0623`, 2,019 → 1,910 B), and the units-compile commit check now refuses such a unit; 0.93.1's suite does not show it; **next:** the 02:00 run on `master`, the first comparable baseline | live, 02:00 nightly; in 0.93.1 | L559 |
| cc | **The commit-check bug group** (L560): bug-630, 631 (F2, F6), 636-641 | **done** in its clone (fix-cc at `863fc73a`, master `bf8a5f75` merged in; kind: bug fix; fix-cc-r1 436 passed, 1 xfailed bug-399; gmd-lint 2.67 → 1.82 s, the checks 2.82 → 1.82 s, the pre-check wait under load 24-28 → 8.7 s); its `Verb.lane` field accepted, ADR 0008 `#lanes-five` names it before the merge; **merged** 2026-12-08 after fix-cc-m's re-merge of master (A1; 223 passed, 1 xfailed bug-399, lane fix-cc-m-9f4fa0e4); bug-630, 636-641 fixed `215cd81f`, bug-631 F2 and F6 (F1 with 35.0) | 0.94.0, first (L560) | L555, L557, L560 |
| sk | **Teammates get their skills** (bug-642) | **in 0.93.1** (the user's pull-in, L573; merged `3fd2ad76`: fix-642 `d67b4ea8`, code `21cf7649`, fix-642-d 273 passed at `ff29be44`): every generated definition names each preloaded skill to read when its body is missing; a core with skills and no marker is refused | 0.93.1 | bug-642, L562, L573 |
| ak | **Agents ask the lead** (L562) | **live** for every dispatch from 2026-12-07 (operating-rules `#asking`, ORCHESTRATION `#asks`, brief 2.2.2); **next:** a tally of the asks per brief and per spec by kind (`- **Ruling (ask: …)` entries, L612's labels), a change after 0.93.1 | after 0.93.1 | L562 |
| wh | **Where a bug was seen** (L578, L579, L582, L583, L584): each registry site as `` `<sha>:<path>:<line>` (`<qualname>`) "<line text>" ``, an optional sibling `pattern: /<regex>/`, the root cause `introduced by <sha>` | **ruled** (L578, L579, L582, L583, L584); the prose rule live now (`.claude/rules/bug-registry.md`, the registry's `#new`, ch-bsd's overlay); **measured** (meas-loc, merged 2026-12-07, [[locator-forms-2026-12-07#for-bug-site]]): build the literal, then the structural address (L1 then L2 re-find 455 of 458 surviving lines, never wrong on one); fingerprints optional, a scored candidate only; no `git log -L`, no MinHash sibling finder (a site's qualname already links the pairs it finds); in 0.94.0 `scripts/bug-site.py <path>:<line>` prints a whole site with L1 and L2 (L1's run grows around the site, not only down), the tidy refuses a new row with no site and proves each line text and pattern at its sha, a sweep lists open rows whose literal matches nothing as L577 withdraw candidates (an L2 hit there reads "changed, candidate", never a located site), and its spec **approved** ([[task-wh-bug-site]], arch-wh `382a0e82`, Q1-Q9 (a), the lead's A1; built after 35.0 merges) takes `introduced by` as a `[[commit:]]` edge; site edges wait for 36.9's `[[code:]]` | 0.94.0, with 35.0 | L578, L579, L582, L583, L584, L575, L577 |
| lc | **Lessons become checks at the action** (L580) | **ruled** (L580); **bug-488's fix in (L590):** at the lane limit only a further lane start is denied, one builder; a teammate cannot stop while its own background task runs (bug-487 prevented, not only detected); the post-compaction hook arms the idle watch itself; `pop-in-commit` also requires the named POP row to change; **merged** (chg-lc `04ecf0ae`, kind: change; runs 72, 12, 40 passed); items 2 and A1 act only once deployed (bug-492's class); at 0.94.0's deploy the lead supersedes memory `feedback_runner_lane_limit_plus_one` (brief item 8 is 2.3.2) and closes bug-488; bug-680's fix merged (`1d8cf7c6`, bsd-350 A3 GO); chg-lc's `template-versions` check (bug-635's class guard) is ready at `1a91dbe0` on `fix-680` (680-B2 fixed `d7b17d95`, bsd-350's confirm; M4 folded `c5f8994a`) and merges in the deploy step (680-B1); next: the deploy | 0.94.0 | L580, bug-487, L590 |
| gx | **Make the graph useful and used** (L594, Q347; [[project_intuition_context_butler]]) | **ruled** (L594): an exploration, not a stoplist ticket. (1) **Cull and filter:** filler words hold 7.6% of all links (185 words; 100 missing from `terms.STOPWORDS`, 6.1%); the hubs are BM25 body postings on section nodes (66% of links, `lead` 18%); today's 25% df caps never fire (top hub 8.5% of 90,623 entities). (2) **Rethink `mentions`:** doc-level term counts (cuts section postings 1.67M to 0.92M) vs per-section, with the answer unit and `lead` kept; measured, not assumed. (3) **Usefulness of the traversals we have:** `rmx query` DSL, `neighbors`, `co-occur`, `context --expand`, tldr's call graph and impact, `rmx grep`: what each answers that grep cannot, on real lookups. (4) **Why they go unused:** agents (the lead included) use memory, handoff/save/recall-state and STM, not the code tools; read `cli.log`/`query.log` for who calls what, and find how the right result arrives unasked (push, the butler). (5) **A structural graph** (L597): GMD anchors, `rel:` edges, resolved wikilinks and the call graph only, BM25 and dense as their own methods (today 89% of links are term postings; prose wikilinks are stored as bare anchor-name concepts, not edges). Starter notes: [[exploration-graph-usefulness-and-use]]; **next:** the exploration, scheduled after 0.96.0 (the user, 2026-12-08), its findings to the user before any spec | after 0.96.0 | L594, Q347, L557, L597 |
| 36 | **One mechanism for exposing context** (L557; L561: recall intersected with the mode of operation, read from STM; L565: the plan's inputs Q325-Q330, I1.g re-specced now; the user: "we need a unified mechanism/pattern for exposing memories, feedback, impressions, etc at the right time, intelliegntly scoped content selected from the pool of applicable context, and with the ongoing content managed at write time") | **The scope gate (L614) failed its rule** ([[plan36-scope-baseline-2026-12-08]], rep-scope `95768ed7`): the scoped block holds 11 and 13 of 46 against the unscoped block's 6 and 8 at 2 and 4 KB, paired McNemar p 0.125 and 0.180, so the harness does not support scoping; stale marks and demotion change no reach; the structural graph (GMD edges node to node plus the call graph) is narrow (p99 degree 56 against 421) but holds 7 of 46 priors within 2 hops, and the mentions walk beats it at 4 KB (p 0.02). Under L614, 36.9's and 36.10's scope work stops here; **L615's confirmation** ([[plan36-confirm-2026-12-08]], rep-scope `034fe741`, pre-registered `363973e4`): on 89 rows the split block (strength half + BM25 half, 4 KB) reaches 32 against the unscoped block's 17 (21:6, p 0.0059), the primary passes; it holds without the relabelled rows (p 0.0007) and on the strict 59 (p 0.004), but not on the 43 new rows alone (13 vs 9, p 0.39); scoping is not supported under Holm (S vs B0 p 0.035 and 0.167), so L614's stop of 36.9 and 36.10 stands; no lexical, structural or file graph beats the unscoped block. Next: the user's call on specifying the split block as 36.5's agent-start block. **plan approved** (L566; [[plan-36-context-exposure]], amended by L568-L572); **ADR 0009 Accepted** and a mode reorders (L576); **36.1's spec approved** (the lead, L576). **36.5's replay** ([[plan36-replay-2026-12-07]], rep-365 at `023b8a22`, merged): strength order reaches 11/46 at 2 KB and 13/46 at 4 KB; the pre-registered ranking round (A5) found no single order above that (BM25 8/13, dense 5/7, typed paths and call graph 1/1); strength and BM25 reach disjoint rows (registry priors 0 and 10 of 18); a split block, strength 2 KB plus BM25 2 KB, reads 19/46 at 4 KB post hoc, for 36.5's spec to pre-register and replay; salience misses stay 36.3's ladder. **L581, L582, L585:** every bug, memory and lesson carries a writer-set typed scope from a closed topic list (`code:` with a qualname, `process:`, `mechanism:`, `action:` (applies-when), `behavior:`, `other:` counted and promoted by the curator), each with a fingerprint recorded at write time and drift flagged by the curator; **ADR 0009 `#amend-scope` Accepted** (the user, L589; arch-0009a, 2026-12-07): one or more typed scopes per item from `.claude/scope-topics.md`, `[[code:<path>::<qualname>]]` the code target under every verb, `at=<sha>` (the writer's HEAD, stamped by one recorder; derived from the write date only in the backfill, marked `at-derived=1`) and a per-type `fp` (code: the literal and the structural address, meas-loc), drift computed and delivered with a mark, a backfill by type, new task 36.9 (36.10 if Q345 (a)); Q342-Q345 answered (L588: MinHash measured first, global store out, drift delivered with a mark, the code `# rel:` block in 36.10); **36.9's and 36.10's specs approved** ([[task-36.9-typed-scopes]], [[task-36.10-code-rel-block]], arch-wh `382a0e82`, the lead's review A3 folded, L593's migration as 36.9 D9-D10; MEMORY-RULES edited and the memory dir migrated by the lead after 36.9 merges and 0.94.0 deploys 35.0); **next:** 36.1's RED and GREEN, placed by the plan (builds from 0.95.0, after 0.94.0) | from 0.95.0 (36.1 first) | L557, L588, L589, L593 (36.9: all memories to 0.2) |
| 29b | **29.5's remainder: split `store.py`; assess and split `daemon.py`, `verbs.py`, `ingest.py`** (L355 (b), L509; ADR 0006, D3 ~3,000 lines) | **spec approved, restored after L550** (arch-295b `ae6bf10b`, merged `c5552945`; L532, Q263-Q270 each (a); ADR 0006's amendment in force): seven modules over 3,000 lines, `store.py` into mixins, `verbs.py` and `daemon.py` by R0's plan; 26.5's and 35.4's symbols mapped (26.5's rows matched to its redo at `90f63d2c`); rev-specs' six items added at `5208bffb`; hist-specs' eight at `4ee4339e` (29b builds and dry-runs `tools/repoint_citations.py`, R0 14's pin census, deterministic dumps, the restamp stop); 29.6's header and step 3 still say `daemon.py` is not split (stale since L532), for 29.6's next pass | 0.95.0, first, alone (L549): 0.94.0's full suite is its baseline | L355, L509, L510 |
| 7 | **The mod work, fully specced before any of it is built** (L361): D1's eleven held items; A1 (c) with the pane (the wake and `rmx_bus_wait` shipped in 0.93.0, L530); mod-registered agents and the `ch-` → `rmx:`/`rmx-` rename; plugin skills if they take a local override; the `prompt.context` / `session.compact` handoff forms; agent definitions for every role rmx dispatches, so no `general-purpose` agent is used (L362: the prober, the builder and runner being row 4b's (L363); ch-implementer / ch-test-engineer reconciled with L355; effort by role). **A packaged lane runner** (L514): an rmx verb running a committed sha in an isolated local slot (a macOS slot user, else a scratch clone with its own HOME and TMPDIR), the alternate-host backend optional, so the packaged test-first process runs on a fresh install. The move to the mod is one-way: breaking API and DDL changes are expected. **Measured goal (L423): the agent pulls from rmx** (baseline: 59 raw greps, 0 rmx retrieval calls in one session); candidates: the Read/Edit-keyed file pack, grep-keyed hits, eager tool loading, the enclosing function's local call graph as recall expansion (L586: one hop, resolved edges only, k per function; after bug-659); every recall walk avoids supernodes by degree, one rule beside `DENOTES_TERM_LINKAGES` (L587: 1.5% of concepts hold 63% of links, the largest prose words); scan-prompt retires if one beats it | specced while row 6b's release is built (after plan-24; L505), taking what 6b's triage routes to it (I1.g by row 3; 25.1b; 21.2 and 21.4); built after 6b and 29b (L509), beside plan-34's later slices (L508) | 0.96.0 (the mod work) | L361, L362, L505, L508, L509, L586, L587 |
| 7a | **The rmx-native agent monitor** (L427 (2)): the hub watches the launch ledger and agent transcripts and pushes a stall into the lead's session through the bus wake (0.93.0; `claude/channel` no longer reaches Claude Code sessions since 24.8, L502), with no watch to arm | **to plan** in row 7; its transport, the wake, shipped in 0.93.0 (L530); row 1g, its prerequisite, shipped in 0.91.0 | 0.96.0, with row 7 | L427, Q137, L527, L530 |

<!-- gmd:view-end -->

What is merged for the next release, and what each release holds: [[release-plan]]. The queue table as it stood before the cut is [[finished-pop-rewrites#queue-2026-11-29]]. {#queue-state}

### Releases {#queue-releases}

In its own file: [[release-plan]] (`workflow/releases.md`): the order, the gates and the state of each release, and the contingent setting ([[release-plan#queue-releases-contingent]]).

### Standing rules on the queue {#queue-notes}

Kept from the retired notes (L541); the rest are in [[finished-pop-rewrites#queue-notes-2026-12-07]].

- **Rules plan-29 sets for every later task.** Every later write method joins 29.2's writer
  `Protocol`. A broad `except` already owned by an approved spec is allow-listed with that
  task's id, not pulled into 29.3 (bug-223 by bug-218; bug-123 by 18.3; bug-119 by 17.4).
  29.3's query half lands before 29.2's strict `query`. G22's BEFORE and AFTER are both taken
  after 29.3 ([[plan-review-fable-2026-11-14-queue#p29-4]]).
- **Delegated starts** (L78): plan-27's migration runs when its own preconditions hold, with the
  user told at the start. {#queue-notes-list}

## Open bug groups (L420) {#bug-groups}

**Retired 2026-12-07:** row 6b's triage places every open registry row ([[6b-triage]], approved L576, trimmed by L577's withdraw pass, [[6b-withdraw-pass]]); what each release holds is [[release-plan]]'s. The 2026-12-01 table (L420), as it stood, is in [[finished-pop-rewrites#bug-groups-2026-12-01]]. {#bug-groups-lead}

{#bug-groups-table}

rel: catalogs -> [[bug_registry#registry]]
rel: derives-from -> [[ledger-rulings#rulings]]

## Plans {#plans}

Live plans only: in progress, approved and waiting, dormant, or post-mod. Finished plans (1, 3,
4, 5, 6, 9, 11, 12, 14) and their task specs are in `workflow/finished/plans/` ([[pop-finished#plans]]). The **status** column is the value the plan file's
`metadata.status` carries. **Where** says which queue step holds the remaining work, or that it
is post-mod. {#plans-lead}

<!-- gmd:view from=pop/plans/ cols=@anchor,plan,status,what-remains,where,evidence head="#,plan,status,what remains,where,evidence" sort=order,@anchor -->

| # | plan | status | what remains | where | evidence |
|---|---|---|---|---|---|
| 2 | [[plan-2-hooks-reproducible]] | in-progress | Tasks built. Three riders are open. r9 #s-3 (a write resolves its partition off the lagging snapshot) is 23.5's folded rider. r9 #s-2, #m-4 and r5's rerank-rate rider are 25.1b R16, R17 and R0. The plan closes when all land | #s-3 rides 23.5 (0.95.0); #s-2, #m-4 and the rerank-rate rider fold into row 7 with 25.1b ([[6b-triage#plan-tasks]]) | D-Q6, L51; [[task-23.5-read-path-and-holder-bounds#w1c-rider]] |
| 7 | [[plan-7-longmemeval]] | in-progress | Tasks built; symbolic results reported. Closes on T0.6 (dense and fused re-run) and T0.7, which re-owns its four deferral rows as "no host plan; backlog" | 0.98.0: T0.6, T0.7 closing runs ([[6b-triage#plan-tasks]]) | D-Q6, L33, L128; [[task-t0-suite-trust-sweep#t0-6]] |
| 8 | [[plan-8-derived-coverage-notes]] | in-progress | Tasks built; its closing condition (T0.5) is met. Deferral rows 43 and 44 are held with the frozen 19.2 | retire (6b triage, approved L576): rows 43, 44 stay with frozen 19.2; the row leaves when the lead applies the table | D-Q6, L48; [[task-t0-suite-trust-sweep#t0-5]] |
| 10 | [[plan-10-injection-dedup]] | approved | rev 5: names-only dedupe of the per-prompt payloads (Q13), no non-human gate (Q10). 10.3, the compaction marker, is built (inside I1.b, L226; `stm.last_marker`). The dedupe itself (10.5 the read-back probe, 10.6 presentation, 10.4 the non-human predicate, 10.2) needs 25.1b and moved post-mod with it; 10.4's three lost items (hist-specs, L554: telemetry's `prompt_family`, a verb parameter or not, stale cites) wait for its next spec pass | fold into row 7 (context delivery; [[6b-triage#plan-tasks]]) | L15, L30, L59, L83, L84, L128; `e2010bd` |
| 15 | [[plan-15-derive-impact-tracking]] | in-progress | Tasks built and deployed. Closes on T0.7's clean full-suite run (T0.7's build half and T0.8 are merged) | closes with T0.7's clean full-suite run, 0.98.0 with plan-7 ([[6b-triage#plan-tasks]]) | D-Q6, L48; [[task-t0-suite-trust-sweep#t0-7]] |
| 16 | [[plan-16-invisible-grep-shim]] | approved | 16.1 → 16.2 ∥ 16.3 → 16.5 → 16.4, and the 16.6 Wave-1 slice. Grep learning stays off until 31.2. bug-081, 102, 167 and 174 close when 16.5 lands (its R3 floor); bug-222 is 16.5 R2's; bug-120 goes with 16.6 R1f. The bug-174 re-measure (30 or more `bre_meta_literal` rows, or 2026-12-31) reports in 16.4 | 0.97.0, after 31.2 ([[6b-triage#plan-tasks]]; releases.md does not name it yet) | L2, L5, L32, L42, L49, L50, L52; [[task-16.4-measurement#r4-reopen]] |
| 17 | [[plan-17-nightly-store-maintenance]] | approved | 23.4 first (its verdict reopens 17.1, L21), then 17.1 → 17.2 (which hosts 26.6's compile tick, L28) → 17.4 → 17.3 (user-gated); 17.2a (the nightly code-graph refresh, POP row 1q) has an approved spec | 0.95.0, 23.4 first; 17.2a is row 1q ([[6b-triage#plan-tasks]]) | L21, L28, L40 |
| 18 | [[plan-18-duckdb-store-maintenance]] | approved | 18.1 built (the catalog measurement, 0.79.0); left: 18.2, 18.3. A real reclaim is refused on a git-tracked catalog (store review D2, L106). 18.1's measurement is re-taken before 18.2's hand runs | 0.95.0, 18.1's measurement re-taken first ([[6b-triage#plan-tasks]]) | L106; [[plan-review-fable-2026-11-14-store#decided]] |
| 19 | [[plan-19-adaptive-memory-budget]] | approved | Built by other tasks (L14): 19.1 by 25.1 (shipped); 19.3 by 26.7 (built); 19.4 by 26.6 and its R3 residual, its tick by 17.2; 19.5 R1 by 25.1; 19.6 R8a by 10.3 and R5 by 10.6; 19.0 R1 by 25.3. **Frozen** (D-Q3, L26): 19.2, the rest of 19.5, 19.6's phasing, cache and Table C. 19.0's remainder (R0, R2-R7; bugs 100, 103, 104) follows 25.3 (L41) | 19.0's remainder folds into row 7 and G4; the frozen parts retire unless row 7's candidates need them ([[6b-triage#plan-tasks]]) | D-Q3, L14, L26, L41, L51, L128 |
| 13 | [[plan-13-cross-partition-sweep]] | drafting | **Reinstated, measure first (L513):** 13.0 re-specced for today's tree (no MemAware framing; 13.6 dropped), its question set mined from this repo's own prompts; 13.1-13.5 only on GO | 13.0 (revision 2 approved, L520) on the M lane, ready: L3's cleanup is done (2026-12-07); not dispatched; 13.1-13.5 with row 7 (0.96.0, L515) | L513; [[plan-13-cross-partition-sweep#rereview-2026-12-06]] |
| 20 | [[plan-20-concept-similarity-eval]] | drafting | 20.1 (labels; needs the user's 50-pair review), 20.2 (after G22 and with bug-216 live), 20.3 (conditional) | 0.98.0, with the user's 50-pair review ([[6b-triage#plan-tasks]]) | L22, L128 |
| 21 | [[plan-21-agent-context-usage]] | in-progress | 21.1 built (0.80.0); left: 21.2 → 21.4 (pull side), 21.5 phase M (spec rev 3.1 merged). **Frozen** (D-Q3, D-Q4): 21.3 and 21.5 phase B. 21.6 is unblocked (24.6 merged). 21.7 is a drafting row with no spec | 21.2, 21.4 fold into row 7; 21.5 phase M and 21.6 in 0.98.0; 21.7 retires ([[6b-triage#plan-tasks]]) | D-Q3, D-Q4, L35, L51, L128; `b1be2e4` |
| 22 | [[plan-22-audited-removal-and-repair]] | approved | 22.6 R4 is built inside 31.2. The rest: 22.1a → 22.2 → 22.5 ∥ 22.6 → 22.3, then 22.1 (needs 16.1). 22.1a walks only registered store roots (store review D3, L106). 22.4 is two deferral rows with no host plan (L22) | 0.97.0 ([[6b-triage#plan-tasks]]) | L2, L6, L22, L49, L69, L106 |
| 23 | [[plan-23-bounded-write-harness]] | in-progress | nothing built yet: 23.2 → 23.1 → 23.3 ∥ 23.5. 23.1 closes bug-099, bug-106 and bug-177; 23.5 carries plan-2's #s-3 rider and the `memory_compile` hold (R9). 23.4 is a read-only measurement with an approved op table (store review D4) | 0.95.0: 23.4's measurement first, then 23.1, 23.3, 23.5 ([[6b-triage#plan-tasks]]) | L1, L4, L21, L31; [[plan-23-bounded-write-harness#merge-order]] |
| 25 | [[plan-25-cliquedb-field-report]] | in-progress | 25.2 (bug-165), 25.3 (bug-166). 25.1b (the hook output ladder; bug-182 as R15, bug-224 as R18, plan-2's riders) | 25.2, 25.3 in 0.98.0; 25.1b folds into row 7 ([[6b-triage#plan-tasks]]) | D-Q2, L15, L34, L39, L43, L44, L68 |
| 26 | [[plan-26-memory-organisation]] | in-progress | built: 26.2, 26.3, 26.4, 26.6 (but its R3 residual), 26.7 (row 1e), 26.10 (the feedback class map, live); left: **26.5 (`rmx memory organise`) merged for 0.94.0** (green-265 `c1610b90` with mut-265b's m9, m10; 265-B1 closed `fixed 88bbd8fb`, bsd-265's confirm GO [[bsd-265-d48720ad#confirm]]; c-s1a is bug-721, to G3; bug-710..715 open) (bug-624, bug-213 close there; L548; spec approved (L551; ADR-0005 `#marker` amended), redone in full under L552 at arch-265 `a76118a7` (663 lines; `#ledger` accounts for every item of the 2026-11-27 text): AC-1..AC-8, R1-R20, the verb in `verbs.py` and the file work in `memory_organise.py` (ADR 0006 L1/L2), rollback compares with the apply's record, the home memdir's bridge held per plan-27 Q4, a flat-archive rollback returns kept files to their paths, the verb in `_STORELESS_EXEMPT`; bug-208 fixed by fix-208, merged), then the 26.6 R3 residual → 26.8 → 26.9 in 0.98.0; to spec, no owner yet: bug-220's own spec (L551 Q313, released with 31.6) and 26.8's next pass (its lines from before L548 are stale) | 26.5: 0.94.0; the rest: 0.98.0 | L1, L9, L10, L37; `3be7676` |
| 27 | [[plan-27-memory-fleet-rollout]] | approved | 27.0 → 27.1 → 27.2a, 27.2 → 27.3 → 27.4 → 27.5 → 27.6, after 26.8; 27.5 AC-5's "the single-file bridge that 26.5 built" is stale (27.5 builds `--force-rebridge` itself, Q114) | 0.98.0, after 26.8 ([[6b-triage#plan-tasks]]) | L10, L13, L78 |
| 28 | [[plan-28-handhold-outcome-experiment]] | approved | 28.1 → 28.2 → 28.3 → 28.4 → 28.5: one leg, the paired re-entry series (L83). It needs 10.2 built, 21.5 phase M reported, G32 clean and bug-216 live. The charter decision (G18) follows its report | 0.98.0 ([[6b-triage#plan-tasks]]) | L78, L80, L83, L86-L89; `b1be2e4` |
| 29 | [[plan-29-code-quality]] | in-progress | 29.4 stages 0-5 and 29.5 merged; left: 29.1, 29.3, 29.2, 29.4f, 29.6, and **29.5's remainder** (POP row 29b, L509: the `store.py` split, D17's assessment of `daemon.py`, `verbs.py`, `ingest.py`; 9,366, 8,269 and 5,326 lines on 2026-12-06 against D3's ~3,000). `consolidate.py` is not edited by plan-29; its held rows and one silent handler wait for the next release that changes that file (L110) | 29b in 0.95.0 (row 29b); 29.2, 29.3 in 0.97.0; 29.6 after 29b; 29.1 retires ([[6b-triage#plan-tasks]]) | L104-L111, L113, L115, L118, L121-L124, L126, L130; `3b930e4`, `a0c7560` |
| 30 | [[plan-30-materialisation]] | approved | 30.0-30.5 and 30.6 (spec pending; G30 folds into it). It fixes bug-243 (30.4) and bug-246 (30.5). D1-D3 are decided | 0.95.0, with G30 in 30.6 ([[6b-triage#plan-tasks]]) | L116, L117, L128; `df75516` |
| 31 | [[plan-31-pre-mod-loose-ends]] | approved | built: 31.1 (R1-R6), 31.3, 31.4, 31.5 step 0; left: 31.2 (bug-107, bug-247, 22.6 R4), 31.5's cut, 31.6 (one wikilink resolver). D1-D10 and D14 decided ([[plan-of-plans#decisions]]); D14's reading is (a) (Q38) | 31.2, 31.6 in 0.97.0; 31.5's cut folds into row 7 ([[6b-triage#plan-tasks]]) | L125, L140, L149; [[plan-of-plans#decisions]] |
| 32 | [[plan-32-instruction-architecture]] | in-progress | built: window 1 (ask mode), I1.a-I1.e, I1.v, H1.a, H1.b, H1.c1-H1.c3; left: I1.g with window 2 (row 3, to row 6b's triage, L507), I1.f, I1.h, I1.i, H1.d-H1.g (post-mod, L355) | I1.g folds into row 7 (row 3); I1.f, I1.h, I1.i, H1.d-H1.g in 0.98.0 ([[6b-triage#plan-tasks]]) | L226, L355, L507 |
| 33 | [[plan-33-consolidation-and-gc]] | approved (L535) | Eight steps: 33.1 stop no-op writes (bug-515, bug-517) first; telemetry and working-state retention (60 days, L450); the facts.log gate; the catalog backlog (hand compact after 33.1, L449); orphans and backups on plans 31, 17, 18 (keep two prior releases' backups, L451); the launchd loops. Next: 33.1's and 33.2's RED in 0.94.0 (both specs approved, L537, L538) | POP row 1o | L444; `consolidation-inventory-2026-12-02` |
| 34 | [[plan-34-negation]] | approved | memory trust (L498: rows 1u-1x folded in): 34.2 merged (0.94.0), 34.1 approved (0.95.0); 1b, 1c, 2b, 2c, 3-7 to spec; two tracks (L499); after plan-24 | queue row 1z | L471, L483-L499 |
| 35 | [[plan-35-lean-bookkeeping]] | approved | 35.1, 35.2 shipped; 35.0, 35.3 (`90fec929`) and 35.4 (`71b748ef`) merged, ship in 0.94.0; 35.5 later (queue row 35) | 0.94.0, built first (L534) | L523, L524, L534 |
| 36 | [[plan-36-context-exposure]] | approved | approved by the user (L566); ADR 0009 Accepted (L576); 36.1's spec approved | queue row 36 | L557, L561, L562, L564, L565, L566 |

<!-- gmd:view-end -->

### Standalone tasks {#standalone}

<!-- gmd:view from=pop/standalone/ cols=task,status,what-it-is,where,evidence head="task,status,what it is,where,evidence" sort=order,@anchor -->

| task | status | what it is | where | evidence |
|---|---|---|---|---|
| [[task-t0-suite-trust-sweep]] | in-progress | The suite-trust sweep. It is 29.4's body. T0.1' is merged; T0.2 to T0.8 remain | T0.6, T0.7 in 0.98.0 with plan-7; T0.9 (c) takes bugs 281, 282, 289 ([[6b-triage#plan-tasks]]) | L48, L121-L124, L126; `0e55687`, `a0c7560` |
| [[task-bug185-bulk-gmd-ingest]] | approved | Bulk GMD ingest; it also fixes bug-186 and bug-221 and emits bug-216 R13's events | 0.97.0 | L3, L4, L46, L50, L52, L57, L62; `327703d` |
| [[task-bug218-reinforcement-edge-direction]] | approved | Reinforcement reads its edges in one orientation; hosts bug-223 | 0.97.0 | L49, L52, L69, L74; `0a40f4b` |
| [[task-dq1-operational-content-out-of-graph]] (G22) | approved | `workflow/`, save-states and digests stay in the partition and leave the derivations (D-Q1, Q8 = a, Q9) | 0.97.0, after plan-30 release C | L60, L61, L65, L67, L69, L71, L74, L128 |
| [[task-bug216-denotes-fold-evaluation]] (G30) | approved | Per-type evaluation of the `denotes` PageRank fold; a measurement, folded into 30.6 | folded into 30.6 (0.95.0) | L7, L29, L128; `b1be2e4` |
| G32, the m1 r2-lite confirm | admitted | A ch-bsd confirm of the 21.5 measurement corrections; no spec file | 0.98.0 measurements | L36, L54, L128 |
| the cross-partition `rel:` probe | admitted | One read-only probe; no spec file | 0.98.0 measurements | L106, L128 |
| [[task-agent-start-context]] | drafting | A generated agent-start hook (Q15) | folds into row 7 with I1.g (row 3, L507) | L85, L226 |
| [[task-linked-readonly-store]] | drafting | A `.refmatrix` symlink in a clone makes a linked, read-only store (Q16 a); usage is measured first (queue review D2) | retire (6b triage, approved L576): subagents read through `scripts/rmx-master` and the read-only mod tools | L88, L106, L128 |

<!-- gmd:view-end -->

## Retired sections (2026-12-07, L536, L539, L541, L542) {#retired}

The pre-mod freeze, the post-mod lists, the open flags and the 2026-11-15 pending bookkeeping
are retired: every item is placed by [[6b-triage]] (its plan-task table, stale points and
`#addendum`), and the full text is in [[finished-pop-rewrites#pop-tail-2026-12-07]]. Their
anchors stay here so links resolve. {#retired-lead}

- **Pre-mod freeze** (2026-11-15): over; the mod is plan-24, completing in 0.93.0. {#freeze}
- Its admitted list: placed by the triage. {#freeze-list}
- Its rule (nothing else before the mod): ended with the freeze. {#freeze-rule}
- Its spec branches merged 2026-11-15: as archived. {#freeze-specs}
- Its L128 amendment: as archived. {#freeze-amended}
- **Post-mod lists:** placed by the triage. {#post-mod}
- The L355 cut's list: placed by the triage. {#post-mod-l355}
- The earlier admissions: the held ideas fold into what edits their code first (L536). {#post-mod-earlier}
- The freeze rule's groups (plan-8 rows 43-44, the old backlog): placed by the triage. {#post-mod-rule}
- **Open flags:** retired. {#flags}
- F5 (31.2 folds 22.6 R4, which names the 16.6 slice): checked at 31.2's RED in 0.97.0, where
  plan-16 also lands. {#f5}
- The plan-24 start note: done. {#p-notes}
- **Pending bookkeeping (2026-11-15):** done or superseded (29.1 retired by the triage). {#pending-bookkeeping}
- Its file-status table: superseded. {#pending-status}
- **Tracks** (T0, T2-T6; L539): retired; every item is placed by the triage, and 29.1, which
  was to write a track into each registry row, was retired by it. The table is in
  [[finished-pop-rewrites#tracks-2026-12-07]]. {#tracks}
- Its rule (a bug's track is its owning task's, L8): ended with the table. {#tracks-lead}
- **The queue's after-mod, quiet-window and stale-point sections** (L541): done or placed by
  the triage; full text in [[finished-pop-rewrites#queue-notes-2026-12-07]]. {#queue-after}
- The quiet window around 29.5: obsolete (29.5 shipped in 0.90.4); its one rule is 29b's
  (L509), [[6b-triage#queue-stale-outcome]]. {#queue-quiet}
- Its group table: as archived. {#queue-quiet-lead}
- The known stale points: each folded, done or obsolete in [[6b-triage#qs-table]]. {#queue-stale}
- Their review rows: as archived. {#queue-stale-lead}
- **The queue head before 2026-12-07** (L542): the L355 cut, the freeze line's order, the tracks
  and the groups' run orders; [[finished-pop-rewrites#queue-head-2026-12-07]]. {#queue-lead}

## Dormant and held {#dormant}

| item | state | reopens when | evidence |
|---|---|---|---|
| 22.4 and the two merge entry points | deferral rows, no host plan | plan-20 produces a merge signal | L22 |
| `consolidate.py`'s six declared rows and one silent handler | held | the next release that changes that file's behaviour | L110; [[task-29.3-converge-shapes#c-pass-rows-held]] |
| bug-088, bug-101 (suite reach to live sockets) | deferred by the user | the user un-defers them | [[plan-review-2026-11-13#f8]] |

## Status lifecycle (files follow this file) {#status-lifecycle}

```
drafting → approved → in-progress → completed
```

- **drafting** — being designed; not every task has a spec.
- **approved** — the plan is approved and its next task has a written spec under
  `workflow/plans/<plan>-tasks/` (Q55 = a, L221; a spec as long as the work needs and concise, L550). **The spec window
  (L232):** the five queue items after the one in flight always have an approved spec for their
  next task; when the head moves, the sixth is specced. A window item is a queue row (L233).
- **in-progress** — at least one task has shipped and at least one remains.
- **completed** — done. The plan's row is its record (`workflow/pop/plans/<n>.md`, task 35.3):
  it moves whole by `git mv` to `workflow/finished/pop/plans/` (its id kept), with a render and
  one `#entries` line in [[pop-finished]], and is never appended (Q306); the plan file, with its
  `-tasks/` folder, moves to `workflow/finished/plans/` with `status: completed` (CLAUDE.md
  `#plans-pre-written`, 2026-11-26).

A plan can also be **dormant** ([[#dormant]]) or **post-mod** ([[#post-mod]]); those are
positions, not `metadata.status` values. The stage is set **here first**, in the row's status
column; the plan file's `metadata.status` is then edited to match, in the same commit. Links are
by doc id, so a moved file never rots one. {#status-lifecycle-body}

## Ledgers: rulings, decisions, questions {#ledgers}

Each ledger has its own file since 2026-11-26 (the user, 2026-11-26: "we need to move decisions, questions, and ledgers to their own files"). The rule is [[orchestration#ledgers]]: a ruling, plan decision or question is entered in its ledger before any plan is amended, and the queue above cites it by id.

### Rulings {#rulings}

`L<n>`, L125 on: [[ledger-rulings]] (`workflow/ledgers/rulings.md`).

### Plan decisions {#decisions}

`plan-N D<n>`: [[ledger-decisions]] (`workflow/ledgers/decisions.md`).

### Questions to the user {#questions}

`Q<n>`, with the next id and the open ones: [[ledger-questions]] (`workflow/ledgers/questions.md`).

## Notes {#notes}

- The Complete Plan Gate (see `CLAUDE.md`) still applies before implementing a multi-task plan.
- See `workflow/PLAN_GOVERNANCE.md` for staleness rules and the question-forcing gate.
