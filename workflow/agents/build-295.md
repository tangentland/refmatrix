---
gmd: "0.1"
id: agent-brief-build-295
title: "Brief: build-295, task 29.5 lean: the cli.py package move by tool, full suite equal before and after (L355 (b))"
tags: [agent-brief, ch-builder, plan-29, cli, module-split]
metadata:
  node_type: brief
  created: 2026-11-30
---

# build-295: the `cli.py` package move {#root}

rel: implements -> [[task-29.5-split-giant-modules]]

29.5 lean (L355 (b), spec approved `46e58b2a`): `src/refmatrix/cli.py` becomes the package
`src/refmatrix/cli/`, every move made by a tool, the click tree and help text byte-identical at
every commit, the full suite equal at the base and the end. One path (L355): you write the tool,
its tests, the guards and the moves, each test seen failing first; the lead reads the diff. A
mechanical move is not a critical path: no ch-bsd (L355 (c)). {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-295`, branch `task-29.5-cli-package`, base master
  `a91039ba` (lane group B). Commit only there. Before any merge of master: `git -C <clone>
  fetch origin` and fast-forward the clone's local `master` (bug-402).
- **The window (R9):** no other branch edits `cli.py` while you run; the lead holds it. If master
  moves and `cli.py` changed in it, stop and report.

{#where-body}

## What to build {#build}

- The spec: `workflow/plans/plan-29-code-quality-tasks/task-29.5-split-giant-modules.md`, all of
  it: R0 (the four inventories, **stop and report if a production spawn site relies on two
  copies**), R1 (ADR 0006 is the design: `docs/adr/0006-*`), R2, R2b and its three guards, R3
  (`tools/split_module.py` + `tools/split_maps/cli.json`, `--check <parent>`), R4 (commit 0, the
  rename, one commit per member smallest first; the gate table), R9's doc corrections. AC-1 to
  AC-4, AC-7, AC-11 to AC-13. Its `#out-of-scope` list is out.
- Standing decisions (the spec's `#decisions`): D16 the core stays in `cli/__init__.py`, D18 the
  tree compared as a sorted dump, D24 one copy under `-m`; Q124 the ratchet keyed by module and
  names; L350 (2) `session_cmds` cut in four. The spec's two open questions were decided at its
  approval (`4274f0ae`): (1) D23's short step stays and is **the lead's** at the merge (you do
  not touch any store); (2) you run now, beside H1.c3, which does not edit `cli.py`.
- **The full suite twice on `rmxtest7`** (R4): at the base sha before any change and at the final
  sha: `LANE_GROUP=FULL scripts/lane-local.sh <clone> <sha> <log> tests/`. Slot 7 is held by
  release 0.90.0's full suite (full-0900) until about 03:55 PST; its lock makes yours wait. Equal
  by (node id, E line) is the gate.

{#build-body}

## Rules and report {#rules}

- **Orient first:** a memory recall on the module split, ADR 0006 and bug-383; context lookups
  on `cli.py`'s core and on `refmatrix.cli` importers; a bug-registry search by mechanism (bug-383,
  the two-copy `-m` state). Name what you found.
- Read-only against every live store; lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools; never export `REFMATRIX_ROOT`; never run `rmx sync/ingest/memory add|forget/daemon/hub`;
  never search the filesystem from `/`. Avoid `cd "$VAR"`.
- Tests only through `scripts/lane-mini.sh` / `lane-local.sh` (group B) on committed shas, at
  most 2 in flight besides the slot-7 runs. Watch your logs yourself with a deadline (notices
  often do not arrive). `./scripts/lint-gmd.sh` with `RMX_DEV_PYTHON`: 0/0.
- Write `workflow/implementation_summaries/task-29.5-cli-package.md` (GMD) with R0's
  inventories, each gate's planted failure (AC-1), the two full-suite tallies and the self-audit
  answers. Bug rows only under ids the lead gives.
- Report as text (your final message): head sha, R0's findings, the gate and guard E lines, both
  full-suite tallies with the comparison, open items. Report at R0 if it stops you. Box: 300
  minutes; report when done or blocked.

{#rules-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-30T02:36 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `abuild-295-699ec103f85f0889` | ch-builder (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-abuild-295-699ec103f85f0889.jsonl` |

{#dispatch-body}
