---
gmd: "0.1"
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
or from its ledger ([[#ledgers]]) in the same commit. The lead keeps it current.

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
lives in git and the ledgers. {#rule-current-state}

**One home per fact** (plan-35 rule 2, L523): a work item's state lives in its row here.
`handoff.md`, [[release-plan]] and memories link to the row (`[[plan-of-plans#queue]] row 6c`),
never restate it. {#rule-one-home}

rel: implements -> [[plan-35-lean-bookkeeping#rules]]

## Queue {#queue}

**The queue after the 6b triage** (L504-L510): one row per live item. Every open registry row
and every waiting plan task is placed by [[6b-triage]], applied at the user's approval (row
6b); what each release holds is [[release-plan]]'s. No limit on rows in flight (L543 lifts
L352's). One process path ([[process-v2]], ORCHESTRATION `#task`). {#queue-l355}

Each row holds its state, the release it clears in (`release`, L399; ✓ = deployed), its agent
and clone while in flight and its merge sha when merged; the rest is in commit messages and
summaries (L358). The queue head before 2026-12-07 (the L355 cut, the freeze line's order, the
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

| # | item | state | release | refs |
|---|---|---|---|---|
| 1 | **Window 1, ask mode** (I1.c's 15 denies as `ask`) | **installed** (0.89.1); the 7-day count ran 2026-12-07 (19 approved asks, 0 declined, 1 unjoined: `workflow/review-output/stats/window1/asks-2026-12-07.txt`); **next:** the lead judges each ask, and the promotion to `deny` goes to the user with 6b's table, bug-396 and bug-390 with it ([[6b-triage#addendum]]) | 0.94.0, at 6b's approval | L351, L360, L368 |
| 1q | **Nightly code-graph refresh from the hub** (L457, L481; a slice of [[task-17.2-hub-nightly-tick]]; bug-526, bug-527) | **spec approved, needs a revision for L481** ([[task-17.2a-hub-tldr-refresh]], last at arch-1q `0c288d40`): one code source per store (tldr or graphify, recorded per store), the nightly refreshes it, ingest drops the additive graphify layer, a store with no choice is skipped and named (L482); bug-527, bug-530, bug-531, bug-554 fold in (6b triage) | 0.95.0, with plan-17 (6b triage) | L457, Q204, L481 |
| 1r | **Move the code graph to tldr-code** (L461, L463, L465; bug-526): the patched llm-tldr 1.5.2 is live meanwhile (`scripts/patch-tldr.py`, applied and verified; upstream archived, fix on `tangentland/llm-tldr`); tldr-code measured best (6,836 edges, cross-module 1,932, method edges) | **waits for 17.2a** (row 1q; plan-24 completes with 0.93.0): an adapter from `tldr calls` JSON to `_ingest_tldr`'s edges, a pinned install, 17.2a's step revised to `tldr calls` | 0.95.0 with 17.2a (the lead's reading; the triage names none) | L461, L463-L465 |
| 1s | **Read and replace a GMD section by its anchor** (L466): one verb, `<doc-id>#<anchor>`, CLI + MCP twins | **is plan-35's 35.4** (found by 35.0's spec, `#found-1s`): [[task-1s-gmd-section-verb]] (approved L468, arch-1s `b2eaad52`) is 35.4's input, its extent rule now 35.0's (L524); built on 35.0's tooling, first in 0.94.0 (L534) | 0.94.0 (as 35.4, L534) | L466, L468, L534 |
| 1t | **rmx on mem0's eval** (L469, Q214; **parked by L470**, Q215: different problems) | **parked:** mem0's judged score measures chat memory, not rmx's job; the eval is `github.com/mem0ai/memory-benchmarks` (LOCOMO, LongMemEval, BEAM), kept for a later look; rmx is measured by MemAware and the agent-pull baseline | none | L469, L470 |
| 1z | **Memory trust** (L483, L498, [[plan-34-negation]]): negation with teeth (forget, retract, supersede, contradictions, fold) and L471's four rules, rows 1u-1x folded in (honest truncation, constraints kept, commit stamps, fail-closed redaction) | **plan approved; split (L508):** 34.1 and 34.2 (approved) ride row 6b's release; slices 1b, 1c, 2b, 2c, 3-7 specced beside row 7, built after 6b beside row 7's build | 34.2 in 0.94.0; 34.1 in 0.95.0 (L549); the rest after 6b | L471, L483-L499, L508 |
| 1o | **Log, event and storage consolidation and garbage collection** (Q196 = a, L444) | **plan approved (L535)**: [[plan-33-consolidation-and-gc]]; **33.1's and 33.2's specs approved** (arch-331 `0b0599fa`, `8af677f0`, `09913437`: bug-248 in 33.1; Q289's rotation, L537; the daemon's segment close raises the rotate event, with `rollup`, `limits` and `summary` its subscribers, L538, L540); rev-specs' 12 items folded (`3ad7a5c4`) and the failure-row schema agreed with CF2 (`b7940b55`: `said_total` decides what is new, CF2 merges first, then 33.2's GREEN; 33.2's RED can start now); RED and GREEN first in 0.94.0 beside plan-35, after 0.93.0's deploy | 0.94.0, first (L535) | L444, L449-L455 |
| 3 | **I1.g's GREEN, then window 2** (ask; owner = the I1.g builder, L370) | **placed by the triage** ([[6b-triage#row-3]], L507): I1.g folds into row 7's specs, no rebased GREEN; row 7's spec adopts AC-6b, AC-6c and AC-10, and i1g-early-B1 and G1 close at its merge; window 2 goes with it; applied at 6b's approval | 0.96.0, with row 7 | L343, L357, L369, L507 |
| 6 | **Mod start: the transport** (plan-24, 24.0 ∥ 24.1 → … → 24.8; plugin `rmx`, hooks module only) | **0.92.0 deployed** (tag `rmx--v0.92.0` unpushed). **0.93.0 deployed** 2026-12-07 at `3bec9ab7` (tag `rmx--v0.93.0`, unpushed): the full suite's ten new failures fixed first (fix-0930s, L544; bug-623 found and fixed); daemon, hub and 8 stores on 0.93.0, no new fatal; the fleet's hooks forced to 0.93.0's config (settings backed up, `refmatrix-backup-deploy-0930-20261207-0952`); live checks: 6d `#risk-real` (1) passed (a publish to the idle lead's address started a turn), (2) passed: cliquedb's reply woke the lead at the session's first quiet point (bug-625 withdrawn: 6d D7's at-least-once, as designed), (3) passed: a bus message to idle arch-cf1b's address started its turn (11:06:41); the tool-call-during-a-wait check passed; L3's cleanup done (below, row 6c); 24.0's AFTER run done (after-240 `13754f1d`, bug-607): stood-down entries 3.7-4.6 ms, shell p50 3802 → 1711 ms; the mod's live p95 25784 ms against the shell's 8274 (summarize), prompt recall 503 at its 5 s deadline on 14 of 29 calls (bug-626..629); bug-626 fixed (fix-626 `a68fe477`: the daemon's recall op reads on the snapshot path; the writer only in `_read_with_fallback`'s unbounded fallback, bug-633; the timeout 10 s, L554), live from the next deploy; **0.93.1** (L559: bug-626, bug-208, bug-635) in progress: bsd-0931's pass is NO-GO ([[bsd-0931-933bfa91]]: B1-B3, CLASS-FIX 0931-CF1, bugs 643-646); the lead fixed the texts, red-0931's tests done (`ec281e51`, 26 failing as named; notes `05468d27`), green-0931 dispatched (the two commit checks and S1's docstring); then pass 2, the go / no-go list, the cut, the full suite, the deploy; **next:** bsd-0930b `#live-check`'s `cli.log` row rate, M3 → plan-24 `completed`; the user pushes `main` and the three tags after 0.93.1 deploys (L565) | 0.92.0 ✓ (24.5-24.7); 0.93.0 ✓ (24.8; plan-24's completion pass, L510) | L361, L476-L480, L497, L500-L503 |
| 6b | **Bug-fix release: triage and drain the registry** (L504): every open row (189 on 2026-12-06) either folded into the scheduled item that can own it or grouped by code area into this release's fix groups; with row 1o (plan-33) resolved to cut overhead; the triage also takes [[#queue-stale]] and [[#queue-quiet]] (L506) and row 3 (L507); plan-34's 34.1 and 34.2 ride it (L508); it ends with one placement table for every waiting plan task in [[#plans]] (fold into row 7, its own release after row 7, or retire); **its searches are bounded and one-pass (L521):** a frozen row list, each row placed once, one hop per row, 8 tool calls per row, siblings by Family only, disjoint Family slices per agent, no prior-knowledge research; with plan-33's orphans step, bug-582, bug-583 and the two stray-looking partitions (L513) | **triage done** ([[6b-triage]], tri-6b `b7b36206`, addendum `bb96da56`): 221 rows placed, 77 in 22 fix groups, 0 unplaced; the packaged `dispatch-red-green` skill 2.1.1 (L550, no spec page count) ships with it (the installed copy here is already edited, `cd29710c`: `install-hooks --check` reports it as a local edit until then; never `--force` it back); 0930-CF1's class fix: spec [[task-cf2-generated-config-ahead-of-runtime]] approved (L545; route bodies folded, arch-cf1b); **next:** the user's one approval of its table, with window 1's exit (row 1) and the 1m limits review, after 0.93.0's deploy; then the lead applies it; builds wait for that deploy | 0.94.0, with rows 1o and 35's first three, 26.5, CF2 and 34.2 (L534, L535, L545, L548, L549) | L504-L508, L510 |
| 6c | **Cross-project leaks: verify, then clean up** (the user, 2026-12-06: "we need to verify there are no cross project leaks and if htere are, clean them up") | **audit done** ([[cross-project-leak-audit-2026-12-06]]); L1, L2 and global's L4 cleaned; bug-584 and bug-586 are in 0.93.0 (cut); **L3 cleaned** 2026-12-07 after 0.93.0's deploy (bug-586's class fix live): `forget --kind code|doc` in `sessions-refmatrix` (2,651 code, 13 doc, the 13th written at 0.92.0's deploy) and `sessions-cliquedb` (261 code, 302 doc), project partitions untouched, backup `/Volumes/littlebig/refmatrix-backup-l3-cleanup-20261207-1109`; their `tracked_files` rows go to plan-33's orphans step; L4's rows in project stores, L5 and L6 are G25 in 0.94.0, L5 as plan-33's orphans step ([[6b-triage#addendum]]) | bug-584, bug-586 in 0.93.0; bug-585, 34.1 and G25 in 0.94.0; the cleanups are live steps | bug-556, bug-582..586; L513, L516 |
| 35 | **Lean bookkeeping** (plan-35; the user, 2026-12-06: "the overhead is slowing us down and costing tokens") | 35.1-35.2 merged (POP 61.1 → 53.8 KB; handoff 5.1 → 3.4 KB); **35.0's spec approved** (L536: GMD 0.2 with `gmd-view` and branch-aware lint; arch-350 `30c8239d`, restored after L550 at `4a121eb3`: D4's write contract in full, D3's refusals, attr get/set, D5, D6, A8 and B8-B10; section.py on Python 3.9; branch-aware lint specified as D7 at `886114ae`, Q319-Q321 answered (a), L556); rev-specs' list (L552: 74 gaps over 35.0, 35.3, 35.4, CF2, 33.1, 33.2 and 29b, three cross-spec conflicts, `workflow/review-output/spec-gaps-2026-12-07.md`) sent to each author; 34.2's eight (#t342, merged `3e183f45`) written into 34.2 by rev-specs and the lead's review folded (`0ce2d545`; Q322 = Q323 = a, L559; 34.2 builds after 35.0 merges, both editing `ingest_gmd.py`; its live saving while scan-prompt is paused is prompt_recall's 27 tokens a call; deploy note: moving `ingest_gmd.py`'s regexes, and 35.0's parser edit, change derive code hashes, so every fleet store reads `behind_code` for the gmd and sessions passes after 0.94.0's deploy with no graph change); hist-specs' history diff (L554: 15 lost items over 26.5, 29b, 10.4 and 1s, `workflow/review-output/spec-history-gaps-2026-12-07.md`) sent to the authors; folded and merged: 35.0 (24 items, the lock in D4, D7 settled by L556, L555's risk 1; `08a18f6a`), 35.3 (15; `level` stored as `severity`; D6 cites 35.0's `#d4-lock`, the `--view` alias; R5-R7 kept whole under L555; `0203ccdd`), 35.4 (8; the lock from 35.0 D4; `01c34cf5`), CF2 (9 and the failure-row schema agreed with 33.2, CF2 first; word for word with 33.2's `#d6-cf2` at `a7127ced`); 35.0's 1s test legs (`25c9200f`; the `lint-gmd.sh --view` alias is 35.3 D6's); 26.5's two lost items (AC-9: bug-202's read-only existence check at RED; R1's positive leg; `9de93e5d`); 35.4's spec approved (L546, arch-354 `6c5f5705`; 35.4 is row 1s, task-1s points to it); 35.3's approved (L546, arch-353 `34303411`: ids by path under `workflow/`, `lint-gmd.sh` renders stale views by hand, an `order` attribute) with 35.0's L546 amendment (`#amend-l546`); then the builds, first in 0.94.0, after 0.93.0's deploy | 35.0, 35.3, 35.4 in 0.94.0, first (L534); 35.5 later | [[plan-35-lean-bookkeeping]]; L523, L524, L534, L536 |
| lm | **Agents ask for raises** (L558) | **merged** (chg-limits `e510ceb6`: a one-time near-limit notice at 80%, or one below a small limit; the at-limit deny asks for the shas done, what is left, the amount and why; the brief skill 2.2.0 and 1m's D5 say so); live from the next deploy | 0.93.1 or 0.94.0 | L558 |
| nt | **The nightly full suite** (L559 (3)) | **built** (chg-nightly `dae3d69f`: `scripts/nightly-suite.sh`, `nightly_compare.py` by E line, `lane-mini.sh` slot and venv knobs, the 02:00 plist template; the mini smoke said did-not-run as expected); **live:** the user's go (2026-12-07), `~/.venv-nightly` on rmxtest3 (the pinned shared packages: duckdb 1.5.3, httpx 0.28.1), the LaunchAgent `com.refmatrix.nightly-suite` installed and kickstarted once: its ssh passed Local Network privacy and the first full suite runs on rmxtest3 | live, 02:00 nightly | L559 |
| cc | **The commit-check bug group** (L560): bug-630, 631 (F2, F6), 636-641 | **done** (fix-cc `4cab58c0`, kind: bug fix; fix-cc-r1 436 passed, 1 xfailed bug-399; gmd-lint 2.67 → 1.82 s, the checks 2.82 → 1.82 s, the pre-check wait under load 24-28 → 8.7 s); its `Verb.lane` field accepted, ADR 0008 `#lanes-five` names it before the merge; **merges after 0.93.1's cut** | 0.94.0, first (L560) | L555, L557, L560 |
| sk | **Teammates get their skills** (bug-642) | **done** (fix-642 `c7658488`, code `21cf7649`, kind: bug fix; fix-642-c 108 passed): each generated definition names every preloaded skill to read when its body is missing; a core with skills and no marker is refused (A2, L562); **proposed pull-in** for 0.93.1's go / no-go | 0.93.1 if the user takes it, else 0.94.0 | bug-642, L562 |
| ak | **Agents ask the lead** (L562) | **live** for every dispatch from 2026-12-07 (operating-rules `#asking`, ORCHESTRATION `#asks`, brief 2.2.2); **next:** a tally of the asks per brief and per spec by kind (`A<n> (ask: …)` amendments), a change after 0.93.1 | after 0.93.1 | L562 |
| 36 | **One mechanism for exposing context** (L557; L561: recall intersected with the mode of operation, read from STM; L565: the plan's inputs Q325-Q330, I1.g re-specced now; the user: "we need a unified mechanism/pattern for exposing memories, feedback, impressions, etc at the right time, intelliegntly scoped content selected from the pool of applicable context, and with the ongoing content managed at write time") | **inventory done** (ctx-inv `b0ce754a`, `workflow/measurements/context-exposure-inventory-2026-12-07.md`: 16 mechanisms, 7 pools, 4 packers, 6 ledgers, 5 scope taxonomies; the misses are in subagents (I1.g not installed) and are mostly salience, whose lever is promotion to checks; always-on 83,673 B against ADR 0007's 17,849 B target; 8 questions; bug-642) of every mechanism that puts memories, feedback, impressions, spec lessons, rules, skills or bug history in front of an agent today (its trigger, its selection, its caps, its write-time curation, its misses in OPEN.md's `class` column); then the lead writes the plan; perf-cc's commit-check review done (bug-630, bug-631 explained: the budget is spent before the checks start on a busy daemon; bug-636..641), the hook-limit sweep (L557 (2)) next | to place after the inventory | L557 |
| 29b | **29.5's remainder: split `store.py`; assess and split `daemon.py`, `verbs.py`, `ingest.py`** (L355 (b), L509; ADR 0006, D3 ~3,000 lines) | **spec approved, restored after L550** (arch-295b `ae6bf10b`, merged `c5552945`; L532, Q263-Q270 each (a); ADR 0006's amendment in force; rev-specs' list pending): seven modules over 3,000 lines, `store.py` into mixins, `verbs.py` and `daemon.py` by R0's plan; 26.5's and 35.4's symbols mapped (26.5's rows matched to its redo at `90f63d2c`); rev-specs' six items added at `5208bffb`; hist-specs' eight at `4ee4339e` (29b builds and dry-runs `tools/repoint_citations.py`, R0 14's pin census, deterministic dumps, the restamp stop); 29.6's header and step 3 still say `daemon.py` is not split (stale since L532), for 29.6's next pass | 0.95.0, first, alone (L549): 0.94.0's full suite is its baseline | L355, L509, L510 |
| 6d | **The bus wake** (L527, Q250; Q137's part of A1 (c)): the mod delivers a bus message into the session it is addressed to: the `prompt.submit` wake of an idle session and `rmx_bus_wait`, so a lead or agent is interrupted back instead of polling `mcp__rmx__bus_read` | **merged** (green-6d `acc539d2`; bug-605/606 by fix-605 `458e0924`) and in 0.93.0 (cut); release pass GO ([[bsd-0930b-0586298c]]); **next:** its live check ([[task-6d-bus-wake]] `#risk-real`) after the deploy | 0.93.0 (L530) | L527, L529, L530, Q137, L502 |
| 7 | **The mod work, fully specced before any of it is built** (L361): D1's eleven held items; A1 (c) with the pane (the wake and `rmx_bus_wait` are row 6d's, in 0.93.0, L530); mod-registered agents and the `ch-` → `rmx:`/`rmx-` rename; plugin skills if they take a local override; the `prompt.context` / `session.compact` handoff forms; agent definitions for every role rmx dispatches, so no `general-purpose` agent is used (L362: the prober, the builder and runner being row 4b's (L363); ch-implementer / ch-test-engineer reconciled with L355; effort by role). **A packaged lane runner** (L514): an rmx verb running a committed sha in an isolated local slot (a macOS slot user, else a scratch clone with its own HOME and TMPDIR), the alternate-host backend optional, so the packaged test-first process runs on a fresh install. The move to the mod is one-way: breaking API and DDL changes are expected. **Measured goal (L423): the agent pulls from rmx** (baseline: 59 raw greps, 0 rmx retrieval calls in one session); candidates: the Read/Edit-keyed file pack, grep-keyed hits, eager tool loading; scan-prompt retires if one beats it | specced while row 6b's release is built (after plan-24; L505), taking what 6b's triage routes to it (I1.g by row 3; 25.1b; 21.2 and 21.4); built after 6b and 29b (L509), beside plan-34's later slices (L508) | 0.96.0 (the mod work) | L361, L362, L505, L508, L509 |
| 7a | **The rmx-native agent monitor** (L427 (2)): the hub watches the launch ledger and agent transcripts and pushes a stall into the lead's session through the bus wake (row 6d; `claude/channel` no longer reaches Claude Code sessions since 24.8, L502), with no watch to arm | **to plan** in row 7; its transport, the wake, is row 6d's, in 0.93.0 (L530); row 1g, its prerequisite, shipped in 0.91.0 | 0.96.0, with row 7 | L427, Q137, L527, L530 |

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

The open rows of [[bug_registry#registry]] by code area, as the 2026-12-01 triage kept them (L420); row 6b's triage places every open row again (L504).
One line per code area. A group is a bucket, not a fix group: release
most ~5 rows by mechanism, one owner per code area per release ([[process-v2#bugs]], L370). Rows
a queue row already carries are named in `slot`; every other row is post-mod by the freeze rule
([[#freeze-rule]]) and is re-evaluated against the mod before it is built. {#bug-groups-lead}

| group | area | open | ids | slot / owner |
|---|---|---|---|---|
| A | Store & graph integrity | 21 | 106 107 123 124 151 152 153 154 219 220 221 251 263 265 266 350 372 373 386 423 460 | 31.2: 107 219 266; 31.6: 221 251 265 372 373 386; T2 26.5: 220; refine queue 151-154 is one fix group |
| B | facts.log, replay, replica | 9 | 119 120 121 186 247 248 259 260 262 | 31.2: 247 259 260 262; 16.6: 120 |
| C | Retrieval & query | 14 | 075 086 165 218 223 234 235 236 238 312 313 314 315 323 | PQL/DSL 234 235 236 238 and content terms 313 314 315 323 are fix groups; plan-22: 086 |
| D | rmx grep | 5 | 102 167 180 222 281 | plan-16 16.1-16.5 (post-mod); T0.9 (c): 281 |
| E | Memory, STM & save-state | 13 | 100 103 104 208 213 233 317 320 332 342 343 354 449 | 24.6 (capture in the engine): 103 332; T2 26.5: 208 213; 31.4: 343; route-only: 317; 24.2a's explicit session: 100 |
| F | Daemon & hub | 11 | 099 136 194 203 207 210 226 286 322 426 485 | W1: 286; plan-23: 099 136 |
| G | Budget & latency (verb-side) | 9 | 097 182 185 237 243 246 306 337 429 | 30.4: 243; 30.5: 246; plan-31's bulk GMD ingest: 185 |
| H | CLI errors & env knobs | 10 | 096 125 188 201 232 250 321 355 459 463 | env knobs 188 459 are one fix group |
| I | Generated config, practices, instruction units | 15 | 169 261 324 333 356 390 395 396 438 442 443 444 447 448 480 | **row 1 (window 1, before 2026-12-07): 390 396**; I1.b3: 333; H1.c: 438; H1.d: 442; 31.5: 261; agent-limits dispatch hold (a change): 480 |
| J | Process tooling (checks, scripts, docs) | 20 | 346 371 385 397 399 402 439 445 446 450 451 453 454 455 458 465 468 469 484 486 | **row 3 (window 2): 399**; `seen-failing` 439 453 454 455 is one fix group (454 = open finding 0902-r1-B1) |
| K | Test isolation & suite | 11 | 189 282 289 291 298 305 327 328 339 432 440 | T0.9: 282 289; T1: 291 305 |
| L | Eval harnesses | 2 | 055 471 | **row 6 (24.0's harness HOME): 471** |
| M | Hook text and capture noise | 1 | 483 | 483 (its state reap): post-mod |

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
| 8 | [[plan-8-derived-coverage-notes]] | in-progress | Tasks built; its closing condition (T0.5) is met. Deferral rows 43 and 44 are held with the frozen 19.2 | closes in row 6b's triage (rows 43, 44 re-owned with 19.2) | D-Q6, L48; [[task-t0-suite-trust-sweep#t0-5]] |
| 10 | [[plan-10-injection-dedup]] | approved | rev 5: names-only dedupe of the per-prompt payloads (Q13), no non-human gate (Q10). 10.3, the compaction marker, is built (inside I1.b, L226; `stm.last_marker`). The dedupe itself (10.5 the read-back probe, 10.6 presentation, 10.4 the non-human predicate, 10.2) needs 25.1b and moved post-mod with it; 10.4's three lost items (hist-specs, L554: telemetry's `prompt_family`, a verb parameter or not, stale cites) wait for its next spec pass | 10.5, 10.6, 10.4, 10.2: post-mod (L355), placed by row 6b's triage | L15, L30, L59, L83, L84, L128; `e2010bd` |
| 15 | [[plan-15-derive-impact-tracking]] | in-progress | Tasks built and deployed. Closes on T0.7's clean full-suite run (T0.7's build half and T0.8 are merged) | post-mod (L355), placed by row 6b's triage | D-Q6, L48; [[task-t0-suite-trust-sweep#t0-7]] |
| 16 | [[plan-16-invisible-grep-shim]] | approved | 16.1 → 16.2 ∥ 16.3 → 16.5 → 16.4, and the 16.6 Wave-1 slice. Grep learning stays off until 31.2. bug-081, 102, 167 and 174 close when 16.5 lands (its R3 floor); bug-222 is 16.5 R2's; bug-120 goes with 16.6 R1f. The bug-174 re-measure (30 or more `bre_meta_literal` rows, or 2026-12-31) reports in 16.4 | post-mod (L355), placed by row 6b's triage | L2, L5, L32, L42, L49, L50, L52; [[task-16.4-measurement#r4-reopen]] |
| 17 | [[plan-17-nightly-store-maintenance]] | approved | 23.4 first (its verdict reopens 17.1, L21), then 17.1 → 17.2 (which hosts 26.6's compile tick, L28) → 17.4 → 17.3 (user-gated); 17.2a (the nightly code-graph refresh, POP row 1q) has an approved spec | post-mod (L355), placed by row 6b's triage | L21, L28, L40 |
| 18 | [[plan-18-duckdb-store-maintenance]] | approved | 18.1 built (the catalog measurement, 0.79.0); left: 18.2, 18.3. A real reclaim is refused on a git-tracked catalog (store review D2, L106). 18.1's measurement is re-taken before 18.2's hand runs | post-mod (L355), placed by row 6b's triage | L106; [[plan-review-fable-2026-11-14-store#decided]] |
| 19 | [[plan-19-adaptive-memory-budget]] | approved | Built by other tasks (L14): 19.1 by 25.1 (shipped); 19.3 by 26.7 (built); 19.4 by 26.6 and its R3 residual, its tick by 17.2; 19.5 R1 by 25.1; 19.6 R8a by 10.3 and R5 by 10.6; 19.0 R1 by 25.3. **Frozen** (D-Q3, L26): 19.2, the rest of 19.5, 19.6's phasing, cache and Table C. 19.0's remainder (R0, R2-R7; bugs 100, 103, 104) follows 25.3 (L41) | post-mod (L355), placed by row 6b's triage | D-Q3, L14, L26, L41, L51, L128 |
| 13 | [[plan-13-cross-partition-sweep]] | drafting | **Reinstated, measure first (L513):** 13.0 re-specced for today's tree (no MemAware framing; 13.6 dropped), its question set mined from this repo's own prompts; 13.1-13.5 only on GO | 13.0 (revision 2 approved, L520) on the M lane during row 6b, after bug-586's L3 cleanup (its copy, Q10); 13.1-13.5 with row 7 (0.96.0, L515) | L513; [[plan-13-cross-partition-sweep#rereview-2026-12-06]] |
| 20 | [[plan-20-concept-similarity-eval]] | drafting | 20.1 (labels; needs the user's 50-pair review), 20.2 (after G22 and with bug-216 live), 20.3 (conditional) | post-mod ([[#post-mod]]) | L22, L128 |
| 21 | [[plan-21-agent-context-usage]] | in-progress | 21.1 built (0.80.0); left: 21.2 → 21.4 (pull side), 21.5 phase M (spec rev 3.1 merged). **Frozen** (D-Q3, D-Q4): 21.3 and 21.5 phase B. 21.6 is unblocked (24.6 merged). 21.7 is a drafting row with no spec | post-mod (L355), placed by row 6b's triage | D-Q3, D-Q4, L35, L51, L128; `b1be2e4` |
| 22 | [[plan-22-audited-removal-and-repair]] | approved | 22.6 R4 is built inside 31.2. The rest: 22.1a → 22.2 → 22.5 ∥ 22.6 → 22.3, then 22.1 (needs 16.1). 22.1a walks only registered store roots (store review D3, L106). 22.4 is two deferral rows with no host plan (L22) | post-mod (L355), placed by row 6b's triage | L2, L6, L22, L49, L69, L106 |
| 23 | [[plan-23-bounded-write-harness]] | in-progress | nothing built yet: 23.2 → 23.1 → 23.3 ∥ 23.5. 23.1 closes bug-099, bug-106 and bug-177; 23.5 carries plan-2's #s-3 rider and the `memory_compile` hold (R9). 23.4 is a read-only measurement with an approved op table (store review D4) | post-mod (L355), placed by row 6b's triage; 23.1's three bugs are candidates for its fix groups | L1, L4, L21, L31; [[plan-23-bounded-write-harness#merge-order]] |
| 24 | [[plan-24-mod-transport]] | in-progress | 24.0-24.8 merged; left: 0.93.0 with plan-24's completion pass (L510) | queue row 6 | L476-L502 |
| 25 | [[plan-25-cliquedb-field-report]] | in-progress | 25.2 (bug-165), 25.3 (bug-166). 25.1b (the hook output ladder; bug-182 as R15, bug-224 as R18, plan-2's riders) | 25.2, 25.3: step 12. 25.1b: post-mod ([[#post-mod]]) | D-Q2, L15, L34, L39, L43, L44, L68 |
| 26 | [[plan-26-memory-organisation]] | in-progress | built: 26.2, 26.3, 26.4, 26.6 (but its R3 residual), 26.7 (row 1e), 26.10 (the feedback class map, live); left: **26.5 (`rmx memory organise`) in 0.94.0** (L548; spec approved (L551; ADR-0005 `#marker` amended), redone in full under L552 at arch-265 `a76118a7` (663 lines; `#ledger` accounts for every item of the 2026-11-27 text): AC-1..AC-8, R1-R20, the verb in `verbs.py` and the file work in `memory_organise.py` (ADR 0006 L1/L2), rollback compares with the apply's record, the home memdir's bridge held per plan-27 Q4, a flat-archive rollback returns kept files to their paths, the verb in `_STORELESS_EXEMPT`; bug-208 fixed by fix-208, merged), then the 26.6 R3 residual → 26.8 → 26.9 in 0.98.0; to spec, no owner yet: bug-220's own spec (L551 Q313, released with 31.6) and 26.8's next pass (its lines from before L548 are stale) | 26.5: 0.94.0; the rest: 0.98.0 | L1, L9, L10, L37; `3be7676` |
| 27 | [[plan-27-memory-fleet-rollout]] | approved | 27.0 → 27.1 → 27.2a, 27.2 → 27.3 → 27.4 → 27.5 → 27.6, after 26.8; 27.5 AC-5's "the single-file bridge that 26.5 built" is stale (27.5 builds `--force-rebridge` itself, Q114) | step 11 | L10, L13, L78 |
| 28 | [[plan-28-handhold-outcome-experiment]] | approved | 28.1 → 28.2 → 28.3 → 28.4 → 28.5: one leg, the paired re-entry series (L83). It needs 10.2 built, 21.5 phase M reported, G32 clean and bug-216 live. The charter decision (G18) follows its report | post-mod ([[#post-mod]]) | L78, L80, L83, L86-L89; `b1be2e4` |
| 29 | [[plan-29-code-quality]] | in-progress | 29.4 stages 0-5 and 29.5 merged; left: 29.1, 29.3, 29.2, 29.4f, 29.6, and **29.5's remainder** (POP row 29b, L509: the `store.py` split, D17's assessment of `daemon.py`, `verbs.py`, `ingest.py`; 9,366, 8,269 and 5,326 lines on 2026-12-06 against D3's ~3,000). `consolidate.py` is not edited by plan-29; its held rows and one silent handler wait for the next release that changes that file (L110) | steps 1-4, 6-8 | L104-L111, L113, L115, L118, L121-L124, L126, L130; `3b930e4`, `a0c7560` |
| 30 | [[plan-30-materialisation]] | approved | 30.0-30.5 and 30.6 (spec pending; G30 folds into it). It fixes bug-243 (30.4) and bug-246 (30.5). D1-D3 are decided | step 10 | L116, L117, L128; `df75516` |
| 31 | [[plan-31-pre-mod-loose-ends]] | approved | built: 31.1 (R1-R6), 31.3, 31.4, 31.5 step 0; left: 31.2 (bug-107, bug-247, 22.6 R4), 31.5's cut, 31.6 (one wikilink resolver), post-mod (L355), placed by row 6b's triage. D1-D10 and D14 decided ([[#decisions]]); D14's reading is (a) (Q38) | steps 5, 9, 14 | L125, L140, L149; [[#decisions]] |
| 32 | [[plan-32-instruction-architecture]] | in-progress | built: window 1 (ask mode), I1.a-I1.e, I1.v, H1.a, H1.b, H1.c1-H1.c3; left: I1.g with window 2 (row 3, to row 6b's triage, L507), I1.f, I1.h, I1.i, H1.d-H1.g (post-mod, L355) | rows 1, 3 | L226, L355, L507 |
| 33 | [[plan-33-consolidation-and-gc]] | approved (L535) | Eight steps: 33.1 stop no-op writes (bug-515, bug-517) first; telemetry and working-state retention (60 days, L450); the facts.log gate; the catalog backlog (hand compact after 33.1, L449); orphans and backups on plans 31, 17, 18 (keep two prior releases' backups, L451); the launchd loops. Next: 33.1's and 33.2's RED in 0.94.0 (both specs approved, L537, L538) | POP row 1o | L444; `consolidation-inventory-2026-12-02` |
| 34 | [[plan-34-negation]] | approved | memory trust (L498: rows 1u-1x folded in): 34.1 and 34.2 approved; 1b, 1c, 2b, 2c, 3-7 to spec; two tracks (L499); after plan-24 | queue row 1z | L471, L483-L499 |
| 35 | [[plan-35-lean-bookkeeping]] | approved | 35.1, 35.2 shipped; **35.0's spec approved** (L536, with `gmd-view` and branch-aware lint); 35.3's spec next; 35.4 = row 1s amended, then 35.3's and 35.4's; 35.5 later | 0.94.0, built first (L534) | L523, L524, L534 |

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
  `workflow/plans/<plan>-tasks/` (Q55 = a, L221; specs one page, L165). **The spec window
  (L232):** the five queue items after the one in flight always have an approved spec for their
  next task; when the head moves, the sixth is specced. A window item is a queue row (L233).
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

## Notes {#notes}

- The Complete Plan Gate (see `CLAUDE.md`) still applies before implementing a multi-task plan.
- See `workflow/PLAN_GOVERNANCE.md` for staleness rules and the question-forcing gate.
