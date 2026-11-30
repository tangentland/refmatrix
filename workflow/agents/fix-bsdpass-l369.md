---
gmd: "0.1"
id: agent-brief-fix-bsdpass-l369
title: "Brief: fix-bsdpass-l369, the bsd-pass skill and its gate state L369's early look and L370's area owners (small text task)"
tags: [agent-brief, ch-builder, small-fix, bsd-pass, text]
metadata:
  node_type: brief
  created: 2026-11-30
---

# fix-bsdpass-l369: the early look in bsd-pass {#root}

rel: implements -> [[ledger-rulings]]

The user ruled L369 (Q128): a critical-path task (L357) also gets an **early ch-bsd look at its
spec and its test-first commit, before the change, scoped to the task only** (no range or
carried-over review); its findings become acceptance criteria. The pass on the code before the
merge and its one confirm by probe stay. And L370 (Q129): one builder owns each code area per
release; a finding in an area goes to its owner. `workflow/ORCHESTRATION.md` `#task-one-path`
already says both (`a91039ba`). The packaged `bsd-pass` skill and its gate still say "once per
critical-path task", which now misleads (bsd-pass `#docs`). Small text task: you edit, bump,
regenerate, run the guard set; the lead reads the diff. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-bsdpass-l369`, branch `fix-bsdpass-l369`, base master
  `a91039ba` (lane group B). Commit only there.

{#where-body}

## The change {#build}

- `src/refmatrix/templates/skills/bsd-pass/SKILL.md`: its description, its `When` checklist item
  and `#severity` / the "You review a release, or a critical-path task, once" sentence state the
  early look (L369) and route a finding to its area's owner (L370). Keep it neutral: no project
  names, no L-row ids in the packaged text if the project-specifics guard forbids them (read
  `tests/test_hooks.py`'s guard first); the size limit is its preload limit (10,000 B).
- `src/refmatrix/templates/triggers/bsd-pass-gate.md` (or wherever the `bsd-pass-gate` unit
  lives): its checklist item 1 likewise.
- Grep every other restatement of "once per critical-path task" / "one pass on a critical-path
  task" in `.claude/`, `src/refmatrix/templates/`, `CLAUDE.md`, `.claude/agents/ch-bsd*.md`
  overlays: turn each into the same statement or a pointer.
- Bump each changed packaged file's `metadata.version` (wording: patch; a new rule: minor) and
  append its row with `scripts/template-versions.py --append`; regenerate the installed copies
  the way the repo does (`scripts/merge-master.sh` / the dev interpreter's `install-hooks
  --apply` in the clone only, with a throwaway HOME).

{#build-body}

## Rules and report {#rules}

- Orient first: a memory recall on bsd-pass and its gate, a context lookup on the skill, and a
  bug-registry search for the `docs-process` family. Name what you found.
- Read-only against every live store; lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master`; never export `REFMATRIX_ROOT`; never
  search from `/`; avoid `cd "$VAR"`.
- Tests only through `scripts/lane-local.sh` / `lane-mini.sh` (group B) on a committed sha, at
  most 2 runs, never slot 7: `tests/test_hooks.py`, `tests/test_instruction_units.py`,
  `tests/test_repo_hooks_in_sync.py`, `tests/test_hooks_reproducible.py`, and the nine repo
  guards. A test whose expectation changes: quote its E line before and after. Watch your logs
  yourself. `./scripts/lint-gmd.sh` with `RMX_DEV_PYTHON`: 0/0.
- Report as text (your final message): head sha, the changed sentences, the version bumps, the
  verify tallies with log names, open items. Box: 60 minutes.

{#rules-body}

## Amendments {#amendments}

**Amendment 1, 2026-11-30T11:40Z (sent by SendMessage).** Row 1d merged (`d06cd49f`). Second
task, bug-410 (the class fix of bsd-h1c3-early B1, PATTERN handoff-without-sibling-ac's 6th
sighting; it holds H1.c3's merge):

- **Where:** in your clone, `git fetch origin`, then a new branch `fix-handoff-check` from master
  `d06cd49f` (lane group B). Leave `fix-bsdpass-l369` as it is.
- **The check:** an open row that hands work to another task names the receiving AC as a
  wikilink, `[[<spec-id>#<ac-anchor>]]`, in `workflow/bug_registry.md` (its fix/status cell) and
  `workflow/bullshit/OPEN.md` (its owner / next cell); the anchored section of that spec names the
  row's id (bug-NNN or the OPEN id). A check fails a row whose anchor does not resolve or does not
  name the id. Build it beside the existing `registry-row` commit check
  (`src/refmatrix/templates/checks/registry-row.md`): read that unit, its runner and its tests
  first, and match their shape (packaged check unit, version, VERSIONS row, fixtures, a planted
  must-fail).
- **Scope of rows:** decide and report how a row says it hands off (a phrase list, or a column
  value) and whether old open rows are converted in the same commit or exempted by date; keep the
  rule small. The current open rows bug-400, bug-407, bug-408 (→
  `[[task-H1.c-composition-and-detection#early-look-c3]]`) and bug-410 itself are the first
  cases to convert.
- Each new test is seen failing first by its E line; verify set: the check's tests, every importer
  of a module you change, and the nine repo guards. Report the head sha, the rule as built, the E
  lines and tallies. Box: 90 minutes.

**Amendment 2, 2026-11-30T12:49Z (sent by SendMessage): bug-418, holds 0.90.1.** B3's enforcement
(bsd-0900 confirm): on `fix-handoff-check`, the seen-failing builtin (R057) fails an entry whose
E text names no error (`E none`, `E -`, empty) unless the line names a mutant sha and its log;
planted must-fail, seen failing first. The tdd pack's check text is H1.c3's area: ask first.
(Also: the 03:25 never-red probe stalled on the dev-rmx-live-store ask; rerun from the clone,
never with the dev tree as cwd.)

{#amendments-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-30T02:36 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `afix-bsdpass-l369-c0b26659a557afb2` | ch-builder (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-afix-bsdpass-l369-c0b26659a557afb2.jsonl` |

{#dispatch-body}
