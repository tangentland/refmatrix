---
gmd: "0.1"
id: task-26.9-impression-patterns
title: "Task 26.9: ch-bsd impressions gain a pattern layer, derived by the scoped compile, and the ledger becomes a rolling window"
tags: [task, plan-26, ch-bsd, impressions, compile, subjects, patterns]
metadata:
  node_type: task
  status: pending
  plan: plan-26-memory-organisation
  updated: 2026-11-15
---

# Task 26.9: impression patterns {#root}

> Plan: [[plan-26-memory-organisation]]
> Status: Pending
> Depends on:
> - [[task-26.6-compile-subject-hygiene]]: scope-aware compile R-A, the `memory_compile` verb, and the `stale` mark.
> - [[task-26.1-layout-module-and-index-walk]]: `impressions/` is a type folder.
> - Live AC-5 runs after 26.8. AC-5 does NOT gate plan-26's close (ch-bsd r1 #m9).
> - Runs in parallel with [[plan-27-memory-fleet-rollout]] after 26.8; neither waits on the other
>   ([[#rev-round-4]], L10).
> - Freshness, 2026-11-15 ([[#rev-note-fresh]]): AC-1's scope half shipped with 26.6 and is no
>   longer RED ([[#fresh-ac1]]). The ledger has been folded since, by a different and lossless
>   route that R3 and R4 do not know ([[#fresh-ledger]]). R3 is not ready for RED until the lead
>   rules on that.

rel: part-of -> [[plan-26-memory-organisation]]
rel: depends-on -> [[task-26.6-compile-subject-hygiene]]
rel: depends-on -> [[task-26.1-layout-module-and-index-walk]]
rel: derives-from -> [[refmatrix/adr-0002-subject-memory-container]]
rel: reinforces -> [[feedback_decay_never_loses_knowledge]]
rel: reinforces -> [[feedback_prefer_existing_infra]]

## Why {#why}

On 2026-11-08 the user asked whether the impressions need another layer, then said "yes add the
impression work". The state measured at `2f4a1df` follows. It was read again on 2026-11-15
at `b2f74b0`, and it has changed in kind, not only in size: see [[#fresh-ledger]]. {#why-state}

- **The ledger has outgrown its cap.**
  - `workflow/bullshit/IMPRESSIONS.md` holds 295 lines (113 KB).
  - `ch-bsd.md#update-impressions-md` caps it at 50 lines, by folding the oldest 10 bullets into
    one consolidated bullet. That cap has been applied only sporadically.
  - So every run reads the whole ledger at step 0b.
- **The durable layer under it.**
  - `memory/impressions/` holds 67 durable lessons, with 125 `rel:` edges among them.
  - 149 run reports sit under them as evidence.
- **The families exist only implicitly.**
  - Many lessons are repeated sightings of a few families, such as busy≠absent, partial bound,
    and counter read at the wrong instant.
  - The procedure already escalates findings by family.
  - But no pattern node exists to escalate against.

The missing layer is a small set of PATTERN nodes above the lessons. It uses the same
derived-subject mechanism that 26.6 builds (ADR-0002 container, `part-of` edges,
multi-membership), in its own compile scope.

## Requirements {#requirements}

1. **R1: Derive candidates.** {#r1}
   - The `memory_compile` verb runs with `scope=pattern`, using 26.6 R-A's single compile path.
     There is no second clusterer.
   - The pattern scope's corpus is mtype `impression`, minus docs tagged `pattern`. (16
     ledger-archive memories are in that corpus today; excluding them is proposed,
     [[#fresh-ledger]].)
   - The default `memory` scope excludes both: impressions and pattern docs.
   - Candidate subjects are slugged `pattern_<label>` and stamped `compiled_scope: pattern`.
   - A pattern compile never prunes, marks stale, or un-marks a `memory`-scope subject, and the
     reverse also holds (26.6 AC-A). This is ch-bsd r1 B3.
   - A lesson may belong to several patterns.
2. **R2: Curate, with derived counts and user approval.** {#r2}
   - Each accepted pattern becomes a GMD memory `impressions/pattern_bsd_<slug>.md`, with
     `metadata.type: impression` and tag `pattern`. The doc carries:
     - the rule, as one paragraph;
     - a check list ("when you see X, look at Y");
     - `rel: catalogs` edges to its members.
   - The rule text is written by ch-bsd in a dedicated run after 26.8 (user decision 2026-11-08,
     [[#q1-decided]]). It is never auto-generated; the compile only proposes membership.
   - Sighting counts are DERIVED, not kept in prose (ch-bsd r1 #m8, S9). The fold checker (R3)
     counts a pattern's sightings as the run reports under `workflow/bullshit/` that cite either
     the pattern id or a member impression id. The doc carries only the derivation command. A
     generated "sightings" section is rewritten by the checker and never edited by hand.
   - **The user approves each pattern doc before step 0b reads it.** An unapproved doc is tagged
     `pattern-draft`, and step 0b skips it.
3. **R3: Ledger window, lossless.** {#r3}
   - **Read with [[#fresh-ledger]] (2026-11-15).** The live ledger already folds older bullets
     into ledger-archive memories and keeps every id addressable. Two rules below conflict with
     that: pointer bullets leaving the ledger, and the list of homes.
   - **Three kinds of bullet (r2 s7).** The real ledger at `045ed4e` has 227 bullets:

     | kind | count | how it is recognised |
     |---|---|---|
     | run bullets | 182 dated | carry a date and a plan/round label |
     | pointer bullets | 45 undated | `imp-…` → `[[impression_bsd_…]]`; an index entry, not a run observation |
     | (linked) | 6 | the only run bullets that carry a report link |

   - **A run is a report file.** A run bullet belongs to the report it links. Without a link, it
     is matched by its leading date, then plan, then round label. A run bullet that matches no
     report is `unassigned`: it stays in the window and is never folded.
   - **Multi-candidate rule (r3 m9).** When a bullet matches more than one report after hash,
     plan and round, it belongs to the EARLIEST matching report (by report timestamp, then
     filename). The checker lists every multi-candidate bullet with all of its candidates, so the
     choice is auditable. Sighting counts use this one assignment. At `5b8ed15` there are 43 such
     bullets, all from 2026-09-14 to 2026-09-20, outside the window.
   - **The window is defined in RUNS, not characters.** It holds every run bullet of the newest 20
     report files, plus `unassigned` ones. There is no character cap on the window: the measured
     newest-20 holds 33 bullets / 14,450 chars, and those stay whole.
   - **Pointer bullets leave the window.** Each moves to the pattern doc whose members include its
     target (a "pointers" list there). If no pattern claims it, it moves into ONE consolidated
     "legacy pointers" bullet that is a link list, for example:
     `- legacy pointers: [[impression_bsd_a]], [[impression_bsd_b]], …`.
     A pointer's home is also its memory file, which already exists.
   - **Older run bullets get AT LEAST ONE home** (multi-membership allowed). A home is a pattern
     doc's generated "sightings" section (date, report link, bullet text verbatim), or the
     consolidated "pointer-free" bullet for run bullets no pattern claims.
   - **The character cap applies only to pointer-free consolidated bullets.** Its value is NOT
     guessed. The fold checker first measures, on a COPY of the real ledger, the characters of
     the run bullets that no candidate pattern claims. The cap is then pre-registered in the test
     file before the fold runs: that measurement rounded up to the next 1,000 chars, plus 20%
     headroom. If the measurement exceeds 12,000 chars, the cap is not raised. The checker stops
     and reports that the patterns claim too little (S10).
   - **No deletion without a home.** Decay demotes; it never loses
     ([[feedback_decay_never_loses_knowledge]]).
4. **R4: Procedure, in the overlay, independently reviewed.** {#r4}
   - The ch-bsd procedure change goes into `.claude/agents/ch-bsd.local.md`, which is the project
     overlay. The neutral `.claude/agents/ch-bsd.md` says project specifics belong in the overlay.
     A baseline change, if one is wanted, is a cat-herder change outside this plan. Note that
     `src/refmatrix/templates/agents/` holds only `gmd-curator.md`, so round 0's "shipped
     template" did not exist (S9).
   - The overlay already holds a size-cap and fold rule, since 2026-11-09. R4 amends that
     paragraph and does not add a second rule ([[#fresh-ledger]]).
   - The overlay says three things:
     - step 0b reads APPROVED pattern docs first, then the ledger window;
     - the escalation rule cites a pattern id; the count moves only when the checker re-derives it;
     - the 50-line / 12,000-char cap is enforced by the R3 fold.
   - **Conflict of interest (ch-bsd r1 S9):** ch-bsd is the agent whose procedure R4 rewrites. The
     R4 overlay text and the R3 fold checker are therefore assessed by an independent reviewer,
     `@ch-code-reviewer` or `@ch-architect`, NOT by ch-bsd. That review is recorded in this
     task's implementation summary.
5. **R5: Graph.** {#r5}
   - Patterns ingest through the normal bridge.
   - They are reachable by `rmx memory recall --type impression` and `rmx context <pattern-id>`.
   - There is no new store table.
   - Pattern subjects (scope `pattern`) are excluded from project `MEMORY.md` indexes (26.7 AC-A).

## Acceptance criteria {#acceptance}

1. **AC-1: scopes stay separate.** {#ac-1}
   - Setup: a throwaway memory dir and store holding project memories, plus at least 12
     impression fixtures that form at least 3 families, with multi-membership in at least one.
     Run in this order:
     1. the `memory` compile;
     2. the `pattern` compile;
     3. the `memory` compile again.
   - Expected results:
     - The `memory` subjects' leaves and their `stale` flags are byte-identical across step 2.
     - The `pattern` subjects survive step 3.
     - The pattern candidates match the planted families. Precision and recall are reported
       against thresholds pre-registered in the test before the first run.
   - RED at HEAD: a scoped `--apply` (`--exclude-mtype '[!i]*'`) unlinks every project subject's
     leaves. **Not RED since 26.6 merged (restated 2026-11-15, [[#fresh-ac1]]):** the scope half
     is a guard, and the planted-family measurement is this task's part.
   - Parity: the `scope` parameter is reachable through the `memory_compile` verb (CLI and MCP),
     not only through the LEGACY `memory compile` command (ch-bsd r1 #m4).
2. **AC-2: pattern docs lint and recall.** {#ac-2}
   - A pattern doc written per R2 lints with zero errors.
   - Once approved, it is returned by `rmx memory recall` for a phrase unique to its rule text.
     The check uses recall, not `memory get` ([[feedback_verify_memory_by_recall_not_get]]).
   - A `pattern-draft` doc is not read by the step 0b reader check.
3. **AC-3: the fold is lossless.** {#ac-3}
   - Run the R3 fold on a COPY of the real `IMPRESSIONS.md`.
   - Expected results:
     - the window holds exactly the run bullets of the newest 20 report files plus the
       `unassigned` ones; the expected count is pre-registered from the measurement (33 run
       bullets at `045ed4e`, re-measured on the copy at RED time);
     - every pointer bullet is in its pattern's pointers list or the "legacy pointers" bullet;
     - every folded bullet's verbatim text is findable in AT LEAST ONE home. A checker enumerates
       bullets before and after and fails listing any bullet with no home;
     - `unassigned` bullets are listed and still in the window;
     - the pointer-free consolidated bullet is within its pre-registered character cap;
     - sighting counts equal the checker's derivation from the report files.
4. **AC-4: the overlay names the pattern location.** {#ac-4}
   - A test asserts that `.claude/agents/ch-bsd.local.md` names the pattern location for step 0b
     and the approval rule.
   - The independent reviewer's assessment of R4 and R3 is linked from the implementation summary.
5. **AC-5: live, after 26.8.** {#ac-5}
   - The real refmatrix impressions compile in scope `pattern`.
   - ch-bsd writes the rule text, and the user approves each doc.
   - The ledger fold runs once.
   - The next ch-bsd run reports which pattern ids it escalated against.
   - AC-5 does not gate plan-26's close.

## Files to modify {#files-to-modify}

| File | Change |
|---|---|
| `src/refmatrix/consolidate.py`, `daemon.py`, `verbs.py` | nothing beyond 26.6's `scope` (R-A); this task adds no clusterer |
| `src/refmatrix/bsd_fold.py` (new) | the R3 fold and its checker; derived sighting counts; run assignment by report |
| `.claude/agents/ch-bsd.local.md` | step 0b, escalation and fold procedure (R4) |
| `workflow/bullshit/IMPRESSIONS.md` | the one-time fold (AC-5) |
| `memory/impressions/pattern_bsd_*.md` | curated pattern docs (live dir, after 26.8) |
| `tests/test_bsd_fold.py` (create), `tests/test_memory_compile_scope.py` (exists since 26.6; extend) | AC-1, AC-3, AC-4 |

## Test strategy {#test-strategy}

- Use a throwaway memory dir and a throwaway store under a short `mkdtemp()` root, in task 23.0's
  sandbox.
- Run the real compile through the `memory_compile` verb. Compile is never mocked.
- The fold checker runs on a copy of the real ledger, never on the live file, until AC-5.
- Pre-register AC-1's thresholds in the test file before the first run
  ([[feedback_go_no_go_ranges_not_predrop]]).

## Open questions {#open-questions}

1. **Who writes the rule text for each pattern?** DECIDED (user, 2026-11-08): ch-bsd writes the
   patterns in a dedicated run right after 26.8 lands (AC-5), and the user reviews and approves
   them (R2). {#q1-decided}
2. **Should project memories, not only impressions, get the same pattern layer?** No (ch-bsd r1
   verdict: sound). 19.3, built by 26.7, covers project memories.

## Revision round 1 (2026-11-09) {#rev-round-1}

| finding | change | anchor |
|---|---|---|
| B3: two compiles destroy each other; slug collision; impressions already in the default corpus; RED premise false | Scope-aware single path (26.6 R-A); `pattern_` namespace; corpus split; RED AC is "a scoped apply leaves the other scope untouched" | R1, AC-1 |
| S9: template path does not exist; project specifics placed in the neutral file; conflict of interest | Procedure goes in the `ch-bsd.local.md` overlay; independent reviewer, not ch-bsd; user approves each pattern doc | R2, R4, AC-4 |
| S10: "exactly one home" contradicts multi-membership; line cap can be gamed; "last ~20 runs" undefined; pattern docs re-enter the compile | At least one home; line AND character caps; runs defined by report file; `tag: pattern` excluded from both corpora | R1, R3, AC-3 |
| M4: parity (LEGACY compile) | `scope` reached through the `memory_compile` verb | AC-1 |
| M8: sighting count in curated prose | Derived from report files by the checker | R2, AC-3 |
| M9: live step gating plan close | AC-5 does not gate | header, AC-5 |

## Revision round 2 (2026-11-09) {#rev-round-2}

Answers [[bsd-plan26-27-spec-review-r2-8af766a]].

| finding | change | anchor |
|---|---|---|
| s7 (AC-3 cannot pass on the real ledger: pointer bullets and the char cap) | Window defined in runs (newest 20 report files), no char cap on it; pointer bullets moved to their pattern or one "legacy pointers" link-list bullet; char cap only on pointer-free consolidated bullets, pre-measured on a ledger copy and pre-registered (rounded up plus 20%, with a 12,000 ceiling that stops instead of rising) | R3, AC-3 |

## Revision round 3 (2026-11-09) {#rev-round-3}

Answers [[bsd-plan26-27-spec-review-r3-696c3cb]].

| finding | change | anchor |
|---|---|---|
| m9 (no multi-candidate rule) | Earliest matching report; candidates listed by the checker; the sighting count uses that assignment | R3 |

## Revision round 4 (2026-11-13): L10 {#rev-round-4}

Answers [[plan-review-2026-11-13#lead]] L10 ([[pop-2026-11-13-contra-a]]
Ca-7; spec gap G19). The draft queue had put 26.9 ahead of plan-27, but this task never gated
plan-27. So 26.9 runs in parallel with plan-27 after 26.8. They share no `src/` file: this task
adds `bsd_fold.py` and nothing to `verbs.py` beyond 26.6's `scope`, and 27.0 modifies
`memory_organise.py`, `verbs.py` and `cli.py`. Their live steps touch different memdirs:
refmatrix's `impressions/` here, and the other projects' dirs there. Status is unchanged
(`pending`).

rel: derives-from -> [[plan-review-2026-11-13#lead]]

| row | change | anchor |
|---|---|---|
| L10 / Ca-7 | Header: ∥ plan-27 after 26.8 | header |
| G19 (counts re-read) | The `#why-state` figures are as of `2f4a1df`. Re-read 2026-11-13: `IMPRESSIONS.md` 307 lines / 56 KB, and `memory/impressions/` holds 80. AC-3's cap is pre-measured on a ledger copy at run time, as R3 already requires, so no AC value changes | [[#why-state]] |
| L45 (user gates) | Unchanged: the user approves each pattern doc (R2), and AC-5 is live | [[#ac-5]] |
| Q8 open (brief rule) | No line here changes under Q8 b: impressions are memories, not save-states | none |

## Approval (2026-11-14, d9co) {#approval-2026-11-14}

| decision | basis | status |
|---|---|---|
| The spec-wave revisions in this file are approved by the lead on the user's pattern (d9co) after ch-bsd bsd-spec-t2 r8 MEH-only (0B/0S/2M), folded at `8ea3230` per L66 with no further round | [[bsd-spec-t2-r8-e3cd4c7]] (over `spec-wave-t2` up to `e3cd4c7`; r1-r7 in the same ledger) | `metadata.status` stays `pending`, which means approved to build within the records above |

rel: derives-from -> [[bsd-spec-t2-r8-e3cd4c7]]

## Freshness folds (2026-11-15) {#fresh-folds}

What moved under this spec between its base (`1cf3b9f`) and `master` `b2f74b0` (0.84.0). An
item marked **proposed** is listed for the lead in
[[plan-26-memory-organisation#rev-note-fresh-proposals]] and is not decided
([[plan-of-plans#decisions]]).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]
rel: depends-on -> [[plan-31-pre-mod-loose-ends#t3]]

### AC-1 is a guard plus a measurement (memory review s22) {#fresh-ac1}

- 26.6 merged at `8a867bc` and shipped in 0.82.0. It built the scoped compile: `compiled_scope`,
  scope-local prune and stale marks, the `pattern_` slug prefix, one corpus predicate
  (`consolidate.py:74-136`), a stamp per scope. `tests/test_memory_compile_scope.py` holds its
  tests. So AC-1's "RED at HEAD" is false: a scoped apply no longer unlinks the other scope's
  leaves.
- **AC-1, restated.** It has two parts:
  - **The guard (characterization, green at base).** The three-step order (memory, pattern,
    memory) leaves each scope's subjects, leaves and `stale` flags byte-identical across the
    other scope's run. The mutation is 26.6's "prune across scopes", re-run on this fixture.
  - **The measurement (this task's).** On the planted families (at least 12 impression
    fixtures, at least 3 families, multi-membership in one), the pattern candidates' precision
    and recall are reported against thresholds pre-registered in the test file before the first
    run. A result under a threshold is reported as it is, not tuned away.
- The parity bullet holds: `scope` is a parameter of the `memory_compile` verb, reached by
  `rmx memory compile --scope pattern` and by the MCP tool.

### The ledger already folds, losslessly, by another route (part proposed) {#fresh-ledger}

**What is true at `b2f74b0`** (read-only counts, 2026-11-15):

- `workflow/bullshit/IMPRESSIONS.md` is 376 lines and 62 KB. It has 86 top-level bullets: 44
  dated run bullets above `## Former anchors, restored`, and pointer lines below it. It carries
  327 `{#imp-…}` anchors.
- Its header states the fold in use: older bullets go VERBATIM, ids unchanged, into dated
  `impression_bsd_ledger_*` memories under `memory/impressions/`; every folded id stays
  addressable in the former-anchors section, one id per line; "Never delete an id".
- 16 such memories exist (`type: impression`, tag `ledger-archive`). The last three were
  written by `e7f1c8e` on 2026-11-14, which folded 60 run bullets and took the window from 82
  bullets to 22.
- The overlay already holds the rule. `.claude/agents/ch-bsd.local.md` has an
  "IMPRESSIONS.md size cap" paragraph since `4c1e2a06` (2026-11-09): the 50-line cap counts the
  run bullets above the former-anchors section, and that section holds one `{#id}` per line.
- 176 `[[bsd-impressions#imp-…]]` citations in 49 files name 71 of those ids.
- `memory/impressions/` holds 83 files: the 16 archives and 67 lessons. `workflow/bullshit/`
  holds 288 `.md` files.

**Where R1, R3 and R4 disagree with that:**

1. **Pointer bullets.** R3 moves them out of the ledger, into a pattern's list or into one
   "legacy pointers" link-list bullet. The pointer lines are the anchors. Removing them
   un-anchors the ids and dangles the 176 citations, each a repo lint error. Packing them on
   one line is what `4c1e2a06` undid: the ingester registers only the first anchor on a line.
2. **Homes.** R3 names two homes for an older run bullet: a pattern doc's sightings section, or
   a consolidated bullet. The home that exists is the ledger-archive memory. R3's checker would
   read the archived bullets as homeless, or copy them a second time.
3. **The pattern corpus.** R1 takes mtype `impression` minus tag `pattern`. The 16 archives are
   mtype `impression`, and each holds between 2 and 66 unrelated lessons (counted 2026-11-15). The shipped predicate
   (`consolidate.in_corpus`, `consolidate.py:112-136`) excludes only the `pattern` tag, so the
   archives cluster as large mixed documents.
4. **The overlay.** R4 has it say that the cap "is enforced by the R3 fold". It already defines
   a cap and a fold. A second rule beside the first is the "two ways to do X" this project
   collapses.
5. **31.3.** plan-31 adds a lint: every dated ledger bullet ends in exactly one `{#id}`
   ([[plan-31-pre-mod-loose-ends#t3]]). The fold's output must pass it, and "verbatim" includes
   the id.

**Proposed reconciliation.** R3 as approved cannot be built without breaking the live rule, so
the lead rules before RED. The recommendation keeps R2 (curated pattern docs, derived counts,
user approval) and R5 whole, and changes R1, R3 and R4 like this:

- **(a) One fold.** The fold is the live one. The oldest dated group goes verbatim into a new
  `impression_bsd_ledger_<date>` memory, and each folded id gets one pointer line in the
  former-anchors section. `bsd_fold.py` performs and checks it. No pointer line leaves the
  ledger. The "legacy pointers" bullet and the consolidated "pointer-free" bullet are dropped,
  and with them the character cap that applied only to those.
- **(b) Homes.** A ledger-archive memory is a home. A pattern doc's generated "sightings"
  section links its bullets by id (`[[bsd-impressions#imp-x]]`) and copies no text. Sighting
  counts stay derived from the report files, as R2 says.
- **(c) One window rule.** R3's window (the run bullets of the newest 20 report files, plus the
  unassigned ones) replaces the overlay's 50-line count, in the overlay's own paragraph. The
  alternative keeps 50 lines and drops R3's run-based window.
- **(d) The corpus.** Scope `pattern` also excludes tag `ledger-archive`. That is one more tag
  in `consolidate.in_corpus`, so [[#files-to-modify]]'s "nothing beyond 26.6's `scope`" becomes
  "one tag in the corpus predicate". RED: on a store that holds an archive, no pattern cluster
  has the archive as a member. Editing `consolidate.py` makes the two `memory-compile` status
  lines print until the next compile; they are outside the partition verdict (26.6 R-C).
- **(e) AC-3, restated on (a) and (b).** After the fold on a COPY of the real ledger:
  - every id that the copy held before still resolves in the ledger (the checker enumerates
    the anchors before and after, and fails naming any that is gone);
  - every folded bullet's text is found verbatim in exactly one ledger-archive memory;
  - the window holds exactly the bullets (c) defines;
  - the output passes 31.3's lint;
  - `./scripts/lint-gmd.sh` reports no new dangling `bsd-impressions#` citation.
- **(f) AC-4.** The test asserts the overlay's one paragraph names the pattern location, the
  approval rule and the fold. It fails if the file holds two cap rules.

**Not proposed, and unchanged:** R2, R5, AC-2, AC-5, the independent review of R4 and R3, and
the user's approval of each pattern doc.

### What plan-29 and plan-31 change for this task {#fresh-plans}

- **29.4.** Throwaway roots come from `rmx_sandbox.short_root`, not `mkdtemp()`
  ([[task-29.4-suite-health#r5]]). The compile tests start a daemon, so they are tier `daemon`
  by derivation.
- **29.5 and 29.2.** `bsd_fold.py` is a new module with no CLI import. The `memory compile`
  command lives in `cli/memory_cmds.py` after the split.
- **31.3.** Named above: the fold's output is one of its first real inputs. If 31.3 lands
  first, AC-3 runs its lint. If this task lands first, 31.3's RED fixture can be a bullet this
  fold would have cut.

## Revision note (2026-11-15, freshness) {#rev-note-fresh}

Re-read at `master` `b2f74b0`. The plan-wide tables and the proposals are in
[[plan-26-memory-organisation#rev-note-fresh]]. Status is unchanged (`pending`).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]

| source | change | where |
|---|---|---|
| memory review s22 | AC-1 is a guard (green at base) plus the planted-family measurement | AC-1, [[#fresh-ac1]] |
| re-read of the ledger and the overlay | Five conflicts between R1 / R3 / R4 and the live fold are named; a reconciliation is proposed; R3 waits for the ruling | R1, R3, R4, AC-3, AC-4, [[#fresh-ledger]] |
| plan-31 31.3 | The fold's output must pass the ledger-bullet lint | [[#fresh-ledger]], [[#fresh-plans]] |
| memory review n1 | Q8 touches nothing here (unchanged; Q8 is closed, Q8 = a) | [[#rev-round-4]] |

{#rev-note-fresh-fold-table}

| cited | at `b2f74b0` |
|---|---|
| `IMPRESSIONS.md` 295 lines / 113 KB (`2f4a1df`); 307 lines / 56 KB (2026-11-13) | 376 lines / 62 KB |
| "227 bullets: 182 dated, 45 pointer" (`045ed4e`) | 86 top-level bullets: 44 dated in the window, the rest pointer lines; the others are folded into archives |
| "That cap has been applied only sporadically" | applied on 2026-11-14 by `e7f1c8e`, under the overlay's rule |
| `memory/impressions/` holds 67 (then 80) | 83: 16 ledger archives and 67 lessons |
| 149 run reports | 288 `.md` files under `workflow/bullshit/` |
| AC-1 "RED at HEAD" | green: 26.6 shipped the scope (`8a867bc`) |
| `src/refmatrix/templates/agents/` holds only `gmd-curator.md` | holds |
| `tests/test_memory_compile_scope.py` (to create) | exists since 26.6 |

{#rev-note-fresh-cites-table}
