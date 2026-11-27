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
- **Briefs** name the clone, branch, base sha, what to read, the expected artifact, and the
  hard rules above, and the **orient-first** step: `scripts/rmx-master memory recall` on the task,
  `rmx-master context` on each named file, a bug-registry search on the area, findings named in
  the report (Q94 = a, L262; the role overlays carry it too). Agents in flight at a save-state are
  listed in the handoff. Every ruling an agent needs is sent to it, not only written to the POP.
  {#roles-briefs}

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

**Small** (one module, a test-side fix, or under ~100 `src` lines, no change to a shared path):
one **isolated** agent (`scripts/agent-isolated.sh`, a headless Claude as a local `rmxtestN` user, L174)
writes the test and the fix, shows the test failing before the fix by its E line,
runs the verify set below, and reports. The summary answers [[self-audit]]. The lead reads the diff and merges. No mutations, no
ch-bsd. {#task-small}

**Large** (a shared path: ingest, the store, daemon ops, hook output, the CLI contract; or
several modules):

1. **RED** (ch-test-engineer): failing tests, proven RED at base by their E lines.
2. **GREEN** (ch-implementer): `src/` only.
3. **Mutations** on the `src/` change only; one at a time, each must FAIL a test, not hang.
4. **Verify** (below).
5. **Review: one ch-bsd pass** over the range, in its own clone, with named questions.
   ch-bsd names, for each BULLSHIT, the [[self-audit]] question that should have caught it.
   BULLSHIT → fold, then one confirm-lite. GATE → a killing test is added (seen failing on the
   mutant) or the lead rules, in an L-row, why none is possible; no new round. SKETCHY → the
   implementer folds and the lead checks the diff; no new round. MEH → noted or folded in the
   same commit. The lead may raise a severity, never lower it, and records the consequence that
   decided (consequence package, L213).
6. **Summary** (short, on the branch) with the [[self-audit]] answers. Before the merge, the
   lead runs `scripts/ptest.sh --merge-gate` in the dev tree on the branch's sha. It runs the
   `devtree` tier, which no lane can run (Q99 = a, 2026-11-26; 29.4 `#r7`). Then **merge**
   `--no-ff`.

**Verify set** (both sizes): the task's tests, plus every test file importing a changed module
(listed by grep). Never a branch full suite. Failures compared by E line with the last
release's full-suite log. {#task-verify}

**Tests stay lean:** the nine rules in CLAUDE.md `#test-discipline` (extend, don't add;
parametrize variants; entry point; real states; behaviour not source; no real waits; seen
failing; never red; the lane). {#task-tests}

## 4. Release and deploy path {#release}

1. **Release commit** on `master` bumps `pyproject.toml` and `src/refmatrix/__init__.py`. A
   change to a shared path is **major** (`0.N.0`); a fix confined to a few modules is **minor**
   (`0.N.x`); when unsure, major.
1b. **Findings ledger maintenance, in the release commit** (L217): walk every row of
   `workflow/bullshit/OPEN.md`; a row whose fix sha is now reachable from `master`
   (`git merge-base --is-ancestor <sha> master`) or that an L-row ruled moves to `CLOSED.md` with
   that evidence and its F5 outcome (upheld / overruled). Re-check the rest is still open. An open
   BULLSHIT or GATE row on code this release ships holds the release unless an L-row rules it. The
   release commit body states the counts (closed this release, still open). Run
   `python3 scripts/bsd-tally.py` (BULLSHIT by self-audit question, BULLSHIT-level and GATE by
   prior-knowledge class; exit 1 on an unfilled `question`, `prior`, `reach` or `class` cell, or
   a contradiction) and put its lines in the release commit body.
2. **Gate on merged `master`:** major → the full suite; minor → the verify set. Compared by E
   line with the previous release's log.
3. **Deploy:** `git -C ~/refmatrix pull --ff-only origin master`; `rmx daemon restart
   --relaunch`; `rmx version -v` (no `[DEV TREE]`); `rmx hub relaunch-fleet` (a stale hub:
   `rmx hub stop` + one `launchctl kickstart`); `rmx install-hooks --check` per fleet repo; a repo
   out of sync is re-installed with `rmx install-hooks --apply --force` (plain `--apply` skips a
   settings file that already has rmx hooks), after backing up every `.claude/settings*.json` and
   `.git/hooks/post-*` it touches (0.85.0 deploy, 2026-11-24).
4. **Live check** of the release's claim, after backing up `catalog.read.duckdb`, `facts.log`
   and `active`. A store-changing release needs its own user go.

## 5. Lead discipline {#discipline}

- **The POP is the source of truth** for order, scope and status: a merge, release, admission
  or scope change updates [[plan-of-plans]] in the same commit. Finished items move to
  [[pop-finished]]. {#pop-truth}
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
  `scripts/lane-groups.conf`, and an unlisted repo is refused. At most 3 runs are in flight per
  clone, and the fourth is refused. Agents follow [[agent-operating-rules]]. {#one-suite}
- **The full suite runs in one direct subagent, one run at a time** (the user, 2026-11-26: "you
  can keep the full suite runs in a direct subagent not using the queue. one run one at a time").
  The release gate's full suite never uses group A's or group B's slots. It runs on merged
  `master` on its own isolated slot, `LANE_GROUP=FULL scripts/lane-local.sh <dev tree> <sha>
  <log> tests/` (user `rmxtest7`, set up by `scripts/lane-slot-add.sh 7`). It is driven by one
  subagent dispatched for that run alone, which polls the log with a deadline. The slot's lock
  makes a second full suite wait for the first. The single `lockf
  /private/tmp/claude-501/rmx-test-lane.lock` lane is left for dev-tree-only tests. Batch fixes
  waiting on a gate into one release. {#full-suite}
- **Commits:** own paths by pathspec; batch doc edits (each commit re-ingests the large GMD files
  and holds the store writer, bug-177); never commit to `release`. {#commits}

## 6. Persisting a review report {#reports}

Copy a ch-bsd report to `workflow/bullshit/<UTC-stamp>-<subject>-r<n>-<sha>.md`, add its
`INDEX.md` row and `last_run.log` line, and copy any new IMPRESSIONS bullet whole. Update
`workflow/bullshit/OPEN.md` in the same commit: add a row for every new BULLSHIT, GATE and
handed-off SKETCHY; move a row to `CLOSED.md` only with its evidence (a fix sha reachable from
`master`, or an L-row) and its F5 outcome (upheld / overruled) (L216). Every BULLSHIT-level row
carries the `question` column: the self-audit question ch-bsd named (`SA-1`..`SA-10`, `none:
<proposal>`, or `unnamed`), copied by the lead; every BULLSHIT-level and GATE row carries `prior`,
`reach` and `class` from the finding's **Prior knowledge:** line (Q92 = a, L259;
[[bsd-open-findings#question-column]]); `python3 scripts/bsd-tally.py` fails on an empty cell. `IMPRESSIONS.md` is capped at 50 lines (`wc -l`); its pointer register is
`IMPRESSION_ANCHORS.md`, and the fold is in `.claude/agents/ch-bsd.local.md`. Lint
(`./scripts/lint-gmd.sh`, 0 errors) before the commit.
