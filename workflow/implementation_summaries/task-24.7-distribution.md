---
gmd: "0.1"
id: impl-task-24.7-distribution
title: "Task 24.7 GREEN: distribution — the root marketplace, the release version rendered by modgen, the tree check, the two mod headers and the copy's id, rmx mod status|enable|disable, the release skill's mod steps"
tags: [implementation-summary, green, mod, plan-24, task-24-7, distribution, marketplace]
metadata:
  node_type: implementation-summary
  status: complete-with-open-items
  kind: feature GREEN
  created: 2026-12-06
---

# green-247: distribution {#root}

rel: implements -> [[agent-brief-green-247#root]]
rel: implements -> [[task-24.7-distribution#acceptance]]
rel: derives-from -> [[task-24.7-red-notes]]
rel: depends-on -> [[task-24.7-distribution#rev-answers]]
rel: depends-on -> [[task-24.7-distribution#rev-batch6]]
rel: depends-on -> [[task-24.7-distribution#red-rulings]]

kind: feature GREEN (L415). Branch `green-247`, base `eb48544c` (red-247's `a5d4655b` with master
`f9896c54`). Code head `1fccc128`; this summary is the next commit. No test RED wrote was changed:
`git diff eb48544c HEAD -- tests mod/tests` is one file, `tests/test_mod_gates.py`, 41 lines
added and 0 removed (my guard, [[#added]]). **Every RED test passes at the head.** Lane runs used:
4 of 10, all `scripts/lane-local.sh`, group B, slot rmxtest4. {#head}

## Orient {#orient}

- Memory recall (24.7, load order, release steps): the 2.1.337 probe facts (`#options`: plugin
  options never from project settings) and the 0.91.0 deploy memory; nothing on distribution.
- Context: `modgen.render` / `check` / `_stale_files` (keys relative to `mod/`);
  `upgrade.deploy_root` (`$RMX_DEPLOY_ROOT` else `~/refmatrix`, only with a `pyproject.toml`);
  `compose.Backup.save(rel, data, backup_dir)`; `verbs.INTERNAL_CLI` (`switch` the precedent);
  `discovery.store_for_cwd`; `hub.global_store_root`; `telemetry._read_jsonl_counted`.
- Registry, `generated-config` family: bug-199's atomic write (`memory_index._atomic_write_text`,
  reused here as the one helper), bug-008 (never point a user-global file at a foreign tree:
  the writers add only `<deploy_root()>/mod`), bug-512 (the CLI tree render; it was stale on
  master by two commands, [[#changed]]). {#orient-body}

## What changed {#changed}

- **`.claude-plugin/marketplace.json`** (new, d1, q3): marketplace `tangentland`, owner, a
  description, one entry `rmx` from `./mod` with `version`. `claude plugin validate --json` at
  the root: `success: true`, no error, one warning (no plugin `author`, D1 does not need it).
- **`src/refmatrix/modgen.py`** (R7, d10, q3): `render(registry=None, release=None)` also renders
  `.claude-plugin/plugin.json` (the repo's manifest with `version` set), `src/version.ts`
  (the `pyproject.toml` header, then `MOD_VERSION`) and `../.claude-plugin/marketplace.json` (the
  `rmx` entry's `version`; D2's key). `release_version()` fails naming `pyproject.toml` when the
  file or line is missing. `tree_problems()` (d10): the top level is `.claude-plugin hooks src
  tests types` only, no `CLAUDE.md` at any depth, `hooks.json` holds `modules` only; `check()`
  reports each by path. `CLIENT_TS` sends `X-Rmx-Mod-Version` (`MOD_VERSION`) and
  `X-Rmx-Mod-Provenance` (`opts.provenance ?? 'unknown'`, D4) on every request (sync, submit,
  poll, the 425 retry). Rendered: `plugin.json` (now in `json.dumps(indent=2)` form),
  `version.ts`, `generated/client.ts`.
- **`mod/src/copy.ts`** (new, d8, q5, D4): `noteProvider` takes `tool.describe`'s
  `provider.plugin` for a tool this session registered, only when it starts `rmx@` (an `mcp:rmx`
  provider is never taken); `callVerb` is the one verb-call path and adds `S.provenance`.
  `session.ts` holds `provenance: 'unknown'` (reset by `register`); `index.ts` registers
  `tool.describe` and returns the engine's answer unchanged; `discovery.ts`, `health.ts`,
  `outbox.ts`, `route.ts` import `callVerb` from `copy.ts`.
- **`src/refmatrix/modctl.py`** (new, R3, d4, d9, d11, D3, D6) and **`cli/mod_cmds.py`** (the thin
  member; imported in `cli/__init__.py`); `verbs.INTERNAL_CLI` gains `mod status|enable|disable`.
  `enable`/`disable` refuse (exit 1, nothing written) with no deploy tree, no
  `mod/.claude-plugin/plugin.json`, or a settings file that is not a JSON object; back up through
  `compose.Backup` to `<user home>/backups/settings/`; re-read before the write and refuse on a
  change; write atomically at the symlink's target, mode kept. `status --json` holds RED's keys
  plus `settings_error`, `unreadable_settings`, `cwd`, `unparsed_log_lines` (a log line that does
  not parse is counted and printed, never skipped silently).
- **`.claude/skills/release-deploy/SKILL.md`** (R5, q4): `#checklist-release` step 1 names
  `modgen --write`, a new step 7 names `claude plugin tag mod`; `#checklist-deploy` step 4 names
  `rmx mod status`; the detail is a new `#mod-release` section ([[#inject-limit]]). 7,709 B.
  `.claude/rmx-instructions.json` regenerated with the clone's `hooks.render_artifacts` under a
  throwaway `HOME` (only that file kept); `hooks.check_artifacts(<clone>)` returns True.
- **`README.md`**: "The Claude Code plugin (`rmx`)" after `## Install` (R2, R4, d11, N5, N6).
- **`docs/ARCHITECTURE.md`** CLI tree and README's hooks table re-rendered by
  `scripts/gen-cli-tree.py`: besides `mod`, the committed tree lacked `discover` and
  `focus call-text`, and the hooks table was stale (bug-512's drift, now in sync; the lane's
  `test_docs_generated.py` passes). `scripts/check-generated.sh`: its comment. {#changed-body}

## Acceptance criteria {#acs}

Logs under `workflow/review-output/`: `green-247-a-a1d0808c.log` (operator, modgen, gates, host:
159 passed, 2 failed, both fixed in `1fccc128`), `green-247-b-a1d0808c.log` (parity, instruction
units, docs, layering, hooks: 820 passed, 3 failed, all at base), `green-247-c-1fccc128.log`
(modgen, gates, hint census at the head: 68 passed, 1 failed, at base), `green-247-base-eb48544c.log`
(the baseline), TS `green-247-ts-1fccc128.log` (`claude plugin test mod` on a `git archive`:
113 pass, 0 fail). {#acs-lead}

| AC | RED tests (`#red-list`, notes `#tests`, `#a1`) | at the head | log |
|---|---|---|---|
| AC-1 | 1 `test_the_marketplace_validates_and_names_rmx`; 2 `…_entry_is_rmx_from_mod_at_the_release_version`; 24 `test_claude_plugin_tag_…`; 3, 4 (×4), 5 in `test_modgen.py` | pass | c-1fccc128 |
| AC-2 | 6 (×3), 7, 8, 9 (×2), 10 (×3), 11, 12/D6 (×6), D6 `disable` nothing (×2), D6 `enable` no file, 13; 14 `test_verb_parity` | pass | a-a1d0808c; b-a1d0808c |
| AC-3 | 16 (×3), 16b (×3) | pass | a-a1d0808c |
| AC-4 | 17 (×7) in `test_modgen.py`; 18 `client.test.ts`; 19 the pin; 20 `handshake.test.ts` (×2); 21 (×2), 22 (×3) | pass | c-1fccc128; a-a1d0808c; ts-1fccc128 |
| AC-5 | 23 `test_the_release_skill_carries_the_mod_steps`; `test_release_deploy_checklists_carry_their_rows`; lint; `check_artifacts` | pass | b-a1d0808c; [[#lint]] |
| gate | 25 `test_claude_plugin_test_passes_every_ts_test_file` | pass | c-1fccc128 |

{#acs-table}

**The three failures left are at base, same E lines** (`green-247-base-eb48544c.log`), none in a
file of this task's logic: `test_import_layering_census.py::test_l2_…` (`handoff.py: 2 imports
of refmatrix.verbs, ratchet 1`), `::test_a_member_reads_the_core_late_…` (`state_cmds.py:428:
binds from the package (refmatrix.cli.ingest_cmds import …)`), and
`test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]` (`verbs.py:_trailer`, from
24.6's `55937fa8`). I found no registry row for them. {#acs-base}

**Fixed after the first lane run** (`1fccc128`): (1) `test_modgen.py::test_write_then_check_…`
(not RED's; passes at base) failed `mod/hooks/hooks.json: unreadable` on a `--write`-only copy:
the tree check now leaves a missing `hooks.json` to `claude plugin validate`. (2) The hint census
named `modgen.py:CLIENT_TS`: a comment in the client text quoted the CLI command in backticks;
reworded. (3) My guard ([[#added]]) named `route.ts` for a wrong reason: its pattern crossed from a
`copy.ts` import to a type-only import below it; it now matches one import at a time, and a
plant of that exact shape is in the test. {#acs-fixes}

## The inject limit {#inject-limit}

R5 says the skill stays under 10,000 B; the compile also holds each checklist the gates inject to
2,000 B (ADR-0007 `#contract`), which the spec does not name. The first draft put R5's detail in
the checklists (2,369 B and 2,132 B) and `install-hooks` refused to compile. The checklists now
carry the three names RED pins and a link; the detail is `#mod-release`. Sizes: 1,997 B and
1,944 B. The release checklist has 3 B left. {#inject-limit-body}

## Tests added by GREEN {#added}

`tests/test_mod_gates.py::test_every_mod_request_goes_through_the_copy_wrapper` (SA-3's class
check for d8): no `mod/src` file but `copy.ts` holds a value import of the generated client, so
no request leaves without the copy's id. Plants: a direct import and a multi-line one are named; a
`copy.ts` import above a type-only import is not. Seen failing: the committed guard over base
`eb48544c`'s `mod/src` names `['discovery.ts', 'health.ts', 'outbox.ts', 'route.ts']`
(`green-247-guard-at-base.log`), and over the head's `[]`; passes on the lane at `1fccc128`. {#added-body}

## Census of sites {#census}

- **Every request the mod sends:** the generated client is the only `$.http.fetch` caller
  (`exchange`, the 30 s abort path aside); its callers are `send` (sync, submit, the 425 retry)
  and `pollJob`; both pass `opts`. The client's callers in `mod/src` were four modules, now one
  wrapper; the guard fails a fifth. The spawn path (`rmx verb run`) sends no HTTP request.
- **Every version place:** `plugin.json`, `version.ts`, the marketplace entry, all rendered and
  `--check`ed; `pyproject.toml` and `__init__.py` stay the Python pair (24.5 B3).
- **Every settings file R3 reads:** user, the cwd's `.claude/settings.json` and
  `settings.local.json`; a project file that is the user file is read once.
- **Every write to the user settings:** `modctl._write`, one path for `enable` and `disable`.
  {#census-body}

## Lint {#lint}

`RMX_DEV_PYTHON=/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python ./scripts/lint-gmd.sh`
with this summary committed: exit 0, `0 errors, 0 warnings [phase 2 cross-doc]`, parity 0
divergent (`green-247-lint.log`). {#lint-body}

## Self-audit {#self-audit}

```
SA-1 real:     python -m refmatrix.cli mod enable|enable|status|disable|enable under a scratch
               HOME and CLAUDE_CONFIG_DIR at 1fccc128 (green-247-sa1-1fccc128.log) ->
               enable: the diff, "wrote …/settings.json", "backup: …/backups/settings/
               settings.json.20261206T025228597913"; again: "already names the deploy copy …;
               nothing written"; status: "the user settings load it", "no mod request seen in
               these logs"; disable: env {"FOO": "1"} as before; no manifest: "Error: the deploy
               tree … has no mod/.claude-plugin/plugin.json; nothing written" [exit 1].
               claude plugin validate --json <clone>: success true, errors [].
SA-10 power:   GREEN adds one test: test_mod_gates.py::test_every_mod_request_goes_through_the_
               copy_wrapper, the guard over eb48544c's mod/src names four files
               (green-247-guard-at-base.log). RED's E lines: task-24.7-red-notes #tests, #a1.
SA-8 handoff:  D5's two untested requirements (the re-read refusal, the missing pyproject.toml)
               are built (modctl._write, modgen.release_version) and untested by ruling D5;
               the three base failures (#acs-base) have no registry row -> the lead's.
```

{#self-audit-body}

## Open {#open}

1. **The three base failures** ([[#acs-base]]) are not this task's; they need registry rows (the
   lead allocates ids).
2. **`enable` rewrites the whole file in `json.dumps(indent=2)` form.** A hand-formatted file shows
   its reformatting in the diff (SA-1's run: a one-line file became seven lines). Claude Code
   writes the file in that form, so the live diff should be the one key; `--dry-run` first shows
   it either way.
3. **The marketplace has no plugin `author`** (`--strict` warns; D1 does not require it).
4. **The first live `rmx mod enable`** is the lead's, `--dry-run` first, at the user's window
   (`#test-strategy`); nothing here touched this machine's settings (every run used a scratch
   `HOME` and `CLAUDE_CONFIG_DIR`).
5. **spec issues:** the spec's R5 missed the 2,000 B inject limit ([[#inject-limit]]); the
   committed CLI tree and hooks table were stale on master (bug-512's drift), re-rendered here.
   {#open-body}
