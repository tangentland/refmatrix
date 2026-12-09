---
gmd: "0.1"
id: orchestration
title: "Operating procedure: how the lead runs planning, tasks, reviews and releases"
tags: [workflow, governance, orchestration, process]
metadata:
  node_type: governance
  created: 2026-11-15
  updated: 2026-11-15
---

# Operating procedure {#root}

How work moves through this repo. **Rewritten lean on 2026-11-15 (L165)** after the user asked
why development had slowed to a crawl. Measured over 11-13..15: 731 commits, 40 touching `src/`;
+5.1k `src` lines against +63.6k lines of plans, specs and reviews; specs reviewed 5-9 rounds
before any code; 50 ch-bsd reports in one day. The rule now: **ceremony scales with risk**, and
code, not prose, is the output. Where [[tdd-governance]] or [[PLANNING_WORKFLOW]] say more, this
file wins.

rel: derives-from -> [[workflow-practice-review-2026-11-15]]
rel: amends -> [[tdd-governance]]
rel: amends -> [[PLANNING_WORKFLOW]]
rel: depends-on -> [[plan-of-plans#ledgers]]

## 1. Roles {#roles}

- **The lead** (the main session) dispatches, decides, merges, releases, deploys and does every
  write to a live store (announced, backed up first). It writes no tests (L613), and no `src/` beyond a
  one-line literal or config change, which it may make itself on a task branch. {#roles-lead}
- **Agents** work in their own clone, `/Volumes/littlebig/<project>-<worker>`, and are
  **read-only against every live store**: lookups via `scripts/rmx-master` read verbs or the
  read-only MCP tools; tests on throwaway stores under a short `mkdtemp()` root; never export
  `REFMATRIX_ROOT`. Agents allocate no registry ids. {#roles-agents}
- **Plans, specs, ADRs.** The lead writes plans (L391). `ch-architect` writes task specs and ADRs, and a spec's RED tests at about 8 RED rows or fewer (L613), on
  Opus 5.5 (`model: opus`, L389) at effort `xhigh` (L390). Every agent definition states its effort.
  {#roles-models}
- **Briefs:** what a brief names is the `brief` skill (`.claude/skills/brief/SKILL.md`
  `#checklist`, gated at the first Agent call); here, the orient-first step uses
  `scripts/rmx-master` (Q94 = a, L262), and agents in flight at a save-state are listed in the
  handoff. {#roles-briefs}

## 2. Planning path {#planning}

1. **Spec just in time:** a task is specced when it is next in the queue, not earlier.
2. **As long as the work needs, and concise** (L550, the user: "specs should be whatever length is
   required to define the work", "they should be concise"; supersedes L165's one page). ch-architect writes the goal, the acceptance criteria
   (each with the test that proves it), the files, and the risks. The risks answer [[self-audit]] for this
   change. No fold tables, no revision history in the spec. On a rewrite the criteria table and the `src/`
   mutation table carry over word for word, checked by a script (L244, Q77). {#one-page-scaled}
3. **One architect read**, no ch-bsd round on a spec. Open decisions go to the user with a
   recommendation.
4. **The lead's completeness review** (L557, the user: "why don't you review specs when they are
   completed. You have the most context!"): when the author reports a spec done, the lead reads
   it whole against its plan, the rulings it cites, the specs it touches and the code at master,
   and lists every missing or implicit detail, cross-spec conflict and unowned hand-off; the author
   folds the list. A single architect read approved specs that a later review found 82 gaps in
   (rev-specs, 2026-12-07). {#lead-review}
5. **Merge** and set `status: approved` in the POP row.

## 3. Task and bug path {#task}

**Process v2 (L385, L386; [[process-v2]]) governs; this section is its mechanics.** Four kinds of
work, bookkeeping as much as each needs and no more. Work dispatched before 2026-11-30 finishes on
its path. {#task-one-path}

**Feature** (functionality a plan defines; a pattern's class fix runs the same way, L415; a
major ch-bsd finding is one agent, L610, `#task-finding`):

1. **Spec** (ch-architect on Opus 5.5, `#planning`): the ACs and the RED test list, as long as the work needs and concise (L550).
2. **RED**: the listed tests, committed without the fix and seen failing at that sha by their E
   lines; the spec is approved with them (L377). A spec of about 8 RED rows or fewer: its
   architect writes and runs them in the spec's run and commits spec and tests together (L613).
   A larger feature or a class fix: a `ch-builder` with the RED brief (L392). The lead writes no
   tests.
3. **GREEN** (a second `ch-builder`, the GREEN brief; RED's test files are read-only): makes them pass and
   never modifies RED's tests; before reporting done it runs RED's tests and any it added, at its
   committed sha on a lane. Nothing else is run.
4. **Review:** ch-bsd runs at the release and at the plan's completion
   ([[process-v2#review]], L387), and over this feature's own commits when it merges if it
   changes shared code (the daemon, the store, hooks, the mod; L559). Its SKETCHY findings
   come back as bug rows; a MEH stays in the report until a second sighting (L610). The pass
   and its severity are the `bsd-pass` skill.
5. **Merge:** the lead reads the diff (`git diff --stat <red>..<green> -- <RED's test files>` is
   empty or names a ruling), runs `scripts/ptest.sh --merge-gate` in the dev tree (the `devtree`
   tier no lane can run; bug-440 for its one known false failure), merges `--no-ff`. {#task-feature}

**Change** (small: one area, no new contract) and **bug fix** (one registry row), every later bug
and small change included (L413-L415): one agent (`ch-builder`) in its own clone. **No red run:**
the lead's brief names any test; the registry symptom is the seen-failing evidence. The agent
writes that test where behaviour changes, makes the change, runs the test once on a lane at its
committed sha, and reports with a one-page summary declaring `kind: bug fix` or `kind: change`.
No spec, no RED/GREEN split, no ch-bsd. The lead reads the diff and the test output and merges.
{#task-small}

**A major ch-bsd finding** (BULLSHIT or GATE; L610, amends L415): one agent, the area's owner
(L370), in its own clone. It writes the test from ch-bsd's probe, commits it alone and sees it
fail by its E line, fixes the code and runs the test once at its committed sha; its summary
quotes the E line. ch-bsd's confirm probes the fix when it touches shared code (the daemon, the
store, hooks, the mod); elsewhere the lead's read does. {#task-finding}

**Bugs** ([[process-v2#bugs]]): every bug is a registry row; at release planning the lead groups
open rows by mechanism and code area; a row fixable alone takes the bug-fix path; rows whose fix
needs review become a **bug-fix group** (one code area, ~5 rows, fixed at its spec with
every test defined before any fix); a group runs RED and GREEN only when it holds a pattern's
class fix (L415; a major ch-bsd finding is one agent, L610), else as the efficient path above. A bug found mid-task is a new row, never
added scope. One owner per code area per release (L370): composition = the H1.c builder, the
instructions runtime = the I1.g builder. {#task-bugs}

**Merge on GO, one task per shared file set (L337).** A task merges the moment its tests are
clean and nothing holds it. Two tasks that edit the same files (the compiled instruction
artifacts, `test_instruction_units.py`, `hooks.py`) never run at once. Generated artifacts are
regenerated at a merge, never hand-merged: `scripts/merge-master.sh <clone>`. {#task-merge-on-go}

**Standing authority (L337).** Any agent logs a flake or an incidental defect as a bug row under
the id range its brief gives. Rulings record rules that change how work runs; task decisions go
in the spec or the commit. {#task-authority}

**Testing** (`lane-verify` skill): a task runs its own tests at its committed sha; tests are
re-run only when judged wrong, insufficient or broken, or on a regression; verification is the
release's full suite (`#release`). {#task-verify}

**Tests stay lean:** CLAUDE.md `#test-discipline`; the full suite has a 45-minute budget, past
which folding and deleting tests is a queue row. {#task-tests}

## 4. Release and deploy path {#release}

The release commit (the bump, step 1b's findings-ledger walk, L217), the gate and the deploy
(Q57 = b) are the `release-deploy` skill (`.claude/skills/release-deploy/SKILL.md`
`#checklist-release`, `#checklist-deploy`), gated at the version edit and the deploy pull. **Every
release gets the user's go / no-go before its cut** (L388, L401, [[process-v2#go-no-go]]): once its
scope is merged, the release ch-bsd pass runs over the merged range and the lead puts one list to
the user (the pass's findings, the bug rows opened since the last release, candidate rows), each
with its consequence and a recommendation; the user's pull-ins merge, then the cut and the full
suite (failures by E line); a second, short go / no-go only on what the suite found that the list
did not.

## 5. Lead discipline {#discipline}

- **The POP is the source of truth** for order, scope and status, at one line per queue item (L358):
  its state and its merge sha when merged. A merge, release or scope change updates that line
  in the same commit; a dispatch does not (L610: who runs what is in the launch ledger and the
  agent list); everything else (tallies, findings,
  mutant tables, verify logs, the lead's reasons) goes in the commit message or the task summary. `scripts/lane-groups.conf` edits ride those commits, never one of their own. Since task
  35.3 a POP row is its record (`workflow/pop/<kind>/<row>.md`; the POP's tables are views over
  them): a line is updated by `tools/gmd/gmd attr set` on the record and a render
  (`./scripts/lint-gmd.sh` by hand), and the commit carries the record and the rendered POP. A
  finished row's record moves by `git mv` to `workflow/finished/pop/<kind>/` with one line in
  [[pop-finished]]; other finished items move to [[pop-finished]]. {#pop-truth}
- **Ledgers, minimal.** A `Q<n>`, or the plan's own D label, for every question to the user (open
  ids listed at the end of the reply); an `L<n>` only for a decision that changes scope, order or
  what is built. No rows for relays, bookkeeping or "the agent did what was ruled". Each ledger is its own
  file (the user, 2026-11-26): [[ledger-rulings]], [[ledger-decisions]], [[ledger-questions]] in
  `workflow/ledgers/`; a row is entered there before any plan is amended. {#ledgers}
- **Proportionate process.** Before running a band, a round or a table, say what it buys in
  this case; propose the lighter path first. {#proportionate}
- **Limits give way to correctness** (L564, the user: "any limit that negatively impacts
  correctness or required specificity is exceedable"). A length, count, size, round or time limit
  is a default: where keeping it would make the work wrong or leave out what it must say, exceed
  it and say why. Run limits by the agent's raise request (L558); a code-enforced cap (an inject
  unit's size, a hook budget) by moving detail behind a pointer, or a ruling, never by cutting
  what is needed. {#limits}
- **Measure before deciding**, read-only, on a copy of `catalog.read.duckdb`. {#measure}
- **A timing states its conditions** (the user, 2026-11-26: "do the latest changes for the
  utilization/command efficiency have any impact on measurements past or planned?"). Any latency
  or CPU reading names:
  - the machine load at the time, from `workflow/review-output/utilization.jsonl` or
    `scripts/utilization.py snapshot`;
  - whether lane runs were in flight;
  - for a hook or scan-prompt timing, whether `rg` was on the PATH it ran with. Without `rg`, the
    grep floor's fallback reads the whole tree (bug-337).

  Take the reading under load and not only in a quiet window, as `feedback_measure_the_outcome_not_the_wall`
  says. Readings taken on this machine before 14:14 on 2026-11-26, while lanes ran, carry
  Spotlight's indexing of the lane worktrees (bug-336): they err high, never low. {#timing-conditions}
- **Registry:** every defect found gets a `workflow/bug_registry.md` row. {#registry}
- **Agents ask; the lead answers at once** (L562). An agent asks by `SendMessage` where its
  sources are silent or disagree ([[agent-operating-rules#asking]]). The lead answers in its next
  turn (keep turns short while agents run: a long turn holds their messages), from the rulings,
  the plan and the work in flight; a question only the user can settle becomes a `Q<n>`. Each
  question and answer goes under the brief's `## Amendments` as `- **Ruling (ask: <kind>; <anchor>)`
  (no round, L612; an answer that gives new work is an `A<n>`), committed in the agent's clone
  only (L610: one commit; master gets it at the merge), and a
  spec answer is folded into the spec. The agent reports once, in its final message; it uses
  `SendMessage` only to ask or to say it is blocked (L610). The asks per brief and per spec, by kind, are the
  measure of where briefs and specs fall short. {#asks}
- **At most 4 rounds per agent** (L612). Every amendment is one entry: a column-0 list line
  below the brief's `## Amendments`, outside a code fence. Work for the agent is `- **A<n> …`
  and is a round; the dispatch is round 1. Any other entry is `- **Raise …`, `- **Ruling …` or
  `- **Correction …` and is no round. Before every new assignment the lead counts the `A<n>`
  entries; past round 4 the work goes to a fresh agent of the same type, briefed from the old
  brief's lineage and its summary, and L370's owner rule names the fresh agent. The limits hook
  (`agent_limits.count_rounds`, `docs/INTEGRATION.md` `#agent-run-limits`) counts the same
  entries and denies every tool but `SendMessage` at a 5th round. The rule's packaged home is the
  `brief` skill `#amendments`.
  {#rounds}
- **Watch long runs, automatically** (the user, 2026-11-26: "we need a way to produce these
  utilization signals automatically. we should have seen all of this overhead sooner"). While any
  agent runs, the lead keeps `scripts/utilization.py watch --interval 300 --until <s>` running in
  the background. It samples load, memory, CPU by kind (tests, Spotlight, rmx, claude, other), the
  slots and per-group waiters, each registered clone's last commit, log and lane runs, runs on an
  old sha, and hogs. It exits 3 with the alerts at the first one. The lead acts, then restarts it.
  `snapshot` prints one sample on demand. Samples append to
  `workflow/review-output/utilization.jsonl`. {#watch}
- **Test runs go to isolated slots** (CLAUDE.md `#test-discipline` rule 9): `scripts/lane-mini.sh`
  (3 users on the Mac mini) or `scripts/lane-local.sh` (6 local users), on a committed sha. The
  local slots are split by queue group ([[plan-of-plans#groups]], the user 2026-11-26): group A
  uses rmxtest1-3 and group B uses rmxtest4-6. A repo's group is its line in
  `scripts/lane-groups.conf`; an unlisted `/Volumes/littlebig/refmatrix-*` clone takes its group
  from its name (an `i1`, `h1` or `b1` token is A, else B; L337), and any other unlisted repo is
  refused. At most 3 runs are in flight per
  clone, and the fourth is refused. Agents follow [[agent-operating-rules]]. {#one-suite}
- **The full suite runs in one direct subagent, one run at a time** (the user, 2026-11-26: "you
  can keep the full suite runs in a direct subagent not using the queue. one run one at a time").
  The release gate's full suite never uses group A's or group B's slots. It runs on merged
  `master` on its own isolated slot, `LANE_GROUP=FULL scripts/lane-local.sh <dev tree> <sha>
  <log> tests/` (user `rmxtest7`, set up by `scripts/lane-slot-add.sh 7`). It is driven by one
  `ch-runner` subagent dispatched for that run alone, which polls the log with a deadline. The slot's lock
  makes a second full suite wait for the first. The single `lockf
  /private/tmp/claude-501/rmx-test-lane.lock` lane is left for dev-tree-only tests. Batch fixes
  waiting on a gate into one release. {#full-suite}
- **Commits:** own paths by pathspec; batch doc edits (each commit re-ingests the large GMD files
  and holds the store writer, bug-177); never commit to `release`. {#commits}

## 6. Persisting a review report {#reports}

Copy a ch-bsd report to `workflow/bullshit/<UTC-stamp>-<subject>-r<n>-<sha>.md`, add its
`INDEX.md` row and `last_run.log` line, and copy any new IMPRESSIONS bullet whole (each ends in exactly one `{#id}`; the lint gate
below checks it). Update
the findings in the same commit. A finding is a record (task 35.3), and `OPEN.md` and
`CLOSED.md` are views over the records: open a finding by writing
`workflow/bullshit/findings/<id>.md` for every new BULLSHIT and handed-off SKETCHY (GATE rows
from before bsd-pass r4 stay valid); close one, so it leaves `OPEN.md` for `CLOSED.md`, only by
`tools/gmd/gmd attr set` of its `evidence` (a fix sha reachable from `master`, or an L-row), its
F5 `outcome` (upheld / overruled) and `closed` (L216); then render (`./scripts/lint-gmd.sh` by
hand). Every BULLSHIT-level row
carries the `question` attribute: the self-audit question ch-bsd named (`SA-1`..`SA-10`, `none:
<proposal>`, or `unnamed`), written by the lead; every BULLSHIT-level and GATE row carries `prior`,
`reach` and `class` from the finding's **Prior knowledge:** line (Q92 = a, L259;
[[bsd-open-findings#question-column]]); `python3 scripts/bsd-tally.py` fails on an empty cell. `IMPRESSIONS.md` is capped at 50 lines (`wc -l`); its pointer register is
`IMPRESSION_ANCHORS.md`, and the fold is in `.claude/agents/ch-bsd.local.md`. Lint
(`./scripts/lint-gmd.sh`, exit 0) before the commit.
