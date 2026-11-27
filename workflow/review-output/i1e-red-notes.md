---
gmd: "0.1"
id: i1e-red-notes
title: "I1.e RED notes: E lines, mutation contract, traps"
tags: [review-output, red, plan-32, i1e, checks]
metadata:
  node_type: report
  created: 2026-11-26
---

# I1.e RED notes {#root}

rel: implements -> [[agent-brief-red-i1e]]
rel: depends-on -> [[task-I1.e-first-checks]]

RED by red-i1e on branch `task-I1.e-first-checks` (clone `/Volumes/littlebig/refmatrix-red-i1e`).
Tests only; nothing in `src/` was changed. Lane logs: `i1e-red-1`, `i1e-red-2` (sha `52599542`),
`i1e-red-final` (sha `1fdb3acf`). {#lead}

## E lines {#e-lines}

| Test | AC | E line at RED | What makes it pass |
|---|---|---|---|
| `test_instruction_checks.py::test_commit_msg_hook[7 cases]` | AC-1 | `D3: no executable generated commit-msg hook after --apply` | D3's hook, rendered when a check is compiled; a failure prints the unit text and the id |
| `…::test_hook_event[commit, pyproject-other-line, version-line, merge-no-ff]` | AC-2 | `<case>: ran [], want [...]` | the hook reads MERGE_HEAD and the staged version line; a merge also runs the commit checks |
| `…::test_unrunnable_check_fails[not-found, not-executable, times-out]` | AC-3 | `M4: an unrunnable check let the commit through` | D2: `could not run` on the line naming the unit; `RMX_CHECK_TIMEOUT_S` |
| `…::test_check_environment[commit, merge]` | AC-6 | `the commit check did not run` / `dump-commit did not run on the merge` | `RMX_CHECK_FILES` / `_RANGE` / `_MESSAGE`, cwd = repo root |
| `…::test_builtin[15 states]` | AC-7 | **Corrected (L307 (A)).** At 52599542 and 1fdb3acf all 15 failed in the test, before any src ran: `KeyError: '#root'` from `_base_files` (`_REGISTRY` and `_POP` went through `str.format` with an unescaped `{#root}`). The earlier claim here was wrong. Fixed in 0ce531d2. On the RED base plus that fix (scratch 9aa69af7, lane `i1e-builtin-red-base`): the two `fixed-is-reachable` states fail with `AC-7: this checkout has no local check .claude/checks/fixed-is-reachable.md`; the other 13 fail with `D3: no generated commit-msg hook (the packaged checks are compiled)`. With no hook there is no builtin path to reach; that is the feature's own absence, not a fixture error. On green's head (0ce531d2, `i1e-red-on-green`) all 15 pass. | the builtins and their units |
| `…::test_first_checks_table[11]` | #checks, AC-8 | `#checks: <path> does not exist` | the eleven units at their layer paths, `metadata.version: 1.0.0` on packaged ones |
| `…::test_runner_edges[no-check, garbage-table, unreadable-table]` | AC-11 | `(2, "Usage: rmx rules [OPTIONS] COMMAND …")` | `rmx rules check` |
| `…::test_check_rows` | AC-12 | `the failing check did not stop the commit` | rows with `outcome` `check_failed` / `check_run`, no content |
| `…::test_replay_record` | AC-9 | `AC-9: workflow/measurements/instruction-check-replay.md does not exist` | the replay record |
| `…::test_registry_rule_waits_for_window_two` | AC-13 | 52599542: `yaml.scanner.ScannerError` (the rule's `globs: **/*` is not YAML). Fixed in 1fdb3acf; it now PASSES at RED by design (a guard: no `paths:` while the option is off) | stays green until window 2 |
| `test_instruction_units.py::test_this_checkouts_local_units[5]` | AC-8 | `AC-8: .claude/checks/<id>.md does not exist` | the L units with fixtures |
| `test_verb_parity.py::test_rules_check_is_one_verb_two_adapters` | AC-10 | `AC-10: no rules_check verb` | the verb, CLI twin, MCP tool |
| `test_verb_parity.py::test_internal_cli_is_exactly_the_seeded_set…` | AC-10 | `[('rules', 'builtin')]` | `("rules","builtin")` in INTERNAL_CLI |
| `test_hooks_reproducible.py::test_check_covers_git_hooks[check-renders-commit-msg, commit-msg-edited, commit-msg-removed]` | AC-4 | `D3: no generated commit-msg hook carrying the refmatrix marker` | the rendered hook, under parity |
| `…[no-check-no-commit-msg, check-off-no-commit-msg]` | AC-4 | passes at RED (guards M6) | stays green |
| `test_instruction_dispatch.py::test_post_commit_check[commit-am-breaks, add-and-commit-breaks, merge-breaks]` | AC-5 | `D1: expected exactly one PostToolUse dispatcher command selecting Bash; got []` | D4's leg |
| `…[commit-clean]` | AC-5 | `D4: no generated PostToolUse dispatcher selects a git commit call` | D4's leg |
| `…[hook-installed]` | AC-5 | 52599542: hook absent (no D3); fixed in 1fdb3acf to say `D3: generated commit-msg hook present=…` | D3 + M7 guard |

{#e-table}

## Mutation contract {#mutations}

No I1.e `src/` exists, so no mutant ran. This is the spec's list used as a contract, plus
four of mine: each names the test that must kill the mutant once GREEN exists. GREEN or the
confirm-lite runs them. {#mutations-lead}

| # | Mutation | Killing test |
|---|---|---|
| M1 | the hook exits 0 after a failed check | `test_commit_msg_hook[staged, commit-a, add-and-commit, amend]` |
| M2 | MERGE_HEAD not read | `test_hook_event[merge-no-ff]` (ev-merge missing) |
| M3 | a merge skips the commit checks | `test_hook_event[merge-no-ff]`, `test_check_environment[merge]` |
| M4 | cannot-start counts as passed | `test_unrunnable_check_fails[not-found, not-executable]` |
| M5 | no timeout | `test_unrunnable_check_fails[times-out]` (40 s kill, < 20 s asserted) |
| M6 | hook rendered with no check | `test_check_covers_git_hooks[no-check-no-commit-msg, check-off-no-commit-msg]` |
| M7 | PostToolUse leg runs with the hook installed | `test_post_commit_check[hook-installed]` |
| M8 | leg reads the index, not HEAD | `test_post_commit_check[commit-am-breaks, add-and-commit-breaks]` (the check reads `RMX_CHECK_FILES`) |
| M9 | RMX_CHECK_FILES empty on a merge | `test_check_environment[merge]` |
| M10 | each builtin's condition dropped | `test_builtin[<check>/<failing state>]`, one per builtin (pop-in-commit has 2) |
| M11 | unreadable table reads as no checks | `test_runner_edges[garbage-table, unreadable-table]` |
| M12 | a file name in a check_failed row | `test_check_rows` |
| R1 (mine) | release detected on any `pyproject.toml` change, not the version line | `test_hook_event[pyproject-other-line]` |
| R2 (mine) | merge files taken as `HEAD^1..HEAD` on both sides (trunk files included) | `test_check_environment[merge]` (`trunk.txt` must be absent) |
| R3 (mine) | a passing check writes a `check_failed` row, or one row per unit instead of one `check_run` | `test_check_rows`, `test_post_commit_check[commit-clean]` |
| R4 (mine) | the edited or removed generated hook not compared | `test_check_covers_git_hooks[commit-msg-edited, commit-msg-removed]` |

{#mutation-table}

## Traps for the lead {#traps}

1. **`run:` is a shell line** run from the repo root (`sh -c`); the tests write pipelines.
2. **D2's knob is `RMX_CHECK_TIMEOUT_S`.** RED's name.
3. **Failure output:** a line naming the unit id together with `fail` or `could not run`;
   `could not run` and the id are on the same line.
4. **Ledger rows:** `outcome` = `check_failed` / `check_run`, `event` = the `--on` event
   (`commit`), `unit` = the check id. One `check_run` per invocation. The row's `unit` on
   `check_run` is not pinned.
5. **Packaged checks compile into every project** (`packaged_files` takes every practice dir
   too). So "a project with no check" needs a refmatrix that ships none. The tests build one
   (`build_no_check_site`). If `practice/tdd` needs to be enabled per project, GREEN says how,
   and `test_builtin[seen-failing/*, never-red/*]` gets that step.
6. **The self-audit lines** are `workflow/SELF_AUDIT.md` `#form`, which now has 10 lines (the
   spec says eight). A test is "named with its E line" as `<file>::<test> E <error>` on one line.
7. **`fixed-is-reachable` reads the sha** from the registry row's Status (`fixed `<sha>``) or
   its Fix cell; the test writes both.
8. **`open-findings` reads `workflow/bullshit/OPEN.md`;** `pop-in-commit` reads
   `workflow/plan-of-plans.md` and `workflow/plans/*.md`. These are refmatrix's paths, in
   template checks. A merge counts the POP as "in it" when the range changes it.
9. **The `commit-msg-removed` case** goes past the spec ("an edited hook body is drift"): with
   a check compiled, a missing generated hook is named by `--check`.
10. **Risk 7, missing `rmx`:** the case runs with `PATH=/usr/bin:/bin`. If GREEN's hook calls an
    absolute rmx path, it never misses, and the case needs a ruling.
11. **L296 (6):** the contract I assumed is `rmx rules builtin fixed-is-reachable`, callable with
    no arguments in a repo with staged changes. 29.1's script can call it. No test pins that
    call directly; AC-7 reaches it through the hook.
12. **The PostToolUse leg** answers through `hookSpecificOutput.additionalContext` (`iu.hso`).
    The context names the check id, HEAD's 7-char short sha and "amend before the lead merges".
13. **AC-13 is a guard** that passes now, with no `paths:` while `flags.instructions` is off. The
    current rule has `globs: **/*`, not `paths:`.

{#traps-body}

## The L307 fold {#fold-l307}

- (A) `{#root}` escaped in `_REGISTRY` and `_POP` (see #e-table).
- (B) `test_instruction_units.py::test_apply_compiles_local_units` runs on `build_no_check_site`.
  Under L304 (5) every packaged check compiles into every project.
- The same root cause failed two I1.b tests on green's head (`i1e-red-on-green`), so both run on
  the no-check package too:
  - `test_hooks_reproducible.py::test_check_classes[sidecar-stale-removed]`. The packaged
    checks' PostToolUse binds kept the sidecar.
  - `test_check_compiled_file_absent[zero-units]`. A packaged check made the table.
- (C) The `rules_check` rows in `PAIRING` and `CLI_INVOKE` (L306 (2), 337affd5).

{#fold-body}

## The L314 and L318 fold {#fold-l314}

This round is at `7c2ac0bb` (fold) and `e41bed52` (its test_builtin and wall-clock changes), on
green's `2f49e3b0`. Lane logs: `i1e-l314-a`, `i1e-l314-b2`, `i1e-l314-mut`.

- **Item 1:** the `tool-units-deny-gate` wiring case reads the block a no-check child installed.
  An in-process render recompiles the layers (`delivery_events`), so it sees this checkout's
  packaged checks. At the I1.d rebase the case uses `build_no_unit_site`.
- **Item 2:** no wall-clock assert is left.
  - The held-writer case asserts the stop is the check's own.
  - The times-out case asserts that the `could not run` line names the 2 s knob.
  - `test_wallclock_census.py` passes.
- **Rulings:** `self-audit-section` binds build merges only (four states). `seen-failing`
  accepts a table row (`test-named-in-table-row`).
  - The `non-build-merge-without-lines` case fails on `2f49e3b0`. This is expected: GREEN builds
    the binding under L314 (2).
- **Survivor kills:** five drops on scratch `af0e2011`, one run of `test_builtin` (6 failed, 18
  passed). Each drop failed its own case; the sixth failure is the expected self-audit case.

| Drop | Killing case | Result |
|---|---|---|
| MUT-1 never-red collected-files filter | `never-red/xfail-in-fixture-module` | killed |
| MUT-2 pop-in-commit POP-in-the-merge-commit clause | `pop-in-commit/pop-in-merge-commit-itself` | killed |
| MUT-3 pop-in-commit no-POP skip | `pop-in-commit/no-pop-in-project` | killed |
| MUT-4 registry-row no-registry skip | `registry-row/no-registry-in-project` | killed |
| MUT-5 open-findings no-OPEN.md skip | `open-findings/no-open-md-in-project` | killed |

{#fold-l314-body}

## The L323 fold (bsd-i1e r1) {#fold-l323}

The cases are at `0c5a8904`, on green's `a7e2bca5`. Lane logs: `i1e-l323-a`, `i1e-l323-b`,
`i1e-l323-a2`, `i1e-l323-mut-G1`, `i1e-l323-mut-G2` and `i1e-l323-mut-G3`.

| Finding | Case | E line on a7e2bca5, or the mutant result |
|---|---|---|
| B1 | `test_hook_stop_says_commit_again[commit, merge]` | the report never says the commit was not made; for a merge it never names `git commit` |
| B1 | `test_check_units_are_trigger_neutral[7 units]` | each unit "tells the reader to amend" |
| B2 | `test_gmd_lint_in_a_clone[no-interpreter, origin-venv-eval]` | `gmd-lint fail (commit check, commit): exit 2`, in both cases |
| B3 | `test_save_state_commit_stopped_by_the_hook` | "a stopped commit read as nothing" |
| G1 | `test_builtin[fixed-is-reachable/sha-ancestor-on-task-branch]`, `test_post_leg_fixed_on_task_branch` | pass on green's code; the clause dropped makes both fail |
| G2 | `test_post_leg_budget_reports_what_did_not_run` | passes on green's code; with no deadline the case hits its 30 s guard and fails (`TimeoutExpired`) |
| G3 | `test_post_leg_report_is_cut_at_the_cap` | passes on green's code; with no cut the report is 6045 B |
| S1 | `test_post_leg_merge_scope[task-branch]` (`master` passes) | a task-branch merge ran a merge check and pop-in-commit |
| S2 | `test_post_leg_bind_and_once[merge-base, log-grep, merge-abort, repeat-same-head]` | the leg reported on each call, and on the repeat |
| M2 | `test_post_leg_bind_and_once[git-C-commit]` | `git -C <repo> commit` was not judged (None) |

{#fold-l323-body}

## Not tested {#gaps}

- The `gmd-lint`, `no-local-mcp`, `impressions-cap` and `question-cell` behaviours: only their
  existence and fixtures are tested (AC-8). AC-7 does not list them.
- The JSON output of the runner (risk 3).
- Risk 1's real-clone paste and AC-9's run on real history: those are GREEN's.
- `rmx save-state --commit` and `--no-verify` (risk 3 census).

{#gaps-body}
