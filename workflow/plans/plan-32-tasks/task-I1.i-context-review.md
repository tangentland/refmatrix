---
gmd: "0.1"
id: task-I1.i-context-review
title: "Task I1.i: the context-effectiveness review: the read-only verb `rmx review context`, the review ledger and its row skeleton, the SessionStart due line, and the review's two checks"
tags: [task, plan-32, instructions, context-review, telemetry, roster, primer, always-on, checks]
metadata:
  node_type: task
  status: drafting
  plan: plan-32-instruction-architecture
  created: 2026-11-29
  author: ch-architect (Fable 5.2)
---

# Task I1.i: the context-effectiveness review {#root}

> Status: drafted 2026-11-29 for the spec window (L232), against `master` at `dbf3de26`. The
> lead approves, or takes [[#open]] to the user. Queue row I1.i. **Large** ([[#size-waits]]).
> Nothing here is decided beyond L224, L225, L229, Q63 = a and Q81 = a: every other choice is
> a lettered option in [[#open]].

rel: implements -> [[refmatrix/adr-0007-instruction-architecture#context-review]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#roster-bands]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#primer]]
rel: part-of -> [[plan-32-instruction-architecture]]
rel: derives-from -> [[plan-32-retriage-2026-11-24#i1-tasks]]
rel: depends-on -> [[task-I1.e-first-checks#d1]]
rel: depends-on -> [[task-I1.b2-marker-and-ledger#d7]]
rel: depends-on -> [[task-U1-use-observations#d8]]
rel: depends-on -> [[task-31.5-scan-prompt-block-measure#s0b]]
rel: depends-on -> [[ledger-rulings]]
rel: depends-on -> [[ledger-questions]]
rel: depends-on -> [[plan-of-plans#queue]]

## Why {#why}

The user made a periodic context-effectiveness review mandatory (L225), and mandatory means
enforced, not remembered. Today the ledgers exist and nothing reads them together: no command
says which units fired, which agents went unused, or what the always-on set costs. I1.h cannot
shrink always-on without a reading taken before it, and this task's first run is that reading.
{#why-body}

## Requirements {#requirements}

rel: implements -> [[refmatrix/adr-0007-instruction-architecture#context-review-report]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#context-review-unmeasured]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#context-review-record]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#context-review-enforce]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#ledger-used]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#ledger-row]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#always-on]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#practice-visible]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#contract]]

Each is traced to a ruling or to an anchor of ADR 0007 (`adr#…` below is
[[refmatrix/adr-0007-instruction-architecture]]). {#requirements-lead}

- **R1 One read-only verb.** `review_context` is a verb; `rmx review context` and its MCP tool
  are thin adapters, parity tested. It writes no file, no store row and no ledger row, and
  calls no daemon op. Options: `--format text|json`, `--since`, and `--as-of` (the clock; also
  the tests' knob). L225; `adr#context-review-report`. {#r1}
- **R2 Six sections, always all six:** injected units, the roster, the PRIMER, scan-prompt and
  recall, always-on bytes, the practice. A section whose instrument is not built, or whose
  source has no row, prints `not measured`, the reason and the task that builds it. None is
  left out. `adr#context-review-unmeasured`. {#r2}
- **R3 Injected units, derived at report time.** From the instruction ledger, through the
  shared reader ([[task-I1.b2-marker-and-ledger#d6]]), and the compiled file. Per unit: fired,
  suppressed, dropped for bytes; `denied` again for the same unit in one session; a T1 or T4
  failure after the same census row's T2 or T3 delivery in the same context; and the compiled
  units that never fired in the window. No hook emits a `used` row. `adr#ledger-used`. {#r3}
- **R4 The roster bands are inputs, never a removal.** Each agent, skill and command is read
  against the 30-day project band and the 90-day fleet band, from `spawned`, `preloaded` and
  `invoked` rows; the fleet is the hub's registry, never a tree walk. A flagged item is
  printed with its numbers and a recommended action. L225; `adr#roster-bands`. {#r4}
- **R5 A band needs the days it claims.** Where the ledger's oldest row is younger than a
  band, that band prints `not measured: the ledger starts <date>` and flags nothing. A fleet
  store with no ledger is named and counted, and holds the template flag back.
  `adr#context-review-unmeasured`. {#r5}
- **R6 The PRIMER is read, never cut.** The section shows the share of discovery calls only the
  PRIMER could have served and the count of targets nothing delivered, from 31.5's scorer
  ([[task-31.5-scan-prompt-block-measure#s0b]]). A reading under the band flags `primer`, and
  its one recommended action is an improvement task. No output of the verb recommends cutting
  or dropping it. L224; `adr#primer`. {#r6}
- **R7 Recall and always-on are read through the readers that exist.** Scan-prompt and recall,
  per channel and block, delivered against used: U1's report
  ([[task-U1-use-observations#d8]]), 21.1's usage report and 31.5's capture report, with no
  second classifier. Always-on: each source's size, its target, and its growth since the last
  review, from file sizes and the `loaded` rows. `adr#context-review-report`;
  `adr#always-on`. {#r7}
- **R8 The practice is listed as `--check` lists it:** the active pack and its source, each
  amended or superseded unit, each empty slot; plus how often its denies and checks fired.
  L229; `adr#practice-visible`. {#r8}
- **R9 The record is one dated row in git**, in `workflow/context-reviews.md` ([[#record]]).
  The report ends with that row's skeleton, every flagged item marked `undecided`. The lead
  fills it from the user's answers; a decision that changes scope is an L-row first, and the
  row cites it. `adr#context-review-record`. {#r9}
- **R10 No content leaves the store.** The JSON report and the skeleton hold ids, hashes,
  counts and dates: no prompt, command or path text. Missed PRIMER targets are a count in the
  skeleton, and names only on the terminal. `adr#ledger-row`. {#r10}
- **R11 The review's two checks are units on I1.e's runner** (Q81 = a, L249; Q63 = a, L225).
  `review-decided`, on `commit`: the ledger is in the commit and a row has an `undecided`
  entry, an empty decision, fewer or more entries than its `flagged` count, or cannot be
  parsed. `review-current`, on `release`: a major release whose newest review row is older
  than the last major release, unless the message names `review waived L<n>`. The release that
  first ships the check needs no row (the bootstrap). `adr#context-review-enforce`. {#r11}
- **R12 Overdue, every session says so once.** On SessionStart `startup` and `resume`, never
  on `compact` or `clear`, the dispatcher's entry ([[task-I1.b3-dispatcher#d8]]) prints one
  line of under 300 B: the days overdue, the last review's date and the command. Due is 30
  days after the newest row. A ledger that cannot be read gets a line naming it, never
  silence. Q63 = a; `adr#context-review-enforce`; `adr#contract` T5. {#r12}

## The record {#record}

`workflow/context-reviews.md` is a GMD ledger (id `context-reviews`), created here with no
row. One row per review, newest last: {#record-lead}

| date | window | report | headline | flagged | decisions | next due |
|---|---|---|---|---|---|---|
| `2026-12-02` | `2026-11-27..2026-12-02` | `sha256:<12 hex>` | `units 41 fired, 6 never; always-on 61,204 B; primer 14%` | `2` | `agent:ch-doc-writer: undecided; primer: undecided` | `2027-01-01` |

`report` is the sha256 of the JSON report at that `--as-of`. A flagged item is a roster band
item (`agent:`, `skill:`, `command:`, with `project` or `template`) or `primer`. A decision is
free text after the item's id; `undecided` is the one reserved word. {#record-body}

## Acceptance criteria {#acceptance}

Through `rmx review context` (the dev `rmx`) in a sandbox project under a short `mkdtemp()`
root with seeded ledgers, through `rmx rules check`, and through the generated SessionStart
command. One new file for the feature, `tests/test_context_review.py`; the check, hook and
parity cases extend the existing files. {#acceptance-lead}

- **AC-1 One verb, two adapters.** `review_context` is in `verbs.CLI_MAP` with its MCP tool;
  both return the same JSON. `tests/test_verb_parity.py`. {#ac-1}
- **AC-2 All six, always.** With every source seeded, and with none, the JSON holds the six
  sections; each unseeded one reads `not measured` with a reason and a task.
  `…::test_sections[case]`. {#ac-2}
- **AC-3 Units.** A seeded ledger gives the counts of R3: two `denied` rows of one unit in one
  session count once as "denied again", and across two sessions not at all; a `denied` after
  its census row's `loaded` in the same context counts as violated; a compiled unit with no
  row is listed as never fired. `…::test_units[case]`. {#ac-3}
- **AC-4 Bands.** With rows 10, 31 and 91 days before `--as-of`: the 31-day agent is flagged
  for the project and the 91-day one for the template, each with numbers and an action. A
  ledger 12 days old flags nothing and says when it starts. A registered store with no ledger
  is named and the template flag is withheld. `…::test_roster_bands[case]`. {#ac-4}
- **AC-5 The PRIMER.** With a scorer reading under the band: the share, the band, `primer`
  flagged, the action an improvement task, and neither "cut" nor "drop" anywhere in the
  output. With no reading: `not measured` and the scorer's task. `…::test_primer[case]`.
  {#ac-5}
- **AC-6 One reader each.** On one fixture, the recall section's counts equal
  `rmx telemetry --use`'s and the capture report's; the always-on section shows each seeded
  file's size, its target and its growth from the `loaded` rows; the practice section equals
  `install-hooks --check`'s practice lines. `…::test_borrowed_readers[section]`. {#ac-6}
- **AC-7 Read-only, textless, and never waiting.** Around a run, no file under the project or
  the store changes. A path, a prompt and a command planted in the fixtures appear nowhere in
  the JSON or the skeleton. The run exits 0 with no daemon up and beside a held writer.
  `…::test_read_only[case]`. {#ac-7}
- **AC-8 The skeleton.** The report ends with one row of [[#record]]'s shape: `flagged` N, N
  `undecided` entries, and a hash equal to the sha256 of the JSON at the same `--as-of`.
  `…::test_skeleton`. {#ac-8}
- **AC-9 `review-decided`.** Through `rmx rules check --on commit` on a sandbox repository
  built with real `git`: an `undecided` entry, a missing entry and an unparseable row each
  fail and name the row; a complete row passes; a commit without the ledger does not run it.
  `tests/test_instruction_checks.py::test_builtin[check/state]`, extended. {#ac-9}
- **AC-10 `review-current`.** Through `--on release`: a major release with a stale row fails
  and names `rmx review context`; a fresh row passes; `review waived L<n>` in the message
  passes and is printed; a minor release passes; the first release that ships the ledger
  passes and says why. Same test, extended. {#ac-10}
- **AC-11 The due line.** Through the generated SessionStart command: 31 days after the newest
  row, `startup` and `resume` each print one line under 300 B, and `compact` and `clear` print
  none; at 29 days none; an unreadable ledger prints a line naming it; with SessionStart not
  enabled, `--check` says the line is not announced.
  `tests/test_hook_wiring.py::test_review_due_line[case]`. {#ac-11}
- **AC-12 Measured, then the first row.** On copies of the live ledgers under the scratchpad:
  the wall time and each section's source rows, pasted in the summary. After the install the
  lead runs the review on the dev tree, puts each flagged item to the user and commits the
  first row. I1.h's spec cites it as its before-reading. {#ac-12}

## Mutations {#mutations}

| # | Mutation on `src/` | Must fail |
|---|---|---|
| M1 | a section with no instrument is left out instead of `not measured` | AC-2 |
| M2 | "denied again" counted across sessions | AC-3 |
| M3 | a ledger younger than the band still flags | AC-4 |
| M4 | a fleet store with no ledger read as "no use" | AC-4 |
| M5 | the PRIMER's action under the band reads "cut" | AC-5 |
| M6 | the verb writes a file (the report saved beside the ledger) | AC-7 |
| M7 | a path written into the JSON | AC-7 |
| M8 | `review-decided` passes an `undecided` entry; then, a missing entry | AC-9 |
| M9 | an unparseable row read as "no rows" | AC-9 |
| M10 | `review-current` ignores the waiver; then, holds a minor release | AC-10 |
| M11 | the bootstrap dropped: the first release is held | AC-10 |
| M12 | the due line printed on `compact` | AC-11 |
| M13 | an unreadable ledger prints no line | AC-11 |

## Files {#files}

| File | Change |
|---|---|
| `src/refmatrix/review.py` (new) | the report, its sections, the skeleton, the due date |
| `src/refmatrix/verbs.py`, `mcp.py`, `cli.py` | `review_context` and its adapters: a thin registration, merged before queue row 4's sha or after 29.5 ([[plan-of-plans#queue-quiet]]) |
| `src/refmatrix/checks.py` | the builtins `review-decided` and `review-current` |
| `src/refmatrix/instructions.py` | the due line, beside the SessionStart failure report |
| `src/refmatrix/templates/checks/review-decided.md`, `review-current.md` | the two units, `metadata.version: 1.0.0` (L241) |
| `workflow/context-reviews.md` (new); the generated CLI tree doc; `.claude/rmx-instructions.json` | the ledger; regenerated, never hand-merged (L337 (4)) |
| `tests/test_context_review.py` (new), `test_instruction_checks.py`, `test_hook_wiring.py`, `test_verb_parity.py`, `test_instruction_units.py` | the ACs |

## Size and waits {#size-waits}

- **Size: large** by [[orchestration#task]]: SessionStart output and a new CLI and MCP verb
  are shared paths, and four modules change. RED and GREEN in separate hands, the mutations,
  one ch-bsd pass. The POP row says "medium". {#size}
- **Waits on:** I1.b2 and I1.b3 (merged) and I1.e's runner (merged `e8e50569`). Nothing else
  holds the build: by R2 each of these only turns a section from `not measured` to measured.
  I1.g for `spawned` rows; I1.d's second batch for `invoked`; H1.c3 for the practice's
  selection and amendments; the scorer for the PRIMER. {#waits}
- **Waited on by:** I1.h, for the first row (AC-12) and the PRIMER reading. The scorer
  (`scripts/score-injection-blocks.py`, L297 (1)) is not built and has no queue row of its
  own; without it I1.h's PRIMER read is `not measured`. That is the lead's to schedule.
  {#waited-on}
- **Install:** the units and the due line reach the dev tree at the lead's `--apply`, in
  window 2 if it is still open, else at the release that carries them. {#install}
- **Not here:** the hub's daily list of overdue repos (H1.f, L225); the scorer itself; any
  removal from a roster or the template, which is the user's decision, in a row. {#not-here}

## Open questions {#open}

The recommendation is option (a) in each. {#open-lead}

1. **Where the PRIMER reading comes from.** The scorer is a script that reads transcripts and
   writes outside the tree. **(a)** the verb takes the scorer's summary file
   (`--primer-read <file>`), prints its counts, and prints `not measured` without one; it
   never runs the scorer. (b) the verb runs the scorer over the transcript archive. (c) the
   scorer moves into `src/` behind a verb of its own. {#q1}
2. **The low-reading band.** ADR 0007 recommends "under 10%, written before the read"; no
   ruling fixes the number. **(a)** 10%, one named constant, printed beside the reading.
   (b) another number, the user's. {#q2}
3. **A project with no review row yet.** **(a)** the clock starts at the ledger file's
   `metadata.created`: the line first prints 30 days later, and the release check follows the
   bootstrap; a project with no ledger file gets no line and `--check` says
   `context review: no ledger`. (b) no row means due now: the line prints from the first
   session after the install. {#q3}
4. **Where the always-on targets live.** ADR 0007's targets are refmatrix's, and the verb
   ships to every project. **(a)** an `always_on` map in `.claude/rmx-hooks.json`, a project's
   own line that `--apply` keeps; refmatrix's is filled from `adr#always-on`; a source with no
   target prints `no target`. (b) constants in `src/`. (c) sizes only, with no targets, until
   I1.h. {#q4}
5. **"Checklist steps seen afterwards".** It needs 21.5's join against STM tool events, whose
   matcher is re-measured in row 15. **(a)** the line prints `not measured: 21.5 phase M`.
   (b) a matcher is built here. {#q5}
6. **What "major" means to `review-current`.** **(a)** the version line's last part is 0 (the
   `release-deploy` skill's rule), read as [[task-I1.e-first-checks#d3]] reads the release; a
   project with no version line never has a release event, so the hold never fires there.
   (b) every release holds. {#q6}
