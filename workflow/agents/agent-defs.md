---
gmd: "0.1"
id: agent-brief-agent-defs
title: "Brief: agent-defs, the one-path builder and runner agent definitions (L362, L363), ch-bsd effort xhigh, effort by role in brief"
tags: [agent-brief, agents, instructions, small-path, effort]
metadata:
  node_type: brief
  created: 2026-11-29
---

# agent-defs: a builder and a runner, so no general-purpose agent is used {#root}

rel: implements -> [[ledger-rulings#rulings]]

The user ruled that rmx work never runs on `general-purpose` (L362) and that the builder and
runner definitions are written now (L363), so H1.c3 on uses them. This is instruction text and
template data, so it takes the small path (L354): you write the tests and the change, the lead
reads the diff. No ch-bsd pass (no hook runtime, store write or deploy step changes). {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-agent-defs`, branch `task-agent-defs-builder-runner`,
  base master `2364ba46` (fast-forward the clone first: it was cut at `d1a2a811`). Lane group
  B. Commit only there. H1.c2 (in flight, `/Volumes/littlebig/refmatrix-h1c2`) adds
  `templates/VERSIONS.json` and stamps every agent; this branch merges AFTER it, so when H1.c2 is
  on master, merge master in (`scripts/merge-master.sh`) and add your files' VERSIONS rows with
  its `scripts/template-versions.py`.

{#where-body}

## The change {#build}

1. **A one-path builder** agent definition, packaged in `src/refmatrix/templates/agents/` like
   the others (stack-neutral core, `{#project-profile}` section, the overlay line H1.c's guard
   wants, `metadata.version: 1.0.0`), name `ch-builder` (the `ch-` prefix for now; the rename
   to `rmx:`/`rmx-` is row 7's, L361 Q134). Its job is L355 (c)'s one path: it writes the test
   AND the change, each test seen failing first by its E line on the lane at a commit with the
   test and not the fix; fixes classes, not sites (bsd-pass `#patterns`); writes the
   implementation summary with the self-audit answers; reports as text. Preloads: `self-audit`,
   `lane-verify` and its `-local` overlay. `effort: xhigh` (L362: `src/` builders). Tools: Read,
   Write, Edit, Grep, Glob, Bash, and the read-only refmatrix MCP tools the other ch-* agents
   list. Read `ch-implementer.md` and `ch-test-engineer.md` for what to keep; do NOT change them
   (consumers may still run the RED/GREEN split; reconciling them is row 7's).
2. **A runner** definition, `ch-runner`: runs a named test set or the full suite on a lane slot
   on a committed sha, polls its log with a deadline, compares failures with a baseline log by E
   line (same test same E; same test new E; new test), names the registry row for each known
   failure, changes no file but the copied log. Preloads `lane-verify`. `effort: medium` (L362).
   Tools: Read, Grep, Glob, Bash, the read-only MCP tools.
3. **This repo's overlays:** `.claude/agents/ch-builder.local.md` and `ch-runner.local.md` carry
   this project's facts the briefs keep repeating: `scripts/rmx-master` read verbs; read-only on
   every live store, the global one included; never `REFMATRIX_ROOT`; never search from `/`;
   the lanes (`lane-mini.sh` / `lane-local.sh`, groups, at most 2 runs at once, never slot 7
   except the release full suite); the nine repo guards plus `test_template_versions`; lint with
   `RMX_DEV_PYTHON`; no `rm -rf` in the shared session scratchpad. Generate the installed
   copies and the `-local` skills the way H1.c does (the clone's dev code, a throwaway HOME).
4. **ch-bsd `effort: xhigh`** (L362) in its packaged core; bump its version by L241 (patch).
5. **The `brief` skill** (`templates/skills/brief/SKILL.md`): one checklist line, "the agent
   type and effort by role (L362)", naming the table: ch-bsd xhigh; `ch-builder` xhigh for
   `src/`, effort high passed on the call for text, unit data and mechanical edits; ch-architect
   on Fable high; `ch-runner` medium; read-only lookups low to medium; never `general-purpose`
   for rmx work. Bump its version (minor). Its gate text changes with it.
6. **The packaged `general-purpose.md`** stays for now (consumers may use it); do not edit
   `CLAUDE.md` (the lead's). Census: list everything in this repo that tells an agent or the lead
   to dispatch `general-purpose` (skills, ORCHESTRATION, templates; briefs under
   `workflow/agents/` are history, skip them), each with a one-line fix, and apply the fixes in
   skills and templates.
7. **Tests:** extend the existing agent / composition tests (`tests/test_hooks.py`'s core
   guards, `tests/test_composition.py`, `tests/test_instruction_units.py` for the brief skill),
   no new per-task file: both new cores pass H1.b's stack-neutral guards and H1.c's composition
   (a `skills:` line, the overlay), each seen failing first.

{#build-body}

## Rules and report {#rules}

- **Orient first:** a memory recall on agent definitions / composition / effort, context lookups
  on `compose.py` and `templates/agents/ch-implementer.md`, a bug-registry search (the
  `generated-config` family). Name what you found.
- Read-only against every live store; lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools; never export `REFMATRIX_ROOT`; never run `rmx sync/ingest/memory add|forget/daemon/hub`;
  never search the filesystem from `/`; no `rm -rf` in the shared session scratchpad.
- Tests through `scripts/lane-mini.sh` or `scripts/lane-local.sh` (group B) on committed shas, at
  most 2 at once, never slot 7. Verify set: the files you touch, every importer of a module you
  change, the nine repo guards. Lint 0/0 with `RMX_DEV_PYTHON`.
- Report as text by SendMessage to `team-lead`: head sha, the seen-failing E lines, tallies with
  log names, the general-purpose census, open items. Box: 90 minutes for the work before H1.c2
  merges; the VERSIONS step follows its merge.

{#rules-body}

## Amendments after dispatch {#amendments}

The lead's messages to this agent after its brief, verbatim, oldest first.

### Amendment 1, 2026-11-30T04:18:00.546Z {#amendment-1}

```text
Both of your lane runs finished hours ago; the completion notices never reached you. Lead read them: agent-defs-verify.log (mini rmxtest2, ccc8b9f1) = 1284 passed, 1 skipped, exit 0, 17:44; agent-defs-red.log (5a4120a5) = 22 failed, 552 passed. Read both logs yourself, check the 22 RED E lines are each the intended reason (e.g. test_preload_guard_fails_on_a_planted_input and test_check_classes[init-then-check] and test_repo_hooks_in_sync are in the RED set: say why each fails at 5a4120a5 and is not an unrelated breakage), then send your report to team-lead by SendMessage as the brief says: head sha, the seen-failing E lines, tallies with log names, the general-purpose census with one-line fixes, open items. H1.c2 has not merged yet (its builder is held on a permission prompt), so the VERSIONS step still waits; do not merge master now. No new lane runs unless the report needs one.
```

### Amendment 2, 2026-11-30T06:17:54.323Z {#amendment-2}

```text
Fold for agent-defs, which the lead's diff read found. The cause is the lead's brief: you flagged it yourself, and it is right to fix it now. Packaged skill text must be stack- and project-neutral, like the cores (H1.b), but templates/skills/brief/SKILL.md item 8 names L362, "rmx work", ch-bsd and Fable. The project-specifics guard (test_packaged_templates_hold_no_project_specifics and its LQ_ID / ROLE / _PROJECT_SPECIFIC checks) reads agents and commands only, so a packaged skill can carry a workstation or project fact unseen. That is a sibling gap: fix the class, not the site.
1. Census first: run project_specifics() over every packaged skill under src/refmatrix/templates/skills/ (brief, bsd-pass, self-audit, the ch-*-<stack> skills) and list the hits per file.
2. Make the packaged brief item 8 neutral: "The agent type and effort by role, from the project's agent table (its profile or the brief overlay): a defined role for every dispatch; never a general-purpose agent where a role fits." Move the concrete table (ch-bsd xhigh; ch-builder xhigh for src/, high passed on the call for text, unit data and mechanical edits; ch-architect on Fable high; ch-runner medium; read-only lookups low to medium; never general-purpose for rmx work; L362) to this repo's .claude/PROJECT_PROFILE.md as a new `## Agents and effort {#agents}` section, and point the installed brief copy to it however this repo's generator allows. If the installed copy can only equal the template, the profile section is enough: the brief's line names "the project's agent table".
3. Extend the guard to packaged skills (_packaged_markdown or a sibling), with one planted must-fail case for a skill, seen failing first at a commit holding the test and not the text fix: the brief's L362 line is the natural E line.
4. If the census in 1 finds hits in other packaged skills, fix each in text when it is a one-line neutral rewrite. If it is more than that (e.g. bsd-pass is project-bound by design), stop and report the list before changing anything; do not widen scope on your own.
Bump versions by L241 (brief is already at 1.1.0 on this branch; a further text change on an unmerged branch stays 1.1.0). Verify on group B as before: one RED run, one verify run, at most 2 in flight. This time, read your own logs after the expected duration; do not wait on a notice (the last two never arrived). Report as text to team-lead. H1.c2 is still unmerged, so the VERSIONS step waits. Box: 60 min.
```

{#amendments-body}

### Amendment after the restart, 2026-11-30T09:26Z {#amendment-restart}

```text
Lead: H1.c2 merged on master at 396c0afd (bug-399's strict xfail 9880f650 and bug-398's fixtures
0ab6ca31 are on master too). Resume from #resume-point: scripts/merge-master.sh on your clone; the
scripts/template-versions.py rows for every packaged file this branch changed (ch-builder,
ch-runner, ch-bsd, ch-doc-writer, ch-performance-tuner, the brief and self-audit skills; H1.c2's
test_template_versions now guards them, so a missing row fails it); one verify run (the changed
area's tests, importers, the nine guards and test_template_versions); report. Known non-yours:
bug-282's mini-only pair, bug-399 (xfail strict).
```

## Resume point at save time (2026-11-29 23:3x PST) {#resume-point}

Built and folded: head `de6b763f` (`ccc8b9f1` the change, `00459104`/`6130c176` the fold's tests).
RED `agent-defs-red.log` (22, intended) and `agent-defs-fold-red.log` (2, intended); verify
`agent-defs-verify.log` (1284) and `agent-defs-fold-verify.log` (1287 passed, 1 skipped), all in
the clone's `workflow/review-output/`. The lead read the diff. Left: after H1.c2 merges,
`scripts/merge-master.sh`, then `scripts/template-versions.py` rows for ch-builder, ch-runner,
ch-bsd, ch-doc-writer, ch-performance-tuner, the brief and self-audit skills; one verify run; report.
The lead then merges with its census lines (ORCHESTRATION `#task-one-path`, `#task-small`,
`#full-suite`; CLAUDE.md `#agent-skill-workflow`; `scripts/agent-isolated.sh` `--agent ch-builder`).

{#resume-point-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-30T01:27 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `aagent-defs-2337c340a112e34e` | general-purpose (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-aagent-defs-2337c340a112e34e.jsonl` |

{#dispatch-body}
