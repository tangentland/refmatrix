---
gmd: "0.1"
id: process-v2
title: "Process v2: specs for plan features, one agent for changes and bugs, verification and review at the release or a plan's completion, the user's go before a release (L385-L388)"
tags: [process, workflow, orchestration, tdd, bugs, ch-bsd]
metadata:
  node_type: plan
  status: approved
  created: 2026-11-30
---

# Process v2 {#root}

rel: implements -> [[ledger-rulings]]
rel: amends -> [[orchestration]]

The process catches what slips through the cracks and keeps coding, releases and the project's
integrity aligned, in service of building the product efficiently. Bookkeeping: as much as the
work needs, no more. Flexibility is intended unless it opens a pathological defect vector. Specs
work at the level of a plan's features, not of every change (the user, L385). {#purpose}

## The flow {#flow}

```
plan ─▶ feature spec + RED tests ─▶ GREEN ─▶ tests clean ─▶ lead reads ─▶ merge ──────────┐
registry row ─▶ triage ─┬▶ bug fix (one agent) ──────────────▶ lead reads ─▶ merge ──────────┤
                        └▶ bug-fix group ─▶ run as a feature (above)                        │
change (one agent) ──────────────────────────────────────────▶ lead reads ─▶ merge ──────────┤
   plan complete ─▶ ch-bsd over the plan's range (narrowing) ◀───────────────────────────────┤
   release ─▶ ch-bsd over the merged range ─▶ user go/no-go (pull-ins) ─▶ cut + full suite ◀─┘
```

## Four kinds of work {#kinds}

| kind | what it is | spec | tests | hands | review |
|---|---|---|---|---|---|
| **Feature** | functionality a plan defines | one page: ACs + the RED test list | RED writes them, seen failing at a commit without the fix | RED and GREEN: two `ch-builder` instances (L392) | the lead reads the diff; ch-bsd at the plan's completion or the release |
| **Change** | anything else small: one area, no new contract | none | a test when behaviour changes, seen failing first | one agent | the lead reads the diff |
| **Bug fix** | one registry row | none | a new test, if needed, written and seen failing before the fix | one agent: bug-fix-test | the lead reads the diff |
| **Bug-fix group** | adjacent bugs whose fix needs review | one page: the rows and their tests | all tests defined before any fix | run as a feature | as a feature; the release pass covers it |

A bug fix that needs a review is the signal to group: look for adjacent rows (same mechanism or
area) and run them together as a feature. Defining the tests first makes the review perfunctory.
{#kinds-body}

## Bugs {#bugs}

1. **Intake:** every bug is a registry row (symptom, files, cause, family, code area). Low bar.
2. **Triage at release planning:** the lead groups open rows by mechanism and code area. A row
   fixable alone goes to the bug path; rows that need review become one group.
3. **Scope:** a group is one code area and at most ~5 rows, fixed at its spec. A bug found
   while working is a new row for the next group, not scope added mid-task.
4. **Coordination:** groups are queue rows in the plan-of-plans. One owner per code area per
   release (L370); a fix in an area in flight goes to that area's owner.

## Testing {#testing}

- **RED** (features, groups): seen failing at a commit holding the test, not the fix; the E line
  goes in the summary.
- **GREEN, or the single agent:** runs RED's tests and any it added, at its committed sha on a
  lane, before it reports done. GREEN never modifies RED's tests; the lead's merge read checks it
  (`git diff --stat <red>..<green> -- <RED's test files>` is empty, or a ruling is named).
- **No re-runs** of tests already run, unless a test is judged wrong, insufficient or broken, or a
  regression appears.
- **Verification is the release's:** the full suite once on merged `master`, failures by E line
  against the last release. No importer sweeps or repo-guard sets on task runs. After the full suite, a fix is re-tested by **targeted** runs only: the tests that failed and
  the test files of the code it touched; never a second full suite (L404).
- **The suite has a time budget:** 45 minutes on the full-suite slot. Past it, folding and
  deleting tests is a queue row, not optional work.

## Review {#review}

- ch-bsd reviews **at a release** (over the release range, beside the full suite) and **at a
  plan's completion** (over the plan's range, once its features have merged), never per feature
  and never on a spec (L387). Features and groups merge on clean tests and the lead's read.
- **Each iteration narrows:** pass 1 is the range; pass 2 checks only pass 1's BULLSHIT fixes; a
  BULLSHIT left after pass 2 goes to the user. SKETCHY and MEH become bug rows, which the bug path
  triages into fixes and groups.
