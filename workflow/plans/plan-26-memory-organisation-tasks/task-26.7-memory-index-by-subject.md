---
gmd: "0.1"
id: task-26.7-memory-index-by-subject
title: "Task 26.7: build plan-19's task 19.3 — MEMORY.md grouped by compiled subject and folded by value — over the type-folder layout"
tags: [task, plan-26, memory-index, subjects, budget, plan-19]
metadata:
  node_type: task
  status: pending
  plan: plan-26-memory-organisation
  updated: 2026-11-27
---

# Task 26.7: build 19.3 {#root}

> Plan: [[plan-26-memory-organisation]]
> Status: Pending
> Depends on: [[task-26.1-layout-module-and-index-walk]], [[task-26.6-compile-subject-hygiene]]
> (live subjects, the `stale` mark), task 23.0 (sandbox; done). It does NOT wait on 19.2: see
> [[#plan-19-delta]]. Since rev 3 (2026-11-13): task 25.1 rev 7 merged, which ships in 0.83.0
> ahead of this task by user decision D-Q2 ([[plan-review-2026-11-13#d-q2]]); AC-E runs its pack.
> The 26.6 R3 residual follows this task ([[task-26.6-compile-subject-hygiene#r3-residual]], L1).
> Freshness, 2026-11-15 ([[#rev-note-fresh]]): 25.1 rev 7 is deployed (0.83.0), so AC-E runs
> against shipped code. The live refmatrix memdir is still flat, so AC-0's organised copy is made
> in the sandbox.
> Amended 2026-11-27 ([[#amended-2026-11-27]]): ADR 0007's index rule changes four of 19.3's
> rules ([[#adr-0007-delta]]); the cap stays 24,000 here and drops at I1.h (Q112 = a).

rel: part-of -> [[plan-26-memory-organisation]]
rel: realizes -> [[task-19.3-subject-tiered-index]]
rel: depends-on -> [[task-26.6-compile-subject-hygiene]]
rel: depends-on -> [[task-26.1-layout-module-and-index-walk]]
rel: depends-on -> [[task-25.1-recall-hook-byte-budget#r4]]
rel: derives-from -> [[plan-review-2026-11-13#d-q2]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#memory-index]]

**Amended 2026-11-27 (spec alignment).** align-r11-13 read this spec against `master` `34607998`.
L226 gave it one amendment at RED: the render takes ADR 0007's `#memory-index` rule. The lead
ruled in L301 and the user answered Q112. What changed, each at its own site:
- 19.3's rules are no longer taken verbatim: four delta rows follow ADR 0007's rule (L226):
  [[#adr-0007-delta]];
- the cap is a parameter and stays at 24,000 in this task; I1.h lowers it once the units exist,
  and the shrink guard's one-time allowance is specified here (Q112 = a): [[#cap]];
- the impression class lines (M9 R3) are kept and counted against the budget: AC-A2;
- AC-0 runs on a committed synthetic organised memdir, and the live copy is one recorded
  measurement at RED (L301; `#test-discipline` rule 9, L275): AC-0;
- `--check-reach`'s tests extend `tests/test_memory_index.py`; no second file is created
  (`#test-discipline` rules 1 and 2): [[#files]].

The revision rounds below are history and are not edited. {#amended-2026-11-27}

rel: derives-from -> [[spec-alignment-2026-11-26#rows-11-13]]

## Requirements {#requirements}

Plan-19's approved task [[task-19.3-subject-tiered-index]] already specifies the subject-grouped
index:
- one block per LIVE compiled subject, with a `--subject <slug> --k <n>` command that returns
  every member;
- value order;
- folding by value, in tiers;
- executed reachability (`rmx memory index --check-reach`);
- curated hooks preserved;
- a score snapshot;
- an atomic, locked write of the index triple.

This task builds 19.3. Its R1-R8, ACs and mutations are this task's requirements verbatim, except
for the delta below and, since 2026-11-27, the four rows of [[#adr-0007-delta]]. The round-0 shape ("one `## label (N)` header per subject") is withdrawn,
because plan Q6 defers to 19.3.

### What is built from 19.3, and what differs {#plan-19-delta}

| 19.3 item | here | difference |
|---|---|---|
| R1 subject block (live subjects only; stale ones hidden per 19.4 R5) | built | Subjects of scope `pattern` (26.6 R-A) are excluded from a project memdir's index. They belong to the impressions layer (26.9). |
| R2/R3 value order, tiered fold | built | Until 19.2 lands, scores are 19.3 R7's VIRTUAL scores, computed from files alone. When 19.2 lands it supplies real scores through the same snapshot input, and 26.7's code does not change. |
| R4 operational reachability + `rmx memory index --check-reach` | built | none |
| R5 subjects/scores source (replica op outside the daemon; writer store inside) | built | none |
| R6 hooks preserved | built on 26.1's id-keyed hooks | Hooks are keyed by memory id, not path, so they survive the 26.5 moves (B4). This amends 19.3 R6. |
| R7 score snapshot | built | Virtual scores until 19.2 (above). |
| R8 atomic, locked triple | built | 26.1's carried-prose block is part of `MEMORY.md` inside the triple. |
| (new) the type-folder layout | entries link `feedback/x.md` etc. via 26.1's walk | not in 19.3 |
| (new) carried prose and the content guard | from 26.1 AC-5/AC-6 | not in 19.3 |

**What plan-19's owner records when this lands** (plan-19 files are not edited here):
- 19.3 is realized by task-26.7;
- the score source stays open pending 19.2.

### ADR 0007's index rule: four more differences (amended 2026-11-27) {#adr-0007-delta}

ADR 0007 `#memory-index` says: "A memory superseded by another, or encoded as a unit, has no index
line", and the never-fold-feedback rule "inverts once the unit exists". That changes 19.3 in four
places (L226). A **no-line memory** below is one with an inbound `supersedes` edge, or with its
own `rel: encoded-as` edge.

| 19.3 item | 19.3 as approved | here |
|---|---|---|
| R1, the entry set | every memory has a line, or is behind a fold | a no-line memory has no index line: not in a subject block, not on a type line, and not counted by a fold line |
| R3 and AC-3, feedback folds last | "feedback still renders inline until the other two tiers are exhausted" | a no-line feedback memory leaves the feedback tier with its line. A feedback memory with neither edge keeps 19.3's rule unchanged |
| R4, reach | every memory is named, or returned by a printed command | `rmx memory index --check-reach` exempts the no-line memories and names each one with its reason (`superseded by <id>`, `encoded as <unit>`). A no-line memory with neither edge is still a failure |
| AC-1, named ≥ 1.5× inline | counted over every memory | counted over the memories that keep a line |

{#adr-0007-delta-table}

- **Where the edges are read.** From R5's source: the replica op outside the daemon, the writer
  store inside it. The mapping from an edge to a memory (a source `X#<anchor>` is memory `X`; a
  target `X#root` is memory `X`; a target section is not the memory) is `supersede.py`'s
  (bug-325). The renderer does not read the edge shape a second time.
- **Today's numbers (read 2026-11-26).** 24 superseded ids exist as files and 6 of them still
  have a line. No file carries `encoded-as`: I1.h adds those edges, so until then the
  `encoded-as` leg changes nothing in a live index.
- **Tests, in `tests/test_memory_index.py`, each RED at HEAD.** A fixture with one superseded
  memory, one feedback memory carrying `rel: encoded-as`, and one plain feedback memory: the
  first two have no line and are named by `--check-reach` as exempt; the third renders by
  19.3's rule; AC-1's ratio is computed without the first two.
- **Mutations, each killed:**
  - rendering a line for a superseded memory;
  - keeping an `encoded-as` feedback memory in the feedback tier;
  - `--check-reach` failing on, or silently skipping, a no-line memory;
  - counting no-line memories in AC-1's ratio.

rel: implements -> [[refmatrix/adr-0007-instruction-architecture#memory-index]]

### The cap and the shrink guard (amended 2026-11-27; Q112 = a) {#cap}

- **The cap is a parameter, and this task does not lower it.** `MAX_INDEX_CHARS` stays 24,000
  (`RMX_MEMORY_INDEX_CHARS` still overrides it). The 19.3 render takes its budget as an
  argument and holds no second constant. I1.h lowers the cap toward ADR 0007 `#always-on`'s
  3,000 B row once the units exist. Lowering it here, with no unit installed, would remove a
  feedback memory's only delivery, against ADR 0007 `#removal-order`.
- **The one-time allowance.** The content-shrink guard (`MIN_CONTENT_KEPT`, ADR-0005 `#hooks`)
  refuses a render that keeps under half the old index's content lines. A render that shrinks
  on purpose needs an allowance, and this task builds it:
  - an explicit flag on the index write (`rmx memory index`; RED names the flag), passed by a
    person or by an announced rollout step: 26.8 AC-7 if its render needs it, and I1.h when it
    lowers the cap;
  - it applies to that one write. No environment variable, config key or default enables it,
    and the save-state, bridge and compile renders never pass it;
  - it prints the content-line and character counts before and after, and names every memory
    that lost its line, with the reason;
  - without it the guard refuses exactly as today.
- **Test, RED at HEAD.** A fixture whose render would keep under half its lines: refused without
  the flag, with the dir byte-identical; written with it, with the counts and names printed.
  A later plain render is guarded again.
- **Mutation.** An allowance that persists past its one write turns the last leg RED.

rel: implements -> [[refmatrix/adr-0007-instruction-architecture#memory-index]]
rel: depends-on -> [[refmatrix/adr-0005-memory-dir-layout#hooks]]

## Acceptance criteria {#acceptance}

- **AC-0:** 19.3 AC-1 through AC-10 pass in task 23.0's sandbox, on copies of this project's
  memory dir (organised layout) and catalog, with the virtual scores. The live dir has no
  `.memory-layout` until 26.8, so the copy is organised in the sandbox by 26.5's `--apply`
  (26.5 is built before this task). The catalog copy is the read snapshot
  (`.refmatrix/catalog.read.duckdb`), opened read-only ([[#rev-note-fresh]]).
  **Amended 2026-11-27 (L301; `#test-discipline` rule 9, L275):** a lane slot has its own HOME
  and no live store, so the suite test runs on a committed synthetic organised memdir (hashed
  or redacted content, [[feedback_no_raw_prompts_in_public_repo]]) with a catalog built in the
  sandbox. The run on copies of the live dir and catalog is one recorded measurement at RED,
  written under `workflow/measurements/`, not a suite test.
- **AC-A:** a pattern-scope subject never renders in a project index.
- **AC-A2 (amended 2026-11-27; M9 R3, `2c5f06fd`, `88c53635`):** the impression class lines
  that `_render_entries` renders from `reference/reference_impression_classes.md` are kept by
  the 19.3 render, in both layouts, and their characters count against the budget. Test: a
  fixture with a class map renders the same class lines before and after the regroup.
  Mutation: a 19.3 render that drops them, or leaves them out of the count.
- **AC-B:** prose carried by 26.1 survives a 19.3 render byte-for-byte, and its characters count
  against the budget.
- **AC-C:** after 26.5 moves a file, its curated hook appears on its subject or type line
  unchanged.
- **AC-D: marker-gated (r2 s2).** The 19.3 render runs only in a memdir with `.memory-layout`.
  An un-organised dir gets HEAD's render (26.1 AC-9), so the deploy does not re-render fleet
  indexes before plan-27 backs them up. Test: one twin with the marker and one without.
- **AC-E: 25.1's curated-hook lookup survives the regroup (D-Q2, rev 3).** See [[#ac-e]].

## Files to Create / Modify {#files}

19.3's [[task-19.3-subject-tiered-index#files-to-modify]] list applies:

| file | change |
|---|---|
| `src/refmatrix/memory_index.py` | per 19.3 |
| `src/refmatrix/daemon.py` | the live-subjects read op |
| `src/refmatrix/handoff.py` | `_ss_update_index` |
| `src/refmatrix/cli.py` | `rmx memory index --check-reach` |
| `tests/test_memory_index.py` | extend |
| ~~`tests/test_memory_index_reach.py`~~ | not created (amended 2026-11-27, `#test-discipline` rules 1 and 2): `--check-reach`'s tests extend `tests/test_memory_index.py` |
| `tests/test_memory_index.py`, plus one end-to-end case through `rmx memory recall --pack` | AC-E (rev 3) |

Amended 2026-11-27: cites are read by symbol. `memory_index.load_hooks` and `save_hooks` moved
(`:474`, `:626` at `34607998`), `_ss_update_index` is `handoff.py::_ss_update_index`, and the
marker gate is in `memory_index.render`. The no-line rule and the allowance of
[[#adr-0007-delta]] and [[#cap]] are in `memory_index.py`.

## Test Strategy {#test-strategy}

Follows 19.3's test strategy:
- the task 23.0 sandbox;
- copies of the memory dir and the catalog;
- a character-count budget, checked with a multibyte fixture;
- R4's executed check.

Mutations: 19.3's list, plus:
- render a pattern-scope subject → AC-A goes RED;
- key hooks by path → AC-C goes RED.

## Revision round 1 (2026-11-09) {#rev-round-1}

| finding | change | anchor |
|---|---|---|
| B1 (re-specifies approved 19.3) | Builds 19.3; `realizes` edge; delta table; plan-19 record list | [[#plan-19-delta]] |
| Q6 verdict (defer to 19.3) | Round-0 header shape withdrawn | [[#requirements]] |
| B4 (hooks keyed by path) | 19.3 R6 amended to id-keyed hooks (26.1) | [[#plan-19-delta]], AC-C |
| M9 (25.1 depends on 26.7, which collided with 19.3) | Ownership resolved: 26.7 IS 19.3's build | [[#requirements]] |

## Revision round 2 (2026-11-09) {#rev-round-2}

Answers [[bsd-plan26-27-spec-review-r2-8af766a]].

| finding | change | anchor |
|---|---|---|
| s2 (the deploy re-renders fleet indexes) | The 19.3 render is marker-gated; twin test | AC-D |

## Revision round 3 (2026-11-13): D-Q2 {#rev-round-3}

Answers [[plan-review-2026-11-13#d-q2]] (spec gap G6, [[plan-review-2026-11-13#spec-gaps]]).
Evidence: [[pop-2026-11-13-contra-a]] Ca-1. The user's D-Q2 ships 25.1
rev 7 in 0.83.0, before this task. That waives, on the record, the order "26.7 (19.3) closes
before 25.1 starts" ([[plan-26-memory-organisation#overlap-37]]). The price of the waiver is this
AC: 25.1's pack reads curated hooks out of the index that this task regroups. Status is unchanged
(`pending`).

rel: derives-from -> [[plan-review-2026-11-13#d-q2]]

| row | change | anchor |
|---|---|---|
| D-Q2 / Ca-1 (25.1 ships before the regroup; no 26.7 AC protects its hook lookup) | AC-E; 25.1 rev 7 merged is a dependency | [[#ac-e]], header |
| L1 (26.6 R3 residual after 26.7) | Header records the order; no AC change | header |
| Q8 open (brief rule) | No line here changes under Q8 b | [[#q8-b]] |

### AC-E: the curated-hook lookup survives the regroup {#ac-e}

25.1's pack builds its hook map with `memory_index.load_hooks(memdir)` and looks a row up by its
memory id first, then by its path relative to the memdir
([[task-25.1-recall-hook-byte-budget#r4]]). The 19.3 render changes which index lines exist:
- subject blocks;
- a memory listed under two subjects;
- tier folds;
- type lines for memories in no live subject.

Because `load_hooks` lets an index hook replace the sidecar value, a render line that carries a
different or a cut hook would rewrite a curated hook (bug-193's family).

The fixture copies an organised memdir, with curated hooks on at least five memories, chosen so
that each of these is covered:
- a memory listed in one subject block;
- a memory in two subject blocks;
- a memory folded behind a tier fold;
- a memory in no live subject (on its type line);
- a memory that 26.5 moved (AC-C).

- **(a)** `load_hooks(memdir)` returns the same hook for each of those ids before the 19.3 render
  and after it, byte-identical. A hook is never replaced by subject-line text, by a fold line, or
  by a cut ending in `…`.
- **(b)** Two consecutive renders leave `.memory_hooks.json` byte-identical, and
  `rmx memory index --check` reads in sync after the second (idempotent, bug-050).
- **(c)** In the task 23.0 sandbox, the real `rmx memory recall --pack` (25.1 R3/R4), run over that
  memdir's store, prints each named hit's curated hook and not its first sentence. This is 25.1
  AC-9's id-keyed case re-run on the regrouped dir.
- **(d)** On the marker-off twin, 25.1 AC-9's path-keyed case passes unchanged (AC-D).
- **Mutations, each killed:**
  - a subject-block member line rendered with a shortened hook that `load_hooks` reads back kills
    (a);
  - dropping folded entries from `save_hooks` kills (a) and (c) for the folded memory;
  - keying the 19.3 render's hooks by path kills (c) for the moved memory.

### Lines that change under Q8 b {#q8-b}

None, and Q8 is closed: Q8 = a (D-Q1 is final, [[plan-review-2026-11-13#d-q1]]). The index and
its hooks live on the file side. Save-state pointer lines are rendered from
files, whether or not save-states are bridged.

## Approval (2026-11-14, d9co) {#approval-2026-11-14}

| decision | basis | status |
|---|---|---|
| The spec-wave revisions in this file are approved by the lead on the user's pattern (d9co) after ch-bsd bsd-spec-t2 r8 MEH-only (0B/0S/2M), folded at `8ea3230` per L66 with no further round | [[bsd-spec-t2-r8-e3cd4c7]] (over `spec-wave-t2` up to `e3cd4c7`; r1-r7 in the same ledger) | `metadata.status` stays `pending`, which means approved to build within the records above |

rel: derives-from -> [[bsd-spec-t2-r8-e3cd4c7]]

## Revision note (2026-11-15, freshness) {#rev-note-fresh}

Re-read at `master` `b2f74b0`. The memory review found this spec ready, and nothing in it had to
change in substance. The plan-wide tables and the proposals are in
[[plan-26-memory-organisation#rev-note-fresh]]. Status is unchanged (`pending`).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]

| source | change | where |
|---|---|---|
| re-read | AC-0 says how the organised copy comes to exist, and which catalog file is copied | AC-0 |
| memory review n1 | Q8 is closed | [[#q8-b]] |
| 0.83.0 | 25.1 rev 7 is deployed, so AC-E (c) and (d) run against shipped `rmx memory recall --pack` | header |

{#rev-note-fresh-fold-table}

| cited | at `b2f74b0` |
|---|---|
| `memory_index.load_hooks`, `save_hooks`, `rmx memory index --check` | exist (`memory_index.py:435`, `:587`, `:936`) |
| `rmx memory index --check-reach`, `tests/test_memory_index_reach.py` | not built yet, as the spec says (create) |
| [[task-25.1-recall-hook-byte-budget#r4]] | resolves; the pack is live since 0.83.0 |
| `src/refmatrix/cli.py` in [[#files]] | `cli/memory_cmds.py` after 29.5 ([[task-29.5-split-giant-modules#r2]]) |

{#rev-note-fresh-cites-table}

**plan-29 and plan-31.** 29.5 moves the `memory index` command to `cli/memory_cmds.py`; 29.6
rewrites the cite. 29.4 gives the tests their roots (`rmx_sandbox.short_root`) and their tier
(`daemon`, derived). No AC here depends on 31.6 or 31.2. No file this task edits is a
derive-pass module, so its release flips no verdict. {#rev-note-fresh-plans}
