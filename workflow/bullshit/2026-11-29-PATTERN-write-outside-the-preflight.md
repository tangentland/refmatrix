---
gmd: "0.1"
id: bsd-pattern-write-outside-the-preflight
title: "PATTERN: a refusable write-path failure is not checked in the preflight, so the run fails after partial writes (3 sightings)"
tags: [ch-bsd, pattern, compose, install-hooks, init, preflight]
metadata:
  node_type: bsd-pattern
  created: 2026-11-29
---

# PATTERN: a write outside the preflight {#root}

rel: derives-from -> [[bsd-h1c2-r1-cf013d9a#b2]]

**Shape.** `install-hooks` and `rmx init` check their targets before writing
(`compose.preflight_targets`: readable, writable, backed up), so a refused run changes nothing.
A writer whose targets the preflight does not see fails only when it writes, after the others
have written: a partial run, often a traceback, with the plan lines (the backup paths) never
printed. Each fix so far added the missed writer to the preflight and left the next one out.
{#shape}

**Sightings.**
1. h1c1-r1 M2: a chmod-000 agent, a traceback after the hooks and settings were written.
2. h1c1-c-S1: uncomposed `rmx init` preflighted after the hooks were written, and said "nothing
   was written".
3. h1c2-r1-B2 (bug-392): `_install_user_level`'s own `backups/commands/` backup, outside the
   preflight: a `FileExistsError` traceback after the project's agents and git hooks were
   replaced.

{#sightings}

**Class fix.** Every writer in `install` / `init` hands its targets to `preflight_targets`
(decide + Backup) before any write, the user-level pair included; a census check fails when a
writer writes a target the preflight did not see. {#class-fix}
