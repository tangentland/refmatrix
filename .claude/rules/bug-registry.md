---
description: Bug registry — read before fixing, log after fixing. Native replacement for the buglog.
globs: **/*
---

Bugs are tracked in `workflow/bug_registry.md` (a GMD registry, sibling to the mock and deferral
registries). The threshold to log is LOW — when in doubt, log it.

- BEFORE writing a change, not only before fixing one: search `workflow/bug_registry.md` for the
  change's mechanism and its `Family`, not for its file names (`rmx grep` on the family and the
  root-cause words). Siblings share a mechanism, not a file (M8, L272). Before fixing any bug or
  error, also read it for a known fix, and, if `rmx` is installed, run
  `rmx memory search "<symptom>"`.
- AFTER fixing any bug, failed test/build/lint, or user-reported problem: append a row to the
  registry with symptom (verbatim error), file(s), root cause, fix, tags, status, seen, and the
  three M8 columns (L272):
  - `Family`: one of `test-isolation`, `graph-consistency`, `daemon-concurrency`,
    `silent-failure`, `generated-config`, `budget-latency`, `retrieval-ranking`,
    `memory-session`, `docs-process`, `other`.
  - `Prior`: `` `<anchor>` / <reach> / <class> ``, or `` `none` / n/a / novel ``, under
    `workflow/agents/m8-registry-prior.md`'s rubric (R1-R11). This is the earlier
    knowledge that covered the defect and whether its author met it.
  - `Guard`: the test, lint rule or hook that now enforces the lesson, or `prose-only`. A
    second `prose-only` row in the same family opens a guard task.

  A subagent writes the row under an id the lead allocated in its brief; agents allocate no ids.
- If you edit the same file more than twice to get one thing right, that likely signals a bug —
  log it.
- If a bug reappears after a prior fix, bump its `Seen` count and set status `recurring` — it needs
  a durable root fix, not another patch.
