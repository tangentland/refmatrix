---
gmd: "0.1"
id: impl-task-H1.c3-practice
title: "H1.c3: practice packs (D9-D14), bug-408 folded, bug-400 by B2's test; the one-path build with the early look's ACs"
tags: [implementation-summary, plan-32, h1, practice, compose, install-hooks, bug-408]
metadata:
  node_type: implementation-summary
  created: 2026-11-30
  author: build-h1c3 (ch-builder)
---

# H1.c3: practice packs {#root}

rel: implements -> [[task-H1.c-composition-and-detection#c3]]
rel: implements -> [[task-H1.c-composition-and-detection#early-look-c3]]
rel: derives-from -> [[agent-brief-build-h1c3]]
rel: depends-on -> [[impl-task-H1.c2-replace-safely]]

One path (L355), with L369's early look. The clone is `refmatrix-h1c3` and the branch is
`task-H1.c3-practice`. It merges master `4027565a` (as `9592027d`) and fix-0900-b2 `e1e876a1`
(as `b14fccd5`): c3 builds bug-408 and AC-38 on B2's git-hook table.

Test-first commits:

- `cdd387e9`, `27029caa`, `da17caa4`: the step-3 stop.
- `11e1d0bc`, `ad931abc`: the early look's ACs.

Change commits:

- `571ecb62`: the change.
- `ea39af16`: this checkout's generated copies.
- `a300e13e`, `a7a6f4b7`, `e00cbeeb`: fixes found by the GREEN runs.

AC-39 to AC-41, which the lead added after bsd-0900's confirm on B2 (bug-413 to bug-415), came
after master `6fbe2b6f` was merged in (`ccc76fbf`):

- test first: `f984c555` (AC-39, AC-41, the AC-40 ratchet), `9be9137d` (the `_PREFLIGHTED`
  read check);
- `24f81714`: AC-41's fix;
- `fec42525`: AC-40's table, with its derived test (which is the first test for its
  `overlay-local-edit` class);
- `4478c691`: the `overlay-local-edit` line;
- `31d12b90`: the bug rows.

Master `1dabe2f6` was then merged in as `e4b9b958`. It holds fix-0900's merge `fbc1ad46`,
which brings bug-416's guard fix `110315d0`. The conflicts were resolved row by row:

- `workflow/bug_registry.md`: this branch's bug-408 and bug-413 to bug-415, master's other rows
  (no row changed on both sides);
- `tests/test_hook_wiring.py`: master's continuation of
  `test_agent_ledger_failures_are_counted` first, then this branch's section.

After that merge:

- `42b85671` and `33560591`: AC-29's option-off case. fix-0900's B1 renders the SessionStart
  report entry beside every counted producer, with the option off as well, so that project is
  announced.

29.5 merged (`d9a48a37`, `cli.py` became the `cli/` package), and master was merged in as
`df3110f4`. Then [[#wiring-after-295]] was built:

- `452a0fc4`, `f1b59064`: tests first. The strict xfails are removed; the ratchet names `cli/`
  by member; the home kind of the derived test is added. `f1b59064` fixes a test fault: the
  text case's exception exited 1, a fault the strict xfail had hidden.
- `8ecc9666`: the change, in `cli/admin_cmds.py` and `cli/ingest_cmds.py`.
- `aaf4397d`, `ab8016f8`: the 6th sighting. `ad22f1e5`'s `--apply` was a wrong first fix and
  is undone.

{#lead}

## What changed {#changed}

- **`src/refmatrix/practices.py` (new).** It holds:
  - the slot contract (D9);
  - the selection of packaged and local packs (D10, `selection_problems`);
  - the stance, through `with_stance` for agents and `claude_md` for `CLAUDE.md`'s region (D11);
  - `resolve`, which checks each active pack, applies the project's `rel: supersedes` and
    `rel: amends` by kind, and fills `{{param}}` from the selected stacks' `supplies:`
    (D12, D13);
  - the D14 lines, all printed through `PRACTICE_LINES`;
  - `practice_lines(root, raw)`, the SessionStart line;
  - `announced(hooks)`, which judges "not announced" on the rendered hook block (S2).

  Two rules shape the uncomposed project:

  - It has every packaged pack active, as I1.c left it.
  - Its `CLAUDE.md` is never touched (S1).
  - The two-packs-in-one-slot rule judges a selection only, so it does not apply there.

- **`instructions`.**
  - `needs` joins the unit keys.
  - `PRACTICE_EDGE_RE` reads a unit's edge.
  - `_validate_amendment` holds a deny's amendment to `unless`, `match`, `who`, `where` and
    `when` (an `event` or a `tool` is refused as "use supersedes"; a `prefilter` or a `mode` is
    refused by name). A text amendment carries no bind. A check's amendment carries `run`.
  - `load_layers(practices=, stacks=)` loads local packs and calls `practices.resolve`.
  - The compiled file records `practices: [{name, source}]` in both kinds.
  - A check's `exception` reaches the compiled entry.
  - `practice_lines` is the entry point for `rules_fire`.
- **`checks`.** An exception test that exits 0 skips its check (outcome `skipped`, the reason
  naming the amendment). The skip is counted in `Report`/`as_dict` and printed by
  `format_report`. An exception that exits non-zero, cannot start, or times out never skips.
- **`compose`.**
  - `load` takes local pack names, refuses a local pack named like a packaged one, and selects
    tdd by default only where the release ships it.
  - `render` passes the selection and the stacks' `supplies:` to the loader, puts the stance at
    each rostered agent's marker, and renders `CLAUDE.md` as kind `claude-md`.
  - `decide` rewrites the `claude-md` region. Inserting the pair goes through `_forced`, so the
    file is backed up first.
  - `check` compares the region only, prints the D14 lines and returns the compiled bytes.
  - `remove_orphans` is B2's.
  - AC-41 (bug-415): `_PREFLIGHTED` maps each target to the force a preflight checked it
    under. A forced preflight covers both forces, since `decide` writes a superset under
    `--force`. `_preflighted(target, force)` is the one check that `place` and
    `remove_orphans` make. Before this, a target or an orphan that a preflight without
    `--force` skipped was writable by a later forced call in the same process, with no
    writability check and no backup first.
  - AC-40 (bug-414): `INSTALL_LINES` holds every install-hooks / `rmx init` line that names a
    route: 21 classes, each a template plus the project kinds it prints in.
    - `install_line` prints them.
    - `USER_ROUTES` holds the user-level routes.
    - `class_lines`, `user_level_lines` and `check` print only through the table.
    - The same bytes as before, except one new class, `overlay-local-edit`. A hand-written
      file at an overlay skill's path printed "edit the overlay, then run
      `rmx install-hooks --apply`", but `--apply` keeps it (D8). The new class routes
      `--apply --force`. This is the PATTERN's 5th sighting.
- **`hooks`.**
  - `compiled_of` and `wants_commit_msg` decide the commit-msg hook at `install` and at both
    `--check` legs (bug-408).
  - AC-40: `install`, `install_composition`, `check`, `_check_agents_and_commands`,
    `_check_artifacts` and `check_sidecar` print their routed lines through
    `compose.install_line`.
  - The practice lines print in both kinds.
  - `--apply` and `--check` print not-announced, judged on the rendered block.
- **The tdd pack.**
  - `practice.md` 1.1.0 has D9's slot map (AC-31) and one anchor per unit (M6).
  - `stance.md` 1.1.0 (516 B) teaches RED and GREEN in separate hands, as Q144 ruled
    (L376, L377, L379; AC-30, `c0e34de0`). 1.0.0, a neutral test-first text, was never
    released.
  - The VERSIONS rows were appended by `scripts/template-versions.py`.
- **This checkout.** The clone's dev code (`compose.write_files`, throwaway HOME) re-rendered:
  - every agent, with the stance;
  - the compiled file, with the practices record;
  - `CLAUDE.md`'s `#practice-stance` region. I placed the pair by hand.

{#changed-body}

## The ACs and their seen-failing E lines {#acs}

| AC | test | seen failing (log, E line) |
|---|---|---|
| 16 | `test_instruction_units.py::test_apply_refuses[practice-*]` | A `cdd387e9`: `stderr names none of [.../.claude/practices/fixp/practice.md]`. At base a local pack is unknown, so this cannot be told from "contract unenforced"; AC-32's packaged cases can (below) |
| 17 | `test_composition.py::test_practice_selection[fixture,none,local]` | B `cdd387e9`: `the compiled file does not record the active pack and its source: None`; `--apply with practices ['fixp'] exited 1` |
| 18 | `test_composition.py::test_stance[pair,no-pair,no-file,agent-edited,claude-md-edited]` | B `cdd387e9`: `.claude/agents/fixrole.md does not hold the stance at its marker: []` |
| 19 | `test_instruction_units.py::test_practice_amendments[*]` | C `27029caa` / D `da17caa4`: `M20: the superseded fixp-deny is still compiled`; `--apply refused amended-deny` (`bind[0] needs an event`); `stderr does not name the rule (event / tool / fire / no-such-unit / practice-tdd)`; `--apply accepted refused-supersede-other-kind` |
| 20 | `[check-exception]` (JSON) and `[check-exception-text]` (strict xfail, 29.5) | C: `the exception exited 0, yet the run failed` |
| 21 | `test_practice_parameters[*]` | C: `--apply refused a unit with needs:` (`unknown key: needs`) |
| 22, 29 | `test_hook_wiring.py::test_practice_none_line[*]`; `test_instruction_units.py::test_practice_lines[*]` | red2-B `11e1d0bc`: option-off `--apply and --check do not both say not announced`; red2-A: `AttributeError: ... no attribute 'practice_lines'`. startup, resume and pretooluse-only are strict xfails until 29.5 (amendment 2). After fix-0900's B1 (`fbc1ad46`) option-off is announced. It joined them at `42b85671`: the case asserts AC-29's invariant (the line iff neither command says "not announced"). `no-claude` holds the not-announced class (`h1c3-none-33560591`: 6 passed, 4 xfailed) |
| 23, 24 | `test_hooks_reproducible.py::test_commit_msg_rendered_in_every_kind[*]`; B2's `[composed-missing]` with no xfail | red2-A: `bug-408: --apply --instructions wrote no commit-msg hook in a composed-empty project ...` (both composed kinds, both cases) |
| 25 | `test_commit_msg_one_rule[source, plant-composed-leg-no-input]` | red2-A: `a git-hook leg decides commit-msg on no compiled bytes: ['line 979: ...', 'line 1594: _check_git_hooks with no commit_msg', ...]` |
| 27 | B2's `test_every_git_hook_hint_works[*-missing]` (my duplicate cases dropped) | `b2-red-507129da`: `bug-400: the missing line names ... --force` |
| 28 | `test_stance[uncomposed-*]` | red2-B: `the uncomposed compiled file does not record its packs as packaged: None` |
| 31 | `test_practice_tdd_names_its_slots` | red2-A: `practice.md's slot map is not D9's: None` |
| 32 | `test_apply_refuses[practice-packaged-*]`; `test_practice_packs_hold_their_contract[packaged, plant-*]` | red2-A: `--apply accepted a bad unit (practice-packaged-slot-missing)`; `a packaged pack breaks the slot contract: ['tdd: practice.md has no practice.slots map']` |
| 33 | `[check-exception-not-taken]` (FIXP-CHECK-TEXT, no skip line, the exception never a check of its own) | passes at base (control) |
| 34 | `[refused-prefilter, -mode, -text-over-size, -not-practice, amend-fixture-fails]` | red2-A: `stderr does not name the rule (prefilter / mode / size / practice)`; `--apply refused amend-fixture-fails` |
| 35 | `test_practice_selection[fixture]` empty-slot lines | red2-B (the compiled record fails first in that case) |
| 36 | `test_practice_parameters` through `u.fire_dispatch` and the sidecar | red2-A (`unknown key: needs`) |
| 37 | `test_stance[backup-fails]`; `_project_files` adds `CLAUDE.md` | red2-B: `a failed backup was ignored` |
| 38 | `test_composition.py::test_every_practice_hint_works[kind-cls]`; `test_practice_hint_guard[*]` | red2-B: `the stance-missing-file plant did not print one stance-missing-file line` |
| M1, M3 | `[practice-stance-multibyte]`, `test_stance[to-none]` | red2-A, red2-B |
| 39 | `test_hooks_reproducible.py::test_every_install_writer_is_preflighted[unpreflighted-orphan]` | passes at head (the check exists); on mutant `2cb81ea4` (side branch `task-H1.c3-practice-mut39`, never merged; `remove_orphans`' check deleted): `Failed: DID NOT RAISE <class 'refmatrix.compose.WriteOutsidePreflight'>` (`h1c3-mut39-2cb81ea4`) |
| 40 | `test_hooks_reproducible.py::test_hint_census_ratchet[ratchet, plant-new, plant-gone, plant-table-gone]`; `test_composition.py::test_every_install_hint_works[kind-cls]`, `::test_install_hint_guard[*]` | `h1c3-red3-f984c555`: `hint-printing functions outside a class table (...): compose.py:_user_route, compose.py:check, compose.py:class_lines, hooks.py:_check_agents_and_commands, hooks.py:_check_artifacts, hooks.py:check, ...`; `h1c3-ac40-fec42525`: `the overlay-local-edit plant did not print one overlay-local-edit line about .claude/skills/ch-test-engineer-local/SKILL.md (composed)` (the line was `out of sync ...: not the render of ... (edit the overlay, then run rmx install-hooks --apply)`). The other 22 derived cases passed at once: those routes already worked |
| 22, 29 (wired) | `test_practice_none_line[startup, resume, pretooluse-only, option-off]` and `test_practice_amendments[check-exception-text]`, no xfail | `h1c3-red295-452a0fc4`: `D14: want one practice: none line on startup: ''` (four cases); `h1c3-red295b-f1b59064`: `AC-20: the skipped fixp-check is not printed: rmx rules check: 2 check(s) for commit passed` |
| 40 (init) | `test_every_install_hint_works[home-init-at-home]`; the ratchet without `cli/ingest_cmds.py:init` | `h1c3-red295-452a0fc4`: `hint-printing functions outside a class table (...): cli/ingest_cmds.py:init`; `h1c3-c295-8ecc9666`: `` `rmx install-hooks --scope user`, which the init-at-home line names, installed no user-level hook `` (the 6th sighting; `h1c3-c295-ab8016f8`: 32 passed) |
| 26 | none: ruled (Q144 = L376) | bug-407 closes `ruled L376`: the packaged tdd practice keeps its split, and this repo runs it unchanged (no packaged change, no local supersede) |
| 30 | `test_repo_hooks_in_sync.py::test_the_tdd_stance_teaches_the_split_and_this_checkout_carries_it` | `h1c3-ac30-e18fdc27`: `AC-30 (L376, L377, L379): the tdd stance does not teach the split; missing ['separate hands', 'never makes them pass', 'part of the spec', 'approved with it', 'without a ruling']` |
| 41 | `[force-orphan]`, `[force-target]`, `[preflighted-read]` (planted: `[preflighted-read-plant]`) | `h1c3-red3-f984c555`: `Failed: DID NOT RAISE <class 'refmatrix.compose.WriteOutsidePreflight'>` (both); `h1c3-red4-9be9137d`: `_PREFLIGHTED read outside compose._preflighted ...: place:1207, remove_orphans:1293` |

Logs `h1c3-red2-11e1d0bc-A` (47 failed, 57 passed) and `-B` (18 failed, 56 passed, 3 xfailed)
are in the clone's `workflow/review-output/`. AC-26 and AC-30 waited on Q144 (rows below).
{#acs-body}

## Verify {#verify}

The verify set: the H1.c files, the 41 test files importing `hooks`, `compose`,
`instructions`, `checks` or `practices` (directly or through `instruction_units_support`), the
nine repo guards, and `test_template_versions`. It ran on `e00cbeeb`.

| log | tally |
|---|---|
| `h1c3-verify-e00cbeeb-A` (mini: test_hooks_reproducible, test_instruction_units, test_composition, test_hooks) | 771 passed, 1 xfailed |
| `h1c3-verify-e00cbeeb-B` (local: the other importers and the guards) | 1 failed, 1493 passed, 1 skipped, 4 xfailed, 1 xpassed |
| `h1c3-verify-5779fff2-repo` (test_repo_hooks_in_sync.py) | 26 passed, 1 skipped |

- **The one failure:** `test_this_checkout_is_composed_and_current`, with
  `installed copies without their stamp: CLAUDE.md`. `CLAUDE.md` is the project's own file and
  only its region is generated, so the test now exempts kind `claude-md`. Fixed at `5779fff2`
  and re-run (third row).
- **The xfails:**
  - the strict cases of [[#wiring-after-295]] (five at `31d12b90`; option-off makes six
    after the `e4b9b958` merge);
  - the earlier strict xfail in test_instruction_checks (bug-399);
  - the xpass is an earlier non-strict one.
- **The master merges:**
  - `9808e780` merged master `1ff29294`, which holds fix-0900-b2's merge. Its two test hunks
    resolved to this branch's side (AC-24 removes the bug-408 xfail).
  - From `e00cbeeb` to `9808e780` there is no `src/` or `tests/` change.
- **GMD lint:** `./scripts/lint-gmd.sh`, 0 errors, 0 warnings.

**The final verify set**, after AC-39..41, 29.5's wiring and Q144. It ran at `0395e106`
(master `affc5a1a` merged in):

- shard A: the 7 H1.c files;
- shard B: 79 files, the importers of compose, hooks, instructions, checks and practices, the
  tests of `rules fire`, `rules check` and `init`, and the repo guards (the nine,
  `test_plan7_10_remedy_r4`, and 29.5's import-layering, module-size and split-module censuses
  among them).

| log | tally |
|---|---|
| `h1c3-verify-0395e106-A` (mini) | 1 failed, 928 passed, 1 skipped |
| `h1c3-verify-0395e106-B` (local) | 1 failed, 2114 passed, 1 xfailed, 1 xpassed |
| `h1c3-verify-5e248e9e-iu` (mini, `test_instruction_units.py` after master `4d9550a7` merged) | 452 passed |

- **A's failure** is `test_brief_checklist_names_effort_by_role[None]`: `the agent table does
  not give ch-builder ('xhigh', 'high')`. It is the L379 agent-table guard, which master fixed
  at `7034d489`. Merged in as `5e248e9e`, the file is green (third row).
- **B's failure** is `test_lint_gmd_memdir_fallback`, which is bug-297 (b). It has the same E
  line at master `d9a48a37` on the same lane (`h1c3-memdir-at-master-d9a48a37`).

{#verify-body}

## Install note {#install-note}

bug-408 turns on I1.e's commit-time checks in every composed project where the instructions
option is on and a check is compiled. This repo is such a project (`roster: all`,
`instructions` on).

- After this merges, `rmx install-hooks --check` in the dev tree fails with
  `missing .git/hooks/commit-msg` until an `--apply` writes the hook.
- Once written, the hook runs the compiled checks, by event:
  - commit: `fixed-is-reachable`, `gmd-lint`, `impressions-cap`, `no-local-mcp`,
    `question-cell`, `pop-in-commit`, `registry-row`;
  - merge: `seen-failing`;
  - release: `open-findings`.
- Process v2 retired `handoff-ac`, `never-red` and `self-audit-section`
  ([[process-v2#changes]] item 1): they are removed from the package (`process-v2-texts`), so
  this install does not turn them on. Before that branch merges, a compile still lists them;
  the lead installs only after it.
- The lead announces this to the user before that install. That is I1.e D3's approved
  behaviour.

{#install-note-body}

## Wiring after 29.5 {#wiring-after-295}

Amendment 2, ruling (d): two cli.py-only additions waited for 29.5's move of cli.py into its
package, each case that needed them a strict xfail naming the amendment. **Built after 29.5's
merge** (master `d9a48a37`, merged as `df3110f4`) in `cli/admin_cmds.py`, the member that owns
`rules`, with no xfail left:

- `rules_fire` adds `practice_lines` after the failure report. An envelope or a table it cannot
  read is a counted problem.
- `rules_check`'s text report lists the verb's `skipped`, and `Report.as_dict`'s skipped
  entries now carry `on`.
- AC-40's `cli/ingest_cmds.py` `init` prints its at-home refusal through
  `INSTALL_LINES["init-at-home"]`. The busy refusal names the command it refuses, without
  backticks: it has no route. `cli/admin_cmds.py` `install_hooks` stays on the ratchet's list:
  its hints are click help texts.

What was planned:

1. **`rules_fire`'s SessionStart branch.** It needs
   `lines += instructions.practice_lines(root, raw)` after the failure report. Strict xfails:
   `test_practice_none_line[startup, resume, pretooluse-only, option-off]`. option-off joined
   them at `42b85671`: since fix-0900's B1 (`fbc1ad46`) the report entry renders with the
   option off too, so that project is announced and its line waits for this wiring as well.
2. **`rules_check`'s text report.** It rebuilds a `checks.Report` from the verb's `failed` and
   `passed` only, so a skipped check (D12's exception) is missing from the text report. It
   needs about 2 lines: `+ [checks.Result(id=s["id"], ..., outcome=checks.SKIPPED,
   why=s["why"]) for s in res.get("skipped", [])]`. The verb and `--json` already carry it.
   Strict xfail: `test_practice_amendments[check-exception-text]`.
3. **AC-40's two cli functions.** `init` and `install_hooks` stay in the census ratchet's
   `_UNTABLED_HINTS`, under the module name `cli.py`. Their hint literals are:
   - init's ClickException refusals (a busy daemon; the home directory, naming
     `rmx install-hooks --scope user`);
   - install-hooks' click help texts.

   After 29.5, the refusals' route gets a table and a followed case, and the allowlist names
   the `cli/` member. 29.5's move fails the ratchet's "gone" direction for every `cli.py:*`
   entry, so the list must be renamed in the same merge.

{#wiring-after-295-body}

## Self-audit {#self-audit}

```text
1 real:     throwaway project, the clone's dev rmx, throwaway HOME (scratchpad c3smoke/):
            - AC-40 (c3smoke/f): a hand-written ch-test-engineer-local skill. --check printed
              the overlay-local-edit line; plain --apply printed "skip ... (not the generated
              overlay skill ...)" and kept "mine". That is the route the old line named.
            - roster all: --apply inserted the stance under CLAUDE.md's first heading, backed up
              to rmxhome/backups/instructions/.../CLAUDE.md; --check rc 0 with
              "practice  tdd (packaged: ...)" and "slot test-authoring empty".
            - practices []: the region emptied; "practice: none ..." and "not announced" from
              --apply and --check; the tdd skills removed as orphans.
            - a local pack whose stance holds a heading: --apply rc 1,
              ".claude/practices/mine/stance.md: stance holds a heading ..."; fixed, rc 0, the
              stance in ch-builder.md and CLAUDE.md.
2 wiring:   every AC enters through `rmx install-hooks --apply/--check`, `rmx init`,
            `rmx rules check` (--json now) or the generated dispatcher (`u.fire_dispatch`,
            AC-19, AC-36). practice_lines is unit-tested until rules_fire calls it (29.5).
3 census:   the commit-msg rule: install (compiled_of), the uncomposed and the composed --check
            legs, the two refusal legs (commit_msg=False: nothing rendered); guarded by
            test_commit_msg_one_rule. AC-41: the readers of _PREFLIGHTED were place and
            remove_orphans (AST, census case preflighted-read); both now ask _preflighted,
            and the sibling (a skipped target, not only an orphan) is fixed by it. AC-40: the
            scan of src/refmatrix/ found 115 hint scopes. 2 were tables, and the 9 that the
            PATTERN names next are now INSTALL_LINES / USER_ROUTES. After 29.5's move, cli/'s
            init joined them: 103 of 107 are listed, and cli/admin_cmds.py install_hooks is
            click help text. D14's wiring: rules_fire is the one SessionStart reader of
            practice_lines (grep: instructions.practice_lines has one caller). The c3 lines naming `rmx`: CLAUDE.md missing / no pair /
            differs, all in PRACTICE_LINES; guarded by test_practice_hint_guard. Loader
            callers: compose.render (composed) and hooks._check_artifacts /
            render_artifacts (uncomposed), both through load_layers.
4 bound:    no daemon, no retry. New subprocesses: the check exception (one sh -c bounded by
            the check's own limit), and `run_fixtures` of the merged deny (fixtures' bounded
            git). Worst case per check: two runs of RMX_CHECK_TIMEOUT_S.
5 busy:     nothing here calls the daemon or the hub; busy or down changes nothing.
6 guard:    two-packs rule on a selection: test_apply_refuses[practice-two-fill-one-slot];
            the merged deny must still fire: [refused-no-packaged-fire]; claude-md insert
            backs up first: test_stance[no-pair], [backup-fails].
7 loud:     forced a bad stance (rc 1, the file and the rule on stderr); a failed CLAUDE.md
            backup -> rc 1, "a backup failed, so nothing was replaced" (test_stance[backup-fails]).
            An unreadable CLAUDE.md is a named refusal in compose.render; a compiled file that
            cannot be read raises ValueError in practice_lines (counted by the dispatcher
            wrapper once wired).
8 handoff:  AC-26, AC-30: Q144 answered (L376), built. The two cli.py lines: built after 29.5
            (#wiring-after-295), no xfail left. Local pack SKILLS are compiled but not installed into
            .claude/skills/ -> not built, open (#open).
9 measure:  "11 checks turned on" counted from this checkout's compiled file (kind check);
            false would read a different set at the dev tree's --apply.
10 power:   [[#acs]] lists each new test's E line at its test-first sha; the guards plant
            must-fail cases (plant-composed-leg-no-input, plant-bypass,
            plant-class-without-plant, plant-slot-missing / unit-in-no-slot / no-anchor;
            AC-39..41: plant-new, plant-gone, plant-table-gone, preflighted-read-plant,
            plant-unfollowed-route; AC-39's case on mutant 2cb81ea4).
            Mutations M16-M24 were not run as a loop (L355's one path).
```

{#self-audit-body}

## Open items {#open}

- **bug-297 (b) on the lanes.** `tests/test_lint_gmd_memdir_fallback.py::test_an_empty_own_slug_memory_dir_falls_back_through_the_real_script`
  fails in `h1c3-verify-400caa57-B` with the same E line as at master `d9a48a37` on the same
  lane (`h1c3-memdir-at-master-d9a48a37`: `in-scope GMD errors: ... [dangling-doc]` on memory
  ids). The lane user has no memory dir, and this `devtree` test needs one.
- **Local pack skills.** A local pack's `skills/<id>/SKILL.md` units compile, but they are not
  copied into `.claude/skills/` (Claude Code reads only there). The fixture local pack holds
  triggers only. A registry row is needed (id from the lead).
- **M2 and M4's two-binds / more-match-pairs cases** are not written as tests. The merge code
  handles both (each bind of the target; new match keys only).
- **bug-416's guard.** `tests/test_plan7_10_remedy_r4.py` names
  `test_hooks_reproducible.py`'s `_inspect.getsource(hooks_mod)`, which came from B2's guard.
  fix-0900's `110315d0` fixes it; that sha is not on master yet. This branch takes the fix at
  its next master merge, and the guard runs in the final verify set.
- **The AC-39 mutant** is side branch `task-H1.c3-practice-mut39` (`2cb81ea4`) in this clone. It
  is never merged.

{#open-body}
