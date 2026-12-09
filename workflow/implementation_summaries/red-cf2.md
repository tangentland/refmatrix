---
gmd: "0.1"
id: red-cf2
title: "red-cf2: RED of CF2 (0930-CF1): generated config is checked against the runtime that executes it"
tags: [implementation-summary, red, class-fix, generated-config, cf2, 0.94.0]
metadata:
  node_type: summary
  created: 2026-12-08
---

# red-cf2: RED of CF2 {#root}

rel: implements -> [[agent-brief-red-cf2#lead]]
rel: implements -> [[task-cf2-generated-config-ahead-of-runtime#red]]

Branch `red-cf2` from master `adf55611`. RED sha `6c77a13f` (tests only, no `src/` change);
two later commits touch tests only: `16652be1` (the CF2 tests' HOME holds its own search
scripts) and `1e1fcfe4` (R7's second apply passes `--force`). Lane log
`workflow/review-output/red-cf2-1.log` (mini, slot rmxtest2, `6c77a13f`, repo guards added):
**26 failed, 927 passed, 1 xfailed**. 25 of the 26 are the RED tests below, each on the
assertion its spec row names; the 26th was R7, the no-noise guard, on its fixture (the
conftest's per-test `RMX_CLAUDE_HOOKS_DIR` took the search scripts out of the test HOME). R7 is
green at `1e1fcfe4`: `workflow/review-output/red-cf2-3.log` (local, rmxtest5), **1 passed**.
`red-cf2-2.log` is R7 at `16652be1`, failed on the same fixture (a plain `--apply` after `rmx
init` skips the settings). Lane runs used: 3 of 5. L609 (RED runs pass `LANE_GUARDS=0`) reached red-cf2 after these runs: `red-cf2-1` carried the repo guards (they account for most of its 927 passes); `red-cf2-2` and `-3` named one node id, so no guard was added. {#lead}

## Orient {#orient}

- **Recall** (generated config ahead of its runtime): `project_verbs_layer_antidrift` (a
  capability is a verb first; drift is generated away) and
  `impression_bsd_gate_in_an_artifact_no_deploy_step_rerenders` (an installed artifact the deploy
  never re-renders drifts; demand a `--check`). Nothing contrary to the spec.
- **Context:** `compile_layers` (`instructions.py`; called through `hooks._check_artifacts` and
  `render_artifacts`); `checks.run_checks` (`_CANNOT_START` 126/127 is `could not run`, cause
  `cannot-start`; any other non-zero is `fail`); `rules_builtin` (`click.argument("name")`, a
  `ClickException` exit 1 for an unknown name: 680-B1's `fail`); `capabilities` does not exist.
- **Registry, family `generated-config`:** bug-492 (the live sighting R1 and R4 model: 112
  `No such command` rows), bug-624 (`rmx memory organise` in `save-state.md:60`, R10's one known
  miss until 26.5), bug-686 (fleet settings drift after a deploy: the `--check` settings leg, not
  this task). No earlier fix of the runtime-skew mechanism exists. {#orient-body}

## Tests and E lines at 6c77a13f {#tests}

| row | test | E (log `red-cf2-1`) |
|---|---|---|
| R1 | `tests/test_capabilities.py::test_check_names_a_hook_call_the_runtime_lacks` | `AssertionError: --check passed a config its hook runtime cannot run (exit 0)` |
| R2 | `tests/test_capabilities.py::test_check_names_an_agent_tool_its_session_cannot_serve[tool-unserved]`, `[mod-off]` | `AssertionError: [<case>] --check passed an agent whose tools are not served (exit 0)` |
| R3 | `tests/test_hook_wiring.py::test_every_capability_hint_works[cli-command]`, `[cli-option]`, `[tool-unserved]`, `[mod-off]`, `[runtime-unknown]` | `ImportError: cannot import name 'capabilities' from 'refmatrix'` (the spec's `ModuleNotFoundError`, raised by a `from` import) |
| R4 | `tests/test_hook_wiring.py::test_session_start_says_a_missing_command_once_with_its_calls[counted-nudge]` | ``AssertionError: want ONE line naming `handoff nudge` with 3 calls rejected: "... rmx handoff: 3 compaction hook failures since ... (last: UserPromptSubmit: Error: No such command 'nudge'.) ..."`` |
| R4 | `...[masked]` | ``AssertionError: want ONE line naming the masked `focus hook --event tool-pre`, no call counted`` (the report said nothing) |
| R4 | `...[forms]` | `AssertionError: want ONE line saying 7 calls rejected as usage errors` (said as `rmx rules: dispatcher failed 1 time`, `rmx focus hook: 2 capture failures`, ...) |
| R4 | `...[state-0.93]` | `AssertionError: the stored counts are not rewritten under the new kinds: {'agents': 42, ..., 'handoff': 70, ..., 'rows': 112, ...}` (no `skew`) |
| R5 | `tests/test_capabilities.py::test_apply_writes_and_says_what_its_runtime_lacks` | `AssertionError: --apply says no miss line for ['handoff nudge', '--event check', 'fixed-is-reachable']` |
| R6 | `tests/test_capabilities.py::test_an_unknown_runtime_fails_check_closed[no-cli]`, `[no-rmx-on-path]` | `AssertionError: [<case>] --check read an unknown runtime as fine (exit 0)` |
| R7 | `tests/test_capabilities.py::test_a_served_install_says_nothing` | guard: green at `1e1fcfe4` (`red-cf2-3`) |
| R8 | `tests/test_capabilities.py::test_every_rendered_rmx_call_is_in_its_own_manifest` | ``AssertionError: `rmx version --json --cli` exited 2: ... No such option: --cli`` |
| R9 | `tests/test_capabilities.py::test_check_names_a_body_route_the_runtime_lacks` | `AssertionError: no line names each dead route ['task pop at .claude/commands/stash-pop.md:19', 'vacuum at .refmatrix/CLAUDE.md:112', 'list-entities --kind concept at .refmatrix/CLAUDE.md:138', 'planted-edit at .claude/commands/detour.md:29'] ... (exit 1)` |
| R10 | `tests/test_capabilities.py::test_no_packaged_body_names_a_route_its_release_lacks` (`repo_guard`) | as R8: `No such option: --cli` |
| R11 | `tests/test_capabilities.py::test_an_unreadable_input_is_named_never_skipped[agent-not-yaml]`, `[schema-no-verbs]` | `AssertionError: [<case>] the unreadable input is not named, or skipped (exit 0)` |
| R11 | `...[settings-not-json]` | `AssertionError: the unreadable settings are not one dispatcher row: []` |
| R12 | `tests/test_instruction_checks.py::test_unrunnable_check_fails[builtin-skew]` | ``AssertionError: D2: no line names i1e-unrunnable-builtin-skew as `could not run` `` (its line: `fail ... exit 1 ... no builtin check 'fixed-is-reachable'`; next step "fix, stage the fix") |
| R13 | `tests/test_instruction_dispatch.py::test_every_next_step_hint_works[skew]` | `AssertionError: [skew] the leg routes a check its runtime cannot run to an amend or --head: "... commit d1ef144 is made: fix it and amend before the lead merges"` |
| R14 | `tests/test_instruction_units.py::test_apply_refuses[check-builtin-unknown]` | `AssertionError: --apply accepted a bad unit (check-builtin-unknown); exit 0` |
| D2 | `tests/test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]` (`repo_guard`; `_HINT_TABLES` registers `capabilities.py:CAPABILITY_LINES`) | `AssertionError: registered hint tables that hold no hint: capabilities.py:CAPABILITY_LINES` |

Passing at HEAD, as pins: R12's `not-found` now also asserts its cause starts `cannot-start`
(the mutant "every 127 is skew"); `test_every_agent_check_hint_works` (its `_deploy_tree` now
delegates to `iu.deploy_tree`). {#tests-body}

## The older runtime {#older-runtime}

`iu.older_rmx(home, commands=, options=, choices=, builtins=)`
(`tests/instruction_units_support.py`): a real click runtime at `<home>/bin/rmx`, first on
`HOOK_ENV`'s PATH and the commit-msg hook's. It imports the child's `refmatrix`, pops the named
builtins from `checks.BUILTINS` before the CLI import, removes commands, option forms and
choice values from `cli.main`, and runs it. A drop that names nothing fails loudly, except an
option form (`version --cli` before CF2). Probed by hand at `6c77a13f`: `handoff nudge` exits
2 `No such command 'nudge'.`, `--event check` exits 2 `Invalid value for '--event'`,
`save-state -m` exits 2 `No such option: -m`, `rules check --on=release` exits 2,
`rules builtin pop-in-commit` exits 1 (master's `ClickException`), `version --json --cli` exits
2, `version --json` exits 0. Its row is in `workflow/test_mock_registry.md` (red-cf2,
external, permanent). The shared env is `iu.cf2_env` / `cf2_rmx` / `cf2_apply`; the mod is
`iu.cf2_mod_home` (the deploy tree plus `modgen.render()`'s schema, less any dropped verb).
{#older-runtime-body}

## Contracts RED pinned where the spec is silent {#contracts}

GREEN may answer otherwise only through the lead (a test that looks wrong is reported):

1. **A miss line** holds, on one line, the call, the runtime's path and version (R1, R5), the
   events for a settings entry (`UserPromptSubmit`, `PreToolUse`), `post-commit` for a git
   hook, and for a body `<file>:<line>` with the file relative to the project (a longer absolute
   path ending in it also matches) (R9).
2. **The module API** R8 and R10 call: `capabilities.render_needs(block, artifacts)` with
   `block` = `hooks.render_managed(proj, flags)` as returned (the dict holding `"hooks"`) and
   `artifacts` = {the path it is written to: its text}: `.git/hooks/<name>`,
   `~/.claude/hooks/<name>` and `.claude/rmx-instructions.json`. Then `body_needs(path)` (a
   file), and `missing(needs, manifest, tools)` with `tools` a `set` (empty: no tool need).
   A `Need` has `.kind == "cli"` and `.name` starting with the command path (a leading `rmx `
   is allowed); a `Miss`'s `repr` holds its call and, for a body, its line number.
3. **The rejected count** reads `N call(s) rejected`, `N calls rejected` or `N call rejected`
   (R4).
4. **R3's routes** are the backticked `rmx ...` texts of the table's own format (no field
   inside), not of the printed line: a `<call>` field may itself be a backticked `rmx` call.
5. **R6's reasons:** `no-rmx-on-path`'s line holds `not on the hook PATH` (D2's word list);
   `no-cli`'s holds the runtime's path.
6. **R11's settings case** is SessionStart only: a settings file that is not JSON already
   fails `--check`'s settings leg at HEAD, so it cannot be RED there.

{#contracts-body}

## Spec issues {#spec-issues}

- **R9's E at HEAD is not "exit 0".** Its local edit of an installed copy makes HEAD's
  `--check` exit 1 (`local edit .claude/commands/detour.md`). The test asserts the lines first,
  so its E names the four dead routes, then exit 1. No change to the spec is needed beyond the
  E cell.
- **R3's E** is `ImportError: cannot import name 'capabilities'` (a `from refmatrix import`),
  not `ModuleNotFoundError`; same cause.
- **No timeout case for `runtime-unknown`.** D2 names a 30 s bound and "timeout" as a reason,
  but no test-sized knob; a case would sit out the production timeout (test rule 6). If the
  lead wants it, the spec names a knob (`RMX_RUNTIME_ASK_TIMEOUT_S`, say) and GREEN adds the
  case.
- **"When both kinds are present, the skew line is appended"** (`#builtins`) has no RED row:
  R13 plants the skew alone so its "neither amend nor --head" is exact. GREEN may add the mixed
  case (a gap, named).
- **Busy or slow on a real test daemon:** none written. No CF2 path calls a daemon: `--check`,
  `--apply`, `rules fire --event SessionStart` and the check runner read files and ask a
  binary.

{#spec-issues-body}

## Notes for GREEN {#green-notes}

- Run order (L548): start after 26.5 merges; R10 names `rmx memory organise` until then
  (bug-624). Never edit `templates/commands/save-state.md`.
- The no-check site (`build_no_check_site`) feeds R12 and R13: the older runtime imports that
  copy, so `fixed-is-reachable` is popped from its `BUILTINS`.
- R5's local unit runs `fixed-is-reachable`, which the checker has: the compile accepts it
  (case 2 judges the compiling process, the lead's answer (1)); the miss comes from the runtime.
- R14 expects `this rmx (<refmatrix.__version__>)` in the refusal and a `refused` line naming
  `planted-versions` at `--check`.
- The mock registry's restart row (D5's graduation text "permanent: CF2 kept the run-time
  check") is GREEN's or the lead's; RED added only the older-runtime row.
- R7 and `test_repo_hooks_in_sync` are the "known builtin refused" guards; R7 also needs every
  composed agent's `mcp__rmx__` tool in this release's schema.
- R10 lists `src/refmatrix/templates/**/*.md`, so it carries `repo_guard` and runs in every lane
  run that names a whole test file.

{#green-notes-body}

## Self-audit {#self-audit}

```
SA-1 real:     scripts/lane-mini.sh <clone> 6c77a13f red-cf2-1 tests/test_capabilities.py <8 node ids>
               -> "26 failed, 927 passed, 1 xfailed in 1023.16s"; the older runtime probed by hand
               (#older-runtime): `handoff nudge` -> exit 2 "Error: No such command 'nudge'."
SA-10 power:   each test in #tests fails at 6c77a13f on its own assertion (E lines above, log
               red-cf2-1); none on an import of the test module or a fixture error, R3 excepted
               by design (its E is the missing module); R7 is a guard, green at 1e1fcfe4 (red-cf2-3)
SA-8 handoff:  runtime-unknown timeout case -> #spec-issues (needs a knob from the lead);
               mixed skew + fail next step -> #spec-issues (GREEN or the lead); D5 restart row text
               -> #green-notes (GREEN)
```

{#self-audit-body}
