---
gmd: "0.1"
id: impl-task-H1.c2-replace-safely
title: "H1.c2: replace safely. Per-file versions and VERSIONS.json, the four classes, one helper that backs up before it replaces"
tags: [implementation-summary, plan-32, h1, versions, install-hooks, backup, templates]
metadata:
  node_type: implementation-summary
  status: built
  created: 2026-11-29
  author: build-h1c2
---

# H1.c2: replace safely {#root}

rel: implements -> [[task-H1.c-composition-and-detection#c2]]
rel: implements -> [[task-H1.c-composition-and-detection#ac-c2]]
rel: depends-on -> [[agent-brief-build-h1c2]]
rel: depends-on -> [[impl-task-H1.c1-composition]]
rel: depends-on -> [[self-audit]]

D7 and D8 of [[task-H1.c-composition-and-detection]], AC-11 to AC-15, in the littlebig clone
`refmatrix-h1c2`, branch `task-H1.c2-replace-safely`, base master `1aca423b`. One path (L355):
the tests and the change by one agent, the tests seen failing first on the lane at the RED
commit. Commits: RED `81361acf` (the AC-11 to AC-15 tests and the c1 needles the change moves), GREEN `16650ab5`, `cddfb8fb` (two c1 cases read the stamped copy), the merge of dev master `75aeb606` as `e208a700` (docs only), RED `245fe819` and its fix `9536c4cf` (an unreadable VERSIONS.json in `--check`). bsd-h1c1 r1 S2 (OPEN `h1c1-r1-S2`) is folded here. {#lead}

## What changed {#changed}

- **`instructions.py` (D7).** `strip_generated(text)` removes a file's generated parts: the
  frontmatter `id:` and `skills:` keys (with their continuation lines), every `installed_from:`
  line, and the stance between `<!-- rmx:practice-stance:begin/end -->`, reduced to the core's
  one marker (c3 renders it). `source_sha(text)` is its sha256. `stamp(text)` writes
  `metadata.installed_from: "<rmx version>+<source_sha, 12 hex>"` on the line after
  `metadata.version`, replacing any stamp; a file with no version is left as it is (only a test
  fixture lacks one). `file_version`, `version_key`, `stamp_of`, `stamp_bytes` and
  `versions_table()` (the package's `templates/VERSIONS.json`; a package without it raises,
  naming the file) go with them. `init_agents.without_free_keys` now calls `strip_generated`,
  so the copy class and the release rows agree on what a generated part is.
- **`templates/VERSIONS.json` (new)** and **`scripts/template-versions.py` (new).** The table
  maps each of the 68 packaged instruction files to its rows, oldest first. The script is the
  guard and the one writer: with no option it exits 1 naming each file whose version and
  source_sha do not equal its last row (a body edit with no bump, a bump with no row, a
  lowered version); `--append` appends the bumped rows and refuses the other two, writing
  nothing. `--templates DIR` reads another tree (an older release's, a planted copy);
  `--unversioned-as` seeds a body released before the file carried a version. Seeded rows:
  - one row per file at its current version and source_sha;
  - the 0.88.0 release's 1.0.0 bodies of `agents/ch-bsd.md`, `commands/ch-bsd.md`,
    `skills/bsd-pass/SKILL.md` (bsd-pass r4, `f874e9a5`) and of `skills/ch-bsd-node` and
    `skills/ch-bsd-python` (1.0.0 -> 1.1.0), so an installed 1.0.0 copy reads `stale`;
  - `0.0.0` rows for the 0.89.0 bodies of the nine files that carried no version
    (`agents/gmd-curator.md` and eight session commands): this change gives them
    `metadata.version: 1.0.0`, and without the rows every installed copy of them, this
    checkout's included, read as a local edit.
  `pyproject.toml` ships `templates/VERSIONS.json` as package data.
- **`compose.py` (D8).**
  - `standing(installed, want, rows)` is the one classifier: `current`, `out of sync` (the
    source is current, a generated part differs; the `skills:` entries a rewrite drops are
    listed), `stale` (equals an older row: `have -> want`, `pending major` when `want` is a
    higher major of a 1.x-or-later copy) or `local edit` (equals no row).
  - `adopt(render, installed)` is the render of THIS copy: the project's own `id:` kept
    (bug-387) and the copy's stamp kept when it names the same source, so a release that does
    not change a file does not rewrite it in any project.
  - `decide(kind, current, data, force)` is the one decision: missing, out of sync and stale
    are written with no backup; a local edit is skipped unless `--force`, and backed up first
    under it. Kinds with no release rows (an uncomposed project's agent or command `core`, a
    `githook`, the `briefing`) read any differing copy as a local edit. A generated overlay
    skill, the compiled file and the sidecar are rewritten as before.
  - `place(...)` writes one target through `decide`; `write_files` (agents, commands, rules,
    skills, overlay skills, the compiled file, orphans) and the git hook and briefing writers
    all call it. `preflight_targets` checks every target and then backs up every copy the run
    will replace, before any write: a failed backup raises `BackupFailed` (a `ComposeRefused`,
    so `rmx init` and `install-hooks` exit 1 with it on stderr) and nothing is replaced.
    Backups go to `<user home>/backups/instructions/<project>-<stamp>/<path>`, one directory
    per run (`backup_session`). An edited orphan removed under `--force` is backed up too.
  - The render stamps every agent, command, rule and skill it installs. `--check` prints each
    versioned copy as `generated ... (<version>, current)`, `out of sync`, `stale A -> B
    [(pending major)]` or `local edit` with its diff; all but current fail. The two user-level
    commands are classed the same way and printed, never failed (AC-14).
  - `copy_class` is gone; `_decide` became `decide`.
- **`hooks.py`.** The uncomposed render stamps its rules and skills, and the uncomposed
  `--check` classes them with `compose.class_lines`. `_install_git_hooks` and
  `_install_briefing` write through `compose.place`; `install()` preflights and backs up the
  git hooks and the briefing with the artifacts, before any write. An uncomposed project's
  agents and commands are still printed, never failed (D8 classes them in a composed project
  only).
- **Templates.** `metadata.version: 1.0.0` on `agents/gmd-curator.md` and the eight session
  commands. This checkout's `.claude/` re-applied with the dev code (`install_composition` in
  the clone, a throwaway HOME): every copy stamped, the nine newly versioned files replaced as
  `stale 0.0.0 -> 1.0.0`, each project `id:` kept.

{#changed-body}

## Fold r1 (bsd-h1c2 r1, DIRTY 2B/4S/2M) {#fold-r1}

rel: derives-from -> [[bsd-h1c2-r1-cf013d9a]]

The report is [[bsd-h1c2-r1-cf013d9a]]; the lead's brief allocated bug-391 to bug-394. Master
merged with `scripts/merge-master.sh` as `3bcf3d38`; RED `fe82d4bd`; GREEN `90058036`.

- **B1, bug-391 (one forced write).** `compose._forced` is the one replace that backs a copy
  up: any kind's own `id:` and same-source stamp kept (`adopt`, the uncomposed core and the
  overlay included) and every `skills:` entry the write drops named with how to bind it. The
  `core` branch classes by `template_copy_class`, as the uncomposed `--check` does: a copy that
  differs only in its id and skills lines is current. Real run (throwaway uncomposed project,
  planted `id: consu/ch-architect`, `skills: [self-audit]` and a body line): `rmx init --force`
  -> `write …/ch-architect.md (replaced under --force); it drops self-audit from the `skills:`
  line: bind each in its SKILL.md …; the previous copy is backed up to …`, and the file keeps
  `id: consu/ch-architect`.
- **B2, bug-392 (every writer preflighted).** The user-level pair is a `user-command` target
  (`compose.user_level_targets`, its own `backups/commands/` directory as before), checked and
  backed up with every other target before any write: `install`, `_install_composed` (`rmx
  init --no-hooks` included), `install_commands` and `rmx init`'s uncomposed preflight
  (`compose.uncomposed_init_targets`). `_install_user_level` is gone; `BackupFailed` is also an
  OSError (AC-14's file passes unchanged). The class check: `compose.place` and the orphan sweep
  refuse a target no `preflight_targets` call saw (`WriteOutsidePreflight`), and a census test
  fails a writing call in `compose`, `hooks` or `init_agents` outside the named writers.
- **S1 (docs).** release-deploy step 6: `--check`, `--apply`, read each remaining `local edit`,
  `--force` only for the edits being dropped, with the two backup directories. #d8 and the
  user-level `--check` line name `install-hooks --apply --force` too.
- **S2, bug-393.** `scripts/template-versions.py --history` records an older release's body
  before the last row of its version; the seven 0.88.0 bodies are recorded with it (68
  files, 89 rows). A same-version stale copy reads `stale 1.0.0 (an earlier body) -> 1.0.0`.
- **S3.** `tests/test_hooks.py::test_template_versions` is in lane-verify's guard list.
- **S4, bug-394.** An unmarked hook at a name refmatrix writes is `local edit` with the
  `--force` line and fails `--check`. Survey first (read-only): 0 of the 9 store repos carries
  one, so no consumer turns red.
- **M1** one hint on the stale user-level line; **M2** a stale user-level copy is replaced by a
  plain `--apply` or `rmx init`, backed up.

| test (RED `fe82d4bd`, `h1c2-foldred-fe82d4bd`: 13 failed, 54 passed) | E line |
|---|---|
| `test_replace_with_backup[core-force-keeps-id]` | B1: `rmx init --force` reset the project's own id: |
| `[core-id-skills-only-current]` | B1: a copy differing only in its id and skills lines was rewritten: |
| `[agent-local-edit-dropped]` | B1: the dropped preload is not named: |
| `test_every_install_writer_is_preflighted[writers]` | writes outside the preflighted writer and the named non-D8 writers |
| `[forced]` | a backup=True write is built outside compose._forced (bug-391) |
| `[unpreflighted]` | module 'refmatrix.compose' has no attribute 'WriteOutsidePreflight' |
| `test_a_failed_user_level_backup_replaces_nothing[composed-apply]`, `[uncomposed-init]` | B2: a failed user-level backup is a traceback: |
| `test_a_stale_user_level_copy_is_replaced_by_a_plain_apply` | M1: the stale line repeats its fix |
| `test_template_versions[seeded-0880]` | S2: no earlier same-version row for 0.88.0's bodies: [...] |
| `[history-row]` | usage: template-versions.py … (no `--history`) |
| `test_check_classes[stale-same-version]` | fixture: --history failed: |
| `test_check_covers_git_hooks[unmarked-at-refmatrix-name]` | S4: an unmarked post-commit passed --check: |

The plants (`[writers-plant]`, `[forced-plant]`) pass at RED: they prove each checker flags
a planted case.

Verify on GREEN `90058036`, mini lane, `--timeout=900`. The set is 174 files: the six H1.c
files; every importer of `compose`, `hooks`, `init_agents`, `instructions` and, since the fold
changes `rmx init`'s preflight, `cli` (147 files); the test-support importers; the nine repo
guards; and `test_template_versions` (in `test_hooks.py`).

| log | files | result |
|---|---|---|
| `h1c2-fold-90058036-A` | the six H1.c files | **694 passed**, 1 skipped (`test_installed_hooks_match_generated`, in a clone) |
| `h1c2-fold-90058036-B` | 84 of the other 168 | **1580 passed** |
| `h1c2-fold-90058036-C` | the other 84 | 1936 passed, 1 xpassed, 2 failed: bug-282, the same two `test_mcp_session_pointer` owner-walk cases and E lines (`assert 0 == 2`) as at `cddfb8fb` |

`./scripts/lint-gmd.sh` with `RMX_DEV_PYTHON`: 1493 files, 0 errors, 0 warnings. This
checkout's `.claude/` re-applied with the fold code (the compiled file carries the two edited
local skills); `check_artifacts` ok=True.

{#fold-r1-body}

## Confirm fold (bsd-h1c2 confirm B3, the two MEH) {#fold-confirm}

rel: derives-from -> [[bsd-h1c2-r1-cf013d9a#b3]]

Master merged as `c0eca769` (0.89.1: two conflicts resolved by keeping both bug rows and
master's flags `version`). The version guard then failed on master's own edits: five units'
frontmatter (the ask tags and titles) changed at 1.0.0 with no bump, so `05212dc4` bumps them
to 1.0.1 with rows (the 1.0.0 bodies keep theirs), and `9fdfe033` lets the first-denies
inventory read those five versions. RED `8c5fea6f`, fix `123b9f66`.

- **B3.** As built at `123b9f66`, the stale and local-edit user-level lines named the route of
  their project kind, but the out-of-sync line still named `rmx install-hooks --apply` in
  both kinds, and the class check followed the stale and local-edit lines only, from a hand
  list. bsd-h1c2's confirm-2 found it (B3 open, third sighting). It is closed in
  [[#fold-confirm-2]]: every user-level line, all four printed classes, takes its route from
  `compose._user_route`, and the class check runs one case per class in
  `compose.USER_LEVEL_CLASSES`.
- **MEH.** A refusal raised under `rmx init` says `rmx init:` (`ComposeRefused.message`); the
  uncomposed drop hint says "re-add the line from the backup" (an uncomposed project's preloads
  are hand-written), and the composed one sends a packaged skill's user to a project skill of
  their own, never into a packaged SKILL.md.

Seen failing at `4a293e7e` (`ad9d1675` plus the test commit, `h1c2-b3red-4a293e7e`: 4 failed,
3 passed; the composed cases pass there, as B3 says):

| test | E line |
|---|---|
| `test_every_user_level_hint_works[uncomposed-stale]` | B3: in a uncomposed project `rmx install-hooks --apply`, which the stale line names, left ~/.claude/commands/recall-state.md stale: |
| `[uncomposed-local-edit]` | B3: in a uncomposed project `rmx install-hooks --apply --force`, which the local-edit line names, left … local-edit: |
| `test_a_failed_user_level_backup_replaces_nothing[uncomposed-init]` | the refusal names another command: |
| `test_replace_with_backup[core-force-keeps-id]` | the uncomposed drop hint names the wrong route: … bind each in its SKILL.md … |

Runs (mini lane): `h1c2-b3-focused-123b9f66` (the six H1.c files, the new test among them):
698 passed, 1 skipped, 5 failed, all `test_first_denies_inventory[<unit>]` on the 1.0.1 bumps
("a packaged unit carries metadata.version 1.0.0"), fixed as an intended change in `9fdfe033`;
`h1c2-b3-iu-9fdfe033` (`test_instruction_units.py` and `test_template_versions`): **410
passed**. Real run (throwaway uncomposed project): `--check` says `local edit
~/.claude/commands/recall-state.md: … \`rmx init --force\` backs it up, then replaces it`;
`rmx init --force` writes it with its backup, and `--check` then reads `generated …
(1.0.0, current)`; with `backups/commands` a file, `rmx init --force` exits 1 with `Error: rmx
init: a backup failed, so nothing was replaced:`. `./scripts/lint-gmd.sh`: 0 errors, 0
warnings.

{#fold-confirm-body}

## Confirm-2 fold (B3 open, h1c2-c2-S1) {#fold-confirm-2}

rel: derives-from -> [[bsd-h1c2-r1-cf013d9a#b3-open]]
rel: derives-from -> [[bsd-h1c2-r1-cf013d9a#s-drop-hint]]
rel: implements -> [[bsd-pattern-hint-route-not-followed#class-fix]]

bsd-h1c2's confirm on `5a68dac9` was NO-GO: the out-of-sync user-level line still named
`rmx install-hooks --apply` (a no-op in an uncomposed project), and the class check covered 2
of the 4 printed classes from a hand list. Commits: RED `312e415d` (the class constants, added
and unused, plus the test), `e532a965` (the test's line pick skips a local edit's diff lines),
`23a4a4a9` (the command drop-hint case), fix `9c13fa66`. {#fc2-lead}

- **One route function.** `compose._user_route(composed, force=)` is the only text that names
  the commands writing the user-level pair: composed, `rmx install-hooks --apply` or `rmx init`;
  uncomposed, `rmx init`; `--force` on each for a local edit. The not-installed, out-of-sync,
  stale and local-edit lines all take it. `class_lines` takes a required `kind`
  (`user_level` is `kind == "user-command"`), so no caller falls back to a route by default.
- **One drop-hint function.** `compose._drop_hint(rel, names, kind)`, called by `class_lines`
  (`--check`) and `_forced` (the writer): a composed agent's route is a SubagentStart bind; an
  uncomposed core's is re-adding the line from the backup; every other copy's (the user-level
  pair in both kinds, a composed project's command, a packaged rule or skill, an overlay skill)
  is the backup alone. Re-adding the line to such a copy would only make it out of sync again,
  and no bind names a command. The cause was `_forced`'s `composed=kind != 'core'`, and
  `class_lines` called `_bind_hint` with its composed default for every kind.
- **The class check.** `test_every_user_level_hint_works[kind-cls]` is parametrized over
  `compose.USER_LEVEL_CLASSES` (`not installed`, `unreadable`, and `standing`'s four, from
  `compose.CLASSES`), in a composed and an uncomposed sandbox: 12 cases. A class with no plant
  fails (`pytest.fail`), so a class added to the module cannot skip it. Each line is planted
  (out of sync: `skills: [my-notes]` after `model: inherit`), and each `rmx …` the line names
  is run literally. The line must then read `generated`, and neither the command's output nor
  the `--check` line may send the dropped preload to a bind. `current` and `unreadable` must
  name no command. `test_replace_with_backup[command-dropped-preload]` covers the composed
  command sibling in `--check` and `--apply`.

Seen failing (mini lane):

| run | test | E line |
|---|---|---|
| `h1c2-c2red-e532a965` (2 failed, 30 passed) | `test_every_user_level_hint_works[uncomposed-out-of-sync]` | B3: in a uncomposed project `rmx install-hooks --apply`, which the out of sync line names, left ~/.claude/commands/recall-state.md out of sync: |
| same | `[composed-out-of-sync]` | h1c2-c2-S1: `rmx install-hooks --apply` sends a user-level command's dropped preload to a bind: |
| `h1c2-c2red-cmd-23a4a4a9` (1 failed, 1 passed) | `test_replace_with_backup[command-dropped-preload]` | h1c2-c2-S1: --check sends a command's dropped preload to a bind: |

The first RED run, `h1c2-c2red-312e415d`, also failed the two local-edit cases for the
test's own reason (its one-line pick counted the diff lines); `e532a965` fixed the pick, not
the code. {#fc2-red}

**Probes** (bsd-h1c2's `probe_b3.py` / `probe_oos.py`, copied with `CLONE` pointed at this
clone, run at `9c13fa66` with a throwaway HOME and RMX_HOME, `REFMATRIX_ROOT` unset; the
probe prints the import path as the clone's `src`): all 12 followed hints turn the line
`generated`, uncomposed out of sync via `rmx init` among them; the two stamp cases are
unreachable (no user-level copy carries `installed_from`). `probe_oos`: plain `rmx init` and
`rmx init --force` both rewrite an uncomposed out-of-sync copy with a backup and the backup-route
hint, and `--check` then reads `generated`. {#fc2-probes}

**Census of hint texts (SA-3).** Every command a `--check` or write line names, in
`class_lines`, `user_level_lines`, `decide` and the other lines of the two `--check` paths:

| # | line (where) | route printed | holds in | evidence |
|---|---|---|---|---|
| 1 | user-level not installed (`user_level_lines`) | `_user_route` | both kinds | class test, probe |
| 2 | user-level unreadable | none (names the OS error) | n/a | class test |
| 3 | user-level / project generated | none | n/a | class test |
| 4 | user-level out of sync (`class_lines`) | `_user_route` + rewrites it; drop: backup route | both | class test, probes |
| 5 | user-level stale | `_user_route` + backs it up and replaces it | both | class test, probe |
| 6 | user-level local edit | `_user_route(force)` | both | class test, probe |
| 7 | project out of sync, stale, local edit (`class_lines`, kinds agent, command: composed `check` only; packaged: both kinds) | `rmx install-hooks --apply` (`--force` for a local edit) | the kinds it is printed in: the composed writer writes agents and commands; the uncomposed one writes packaged files (`_install_artifacts`) | `test_replace_with_backup[*]` |
| 8 | drop hint (`_drop_hint`) | agent: bind; core: re-add from backup; other kinds: backup | per kind | `[agent-dropped-preload]`, `[command-dropped-preload]`, `[core-force-keeps-id]`, class test |
| 9 | write/skip notes (`decide`) | `` `--force` backs it up, then replaces it `` (a flag on the command typed) | both | `[*-local-skipped]`, `[*-force-backup]` |
| 10 | composed `check`: stacks out of sync, missing file, compiled drift, overlay, orphans | `rmx install-hooks --apply` (`--force` for an edited orphan) | composed only, where they print | AC tests of c1/c2 |
| 11 | uncomposed agents/commands drift (`hooks` agents leg) | `rmx init --force` | uncomposed | `test_replace_with_backup[core-force-backup]` |
| 12 | packaged missing, compiled/sidecar missing or drift (`hooks._check_artifacts`, `check_sidecar`) | `rmx install-hooks --apply` | both | I1 tests |
| 13 | git hooks (`_check_git_hooks`): unmarked local edit, marked drift | `rmx install-hooks --apply --force` | both (git hooks are written in both) | `[githook-*]` |
| 14 | git hooks: stale commit-msg | `rmx install-hooks --apply` removes it | both | I1.e tests |
| 15 | git hooks: missing commit-msg | `rmx install-hooks --apply --force` | works, but `--force` is not needed (a missing file is written by plain `--apply`) and would also replace every other local edit, backed up | not changed here: [[#open]] |
| 16 | not composed (`hooks` 991/1057/1524) | `rmx install-hooks --apply --roster all` | composes; any kind | c1 tests |

Only rows 1 to 6 and 8 are user-level or drop hints, and they are the rows this fold changes;
rows 1, 4, 5, 6 and 8 are now each followed by a test in both kinds. {#fc2-census}

**Runs** (mini lane, tallies read from the logs). Focused GREEN `h1c2-c2green-9c13fa66`
(`test_install_commands_user_level.py`, `test_hooks_reproducible.py`): 140 passed. Master
`25180761` merged as `b94b7250` (`scripts/merge-master.sh`, the generated files proved equal to
a fresh compile). The verify set on `b94b7250`, three shards (A: the six H1.c files; B and C:
178 files, the AST-scanned importers of `compose`, `hooks`, `init_agents`, `instructions`
and `cli`, directly or through a `tests/` support module, joined with the `90058036` lists,
plus the nine repo guards; `test_template_versions` runs in A):

| shard | log | tally | failures (E line) | vs `90058036` |
|---|---|---|---|---|
| A | `h1c2-c2verify-b94b7250-A` | 712 passed, 1 skipped | none | 694 passed, 1 skipped there; no failure in either (this fold's class test is 12 cases, 4 before, plus the command case) |
| B | `h1c2-c2verify-b94b7250-B` | 2 failed, 1832 passed, 1 xpassed | bug-282's mini-only owner-walk pair in `test_mcp_session_pointer` (`assert 0 == 2`) | same E lines (in C there) |
| C | `h1c2-c2verify-b94b7250-C` | none: exit 5, ssh dropped after ~10 tests, no exit line | n/a | rerun as C2 |
| C2 | `h1c2-c2verify-b94b7250-C2` | 1 failed, 1835 passed | `test_instruction_checks.py::test_registry_rule_waits_for_window_two`: `AC-13: bug-registry.md paths: False, instructions option on: True` | not this branch's: master fails it since window 1's install (`18d3ae80`); the lead logged bug-399 and marked it `xfail(strict=True)` on master at `9880f650` |

The lead re-ran bsd-h1c2's two probes against `b94b7250`: all 12 hint routes turn current in
both kinds, the drop hint names the backup route with no agent bind.
`./scripts/lint-gmd.sh` on `b94b7250`: 0 errors, 0 warnings. {#fc2-runs}

**Self-audit (this fold).** SA-1: the probes ran the clone's dev code in throwaway projects
(12 of 12 hints current at `9c13fa66` and `b94b7250`). SA-2: the class test runs `rmx
install-hooks --check` and each named command as subprocesses in sandbox projects, the entry
points a user types. SA-3: [[#fc2-census]]; the three `class_lines` callers and the six
`_forced` call sites all pass `kind`, and `_bind_hint` is reached only through `_drop_hint`.
SA-4: no new loop or wait; each subprocess has a timeout (60 s `--check`, 180 s a command).
SA-5: no daemon path. SA-6 and SA-10: the RED runs show the class test failing at the
behaviour of `5a68dac9` for the reasons it names (B3 uncomposed, S1 composed, S1 command); a
class added to `USER_LEVEL_CLASSES` without a plant fails by `pytest.fail` (no mutation loop
under L355's one path, per the lead). SA-7: hint text only; a missing plant fails loudly.
SA-8: the missing-commit-msg hint is in [[#open]] for the lead, not left unnamed. SA-9: "12 of
12" counts followed hints over both kinds, which is the claim. {#fc2-self-audit}

{#fold-confirm-2-body}

## Choices for the lead {#choices}

- **The stamp keeps its release** (`adopt`). D7 says the render stamps `<rmx version>+<sha>`;
  read literally, every release would make every installed copy out of sync, rewrite ~70
  files in each consumer at release step 3, and fail this tree's `test_repo_hooks_in_sync` at
  every version bump until it was re-applied. A copy whose stamp names the current source is
  current, whichever release wrote it: the stamp says which release installed the copy.
- **User-level commands are printed, not failed.** They are shared by every project. Which
  command writes them depends on the project kind (bsd-h1c2 confirm B3, confirm-2): in a
  composed project `rmx install-hooks --apply` and `rmx init` write a missing, out-of-sync or
  stale pair (the stale copy, and an out-of-sync one that drops a `skills:` entry, backed up),
  and either with `--force` replaces a local edit, backed up first; in an uncomposed project
  `install-hooks` writes no command, so `rmx init` (and `rmx init --force` for a local edit)
  is the one route. Every user-level `--check` line, whatever its class (not installed, out of
  sync, stale, local edit), names the route of its project kind from one function,
  `compose._user_route`. A `skills:` entry dropped from a user-level command is named with the
  backup route in both kinds (the copy is refmatrix's own; no bind names a command).
  The live `~/.claude/commands/recall-state.md` on this workstation is a pre-H1.b body
  (`d3194211`), which reads `local edit` (no release row covers it).
- **A git hook that differs is a local edit, marked or not.** There are no release rows for
  git hooks, so a marked hook with another body cannot be told from a hand-edited one; it is
  kept unless `--force` and backed up first, as before plus the backup.
- **The briefing** (`.refmatrix/CLAUDE.md`, the one CLAUDE.md `install` writes today) goes
  through the helper; c3's stance region calls the same helper.
- **An out-of-sync copy whose rewrite drops a hand-written preload is backed up** (S2, L332
  (3)): the line names each dropped entry and the route of the copy's kind
  (`compose._drop_hint`): a composed agent's is a SubagentStart bind, an uncomposed core's is
  re-adding the line from the backup, and every other copy's (the user-level pair, a composed
  project's command, a packaged rule or skill) is the backup alone (h1c2-c2-S1).
- **0.0.0 rows** for bodies released before versions, as above; `pending major` is not printed
  for a 0.x copy.

{#choices-body}

## Lanes {#lanes}

All on the mini lane (group A), `--timeout=900` unless noted.

| log | sha | files | result |
|---|---|---|---|
| `h1c2-scratch-existing` | `c7b615c5` (scratch: GREEN's `src/`, the old tests) | the six H1.c files | 620 passed, 1 skipped, 6 failed: the c1 cases the stamp moves (`each-source`, `no-skills`, `composed-core-line`, `over-budget`, `rule-drift`, `pack-not-selected`), each updated in RED or `cddfb8fb` |
| `h1c2-red-81361acf` | RED `81361acf` (base `src/`) | the new tests and the two c1 agent cases | 47 failed, 32 passed; E lines in [[#red]] |
| `h1c2-verify-cddfb8fb-1` | `cddfb8fb` | the six H1.c files | **678 passed**, 1 skipped (`test_installed_hooks_match_generated`: its hooks belong to the dev tree) |
| `h1c2-verify-cddfb8fb-2` | `cddfb8fb` | the other 46: every importer of `compose`, `hooks`, `init_agents`, `instructions` and of the test support, and the nine repo guards | 1450 passed, 1 xpassed, 2 failed: bug-282 (`test_mcp_session_pointer` owner walk, mini lane only), the E line its row records (`assert 0 == 2`) |
| `h1c2-red-unreadable-245fe819` | RED `245fe819` | `test_template_versions[unreadable-table]` | 1 failed: `an unreadable VERSIONS.json is a traceback` |
| `h1c2-verify-9536c4cf-1` | head `9536c4cf` | the six H1.c files | **679 passed**, 1 skipped (the same skip) |
| `h1c2-verify-9536c4cf-2` | head `9536c4cf` | the other 46 | 1450 passed, 1 xpassed, 2 failed: the same two bug-282 cases, the same E lines (`assert 0 == 2`) |

`./scripts/lint-gmd.sh` with `RMX_DEV_PYTHON` (bug-253): 1488 files, **0 errors, 0 warnings** (after the master merge brought the brief).

{#lanes-body}

## Seen failing at RED {#red}

At `81361acf` (`h1c2-red-81361acf`), by its first E line:

- `test_template_versions[repo]`: "the version guard fails on this checkout" (no script).
  `[stamp-keeps-sha]` and the three plants: `module 'refmatrix.instructions' has no attribute
  'stamp'` / `'file_version'` (no D7 at base). Their stated reasons are shown by M12 and V1-V3
  below.
- `test_check_classes[current-*]`: "the {kind} is not classed current"; `[out-of-sync-*]`: "D7:
  the installed ... carries no stamp"; `[local-edit-*]`: "no `local edit` line";
  `[stale-*]`, `[pending-major-*]`: "the template carries no `  version:` line to bump" (the
  later release cannot be built at base: recall-state has no version); the stated reason is
  shown by M13a below. `[missing-*]` pass at base: `missing` is unchanged by D8.
- `test_replace_with_backup[*-force-backup]` (agent, command, rule, skill, githook): "M15: the
  backup does not hold the old bytes ... []"; `[*-backup-unwritable]`: "M15: --force went on
  after its backup failed"; `[agent-dropped-preload]`: "S2: the dropped preload is not named";
  `[core-force-backup]`: "`rmx init --force` replaced an edited core with no backup: []";
  `[*-stale-replaced]`: the fixture line above. `[*-local-skipped]` pass at base (a differing
  copy was already kept without `--force`); M14 pins them.
- `test_a_stale_user_level_copy_is_stale_in_check`: the fixture line above (M13a shows its
  reason). `test_this_checkout_is_composed_and_current`: `no attribute 'stamp_of'`.
- `test_agent_render[each-source]`: "task-H1.c D7: the installed agent carries no stamp";
  `[no-skills]`: "a role with no skill is not its core, byte for byte, plus its stamp".

{#red-body}

## Mutations {#mutations}

Each mutant is one commit `mut-h1c2-<id>` on `cddfb8fb` (never merged), run on the lane with
its killing tests only (`h1c2-mut-<id>-<sha>`), `--timeout=300`. **9 of 9 fail; none hangs.**
The working tree was never mutated (each mutant was made on its own branch and the task branch
checked out again; the fix's lines grepped after), and `__pycache__` was cleared.

| # | mutant | killing test | E line |
|---|---|---|---|
| M12 | `strip_generated` keeps the stamp line (`source_sha` hashes it) | `test_template_versions[stamp-keeps-sha]` | agents/ch-alignment.md: stamping changed its source_sha |
| M13a | `standing` reads no release row (a stale copy is a local edit) | `test_check_classes[stale-skill]`, `[stale-agent]`, `test_a_stale_user_level_copy_is_stale_in_check` | no `stale 1.0.0 -> 1.1.0` line for .claude/skills/self-audit/SKILL.md (3 failed) |
| M13b | no row matched is `stale` (a local edit is stale) | `test_check_classes[local-edit-skill]` | no `local edit` line |
| M14 | a local edit written without `--force` | `test_replace_with_backup[skill-local-skipped]` | M14: a local edit was replaced without --force |
| M15a | a failed backup ignored (`save` returns) | `[skill-backup-unwritable]` | M15: --force went on after its backup failed |
| M15b | the replace made before the backup (no preflight save; `place` writes, then saves) | `[skill-force-backup]` | M15: the backup does not hold the old bytes at <stamp dir>/.claude/skills/self-audit/SKILL.md |
| V1 | the script's no-bump check dropped | `test_template_versions[body-edit-no-bump]` | the guard passed a planted body-edit-no-bump |
| V2 | the script's check mode appends instead of failing a row-less bump | `[bump-no-row]` | the guard passed a planted bump-no-row |
| V3 | the script's lowered-version check dropped | `[lowered-version]` | the guard does not name skills/self-audit/SKILL.md and `lower than its last row` |

{#mutations-body}

## Self-audit {#self-audit}

Real runs: the dev code (`.venv-eval/bin/rmx`, `PYTHONPATH=<clone>/src`) in a throwaway git
project `<P>` under `/private/tmp/claude-501/`, `HOME` and `RMX_HOME` a throwaway `<H>`,
`RMX_HUB_MODELS=0`, `REFMATRIX_ROOT` unset; no daemon, no live store. `rmx init` (exit 0), then
planted: the 0.88.0 bodies of `ch-bsd.md` and `bsd-pass`, a hand edit of `self-audit`, the
stamp removed from `ch-plan.md`, and a project's own `.git/hooks/post-commit`.

```text
$ rmx install-hooks --check                                   exit 1
  stale     .claude/agents/ch-bsd.md 1.0.0 -> 2.0.0 (pending major): an older release's copy; `rmx install-hooks --apply` replaces it
  stale     .claude/skills/bsd-pass/SKILL.md 1.0.0 -> 2.0.0 (pending major): ...
  local edit .claude/skills/self-audit/SKILL.md: it equals no released version of its template (1.0.0); `rmx install-hooks --apply --force` backs it up, then replaces it ...:
  out of sync .claude/commands/ch-plan.md: its stamp `installed_from` is None, the render's '0.89.0+2b485eca8eb6': run `rmx install-hooks --apply`
  local     .git/hooks/post-commit (no refmatrix marker; not compared)
$ rmx install-hooks --apply                                   exit 0
skip  <P>/.git/hooks/post-commit (differs from the generated hook; `--force` backs it up, then replaces it)
write <P>/.claude/agents/ch-bsd.md (stale 1.0.0 -> 2.0.0 (pending major): replaced)
write <P>/.claude/commands/ch-plan.md (out of sync: generated stamp rewritten)
write <P>/.claude/skills/bsd-pass/SKILL.md (stale 1.0.0 -> 2.0.0 (pending major): replaced)
skip  <P>/.claude/skills/self-audit/SKILL.md (local edit: it equals no released version; `--force` backs it up, then replaces it)
$ (<H>/.refmatrix/backups/instructions is a file) rmx install-hooks --apply --force    exit 1
Error: rmx install-hooks: a backup failed, so nothing was replaced:
  .claude/skills/self-audit/SKILL.md: cannot back it up to <H>/.refmatrix/backups/instructions/h1c2p.Tgkg-20261129T140457774144 (NotADirectoryError: Not a directory); nothing was replaced
  (self-audit and post-commit byte-equal to before: cmp)
$ rmx install-hooks --apply --force                           exit 0
write <P>/.git/hooks/post-commit (replaced under --force); the previous copy is backed up to <H>/.refmatrix/backups/instructions/h1c2p.Tgkg-20261129T140458112137/.git/hooks/post-commit
write <P>/.claude/skills/self-audit/SKILL.md (local edit, replaced under --force); the previous copy is backed up to <H>/.../.claude/skills/self-audit/SKILL.md
  (both backups cmp-equal to the planted bytes)
$ rmx install-hooks --check                                   exit 0
$ (a copy of src/ whose VERSIONS.json is not JSON) rmx install-hooks --check   exit 1
  refused   refmatrix/templates/VERSIONS.json: cannot read it (JSONDecodeError: ...); the package is broken
  (before 9536c4cf: a traceback; --apply: "Error: refmatrix/templates/VERSIONS.json: cannot read it ...", exit 1)
```

This checkout, re-applied in the clone (`hooks.install_composition`, throwaway HOME): 12 agents,
13 SDD commands and 5 skills `out of sync: generated stamp rewritten`; `gmd-curator.md` and six
session commands `stale 0.0.0 -> 1.0.0: replaced` (each `id:` kept, `refmatrix/ch-bsd`
included); then `check_artifacts` ok=True.

```text
1 real:     the runs above (throwaway project and home; this checkout in its clone).
2 wiring:   every AC test enters through the dev `rmx` child: install-hooks --apply / --check
            (test_check_classes[class-kind], test_replace_with_backup[kind-case],
            test_a_stale_user_level_copy_is_stale_in_check), rmx init --force
            ([core-force-backup]), scripts/template-versions.py as a child
            (test_template_versions); AC-15 calls hooks.check_artifacts on a git clone. Nothing
            patches src/; the "later release" is a real package copy whose rows the script wrote.
3 census:   writers: compose.write_files (install_cores <- init_agents.install_agents /
            install_commands; hooks._install_artifacts; hooks._install_composed <- install,
            install_composition), hooks._install_git_hooks, hooks._install_briefing: all via
            compose.place -> decide. Preflight+backup callers: hooks.install (artifacts,
            composed, git hooks + briefing), cli init's uncomposed core preflight, write_files.
            --check outputs: compose.check (composed), hooks._check_artifacts (uncomposed rules
            and skills), compose.user_level_lines (both). without_free_keys ->
            strip_generated (template_copy_class, the AC-2 drift test). Left, and why:
            init_agents._install_user_level keeps its own backups/commands/ backup (AC-14: its
            test file passes unchanged); the marked commit-msg and the stale sidecar are removed
            with no backup (wholly generated, as before); settings.json, agent-bashrc and the
            search-hook scripts are not D8 artifacts.
4 bound:    no daemon, socket or network call; file reads and writes; VERSIONS.json read once
            per write_files / --check (Versions); c1's one `git ls-files` (10 s) unchanged.
            The script reads files only. Worst case = c1's.
5 busy:     nothing here calls the daemon: every case runs with none up; c1's
            clean-beside-held-writer case passes on cddfb8fb.
6 guard:    BackupFailed fires when <user home>/backups/instructions cannot be created (a file
            in its place), reached by install-hooks --apply --force / rmx init --force:
            [*-backup-unwritable]; the local-edit skip on a hand-edited copy:
            [*-local-skipped]; stale on a copy equal to an older row of a real later release:
            [stale-*]; the three guard plants on a copied templates tree. Each pinned by a
            mutant (#mutations).
7 loud:     forced: an unwritable backup dir -> exit 1, "a backup failed, so nothing was
            replaced" naming the file and the errno; outside the class: a VERSIONS.json that is
            not JSON -> --check exit 1 with a refused line (was a traceback, fixed 9536c4cf,
            pinned by [unreadable-table]), --apply exit 1 naming it.
8 handoff:  #open.
9 measure:  N/A: no number is claimed beyond the lane counts and the row counts (68 files,
            82 rows, read from the table).
10 power:   #red: each new test fails at 81361acf; the fixture-level ones (stale,
            pending-major, AC-14) and the AttributeError ones have their stated reason shown by
            a mutant (M12, M13a, V1-V3); each guard has a planted must-fail case (AC-11's three
            plants, AC-15's unstamped ch-bsd, the unwritable backup dir).
```

{#self-audit-body}

## Open items {#open}

- **The lead's dev tree.** After the merge the dev tree's `.claude/` is the one committed here
  (stamped). The live `~/.claude/commands/recall-state.md` is a pre-H1.b body: `--check` prints
  it `local edit` (printed, not failed); `rmx init --force` backs it up and replaces it.
- **Consumers at release step 3.** Their rules and skills from 0.89.0 read `out of sync` (no
  stamp) and a plain `--apply` stamps them; a 1.0.0 body from before 0.89.0 that was edited at
  1.0.0 with no bump reads `local edit` (no row covers same-version history, as the brief
  scoped the seeding): deploy step 6's `--apply --force` backs each up first.
- **c3 (D11) reuses** `compose.place` for `CLAUDE.md`'s stance region and the stance markers in
  `strip_generated`; the single core marker maps to the begin/end pair there.
- **OPEN `h1c1-r1-S2`** closes with this branch's merge sha (the lead moves it).
- **The spec's ADR amendment `#dist-version`** does not say that a stamp keeps its release; the
  lead decides whether the ADR line needs it ([[#choices]]).
- **Clone housekeeping:** `scratch-h1c2-src` and `mut-h1c2-*` exist in the clone only; never
  merged.
- **The missing-commit-msg hint** ([[#fc2-census]] row 15, `hooks._check_git_hooks`, I1.e's
  line): `run \`rmx install-hooks --apply --force\`` writes the hook, but plain `--apply`
  does too, and `--force` would also replace every other local edit in the project (backed up).
  Not changed in this fold (not a user-level or drop hint); the lead decides whether it drops
  `--force` (a one-word change and its test's needle).

{#open-body}
