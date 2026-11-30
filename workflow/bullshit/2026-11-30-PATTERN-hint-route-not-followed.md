---
gmd: "0.1"
id: bsd-pattern-hint-route-not-followed
title: "PATTERN: a printed remedy names a command that does not fix the state in some project kind, because no test follows every hint (4 sightings)"
tags: [ch-bsd, pattern, compose, install-hooks, init, hints, docs]
metadata:
  node_type: bsd-pattern
  created: 2026-11-30
---

# PATTERN: a hint route nobody follows {#root}

rel: derives-from -> [[bsd-h1c2-r1-cf013d9a#b3-open]]

**Shape.** `--check` and the write commands print a remedy for each class of copy ("run
`rmx install-hooks --apply`"). The command is right in one project kind (composed) and a no-op
in another (uncomposed), so the reader runs it, sees exit 0, and the line stays as it was. Each
fix corrected the branch that was reported and left its siblings in the same function; the
class test listed the reported classes by hand. {#shape}

**Sightings.**
1. h1c2-r1-S1: release-deploy step 6, #d8 and the user-level line named a route that does not
   write the pair.
2. h1c2-c-B3: the stale user-level `--check` line named `install-hooks --apply`, a no-op in an
   uncomposed project (f-U6).
3. h1c2-c-B3 on `5a68dac9` (`#b3-open`): the out-of-sync branch of the same `class_lines`
   still named it; the hint-following test covered 2 of the 4 printed classes, by hand.
4. 0900-r1-B2 (release 0.90.0, [[bsd-0900-r1-e01aaa82#b2]]): `_check_git_hooks`' "marker, renders
   no such hook (remove it, or `--apply --force`)" line; `--apply --force` leaves the hook in both
   kinds. B3's class test derived its cases from one line function (`USER_LEVEL_CLASSES`), so the
   git-hook function stayed a hand list. The class covers every function that prints a hint.

{#sightings}

**Class fix.** A test follows every printed hint literally, in every project kind, and asserts
the line turns current; its cases are derived from every class the line function can print
(not a hand list), so a new branch cannot skip it. {#class-fix}
