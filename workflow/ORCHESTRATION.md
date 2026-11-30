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
  write to a live store (announced, backed up first). It writes no `src/` or tests beyond a
  one-line literal or config change, which it may make itself on a task branch. {#roles-lead}
- **Agents** work in their own clone, `/Volumes/littlebig/<project>-<worker>`, and are
  **read-only against every live store**: lookups via `scripts/rmx-master` read verbs or the
  read-only MCP tools; tests on throwaway stores under a short `mkdtemp()` root; never export
  `REFMATRIX_ROOT`. Agents allocate no registry ids. {#roles-agents}
- **Models.** Plans and specs on Fable (`model: fable`); everything else on the agent default.
  {#roles-models}
- **Briefs:** what a brief names is the `brief` skill (`.claude/skills/brief/SKILL.md`
  `#checklist`, gated at the first Agent call); here, the orient-first step uses
  `scripts/rmx-master` (Q94 = a, L262), and agents in flight at a save-state are listed in the
  handoff. {#roles-briefs}

## 2. Planning path {#planning}

1. **Spec just in time:** a task is specced when it is next in the queue, not earlier.
2. **One page, scaled.** ch-architect writes the goal, the acceptance criteria (each with the test that
   proves it), the files, and the risks. The risks answer [[self-audit]] for this change. No fold tables, no revision history in the spec.
   The page is the prose (goal, files, risks): one page for up to 10 criteria, plus about a third of a page
   per further 10, plus what other essential content needs (an interface, a format or a contract the tests
   pin). The criteria table and the `src/` mutation table are not counted; on a rewrite they carry over
   word for word, checked by a script (L244, Q77). {#one-page-scaled}
3. **One architect read**, no ch-bsd round on a spec. Open decisions go to the user with a
   recommendation.
4. **Merge** and set `status: approved` in the POP row.

## 3. Task and bug path {#task}

**One path (L355, the user, 2026-11-29; amended by L376, L377, L379 on 2026-11-30). It governs where the text below differs.** For a `src/` change, the agent that writes the tests never makes them pass (L379, the user: "I just don't want the agent that wrote the tests being the one that clears them"): a RED agent (`ch-test-engineer`) writes the tests at spec time, committed with the spec and seen failing there by their E lines, and the spec is approved with them (L377); a separate GREEN agent (`ch-implementer`, which writes no tests) makes them pass and never changes a spec test without a ruling. Text, docs, unit data and test-only work keep one agent (L354). The lead reads the diff; the changed area's tests pass on a lane; merge. ch-bsd runs once per release, over the release's range, beside its full suite (L356), and once on a task that touches a critical path (L357: `src/` code that runs inside a hook, code that writes the store, the release / deploy path), before it merges; such a task also gets an early ch-bsd look at its spec and its test-first commit, before the change, scoped to the task only, whose findings become acceptance criteria (L369). One builder owns each code area for a release (L370): composition = the H1.c builder, the instructions runtime = the I1.g builder; a fold or finding in an area goes to its owner. What each finding earns, and what holds the merge or release, is the `bsd-pass` skill (`#severity`, `#repeats`, `#patterns`, `#docs`). No mutation loop, no confirm pass (a BULLSHIT fix gets bsd-pass's one confirm by probe), no replay gate, no measurement row before mod start. Rulings record only the user's decisions; the lead's go in commit messages. The POP gets one line per row, at merge. Progress is task merges and installed features per day. The one agent of a non-`src/` task is `ch-builder`, and a lane suite run on its own is `ch-runner`, at the effort `.claude/PROJECT_PROFILE.md` `#agents` sets (L362, L363); never `general-purpose` for rmx work. {#task-one-path}

**Small** (one module, a test-side fix, or under ~100 `src` lines, no change to a shared path):
for a `src/` change, a RED and a separate GREEN agent as in `#task-one-path` (L379); otherwise one `ch-builder` in its own littlebig clone, or one **isolated** agent (`scripts/agent-isolated.sh`, a headless Claude as a local `rmxtestN` user, L174; its `--agent ch-builder` launch is unprobed under `--setting-sources user`)
writes the test and the fix, shows the test failing before the fix by its E line,
runs the verify set below, and reports. The summary answers [[self-audit]]. The lead reads the diff and merges. No mutations, no
ch-bsd. {#task-small}

**Large** (a shared path: ingest, the store, daemon ops, hook output, the CLI contract; or
several modules):

1. **RED** (ch-test-engineer): failing tests, proven RED at base by their E lines.
2. **GREEN** (ch-implementer): `src/` only.
3. **Mutations** on the `src/` change only; one at a time, each must FAIL a test, not hang.
   Superseded by [[#task-one-path]] (no mutation loop).
4. **Verify** (below).
5. **Review: one ch-bsd pass** over the range. Superseded by [[#task-one-path]] and the
   `bsd-pass` skill's `#checklist-lead` item 1: ch-bsd runs once per release and once on a
   critical-path task, which also gets the early look (L369). The pass, the severity levels
   and what each earns are the `bsd-pass` skill (`.claude/skills/bsd-pass/SKILL.md`, gated at the ch-bsd
   dispatch; consequence package, L213): what holds the merge and what becomes a bug row are its
   `#severity`, `#repeats`, `#patterns` and `#docs`.
6. **Summary** (short, on the branch) with the [[self-audit]] answers. Before the merge, the
   lead runs `scripts/ptest.sh --merge-gate` in the dev tree on the branch's sha. It runs the
   `devtree` tier, which no lane can run (Q99 = a, 2026-11-26; 29.4 `#r7`). Then **merge**
   `--no-ff`.

**Small path for non-hook instruction work (L354, the user, 2026-11-29).** Units, skills, agent
definitions, template and package data, and docs: one agent writes the tests and the change, the
lead reads the diff and merges; no RED/GREEN split, no mutation run, no ch-bsd. `src/` code that
runs inside a hook (the dispatcher, the matcher, the compiler) keeps the large path with one ch-bsd
pass. {#task-small-instruction}

**Merge on GO, one task per shared file set (L337).** A task merges the moment its verify set is
clean and nothing holds it; no task waits for a batch (a release still batches merged tasks).
Two tasks that edit the same files (the compiled instruction artifacts, `test_instruction_units.py`,
`hooks.py`) never run at once: an instruction-chain task is paired with an unrelated row.
Generated artifacts (`.claude/rmx-instructions.json`, the prefilter) are regenerated at a merge,
never hand-merged: an agent merges master into its clone with `scripts/merge-master.sh <clone>`,
which regenerates them, stops on any other conflict (resolve it, then `--continue`) and proves
the result equals a fresh compile (POP row V1). {#task-merge-on-go}

**Standing authority (L337).** RED updates an expectation a rebase made stale without a ruling,
quoting the E line before and after. Any agent logs a flake or an incidental defect as a bug row
under the id range its brief gives. Rulings are for scope and design. {#task-authority}

**Verify set** (both sizes): how it is built, run and read is the `lane-verify` skill
(`.claude/skills/lane-verify/SKILL.md`, gated at the first test run). {#task-verify}

**Tests stay lean:** the nine rules in CLAUDE.md `#test-discipline` (extend, don't add;
parametrize variants; entry point; real states; behaviour not source; no real waits; seen
failing; never red; the lane). {#task-tests}

## 4. Release and deploy path {#release}

The release commit (the bump, step 1b's findings-ledger walk, L217), the gate and the deploy
(Q57 = b) are the `release-deploy` skill (`.claude/skills/release-deploy/SKILL.md`
`#checklist-release`, `#checklist-deploy`), gated at the version edit and the deploy pull. A
store-changing release needs its own user go.

## 5. Lead discipline {#discipline}

- **The POP is the source of truth** for order, scope and status, at one line per queue item (L358):
  its state, its agent and clone while in flight, its merge sha when merged. A dispatch, merge,
  release or scope change updates that line in the same commit; everything else (tallies, findings,
  mutant tables, verify logs, the lead's reasons) goes in the commit message or the task summary. `scripts/lane-groups.conf` edits ride those commits, never one of their own. Finished
  items move to [[pop-finished]]. {#pop-truth}
- **Ledgers, minimal.** A `Q<n>`, or the plan's own D label, for every question to the user (open
  ids listed at the end of the reply); an `L<n>` only for a decision that changes scope, order or
  what is built. No rows for relays, bookkeeping or "the agent did what was ruled". Each ledger is its own
  file (the user, 2026-11-26): [[ledger-rulings]], [[ledger-decisions]], [[ledger-questions]] in
  `workflow/ledgers/`; a row is entered there before any plan is amended. {#ledgers}
- **Proportionate process.** Before running a band, a round or a table, say what it buys in
  this case; propose the lighter path first. {#proportionate}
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
`workflow/bullshit/OPEN.md` in the same commit: add a row for every new BULLSHIT and
handed-off SKETCHY (GATE rows from before bsd-pass r4 stay valid); move a row to `CLOSED.md`
only with its evidence (a fix sha reachable from
`master`, or an L-row) and its F5 outcome (upheld / overruled) (L216). Every BULLSHIT-level row
carries the `question` column: the self-audit question ch-bsd named (`SA-1`..`SA-10`, `none:
<proposal>`, or `unnamed`), copied by the lead; every BULLSHIT-level and GATE row carries `prior`,
`reach` and `class` from the finding's **Prior knowledge:** line (Q92 = a, L259;
[[bsd-open-findings#question-column]]); `python3 scripts/bsd-tally.py` fails on an empty cell. `IMPRESSIONS.md` is capped at 50 lines (`wc -l`); its pointer register is
`IMPRESSION_ANCHORS.md`, and the fold is in `.claude/agents/ch-bsd.local.md`. Lint
(`./scripts/lint-gmd.sh`, exit 0) before the commit.