- Severity is the `bsd-pass` skill's (code by consequence; a repeated instruction breach is
  BULLSHIT; a re-find never escalates).

## Release go / no-go {#go-no-go}

**Before the cut** (L401), once the release's scope is merged, the user reviews one list and says
what is pulled in (L388): the release pass's BULLSHIT, SKETCHY and MEH over the merged range, the
bug rows opened since the last release and any candidate rows, each with its consequence and the
lead's recommendation (pull in and fix before the release, or ship with the row open). The
pull-ins merge; then the cut, the full suite (failures by E line, known or new) and the flow
report. Anything the suite finds that the list did not gets a second, short go / no-go. Nothing
deploys without the go.

## Spec feedback {#spec-feedback}

A spec's deficiencies feed the next spec (the user, 2026-11-30). Three steps, each on an event
that already happens:

1. **Capture.** GREEN's summary has one line, "spec issues: none" or the AC that was ambiguous,
   wrong or untestable and how it was resolved. A release or plan-completion ch-bsd finding names
   its cause (`spec` is one) with the spec's anchor. A bug row whose root cause is a spec carries
   `spec-gap: <kind>`. Each carries its **subject**: the code area of the spec's files.
2. **Fold.** `workflow/spec-lessons.md` is curated, not a log: `#general` (at most 10 lessons, any
   spec) and one `#subject-<area>` section per code area (at most 8 each: memory, instructions
   and composition, store and daemon, CLI, lanes and tests, retrieval). Each lesson is "a spec
   that does X → write Y", with a count and one example anchor. The lead folds new items at
   release beside the flow report; a lesson seen in two subjects moves to `#general`; a stale one
   is dropped. The user sees the changes in the release go / no-go.
3. **Feed.** `#general` is a skill preloaded into `ch-architect`. A spec's brief names its
   subjects, and the architect's orient step reads those sections (their anchors are in the
   index, so `rmx context` on the spec's modules reaches them too). The spec template ends with
   "check the lessons for your subjects".

## Bookkeeping that stays {#bookkeeping}

The plan-of-plans (one line per item); a spec per feature or group; a brief (a fixed template
plus the task's delta, 40 lines or fewer); a summary (one page: what changed, tests with E lines,
open items; three self-audit questions: ran it for real, the test fails for its reason, nothing
handed off on paper); a registry row per bug; the rulings ledger for rules that change how work
runs (task decisions go in the spec or the commit); the session handoff. Test logs stay out of
git; summaries quote the E lines. Commit checks: pop-in-commit, registry-row, seen-failing,
fixed-is-reachable, open-findings (release).

## Measuring the flow {#measure}

A measure, not a guard (L384). The release commit's body reports, for the release range:
(overhead + tests) : code by L384's definition, and per task the agents launched, lane runs,
review passes and wall time (from the launch ledger and the lane logs). Nothing fails on them;
they show where the process is getting fat.

## What changes now {#changes}

1. Retired: L369's early look; the critical-path pass and any per-feature pass (L387: the
   release and plan-completion passes cover them); RED/GREEN for changes and bugs (L376, L379 narrow to features and
   groups); the verify set's importer sweep and repo guards on task runs (the lanes add guards to
   release runs only); rows 1g (the lead's merge read does it) and 1h (narrowing makes the
   re-find key moot); the commit checks handoff-ac, never-red, self-audit-section.
2. Tests: the 115 per-round and per-bug test files (43k lines) fold into their feature files;
   process-only tests (~12k lines) cut to those that guard the live store and the generated
   config. One test-only change, one agent.
3. Archive: committed test logs (302k lines) leave git; closed review reports and finished plans
   move to an archive outside the corpus.
4. Texts amended: `CLAUDE.md` (`#task-completion-workflow`, `#test-discipline` 9),
   `ORCHESTRATION.md` `#task`, `PROJECT_PROFILE.md` `#agents`, the `bsd-pass`, `brief`,
   `self-audit`, `lane-verify` and `dispatch-red-green` skills, the RED/GREEN memory. The packaged
   chain (Q156) follows the same shape for consumers.
5. Spec feedback (`#spec-feedback`): `workflow/spec-lessons.md` seeded from 2026-11-30's five
   cases, the preloaded skill, GREEN's summary line, the template line. One `ch-builder`.
6. In flight: work already dispatched finishes on its current path.
