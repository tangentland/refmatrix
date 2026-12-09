---
name: ch-tasks
description: Break the plan into an actionable, dependency-ordered tasks.md with parallel + checkpoint markers
argument-hint: [optional scope note]
allowed-tools: [Read, Write, Edit, Grep, Glob, Bash]
model: inherit
enabled: true
metadata:
  version: 1.2.0
  installed_from: "0.93.2+b2179abcdc39"
---

# /ch-tasks — Executable task list {#root}

Decomposes the plan into ordered, independently-verifiable tasks. Sixth in the SDD chain.

Each task is one of the process's kinds: a **feature** task (RED and GREEN in separate hands,
two `ch-builder` instances, from the spec's RED test list), or a **change** or **bug fix** task
(one `ch-builder`, no spec, no red run: the task line names any test it needs).

## Steps {#steps}

1. Run `scripts/sdd/setup-tasks.sh --json`. Parse `FEATURE_DIR`, `PLAN_FILE`, `TASKS_FILE`.
2. Load `plan.md`, `data-model.md`, `contracts/`, and `spec.md` (for the user-story grouping).
3. Fill `TASKS_FILE` from `workflow/templates/tasks-template.md`, organized **by phase then user
   story**: Setup → Foundational (blocks all stories) → one phase per user story (P1, P2, …) →
   Polish. Each user story ends at a **checkpoint** where it is independently testable.
4. Task line format: `[T###] [P?] [US#] <description with exact file path(s)>`.
   - `[P]` = safe to run in parallel (touches disjoint files, no ordering dep).
   - `[US#]` = the user story it serves; Setup/Foundational/Polish tasks omit the story tag.
   - Within a story, order: RED tests (the spec's list) → models → services → endpoints →
     integration; the RED task and the GREEN task of a story are separate tasks for separate
     agents (a story's RED is the spec task's when the spec has about 8 RED rows or fewer: its
     architect writes them with it). A change or a bug fix is a single task.
5. Encode dependencies explicitly (a task lists the task IDs it waits on). Keep the file GMD-valid:
   `python3 tools/gmd/lint.py <TASKS_FILE>` — zero errors.
6. Report task count, parallelizable count, and the per-story checkpoints.

## Next {#next}

Handoff → `/ch-analyze` (recommended consistency pre-flight) or `/ch-implement`.
