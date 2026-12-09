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
registry row ─▶ triage ─┬▶ bug fix (one agent, no red run) ──▶ lead reads ─▶ merge ──────────┤
                        └▶ class fix ─▶ RED and GREEN (above)                                │
ch-bsd BULLSHIT ─▶ area owner: probe test, seen failing, fix ─▶ lead reads ─▶ merge ─────────┤
change (one agent, no red run) ──────────────────────────────▶ lead reads ─▶ merge ──────────┤
   plan complete ─▶ ch-bsd over the plan's range (narrowing) ◀───────────────────────────────┤
   release ─▶ ch-bsd over the merged range ─▶ user go/no-go (pull-ins) ─▶ cut + full suite ◀─┘
```

## Four kinds of work {#kinds}

| kind | what it is | spec | tests | hands | review |
|---|---|---|---|---|---|
| **Feature** | functionality a plan defines (its first build) | complete and concise, no page limit (L550): ACs + the RED test list | RED writes them, seen failing at a commit without the fix: at about 8 RED rows or fewer the architect, with the spec in the same run (L613) | RED and GREEN in separate hands: the architect or a `ch-builder` RED, a `ch-builder` GREEN (L392, L613) | the lead reads the diff; ch-bsd at the plan's completion or the release |
| **Change** | anything else small: one area, no new contract | none | the lead's brief names any test; no red run (L413, L414) | one agent | the lead reads the diff and the test output |
| **Bug fix** | one registry row | none | the lead's brief names any test; the row's symptom is the seen-failing evidence; no red run (L413) | one agent | the lead reads the diff and the test output |
| **Bug-fix group** | adjacent bugs fixed together (one mechanism or area) | the rows and their tests | the lead's brief names them; RED and GREEN only when the group holds a class fix (L415, L610) | one agent, or RED and GREEN under that condition | as the kind it runs as; the release pass covers it |

**The dividing line (L415, amended by L610 and L613).** RED and GREEN in separate hands for
**initial development** (a feature's first build, with its spec) and a **pattern-driven action**
(a PATTERN file's class fix, a CLASS-FIX row). RED is the architect's, with the spec in the same
run, for a spec of about 8 RED rows or fewer; a larger feature and a class fix take a RED agent;
GREEN is always its own agent, and the lead writes no tests (L613). **The efficient path**
for every later bug and small change, SKETCHY bug rows included: one agent, the lead's
brief names any test, no red run, the agent runs it once at its committed sha, and the lead
reviews the diff and the output before the merge. The `seen-failing` check reads the summary's
declared kind (`kind: bug fix` or `kind: change` needs no E line; a feature does).
L610 (2026-12-08): a major ch-bsd finding is one agent, the area's owner: the test written from
ch-bsd's probe and seen failing (its E line), then the fix; ch-bsd's confirm stays for shared
code. RED and GREEN stay for a feature's first build and a class fix. {#kinds-body}

## Bugs {#bugs}

1. **Intake:** every bug is a registry row (symptom, files, cause, family, code area). Low bar.
2. **Triage at release planning:** the lead groups open rows by mechanism and code area. A row
   fixable alone goes to the bug path; rows that need review become one group.
3. **Scope:** a group is one code area and at most ~5 rows, fixed at its spec. A bug found
   while working is a new row for the next group, not scope added mid-task.
4. **Coordination:** groups are queue rows in the plan-of-plans. One owner per code area per
   release (L370); a fix in an area in flight goes to that area's owner.

## Testing {#testing}

- **RED** (a feature's first build, a class fix; by its architect at about 8 RED rows or fewer,
  L613; and the one agent on a major ch-bsd finding, L610): seen failing at a commit
  holding the test, not the fix; the E line goes in the summary. **No red run** for a bug fix or
  a change (L413, L414): the registry symptom is its evidence, and the lead reviews the output.
- **GREEN, or the single agent:** runs RED's tests and any it added, at its committed sha on a
  lane, before it reports done. GREEN never modifies RED's tests; the lead's merge read checks it
  (`git diff --stat <red>..<green> -- <RED's test files>` is empty, or a ruling is named).
- **No re-runs** of tests already run, unless a test is judged wrong, insufficient or broken, or a
  regression appears.
