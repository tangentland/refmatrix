---
name: ch-bsd
description: Runtime-integration audit (the bullshit detector) over a commit range via the ch-bsd agent
argument-hint: [optional commit range or short hash — defaults to HEAD~1..HEAD]
allowed-tools: [Task, Read, Grep, Glob, Bash]
model: inherit
enabled: true
metadata:
  version: 1.0.1
  installed_from: "0.89.0+9442ff0f548e"
---

# Bullshit Detector

Run the runtime-integration audit. Scope: the commit range/hash in the argument, else
`HEAD~1..HEAD`. The question this answers: does the committed code actually execute in
production paths, or is it dead on arrival?

## Steps

1. Dispatch `ch-bsd` with the commit range as its prompt. It loads cross-run memory from
   `workflow/bullshit/` (INDEX.md, IMPRESSIONS.md), then audits EVERY changed line for:
   dead code, stub handlers/components, unregistered mocks, frontend placeholders,
   unregistered handlers, configs/workers without startup, stale deferrals to completed
   plans, and cheap fixes (test bent to broken code, workaround-instead-of-fix, silent
   scope shrink). On plan-completion audits it also verifies E2E passage (if applicable).
2. The agent writes findings to `workflow/bullshit/{date}-{slug}-{hash}.md`, appends to
   INDEX.md/IMPRESSIONS.md, overwrites `last_run.log`, and returns a verdict + finding
   counts by severity.

## Triage {#triage}

What each level (BULLSHIT, SKETCHY, MEH) earns, and what holds the merge or release, is the
`bsd-pass` skill (`#severity`, `#repeats`, `#patterns`, `#docs`); if it is not loaded, Read
`.claude/skills/bsd-pass/SKILL.md`. Unaddressed BULLSHIT findings are first priority at next
session start.

Report a consolidated summary: verdict, counts by severity, and the findings file path.
