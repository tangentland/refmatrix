---
gmd: "0.1"
id: task-24.7-red-notes
title: "Task 24.7 RED notes: distribution, the tests, the E line each fails on at base, the pin, the spec issues"
tags: [task, plan-24, red, mod, distribution, marketplace]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-06
  updated: 2026-12-06
---

# Task 24.7 RED notes {#root}

rel: implements -> [[agent-brief-red-247]]
rel: evidence-for -> [[task-24.7-distribution#red-list]]
rel: depends-on -> [[task-24.6-red-notes#tests]]
rel: depends-on -> [[mod-probe-batch6-results#results]]
rel: depends-on -> [[task-24.7-distribution#red-rulings]]

Branch `red-247`, base master `d18969b6` (24.6 merged); the tests' head is `3f7134b0` (this file is
committed after it). No `src/` and no `mod/src/` code. Written: `tests/test_mod_operator.py` (new,
the operator command); tests added to `tests/test_modgen.py`, `test_mod_gates.py`,
`test_verb_parity.py` (`_INTERNAL_SEED` + 3), `test_verb_host_http.py`, `test_instruction_units.py`,
`mod/tests/client.test.ts`, `mod/tests/handshake.test.ts`; three rows in
`workflow/test_mock_registry.md`. No existing test is edited beyond the seed. Amendment A1
(`#a1`) adds D6's and D7's tests at `386c74b6`. {#summary}

## Orient {#orient}

- Memory recall on 24.7, the load order and the marketplace: nothing. The brief's
  `reference_claude_code_mod_load_precedence_2_1_337` (and the spec's `..._probe_facts_2_1_337`)
  is not in the memory dir; `reference_claude_code_mod_probe_facts` (2.1.304, `#dup`: the first
  of a name wins) and its 2.1.332 amendment are.
- Context: `modgen.render` / `check` / `_stale_files` (keys relative to `mod/`, paths reported as
  `mod/<rel>`); `upgrade.deploy_root` (`$RMX_DEPLOY_ROOT` else `~/refmatrix`, resolved, only with a
  `pyproject.toml`); `compose.Backup` (`save(rel, data, backup_dir)` writes `<dir>/<name>.<stamp>`);
  `verbs.INTERNAL_CLI` (`("switch",)` the operator precedent); `telemetry.log_mod_verb` and
  `verbs_host.py:768` (the d8 fields, built); `discovery._store_walk`; `hub.global_store_root`.
- Bug registry by mechanism: bug-199's `_atomic_write_text` (temp file + `os.replace`) is the
  shape R3's write needs; bug-008 (refusing to write a user-global file from a foreign tree) is
  the sibling of R3's "never the tree the command runs from". Nothing on a marketplace or a
  rendered manifest.
- Probes, read-only, in the scratchpad under a scratch `CLAUDE_CONFIG_DIR` and `HOME` (no plugin
  install, no settings edit on this machine), 2.1.337: `claude plugin validate --json` on a copy
  of the root with a marketplace and `.claude/`, and `claude plugin tag --dry-run` on a committed
  copy (issues 4 and 6 quote them). {#orient-body}

## Tests, the predicted and the exact E line at base {#tests}

Python: `workflow/review-output/red-247-a-3f7134b0.log` (lane B, `rmxtest4`, 45 nodes: 44
failed, 1 passed; the one is the pin, row 19). TS: `workflow/review-output/red-247-ts-3f7134b0.log`
(`claude plugin test mod` on a `git archive` of `3f7134b0` in the scratchpad, scratch config: 113
tests, 110 pass, 3 fail). Every E line below is quoted from those logs. {#tests-lead}

| # | node | predicted | exact at base |
|---|---|---|---|
| 1 | `tests/test_mod_gates.py::test_the_marketplace_validates_and_names_rmx` | `AssertionError: no .claude-plugin/marketplace.json at the repo root` | the same |
| 2 | `::test_the_marketplace_entry_is_rmx_from_mod_at_the_release_version` (q3; was `..._with_no_version`) | `FileNotFoundError: … .claude-plugin/marketplace.json` | `FileNotFoundError: [Errno 2] No such file or directory: '<worktree>/.claude-plugin/marketplace.json'` |
| 3 | `tests/test_modgen.py::test_render_holds_the_manifest_and_version_ts_at_the_release` (+ q3's marketplace) | `KeyError: '.claude-plugin/plugin.json'` | the same |
| 4 | `::test_check_fails_naming_a_version_file_at_another_version[plugin.json, version.ts, version.ts-format, marketplace.json]` | `AssertionError: a plugin.json at 0.0.0 passed modgen --check (exit 0)` | that line for `plugin.json`; `a version.ts at 0.0.0 …`, `a version.ts in another format …`, `a marketplace.json at 0.0.0 passed modgen --check (exit 0)` for the others |
| 5 | `::test_a_release_bump_changes_exactly_the_version_files` (q3: three files; was `..._the_two_version_files`) | `TypeError: render() got an unexpected keyword argument 'release'` | the same |
| 6 | `tests/test_mod_operator.py::test_enable_adds_the_deploy_mod_to_the_user_env_and_keeps_other_keys[plain, mode-0600, symlinked]` | `Error: No such command 'mod'.` (exit 2) | `AssertionError: rmx mod enable: exit 2` … `Error: No such command 'mod'.` (all three) |
| 7 | `::test_enable_appends_after_an_existing_entry_with_os_pathsep` | the same | the same as 6 |
| 8 | `::test_enable_backs_up_first_and_prints_the_diff_and_dry_run_writes_nothing` | the same | `AssertionError: rmx mod enable --dry-run: exit 2` … `Error: No such command 'mod'.` |
| 9 | `::test_a_second_enable_writes_nothing[by-enable, tilde-spelled]` | the same | the same as 6 (both) |
| 10 | `::test_disable_restores_the_previous_value[absent, other-entry, other-env-keys]` | the same | the same as 6 (all three: the `enable` before the `disable`) |
| 11 | `::test_enable_under_the_dev_tree_interpreter_writes_the_deploy_tree` | the same | the same as 6 (its fixture check, "the child imports this checkout", passed first) |
| 12 | `::test_enable_refuses_and_writes_nothing[no-deploy-tree, no-mod-manifest, not-a-json-object]` (A1 renamed it, `#a1`) | the same | `AssertionError: rmx mod enable: exit 2` … `Error: No such command 'mod'.` / `assert 2 == 1` (all three) |
| 13 | `::test_the_settings_file_follows_claude_config_dir` | the same | `AssertionError: rmx mod status --json: exit 2` … `Error: No such command 'mod'.` |
| 14 | `tests/test_verb_parity.py::test_internal_cli_is_exactly_the_seeded_set_and_quotes_the_decision` | `AssertionError: [('mod', 'disable'), ('mod', 'enable'), ('mod', 'status')]` | the same |
| 15 | dropped (batch 6 row 22: the inline copy wins in every scope; `#rev-batch6`) | - | - |
| 16 | `tests/test_mod_operator.py::test_status_lists_an_enabled_marketplace_rmx[user, project, local]` | `Error: No such command 'mod'.` | the same as 13 (all three) |
| 16b | `::test_status_shows_a_settings_file_that_turns_the_inline_copy_off[project, user]` (L500 q7, N6: the status line; A1 adds `local`, `#a1`) | not in the list | the same as 13 (both) |
| 17 | `tests/test_modgen.py::test_check_refuses_a_plugin_tree_beyond_the_hooks_module[rules, CLAUDE.md, skills, commands, agents, mcp-json, hooks-entry]` | `AssertionError: a copy with mod/rules/x.md passed modgen --check (exit 0)` | that line for `rules`; `a copy with mod/src/CLAUDE.md`, `mod/skills/x/SKILL.md`, `mod/commands/x.md`, `mod/agents/x.md`, `mod/.mcp.json`, `mod/hooks/hooks.json passed modgen --check (exit 0)` for the others |
| 18 | `mod/tests/client.test.ts` › every request carries `X-Rmx-Mod-Version` (`MOD_VERSION`) and `X-Rmx-Mod-Provenance`: sync, submit and poll | `expected header X-Rmx-Mod-Version, received undefined` | `AssertionError: expected header X-Rmx-Mod-Version on rmx_context, received undefined` |
| 19 | `tests/test_verb_host_http.py::test_the_mod_headers_land_in_the_requests_cli_log_row` | none: passes at HEAD | passes (the pin; `#pin`) |
| 20 | `mod/tests/handshake.test.ts` › provenance › the provenance header is the copy's plugin id once known (rmx@inline / rmx@tangentland), `unknown` before (q5) | `expected X-Rmx-Mod-Provenance 'rmx@inline', received undefined` | `AssertionError: expected X-Rmx-Mod-Provenance 'unknown' before tool.describe, received undefined` (both; the handshake's own requests fail first) |
| 21 | `tests/test_mod_operator.py::test_status_json_reports_the_newest_version_and_provenance_per_session[store-and-global, no-store-no-rows]` | `Error: No such command 'mod'.` | the same as 13 (both) |
| 22 | `::test_status_json_reports_the_env_the_deploy_version_and_the_options[present, no-deploy-tree, no-mod-manifest]` | the same | the same as 13 (all three) |
| 23 | `tests/test_instruction_units.py::test_the_release_skill_carries_the_mod_steps` (q4: `claude plugin tag`) | `AssertionError: #checklist-deploy does not name 'rmx mod status'` | `AssertionError: #checklist-deploy does not name ['rmx mod status']; #checklist-release does not name ['modgen --write', 'claude plugin tag'];` |
| 24 | `tests/test_mod_gates.py::test_claude_plugin_tag_names_rmx_v_the_release_and_reads_the_marketplace_entry` (L500 q4: the tag step) | not in the list | `AssertionError: claude plugin tag read no marketplace entry at 0.91.0: …` (the `Tag: rmx--v0.91.0` line already passes on `plugin.json` alone) |
| 25 | `tests/test_mod_gates.py::test_claude_plugin_test_passes_every_ts_test_file` (the TS gate, unchanged) | not in the list | `AssertionError: claude plugin test mod: exit 1` (rows 18 and 20) |

{#tests-table}

### The pin and the planted cases {#pin}

- Row 19 passes at base by design (24.2 built the host half). Its must-fail case: the header-less
  row checked against the sent values: `E AssertionError: mod_version is None, the request sent
  '0.0.0-red247'` (both fields reported; the test asserts two problems).
- Planted inside REDs, so each check is seen to fire: row 1 runs the same report check on a copy
  whose entry names `./nope` (`the report read no file of the rmx entry's source`); row 24 tags a
  copy whose entry is at 0.0.0 and needs exit 1 with `Version mismatch`; row 23's checker reports a
  release checklist that tags before it renders; rows 4 and 17 run `--check` on a fresh copy first
  (the control: exit 0) and then on the planted one. {#pin-body}

## Spec issues for the lead {#issues}

1. **Names changed by L500.** Row 2 asserts the entry's `version` is the release (q3), named
   `..._at_the_release_version`; row 5 says "exactly the version files" (three, q3). Row 15 is not
   written (row 22). Two rows added: 16b (N6's status line) and 24 (q4's tag step).
2. **Where the marketplace renders (q3).** `render()`'s keys are relative to `mod/`, so the root's
   marketplace is pinned as `../.claude-plugin/marketplace.json`: `--write` and `--check` act at
   `<--mod-dir>/../.claude-plugin/marketplace.json`, rendered from the committed file at `REPO` with
   the `rmx` entry's `version` set, in plugin.json's format (`json.dumps(indent=2,
   ensure_ascii=False)` + newline). The spec names no key, location or format.
3. **R7's missing `pyproject.toml` has no test.** `release` is read from `REPO`, fixed by the
   module's location; only a patch of `modgen.REPO` reaches it.
4. **AC-1's `./nope` exit 1 is wrong on 2.1.337.** `claude plugin validate --json` on a marketplace
   whose entry names a missing source exits 0 with `errors: []` and `contents: []`. The `--json`
   report names neither the marketplace nor the entry (only `target`, the manifest's warnings and
   the entry's `contents`). Row 1 reads "names rmx" as: the target is the root's
   `marketplace.json`, a clean `marketplace` manifest, and a `contents` file under `mod/`; the
   `./nope` copy is caught by that last clause. R1's form: `validate <repo root>` exits 0, its
   target is the marketplace and the repo's `.claude/` is not read (probed on a copy holding
   `.claude/`), so the root form is used. `--strict` fails on two warnings (no marketplace
   `description`, no plugin `author`) and is not used.
5. **The status JSON is pinned by RED** (the spec lists contents, no names): `settings_file`,
   `settings_value`, `process_value`, `names_deploy`, `deploy_root`, `deploy_version`,
   `deploy_reason`, `options`, `installed` `[{id, scope, file}]`, `inline_off` `[{scope, file}]`,
   `store_log`, `global_log`, `sessions` `[{session, ts, mod_version, mod_provenance, log}]` newest
   first (the module docstring of `tests/test_mod_operator.py`). The text form: "no store",
   "no mod request seen in these logs", and one line naming `rmx@inline` and the file. The
   "current project" is not defined (cwd, git root, or the store's parent): the tests make the cwd,
   its `.claude/` and its store one directory.
6. **q4's tag, probed.** `claude plugin tag --dry-run mod` needs a git repo with a clean tree (row
   24 commits a copy); it prints `Tag: rmx--v<version>` and `Marketplace entry: plugins[0] in
   …/marketplace.json (version: <v>)`; an entry at another version exits 1, `Version mismatch:
   plugin.json says "…" but … says "…"`; an entry with NO version exits 0, so q3's rendered version
   is what makes the check bite.
7. **N6 for `settings.local.json` is not probed**, so 16b tests project and user only; `installed`
   (row 16) reads local as R3 says. Ruled D7 (probed yes): 16b's `local` leg, `#a1`.
8. **q5's source.** The harness's `$.plugin` is `{name, root}` (red-245's probe), so row 20 drives
   `tool.describe`'s `provider.plugin` for a tool the mod registered; an MCP server named `rmx` has
   the same `mcp__rmx__` prefix and the provider `mcp:rmx` and must not be taken. Pinned:
   `CallOpts.provenance`, `unknown` when absent, and the describe hook returns the engine's answer
   unchanged. If 2.1.337's `$.plugin` does carry the id, the harness does not show it: a ruling.
9. **R3's re-read refusal has no test.** No entry point lets a test change the file between the
   first read and the replace without patching the function under test; it needs a seam (a pause
   knob) or stays GREEN's and the review's.
10. **Not pinned:** `disable`'s refusals (row 12 names `enable`); `disable` with nothing to remove;
    `enable` with no settings file at all (write a new one, or refuse). Ruled D6: tests in `#a1`. Folded where the list's
    rows fit: mode and symlink into row 6, the `~`-spelled entry into row 9, a `version.ts` in
    another format into row 4, the 425 retry and the hub tier into row 18.
11. **The backup (q2)** is pinned at `<user home>/backups/settings/` with `user home` =
    `taxonomy.user_home()` (`$RMX_HOME`, else `~/.refmatrix`), the file holding the bytes as they
    were and its path printed.
12. **What GREEN's change moves:** the CLI tree in `docs/ARCHITECTURE.md` (bug-512, as the spec
    says); `test_verb_parity.py`'s classification once `mod` exists; the comment at the top of
    `mod/src/version.ts`, which the render replaces. {#issues-body}

## Amendment A1: D6 and D7 {#a1}

rel: implements -> [[agent-brief-red-247#amendments]]

The spec's `#red-rulings` (D1-D7) rule `#issues`: D1-D5 accept the pins and the two untested
requirements as they stand; D6 and D7 add tests. Tests at `386c74b6`; run
`workflow/review-output/red-247-b-386c74b6.log` (lane B, 12 nodes, 12 failed). {#a1-lead}

| # | node | predicted | exact at base |
|---|---|---|---|
| 12 / D6 | `tests/test_mod_operator.py::test_enable_and_disable_refuse_and_write_nothing[{no-deploy-tree, no-mod-manifest, not-a-json-object}-{enable, disable}]` (row 12 extended by a `writer` parameter and renamed; its `enable` legs are row 12's, now on a file that names the deploy folder) | `Error: No such command 'mod'.` | `AssertionError: rmx mod enable: exit 2` / `rmx mod disable: exit 2` … `Error: No such command 'mod'.` (all six) |
| D6 | `::test_disable_with_nothing_to_remove_writes_nothing_and_says_so[no-entry, no-file]` | the same | `AssertionError: rmx mod disable: exit 2` … `Error: No such command 'mod'.` (both) |
| D6 | `::test_enable_with_no_settings_file_writes_only_the_env_block_and_says_none_existed` | the same | `AssertionError: rmx mod enable: exit 2` … `Error: No such command 'mod'.` |
| 16b / D7 | `::test_status_shows_a_settings_file_that_turns_the_inline_copy_off[project, local, user]` | the same | `AssertionError: rmx mod status --json: exit 2` … `Error: No such command 'mod'.` (all three) |

{#a1-table}

Pinned where D6 names no wording: the "nothing to remove" line names the settings file and holds
"nothing"; the "none existed" line names the settings file and holds "no settings file", "none
existed", "did not exist" or "not exist". With no file, `disable` leaves it absent. The `local`
leg puts a true `rmx@inline` in the project's other file, which must not be listed. {#a1-pins}

## Self-audit {#self-audit}

- **SA-1 ran it for real.** The Python tests on lane B at `3f7134b0`
  (`red-247-a-3f7134b0.log`); the TS tests with `claude plugin test mod` on a `git archive` of
  that sha (`red-247-ts-3f7134b0.log`). Every E line above is quoted from them.
- **SA-2 the test reaches the wiring.** `rmx mod` runs as `python -m refmatrix.cli mod …` in a
  child with this checkout's `src/` first on `PYTHONPATH`; modgen runs as `python -m
  refmatrix.modgen` on repo-shaped copies; the marketplace and the tag go through the real
  `claude`; the headers through the generated client and the real `register` in the harness; row
  19 through a real daemon's HTTP socket.
- **SA-3 census.** Every request path of the client (sync, submit, poll, the 425 retry, the hub
  tier) and every handshake request; every settings file R3 names (user, project, local); every
  version place (plugin.json, version.ts, the marketplace); every component d10 excludes.
- **SA-6 the guard can fire.** `#pin`: each check is seen to report its planted case.
- **SA-10 each fails for the reason it names.** The table; the differences from the predicted
  lines are rows 4, 18, 20, 23 (wording) and the added rows 16b, 24, 25.
- **Isolation.** Every `rmx mod` test runs under the fixture `HOME` and `CLAUDE_CONFIG_DIR` with
  `RMX_DEPLOY_ROOT`, `CLAUDE_CODE_PLUGIN_DIRS`, `REFMATRIX_ROOT`, `RMX_HOME` removed; the probes
  and the TS run used a scratch config dir; no plugin install, marketplace add or settings edit on
  this machine. Lane runs: 2 of 8 (A1 raised the limit). {#self-audit-body}
