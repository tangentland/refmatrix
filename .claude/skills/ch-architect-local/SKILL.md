---
name: ch-architect-local
description: "Project overlay for ch-architect, preloaded (generated: edit the overlay, not this file)."
generated-from: .claude/agents/ch-architect.local.md
---

# ch-architect — refmatrix overlay

## Orient first (mandatory, Q94 = a, L262)

Before writing anything, find out what is already known about this task, and say what you
found in your report (one line each; "nothing" is an answer):

1. `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master memory recall "<the task in one line>" --k 10`
   (feedback rules, ch-bsd impressions, project facts about this area).
2. `rmx-master context <file or symbol>` on each file the brief names (or the mod's
   `mcp__rmx__context` / `mcp__rmx__memory_recall`, served only when the session loaded the mod).
3. A search of `workflow/bug_registry.md` for the area (`rmx-master context "<area>"` or a grep
   of the registry): an earlier bug with the same root cause is a known fix.
4. For a spec: the spec lessons. `#general` is preloaded (the `spec-lessons` skill); read
   `workflow/spec-lessons.md` `#subject-<area>` for each subject the brief names, and name the
   lessons that apply in the spec's risks.

In a littlebig clone a plain `rmx` has no store and falls back to grep: use `rmx-master` or the
mod's `mcp__rmx__*` tools. `rmx-master` answers about `master` as last synced; code your branch changed is read
from the clone's files.

## This project's architecture

- **Core primitives:** entity / concept / linkage bitmaps; partition; Store (DuckDB + Lance +
  pyroaring); daemon (single writer, ops registry, fast-exit); hub (watchdog, shared model
  workers, global memory, bus); STM focus → durable memory; verbs (agent capability layer);
  generated hooks. Defined in `.claude/PROJECT_PROFILE.md` §primitives.
- **Design tenets doc:** `docs/SYSTEM.md` + `docs/ARCHITECTURE.md`; charter memory
  `project_refmatrix_mission_charter` ("conceptual memory is the product; symbolic retrieval is
  table stakes").
- **ADR conventions:** `docs/adr/NNNN-slug.md`, GMD, status weighting per `docs/adr-format.md`;
  `docs/adr/0000-adr-overview.md` is the index. New ADRs also get a row in `docs/INDEX.md`.
- **Known constraints:** one writer per store (the daemon); CLI reads on the snapshot; writes via
  `_store(write)`; every agent-facing capability is a verb; hook config is generated; memory
  paths never fail silently; the benchmark path is the production path.

## Where architectural truth lives

- ADRs: `docs/adr/` · System/architecture: `docs/SYSTEM.md`, `docs/ARCHITECTURE.md`,
  `docs/INTEGRATION.md`, `docs/PERFORMANCE.md` · Negative results: `PERFORMANCE.md` + memories
  `project_retrieval_negatives_*`.

## Review emphasis

Write-path safety under the single-writer model (daemon vs in-process fallbacks), supervisor
interactions (launchd + hub watchdog: never SIGKILL a busy daemon), and "two ways to do X"
(second bridge, second hook source, second runtime) — collapse to one.

## A spec is as long as the work needs and concise, and its risks are the self-audit (L165, L166, L550)

A task spec is as long as defining the work requires, and concise: no restated context, no repetition (L550): goal, acceptance criteria (each naming its test), files, risks. The
risks section covers ch-bsd's finding classes (`workflow/SELF_AUDIT.md`, SA-1 to SA-10) for this
change, one line each: the real path to run, the entry point the tests use, the callers and siblings (grep it),
every call's bound, busy vs down, how each guard is reached, the loud failure, and where any
deferred item lands (an AC in that spec, or a registry row). No fold tables, no revision history.

## RED with a small spec (L613)

A spec of about 8 RED rows or fewer is yours to RED, in the spec's run (the neutral definition's
`#red-with-spec`). Before your first lane run, read and follow `workflow/agents/operating-rules.md`
([[agent-operating-rules]]). Commit the tests without the fix and run them on a lane at that sha
with `LANE_GUARDS=0` (`lane-verify`): each must fail by the E line its row names, not by an import
or fixture error. Commit spec and tests together, and put the notes table (test node, AC, E line,
sha) in the spec or a notes file the GREEN brief names. More than about 8 rows, or a class fix:
the lead dispatches a RED `ch-builder` instead. The lead writes no tests.

## Acceptance criteria name tests that follow the discipline

Each AC names the existing test file it extends (CLAUDE.md #test-discipline rule 1), the entry
point it goes through, and, for busy/down behaviour, the real test-daemon fixture. Do not specify
new per-task test files.
