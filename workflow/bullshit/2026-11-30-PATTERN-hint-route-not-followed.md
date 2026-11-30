---
gmd: "0.1"
id: bsd-pattern-hint-route-not-followed
title: "PATTERN: a printed remedy names a command that does not fix the state in some project kind, because no test follows every hint (6 sightings)"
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
5. H1.c3 AC-40 (bug-414, found by the table-derived test while tabling the install path): a
   hand-written file at an overlay skill's path printed `compose.check`'s "not the render of
   the overlay (edit the overlay, then run `rmx install-hooks --apply`)"; `--apply` keeps a file
   that is not the generated skill (D8), so the line stayed. It is its own class now,
   `overlay-local-edit`, routed to `--apply --force` (backed up first).
6. H1.c3 AC-40 after 29.5 (the same test, its `home` kind): `rmx init` in a home directory said
   "`rmx install-hooks --scope user` installs the user-level hooks". The route exits 0 and
   writes no `~/.claude/settings.json`, with or without `--apply`: user scope prints the block
   to merge by hand. The line now says that.

{#sightings}

**Class fix.** A test follows every printed hint literally, in every project kind, and asserts
the line turns current; its cases are derived from every class the line function can print
(not a hand list), so a new branch cannot skip it. {#class-fix}

**The class is every function that prints a hint, not one line function** (sighting 4, bsd's
impression `imp-class-fix-per-function-is-a-hand-list`). For each such function:

- its lines live in one module table of classes, and the function prints only through it, with
  a guard that fails a line printed around the table;
- one test derives its cases from that table, in every project kind, plants each class and
  follows each printed route literally;
- a route that names `--force` must need it (the plain command leaves the line as it was:
  bug-400);
- a route without `--force` leaves the project's other local edits as they were;
- a line that promises a backup or a removal is checked for it;
- a class with no plant fails, and the guard's must-fail cases are planted.

{#class-fix-per-function}

rel: derives-from -> [[bsd-0900-r1-e01aaa82#b2]]

**Where it stands (H1.c3, 2026-11-30; bug-414).** Four class tables, each followed by a test
derived from it in every project kind:

- `compose.INSTALL_LINES` (with `USER_ROUTES`): every install-hooks / `rmx init` line of
  `hooks.install`, `install_composition`, `check`, `_check_agents_and_commands`,
  `_check_artifacts`, `check_sidecar`, `compose.check`, `class_lines`, `user_level_lines`
  and `cli/ingest_cmds.py` `init` (`test_composition.py::test_every_install_hint_works`,
  `::test_install_hint_guard`; the user-level classes by
  `test_install_commands_user_level.py::test_every_user_level_hint_works`);
- `hooks.GIT_HOOK_LINES` (`test_hooks_reproducible.py::test_every_git_hook_hint_works`, B2);
- `practices.PRACTICE_LINES` (`test_composition.py::test_every_practice_hint_works`, H1.c3).

The census is a ratchet test, `test_hooks_reproducible.py::test_hint_census_ratchet`: an AST
scan of `src/refmatrix/` for the scopes (a function, or a module constant) whose non-docstring
string literals name a backtick-quoted `rmx <verb>`. Today's untabled scopes are listed by
name (`_UNTABLED_HINTS`: 103 of 107 on the H1.c3 branch after 29.5's move); a hint in any
other scope fails, and a listed scope that prints none fails until it is dropped, so the list
only shrinks. `cli/admin_cmds.py` `install_hooks` stays listed: its hints are click help texts
naming what each hook runs, not remedies. The rest (daemon, hub, memory, partition and
launchctl lines) leave the list as each gets its table and test. {#census}
