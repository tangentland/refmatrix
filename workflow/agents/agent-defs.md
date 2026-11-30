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
