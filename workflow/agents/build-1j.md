---
gmd: "0.1"
id: agent-brief-build-1j
title: "Brief: build-1j (ch-builder), POP row 1j parts 1-3: process v2's skills and stance text, the three retired commit checks, the spec-lessons skill"
tags: [agent-brief, process-v2, skills, checks, spec-lessons]
metadata:
  node_type: brief
  created: 2026-11-30
---

# build-1j: process v2's texts, checks and spec lessons {#root}

rel: implements -> [[process-v2]]

You are build-1j, `ch-builder`, effort `high`. Process v2 (`workflow/plans/process-v2.md`, L385-L388)
is approved and its core texts are amended (`CLAUDE.md`, `ORCHESTRATION.md`, `PROJECT_PROFILE.md`).
You bring the skills, the packaged tdd practice and the commit checks in line with it, and build
the spec-feedback skill. One agent, a "change" under v2: no spec, no RED/GREEN split, no ch-bsd. {#lead}

## Where {#where}

Clone `/Volumes/littlebig/refmatrix-1j`, branch `process-v2-texts`, base master `05688aa2`. Lane
group A (`scripts/lane-groups.conf`), at most 2 runs, never slot 7. Commit each part on its own.
Return your report as text.

## Read first {#read}

`workflow/plans/process-v2.md` whole; rulings L384-L388 in `workflow/ledgers/rulings.md`;
`/Volumes/littlebig/refmatrix-bsd-h1c3/workflow/review-output/bsd-h1c3-partial.md` (finding 1, the
stance); `workflow/implementation_summaries/task-H1.c3-practice.md` `#install-note`.

## Part 1: the texts {#part-1}

Each says what process v2 says, briefly; drop what v2 retired.

- `bsd-pass` (packaged, `src/refmatrix/templates/skills/bsd-pass/SKILL.md`, now 3.0.0): ch-bsd runs at
  a release and at a plan's completion, never per feature, no early look; each iteration narrows
  (pass 2 = pass 1's BULLSHIT fixes only, a BULLSHIT left goes to the user); SKETCHY and MEH become
  bug rows. Keep the ladder (`#severity`, `#repeats`, `#patterns`, `#docs`). Neutral text, no
  project ruling ids. Under the 10,000 B preload limit.
- the tdd practice: `stance.md` (bsd-h1c3 S1: RED/GREEN in separate hands for a feature or a bug-fix
  group; a change or a single bug fix is one agent, a needed test seen failing before the fix),
  `practice.md` where it says the same, the `dispatch-red-green` skill and its gate trigger
  (`dispatch-red-green-gate`: the classification is feature / change / bug fix / group).
- `brief` (packaged): a fixed template plus the task's delta, 40 lines or fewer; the checklist
  names the kind of work.
- `self-audit` (packaged): three questions (ran it for real; the test fails for the reason it names;
  nothing handed off on paper). Keep the ids of the three it keeps.
- `lane-verify` (local): a task runs its own tests at its committed sha; no importer sweep; tests
  re-run only when wrong, insufficient, broken or on a regression; verification is the release's
  full suite. `scripts/lane-local.sh` and `scripts/lane-mini.sh` stop adding repo guards to task runs
  (opt in with `LANE_GUARDS=1`), with the line-2 note saying so.
- `release-deploy` (local): the release commit's body carries the flow report (L384: the ratio by
  its definition, and per task the agents, lane runs, review passes, wall time); before the deploy,
  the user's go / no-go on one list (L388).
- `ch-implementer`'s local overlay: GREEN's summary has a "spec issues:" line (`#spec-feedback`).
- H1.c3's `#install-note` in its summary: the retired checks are not turned on.

Each packaged change bumps its `metadata.version` and its `templates/VERSIONS.json` row, and the
test pins (`_SKILL_VERSION` and the like); regenerate this checkout's artifacts with
`scripts/merge-master.sh`'s render step or the compose render, never by hand.

## Part 2: retire three commit checks {#part-2}

`handoff-ac`, `never-red`, `self-audit-section`: remove their unit files, their `BUILTINS` rows and
their functions in `src/refmatrix/checks.py` (keep `registry_rows`, bug-412's reader, which
`fixed-is-reachable` uses), and their cases in `tests/test_instruction_checks.py`
(`test_first_checks_table`, `test_builtin`). The kept checks: `pop-in-commit`, `registry-row`,
`seen-failing`, `fixed-is-reachable`, `open-findings`. While in `seen-failing`: accept a summary's
table row that names a test by its short name when the row or section names its file (the
friction both merges hit today, 26.7 and H1.c3); a test first.

## Part 3: the spec-lessons skill {#part-3}

- `workflow/spec-lessons.md` (GMD): `#general` and `#subject-<area>` sections (memory; instructions
  and composition; store and daemon; CLI; lanes and tests; retrieval), seeded with the five cases
  in the lead's report (`process-v2#spec-feedback` and below), each "a spec that does X → write Y"
  with a count and an example anchor:
  1. a spec changed by another task goes stale (H1.c3 AC-22 after fix-0900; instructions and
     composition) → name what other in-flight tasks touch; re-read the spec at merge;
  2. two specs contradict (26.3 AC-5 vs 26.7, 267-B2; memory) → search the area's specs for the
     behaviour changed;
  3. the test list misses the real input (bug-418's real `E none:` line, 0900-r1-B3; lanes and
     tests) → at least one test uses an observed real input;
  4. a decision contradicts the spec's own risks (I1.g D4 vs risk 3, i1g-early-B1; instructions)
     → check every decision against the risks;
  5. a spec at the wrong level (spec-1g, row 1g; general) → feature level only; the smallest
     mechanism that closes the gap.
- a local skill `spec-lessons` that carries `#general`, preloaded into `ch-architect` (a
  `SubagentStart` bind like `bsd-pass` for ch-bsd); `workflow/templates/task-spec.md` ends with
  "check the lessons for your subjects".

## Hard rules {#rules}

Read-only against every live store (lookups via
`/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` or the read-only MCP tools); no
filesystem search from `/`; tests only on a lane at a committed sha; throwaway stores under a short
`mkdtemp()` root. Run only your own tests: the test files your change touches, at your sha. A
behaviour change gets its test seen failing first (E line in the summary). No full suite.

## Orient first {#orient}

A memory recall on "process v2"; a context lookup on `checks.py`, the `bsd-pass` skill and
`stance.md`; a bug-registry search for bug-410, bug-418, bug-439, bug-446; name what you found.

## Report {#report}

Time box 150 minutes; report when each part is committed, and at the end: branch head, per part
the files and the test tallies, anything left. A one-page summary in
`workflow/implementation_summaries/process-v2-texts.md` with the three self-audit questions.

## Dispatch {#dispatch}

Dispatched 2026-11-30 ~13:45 PST by the lead (`ch-builder`, effort `high`).

## Amendments {#amendments}

All sent by SendMessage on 2026-11-30, ~13:50-14:20 PST.

1. **L389:** PROJECT_PROFILE `#agents` ch-architect on Opus 5.5 (`model: opus`); the test pin
   `_EFFORT_BY_ROLE` ch-architect `("Opus", ...)`.
2. **L390:** every packaged agent template states its effort: ch-architect xhigh; add `effort:
   high` to ch-code-reviewer, ch-doc-writer, ch-gap-master, ch-work-summary, general-purpose,
   gmd-curator; version bumps, VERSIONS rows, re-render. Profile: ch-architect "on Opus 5.5
   (`model: opus`, L389), effort `xhigh`"; a line "Every other definition states its own effort;
   unset is `high` (L390)"; pin `("Opus", "xhigh")`.
3. **L390:** ch-performance-tuner `effort: xhigh`.
4. **The user:** the architect owns ADRs; profile scope "task specs and ADRs"; ch-doc-writer "docs
   other than ADRs".
5. **L391:** the lead writes plans; ch-architect's scope is task specs and ADRs (no plans).
6. **L390:** ch-security-auditor `effort: xhigh`.
7. **L390:** ch-builder's definition effort xhigh -> high.
8. **L392:** one build agent type: the roster drops ch-test-engineer, ch-implementer and
   ch-gap-master (the composition record's `roster` becomes the explicit list, re-rendered, copies
   removed through the render); ch-test-engineer's test-strategy content moves into ch-builder's
   overlay; the profile drops the two lines and ch-builder's line covers a change, a bug fix and RED
   and GREEN as two instances (effort `high`); the pins follow; the packaged tdd texts name roles
   ("the RED agent", "the GREEN agent"), not agent types. Its own commit, after part 3.

9. **Process v2** (sent ~14:14 PST, after its parts 1-3 report): the `ch-builder` core's step 5: a task runs its own tests at its committed sha, no importer sweep, no repo-guard set; verification is the release's full suite. Version, VERSIONS row, re-render; a test first if a pin covers it. Its last item; the other cores wait for Q156; the lead takes the RED/GREEN memory and bug-407's closure note.

Also sent: the XPASS on `test_repo_instruction_artifacts_match_their_render` is the lead's
unconditional bug-441 xfail; make it conditional on the dev-tree state (instructions option on and
no `.git/hooks/commit-msg`), strict, reason bug-441.
