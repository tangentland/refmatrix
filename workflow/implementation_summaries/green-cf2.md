---
gmd: "0.1"
id: green-cf2
title: "green-cf2 GREEN summary: CF2 (0930-CF1's class fix), generated config checked against the runtime that executes it"
tags: [implementation-summary, green, class-fix, generated-config, cf2, 0930-cf1, 0.94.0]
metadata:
  node_type: implementation-summary
  kind: class-fix
  status: green-complete
  created: 2026-12-08
---

# green-cf2 GREEN summary {#root}

kind: class fix

green-cf2 (`ch-builder`, GREEN of a class fix) built CF2, the class fix for 0930-CF1. The spec
is `workflow/plans/task-cf2-generated-config-ahead-of-runtime.md` (its `#amend-680b1`
included), RED's notes are `workflow/implementation_summaries/red-cf2.md`, the brief is
`workflow/agents/green-cf2.md`. Branch `green-cf2` from master `d581c7f9`, red-cf2 `047a7e0d`
merged first (`e8141ca8`). No RED test was changed: `git diff 047a7e0d HEAD --
tests/test_capabilities.py` shows only GREEN's three tests appended at the end; RED's hunks in
`tests/test_hook_wiring.py`, `test_instruction_checks.py`, `test_instruction_dispatch.py`,
`test_instruction_units.py`, `test_hooks_reproducible.py` and `instruction_units_support.py` are
as RED wrote them. {#lead}

rel: implements -> [[task-cf2-generated-config-ahead-of-runtime#red]]
rel: implements -> [[agent-brief-green-cf2#lead]]
rel: derives-from -> [[red-cf2#tests]]

## Orient {#orient}

- **Memory recall** ("generated config names a capability the runtime lacks; runtime check of
  hook calls", k 8): `impression_bsd_partial_bound_enumerate_surfaces` (bound every surface,
  which the census below lists), `project_verbs_layer_antidrift`,
  `feedback_family_list_misses_generated_checks`. Nothing contrary to the spec.
- **Context:** the spec's `#files`, read in the clone: `hooks.check_all` / `CheckReport` /
  `_counted` / `_report_cmd`, `instructions.failure_report` / `_said_rows` / `compile_layers`,
  `checks.run_checks` / `NEXT_STEP_LINES` / `next_step` / `BUILTINS`, `cli/admin_cmds.py`
  (`version`, `install-hooks`, `rules fire`, `rules builtin`), `shell_calls.calls`,
  `modgen._tools`, `modctl.status` / `_scopes`, `agent_ledger.definition_tools`.
  `BUILTINS` and `rules_builtin`'s docstring re-read at master `d581c7f9` (spec
  `#i-stale-by-another-task`): fix-680's check part is not on master; neither was edited since.
- **Registry, family `generated-config`:** bug-492 (this class; the lead records it `fixed` on
  master after the merge, R162), bug-624 (closes
  with 26.5, merged: R10 walks 195 body calls, 0 misses), bug-686 (the settings leg, not this
  task). No earlier fix of the runtime-skew mechanism. {#orient-body}

## Merging RED {#merge}

`git merge --no-ff 047a7e0d` conflicted in two files; both hunks were additions on each side,
kept whole, master's first:

- `tests/test_hooks_reproducible.py` `_HINT_TABLES`: master's
  `"memory_organise.py:ORGANISE_LINES"` row (26.5's A4), then RED's
  `"capabilities.py:CAPABILITY_LINES"` row.
- `workflow/test_mock_registry.md`: master's green-265 A4 launchd row, then RED's red-cf2
  older-runtime row.

No assertion on either side changed. {#merge-body}

## The change {#change}

- **`capabilities.py` (new):** `Need` / `Miss` / `Unknown` / `Served`; `config_needs` (settings
  entries, marked git hooks, the search scripts, the compiled table's check units,
  `.claude/agents/*.md`), `render_needs`, `body_needs` + `installed_body_needs` (D3b);
  `hook_runtime`, `runtime_manifest` (in-process for this process's console script, else asked
  under `ask_timeout_s()`, cached; any non-manifest answer `Unknown`), `served_tools`;
  `missing` (click's reading: `--x=v`, clusters, values, `--`, choice positionals outside
  bodies, passthrough); `CAPABILITY_LINES` (5 classes); `runtime_leg` (D3);
  `session_reporter` (D4). Imports `shell_calls`, `agent_ledger`, `modgen`, `modctl`, and
  `instructions` / `hooks` / `search_hooks` / `init_agents` inside functions; never `cli` or
  `verbs`.
- **`shell_calls.py`:** `rmx_calls` (bare `rmx` or a `$RMX` bound to `rmx` / `${X:-rmx}`;
  redirections dropped) and `cut_comments` (a quote in a comment swallowed the commit-msg hook's
  script before it).
- **`cli/__init__.py` (the core):** `cli_manifest()` (`cli.cli_manifest`, as D2 names it) and
  `say_runtime_misses`, read late as `_cli.<name>` by the members (ADR 0006).
- **`cli/admin_cmds.py`:** `version --json --cli`; `install-hooks --check` prints the third leg;
  `--apply` (and `rmx init`, `cli/ingest_cmds.py`) say the misses through
  `say_runtime_misses` and exit 0 (Q-a); `rules fire --event SessionStart` passes
  `session_reporter` to `failure_report`; `rules builtin`'s NAME is `_BuiltinName`, a `Choice`
  of `checks.BUILTINS` whose usage error exits 127.
- **`hooks.py`:** `CheckReport.runtime_ok`, `check_all(own_manifest=)`; `check` unchanged.
- **`instructions.py`:** `USAGE_ERROR_RE`, `failure_kind`, `skew` in `FAILURE_KINDS`,
  `usage_error_line`, `CAPABILITY_SAID_KEY`, `failure_report(root, capability=)`;
  `compile_layers`' `unknown builtin` rule (`_check_builtins`).
- **`checks.py`:** `run_checks`' `skew` cause (126/127 with a usage-error line);
  `NEXT_STEP_LINES` `skew`, `skew-not-made`, `skew-merge-held`; `next_step` never routes a
  skew to an amend or `--head`.
- **`modgen.tool_names`**, **`modctl.mod_configured`** (settings scopes only, no env, no log),
  **`agent_ledger.definition_tools`** on libyaml's safe loader (D4's budget).

{#change-body}

## Per RED row {#rows}

| row | test | made pass by |
|---|---|---|
| R1 | `test_check_names_a_hook_call_the_runtime_lacks` | `runtime_leg` over `config_needs`; the older runtime is asked (`runtime_manifest`), never answered in-process |
| R2 | `test_check_names_an_agent_tool_its_session_cannot_serve[tool-unserved, mod-off]` | `served_tools` / `mod_configured` (settings only) |
| R3 | `test_every_capability_hint_works[5 classes]` | `CAPABILITY_LINES`; `rmx mod enable` then the agent leg is clean |
| R4 | `test_session_start_says_a_missing_command_once_with_its_calls[4 cases]` | `session_reporter` + `failure_report`'s `skew` and `capability_said` |
| R5 | `test_apply_writes_and_says_what_its_runtime_lacks` | `say_runtime_misses` after the write, exit 0 |
| R6 | `test_an_unknown_runtime_fails_check_closed[no-cli, no-rmx-on-path]` | `Unknown` → `runtime-unknown`, the leg fails |
| R7 | `test_a_served_install_says_nothing` | passthrough (`rmx grep -E`), the real schema served |
| R8 | `test_every_rendered_rmx_call_is_in_its_own_manifest` | `render_needs`, `rmx_calls` (`"$RMX" grep`, `_counted` bodies) |
| R9 | `test_check_names_a_body_route_the_runtime_lacks` | `installed_body_needs` (installed copies, local edits included) |
| R10 | `test_no_packaged_body_names_a_route_its_release_lacks` | `body_needs`: 195 calls, 0 misses |
| R11 | `test_an_unreadable_input_is_named_never_skipped[3 cases]` | problems named; SessionStart's become one counted `dispatcher` row |
| R12 | `test_unrunnable_check_fails[builtin-skew]` (+ `not-found`'s cause) | exit 127, cause `skew`, `skew-not-made` + `skew` |
| R13 | `test_every_next_step_hint_works[skew]` | `NEXT_STEP_LINES["skew"]` alone at trigger two |
| R14 | `test_apply_refuses[check-builtin-unknown]` | `_check_builtins` in `compile_layers` |
| D2 | `test_hint_census_ratchet[ratchet]` | `CAPABILITY_LINES` holds the routes; two refusal texts quote, not route |

{#rows-body}

## GREEN's own tests {#own}

Each was seen failing on a planted mutant (the mutation table's rows m1, m2, m3, m15, m25):

1. `tests/test_capabilities.py::test_a_runtime_that_does_not_answer_in_time_is_unknown[knob-1s]`:
   the knob `RMX_RUNTIME_ASK_TIMEOUT_S=1` and a runtime that answers after 3 s: unknown, said,
   exit 1. `[real-default]`: the knob unset, the same runtime answers inside the real 30 s and
   the check passes (test discipline 6: one test at the real default, ~3 s).
2. `tests/test_instruction_dispatch.py::test_a_report_with_a_skew_and_a_failure_routes_each`:
   one PostToolUse leg run, one failing check and one skew: `made` with the `skew` line
   appended, no `--head`.
3. `tests/test_capabilities.py::test_a_served_option_form_is_no_miss`: added for the surviving
   mutant m15 (R1 plants an `=` value the runtime lacks, so an unsplit `--on=release` is still
   a miss line): a served `--on=commit` and a served cluster `-vh` are no miss.
4. D5's graduation text, no test: the restart row of `workflow/test_mock_registry.md` now
   reads "permanent: CF2 kept the run-time check (task-cf2 D5; ...)".

{#own-body}

## Master tests whose state CF2 changes {#risk-tests}

The spec's `#risks` ("the fix is that test's state, never a weaker check"):

- `tests/test_composition.py` (17 tests, `green-cf2-imp1`) and `tests/test_hooks_reproducible.py`
  (31 tests, `green-cf2-imp2`: `test_check_classes`, `test_commit_msg_rendered_in_every_kind`,
  `test_replace_with_backup`): the project's agents list `mcp__rmx__` tools (packaged
  `gmd-curator`, or a composed roster) and no settings scope loaded a mod, so the runtime leg
  failed `--check` with `mod-off`. `iu.check` and `test_composition.check` now run with
  `CLAUDE_CONFIG_DIR` naming a config whose user settings load a mod with this release's
  schema (`iu.mod_config_dir()`), unless the caller names its own; HOME unchanged.
- `tests/test_hooks_reproducible.py::test_every_git_hook_hint_works[*-unreadable]` (2): the
  runtime leg named the mode-000 `post-commit` a second time. Fixed in `src`, not the test:
  `check_all` drops a runtime-leg problem for a file the failed artifact leg already names
  `unreadable` (one line per file).
- `tests/test_instruction_dispatch.py::test_failures_allow_and_are_counted[old-rmx]`: its old
  rmx's row is `Error: No such command 'rules'.`, which D4 / Q-d read as `skew`, said once as
  the usage-error line, not as `dispatcher failed`. The case now reads that line once
  (`_SKEW_SAID_RE`), and not again; the row's own asserts are unchanged. This is the one
  assertion of a master test moved to CF2's contract (`#spec-issues`).
- `tests/test_hook_wiring.py` `_failure_row` (9 cases of `test_a_failure_row_is_said_once_
  across_releases` and `test_a_failure_line_names_its_newest_row`): the planted cause was
  `Error: No such command 'agent'.`, which Q-d reads as `skew`; it is now a non-usage error,
  so the cases still count their written kinds. R4 holds the usage-error rows.
- `tests/test_instruction_checks.py::test_retired_checks_are_gone`: moved from `no builtin
  check '<id>'` to click's `Invalid value for … '<id>' is not one of`, as `#builtins` says;
  `returncode != 0` holds at 127.

{#risk-tests-body}

## Tallies {#tallies}

| run (log `workflow/review-output/<name>.log`) | sha | what | tally |
|---|---|---|---|
| `green-cf2-a1` | `05545327` | `tests/test_capabilities.py` (R1, R2, R5-R11) | 13 passed |
| `green-cf2-b1` | `05545327` | R3, R4, R12, R13, R14, the census | 1 failed (census), 60 passed |
| `green-cf2-imp1` | `00fac9bb` | `--check` callers: composition, hook_wiring, hooks, user-level, mod_gates, capabilities | 26 failed, 385 passed |
| `green-cf2-imp3` | `00fac9bb` | memory_index, verb_parity, agent_limits, compaction_handoff, recall_hook_budget, deploy_binary_identity | 744 passed, 1 xfailed |
| `green-cf2-imp2` | `00fac9bb` | instruction_units, hooks_reproducible, instruction_checks, instruction_dispatch, modgen, mod_operator | 32 failed, 964 passed, 1 xfailed |
| `green-cf2-imp1b` | `b3f51460` | imp1's 26 failures after the state fixes | 109 passed |
| `green-cf2-fix1` | `ef768af8` | imp2's failures and `iu.check`'s users: hooks_reproducible, composition, hooks, install_commands_user_level, agent_limits, the old-rmx case | 536 passed |
| `green-cf2-fix2` | `ef768af8` | `iu.check`'s other users: instruction_units, hook_wiring | 554 passed |
| `green-cf2-final` | `7341d14f` | RED's R1-R14, the census, GREEN's own, repo guards on (142 added) | 1 failed, 1051 passed, 1 xfailed: the guard `test_import_layering_census.py::test_a_member_reads_the_core_late_and_holds_no_global`, E `ingest_cmds.py:239: binds from the package (refmatrix.cli.admin_cmds import say_runtime_misses)` |
| `green-cf2-final2` (run of record) | `c942df58` | the same set after the fix (`cli_manifest`, `say_runtime_misses` moved to the CLI core), repo guards on (142 added) | 1052 passed, 1 xfailed |

{#tallies-body}

## Mutation table {#mutants}

One `src` mutation per commit (built with `git commit-tree` on `9d6064af`, m15 and m25 on
`b3f51460`), each run on its killing node with `LANE_GUARDS=0` (`green-cf2-mut-<id>`).

| id | file | mutation | killing test | E (first line) |
|---|---|---|---|---|
| m1 | capabilities.py | knob ignored | `..._is_unknown[knob-1s]` | `AssertionError: a runtime past the 1 s bound is not unknown, naming the bound and its knob (exit 0):` |
| m2 | capabilities.py | default 2 s | `..._is_unknown[real-default]` | `AssertionError: a runtime that answers inside the real 30 s bound is not read (exit 1):` |
| m3 | checks.py | skew not appended to the other step | `test_a_report_with_a_skew_and_a_failure_routes_each` | ``AssertionError: the next step is not `made` with the skew line appended for 1 check: "[rmx check] commit 333022f …`` |
| m4 | capabilities.py | every runtime answered in-process | R1 | `AssertionError: --check passed a config its hook runtime cannot run (exit 0):` |
| m5 | capabilities.py | choice values never a miss | R1 | ``AssertionError: no line names each of ['choice `--event check`', 'builtin `pop-in-commit`', '`=` value `--on=release`'] …`` |
| m6 | instructions.py | `skew` left out of `_said_rows` | R4[counted-nudge] | `AssertionError: the second SessionStart said it again: …` |
| m7 | capabilities.py | said at every SessionStart | R4[masked] | `AssertionError: the second SessionStart said it again: …` |
| m8 | capabilities.py | an unknown runtime not said | R6 | `AssertionError: [no-cli] --check read an unknown runtime as fine (exit 0):` |
| m9 | modctl.py | the mod read from the process env | R2[mod-off] | `AssertionError: [mod-off] --check passed an agent whose tools are not served (exit 0):` |
| m10 | capabilities.py | project agents skipped | R2 | `AssertionError: [tool-unserved] --check passed an agent whose tools are not served (exit 0):` |
| m11 | capabilities.py | an unreadable schema read as no tools | R11[schema-no-verbs] | `AssertionError: [schema-no-verbs] the unreadable input is not named, or skipped (exit 1):` |
| m12 | capabilities.py | unreadable inputs skipped | R11[agent-not-yaml] | `AssertionError: [agent-not-yaml] the unreadable input is not named, or skipped (exit 0):` |
| m13 | capabilities.py | passthrough ignored | R7 | ``AssertionError: a served install fails or says a miss (1): ['  rmx hooks: the hook runtime (rmx 0.93.2, …) has no opt…`` |
| m14 | shell_calls.py | `$RMX` not read | R8 | `AssertionError: the walk sees too little of the render: ['grep'] not in […]` |
| m15 | capabilities.py | `--x=v` not split | survived R1 and its file (`green-cf2-mut-m15-file`: 15 passed); killed by tests/test_capabilities.py::test_a_served_option_form_is_no_miss E AssertionError: a served `=` value or cluster is read as a miss (1) | ``AssertionError: a served `=` value or cluster is read as a miss (1): ['  rmx hooks: …`` |
| m16 | capabilities.py | positional choices unchecked | R1 | ``AssertionError: no line names each of ['builtin `pop-in-commit`'] with the runtime …`` |
| m17 | instructions.py | `Got unexpected extra argument` left out | R4[forms] | `AssertionError: want ONE line saying 7 calls rejected as usage errors: …` |
| m18 | instructions.py | every exit 2 read as `skew` | R4[forms] | `AssertionError: want ONE line saying 7 calls rejected as usage errors: …` |
| m19 | capabilities.py | inline spans not walked | R9 | `AssertionError: no line names each dead route ['vacuum at .refmatrix/CLAUDE.md:112'] …` |
| m20 | capabilities.py | `example` fences walked | R10 | `AssertionError: want the planted line (:28) as the one miss: [...]` |
| m21 | cli/admin_cmds.py | an unknown builtin exits 1 | R12[builtin-skew] | ``AssertionError: D2: no line names i1e-unrunnable-builtin-skew as `could not run`:`` |
| m22 | checks.py | every 127 is `skew` | R12[not-found] | `AssertionError: a missing command's cause is 'skew 0.01s'` |
| m23 | checks.py | skews routed as other results | R13 | `AssertionError: [skew] the leg routes a check its runtime cannot run to an amend or --head: …` |
| m24 | instructions.py | the unknown-builtin rule removed | R14 | `AssertionError: --apply accepted a bad unit (check-builtin-unknown); exit 0:` |
| m25 | capabilities.py | clusters not split | `test_a_served_option_form_is_no_miss` | ``AssertionError: a served `=` value or cluster is read as a miss (1): […`rmx version - `…]`` |

Not run: the spec's "the compile judging the hook runtime" (R5) and "packaged templates walked
in place of the installed copies" (R9's local edit): each needs a second implementation, not a
one-site edit. {#mutants-body}

## Census of sites {#census}

Generators naming a runtime capability (spec `#census-table`), each read by the one judge
(`missing`): settings entries, git hooks, search scripts, check units' `run:` (also the compile
rule), agent `tools:` (`served_tools`), route bodies. Writers of these artifacts (`rg
"install_search_hooks\(|_install_briefing\(|install_agents\(|install_commands\(|
_install_git_hooks\(|write_files\(|_install_artifacts\("`): `hooks.install` (both the composed
and uncomposed paths) from `install-hooks --apply` and `rmx init`; `install_composition` and
`init_agents.install_agents` / `install_commands` from `rmx init` only. Both commands end in
`say_runtime_misses`. Readers of a row's kind: `failure_report` and `telemetry`'s count, both
through `_failure_kind`. Readers of 126/127: `run_checks` only. {#census-body}

## Measured {#measured}

- **D4's SessionStart cost** on a copy of the dev tree's config (settings, compiled table,
  agents, git hooks) in a fresh process after the CLI import, as `rules fire` runs it: 46, 50
  and 55 ms (import, manifest 6 ms, the check); 27 ms warm. Settings parsing is ~25 ms of it
  (37 commands through `shell_calls`), agent frontmatter ~9 ms after the libyaml loader. At the
  50 ms goal, not under it.
- **The dev tree under the clone's code** (throwaway HOME): the artifact leg is in sync (the
  settings differ only by the checkout's path prefix), so `install-hooks` renders nothing new
  and nothing was regenerated; the runtime leg reads the deployed 0.93.2 as unknown, as the
  spec's `#risks` window says.

{#measured-body}

## G14's rows {#g14}

- **bug-448** (the deploy's post-merge check fails gmd-lint): not fixed by CF2. Its symptom is
  gmd-lint's own verdict ("a linted GMD doc the store ingest excludes"), a check run by a
  project script (`./scripts/checks/*.sh`, `#census-out`), not a usage error: it reads `fail`
  as before.
- **bug-592** (the guardrail seed joins a running ingest): not fixed by CF2. Its error
  (`ingest already active: job …`) is a refusal by a command the runtime has, from a project
  script (`.claude/p20-0/compile_guardrails.py`), outside the census.

{#g14-body}

## Spec issues {#spec-issues}

spec issues: four, resolved as follows.

- **D4's line and R3's five keys.** D4 says its SessionStart line goes "through
  `CAPABILITY_LINES`"; R3 requires exactly the five class keys. Resolved without a sixth key:
  SessionStart prints the `cli-command` / `cli-option` class lines, one per class with every
  call listed, and the "N calls rejected since …, newest …" text fills the first line's
  `{rejected}` field. The no-miss usage-error line has no route, so it lives in
  `instructions.usage_error_line`.
- **Q-a's `--allow-skew`.** `#q-a` says `--apply` "does not refuse unless given
  `--allow-skew`"; D3 says it writes and says with exit 0 and refuses only what the compile
  refuses. Built as D3; no `--allow-skew` flag.
- **D8's old-rmx case and Q-d.** I1.b3's `test_failures_allow_and_are_counted[old-rmx]`
  wants an old rmx's usage error said as `dispatcher failed`; Q-d reads it as `skew` at report
  time. Resolved by the spec: the case reads the usage-error line once. The lead may rule
  otherwise (L562).
- **click 8.4.** The deploy venv runs click 8.4.1, which says `No such option '--x'.` where
  8.3.3 says `No such option: --x`; `USAGE_ERROR_RE` takes both (found by SA-1's probe).

{#spec-issues-body}

## A1: bsd-cf2's round {#a1}

The lead's A1 (brief `7752f17e`), from `workflow/bullshit/bsd-cf2-e93951db.md` (branch
`bsd-cf2`, `54525956`). L610 cut 1: the test first, seen failing, then the fix.

- **cf2-B1, the test:** `tests/test_capabilities.py::test_every_rmx_managed_entry_names_a_call_the_judge_reads[render, planted-python]`
  enumerates every rmx-managed settings entry under every `_CENSUS_OPTIONS` setting (the
  enforcement entries on), every generated git hook and every search script: each yields a need
  for the judge or is in `_NO_RMX_CALL` with its reason (the project's own scripts, the search
  scripts walked as their own artifacts, the python rewriter). `planted-python` plants an entry
  calling `rmx` from `python3 -c` and requires it be the one entry named. Committed alone at
  `17f4f2c8`, run `green-cf2-a1-red`: 2 failed, E `AssertionError: rmx-managed entries whose rmx
  call the judge cannot read: {'off': ['PostToolUse/Edit|Write|MultiEdit|NotebookEdit: ...`
  (`render`) and `AssertionError: the planted python-wrapped call is not the one blind entry:
  ['PostToolUse/Edit|Write|MultiEdit|NotebookEdit: ...` (`planted-python`: the enqueue entry
  named beside the plant).
- **cf2-B1, the fix (`81efefb7`):** `hooks._claude_hook_block`'s edit enqueue: python prints the
  paths NUL-terminated and the shell calls `rmx sync --enqueue-only -f "$p"` per path
  (`set -o pipefail`, the worst status kept); `rmx_calls` reads it
  (`('sync', '--enqueue-only', '-f', '$p')`). The dev tree's `.claude/settings.json` entry is
  regenerated from the clone's render (it differs from the render only by the checkout path and
  the memory-dir slug, as before).
- **Found with it, fixed in the same line: bug-593's root cause.** The enqueue ran in
  `( … ) & disown`; an asynchronous list in a shell without job control reads `/dev/null`, so
  python read no envelope and every enqueue failed `JSONDecodeError` (master's command, run by
  hand: the same row; the dev store's `hook_failures.jsonl` holds 50 such rows, read-only
  `grep -c`). bug-593 was withdrawn as never reproduced. The envelope is now read first
  (`J=$(cat); ( printf '%s' "$J" | … ) & disown`). SA-1: a MultiEdit envelope with two paths
  (one with a space) enqueued both; a failing `rmx` was counted with its exit 3; a non-JSON
  envelope is still counted. The row's reopening is the lead's (a subagent allocates no ids).
- **bsd's mutant `mc`** (the enqueue flag renamed `--enqueue-onlyX`, rebuilt at `86cf7a20` as
  `801628c7`): `green-cf2-mut-mc`, R8 fails: E `AssertionError: rendered calls this release's
  own manifest lacks, by option: {'off': ["Miss(cls='cli-option', call='rmx sync
  --enqueue-onlyX', ...`.
- **S2:** master `af738c29` merged (`32407a69`, clean); R10 carries
  `repo_guard("code", "process")` (`c5a4bdd6`), nothing else in a RED test. The guard census
  (`scripts/repo-guards.py` `label_gaps`, `unmarked_scanners` over `tests/`): 0 and 0.
- **S3:** the spec's `#q-a` names no `--allow-skew` (refuses only what the compile refuses);
  `#amend-680b1` says the PATTERN names 680-B1 (since `1e35345e`).
- **S1 (text only):** ADR 0007 `#amend-15` and spec D4b now say the said-once property holds
  forward and a rollback across CF2 re-says usage-error rows, with the code fix 33.2's GREEN's.

- **Final runs (guarded).** `green-cf2-final3` at `86cf7a20` (the capability, hook and
  instruction tests plus the guards the diff adds): 2 failed, 1234 passed, 1 xfailed; both
  failures were `tests/test_docs_generated.py` (`test_hooks_table_section_equals_its_render`,
  `test_check_mode_reports_drift_and_apply_fixes_it`): README's generated hooks table still
  showed the old enqueue entry. `2f1bfd8d` regenerates it (`scripts/gen-cli-tree.py` under a
  throwaway HOME; `--check` reads clean). `green-cf2-final4` at `2f1bfd8d`, the failed file
  re-run with the guards: 979 passed, 1 xfailed. Run of record: final3 for every file but
  `tests/test_docs_generated.py`, final4 for it and the guards.

{#a1-body}

## Self-audit {#self-audit}

```
SA-1 real:     throwaway HOME + project, the clone's CLI (scratchpad sa1/):
               $HOME/bin/rmx -> the deployed 0.93.2: `install-hooks --check` -> rc=1,
                 "rmx hooks: the runtime …/home/bin/rmx could not say what it serves
                 (`version --json --cli` exited 2: Error: No such option '--cli'.; …)"
               $HOME/bin/rmx = the clone's CLI less `handoff nudge`: `--check` -> rc=1,
                 "… has no command `rmx handoff nudge` (PostToolUse, UserPromptSubmit) …";
                 that runtime's own `rules fire --event SessionStart` -> the same line once,
                 then nothing on the second run
               `rmx rules builtin nope` -> exit 127, "Error: Invalid value for '{…}': 'nope'
                 is not one of …"
SA-10 power:   RED's rows: red-cf2 #tests (E lines at 6c77a13f). GREEN's own:
               test_a_runtime_that_does_not_answer_in_time_is_unknown[knob-1s] fails on m1:
                 E AssertionError: a runtime past the 1 s bound is not unknown, naming the bound
                 and its knob (exit 0)
               [real-default] fails on m2: E AssertionError: a runtime that answers inside the
                 real 30 s bound is not read (exit 1)
               test_a_report_with_a_skew_and_a_failure_routes_each fails on m3: E AssertionError:
                 the next step is not `made` with the skew line appended for 1 check
               test_a_served_option_form_is_no_miss fails on m15 and m25: E AssertionError: a
                 served `=` value or cluster is read as a miss (1)
final run:     green-cf2-final2 at c942df58 (repo guards on): 1052 passed, 1 xfailed
SA-8 handoff:  release-deploy step 6 names the runtime leg -> the lead at the merge (spec #files);
               bug-492 `fixed` (Guard R1, R4) -> the lead on master after the merge (R162:
               fixed-is-reachable refused it on this branch, ce41b680); 680-B1 closes on the deploy-step
               merge (spec #amend-680b1), not here; D4's 50 ms -> #measured (at the goal)
```

{#self-audit-body}

## Open items {#open}

- The two spec mutants not run (`#mutants-body`).
- D4 measured at its 50 ms goal, not under it (`#measured`).
- `release-deploy` step 6 and ADR 0007's `#amend-15` are the lead's / arch-cf1b's (spec
  `#files`).
- bug-492's registry row: `fixed` with Guard R1
  (`tests/test_capabilities.py::test_check_names_a_hook_call_the_runtime_lacks`) and R4
  (`tests/test_hook_wiring.py::test_session_start_says_a_missing_command_once_with_its_calls`),
  recorded by the lead on master after the merge (the branch commit was refused by
  `fixed-is-reachable`, R162).

{#open-body}
