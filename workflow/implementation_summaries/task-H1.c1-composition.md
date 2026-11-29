---
gmd: "0.1"
id: impl-task-H1.c1-composition
title: "H1.c1: composition. The recorded roster, stack detection, packs by selection, the composed agent, the overlay as a skill, the preload budget, one engine for rmx init and install-hooks"
tags: [implementation-summary, plan-32, h1, composition, stack-detection, packs, install-hooks, templates]
metadata:
  node_type: implementation-summary
  status: green-pending-i1c
  created: 2026-11-26
  author: green-h1c1 (ch-implementer)
---

# H1.c1: composition {#root}

rel: implements -> [[task-H1.c-composition-and-detection#c1]]
rel: implements -> [[task-H1.c-composition-and-detection#ac-c1]]
rel: depends-on -> [[agent-brief-green-h1c1]]
rel: depends-on -> [[task-H1.c1-red-notes]]
rel: depends-on -> [[self-audit]]

GREEN for AC-1 to AC-10 of [[task-H1.c-composition-and-detection]], in the littlebig clone
`refmatrix-green-h1c1`, branch `task-H1.c1-composition`. RED `9250a5c2` (notes `68a0f16c`).
The base merge of dev `master` `cc694542` (H1.b merged at `de9a610a`) is `c7cf3e7c`. GREEN
commits: `4d171f72` (the change), `abf8f28e` (an unreadable overlay is refused by name),
`5ef85937` (`render_artifacts` composes; the D1 deferral row), `7a24ced3` (merge of RED's
bug-335 fix `ddb981dc`), `d3087e4d` (an uncomposed project keeps `rmx init`'s agent and
command install, [[#answers]]). This agent wrote no test and
edited none of RED's. {#lead}

**Status of the two outside blockers (updated 2026-11-26):**

1. **I1.c's `tdd` pack (L281 T1).** A composed project defaults to `practices: ["tdd"]`, and a
   practice is known only while `templates/practices/<name>/` exists. Without the pack, every
   `--roster all` and `rmx init` case is refused with `` `practices` names unknown practice(s)
   tdd `` (38 cases on the branch alone, two of them existing `rmx init` tests). The lanes below
   use the REAL pack: green-i1c's `37ee67bd` (`practices/tdd/`: `practice.md` and three trigger
   units, nothing else), cherry-picked as `e1bb210a` on the test branch `h1c1-with-tdd-37ee67bd`
   (on top of task head `7a24ced3`). The task branch itself does not carry the pack: it rebases
   onto I1.c's merge before ch-bsd. The earlier empty stand-in (`6b9f7c05`, `b09f7de0`) was
   used only for the first runs and the mutants.
2. **bug-335 (RED's `took < 8` rejected by the wall-clock census): fixed and merged.** The fix
   is red-h1c1's `red-h1c1-fix` `ddb981dc` (test change `6a15082e`: one line names both
   `RMX_LS_FILES_TIMEOUT_S` and `0.5 s`), merged into `task-H1.c1-composition` as `7a24ced3`.
   O9 now fails on that assertion (RED's `h1c1-fix-O9-23ae0337.log`).

{#blockers}

## What changed {#changed}

- **`src/refmatrix/stacks.py` (new, D2).** `packs() -> dict[str, Pack]` reads each packaged
  `rules/stack-<x>.md` frontmatter (`detect:` keys checked; a bad map raises).
  `tracked_files(root) -> list[str]` is ONE `git -C root ls-files -z`, bounded by
  `LS_FILES_TIMEOUT_S = 10` (knob `RMX_LS_FILES_TIMEOUT_S`, T2). A non-zero exit, a timeout or a
  missing git raises `DetectionError` naming `git ls-files`.
  `detect(root, *, include=(), exclude=(), pack_map=None) -> Detection` works as follows:
  - It drops vendored segments (`vendor`, `_vendor`, `node_modules`, `third_party`,
    `third-party`), counting and printing them.
  - A base stack is detected by a manifest basename glob, or else by `MIN_FILES = 5` files of
    its extension.
  - A framework is detected only from the dependency lists of `package.json`, `pyproject.toml`
    and `requirements*.txt`, and only while its `requires` base is selected (L281 T11). When it
    is not, the line says "not selected … requires".
  - Selected = detected + `include` − `exclude`. Extension groups of 5+ files that no pack
    claims are recorded as `unmatched`. "No tracked file" and "no .git" (root manifests only)
    are each said.
  - `Detection.signature()` is `{stack: by}`, which is what `--check` compares: never counts.
- **`src/refmatrix/compose.py` (new, D1, D3-D6).**
  - `load(root, roster_arg=None) -> Composition | None` returns None when no roster is recorded
    or given: the project is not composed. It refuses an unknown roster name, stack pin or
    practice, and a flags file that is not a JSON object. `parse_roster_arg` takes
    `all|none|a,b`; a name that is both an agent and a command selects both (T3).
    `init_roster(root, *, agents)` gives `all`/`none` in a project with no flags file, and None
    otherwise.
  - `render(root, comp, *, strict=True) -> Render` produces every file of the composed project:
    - each rostered agent = its core plus ONE `skills: [..]` line before the frontmatter closes,
      in D3's order: active practice skills bound by SubagentStart, template skills bound to
      the role, cells of selected stacks by stack name (T10), local skills bound to it, then
      `<role>-local`;
    - rostered project commands;
    - packaged non-pack rules/skills, the active practices' files, selected rule halves and
      rostered roles' cells;
    - `<role>-local` overlay skills (D4: generated frontmatter with a ≤120-char description
      that says "edit the overlay, not this file", a `generated-from:` key, and the overlay's
      body);
    - the compiled file.

    It also lists the orphans (installed copies of unselected or unrostered pack files,
    inactive practice files, generated overlay skills whose overlay is gone). It refuses a
    preload list over `PRELOAD_BUDGET_BYTES = 50,000` (knob `RMX_PRELOAD_BUDGET_BYTES`), naming
    each skill and its bytes; a cell over `CELL_MAX_BYTES = 6,000`; a local
    `.claude/rules/stack-*.md` or `<role>-<x>` skill the render did not write (D6, "add the
    stack to the template"); a hand-written `<role>-local`; and an unreadable overlay. It notes
    a preloaded body over 10,000 B ("may not survive compaction").
  - `write_files(root, files, kinds, *, apply, force, orphans=None) -> list[str]` is the ONE
    writer. It:
    - rewrites an agent whose core is current but whose generated list differs (its own `id:`
      kept);
    - rewrites a generated overlay skill;
    - replaces anything else that differs only under `--force`;
    - removes stale orphans, and edited ones only under `--force`.
  - `check(root, comp) -> (ok, lines)` is the composed `--check`.
  - `install_cores(root, kind, *, force)` backs the thin callers (T13).
- **`src/refmatrix/hooks.py`.**
  - `install(..., roster=None)` loads and renders before any write. A composed project goes
    through `_install_composed` (the summary line, every detection line, `write_files`, the
    rostered user-level commands). One without a roster gets I1.b1's path plus one roster line.
  - `record_flags(root, flags, composition=None)` keeps the project's own lines and rewrites
    `detected`/`unmatched`. With no roster it adds no D1 key (T9). `flags=None` keeps the
    recorded flags.
  - New `install_composition(root, *, roster, apply=True, force=False)` (`rmx init --no-hooks`).
  - `render_artifacts` returns `compose.render(...).files` when composed.
  - `check_artifacts` dispatches: composed → `compose.check` plus the git-hook leg; uncomposed →
    I1.b1's legs plus the ONE line `roster    none recorded in .claude/rmx-hooks.json: …`.
- **`src/refmatrix/instructions.py`.** `load_layers(root, *, keep=None, skip_local=frozenset())`.
  With `keep` (composed), packaged files are split by the selection. A local file at ANY
  packaged installed path is not read as a local unit (it is an orphan, not the project's own
  unit), and neither is a generated or D6-refused file. Without `keep`, H1.b's split stands
  (G2, T8).
- **`src/refmatrix/init_agents.py`.** The copy loop `_install_pkg_md` and `_iter_template_names`
  are gone. `install_agents` and `install_commands` call `compose.install_cores` (T13). The
  user-level helper is unchanged.
- **`src/refmatrix/cli.py`.**
  - `install-hooks --roster all|none|NAMES` (refused with `--check`). `ComposeRefused` and
    `DetectionError` are exit 1, with stderr naming each cause. Plan lines print with
    `soft_wrap=True`, so a stack and its cause stay on one line in a captured log.
  - `rmx init` goes through `install(..., roster=init_roster(...))`, or through
    `install_composition` under `--no-hooks`. `--no-hooks --no-agents` composes nothing and
    writes nothing, as before.
- **Templates (D4).** The overlay sentence leaves all 13 cores: "guidance for this role arrives
  as the `<role>-local` skill, preloaded from the project's overlay when it has one". This
  checkout's 13 `.claude/agents/<role>.md` copies get the same edit, with their own `id:` and
  `skills:` lines kept.
- **`workflow/deferral_registry.md`.** D1's row for the no-roster rendering, `live-unrouted`,
  closed when H1.f has composed the last consumer.

{#changed-body}

**T4 (how `all` is recorded):** as the string `"all"`. `rmx init` and `--apply --roster all`
both write `"roster": "all"` (AC-10), and a packaged agent added in a later release joins every
`all` project. `none` and `--no-agents` record `{"agents": [], "commands": []}`. Names record
sorted lists. A hand-edited value is kept byte for byte. {#t4}

**Choices the spec leaves open, for the review lenses:** {#choices}

- A rostered command set that holds `save-state` or `recall-state` (so `all`) installs them at
  user level, through the existing backed-up helper. In `--check` they are printed and not
  failed (T14; c2's AC-14).
- In a composed project an agent or command whose core was edited fails `--check` (#roster
  amendment). `--apply` skips it unless `--force`, which replaces it without a backup until c2's
  D8.
- An agent file the roster no longer names is left in place and listed `unrostered`. It is not
  removed: removing it without a backup waits for c2.
- `rmx init` in a project that already has a flags file but no roster stays uncomposed (a
  consumer is composed in its H1.f window). See [[#answers]] for what it still installs there.
- The overlay skill is LISTED (no hiding key): D4's fallback until risk 1's run shows that a
  hidden skill still preloads.

{#choices-body}

## The lead's two questions, answered {#answers}

**1. Does an uncomposed project still get agent and command updates?** Yes, by the same route as
before c1. The first build (`4d171f72`) dropped them: with the copy loop gone, `rmx init` in a
project with a flags file and no roster wrote no agent. `d3087e4d` fixes that. There,
`rmx init` calls the thin callers `install_agents` and `install_commands`. These go through
`compose.write_files` as `packaged`, so a missing core is written and a differing copy is kept
unless `--force`: the old loop's contract. A hand-written `skills:` line in an uncomposed agent
is therefore never rewritten. `install-hooks --apply` installs no agent or command in an
uncomposed project, and it never did. Release step 3's fleet `--apply` brings consumers no
agent update, before c1 or after it. Sandbox run (`/private/tmp/claude-501/uc.*`): a flags file
with no roster, an old `gmd-curator.md` installed, `ch-bsd.md` missing, and the
`gmd-curator` template changed. Branch `d3087e4d` and master `cc694542` side by side:

```text
step                         branch d3087e4d                                  master cc694542
install-hooks --apply        roster: none recorded …; no agent line, exit 0   no agent line, exit 0
install-hooks --check        drift .claude/agents/gmd-curator.md (printed),   the same drift line, exit 0
                             exit 0, plus the one roster line
rmx init                     write .claude/agents/ch-bsd.md                    write .claude/agents/ch-bsd.md
                             skip .claude/agents/gmd-curator.md (differs …;    skip .claude/agents/gmd-curator.md
                             pass --force to overwrite)
rmx init --force             write .claude/agents/gmd-curator.md (new text)    write …/gmd-curator.md (new text)
```

{#answer-1}

**2. Who can reach "an edited core replaced under `--force` with no backup"?** Only a project
with a recorded `roster`. The `agent` and `command` kinds of `write_files`, and their `drift` →
`--force` branch, are fed only by `compose.render`. `hooks.install` and `install_composition`
call it only when `compose.load` returns a `Composition`, which needs a recorded roster or a
`--roster` argument. No fleet repo has a roster before H1.f (the deferral row on this branch).
One `--force` overwrite with no backup is still reachable in an uncomposed project: `rmx init
--force` through the thin callers. That is exactly the pre-c1 copy loop's behaviour (master
does the same, last row above), and c2's D8 adds the backup for both.

{#answer-2}

## Fold r1 (L332, bsd-h1c1 r1 DIRTY 1B/2G/2S/5M) {#fold-r1}

The report is `workflow/bullshit/2026-11-29-0025-h1c1-r1-6299c231.md` on dev master (not in this
clone). Built on RED `0a6c0819` and `4be1a434` (red-h1c1-fold), code head `613cedd9`; RED's notes
head `57da6dc5` merged as `caf94e7c` (no test or src change).

- **B1** (`c1e1062a`): all 13 cores and this checkout's 13 installed copies carry the canonical
  line "If your preloaded skills do not include `<role>-local` and
  `.claude/agents/<role>.local.md` exists, read it first." in `#project-profile`. Compose does
  not strip it. The ch-bsd bsd-pass fallback is not on this branch: the bsd-pass sentence and
  skill are I1.d's, and RED moved that case to the I1.d rebase (`4be1a434`). The interim
  sentence added in `2e87c932` was removed in `f5849dcb`. **At the rebase onto I1.d's merge** (merge order
  I1.c, I1.d, H1.c1; the lead, 2026-11-29): the ch-bsd core holds exactly ONE bsd-pass
  sentence, I1.d's own text with the Read fallback ("if it is not preloaded, Read
  `.claude/skills/bsd-pass/SKILL.md` first") folded in, never a second sentence. red-h1c1's
  case at that rebase asserts one occurrence, so the integration cannot leave a duplicate.
- **G1, G2:** no `src/` change. RED's `sidecar-*@composed` cases pin both.
- **M1** (`2e87c932`): `stacks.unmatched` is the sorted extension list, with no counts. A group
  whose stack ships cells only (python) says so, through `stacks.CELLS_ONLY_HINTS`; that table
  is used for the line only, and H1.d's rule halves make it moot.
- **M2-M5** (`96af9ff5`):
  - M2: `compose.preflight` refuses an unreadable or unwritable target, named, exit 1, before
    any write.
  - M3: `--roster --scope user` is a usage error.
  - M4: no composition runs in the user's home (the global-root fallback).
  - M5: `with_skills` refuses a core that already has `skills:`.
- **S1** is the lead's; **S2** goes to H1.c2.

| # | mutant | killing test | E line |
|---|---|---|---|
| B1 | canonical line removed from ch-bsd | `test_overlay_skill[uncomposed-init-force]` | the refreshed ch-bsd core does not point at its overlay |
| G1 | composed `_remove_stale_sidecar` dropped | `test_check_classes[sidecar-stale-removed@composed]` | --apply left a stale sidecar |
| G2 | composed `check_sidecar` leg dropped | `test_check_classes[sidecar-drift@composed]` | --check passed with the sidecar drift |
| M1 | `unmatched` recorded with counts | `test_detection[unmatched]` | `'unmatched': {'.zzq': 6}` |
| M1b | the cells-only line dropped | `test_detection[unmatched-python]` | no line says the python pack has cells only |
| M2 | preflight dropped | `test_agent_render[unreadable-target]` | an unreadable target is a traceback |
| M3 | the scope check dropped | `test_roster_and_choices[scope-user]` | --roster with --scope user was accepted |
| M4 | `refuse_user_level` dropped | `test_roster_and_choices[no-project-root]` | --roster with no project root was accepted |
| M5 | the `skills:` check dropped | `test_agent_render[core-with-skills]` | a core that already has `skills:` was rendered |

Each mutant was committed alone on `e9f0512d` and run against its killing test only (logs
`h1c1-foldmut-<id>-<sha>`). 9/9 failed; none hung. The tree was restored by `git checkout` in
its own command, and `__pycache__` was cleared afterwards. {#fold-r1-mutants}

Lanes:

- `h1c1-fold-e9f0512d` (RED's 4 files): 198 passed, 1 skipped, 1 failed. The failure was RED's
  `unmatched` case crossing MIN_FILES, fixed in `4be1a434`.
- Focused verify on the final sha `613cedd9`, 42 files (H1.c1's, the importers of `compose`,
  `hooks` and `init_agents`, the nine guards), `--timeout=900`:
  - `h1c1-foldverify-613cedd9-1`: 663 passed;
  - `h1c1-foldverify-613cedd9-2`: 535 passed, 1 skipped, 1 failed. The failure is bug-297,
    whose 22 E lines equal master `8485195d`'s.
  - No timeout hit.
- GMD lint: 0 errors.

{#fold-r1-lanes}

## Small fix (L334, bsd-h1c1 probe-only confirm GO 0B/0G/1S/2M) {#fix-l334}

The confirm report is `workflow/bullshit/2026-11-29-0057-h1c1-c-613cedd9.md` on dev master. It
closes h1c1-r1-B1, G1 and G2 at the merge. This fix is code `1991a404`, on RED `2d40d798`
(red-h1c1-fold2, merged as `cf063821`).

- **c-S1:** `rmx init`'s uncomposed branch preflights the agent and project-command cores
  (`compose.core_files`) before `install()`. `install()` preflights its own rules, skills and
  compiled artifacts before the git hooks and settings.json, so "nothing was written" is
  true.
- **c-M1:** `compose._decide` is the one per-file decision. `write_files` acts on it and
  `preflight` checks it, so writability is required only where the writer writes (missing, out
  of sync, generated, or `--force`).
- **c-M2:** a composition at the user's home raises `compose.ComposeAtHome`. `rmx init` names
  itself and `rmx install-hooks --scope user`, never `--roster`.

| # | mutant | killing test | E line |
|---|---|---|---|
| cS1 | init's core preflight dropped | `test_agent_render[unreadable-target-uncomposed-init]` | rmx init wrote settings.json and post-commit before refusing |
| cM1 | writability checked for any differing copy | `test_agent_render[read-only-edited-composed]` | a read-only edited agent the writer skips refused --apply |
| cM2 | init re-raises the --roster wording | `test_roster_and_choices[init-at-home]` | the refusal does not name `rmx init` and `--scope user` |

Lanes:

- `h1c1-334-cf063821` (`test_composition.py`): 44 passed.
- `h1c1-334mut-<id>-<sha>`: 3/3 failed for the intended reason.
- `h1c1-334-focused-cf063821` (the other H1.c1 files, the install callers, the guards): 598
  passed, 1 skipped.
- The bsd-pass sentence is still for the rebase onto I1.d ([[#fold-r1]]).

{#fix-l334-body}

## Rebase onto I1.d (master `8af36fb0`) {#rebase-i1d}

- **The merge:** master `8af36fb0` (I1.c, R6 and I1.d) merged as `3e6a7340`, with no
  conflicts.
- **The bsd-pass fallback** (`f65e2922`) is folded into I1.d's sentence. ch-bsd's
  `#severity-levels` pointer now reads "… live in the `bsd-pass` skill (`#severity`,
  `#one-pass`), which you preload; if it is not preloaded, Read
  `.claude/skills/bsd-pass/SKILL.md` first. This section is its pointer." It is one
  sentence, naming `bsd-pass/SKILL.md` once, in the template and in this checkout's copy.
- **RED's one-occurrence case:** red-h1c1-bsdpass `4cda6eaf` merged as `aaf5f7b6` (head).
- **cM1u** (`cfdac370`: the uncomposed install preflight checks writability as if `--force`)
  fails `test_agent_render[read-only-edited-uncomposed]` ("cannot write it (not writable)").
  `read-only-edited-composed` passes under it, so the two preflight calls are separately pinned.
- **L331:**
  - `rmx init` in a fresh project installs ch-bsd with `skills: [bsd-pass, self-audit]`.
  - This checkout, composed with `--roster all`, gives
    `[bsd-pass, self-audit, lane-verify, ch-bsd-local]`.
  - Running `test_preload_lists_match_skill_binds`'s own logic on those generated lists: I1.d's
    7 spec lists match, practice skills come first, and every unit-backed skill matches its
    binds.
  - The only mismatches are the 7 generated `<role>-local` overlay skills, which carry no
    `unit:` map by D4 and so bind nothing. That test passes on this checkout's hand-written
    lists but will fail once the dev tree is composed. Raised to the lead for a ruling.
- **Verify on `aaf5f7b6`:** 45 files (H1.c1's, importers of compose/hooks/init_agents/
  instructions, `test_instruction_units`, the nine guards), `--timeout=900`.
  - `h1c1-i1d-verify-aaf5f7b6-1`: 664 passed, 3 failed.
  - `h1c1-i1d-verify-aaf5f7b6-2`: 986 passed, 1 skipped, 1 failed (bug-297; its E lines equal
    master `8af36fb0`'s).
  - Of shard 1's three failures:
    - `test_overlay_skill[renders-last]` and `[deleted]` hard-code ch-test-engineer's pre-I1.d
      list `[cell, local]`. With I1.d the render is
      `[dispatch-red-green, mutation-loop, self-audit, ch-test-engineer-fixlang,
      ch-test-engineer-local]`, which is D3's order (practice, template, cell, overlay). These
      are RED's expectations to update; no `src/` fault.
    - `test_use_observations::test_holdout_is_sticky_and_proportional` is a flake: it passes on
      a re-run at `aaf5f7b6` (60 passed) and at master (60 passed), and this branch does not
      touch that file.

- **After the rebase:** red-h1c1-bsdpass `3d0bb1bd` (adds `c9a4c98c`, the
  `bsd-pass-fallback-reworded` plant) merged, then red-h1c1-l336 `549d57d7`. L336 is option (a):
  the preload/bind guard exempts generated overlay skills by `compose.OVERLAY_KEY` and pins
  each to its own agent. No `src/` change since `aaf5f7b6`. Head `ad0ef6bc`. Lane
  `h1c1-l336-ad0ef6bc` (`test_instruction_units.py` + `test_hooks.py`, `--timeout=900`): **416
  passed**, 0 failed; this includes `test_preload_lists_match_skill_binds` and the three
  bsd-pass plants.

{#rebase-i1d-body}





## Lane runs (lane-local) {#lanes}

| log | sha | files | result |
|---|---|---|---|
| `h1c1-green-base-c7cf3e7c` | `c7cf3e7c` base merge | RED's 5 | 56 failed, 140 passed, 1 skipped; failing set identical to RED's, 101 `No such option: --roster` lines (as RED's) |
| `h1c1-green-4d171f72` | `4d171f72` | RED's 5 | 38 failed, 158 passed, 1 skipped; all 38 on `unknown practice(s) tdd` |
| `h1c1-green-scratch-6b9f7c05` | `4d171f72` + tdd stand-in | RED's 5 | **196 passed**, 1 skipped |
| `h1c1-verify-6b9f7c05-1..3` | same | verify set, 165 files | 1013 + 1311 (1 skipped, 1 xpassed) + 1027 passed; 2 failed: bug-297 and the census row |
| `h1c1-master-gmdlint-cc694542` | master `cc694542` | `test_gmd_lint_requires_version` | 1 failed; its 22 E lines equal the branch's (bug-297, environmental) |
| `h1c1-red-wallclock-9250a5c2` | RED `9250a5c2` | `test_wallclock_census` | 1 failed, the same `took < 8` row |
| `h1c1-green-5ef85937` | head `5ef85937` | RED's 5 + census | 39 failed, 198 passed, 1 skipped: 38 tdd + the census row |
| `h1c1-green-scratch-b09f7de0` | head + tdd stand-in | RED's 5 + census | 236 passed, 1 skipped, 1 failed (the census row) |
| `h1c1-guards-b09f7de0` | same | the 9 repo guards + `test_search_hooks`, `test_sync_and_extras` | 423 passed, 1 failed (the census row) |
| `h1c1-verify-e1bb210a-1..3` | **final: task head `7a24ced3` + the real tdd pack `37ee67bd` (as `e1bb210a`)** | verify set, 165 files | 1012 + 1330 (1 skipped, 1 xpassed) + 1027 passed; 5 failed, none in `src/`'s reach (see below) |
| `h1c1-targeted-2774af61` | **final: task head `d3087e4d` + `37ee67bd` (as `2774af61`)** | `test_install_commands_user_level`, `test_hooks_reproducible` | 53 passed, 2 failed: the AC-10 slug flake (sandbox root `rmx-y_fr6ic_`) and the pack-alone `zero-units` |
| `h1c1-verify-2774af61-1..3` | same, **the one verify run on the final sha** | verify set, 165 files | 1013 + 1330 (1 skipped, 1 xpassed) + 1027 = **3370 passed**; 4 failed: bug-297 (22 E lines equal master's) and the 3 pack-alone cases of [[#final-run]]; AC-10 passed this time (no `_` in the sandbox name) |
| `h1c1-bug338-caf7344e` | task head `3ee63d80` (bug-338 fix `e628c0aa` merged) + `37ee67bd` (as `caf7344e`) | `test_install_commands_user_level` (now with `[underscore-root]`), `test_suite_discipline`, `test_wallclock_census` | **60 passed**: the AC-10 slug flake (bug-338) is fixed |

{#lanes-body}

The verify set is RED's 5 files, every test file that imports `hooks`, `init_agents`,
`instructions` or `cli` (`compose` and `stacks` have no importer but RED's; the `cli` importers
are 145 files), the nine repo guards and `test_gmd_lint_requires_version`. That makes 165
files, listed in the lane commands. `./scripts/lint-gmd.sh` (with `RMX_DEV_PYTHON` set to the
dev venv, as a clone needs; bug-253): 1366 files, **0 errors**, 92 warnings. `gen-cli-tree.py
--check`: the docs sections match. {#verify-notes}

**The final run, `e1bb210a` (real pack):** every composition case, RED's five files and the census
are green. Of the 5 failures, 1 is bug-297 (`test_gmd_lint_requires_version`, its 22 E lines equal
master `cc694542`'s). 1 is a RED flake in `test_init_and_install_hooks_render_the_same`: its
`_project_files` substitutes the path with `/`→`-`, but the memory-dir slug (`cctree.slug_for`)
also maps `_`→`-`, so a sandbox mkdtemp name holding `_` leaves the r/1 and r/2 slugs differing
(reproduced under `/private/tmp/claude-501/s_b.x7e8/r/{1,2}`; reported to the lead). The other 3
are what picking the pack ALONE does to the uncomposed path, which compiles every practice's units
as I1.b1 built it: `test_apply_compiles_local_units` and
`test_check_compiled_file_absent[zero-units]` see the three tdd triggers, and this checkout's tracked
`.claude/rmx-instructions.json` lacks them (`test_repo_instruction_artifacts_match_their_render`).
I1.c's branch carries the regenerated compiled file and its changes to those two test files, so
all three resolve at the rebase onto I1.c's merge. {#final-run}


## Mutations {#mutations}

Each mutant was applied alone, as a commit `mut-h1c1-<id>` on `scratch-h1c1-tdd`, so that a
mutant cannot be "killed" by the tdd refusal. Each was run on the lane with only its killing
tests; logs are `h1c1-mut-<id>-<sha>.log`. The working tree was restored by
`git checkout task-H1.c1-composition` in its own command, then checked (the fix present, no
mutant), and `__pycache__` was cleared after the batch. **24 of 24 fail for the intended
reason; none hangs; no survivor.** {#mutations-lead}

| # | mutant (in `src/`) | killing test | E line |
|---|---|---|---|
| M1 | no roster rendered as `all` | `test_check_classes[no-roster]` | a project with no roster was recorded as composed |
| M2 | `include`/`exclude` written `[]` | `test_roster_and_choices[keeps]` | the project's `stacks.include` was not kept |
| M3 | `MIN_FILES = 4` | `test_detection[four-files]` | 4 files detected a stack |
| M4 | `ls-files --cached --others` | `test_detection[untracked-ignored]` | untracked or ignored files were counted (`files: 7`) |
| M5 | `selected` not minus `exclude` | `test_detection[exclude-over-detection]` | a detection overrode the project's exclude |
| M6 | a failed `git` returns `[]` | `test_detection_failures[index-unreadable]` | --apply went on after detection failed |
| M6b | a timed-out `git` returns `[]` | `test_detection_failures[git-held]` | --apply went on after detection failed |
| M7 | the signature and the record compare include `files` | `test_packs_follow_selection[one-more-file]` | --check failed on a changed file count |
| M8 | unselected pack copies not orphaned | `[manifest-removed]`, `test_detection[exclude-over-detection]` | --apply left the unselected pack installed (2 failed) |
| M9 | `<role>-local` first | `test_agent_render[each-source]`, `test_overlay_skill[renders-last]` | fixrole's list is ['fixrole-local', …] (2 failed) |
| M10 | the sum replaced by the largest skill | `test_preload_budget[over-budget]` | a list over the 3076 B budget was accepted |
| M11 | a `<role>-<x>` skill not refused | `test_check_classes[local-pack-name]` | --apply accepted a local …/ch-test-engineer-x/SKILL.md |
| O2 | dependencies read from any tracked file | `test_detection[framework-without-dep]` | … `'fixlang-web': {'by': 'dependency fixweb in README.md'` |
| O3 | `_vendored` always False | `test_detection[vendored]` | vendored files were counted |
| O4 | `detected` merged with the recorded one | `test_roster_and_choices[keeps]` | `detected` was not rewritten (`bogus-stack` kept) |
| O5 | a refused load/render writes the flags file | `test_roster_and_choices[unknown-*]`, `test_detection_failures[index-unreadable]` | a refused --apply wrote files: ['~ .claude/rmx-hooks.json'] (4 failed) |
| O6 | no `.git`: a recursive walk | `test_detection[no-git]` | outside git, a nested manifest or extension files detected a stack |
| O7 | cell limit `>=` | `test_preload_budget[cell-over-6000]` | a 6,000 B cell exited 1 |
| O8 | a stale overlay skill not orphaned | `test_overlay_skill[deleted]` | --apply left the overlay skill of a deleted overlay |
| O9 | the `ls-files` knob not read | `test_detection_failures[git-held]` | --apply took 10.3 s: the knob is not read (the old line; since bug-335's fix it fails on the knob message, RED's log) |
| O10 | `--check` renders from the RECORDED detection | `[selected-not-installed]`, `[manifest-removed]` | a detected stack whose pack is not installed passed (2 failed) |
| O11 | `requires` ignored | `test_detection[framework-without-base]` | a framework was selected without its base stack |
| G1 | `copy_class`: a list-only difference is `generated` | `test_agent_render[hand-edited-list]` | a hand-edited `skills:` list passed --check |
| G2 | every `<role>-local` read as generated | `test_check_classes[local-pack-name]` | --apply accepted a local …/ch-test-engineer-local/SKILL.md |

{#mutations-table}

O1 (the preamble guard allowing one `.local.md`) is a mutation of the test's guard, not of
`src/`. RED ran it at `c3c49e6a`. With this branch's cores the guard passes all 13 roles and the
six plants (scratch run above). G1 and G2 are GREEN's own additions: two branches no listed
mutant reached. {#mutations-notes}

**O9 after bug-335's fix:** the run above killed O9 on `took < 8`. That line is gone (red-h1c1's
`6a15082e`, merged as `7a24ced3`). The test now asserts one line naming `RMX_LS_FILES_TIMEOUT_S`
and `0.5 s`, and RED's `h1c1-fix-O9-23ae0337.log` shows O9 failing on it. {#o9-note}

## The real run {#real-run}

The dev code (a copy of `src/` at `abf8f28e` plus the empty `practices/tdd/` stand-in) ran
under `.venv-eval`, in a throwaway git project under `/private/tmp/claude-501/rp.*` that
tracks a `Dockerfile`. HOME was a throwaway, `RMX_HUB_MODELS=0`, and no daemon was involved.
`RMX_CLAUDE_HOOKS_DIR` pointed at the throwaway home, because bug-008's foreign-tree guard
refuses the user-level hooks dir from a non-deploy tree (pre-existing, environmental). `<P>` is
the project and `<H>` the home. {#real-run-lead}

```text
$ rmx init                                   exit 0
initialized <P>/.refmatrix (partition=rp.8Qpu)
write <P>/.git/hooks/post-commit … post-rewrite
write <P>/.claude/settings.json
…
composition: roster all: 13 agent(s), 21 command(s); practices: tdd
stacks: docker detected (manifest Dockerfile, 0 file(s))
write <P>/.claude/rmx-instructions.json
write <P>/.claude/rules/stack-docker.md
write <P>/.claude/skills/ch-security-auditor-docker/SKILL.md
write <P>/.claude/skills/ch-test-engineer-docker/SKILL.md
write <H>/.claude/commands/recall-state.md
write <H>/.claude/commands/save-state.md
write <P>/.claude/rmx-hooks.json (flags)
(13 agents and 19 project commands written)

(an overlay .claude/agents/ch-test-engineer.local.md written)
$ rmx install-hooks --apply --roster ch-test-engineer,ch-security-auditor   exit 0
composition: roster names: 2 agent(s), 0 command(s); practices: tdd
stacks: docker detected (manifest Dockerfile, 0 file(s))
write <P>/.claude/agents/ch-test-engineer.md (out of sync: generated `skills:` line rewritten)
write <P>/.claude/skills/ch-test-engineer-local/SKILL.md
write <P>/.claude/rmx-hooks.json (flags)

$ rmx install-hooks --check                  exit 0
hooks in sync <P>/.claude/settings.json
instruction artifacts:
  roster names: 2 agent(s), 0 command(s); practices: tdd
  stacks: docker detected (manifest Dockerfile, 0 file(s))
  generated .claude/rmx-instructions.json (3 unit(s))
  generated .claude/agents/ch-security-auditor.md
  generated .claude/agents/ch-test-engineer.md
  generated .claude/rules/stack-docker.md
  generated .claude/skills/ch-security-auditor-docker/SKILL.md
  generated .claude/skills/ch-test-engineer-docker/SKILL.md
  generated .claude/skills/ch-test-engineer-local/SKILL.md
  not selected 10 pack file(s) of stack(s) node, python: not detected or included
  unrostered .claude/agents/ch-alignment.md (packaged, not in the roster; not compared)
  … (the other 10 unrostered agents and 19 commands)
  overlay   .claude/agents/ch-test-engineer.local.md (preloaded as ch-test-engineer-local)
  generated .git/hooks/post-checkout … post-rewrite

.claude/rmx-hooks.json (flags elided):
{"version": "0.86.0", "roster": {"agents": ["ch-security-auditor", "ch-test-engineer"],
 "commands": []}, "stacks": {"include": [], "exclude": [], "detected": {"docker": {"by":
 "manifest Dockerfile", "files": 0}}, "unmatched": {}}, "practices": ["tdd"]}
```

{#real-run-out}

The installed `.claude/agents/ch-test-engineer.md` frontmatter is its core plus one line:

```yaml
---
gmd: "0.1"
id: ch-test-engineer
title: "ch-test-engineer — Test Engineer"
tags: [agent, cat-herder]
metadata:
  node_type: agent
  version: 1.0.0
name: "ch-test-engineer"
description: "Designs test strategy and coverage across unit, integration, e2e, and contract tiers. Enforces mock governance, the project's test-execution rules, real-auth tests, and contract tests for UI-facing shapes."
tools: [Read, Write, Edit, Grep, Glob, Bash, Task, mcp__refmatrix__rmx_context, mcp__refmatrix__rmx_query, mcp__refmatrix__rmx_search, mcp__refmatrix__rmx_memory_recall, mcp__refmatrix__rmx_graph, mcp__refmatrix__rmx_locate, mcp__refmatrix__rmx_where]
model: inherit
effort: high
enabled: true
skills: [ch-test-engineer-docker, ch-test-engineer-local]
---
```

The generated overlay skill:

```text
---
name: ch-test-engineer-local
description: "Project overlay for ch-test-engineer, preloaded (generated: edit the overlay, not this file)."
generated-from: .claude/agents/ch-test-engineer.local.md
---

# ch-test-engineer overlay

REAL-RUN-OVERLAY: run the verify set on a lane slot.
```

{#real-run-files}

Forced failures in the same project:

```text
$ chmod 000 .claude/agents/ch-test-engineer.local.md; rmx install-hooks --apply      exit 1
Error: rmx install-hooks: refused 1 composition problem(s); nothing was written:
  .claude/agents/ch-test-engineer.local.md: cannot read the overlay (PermissionError: [Errno 13]
  Permission denied: '<P>/.claude/agents/ch-test-engineer.local.md'); fix its permissions or encoding
$ (overlay holds 0xff 0xfe) rmx install-hooks --check                              exit 1
  refused   .claude/agents/ch-test-engineer.local.md: cannot read the overlay (UnicodeDecodeError: …)
$ PATH=<shim: ls-files sleeps 30>:$PATH RMX_LS_FILES_TIMEOUT_S=0.5 rmx install-hooks --apply
Error: stack detection: `git ls-files` in <P> did not finish within 0.5 s (RMX_LS_FILES_TIMEOUT_S); no stack can be detected
exit=1     real 0m0.821s
```

{#real-run-loud}

The two non-UTF-8 and unreadable cases first raised a traceback from `compose.render`. That was
fixed in `abf8f28e` and re-run above. Not run here: risk 1's P11 spawn probe (whether a spawned
agent sees the overlay and a cell in its context). That is the lead's, with the dev tree's own
`--apply --roster all`. {#real-run-notes}

## Handoffs {#handoff}

- **I1.c's `tdd` pack** → [[task-I1.c-first-denies]]. The 38 cases go green when it merges;
  this branch rebases onto I1.c's merge before ch-bsd ([[agent-brief-green-h1c1#where]]).
- **The census row in `test_composition.py:471`** → RED, via the lead (reported 2026-11-26),
  with the O9 note above.
- **AC-6's last clause** (I1.d's `test_preload_lists_match_skill_binds`) → I1.d has not merged.
- **D4's hidden-skill question** (risk 1) → the lead's P11 run. Until then the overlay skill is
  listed.
- **The no-roster rendering** → the deferral row added on this branch (H1.f closes it).
- **A local edit of an agent, command or orphan pack replaced under `--force` without a backup**
  → c2's D8 ([[task-H1.c-composition-and-detection#d8]]).
- **D2's "another manifest is not read for dependencies"** is printed when a framework's base
  is selected but no dependency is found. RED does not test it ([[task-H1.c1-red-notes#untested]]).
- **This checkout's own composition** (`--apply --roster all` in the dev tree, the generated
  lists, the seven overlay skills) is the lead's ([[task-H1.c-composition-and-detection#parts-release]]).
- **Clone housekeeping.** The scratch and mutant branches (`scratch-h1c1-tdd`,
  `scratch-h1c1-tdd-2`, `mut-h1c1-*`) are in the clone only and are never merged.

{#handoff-body}

## Self-audit {#self-audit}

```text
1 real:     rmx init; install-hooks --apply --roster ch-test-engineer,ch-security-auditor;
            --check → exit 0 each, output in #real-run (throwaway project, tdd stand-in).
2 wiring:   every AC test enters via the dev `rmx` child (install-hooks / init):
            test_composition.py (33), test_check_classes[no-roster|local-pack-name],
            test_init_and_install_hooks_render_the_same, the AC-8 clone test; none patches src/.
3 census:   callers of render_artifacts / check_artifacts / check_all / record_flags /
            hooks.install: cli init + install-hooks, ui/server.py onboarding (rmx init, then
            install-hooks --apply: a new project is now composed `all`), test_search_hooks,
            test_sync_and_extras, test_repo_hooks_in_sync (check_artifacts on this uncomposed
            tree, green); writers of .claude/rmx-hooks.json: record_flags only (install,
            install_composition); init_agents.install_agents/install_commands: tests only, now
            thin callers; both --check outputs: settings leg unchanged, artifacts leg
            dispatched; consumers (no roster): the uncomposed path + one line (AC-1).
            Left: none; install-hooks and init have no verb or MCP tool (verbs.py
            LEGACY_UNPAIRED `operator` rows: CLI-only).
4 bound:    one `git ls-files -z` (10 s, RMX_LS_FILES_TIMEOUT_S); the compile's fixture git
            calls (2 s each, existing); local file reads; no daemon call, no retry. Worst case
            10 s + the existing fixture runs. Held git at 0.5 s: 0.82 s wall (#real-run-loud).
5 busy:     no daemon on the path. Down: every composition test runs with no daemon.
            Busy: test_packs_follow_selection[one-more-file] runs --check beside a held writer
            (green on b09f7de0).
6 guard:    each refusal and class is reached with real files and real git through the CLI:
            unknown name/pin/practice/not-json (test_roster_and_choices), git failing/held
            (test_detection_failures, a PATH shim registered by RED), over-budget/cell/body
            (test_preload_budget), D6 (local-pack-name); each pinned by a mutant in #mutations.
7 loud:     forced: unreadable overlay → exit 1 with "refused 1 composition problem(s) …
            PermissionError"; non-UTF-8 overlay → --check exit 1 "UnicodeDecodeError"; held
            git → exit 1 "did not finish within 0.5 s". The first two were tracebacks before
            abf8f28e (outside the class the code named). No except-pass; a dependency file that
            cannot be read or parsed raises DetectionError.
8 handoff:  #handoff; the deferral row is on this branch (workflow/deferral_registry.md).
9 measure:  N/A: no number is claimed beyond the lane counts. The AC-8 budget is measured by
            RED's clone test at the real default (green on b09f7de0); the largest overlay here
            is ch-bsd.local.md at 7,673 B (wc -c).
10 power:   at the base merge c7cf3e7c the same 56 failed (101 `No such option: --roster`);
            no-roster's E line was "--check does not say, in one line, that no roster is
            recorded"; every mutant in #mutations fails its test; G1/G2 add two.
```

{#self-audit-body}
