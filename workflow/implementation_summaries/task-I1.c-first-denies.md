---
gmd: "0.1"
id: impl-task-I1.c-first-denies
title: "I1.c GREEN: the first denies (16 units), the practice/tdd pack, D3's file-tool clause, MultiEdit edits[*]"
tags: [implementation-summary, plan-32, i1, instructions, deny, units, practice-tdd]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-26
---

# I1.c GREEN: the first denies {#root}

rel: implements -> [[task-I1.c-first-denies]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#practice-slots]]
rel: derives-from -> [[i1c-red-notes]]

GREEN for [[task-I1.c-first-denies]] on branch `task-I1.c-first-denies` (clone
`/Volumes/littlebig/refmatrix-green-i1c`), on RED `84a37478` / notes `e05a0121` (on I1.b3's
fold head `94c6c95e`). Brief: `workflow/agents/green-i1c.md` in the dev tree (not in this clone), its `#rulings`
(L279, L278 (8)). No test was written or edited. {#lead}

Commits: `37ee67bd` (the `practice/tdd` pack, on its own for green-h1c1), `74fb96c0` (D3,
MultiEdit, the thirteen other units, the regenerated table and sidecar), `3a436946`
(`lead-writes-src`'s second fire fixture in its own session). {#commits}

## Changes {#changes}

- **D3, `instructions.file_target`** (`src/refmatrix/instructions.py`). A call whose
  `tool_input` has no `command` but a `file_path` has one effective target: the directory of
  that file. A relative path is joined to the envelope's `cwd` (never this process's: T3,
  mutant O4), the join is `os.path.normpath`ed before it is walked (L278 (8), mutant O9), and a
  directory that does not exist yet is judged at its nearest existing ancestor (T4, mutant O3).
  A relative path with no `cwd` has no target (None). `effective_targets` calls it; `where`
  and `when` read the target, so `commit-before-mutation`'s `git status` runs where the file
  is. {#c-d3}
- **T19 amended, `instructions._key_values`.** A `match` key is read at the top of
  `tool_input` and in each `edits[*]` item; the key matches when any of those values does, and
  `unless` reads the values that matched. With no `match`, `unless` still reads the top-level
  strings only (unchanged). {#c-multiedit}
- **The units.** Eleven local units in `.claude/triggers/`, two template units in
  `src/refmatrix/templates/triggers/` (`find-from-root`, `hub-start`), three `practice/tdd`
  units in `src/refmatrix/templates/practices/tdd/triggers/` with the pack manifest
  `practice.md` (id `practice-tdd`, slots `test-run` and `proof` filled, the rest marked
  H1.d). Every bind has a prefilter (T8), and no prefilter is a literal every envelope in this
  repo already carries (`refmatrix` alone is in every `cwd`; `fd` alone is in the hex of every
  session id): the deploy-tree units carry one bind per spelling of the home (`~/refmatrix`,
  `tholley/refmatrix`). Every text is the rule and an `Instead:` line, 209 to 402 B. The
  packaged units carry `metadata.version: 1.0.0`. {#c-units}
- **Regenerated:** `.claude/rmx-instructions.json` (16 units) and
  `.claude/rmx-instructions.prefilter`. `enforce-test-to-file.sh` is kept (D5). {#c-regen}

## The units {#units-table}

| unit | layer | census | binds | the near miss that separates fire from pass |
|---|---|---|---|---|
| `dev-rmx-live-store` | L | R001 | 2 (`.venv-eval/bin/rmx`, `python -m refmatrix.cli`), `where: store` | the target (`--root`, `cd`, `REFMATRIX_ROOT=`) |
| `subagent-store-write` | L | R003 | 1, `who: subagent`, `where: store` | the verb list; `rmx-master` is not `rmx` |
| `no-store-export` | L | R004 | 2 (`export`, `ln -s` / recursive `cp`) | a one-process `REFMATRIX_ROOT=`; a non-recursive `cp` |
| `deploy-tree-edit` | L | R007 | 1 (file tools, `^/Users/tholley/refmatrix/`) | `refmatrix-old`, the dev tree, a Bash `cp` |
| `deploy-venv-editable` | L | R008 | 1 | the install target (`~/refmatrix` passes) |
| `push-from-deploy` | L | R010 | 2 (per home spelling) | the `-C` / `cd` target |
| `deploy-from-master` | L | R011 | 2 (per home spelling) | exactly `pull --ff-only origin master` (a negative lookahead) |
| `release-branch-commit` | L | R012 | 2 (checkout / switch, push refspec) | the boundary after `release` |
| `find-from-root` | T | R021 | 3 (`find`, `bfs`, `fd `) | `/` as a root, not a prefix |
| `add-all-shared-tree` | L | R030 | 1, `where: store` | the git call's own tree |
| `hub-start` | T | R037 | 1 | `hub start` only (D4's second pattern not shipped) |
| `lead-writes-src` | L, gate | R134 | 2 (`src/`, `tests/`), `who: main`, `where: store` | the file's tree (D3) |
| `version-edit` | L | C7 | 4 (Edit+MultiEdit / Write x subagent / no-store) | the `^\s*` line anchor; the file's tree |
| `test-output-to-file` | P | R047 | 1 | `tee` / redirect / `--collect-only`; command position |
| `no-skipped-groups` | P | R048 | 1 | the word `not` in `-k` |
| `commit-before-mutation` | P | R065 | 2 (file tools, Bash `sed -i` / `perl -i`), `agent:ch-test-engineer`, `when: git-dirty` top-anchored | the repo state |

{#units-table-body}

## AC-2: seen failing first {#ac2}

RED's lane at `84a37478` (`workflow/review-output/i1c-red-84a37478.log`): every fire case of
the sixteen units went through the generated command and was not denied
(`test_first_denies_fire_and_pass[<uid>]`, E `fire[i] …: not denied with the unit's text
(stdout '')`, `want one \`denied\` row of <uid>, got []`), 51 failed in all. {#ac2-body}

## Lanes {#lanes}

All through `scripts/lane-local.sh`, logs in `workflow/review-output/` (force-added).

| run | sha | files | result |
|---|---|---|---|
| `i1c-green-74fb96c0-red5` | `74fb96c0` | RED's 5 files | 2 failed, 352 passed, 1 skipped: the lead's record and `test_this_checkouts_local_units[lead-writes-src]` (my second gate fire fixture shared the first's session, so the harness saw the retry; fixed in `3a436946`) |
| `i1c-green-3a436946-verify` | `3a436946` | the verify set, 30 files (below) | **2 failed, 1289 passed, 1 skipped, 1 xpassed** in 16 min |

The two failures at `3a436946`: `test_replay_record_covers_first_denies[record]` (the lead's
record, red by the brief) and bug-297's
`test_gmd_lint_requires_version.py::test_the_repo_scope_is_clean_under_the_stricter_gate`, whose
21 E lines are byte-identical to master `29b877fb`'s
(`/Users/tholley/claude_tools/refmatrix/workflow/review-output/i1b2-master-env-r1.log`, sorted
diff empty); none names a file of this branch. The skip is `test_repo_hooks_in_sync.py`'s
clone-only skip. {#lanes-body}

The verify set: RED's five files (`test_instruction_units`, `test_instruction_dispatch`,
`test_hooks_reproducible`, `test_hook_wiring`, `test_repo_hooks_in_sync`); the importers of
`refmatrix.instructions` or of `tests/instruction_units_support` (`test_context_cost`); every
test file that renders hooks or the packaged layer, since the packaged units now compile into
every project (`test_agent_env`, `test_compaction_handoff`, `test_derive_stamp`,
`test_docs_hooks_target`, `test_learn_toggle_hook`, `test_rewriter_wrapper_resolution`,
`test_savestate_mtype`, `test_search_hooks`, `test_stm_rationale_capture`,
`test_suite_runs_from_any_checkout`, `test_sync_and_extras`, `test_task25_1_recall_budget`,
`test_task3_6_r9_remedy`, `test_hooks`); the guards (`test_tmp_root_census`,
`test_suite_discipline`, `test_docs_generated`, `test_mock_registry_coverage`,
`test_deferrals_clean`, `test_wallclock_census`, `test_budget_outcome_census`,
`test_verb_parity`, `test_bug212_r4_red`, `test_gmd_lint_requires_version`). {#verify-set}

Also: `rmx install-hooks --check` from the dev venv in a sandbox project with this clone's
local units, after `--apply`: exit 0, `generated .claude/rmx-instructions.json (16 unit(s))`,
`generated .claude/rmx-instructions.prefilter`, every local unit `fixtures n/n ok`
(`i1c-green-check-run-3a436946.log`). `./scripts/lint-gmd.sh` (with `RMX_DEV_PYTHON`, a clone):
1365 files, **0 errors**, 92 warnings; parity 0 divergent (`i1c-green-lint-gmd-3a436946.log`);
with this summary added, 1369 files, **0 errors**, 92 warnings (`i1c-green-lint-gmd-final.log`).
`.claude/rmx-instructions.json` and the sidecar regenerated with `hooks.render_artifacts` +
`_install_artifacts` (what `--apply` runs); `hooks.check_artifacts(<clone>)` returns True.
{#checks}

## Mutations {#mutations}

RED's list plus the MultiEdit pair, each applied alone on a branch `mut-<name>` cut from
`3a436946` (one commit, script `i1c_mutants.py`, one exact replacement asserted per site), the
task branch restored by `git checkout` in its own command after each, `__pycache__` cleared
after the batch (0 left), the fix lines re-grepped on the task branch (4 of 4). Each ran
`test_instruction_units.py` + `test_instruction_dispatch.py` on the lane, 3:13 to 3:50 each: no
hang. The lead's record test fails in every run and is left out of the kill lists. **21 of 21
killed.** {#mut-how}

| # | mutation (alone) | sha | killed by (units file unless `dispatch::`) |
|---|---|---|---|
| M1 | D3 removed: a file tool's target is `cwd` | `6fe28737` | `test_first_denies_fire_and_pass[lead-writes-src]`, `[version-edit]`, `[commit-before-mutation]`; `dispatch::test_deny_who_where[file-tool]`, `[file-tool-reverse]`, `[file-tool-write-new-dir]`, `[relative-into-store]`, `[relative-out-of-store]` |
| M2a | `deploy-from-master`: the `pull --ff-only origin master` lookahead removed (4 sites) | `fff41a75` | `test_first_denies_fire_and_pass[deploy-from-master]`, `test_this_checkouts_local_units[deploy-from-master]` |
| M2b | `test-output-to-file`: `--collect-only` / `--co` dropped from `unless` | `8e7acbdf` | `test_packaged_unit_fixtures[test-output-to-file/pass[2]]`, `test_first_denies_fire_and_pass[test-output-to-file]` |
| M2c | `add-all-shared-tree`: `where: store` removed | `c42213bd` | `test_first_denies_fire_and_pass[add-all-shared-tree]`, `test_this_checkouts_local_units[add-all-shared-tree]` |
| M2d | `subagent-store-write`: `who: subagent` removed | `33cf54ed` | `test_first_denies_fire_and_pass[subagent-store-write]`, `test_this_checkouts_local_units[subagent-store-write]` |
| M2e | `release-branch-commit`: the boundary after `release` removed (2 sites) | `bcda4501` | `test_first_denies_fire_and_pass[release-branch-commit]`, `test_this_checkouts_local_units[release-branch-commit]` |
| M2f | `no-skipped-groups`: `\bnot\b` loosened to `not` | `0d687acb` | `test_packaged_unit_fixtures[no-skipped-groups/pass[0]]`, `test_first_denies_fire_and_pass[no-skipped-groups]` |
| M2g | `lead-writes-src`: `who: main` removed (2 binds) | `83f21504` | `test_first_denies_fire_and_pass[lead-writes-src]`, `test_this_checkouts_local_units[lead-writes-src]` |
| M2h | `commit-before-mutation`: `when: git-dirty` removed (2 binds) | `cc63fabe` | `test_packaged_unit_fixtures[commit-before-mutation/pass[0]]`, `[…/pass[1]]`, `test_first_denies_fire_and_pass[commit-before-mutation]` |
| M2i | `version-edit`: the `(?m)^\s*` anchor dropped (4 binds) | `e7acb4cd` | `test_first_denies_fire_and_pass[version-edit]`, `test_this_checkouts_local_units[version-edit]` |
| M3 | `version-edit`: MultiEdit dropped from `tool` (2 binds) | `e6a7a317` | `test_first_denies_fire_and_pass[version-edit]`, `test_this_checkouts_local_units[version-edit]` |
| O1 | `_who`: `agent:<type>` accepts any agent | `3f8a4664` | `test_packaged_unit_fixtures[commit-before-mutation/pass[3]]`, the twelve H1.b role cells' `pass[0]`, `test_first_denies_fire_and_pass[deploy-tree-edit]`, `[commit-before-mutation]` |
| O2 | `_when`: `git status` without the pathspecs | `519c1e1d` | `test_packaged_unit_fixtures[commit-before-mutation/pass[1]]`, `test_first_denies_fire_and_pass[commit-before-mutation]` |
| O3 | D3 without the nearest-existing-ancestor walk | `d40c6bf4` | `test_first_denies_fire_and_pass[lead-writes-src]`, `test_this_checkouts_local_units[lead-writes-src]`, `[version-edit]`, `dispatch::test_deny_who_where[file-tool-write-new-dir]` |
| O4 | D3 resolves a relative `file_path` against the process cwd (`abspath`) | `ced32ad7` | `test_packaged_unit_fixtures[commit-before-mutation/fire[0]]`, `[dispatch-deny-edit-no-store/fire[0]]`, `[…/pass[0]]`, `[dispatch-deny-edit-store/fire[0]]`, `[…/pass[0]]`, `test_this_checkouts_local_units[lead-writes-src]`, `[version-edit]`, `dispatch::test_deny_who_where[relative-no-store]` |
| O5 | `_input_matches` ignores `unless` | `03f5d6f2` | 11, among them `test_first_denies_fire_and_pass[test-output-to-file]`, `[commit-before-mutation]`, `test_planted_unit_fixture_fails[planted-pass-fires]` |
| O6 | the gate's once entry never suppresses | `3fa7580b` | `test_lead_writes_src_gate_passes_on_the_retry`; `dispatch::test_gate_once[*]` (5), `test_gate_never_denies_twice[no-store]` |
| O7 | `--root X` not followed | `cdbf5a69` | `test_first_denies_fire_and_pass[dev-rmx-live-store]`, `[subagent-store-write]`, `test_this_checkouts_local_units[dev-rmx-live-store]`, `dispatch::test_deny_who_where[root-flag-no-store]`, `[root-eq-flag-no-store]` |
| O8 | a leading `cd X` not followed (`shell_calls.calls`) | `1adf0df6` | `test_first_denies_fire_and_pass[dev-rmx-live-store]`, `[subagent-store-write]`, `[add-all-shared-tree]`, `test_this_checkouts_local_units[add-all-shared-tree]`, `[subagent-store-write]`, `dispatch::test_deny_who_where[cd-mkdtemp]`, `[cd-into-store]`, `[subshell-cd-no-store-then-ls]` |
| O9 | the `cwd` join left unnormalised | `dc5fcfba` | `dispatch::test_deny_who_where[relative-out-of-store]` |
| O10 | `_key_values` reads no `edits[*]` | `45a0ee7a` | `test_first_denies_fire_and_pass[version-edit]`, `test_this_checkouts_local_units[version-edit]` |

{#mutations-body}

## Real run {#real-run}

`i1c_real_run.py` (scratchpad; log `i1c-green-real-run-3a436946.log`), at `3a436946`: inside
the tests' own sandbox (`tests/sandbox_site/rmx_sandbox.py`: HOME, RMX_HOME and the hub
redirected; no live store touched), a throwaway store, this clone's `.claude/triggers/` copied
in, then the dev venv's `rmx install-hooks --no-briefing --no-agent-env --no-search --apply
--force --instructions PreCompact,SessionStart,InstructionsLoaded,PreToolUse,PostToolUse`
(exit 0; one generated PreToolUse dispatcher entry; 16 compiled units). Each envelope went
through that entry with `/bin/bash -c`, as Claude Code runs it: {#real-run-lead}

- `.venv-eval/bin/rmx sync`, main, store tree: `permissionDecision: deny`, reason
  `[rmx rule: dev-rmx-live-store]` + text; exit 0.
- Edit of `pyproject.toml`'s version line by a subagent: deny, `[rmx rule: version-edit]`.
- MultiEdit, the version line in `edits[0].new_string`, by a subagent: deny, `version-edit`.
- `.venv-eval/bin/python -m pytest -q -p no:cacheprovider 2>&1 | tail -5`: deny,
  `[rmx rule: test-output-to-file]`.
- The main session's Edit of `src/refmatrix/cli.py`: deny, `[rmx checklist: lead-writes-src]`;
  the same call again: stdout empty (allowed).

Ledger rows (`<store>/instructions/ledger.jsonl`): `denied` dev-rmx-live-store (Bash),
`denied` version-edit (Edit, agent a999), `denied` version-edit (MultiEdit, a999), `denied`
test-output-to-file (Bash), `gated` lead-writes-src (Edit), `suppressed_once` lead-writes-src
(Edit, cause `once`). `hook_failures.jsonl` absent for these six. {#real-run-body}

## Self-audit {#self-audit}

```
1 real:     i1c_real_run.py → the five denials, the gate's retry passing, 6 ledger rows (#real-run)
2 wiring:   test_first_denies_fire_and_pass[*], test_lead_writes_src_gate_passes_on_the_retry,
            test_this_checkouts_local_units[*] enter via the GENERATED PreToolUse dispatcher
            command (bash -c, prefilter sidecar included) after a real `rmx install-hooks --apply`;
            dispatch::test_deny_who_where[file-tool*|relative-*] likewise
3 census:   callers of what changed — _input_matches: _bind_fires (decide → fire, run_fixtures)
            and replay (instructions.py:1325; the ring drops `edits` (RING_DROPPED_KEYS), so
            replay is unchanged); effective_targets: _bind_fires only; file_target:
            effective_targets only. Units with where/when that D3 now judges on file tools:
            dispatch-deny-edit-{store,no-store}, lead-writes-src, version-edit,
            commit-before-mutation (all in the verify set, green); `where: path:` on a file
            tool now reads the file's directory (no unit uses it). Sibling outputs: compiled
            table + sidecar regenerated, --check clean; the CLI/MCP have no unit-level surface.
4 bound:    file_target: one isdir per missing ancestor (path depth), no I/O beyond stat.
            commit-before-mutation: one bounded git call per matching target (GIT_TIMEOUT_S 2 s,
            and the dispatcher budget, 9 s default, BudgetExceeded counted); its two binds are
            exclusive by tool. No other unit adds a call. Worst case for a tester's call: 2 s.
5 busy:     the units and D3 read no daemon; the real run had no daemon (down) and denied;
            beside a held writer: dispatch::test_deny_who_where[subagent-beside-held-writer]
            (I1.b3, in the verify set, green)
6 guard:    D3 fires on a file whose directory has no store while cwd has one; reached by any
            Edit/Write/MultiEdit envelope; test dispatch::test_deny_who_where[file-tool] (and
            the reverse); every who/where/when clause has a fire and a pass that differ only in
            that state, killed by M2c/M2d/M2g/M2h/O1/O2 (#mutations)
7 loud:     forced: ch-test-engineer's Edit in a project with no git → exit 0, stderr "Error:
            rules fire PreToolUse: unit commit-before-mutation: its `when:` state is unreadable:
            `git status … :(top) :(top,exclude)tests/` … exited 128: fatal: not a git
            repository", a hook_failures.jsonl row, an `error` ledger row (cause
            state-unreadable), and the next SessionStart prints "rmx rules: dispatcher failed 1
            time since … (last: …)" (i1c-green-real-run-3a436946.log)
8 handoff:  AC-7 / AC-11 replay record → the lead (brief #where); D4's second pattern → the
            replay; D5 (the script's removal) → the window-1 commit; runner / test-path
            literals → H1.d (named in practice.md #slots); release-branch-commit's promotion →
            risk 8 (h1b-r1-S4, OPEN); the failure noise in #flags → the lead (no bug id: agents
            allocate none)
9 measure:  "no prefilter literal every envelope here carries": the generated sidecar ERE under
            bash [[ =~ ]] against dev-tree envelopes — Read docs/, Bash ls, Grep, Edit of
            workflow/: rc=1 (no Python); git status: rc=0 (`git`); Edit of src/: rc=0 (`src/`).
            Control: the same ERE plus a bare `refmatrix` literal matches the Read (rc=0), so a
            false claim would read rc=0 on all six. Synthetic envelopes, not the ring (the
            replay is the lead's). Text sizes 209-402 B, read from the compiled table.
10 power:   RED's tests at 84a37478: every fire case "not denied with the unit's text (stdout
            '')" (i1c-red-84a37478.log); each mutant fails the test named for its reason
            (#mutations); the planted record cases are RED's and pass here
```

{#self-audit-body}

## Flagged for the lead {#flags}

1. **`commit-before-mutation` counts a dispatcher failure for every `ch-test-engineer` file
   change outside a git repository** (a scratch file under the scratchpad or `/private/tmp`):
   `git-dirty` exits 128 there, `_when` raises `StateUnreadable`, the call is allowed and
   counted, and the next SessionStart reports it (forced in #real-run, self-audit 7). It is
   correct fail-closed behaviour under I1.b1's contract, but it will be noise: the test
   engineer writes scratch files often. A text exclusion of temp roots is not possible here
   (RED's own fire cases live under pytest's `/private/tmp/pytest-of-<u>/`). Options for the
   lead: `git-dirty` reads "not a git repository" as a definite clean state (a src change to
   `_when`, I1.b1's contract), or accept the noise until H1.d's `test-paths`. Not worked
   around. {#flag-noise}
2. **`deploy-tree-edit`, `deploy-venv-editable`, `push-from-deploy` and `deploy-from-master`
   are this user's** (`/Users/tholley/…`, `~/refmatrix`; trap 7 allows it). A file tool's
   `~/refmatrix/…` path is not matched: Claude Code sends absolute paths. A session started
   inside the deploy tree is not covered (risk 3). {#flag-user}
3. **`version-edit` fires on any Edit whose `new_string` carries the version line**, even
   unchanged context around another edit of `pyproject.toml`; its `Instead:` line says to keep
   the line out of the edit. A pattern cannot compare `old_string` with `new_string`. {#flag-version}
4. **`no-store-export`'s `export` form fires for any value**, `<mkdtemp>` included: the spec's
   R004 row is the export itself. {#flag-export}
5. **The test-run head** (`pytest` / `python -m pytest` in command position, after env
   assignments and an `env|time|nice|timeout|caffeinate|lockf` wrapper) does not see a run
   inside `bash -c "…"` or behind another wrapper (`uv run`, `sudo`). {#flag-head}

{#flags-body}

## The fold (L288 P1-P9, flag 1, L289) {#fold}

rel: implements -> [[instruction-replay#pattern-bugs]]

On RED's fold `28d202b8` (tests `7331d5b7`), merged by fast-forward. Build commit `0095d77e`.
{#fold-lead}

- **P1, `shell_calls.command_view`.** This is the one place that builds the text every
  `command` bind is matched against. `instructions._input_matches` applies it, so the
  dispatcher, the fixture runner and replay all read the same view.
  - Heredoc bodies are dropped, except one fed to `sh|bash|zsh`, which is read as commands in
    `( … )`.
  - A quoted string becomes one opaque word: its quotes stay, and its spaces and shell
    operators become `\x1f`. Argument patterns (`-k "not slow"`, a quoted pip target, a quoted
    assignment value) still read it, but it can never open a command position or read as a
    pipe.
  - The argument of `sh|bash|zsh -c` or `eval`, and a `$( … )` inside double quotes, are read
    as commands.
  {#fold-p1}
- **P5, `instructions._unresolved` / `FRESH_DIR`.** An unfollowed `cd $B`, where `B` was
  assigned in the same command from `$(mktemp …)` or `$(cat …)`, is a fresh directory. `where`
  reads it as no store, and `when` as not applicable. Any other unfollowed `cd` is judged at
  the envelope's `cwd`. {#fold-p5}
- **Flag 1, `NotARepository`.** `_git` raises it on exit 128 with `not a git repository`.
  `_when` reads it as the state not holding, and counts nothing. Every other git failure is
  still counted. {#fold-flag1}
- **L289 (2), the cause order.** A `when:` failure now reads
  `<unit>: git exit <n>: <last stderr line>; `git …` in <dir>`. The timeout, could-not-run and
  budget forms also lead with git's outcome. {#fold-cause}
- **Units:**
  - P2 `deploy-from-master`: `-q` / `--quiet` anywhere among the pull's flags, then a
    redirect or pipe.
  - P3 `add-all-shared-tree`: a bare `-A` / `--all` / `.` / `-u` fires; one followed by a
    pathspec passes.
  - P4 `no-store-export`: the value rules and the last-word destination rule.
  - P6: every head's assignment and path prefix exclude `;` and `=`.
  - P7 / P8: help and version pass.
  - P9: `version-edit`'s `who: subagent` Bash bind.
  - The under-matches and carve-outs of L289 (4), (5) are stated in the units' comments.
  {#fold-units}

Real run, at `0095d77e` (`i1c-fold-green-real-run-0095d77e.log`):
- `git -C ~/refmatrix pull -q --ff-only origin master 2>&1 | tail -3` is allowed;
  `pull -q origin master` is denied.
- `B=$(mktemp …); …; export REFMATRIX_ROOT=$B/p/.refmatrix` is allowed;
  `export REFMATRIX_ROOT=$PWD/.refmatrix` is denied.
- A heredoc naming pytest fed to `cat` is allowed; the same heredoc fed to `bash` is denied
  (`test-output-to-file`).
- `bash -c "rmx sync"` from a subagent is denied (`subagent-store-write`).
- The earlier four denials and the gate's retry are unchanged.
- The tester's Edit outside any repo now counts no failure, and the next SessionStart reports
  nothing.
{#fold-real-run}

| fold mutant (alone, on `0095d77e`) | sha | `tests/test_instruction_units.py` |
|---|---|---|
| V1 no view (`_input_matches` reads the raw command) | `188e254d` | killed: `test_first_denies_fire_and_pass[dev-rmx-live-store]`, `[subagent-store-write]`, `[test-output-to-file]`, `[no-skipped-groups]` |
| V2 no unmask of `-c` / `eval` | `e459232c` | killed: the same four |
| V3 a shell-fed heredoc masked | `0156e3e3` | killed: `[dev-rmx-live-store]`, `[subagent-store-write]`, `[test-output-to-file]` |
| V4 quotes blanked (content dropped) | `2e4a969c` | killed: `[no-store-export]`, `[deploy-venv-editable]`, `[version-edit]`, `[no-skipped-groups]`, `test_packaged_unit_fixtures[no-skipped-groups/fire[2]]`, `test_this_checkouts_local_units[deploy-venv-editable]` |
| V5 no `$( … )` unmask inside double quotes | `0d55a19c` | **survived** (203 passed): no case |
| P5a no fresh-dir resolution | `d132e770` | killed: `[dev-rmx-live-store]` |
| P5b an unresolved `cd` read as no target | `7ae6119f` | killed: `[dev-rmx-live-store]` |
| F1 `not a git repository` counted | `290ff51f` | killed: `[commit-before-mutation]`, `test_commit_before_mutation_git_state[no-repo]` |
| F1b every git failure not applicable | `70b6324b` | killed: `test_commit_before_mutation_git_state[corrupt-config]` |
| C1 the cause in the old order | `d889e102` | **survived** (203 passed): the corrupt-config case does not read the text |
| W1 `_when`'s fresh-dir branch removed | `be796646` | **survived** (203 passed): no case |

{#fold-mutations}

## The fold, batch 2 (L290, L294) {#fold2}

bsd-i1c's r1 (`workflow/bullshit/2026-11-26-1520-i1c-r1-6a2f837b.md` in the dev tree) as
ruled by L290. These are built on RED's batch-2 cases `b4d801e3` and survivor kills `2779c591`, merged at
`fbfa481b`. Build commit `364734f5`, plus `4760aeca`: on the lane, a slot user cannot enter
`/private/tmp/claude-501`, so an unenterable destination now counts as no work tree;
`effective_targets`' dead `command_ere` path is also removed. Batch 1's masked text view
(`command_view`) is gone, converted as L290 (2) asks. {#fold2-lead}

- **S1, one walk (`shell_calls._segments`, dispatch mode).** It does all of the following:
  - the quoted argument of `sh|bash|zsh -c` or `eval`, and a heredoc fed to a shell, are
    parsed as commands;
  - a `PIPE` marker lets a call's text carry the rest of its pipeline (`| tee <file>`);
  - a redirect's `&` (`2>&1`, `&>`) does not split a command;
  - an unquoted `$( … )` stays in its word, and its commands are parsed too;
  - each word has a VIEW that masks its quoted part. The mask is `\x07`, because `\x1f` is
    whitespace to `\s`.

  The milestone capture's non-dispatch walk reads what it always read. In `instructions`,
  `command_calls`, `_command_hits` and `_call_target` judge a `command` ERE and its `unless`
  per parsed call, and the call is its own target. Replay reads per call too. The heads anchor
  at the call's start. {#fold2-s1}
- **S2:** a `when` state option, `others`, leaves the edited file out of the dirty set as an
  absolute `:(exclude)` pathspec (L294 (1)). `commit-before-mutation` binds `src/` edits for
  `ch-test-engineer` and `ch-bsd`, and its fixtures are reshaped (L294 (2)). {#fold2-s2}
- **S3:** a new `when` state, `copy-into-worktree`. The destination is the call's last word,
  judged at its nearest existing ancestor (L294 (3)). The state holds when that work tree
  differs from the `.refmatrix` source's. A variable destination passes (L294 (4)). `rsync` is
  added to the bind. {#fold2-s3}
- **M4, M5:** `path:` globs expand `~` with the dispatcher's HOME. `push-from-deploy`,
  `deploy-from-master` and `deploy-venv-editable` judge each call's own directory, one bind per
  home spelling. The `$HOME` and `--git-dir=` spellings are matched in the call's text. The
  deploy tree's subdirectories are not covered. {#fold2-m}
- **B1:** the pull exception ends at end of text, an operator, a pipe or a redirect. **M3:**
  `-m 'not …'`. **G1-G3:** unchanged and kept (`expanduser`, None with no `cwd`, `unless` on
  the matched values). {#fold2-rest}

{#fold2-body}

Verify on `4760aeca` (`i1c-fold2-green-4760aeca-v{A,B,C}.log`):

| shard | result |
|---|---|
| vA: units, hooks | 290 passed |
| vB: dispatch, hook rendering, the `shell_calls` and `instructions` importers | 239 passed, 1 skipped |
| vC: the other hook-rendering files, the guards | 3 failed, 813 passed, 1 xpassed |

The three vC failures are not this branch's:
- bug-297. Its E lines are identical to master `29b877fb`.
- `test_task3_6_r9_remedy` twice. Master's `bf4bee08` moved the plan file this test reads;
  the file is absent on master too.

Real run on `4760aeca` (`i1c-fold2-green-real-run-4760aeca.log`):
- Allowed: the transcript deploy pulls, and a `-F -` heredoc commit whose body names
  `git add -A`.
- Denied: `git add -A` in the store tree.

Batch-2 mutants (lane, one file each, on `4760aeca`):
- Killed: S1a (ERE on the raw line), S1b (`unless` on the raw line), S1c (no pipeline join),
  S1d (no `-c` / `eval` unwrap).
- 19 mutants were run: 16 killed, 3 survived. S3a was dropped because it is the same change
  as S3b.
{#fold2-verify}

| batch-2 mutant (alone, on `4760aeca`) | sha | result (`test_instruction_units.py`; X6 and X11 on `test_instruction_dispatch.py`) |
|---|---|---|
| S1a: the ERE matched on the raw line | `4f17b1a5` | killed, 19 failing tests across 9 units |
| S1b: `unless` read on the raw line | `d1342a52` | killed: `[test-output-to-file]` (M2) |
| S1c: no pipeline join | `16cdadb9` | killed: `test-output-to-file/pass[0]`, `[test-output-to-file]` |
| S1d: no `-c` / `eval` unwrap | `58afb04d` | killed: `[dev-rmx-live-store]`, `[subagent-store-write]`, `[test-output-to-file]`, `[no-skipped-groups]` |
| S1e: a shell-fed heredoc not parsed | `f9ab5c4a` | killed: `[dev-rmx-live-store]`, `[subagent-store-write]`, `[test-output-to-file]` |
| S1f: a redirect's `&` splits the command | `9c765b91` | killed: `test-output-to-file/pass[0]`, `[test-output-to-file]` |
| S1g: an unquoted `$( )` splits its word | `2d92ef0d` | killed: `[no-store-export]` |
| S1h: the mask is `\x1f` | `e7987391` | killed: `[add-all-shared-tree]` |
| B1: no end anchor after `master` | `dd035717` | **survived**: no case has a suffix after `master` |
| S3b: a same-work-tree copy fires | `cfabf67b` | **survived**: no same-tree pass case |
| S3c: no nearest-ancestor walk | `182eabd6` | killed: `[no-store-export]`, `test_this_checkouts_local_units[no-store-export]` |
| S2a: `others` ignored | `6541d462` | killed: `commit-before-mutation/pass[3]`, `[commit-before-mutation]` |
| S2b: no `ch-bsd` binds | `3e7a97f2` | killed: `commit-before-mutation/fire[2]`, `[commit-before-mutation]` |
| M4: `~` not expanded in `path:` | `68d7b7a2` | killed: `[deploy-venv-editable]`, `[push-from-deploy]`, `[deploy-from-master]` (and 2 local) |
| X2 (bsd): `unless` reads every value | `4b3f7d02` | killed: `dispatch-deny-multiedit-unless/fire[0]` |
| X6 (bsd): no `expanduser` | `b6618103` | killed: `test_file_target_edges[home-expanded]` |
| X11 (bsd): joined to the process cwd | `8418e94d` | killed: `test_file_target_edges[relative-no-cwd]` |
| C1: the cause in the old order | `4e221fe5` | killed: `test_commit_before_mutation_git_state[corrupt-config]` |
| W1: `_when`'s fresh-dir branch removed | `8416b53c` | **survived**: under S2 the Bash bind needs a `src/` path, so RED's `… sed -i … x.py` case never reaches `when` |

{#fold2-mutations}

### The three survivors, killed (red-i1c `c3a099bb`, `2ca4544e`) {#fold2-survivors}

Merged at `9a1a5fc8`, which adds tests only: `src/` and `.claude/` are unchanged since `4760aeca`.
`tests/test_instruction_units.py` on `9a1a5fc8` passes: 208 passed
(`i1c-fold5-green-9a1a5fc8-units.log`). Each survivor was re-applied on `9a1a5fc8`:

| mutant | sha | result |
|---|---|---|
| B1: no end anchor | `961bedc6` | killed: `test_first_denies_fire_and_pass[deploy-from-master]`, the fire `pull --ff-only origin master task-x` |
| S3b: a same-work-tree copy fires | `33facdf8` | killed: `test_first_denies_fire_and_pass[no-store-export]`, the pass `cp -R .refmatrix ./store-backup` |
| W1: `_when`'s fresh-dir branch removed | `a225b18e` | killed: `test_first_denies_fire_and_pass[commit-before-mutation]`, the pass with a `src/` path |

All 19 batch-2 mutants are now killed. {#fold2-survivors-body}

### Final verify, on `22c1a652` {#final-verify}

| run | files | result |
|---|---|---|
| `i1c-final-22c1a652-vAB.log` | the I1.c test files and the importers of `instructions.py` and `shell_calls.py` | 529 passed, 1 skipped |
| `i1c-final-22c1a652-vC.log` | the hook-rendering files and the repo guards | 3 failed, 813 passed, 1 xpassed |

All three failures are known on master:
- `test_gmd_lint_requires_version` is bug-297. Its E lines are identical to master `29b877fb`.
- `test_task3_6_r9_remedy` (two tests) is bug-345. The E line is the same `FileNotFoundError`
  on `workflow/plans/plan-3-verbs-parity-tasks/task-3.7-verb-it-backlog.md`. Master fixes it at
  `d4680cb3`. This branch did not merge master: master's 92 commits since the merge base also
  change `instructions.py` and `shell_calls.py`, so that merge is the lead's.

{#final-verify-body}

## Fold 3 (L302: bsd-i1c c-B1, c-B2, M-2) {#fold3}

On red-i1c's fold-3 cases `751a0e66` (notes `4d266461`), merged at `e87ade0c`. Build commits
`16ca603f` and `2aef28ec`. {#fold3-lead}

- **c-B1.** In dispatch mode the walk gives each group its closer segment: a `)` (and the end
  of an unwrapped `-c` / `eval` argument), `}`, or `done`, together with the group's
  redirects. `shell_calls.calls` records the groups each call runs inside, and which group a
  closer closes.
  - `instructions.command_calls` returns (call, text, context). The context adds every
    enclosing group's redirects and pipeline. `unless` reads the context; the command ERE
    reads only the call's own text.
  - A call that pipes into another command inside its group reads only its own pipeline. So
    `( pytest | tail -5 ) > x.log` (the tail is filed, not the run) still fires (RED fire[26]).
  {#fold3-b1}
- **c-B2.** In `dev-rmx-live-store`, `--help`, `-h`, `--version` and `-V` anywhere in the
  call's own words pass, and so does `version` after any subcommand path. A `-h` in a later
  command of the pipe (`| sort -h`) does not count. Accepted under-match: `version` as a plain
  argument passes. {#fold3-b2}
- **M-2.** Mutated as M2 below. {#fold3-m2}

| fold-3 mutant (alone, on `2aef28ec`, `tests/test_instruction_units.py`) | sha | result |
|---|---|---|
| G1: no group context | `6a67aae9` | killed: `[test-output-to-file]` |
| G2: no `)` closer segment | `8562a23a` | killed: `[test-output-to-file]` |
| G3: `}` not a closer | `714149a3` | killed: `[test-output-to-file]` |
| G4: `done` not a closer | `e4408cd8` | killed: `[test-output-to-file]` |
| G5: `unless` reads the text, not the context | `2768f88a` | killed: `[test-output-to-file]` |
| G6: a piped call reads its group too | `afbeaa1a` | killed: `[test-output-to-file]` (fire[26]) |
| H1: help passes only right after `rmx` | `14460fda` | killed: `[dev-rmx-live-store]` |
| H2: help read anywhere in the line | `217b6c37`; re-applied on `702760fd` as `8a9aa572` | survived on `2aef28ec`; then killed by red-i1c `8ed09594`, fire[28] `.venv-eval/bin/rmx sync 2>&1 \| sort -h` (`i1c-fold7-mut-H2-green.log`) |
| M2: no `$( )` inside double quotes | `1ef0724a` | killed: `[dev-rmx-live-store]`, `[test-output-to-file]` |

Verify on `2aef28ec`:
- `i1c-fold3-final-2aef28ec-vAB.log`: 529 passed, 1 skipped.
- `i1c-fold3-final-2aef28ec-vC.log`: 3 failed, 813 passed, 1 xpassed. The failures are
  bug-297 (its E lines are identical to master `29b877fb`) and bug-345 (`test_task3_6_r9_remedy`
  x2, the same `FileNotFoundError` as master's row).

Real run (`i1c-fold3-green-real-run-2aef28ec.log`), through the generated PreToolUse command:
- Allowed: `( … pytest -q ) 2>&1 | tee x.log`, `{ cd .; pytest -q; } > x.log 2>&1`,
  `for … do pytest -q $f; done 2>&1 | tee x.log`, and
  `.venv-eval/bin/rmx install-hooks --help 2>&1 | sed -n 1,40p`.
- Denied: `( pytest -q | tail -5 ) > x.log` and `.venv-eval/bin/rmx install-hooks --apply`.
- No failure was counted.

{#fold3-body}

After merging red-i1c's `8ed09594` at `702760fd` (tests only), `tests/test_instruction_units.py` passes:
208 passed (`i1c-fold7-green-702760fd-units.log`). Fold 3 is 9 of 9 killed. {#fold3-h2}

## Integration with master `d14c2be7` (L312, L313) {#integration}

rel: implements -> [[ledger-rulings]] {rows: "L312, L313"}

- Merge `360e7b2f`: `tests/test_instruction_dispatch.py`'s one conflict was resolved
  mechanically. Both sides' new tests are kept whole, each closed by the shared else-tail.
- The marker/once paths from I1.b3 fold 2 were auto-merged. Only `lead-writes-src` uses them;
  its gate-then-suppressed-retry is unchanged.
- Y8, L312 (3), at `67bd8bc0`: a call's text keeps its leading `NAME=value` words
  (`Call.assign_view`).
  - Seen failing at `360e7b2f` (`i1c-integ-seen-360e7b2f.log`): `[assignment-into-store]`
    "AssertionError: no deny: stdout empty; stderr ''".
  - Mutant Y8i `ce2b6e0c` (`i1c-integ-mut-Y8i.log`): killed by `[assignment-into-store]`.
  - `[assignment-hits-its-command]` cannot kill it: it expects nothing, and without the
    retired fallback nothing fires either way.
- L313: `_command_hits` also reads the bare command text, so a head anchored at the command
  still reads an assignment-led call. red-i1c's mutant `2f012ccc` is killed by push-from-deploy
  fire[8] and add-all-shared-tree fire[19].
- Verify:
  - On `0d9ec4b1`: vAB 636 passed, 1 skipped, 1 xpassed; vC 1 failed (bug-297), 768 passed.
  - On `9a5de452`: the same counts (`i1c-integ-9a5de452-v{AB,C}.log`).
  - bug-297's E lines are identical to `full-0870-85b53d9d`. bug-345 is gone.

{#integration-body}

## Fold 4 (L320: bsd-i1c c2-B1, c2-S1, c2-M1, c2-M2) {#fold4}

rel: implements -> [[ledger-rulings]] {rows: "L320"}

Build `72aeda24`. red-i1c's cases are at `36763d9c` and `1a75b2a2`, merged as `0eb7a12b` and
`a3dc8eca`.
- **c2-B1:** in dispatch mode, `NAME()` / `function NAME` is a function definition, not a
  subshell. The head is dropped and its `{ … }` body is read as calls.
- **c2-S1:** in dev-rmx-live-store, `--help` / `--version` count anywhere in the call's own
  words; `-h` / `-V` count only as its last own word. The unit states the under-match
  `rmx grep … -h`.
- **c2-M1:** test-output-to-file's `unless` reads the run's first stage only: `| tee` as the
  first pipe, or a redirect before any pipe, the group's included. Non-group
  `pytest | tail -5 | tee x.log` fires as well (same class; red-i1c fire[28]).
- **c2-M2:** a `REFMATRIX_ROOT` / `--root` holding a `$` goes to P5's `_unresolved`, so it is
  judged at the envelope's cwd. A direct `$(mktemp …)` / `$(cat …)` root is fresh.
- **Found while probing c2-M2:** in dispatch mode, a double-quoted `$( … )` ended the call
  mid-word. So `REFMATRIX_ROOT="$(pwd)/.refmatrix" .venv-eval/bin/rmx sync` had a command word
  no head matched. It now stays one word, and red-i1c pins it with fire[34].

The red-i1c cases failed at `9a5de452`'s src for their named reason (`i1c-fold8-red.log`,
`i1c-fold9-red.log`).

| mutant (alone, `tests/test_instruction_units.py`) | sha | result (log) |
|---|---|---|
| B1: no function definition read | `a8cb5e92` | killed, 3 failed: find-from-root fire[10], add-all-shared-tree fire[20]/[21], dev-rmx-live-store fire[29] (`i1c-l320-mut-B1.log`) |
| S1: `-h` anywhere again | `e3b3e5b4` | killed: dev-rmx-live-store fire[30] `rmx grep -h store_lock src/` (`i1c-l320-mut-S1.log`) |
| M1: `unless` reads any stage | `466de428` | killed: test-output-to-file fire[27] `{ pytest -q; } 2>&1 \| tail -5 \| tee x.log` (`i1c-l320-mut-M1.log`) |
| M2: unresolved root not failed closed | `7620388f` | killed: dev-rmx-live-store fire[33] `REFMATRIX_ROOT=$X … rmx sync` (`i1c-l320-mut-M2.log`) |

Each E line reads "not denied with the unit's text (stdout '')".

Focused verify (L318) on `a3dc8eca` (`i1c-l320-verify-a3dc8eca.log`): the five I1.c files plus
the ten guards. Result: 1 failed (bug-297), 749 passed, 1 skipped. bug-297's 22 E lines are
identical to `full-0870-85b53d9d`. {#fold4-body}
