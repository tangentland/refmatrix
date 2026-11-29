---
gmd: "0.1"
id: task-H1.c1-red-notes
title: "task-H1.c1 RED notes: E lines, mutation table, traps"
tags: [red-notes, plan-32, h1, composition, task-H1.c]
metadata:
  node_type: report
  created: 2026-11-26
  author: red-h1c1 (ch-test-engineer)
---

# task-H1.c1 RED notes {#root}

rel: implements -> [[task-H1.c-composition-and-detection#ac-c1]]
rel: depends-on -> [[agent-brief-red-wave-1126#report]]

RED sha `9250a5c2` on `task-H1.c1-composition` (base `eb151bd7`, master plus H1.b `8c6e77da`).
Lane log `workflow/review-output/h1c1-red-9250a5c2.log` (lane-local): **56 failed, 140 passed,
1 skipped** (the skip is `test_installed_hooks_match_generated`, the existing clone-only skip).
Every new case fails. None fails on a fixture error. 101 `No such option: --roster` lines
show the reason for the exit-2 failures. Every test that existed before still passes in the
five files. {#summary}

## E-line table {#e-lines}

| test | AC | E line at RED | what makes it pass |
|---|---|---|---|
| `test_hooks_reproducible.py::test_check_classes[no-roster]` | AC-1 | `--check does not say, in one line, that no roster is recorded` | the one no-roster line. A no-roster project stays uncomposed: no overlay skill, no docker rule, no agent added, no D1 key in the flags file. |
| `test_composition.py::test_roster_and_choices[keeps, unknown-agent, unknown-pin, unknown-practice, not-json]` | AC-2 | `--apply --roster all exited 2` (`No such option: --roster`) | `--roster`. The three keys are kept or rewritten as D1 says. Each fault is refused, named, and nothing is written. |
| `…::test_detection[manifest … no-git]` (13 cases, `framework-without-base` added by L281 T11) | AC-3 | `the command exited 2` (`No such option: --roster`) | `stacks.py` detection, recorded in `stacks` and printed |
| `…::test_detection_failures[index-unreadable, git-held]` | AC-4 | `the command exited 2` | a failed or held `git ls-files` exits non-zero and writes nothing; `--check` exits 1 and names it; the knob is read (the call takes under 8 s) |
| `…::test_packs_follow_selection[manifest-removed, selected-not-installed, one-more-file, roster-limits-cells]` | AC-5 | `the command exited 2` | packs installed or removed as the selection says; both out-of-sync directions; no count comparison; cells only for rostered roles |
| `…::test_agent_render[each-source, no-skills, hand-edited-list]` | AC-6 | `the command exited 2` | the core plus one `skills:` line in D3's order; no line for a role with no skills; a hand-edited list is out of sync |
| `…::test_overlay_skill[renders-last, edited-without-apply, deleted]` | AC-7 | `the command exited 2` | `<role>-local` rendered from the overlay, placed last, kept in sync, and removed with the overlay |
| `test_hooks.py::test_core_preamble[13 roles]` | AC-7 | `` `.local.md` named 1 time(s); want none `` | the overlay sentence leaves every core |
| `test_hooks.py::test_core_preamble_fails_on_a_planted_input[6 plants]` | AC-7 | `the unplanted core is not clean` | the same template change; each plant then reports its one problem |
| `…::test_preload_budget[over-budget]` | AC-8 | `the refusal does not name guide-for-fixrole with 1632 B` | the budget sum; the refusal names each skill and its bytes |
| `…::test_preload_budget[cell-over-6000]` | AC-8 | `Usage: rmx install-hooks [OPTIONS]` | a cell over 6,000 B is refused; a cell of exactly 6,000 B is accepted |
| `…::test_preload_budget[long-body-printed]` | AC-8 (D5) | `the command exited 2` | a body over 10,000 B is printed |
| `test_repo_hooks_in_sync.py::test_every_rostered_agent_of_this_checkout_fits_the_preload_budget` | AC-8 | `this checkout does not compose at the real default` | `--roster all` composes a clone of this sha; every list is at most 50,000 B and preloads its overlay |
| `test_hooks_reproducible.py::test_check_classes[local-pack-name]` | AC-9 | `Usage: rmx install-hooks [OPTIONS]` | D6's refusal in a composed project; a local skill with any other name is listed |
| `test_install_commands_user_level.py::test_init_and_install_hooks_render_the_same` | AC-10 | `Usage: rmx install-hooks [OPTIONS]` | one engine: `rmx init` and `--apply --roster all` write the same bytes; `--no-agents` records an empty roster |

Most cases fail on their first `--roster` call, a precondition, before reaching their own
assertion. Two cases fail on the assertion itself: no-roster, and over-budget (the exit-2 run
satisfies "non-zero", then the naming assertion fails). In each case the cause is that the
feature is absent. {#e-lines-note}

## Mutation table {#mutations}

c1's `src/` does not exist yet, so M1 to M11 are a contract: each row names the test that
must kill the mutation once GREEN exists. O1 was run on the lane. A scratch branch,
`scratch-h1c1-mutations`, holds the simulated D4 cores at `94399d17` (`test_hooks.py`: exit 0)
and the mutant at `c3c49e6a`, where three tests fail. `__pycache__` was cleared afterwards.
{#mutations-lead}

| # | mutation | killing test |
|---|---|---|
| M1 | a project with no roster rendered as composed | `test_check_classes[no-roster]` |
| M2 | the project's lines dropped on a second `--apply` | `test_roster_and_choices[keeps]` |
| M3 | `MIN_FILES` 5 -> 4 | `test_detection[four-files]` |
| M4 | untracked files counted | `test_detection[untracked-ignored]` |
| M5 | a detection overriding `exclude` | `test_detection[exclude-over-detection]` |
| M6 | a failed `git` read as "no stack" | `test_detection_failures[index-unreadable]`, `[git-held]` |
| M7 | `--check` comparing the counts | `test_packs_follow_selection[one-more-file]` |
| M8 | an unselected pack left installed by `--apply` | `test_packs_follow_selection[manifest-removed]`, `test_detection[exclude-over-detection]` |
| M9 | the list order changed, `<role>-local` not last | `test_agent_render[each-source]`, `test_overlay_skill[renders-last]` |
| M10 | the budget sum skipped | `test_preload_budget[over-budget]` |
| M11 | a local pack-shaped name classed `local` | `test_check_classes[local-pack-name]` |
| O1 | the preamble guard allows one `.local.md` (`if total > 1`) | **run:** `test_core_preamble_fails_on_a_planted_input[local-md-at-end, -in-frontmatter, -in-preamble]` fail (lane `h1c1-mut-c3c49e6a.log`) |
| O2 | a framework detected from any tracked file that names its dependency | `test_detection[framework-without-dep]` (a README names `fixweb`) |
| O3 | vendored files counted | `test_detection[vendored]` |
| O4 | `detected` kept from the file, not rewritten | `test_roster_and_choices[keeps]` (`bogus-stack`) |
| O5 | a refused `--apply` writes the flags file first | `test_roster_and_choices[unknown-*]`, `test_detection_failures[*]` (tree diff) |
| O6 | no `.git` falls back to a directory walk | `test_detection[no-git]` |
| O7 | the cell limit compared with `>=` | `test_preload_budget[cell-over-6000]` (the 6,000 B cell is accepted) |
| O8 | the overlay skill kept after the overlay is deleted | `test_overlay_skill[deleted]` |
| O9 | the `ls-files` knob not read | `test_detection_failures[git-held]`: the refusal names `RMX_LS_FILES_TIMEOUT_S` and `0.5 s` (fix `6a15082e`; **run:** mutant `23ae0337` on green `6b9f7c05` + fix fails, "within 10 s", lane `h1c1-fix-O9-23ae0337.log`) |
| O10 | a pack selected but not installed is read as in sync | `test_packs_follow_selection[selected-not-installed]` |
| O11 | `requires` ignored (a framework selected on its dependency alone) | `test_detection[framework-without-base]` (L281 T11) |

No row is "none". The first `took < 8` form of O9's kill was an unlisted wall-clock bound (`test_wallclock_census`); `red-h1c1-fix` replaced it with the mechanism assertion. At `6a15082e` the RED files plus the nine repo guards: 56 failed (the RED set), 510 passed, no guard failed (`h1c1-redfix-6a15082e.log`); on green `6b9f7c05` + the fix (`6a55a740`) `test_detection_failures` and the census: 43 passed (`h1c1-fix-on-green-6a55a740.log`). {#mutations-none}

## Traps: contracts these tests fix that the spec leaves open {#traps}

Ruled by the lead in L281 (master `2a3387ea`). T1: a practice is known when
`templates/practices/<name>/` exists, with no special case for `tdd`. H1.c1 merges after
I1.c. T3: a bare name that is both an agent and a command selects both. T4: GREEN chooses.
T11: see below. T13: GREEN keeps `install_agents`/`install_commands` as thin callers. The
rest are accepted as pinned. {#traps-ruled}

- **T1 `tdd` before I1.c.** D1 records `practices: ["tdd"]` (`rmx init`, `--roster all`), but
  there is no `templates/practices/tdd/` until I1.c merges. AC-2 also refuses an unknown
  practice. The tests need `--apply --roster all` to exit 0 in a package with no `tdd` pack,
  and AC-10 needs `rmx init` to record `["tdd"]`. Ruling needed: is `tdd` known in c1 without
  a pack, or does c1 wait for I1.c? {#t1}
- **T2 Knob names.** `RMX_LS_FILES_TIMEOUT_S` and `RMX_PRELOAD_BUDGET_BYTES`, read from the
  child's environment. {#t2}
- **T3 `--roster <names>`.** The tests pass one comma-separated value that mixes agent and
  command names. `ch-bsd` is both an agent and a command, so a bare name is ambiguous; the
  tests avoid it. {#t3}
- **T4 Roster format.** The hand edit in AC-2 uses D1's dict form,
  `{"agents": [...], "commands": [...]}`. How `all` is recorded is left open. AC-10 requires
  the flags file to be byte-equal after `init` and after `install-hooks --roster all`.
  `--no-agents` may record `[]` or a dict of empty lists. {#t4}
- **T5 The vendored segment.** The tests use `vendor/`. {#t5}
- **T6 Wording needles:**
  - no-roster: exactly one `--check` line contains "roster".
  - empty project: "no tracked file".
  - outside a repo: "no .git" or "not a git".
  - vendored: a line with "vendor" and the count.
  - pins: a line with the stack and "include" or "exclude".
  - detection failure: "git" with "ls-files" or "detect".
  - hand-edited list: "out of sync" and "--apply".
  - D6: the exact phrase "add the stack to the template".
  - overlay skill: "edit the overlay" in its frontmatter.
  - long body: "10,000" or "compaction".
  - budget refusal: each skill's packaged byte count, as `1,632` or `1632`.

  {#t6}
- **T7 `skills:` format.** One flow-list line inside the frontmatter. The installed agent is
  its core byte for byte plus that line; where the line goes is free. A role with no skills is
  its core byte for byte (c3's stance will change this). {#t7}
- **T8 D6 scope.** D6 applies only in a composed project. The H1.b `pack-not-selected` G2 case
  still lists a local file at a pack path as `local` when there is no roster. {#t8}
- **T9 No-roster flags file.** A no-roster `--apply` writes no `roster`, `stacks` or
  `practices` key, so detection is not recorded without a roster. {#t9}
- **T10 Cell order.** Cells of selected stacks are sorted by stack name, so the base stack
  comes before its framework. {#t10}
- **T11 Detection record.** `by` contains the manifest basename, the extension or the
  dependency name. `files` is the count of tracked files with the stack's extension.
  **Ruled L281:** `requires` means the base stack is selected (detected or included); a
  framework whose base is neither is not selected and the run says so (a line naming
  `fixlang-web` with "not selected" or "requires"). Tested by `framework-without-base`. {#t11}
- **T12 Practice skills in c1.** D3's first source is read from
  `templates/practices/<name>/skills/` for the names in `practices`. The fixture practice has
  no `practice.md`; c3's RED adds one under D9. {#t12}
- **T13 The copy loop.** D3 removes the copy loop, but existing tests still call
  `init_agents.install_agents` and `install_commands`:
  `test_repo_hooks_in_sync.installed_template_drift` and `test_install_commands_user_level`.
  GREEN must keep or migrate them. {#t13}
- **T14 Composed `--check` exit code.** A composed project's `--check` exits 0 when the two
  user-level commands are not installed in the sandbox HOME. They stay printed until c2
  (AC-14). {#t14}
- **T15 AC-8 at the real default.** The test runs `--apply --force --roster all` on a shared
  clone of the sha. It needs this checkout's seven overlays to preload within 50,000 B, and
  D6 must not refuse anything in this checkout's `.claude/`. {#t15}
- **T16 AC-10 comparison.** It compares `.claude/**`, non-sample `.git/hooks/*` and
  `.refmatrix/CLAUDE.md`, with each project's path and its memory-dir slug replaced by one
  placeholder. `install-hooks` runs with all defaults (git, briefing, agent-env, search) to
  match `rmx init`. {#t16}

## Not tested {#untested}

- AC-6's last clause, I1.d's `test_preload_lists_match_skill_binds`: I1.d has not merged.
- D4: whether a skill hidden from the listing can still be preloaded (risk 1; undocumented).
- Risk 1's real run and the P11 spawn probe.
- D2: "another manifest is not read for dependencies, and the line says so".

{#untested-body}

## Fold RED (L332, bsd-h1c1 r1) {#fold-l332}

Base is green's `6299c231`, where I1.c is merged. The RED sha is `0a6c0819` on
`red-h1c1-fold`. The lane log is `h1c1-fold-red-0a6c0819.log` (group A, AC power,
`--timeout=900`): the five task files plus the nine repo guards give **31 failed, 554 passed,
1 skipped**. Every failure is one of the new or amended cases, and no guard failed.
At `4be1a434` the bsd-pass case left the fold (lead) and `test_detection[unmatched]` moves only a
count (green-h1c1's catch: a fifth `.yyq` crosses MIN_FILES). Log `h1c1-fold-red-4be1a434.log`,
`test_hooks.py`, `test_composition.py` and the nine guards: 29 failed (the RED set), 467 passed,
no guard failed. On green's `e9f0512d` plus that commit (`f2a725cd`), `test_detection` and
`test_hooks.py`: 100 passed (`h1c1-fold-on-green-f2a725cd.log`). {#fold-summary}

| case | finding | E line at `6299c231` |
|---|---|---|
| `test_hooks.py::test_core_preamble[13 roles]` | B1, amended AC-7 | `0 canonical overlay line(s); want exactly one: 'If your preloaded skills do not include ...'` |
| `test_core_preamble_fails_on_a_planted_input[8 plants]` (new plants: canonical-removed, canonical-twice) | B1 | `the unplanted core is not clean` |
| `test_composition.py::test_overlay_skill[uncomposed-init-force]` | B1 probe 1 | `the refreshed ch-bsd core does not point at its overlay` |
| `…::test_overlay_skill[composed-core-line]` | B1 | `the ch-test-engineer core lacks the canonical line` |
| `test_repo_hooks_in_sync.py::test_this_checkouts_agents_reach_their_overlays` | B1 probe 2 | `installed agents without the canonical overlay line (L332): ch-alignment.md …` |
| `test_hooks_reproducible.py::test_check_classes[sidecar-*@composed]` (3) | G1, G2 | pass at HEAD: HEAD is correct. These are the killing tests below. |
| `…::test_detection[unmatched]` | M1 | `assert None == ['.zzq']`: `unmatched` holds counts, `{'.zzq': 6}` |
| `…::test_detection[unmatched-python]` | M1 | `no line says the python pack has cells only` |
| `…::test_agent_render[unreadable-target]` | M2 | `an unreadable target is a traceback` |
| `…::test_roster_and_choices[scope-user]` | M3 | `--roster with --scope user was accepted` |
| `…::test_roster_and_choices[no-project-root]` | M4 | `--roster with no project root was accepted` (it wrote `<sandbox home>/.claude/settings.json`) |
| `…::test_agent_render[core-with-skills]` | M5 | `a core that already has `skills:` was rendered` |

{#fold-e-lines}

| mutant | where | killed by |
|---|---|---|
| bsd x1 (`06666676`, with tests: `a2e1c17e`) | composed `_remove_stale_sidecar` dropped | **run:** `sidecar-stale-removed@composed` (the uncomposed three survive). Log `h1c1-fold-mut-x1-a2e1c17e.log`: 1 failed, 5 passed. |
| bsd x2 (`d71283e3`, with tests: `e1a30a6c`) | composed `check_sidecar` leg dropped | **run:** `sidecar-drift@composed`, `sidecar-missing@composed`. Log `h1c1-fold-mut-x2-e1a30a6c.log`: 2 failed, 4 passed. |
| O1 (`e7b3bb4d`) | composed `--check` ignores the sidecar verdict | **run:** `sidecar-drift@composed`, `sidecar-missing@composed` (2 failed, 1 passed) |
| O2 (`e4c11dcd`) | the composed render drops the sidecar | **run:** all three `@composed` (3 failed). They die on the case's existence assertion (message `fixture: --apply wrote no sidecar`). |
| O3 (`8e1775a1`) | composed `--apply` reports a stale sidecar and never removes it | **run:** `sidecar-stale-removed@composed` (1 failed, 2 passed) |
| contract: the render strips the canonical line in a composed agent | B1 | `test_overlay_skill[composed-core-line]` |
| contract: `rmx init --force` composes an uncomposed project | B1 | `test_overlay_skill[uncomposed-init-force]` (no `roster`, no `ch-bsd-local`) |
| contract: `unmatched` keeps counts | M1 | `test_detection[unmatched]` (byte-equal flags across a commit) |
| contract: a target is read or written before the refusal | M2 | `test_agent_render[unreadable-target]` (settings.json is not rewritten) |
| contract: `--scope user` and `--roster` accepted | M3 | `test_roster_and_choices[scope-user]` |
| contract: the global fallback composes | M4 | `test_roster_and_choices[no-project-root]` (nothing under the sandbox `~/.claude`) |
| contract: `with_skills` appends a second key | M5 | `test_agent_render[core-with-skills]` |

`__pycache__` was cleared after the batch. The scratch branches `scratch-fold-mut-*` are
local only and must never be merged. {#fold-mutations}

**Traps for the lead (fold).** Accepted as the contract (lead, 2026-11-29). F1: one verbatim
line, because the 100-column limit is soft and this is Markdown. F2: at the rebase onto I1.d,
the bsd-pass fallback may wrap but must occur exactly once (I1.d's sentence with the
fallback).
- **F1 One line.** The canonical overlay line must be ONE line, verbatim. It cannot wrap,
  even though `ch-performance-tuner`'s line is about 125 columns.
- **F2 The bsd-pass fallback** moved to H1.c1's rebase onto I1.d (lead, L332 scope): the
  sentence is I1.d's and is not on `6299c231`.
- **F3 Unmatched format.** `unmatched` is pinned as a sorted list of extensions. A dict with
  non-count values would fail the test.
- **F4 Cells-only wording.** The cells-only line must carry `.py`, `python` and
  `cells only` on one line.
- **F5 M2's write order.** M2's "nothing written" is observed through `settings.json`, which
  is deleted before the second `--apply`. A refusal must come before the settings leg.
- **F6 M4's refusal** must name `--roster`. It is observed with `HOME` and `RMX_HOME` set to
  sandbox paths and `REFMATRIX_ROOT` unset.
- **F7 M5's refusal** must name `fixrole` and `skills` on one line.

{#fold-traps}

## Fold cases for L334 (bsd-h1c1 confirm) {#fold-l334}

The base is green's `caf94e7c`. The RED sha is `2d40d798` on `red-h1c1-fold2`. The lane log is
`h1c1-fold2-red-2d40d798.log` (group A, AC power, `--timeout=900`), run on `test_composition.py`
plus the nine repo guards: **4 failed, 410 passed**. The 4 failures are the new cases; no guard
failed. The bsd-pass case still waits for the I1.d rebase. {#l334-summary}

| case | finding | E line at `caf94e7c` | killing contract (the GREEN mutation it must fail) |
|---|---|---|---|
| `test_agent_render[unreadable-target-uncomposed-init]` | c-S1 (sandbox G) | `rmx init wrote ['.claude/settings.json', '.git/hooks/post-commit'] before refusing the unreadable agent` (while it printed "nothing was written") | the agents' preflight runs after `install()` |
| `test_agent_render[read-only-edited-composed]` | c-M1 | `a read-only edited agent the writer skips refused --apply` (`cannot write it (not writable)`) | writability checked where the writer skips; with `--force`, the read-only refusal dropped |
| `test_agent_render[read-only-edited-uncomposed]` | c-M1, uncomposed path | `a read-only edited skill the writer skips refused --apply` | the same check on the uncomposed path |
| `test_roster_and_choices[init-at-home]` | c-M2 | `the refusal does not name `rmx init` and `--scope user`` (it says `--roster: … is not a project`) | the home refusal names `--roster` |

{#l334-e-lines}

Traps:
- **G1 Wording.** The c-M2 refusal must contain the literal strings `rmx init` and
  `--scope user`, and must not contain `--roster`.
- **G2 c-M1 skip lines.** Each skip line names the file and `--force`. The `--force` refusal
  names the file with `cannot write`.
- **G3 The c-S1 project** is uncomposed: it was made by `install-hooks --apply` with no roster
  and git hooks on, then a first `rmx init` was run, all under a sandbox HOME.

{#l334-traps}

## The bsd-pass case at the I1.d rebase (L332 F2) {#bsd-pass-f2}

The test commits are `4cda6eaf` and `c9a4c98c` on `red-h1c1-bsdpass`, off green's `4236be68`.
They change `tests/test_hooks.py` only. In the ch-bsd core, `bsd-pass/SKILL.md` must be named
exactly once (counted as occurrences in the text, which is stricter than counting lines), and
the fallback "if it is not preloaded, Read `.claude/skills/bsd-pass/SKILL.md` first" must
appear. The fallback is matched with whitespace collapsed, so it may wrap. There are three new
plants on the ch-bsd core: `bsd-pass-twice` (two names), `bsd-pass-removed` (none), and
`bsd-pass-fallback-reworded` (the path named once, the fallback's words gone). {#f2-case}

| run | sha | result |
|---|---|---|
| RED: green `4236be68` + master `8af36fb0` (I1.d), a scratch merge, + the tests | `f9596fc0` | `test_hooks.py` + nine guards: 4 failed, 456 passed. `test_core_preamble[ch-bsd]`: `the ch-bsd core lacks the bsd-pass fallback`. The three plants: `the unplanted core is not clean`. No guard failed. Log `h1c1-bsdpass-red-f9596fc0.log`. |
| simulated GREEN fold (the path once, fallback folded into I1.d's sentence) | `e49b423f` | 90 passed (`h1c1-bsdpass-folded-e49b423f.log`) |
| mutant A: `n != 1` -> `n < 1` (two sentences accepted) | `f3022de4` | killed by `[bsd-pass-twice]` |
| mutant B: fallback not required | `66ceedab` | killed by `[bsd-pass-fallback-reworded]`. It survived (89 passed, `h1c1-bsdpass-mutB-68860192.log`) before that plant was added, which is why `c9a4c98c` exists. |

The scratch branches `scratch-h1c1-on-i1d`, `scratch-bsdpass-*` are local only and must never
be merged. `__pycache__` was cleared afterwards. {#f2-runs}

## L336: the preload guard on a composed tree {#l336}

The RED sha is `549d57d7` on `red-h1c1-l336`, off green's `aaf5f7b6`. It changes tests only:
`tests/test_instruction_units.py` and `agent_files(claude=)` in
`tests/instruction_units_support.py`. AC-11's check is now `preload_problems(tree)`, which
collects every mismatch. A skill whose frontmatter carries `compose.OVERLAY_KEY` (the
constant is imported) leaves the bind equality. Instead, exactly one agent must list it, the
one named by its `.local.md`, and that file must exist. A hand-written `<role>-local` stays
in the bind equality. `test_preload_lists_match_skill_binds[checkout, composed]` runs the
check on this checkout and on a `--roster all` copy composed by the dev `rmx`. Three plants
must fail: `overlay-listed-twice`, `overlay-local-md-missing` and
`hand-written-local-unbound`. {#l336-change}

| run | result |
|---|---|
| unamended test on a sandbox composed copy of `aaf5f7b6` (`/private/tmp/claude-501/l336/co`, composed with the clone's src, throwaway HOME, `RMX_HUB_MODELS=0`) | 1 failed: E `` `ch-architect-local`: its SubagentStart binds name [], the agent files listing it are ['ch-architect'] ``. The unamended test stops at the first mismatch; its comparison run to the end lists all 7 `<role>-local` skills (`l336-unamended-on-composed-aaf5f7b6-all.log`) |
| amended test on the same composed copy | 1 passed (`l336-amended-on-composed-aaf5f7b6.log`) |
| lane, group A: `test_instruction_units.py` + nine guards at `549d57d7` (both trees and the three plants) | 696 passed (`l336-red-549d57d7.log`) |
| mutant a, `-local` suffix treated as an overlay (`e92c5d23`) | killed by `[hand-written-local-unbound]` |
| mutant b, the one-agent check dropped (`ab95a1cc`) | killed by `[overlay-listed-twice]` |
| mutant c, the `.local.md` exists check dropped (`4dce8ad4`) | killed by `[overlay-local-md-missing]` |

Each mutant run is 1 failed, 4 passed: the two tree cases and the other two plants. The
scratch branches `scratch-l336-*` are local only. {#l336-runs}

## L336 item 2: the overlay cases after I1.d {#l336-item2}

The test change is `744c37e4` on `red-h1c1-l336`. `test_overlay_skill[renders-last]` and
`[deleted]` no longer retype ch-test-engineer's list. `expected_preloads(role, cells,
overlay=)` derives it from D3's order (practice, template, cell, local, overlay) and I1.d's
spec table. It reads `test_instruction_units._SKILLS` and `_PRACTICE_SKILLS`. A sandbox
project has no `L`-layer skill. The derived list is `[dispatch-red-green, mutation-loop,
self-audit, ch-test-engineer-fixlang, ch-test-engineer-local]`. A new case,
`[planted-wrong-order]`, writes the derived list with the overlay first. It asserts that this
list is not the expected one, and that `--check` exits 1 naming the agent file and `--apply`.
{#item2-change}

| run | result |
|---|---|
| stale E line at `aaf5f7b6` (lead, green's `h1c1-i1d-verify-aaf5f7b6-1`) | `['dispatch-red-green', 'mutation-loop', 'self-audit', 'ch-test-engineer-fixlang', 'ch-test-engineer-local'] == ['ch-test-engineer-fixlang', 'ch-test-engineer-local']` |
| lane, group A: `test_composition.py` + nine guards at `744c37e4` | 415 passed (`l336b-744c37e4.log`) |
| src mutant `713d6a65`: template skills before practice skills | `[renders-last]` and `[deleted]` fail. E: `(['self-audit', 'dispatch-red-green', 'mutation-loop', …], ['dispatch-red-green', 'mutation-loop', 'self-audit', …])`. 2 failed, 1 passed (`l336b-mut-order-713d6a65.log`) |

{#item2-runs}
