---
gmd: "0.1"
id: agent-brief-build-h1c2
title: "Brief: build-h1c2, H1.c2 replace safely (D7 per-file versions, D8 four classes, backup before replace; AC-11 to AC-15)"
tags: [agent-brief, h1c, compose, instructions, one-path]
metadata:
  node_type: brief
  created: 2026-11-29
---

# build-h1c2: replace safely {#root}

rel: implements -> [[task-H1.c-composition-and-detection#c2]]

Queue item 2 (L355). One path (L355 (c)): you write the tests and the change, each test seen
failing first by its E line; the lead reads the diff; the changed area's tests pass on a lane;
merge. This change writes files in project trees through `install-hooks`, the deploy path
(L357), so it gets one ch-bsd pass before it merges; the lead dispatches that. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-h1c2`, branch `task-H1.c2-replace-safely`, base master
  `1aca423b` (lane group A). Commit only there. Merge master in with
  `scripts/merge-master.sh <clone>` when master moves (it regenerates the compiled files).

{#where-body}

## What to build {#build}

The spec is [[task-H1.c-composition-and-detection#c2]] (D7, D8) and its acceptance criteria
[[task-H1.c-composition-and-detection#ac-c2]] (AC-11 to AC-15). Read the whole H1.c file first:
c1 is merged, and its summary and the bsd-h1c1 report are the notes of the agent before you.

- Neither `templates/VERSIONS.json` nor `scripts/template-versions.py` exists yet: you create
  them. Seed `VERSIONS.json` with one row per packaged file at its current version and
  `source_sha`. Where git shows a file's earlier released body at a different version, add that
  row too. In particular, bsd-pass r4 (`f874e9a5`, the user's text) moved `bsd-pass` 1.0.0 →
  2.0.0, `agents/ch-bsd.md` 1.0.0 → 2.0.0 and `commands/ch-bsd.md` 1.0.0 → 1.0.1, so an
  installed 1.0.0 copy reads `stale`.
- `compose._decide` already keeps the project's own `id:` on a forced write (bug-387,
  `bd268a45`). The D8 helper must keep that: a `--force` replace of a local edit backs up,
  then writes with `keep_id`.
- One helper for agents, commands, rules, skills, a git hook with no marker, and `CLAUDE.md`
  (D8): no second copy of the class logic.
- Extend the existing test files the ACs name (`tests/test_hooks.py`,
  `tests/test_hooks_reproducible.py`, `tests/test_install_commands_user_level.py`,
  `tests/test_repo_hooks_in_sync.py`); no new per-round files. Each guard has a planted
  must-fail case (AC-11 names three).
- The `install-hooks --apply` of this checkout must stay `--check` clean afterwards (AC-15).

{#build-body}

## Rules and report {#rules}

- **Orient first:** a memory recall on compose / install-hooks / versions, a context lookup on
  `compose.py`, `hooks.py` and `instructions.py`, and a bug-registry search by mechanism
  (`generated-config` family; bug-387, the h1c1 rows). Name what you found.
- Read-only against every live store; lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools; never export `REFMATRIX_ROOT`; never run `rmx sync/ingest/memory add|forget/daemon/hub`;
  never search the filesystem from `/`. A dev-code `install-hooks` runs only in your clone or a
  throwaway project, with a throwaway HOME and `REFMATRIX_ROOT` unset.
- Tests through `scripts/lane-mini.sh` (group A) on committed shas, at most 2 at once, never
  slot 7. Verify set: the four files above, `tests/test_composition.py`,
  `tests/test_instruction_units.py`, every importer of a module you change, and the nine repo
  guards (the `lane-verify` skill). `./scripts/lint-gmd.sh` with `RMX_DEV_PYTHON`: 0/0. Read a
  background run's log yourself after its expected time.
- Write `workflow/implementation_summaries/task-H1.c2-replace-safely.md` (GMD) with the
  self-audit answers (the `self-audit` skill).
- Report as text by SendMessage to `team-lead`: head sha, each AC with its test and its
  seen-failing E line, verify tallies with log names, open items. Box: 150 minutes; report when
  done or as soon as you are blocked.

{#rules-body}