- **Verification is the release's:** the full suite once on merged `master`, failures by E line
  against the last release. No importer sweeps or repo-guard sets on task runs (L608, L609:
  the lanes add the repo guards to a task's final run; earlier runs pass `LANE_GUARDS=0`). After the full suite, a fix is re-tested by **targeted** runs only: the tests that failed and
  the test files of the code it touched; never a second full suite (L404).
- **The suite has a time budget:** 45 minutes on the full-suite slot. Past it, folding and
  deleting tests is a queue row, not optional work.

## Review {#review}

- ch-bsd reviews **at a release** (over the release range, before the cut, L401: the user's go
  / no-go reads its findings, then the cut and the full suite) and **at a plan's completion** (over the plan's range, once its features have merged), and when a feature that changes shared code merges (its own commits,
  L559); never on a spec (L387). Features and groups merge on clean tests and the lead's read.
- **Each iteration narrows:** pass 1 is the range; pass 2 checks pass 1's BULLSHIT fixes and the
  code each fix touched (L559: a fix that breaks its neighbour was invisible); a
  BULLSHIT left after pass 2 goes to the user. A feature that changes shared code (the daemon,
  the store, hooks, the mod) also gets a ch-bsd pass over its own commits when it merges (L559). SKETCHY becomes a bug row, which the bug path
  triages into fixes and groups. L610: a MEH stays in the report and gets a row only at a second
  sighting; pass 2 runs on shared code only.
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
plus the task's delta, as long as the task needs and concise; L563 retired the 40-line cap); a summary (one page: what changed, tests with E lines,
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

1. Retired: L369's early look; the critical-path pass and any per-feature pass but a shared-code
   feature's at its merge (L387, L559: the release and plan-completion passes cover them); RED/GREEN for changes and bugs (L376, L379 narrow to features and
   groups); the verify set's importer sweep and repo guards on task runs (the lanes add guards to
   release runs only); rows 1g (the lead's merge read does it) and 1h (narrowing makes the
   re-find key moot); the commit checks handoff-ac, never-red, self-audit-section.
   L608 (2026-12-08): task runs also carry the repo guards; LANE_GUARDS=0 is the one opt-out.
   L609 (2026-12-08): only a task's final run (the sha the lead merges) carries them; every
   earlier run passes LANE_GUARDS=0.
   chg-guards (2026-12-08): the final run carries only the guards its branch's diff can turn red,
   by each guard's `code` / `process` label; LANE_GUARDS=all carries every one (the nightly).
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
7. L413-L415 (2026-11-30, row 1l) amend items 1 and 4 and `#kinds`: a bug fix and a change run
   with no red run (the lead's brief names any test, the lead reviews the diff and the output);
   RED and GREEN stay for initial development, a major ch-bsd finding and a pattern's class fix.
   The packaged chain (`/ch-specify`, `/ch-tasks`, `/ch-implement`, `/ch-review`, `/ch-test-gen`)
   follows, `ch-test-engineer`, `ch-implementer` and `ch-gap-master` leave the packaged set
   (`ch-builder` is the one build agent), and the practice stance, `dispatch-red-green`,
   `ch-builder` and the `seen-failing` check say it.
8. L610 (2026-12-08, the user: "do all of them"; [[overhead-cuts-2026-12-08]]): a major ch-bsd
   finding is one agent (cut 1); an amendment is committed in the agent's clone only (cut 3);
   an agent reports once, in its final message (cut 4); the POP changes at merges and releases,
   not at a dispatch (cut 5); a MEH stays in the report until a second sighting (cut 6); the
   impressions window is capped at 80 lines and folded once per release (cut 7). Cut 2 (the run
   limits) is chg-lc's code.
9. L612 (2026-12-08): an agent gets at most 4 rounds; each `- **A<n> …` amendment that gives it
   new work is one, a `Raise`, `Ruling` or `Correction` is none, and past round 4 a fresh agent
   takes the work (ORCHESTRATION `#rounds`, the `brief` skill `#amendments`). L613 (2026-12-08):
   a feature of about 8 RED rows or fewer has its RED written by its architect, with the spec in
   the same run; a larger feature and a class fix keep a RED agent; the lead writes no tests
   (the stance, `dispatch-red-green`, `brief`, `ch-architect`, `ch-builder`, `CLAUDE.md`,
   `PROJECT_PROFILE.md` `#agents`, ORCHESTRATION `#task`).
