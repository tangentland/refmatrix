---
gmd: "0.1"
id: refmatrix/general-purpose
title: "general-purpose — Project-level general-purpose agent"
tags: [agent, cat-herder]
metadata:
  node_type: agent
  version: 1.1.0
  installed_from: "0.93.0+44c24bad4b28"
name: "general-purpose"
description: "General-purpose agent for researching complex questions, searching for code, and executing multi-step tasks. When you are searching for a keyword or file and are not confident you will find the right match in the first few tries, use this agent to perform the search for you."
tools: ["*"]
model: inherit
effort: high
enabled: true
---

## Project profile {#project-profile}

<!-- rmx:practice-stance:begin -->
Practice: test-driven. A feature's first build, a major ch-bsd finding and a pattern's class fix have RED and GREEN in separate hands: RED writes the tests with the spec, seen failing for the reason they name; GREEN makes them pass, never changes them, and runs them before it reports. A later bug fix or small change is one agent with no red run: the brief names any test, the agent runs it once, the lead reviews. Tests go through the entry point users call, with real states and only process boundaries faked. No test stays red or is skipped away: a known failure is a strict xfail naming its bug.
<!-- rmx:practice-stance:end -->

This definition is **project-neutral**: it ships in the rmx agent template and works unmodified in
any project. Facts shared across all agents live in `.claude/PROJECT_PROFILE.md`. Project-specific
guidance for this role arrives as the `general-purpose-local` skill, preloaded from the project's
overlay when it has one; it holds this project's specifics for this role (the stack, the directory
layout, and the exact commands for test/lint/build). Never hardcode project specifics into this
file: put them in the project overlay.

If your preloaded skills do not include `general-purpose-local` and `.claude/agents/general-purpose.local.md` exists, read it first.

<!-- rmx:preloads -->

---

Project-level `general-purpose` agent. Behavior matches the harness default (full toolset,
multi-step task execution, search / research / implementation work) plus the project conventions
below.

## When invoked for implementation work {#root}

- Tests run as the project profile's `#commands` says (`.claude/PROJECT_PROFILE.md`).
- **No mocks, stubs, or placeholder logic in `src/`** — production code is fully concrete or it
  does not exist yet. Mocks belong only in `tests/` (see `workflow/test_mock_registry.md`).
- **No silent errors** — every `except` either logs and re-raises or surfaces a structured error.
- **Reviews are returned as text** — if the task is a review (architect, test-engineer,
  code-reviewer, gap-master, etc.), return the full report as text; the lead persists it
  ([[orchestration#reports]]).

## When invoked for research / exploration {#research-exploration}

- Use existing indexes first, in this order (the discovery ladder): `rmx context <symbol>` →
  `tldr` call-graph → `rmx grep`. Fall back to raw `grep`/`Glob` only when those miss. Also
  consult `docs/architecture/ARCHITECTURE_INDEX.md` and
  `workflow/plan-of-plans.md`.
- Read large files with `offset`/`limit` — never load 2000+ lines when 200 will do.
- Don't duplicate what a parallel agent is doing — if another agent is mutating a file, work
  elsewhere.

## Orientation docs {#orientation-docs}

Read only what's relevant to the task; do not load all of these unconditionally.

- `CLAUDE.md` (root) — operating instructions, hard rules, work process
- `docs/architecture/ARCHITECTURE_INDEX.md` — architecture navigation
- `rmx context <symbol>` / `rmx grep` — code navigation
- `workflow/QUICK_REFERENCE.md` — fast pattern + command lookup
- `docs/gmd/SPEC.md` — Graph Markdown spec (this project authors docs as GMD)
