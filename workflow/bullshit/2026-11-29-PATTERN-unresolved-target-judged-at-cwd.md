---
gmd: "0.1"
id: bsd-pattern-unresolved-target-judged-at-cwd
title: "PATTERN: an unresolved command target is judged at the envelope's cwd, so a where: store unit passes from a no-store cwd (3 sightings)"
tags: [ch-bsd, pattern, shell-calls, instructions, where-store]
metadata:
  node_type: bsd-pattern
  created: 2026-11-29
---

# PATTERN: an unresolved target judged at the envelope's cwd {#root}

rel: derives-from -> [[bsd-0890-r1-0e02f931#b1]]

**Shape.** The matcher cannot resolve where a command acts (a `cd $X`, a `git -C $X`, a variable
root), falls back to the envelope's cwd, and judges `where: store` there. At a store cwd that
fails closed; at a no-store cwd (every littlebig clone, where subagents work) it fails open, and
a live-store write passes unasked. Each fix so far closed one route and left a sibling. {#shape}

**Sightings.**
1. bug-381: an unresolved `git -C $X` judged at a no-store place, an unsafe pass.
2. bug-384 (b): after an unresolved `cd $X`, an export judged at a no-store cwd passes.
3. 0890-r1-B1 (bug-388): an absolute `cd` / `pushd` / `git -C` / `--root` / `REFMATRIX_ROOT=`
   after an unresolved `cd $X` stays unknown (`move` let an absolute path leave the FRESH base,
   not the `?cd` base).

{#sightings}

**Class fix.** One target resolver: an absolute (or `~`) path leaves any base, unknown or fresh,
in `shell_calls.move`/`resolve_dir`; a parametrized must-fire case per mover after `cd $X` from a
no-store cwd; docstrings that say "fails closed at the envelope's cwd" say where it is closed.
**Residual, the user's ruling:** a still-unresolved target (`$HOME/…`, P4 of L289 (4)) stays
judged at cwd; treating it as UNKNOWN for every `where:` costs about 70 asks a month on 30 days
of real calls (15 on `where: store` units). {#class-fix}
