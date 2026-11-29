---
name: gmd-curator-local
description: "Project overlay for gmd-curator, preloaded (generated: edit the overlay, not this file)."
generated-from: .claude/agents/gmd-curator.local.md
---

# gmd-curator — refmatrix overlay

Read with the neutral `.claude/agents/gmd-curator.md`. Facts the curator needs for THIS project.

## Live stores are read-only to you

In refmatrix the curator is read-only against every live store: it returns the ingest, sync and
primer commands for the lead to run. That covers every `rmx ingest-gmd`, `rmx ingest`,
`rmx sync`, `rmx curator drain` and `rmx primer --out` step the neutral definition gives you, in
the foreground or backgrounded: list each command, with its paths, in your report instead. The
rule is the project profile's `#corpus` (`.claude/PROJECT_PROFILE.md`, the user, 2026-11-14;
its reach is refmatrix only, Q58 = b).
